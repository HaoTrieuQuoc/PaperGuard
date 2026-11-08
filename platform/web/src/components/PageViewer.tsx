import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Paper, Severity } from '../types'
import { LABEL_COLORS, LABEL_DESC } from '../labels'

const SEV_COLOR: Record<Severity, string> = { error: '#dc2626', warning: '#d97706', info: '#2563eb' }

export interface Pin {
  no: number
  severity: Severity
  bbox: [number, number, number, number] | null
  active: boolean
  dim: boolean
  onClick: () => void
}

export default function PageViewer({ id, paper, page, setPage, pins, pageMarks }: {
  id: string; paper: Paper; page: number; setPage: (p: number) => void; pins: Pin[]; pageMarks: Record<number, Severity>
}) {
  const [layout, setLayout] = useState(false)
  const [zoom, setZoom] = useState(1)
  const [hover, setHover] = useState<string | null>(null)
  const [loaded, setLoaded] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const pg = paper.pages[page - 1]
  const blocks = paper.blocks.filter(b => b.page === page)
  const n = paper.n_pages
  const active = pins.find(p => p.active)

  useEffect(() => {
    setLoaded(false)
    document.querySelector('.rthumb.on')?.scrollIntoView({ block: 'nearest' })
  }, [page])
  useEffect(() => {                                   // bring the selected region into view
    if (active?.bbox && box.current && pg) {
      const inner = box.current.firstElementChild as HTMLElement | null
      const h = inner?.offsetHeight ?? box.current.scrollHeight
      const y = (active.bbox[1] / pg.height) * h
      box.current.scrollTo({ top: Math.max(0, y - box.current.clientHeight / 3), behavior: 'smooth' })
    }
  }, [active?.bbox, page, pg, zoom])

  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) return
      if (e.key === 'ArrowRight' && page < n) setPage(page + 1)
      if (e.key === 'ArrowLeft' && page > 1) setPage(page - 1)
    }
    window.addEventListener('keydown', on)
    return () => window.removeEventListener('keydown', on)
  }, [page, n, setPage])

  if (!pg) return null
  const hovered = blocks.find(b => b.id === hover)
  const ordered = [...pins].sort((a, b) => Number(a.active) - Number(b.active))   // active on top
  const pageLevel = pins.filter(p => !p.bbox)
  return (
    <div className="viewer">
      <div className="viewer-bar">
        <div className="vgroup">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Trang trước">‹</button>
          <span className="pg-ind">Trang <select value={page} onChange={e => setPage(Number(e.target.value))}>
            {paper.pages.map(p => <option key={p.page} value={p.page}>{p.page}</option>)}
          </select> / {n}</span>
          <button disabled={page >= n} onClick={() => setPage(page + 1)} aria-label="Trang sau">›</button>
        </div>
        <div className="vgroup">
          <button onClick={() => setZoom(Math.max(0.6, +(zoom - 0.2).toFixed(1)))} aria-label="Thu nhỏ">−</button>
          <span className="zoom">{Math.round(zoom * 100)}%</span>
          <button onClick={() => setZoom(Math.min(2.2, +(zoom + 0.2).toFixed(1)))} aria-label="Phóng to">+</button>
        </div>
        <label className="toggle push"><input type="checkbox" checked={layout} onChange={e => setLayout(e.target.checked)} /><span />Nhãn LayoutNet</label>
      </div>
      <div className="viewer-main">
      <nav className="rail" aria-label="Các trang">
        {paper.pages.map(p => (
          <button key={p.page} className={`rthumb ${p.page === page ? 'on' : ''}`} onClick={() => setPage(p.page)}
                  title={`Trang ${p.page}${pageMarks[p.page] ? ' · có vấn đề' : ''}`}>
            <img src={api.pageUrl(id, p.page, 0.3)} alt="" loading="lazy" style={{ aspectRatio: `${p.width} / ${p.height}` }} />
            <span>{p.page}{pageMarks[p.page] && <i className={`mark ${pageMarks[p.page]}`} />}</span>
          </button>
        ))}
      </nav>
      <div className="page-box" ref={box}>
        <div className="page" style={{ aspectRatio: `${pg.width} / ${pg.height}`, width: `${zoom * 100}%`, maxWidth: `${760 * zoom}px` }}>
          <img src={api.pageUrl(id, page, zoom > 1.2 ? 2.4 : 1.6)} alt={`Trang ${page}`} onLoad={() => setLoaded(true)} className={loaded ? '' : 'loading'} />
          <svg viewBox={`0 0 ${pg.width} ${pg.height}`} preserveAspectRatio="none">
            {layout && blocks.map(b => (
              <rect key={b.id} x={b.bbox[0] - 1} y={b.bbox[1] - 1} width={b.bbox[2] - b.bbox[0] + 2} height={b.bbox[3] - b.bbox[1] + 2}
                    className="lblock" style={{ stroke: LABEL_COLORS[b.label], fill: LABEL_COLORS[b.label] }}
                    onMouseEnter={() => setHover(b.id)} onMouseLeave={() => setHover(null)} />
            ))}
            {ordered.filter(p => p.bbox).map((p, i) => {
              const [x0, y0, x1, y1] = p.bbox!
              const c = SEV_COLOR[p.severity]
              return (
                <g key={i} className={`pin ${p.active ? 'active' : ''} ${p.dim ? 'dim' : ''}`} onClick={p.onClick}>
                  <rect className="hit" x={x0 - 3} y={y0 - 3} width={x1 - x0 + 6} height={y1 - y0 + 6}
                        style={{ stroke: c, fill: c }} rx={2} />
                  <circle cx={Math.max(9, x0 - 3)} cy={Math.max(9, y0 - 3)} r={p.active ? 9 : 7.5} style={{ fill: c }} />
                  <text x={Math.max(9, x0 - 3)} y={Math.max(9, y0 - 3) + 3.2} textAnchor="middle">{p.no}</text>
                </g>
              )
            })}
          </svg>
          {pageLevel.length > 0 && (
            <div className="page-flags">
              {pageLevel.map((p, i) => (
                <button key={i} className={`flag ${p.severity} ${p.active ? 'active' : ''}`} onClick={p.onClick} title="Vấn đề áp dụng cho cả trang">
                  {p.no}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
      </div>
      <div className="hover-info">
        {hovered ? <><i style={{ background: LABEL_COLORS[hovered.label] }} /><b className="mono">{hovered.label}</b><span className="muted">{LABEL_DESC[hovered.label]}</span>
          <span className="muted">· chắc chắn {(hovered.confidence * 100).toFixed(0)}% · cỡ {hovered.font_size} pt ·</span>
          <span className="clip">{hovered.text}</span></>
          : <span className="muted small">Bấm vào vùng khoanh để xem chi tiết · ← → để chuyển trang</span>}
      </div>
    </div>
  )
}
