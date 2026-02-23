import React, { useMemo, useRef, useState } from 'react'

const API = 'http://localhost:8000'

const useCases = [
  { value: 'floor_residential', label: 'Floor (residential)' },
  { value: 'roof_light', label: 'Roof (light)' },
  { value: 'roof_heavy_tile', label: 'Roof (heavy tile)' }
]

const ratioOptions = [50, 75, 100, 200]

function distance(a, b) {
  const dx = b.x - a.x
  const dy = b.y - a.y
  return Math.sqrt(dx * dx + dy * dy)
}

export default function App() {
  const [img, setImg] = useState(null)
  const [maskImg, setMaskImg] = useState(null)
  const [showMask, setShowMask] = useState(false)
  const [beams, setBeams] = useState([])
  const [schedule, setSchedule] = useState([])
  const [defaultUseCase, setDefaultUseCase] = useState('floor_residential')
  const [ratio, setRatio] = useState(100)
  const [customRatio, setCustomRatio] = useState(100)
  const [manualMode, setManualMode] = useState(false)
  const [manualMaterial, setManualMaterial] = useState('LVL')
  const [drawStart, setDrawStart] = useState(null)
  const [useManualSpans, setUseManualSpans] = useState(false)
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [dragging, setDragging] = useState(false)
  const [calPoints, setCalPoints] = useState([])
  const [calDistance, setCalDistance] = useState('')
  const [metersPerPixel, setMetersPerPixel] = useState(null)
  const [calMode, setCalMode] = useState(false)
  const canvasRef = useRef(null)
  const panRef = useRef({ x: 0, y: 0 })

  const currentScale = ratio === 'custom' ? Number(customRatio || 100) : Number(ratio)

  const onUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch(`${API}/api/upload`, { method: 'POST', body: fd })
    const data = await res.json()
    setImg(data.image_data_url)
    setMaskImg(data.mask_preview_data_url)
    const mapped = data.candidates.map((c, i) => ({ ...c, id: c.material === 'LVL' ? `T${i + 1}` : `S${i + 1}`, selected: false, manual_span_m: null }))
    setBeams(mapped)
    setSchedule([])
  }

  const displayedImg = showMask && maskImg ? maskImg : img

  const toImagePoint = (event) => {
    const rect = canvasRef.current.getBoundingClientRect()
    return { x: (event.clientX - rect.left - pan.x) / zoom, y: (event.clientY - rect.top - pan.y) / zoom }
  }

  const nearestBeam = (p) => {
    let best = null
    let bestD = Infinity
    beams.forEach((b) => {
      const mx = (b.start.x + b.end.x) / 2
      const my = (b.start.y + b.end.y) / 2
      const d = Math.hypot(mx - p.x, my - p.y)
      if (d < bestD) { bestD = d; best = b }
    })
    return bestD < 30 / zoom ? best : null
  }

  const onCanvasClick = (e) => {
    if (!img) return
    const p = toImagePoint(e)
    if (calMode) {
      const next = [...calPoints, p].slice(-2)
      setCalPoints(next)
      return
    }
    if (manualMode) {
      if (!drawStart) setDrawStart(p)
      else {
        const n = beams.length + 1
        const prefix = manualMaterial === 'LVL' ? 'T' : 'S'
        setBeams([...beams, { id: `${prefix}${n}`, material: manualMaterial, start: drawStart, end: p, length_px: distance(drawStart, p), selected: true, manual_span_m: null }])
        setDrawStart(null)
      }
      return
    }
    const b = nearestBeam(p)
    if (!b) return
    setBeams(beams.map((x) => x.id === b.id ? { ...x, selected: !x.selected } : x))
  }

  const drawSvg = useMemo(() => (
    <svg width="100%" height="100%" className="overlay">
      {beams.map((b) => (
        <line key={b.id} x1={b.start.x * zoom + pan.x} y1={b.start.y * zoom + pan.y} x2={b.end.x * zoom + pan.x} y2={b.end.y * zoom + pan.y}
          stroke={b.material === 'LVL' ? '#2d6bff' : '#d12d2d'} strokeWidth={b.selected ? 4 : 2} opacity={b.selected ? 1 : 0.7} />
      ))}
      {drawStart && <circle cx={drawStart.x * zoom + pan.x} cy={drawStart.y * zoom + pan.y} r="5" fill="#f9b" />}
      {calPoints.map((p, i) => <circle key={i} cx={p.x * zoom + pan.x} cy={p.y * zoom + pan.y} r="5" fill="yellow" />)}
    </svg>
  ), [beams, zoom, pan, drawStart, calPoints])

  const sizeProject = async () => {
    const payload = {
      project_name: 'House project',
      default_use_case: defaultUseCase,
      use_manual_spans: useManualSpans,
      scale: metersPerPixel ? { mode: 'calibrated', ratio_denominator: currentScale, meters_per_pixel: metersPerPixel } : { mode: 'ratio', ratio_denominator: currentScale },
      beams
    }
    const res = await fetch(`${API}/api/project/size`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
    const data = await res.json()
    setSchedule(data.schedule)
  }

  const exportCsv = async () => {
    const res = await fetch(`${API}/api/export/csv`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(schedule) })
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'beam_schedule.csv'
    a.click()
  }

  const saveProject = () => {
    const blob = new Blob([JSON.stringify({ beams, defaultUseCase, ratio, customRatio, useManualSpans, metersPerPixel }, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'project.json'
    a.click()
  }

  const loadProject = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const text = await file.text()
    const p = JSON.parse(text)
    setBeams(p.beams || [])
    setDefaultUseCase(p.defaultUseCase || 'floor_residential')
    setRatio(p.ratio || 100)
    setCustomRatio(p.customRatio || 100)
    setUseManualSpans(Boolean(p.useManualSpans))
    setMetersPerPixel(p.metersPerPixel ?? null)
  }

  const applyCalibration = () => {
    if (calPoints.length === 2 && Number(calDistance) > 0) {
      setMetersPerPixel(Number(calDistance) / distance(calPoints[0], calPoints[1]))
      setCalMode(false)
      setCalPoints([])
      setCalDistance('')
    }
  }

  return <div className="layout">
    <div className="disclaimer">⚠️ Preliminary sizing tool only. Not structural design or code compliance. Span-only house heuristic (~10mm intent); does not check strength, code deflection, bearing, stability/restraints, point loads, connections, load paths or LTB. Engineer review required.</div>
    <div className="main">
      <section className="left" onWheel={(e) => setZoom(z => Math.max(0.2, Math.min(4, z + (e.deltaY < 0 ? 0.1 : -0.1))))}>
        <div className="toolbar">
          <input type="file" accept=".png,.jpg,.jpeg,.pdf" onChange={onUpload} />
          <button onClick={() => setShowMask(!showMask)}>Preview mask</button>
          <button onClick={() => setManualMode(!manualMode)}>{manualMode ? 'Exit manual draw' : 'Manual draw beam'}</button>
          <select value={manualMaterial} onChange={(e) => setManualMaterial(e.target.value)}><option>LVL</option><option>PFC</option></select>
          <button onClick={() => setCalMode(!calMode)}>{calMode ? 'Cancel calibration' : 'Calibrate by distance'}</button>
        </div>
        <div className="canvas" ref={canvasRef} onMouseDown={(e)=>{setDragging(true);panRef.current={x:e.clientX-pan.x,y:e.clientY-pan.y}}} onMouseMove={(e)=> dragging && setPan({x:e.clientX-panRef.current.x,y:e.clientY-panRef.current.y})} onMouseUp={()=>setDragging(false)} onClick={onCanvasClick}>
          {displayedImg && <img src={displayedImg} alt="plan" style={{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`, transformOrigin: 'top left' }} />}
          {drawSvg}
        </div>
      </section>
      <section className="right">
        <h2>Controls</h2>
        <label>Project scale
          <select value={ratio} onChange={(e) => setRatio(e.target.value === 'custom' ? 'custom' : Number(e.target.value))}>
            {ratioOptions.map(v => <option key={v} value={v}>1:{v}</option>)}
            <option value="custom">Custom</option>
          </select>
          {ratio === 'custom' && <input value={customRatio} onChange={(e)=>setCustomRatio(e.target.value)} />}
        </label>
        <label>Default use case
          <select value={defaultUseCase} onChange={(e)=>setDefaultUseCase(e.target.value)}>
            {useCases.map(u => <option key={u.value} value={u.value}>{u.label}</option>)}
          </select>
        </label>
        <label><input type="checkbox" checked={useManualSpans} onChange={(e)=>setUseManualSpans(e.target.checked)} /> Toggle computed span vs manual span</label>
        {calMode && <div className="calbox">
          <p>Pick two points then enter known distance (m)</p>
          <input value={calDistance} onChange={(e)=>setCalDistance(e.target.value)} placeholder="distance m" />
          <button onClick={applyCalibration}>Apply calibration</button>
        </div>}
        <div className="btns">
          <button onClick={sizeProject}>Compute schedule</button>
          <button onClick={exportCsv} disabled={!schedule.length}>Export CSV</button>
          <button onClick={saveProject}>Save Project JSON</button>
          <input type="file" accept=".json" onChange={loadProject} />
        </div>

        <h3>Beam editor</h3>
        {beams.map((b, i) => <div key={b.id} className="beamrow">
          <input value={b.id} onChange={(e)=>setBeams(beams.map(x=>x===b?{...x,id:e.target.value}:x))} />
          <span>{b.material}</span>
          <input placeholder="manual span m" value={b.manual_span_m ?? ''} onChange={(e)=>setBeams(beams.map(x=>x===b?{...x,manual_span_m: Number(e.target.value) || null}:x))} />
          <select value={b.use_case_override || ''} onChange={(e)=>setBeams(beams.map(x=>x===b?{...x,use_case_override:e.target.value || null}:x))}>
            <option value="">Project default</option>
            {useCases.map(u => <option key={u.value} value={u.value}>{u.label}</option>)}
          </select>
          <button onClick={()=>setBeams(beams.filter((_,idx)=>idx!==i))}>Delete</button>
        </div>)}

        <h3>Beam schedule</h3>
        <table><thead><tr><th>ID</th><th>Material</th><th>Use</th><th>Span (m)</th><th>Req d (mm)</th><th>Ratio</th><th>Section</th></tr></thead>
          <tbody>{schedule.map((s)=> <tr key={s.beam_id}><td>{s.beam_id}</td><td>{s.material}</td><td>{s.use_case}</td><td>{s.span_m}</td><td>{s.required_depth_mm}</td><td>L/{s.ratio_used}</td><td>{s.recommended_section}</td></tr>)}</tbody>
        </table>
      </section>
    </div>
  </div>
}
