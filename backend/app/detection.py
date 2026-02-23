from __future__ import annotations

import base64
from typing import Any

import cv2
import fitz
import numpy as np

from .models import CandidateBeam, Material, Point


DEFAULT_THRESHOLDS = {
    "blue": {"lower": [90, 60, 40], "upper": [140, 255, 255]},
    "red1": {"lower": [0, 80, 40], "upper": [10, 255, 255]},
    "red2": {"lower": [160, 80, 40], "upper": [179, 255, 255]},
}


def _line_from_component(mask: np.ndarray, x: int, y: int, w: int, h: int) -> tuple[tuple[float, float], tuple[float, float], float]:
    roi = mask[y : y + h, x : x + w]
    points = cv2.findNonZero(roi)
    if points is None or len(points) < 2:
        return (x, y), (x + w, y + h), 0.0
    pts = points[:, 0, :].astype(np.float32)
    mean, eigenvectors = cv2.PCACompute(pts, mean=np.array([]))
    axis = eigenvectors[0]
    centered = pts - mean
    proj = centered @ axis
    p1_local = mean + axis * proj.min()
    p2_local = mean + axis * proj.max()
    p1 = (float(p1_local[0][0] + x), float(p1_local[0][1] + y))
    p2 = (float(p2_local[0][0] + x), float(p2_local[0][1] + y))
    length = float(np.linalg.norm(np.array(p2) - np.array(p1)))
    return p1, p2, length


def _extract_candidates(mask: np.ndarray, material: Material) -> list[CandidateBeam]:
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    candidates: list[CandidateBeam] = []
    for idx in range(1, num_labels):
        x, y, w, h, area = stats[idx]
        if area < 60 or max(w, h) < 20:
            continue
        component = np.where(labels == idx, 255, 0).astype(np.uint8)
        p1, p2, length = _line_from_component(component, x, y, w, h)
        if length < 15:
            continue
        candidates.append(
            CandidateBeam(
                material=material,
                start=Point(x=p1[0], y=p1[1]),
                end=Point(x=p2[0], y=p2[1]),
                length_px=length,
            )
        )
    return candidates


def decode_upload(file_bytes: bytes, filename: str) -> np.ndarray:
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        pdf = fitz.open(stream=file_bytes, filetype="pdf")
        page = pdf[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
        else:
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        return img

    np_arr = np.frombuffer(file_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Unable to decode image")
    return img


def detect_beams(image: np.ndarray, thresholds: dict[str, Any] | None = None) -> tuple[list[CandidateBeam], str]:
    thresholds = thresholds or DEFAULT_THRESHOLDS
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    blue = cv2.inRange(hsv, np.array(thresholds["blue"]["lower"]), np.array(thresholds["blue"]["upper"]))
    red1 = cv2.inRange(hsv, np.array(thresholds["red1"]["lower"]), np.array(thresholds["red1"]["upper"]))
    red2 = cv2.inRange(hsv, np.array(thresholds["red2"]["lower"]), np.array(thresholds["red2"]["upper"]))
    red = cv2.bitwise_or(red1, red2)

    kernel = np.ones((3, 3), np.uint8)
    blue = cv2.morphologyEx(blue, cv2.MORPH_OPEN, kernel)
    blue = cv2.morphologyEx(blue, cv2.MORPH_CLOSE, kernel)
    red = cv2.morphologyEx(red, cv2.MORPH_OPEN, kernel)
    red = cv2.morphologyEx(red, cv2.MORPH_CLOSE, kernel)

    overlay = image.copy()
    overlay[blue > 0] = (255, 255, 0)
    overlay[red > 0] = (0, 140, 255)

    _, buf = cv2.imencode(".png", overlay)
    data_url = "data:image/png;base64," + base64.b64encode(buf).decode("utf-8")

    candidates = _extract_candidates(blue, Material.LVL) + _extract_candidates(red, Material.PFC)
    return candidates, data_url
