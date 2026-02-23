# Preliminary Beam Sizing Web App (Houses Only)

FastAPI + React tool for **preliminary house beam sizing** using **span-only heuristics** targeting approximately **10 mm midspan deflection intent** under indicative residential assumptions.

## Critical disclaimer

- Preliminary sizing tool only. Not a structural design. Not code compliance.
- Uses span-only heuristics with typical residential assumptions.
- Does not check strength, code deflection, bearing, stability, restraints, point loads, connections, load paths, lateral torsional buckling, etc.
- Always require review by a qualified structural engineer.

## Features

- Upload marked-up plan (PNG/JPG/PDF).
- Set scale (1:50 / 1:75 / 1:100 / 1:200 / custom), default 1:100.
- Blue line detection for LVL and red line detection for PFC using HSV masking + morphology + connected components.
- Candidate overlay; click to nominate beams; manual draw fallback.
- Scale fallback calibration by two-point known distance.
- Beam schedule output with required depth, ratio, and recommended section from fixed LVL and PFC libraries.
- Save/load project JSON.
- Export schedule CSV.

## Assumptions shown in UI

- Tributary widths (informational):
  - Floor beams: 4.0 m
  - Roof beams: 5.0 m
- Typical service area loads (informational):
  - Floor: 2.5 kPa
  - Roof light: 1.0 kPa
  - Roof heavy tile: 1.5 kPa

## Repo structure

- `backend/` FastAPI API + sizing/detection engine
- `backend/config/sections.json` LVL/PFC libraries + ratios + assumptions
- `frontend/` React + Vite UI with pan/zoom canvas viewer

## Backend run

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Frontend run

```bash
cd frontend
npm install
npm run dev
```

Open: http://localhost:5173

## Tests

```bash
cd backend
pytest
```

## HSV tuning notes

- Default blue threshold: H 90-140, S 60-255, V 40-255.
- Default red threshold split:
  - H 0-10 and H 160-179, S 80-255, V 40-255.
- If marks are pale/faded, lower minimum S and V.
- If false positives are high, tighten hue ranges and increase morphology opening kernel.
