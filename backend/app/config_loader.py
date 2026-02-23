from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    config_path = Path(__file__).resolve().parent.parent / "config" / "sections.json"
    with config_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data
