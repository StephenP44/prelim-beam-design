from __future__ import annotations

from dataclasses import dataclass

from .config_loader import load_config
from .models import Beam, Material, Project, SizedBeam, UseCase

WIDTH_PREF = {75: 0, 63: 1, 45: 2}


@dataclass
class SectionPick:
    name: str
    depth_mm: int
    width_mm: int | None
    warning: str | None


def meters_per_pixel(project: Project) -> float:
    if project.scale.mode == "calibrated" and project.scale.meters_per_pixel:
        return project.scale.meters_per_pixel
    # Default architectural scale 1:n => 1 mm on drawing = n mm in real life.
    # Assuming 96 DPI rasterization if no calibration available.
    # 1 px ~ 0.264583 mm on screen.
    return (project.scale.ratio_denominator * 0.264583) / 1000.0


def resolve_span_m(project: Project, beam: Beam) -> float:
    if project.use_manual_spans and beam.manual_span_m:
        return beam.manual_span_m
    if beam.manual_span_m and beam.manual_span_m > 0:
        return beam.manual_span_m
    length_px = beam.length_px
    if length_px is None:
        dx = beam.end.x - beam.start.x
        dy = beam.end.y - beam.start.y
        length_px = (dx * dx + dy * dy) ** 0.5
    return length_px * meters_per_pixel(project)


def _lvl_ratio(use_case: UseCase, width_mm: int) -> float:
    ratios = load_config()["ratios"]["lvl"]
    key = "w45" if width_mm == 45 else "ge63"
    return float(ratios[key][use_case.value])


def _pick_lvl(required_depth_mm: float, use_case: UseCase) -> tuple[SectionPick, float]:
    lvls = load_config()["lvl"]
    candidates = []
    for s in lvls:
        ratio = _lvl_ratio(use_case, s["width_mm"])
        eff_required = required_depth_mm * (ratio / _lvl_ratio(use_case, 63))
        if s["depth_mm"] >= eff_required:
            candidates.append((s["depth_mm"], WIDTH_PREF[s["width_mm"]], s, ratio))
    if candidates:
        _, _, chosen, ratio = sorted(candidates, key=lambda t: (t[0], t[1]))[0]
        return SectionPick(chosen["name"], chosen["depth_mm"], chosen["width_mm"], None), ratio

    largest = sorted(lvls, key=lambda s: (s["depth_mm"], WIDTH_PREF[s["width_mm"]]))[-1]
    ratio = _lvl_ratio(use_case, largest["width_mm"])
    return (
        SectionPick(
            largest["name"],
            largest["depth_mm"],
            largest["width_mm"],
            "OUT OF RANGE: required depth exceeds LVL library.",
        ),
        ratio,
    )


def _pick_pfc(required_depth_mm: float) -> SectionPick:
    pfcs = sorted(load_config()["pfc"], key=lambda s: s["depth_mm"])
    for s in pfcs:
        if s["depth_mm"] >= required_depth_mm:
            return SectionPick(s["name"], s["depth_mm"], None, None)
    return SectionPick("380PFC", 380, None, "OUT OF RANGE: required depth exceeds PFC library.")


def assumptions_summary(use_case: UseCase) -> str:
    cfg = load_config()["assumptions"]
    tw = cfg["tributary_width_m"][use_case.value]
    load = cfg["typical_service_load_kpa"][use_case.value]
    return (
        f"Span-only heuristic (~10 mm intent). Tributary width {tw} m, typical service load {load} kPa. "
        "Preliminary only; not structural design or code compliance."
    )


def size_project(project: Project) -> list[SizedBeam]:
    out: list[SizedBeam] = []
    pfc_ratios = load_config()["ratios"]["pfc"]
    for beam in project.beams:
        if not beam.selected:
            continue
        use_case = beam.use_case_override or project.default_use_case
        span_m = resolve_span_m(project, beam)

        if beam.material == Material.LVL:
            baseline_ratio = float(load_config()["ratios"]["lvl"]["ge63"][use_case.value])
            required_depth = (span_m * 1000.0) / baseline_ratio
            pick, ratio_used = _pick_lvl(required_depth, use_case)
        else:
            ratio_used = float(pfc_ratios[use_case.value])
            required_depth = (span_m * 1000.0) / ratio_used
            pick = _pick_pfc(required_depth)

        warning = pick.warning or (
            "WARNING: Preliminary sizing tool only. No strength/code/bearing/stability/connection checks. "
            "Must be reviewed by qualified structural engineer."
        )
        out.append(
            SizedBeam(
                beam_id=beam.id,
                material=beam.material,
                use_case=use_case,
                span_m=round(span_m, 3),
                required_depth_mm=round(required_depth, 1),
                ratio_used=ratio_used,
                recommended_section=pick.name,
                warning=warning,
                assumptions_summary=assumptions_summary(use_case),
            )
        )
    return out
