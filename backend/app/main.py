from __future__ import annotations

import base64
import csv
import io

import cv2
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from .config_loader import load_config
from .detection import decode_upload, detect_beams
from .models import Project, SizingResponse, UploadResponse
from .sizing import size_project

app = FastAPI(title="Preliminary Beam Sizer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/config")
def get_config() -> dict:
    return load_config()


@app.post("/api/upload", response_model=UploadResponse)
async def upload_plan(file: UploadFile = File(...), thresholds: str | None = Form(default=None)) -> UploadResponse:
    payload = await file.read()
    image = decode_upload(payload, file.filename or "upload.png")
    candidates, overlay_data_url = detect_beams(image)

    _, raw_png = cv2.imencode(".png", image)
    image_data_url = "data:image/png;base64," + base64.b64encode(raw_png).decode("utf-8")

    return UploadResponse(
        image_data_url=image_data_url,
        mask_preview_data_url=overlay_data_url,
        width=int(image.shape[1]),
        height=int(image.shape[0]),
        candidates=candidates,
    )


@app.post("/api/project/size", response_model=SizingResponse)
def size_endpoint(project: Project) -> SizingResponse:
    return SizingResponse(schedule=size_project(project))


@app.post("/api/export/csv")
def export_csv(schedule: list[dict]) -> StreamingResponse:
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "beam_id",
            "material",
            "use_case",
            "span_m",
            "required_depth_mm",
            "ratio_used",
            "recommended_section",
            "warning",
            "assumptions_summary",
        ],
    )
    writer.writeheader()
    writer.writerows(schedule)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=beam_schedule.csv"},
    )


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"ok": True})
