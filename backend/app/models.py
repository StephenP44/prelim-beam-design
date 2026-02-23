from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Material(str, Enum):
    LVL = "LVL"
    PFC = "PFC"


class UseCase(str, Enum):
    FLOOR = "floor_residential"
    ROOF_LIGHT = "roof_light"
    ROOF_TILE = "roof_heavy_tile"


class Point(BaseModel):
    x: float
    y: float


class Beam(BaseModel):
    id: str
    name: str | None = None
    material: Material
    start: Point
    end: Point
    length_px: float | None = None
    selected: bool = True
    manual_span_m: float | None = None
    use_case_override: UseCase | None = None


class ScaleCalibration(BaseModel):
    mode: Literal["ratio", "calibrated"] = "ratio"
    ratio_denominator: float = Field(default=100.0, gt=0)
    meters_per_pixel: float | None = Field(default=None, gt=0)


class Project(BaseModel):
    project_name: str = "Untitled"
    default_use_case: UseCase = UseCase.FLOOR
    scale: ScaleCalibration = Field(default_factory=ScaleCalibration)
    use_manual_spans: bool = False
    beams: list[Beam]


class SizedBeam(BaseModel):
    beam_id: str
    material: Material
    use_case: UseCase
    span_m: float
    required_depth_mm: float
    ratio_used: float
    recommended_section: str
    warning: str | None = None
    assumptions_summary: str


class SizingResponse(BaseModel):
    schedule: list[SizedBeam]


class CandidateBeam(BaseModel):
    material: Material
    start: Point
    end: Point
    length_px: float


class UploadResponse(BaseModel):
    image_data_url: str
    mask_preview_data_url: str
    width: int
    height: int
    candidates: list[CandidateBeam]
