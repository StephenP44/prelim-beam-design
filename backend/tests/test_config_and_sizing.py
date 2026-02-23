from app.config_loader import load_config
from app.models import Beam, Material, Point, Project, ScaleCalibration, UseCase
from app.sizing import size_project


def make_beam(material: Material, span_m: float, bid: str = "B1") -> Beam:
    return Beam(
        id=bid,
        material=material,
        start=Point(x=0, y=0),
        end=Point(x=100, y=0),
        manual_span_m=span_m,
        selected=True,
    )


def test_config_libraries_loaded():
    cfg = load_config()
    assert len(cfg["lvl"]) == 21
    assert len(cfg["pfc"]) == 7
    assert any(s["name"] == "400x75" and s["width_mm"] == 75 for s in cfg["lvl"])
    assert any(s["name"] == "380PFC" and s["depth_mm"] == 380 for s in cfg["pfc"])


def test_lvl_width_preference_tie_breaker_prefers_63_over_45_for_same_depth():
    beam = make_beam(Material.LVL, 1.9)
    project = Project(
        beams=[beam],
        default_use_case=UseCase.FLOOR,
        scale=ScaleCalibration(mode="ratio", ratio_denominator=100),
        use_manual_spans=True,
    )
    result = size_project(project)[0]
    assert result.recommended_section == "200x63"


def test_lvl_out_of_range():
    beam = make_beam(Material.LVL, 6.0)
    project = Project(beams=[beam], default_use_case=UseCase.FLOOR, use_manual_spans=True)
    result = size_project(project)[0]
    assert result.recommended_section == "450x63"
    assert "OUT OF RANGE" in (result.warning or "")


def test_pfc_selection_and_out_of_range():
    project_ok = Project(beams=[make_beam(Material.PFC, 6.5)], default_use_case=UseCase.FLOOR, use_manual_spans=True)
    result_ok = size_project(project_ok)[0]
    assert result_ok.recommended_section == "250PFC"

    project_bad = Project(beams=[make_beam(Material.PFC, 12.0)], default_use_case=UseCase.FLOOR, use_manual_spans=True)
    result_bad = size_project(project_bad)[0]
    assert result_bad.recommended_section == "380PFC"
    assert "OUT OF RANGE" in (result_bad.warning or "")
