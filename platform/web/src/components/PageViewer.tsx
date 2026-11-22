import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { Paper, Severity } from '../types'
import { LABEL_COLORS, LABEL_DESC } from '../labels'
import { SEV_HEX } from '../issues'


export interface Pin {
  no: number | string
  page?: number                 // page of the pin (defaults to the current page)
  severity: Severity
  bbox: [number, number, number, number] | null
  active: boolean
  dim: boolean
  onClick: () => void
}

export default function PageViewer({ id, paper, page, setPage, pins, pageMarks }: {
  id: string
  paper: Paper
  page: number
  setPage: (p: number) => void
  pins: Pin[]
  pageMarks: Record<number, Severity>
}) {
  const [layout, setLayout] = useState(false)
  const [zoom, setZoom] = useState(1)
  const [hover, setHover] = useState<string | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const pageEls = useRef<(HTMLDivElement | null)[]>([])
  const fromScroll = useRef(false)          // the page changed because the user scrolled: do not jump
  const quietUntil = useRef(0)              // ignore scroll events while we scroll programmatically
  const pg = paper.pages[page - 1]
  const n = paper.n_pages
  const pinPage = (p: Pin) => p.page ?? page
  const active = pins.find(p => p.active)
  const blocksByPage = useMemo(() => {
    const m: Record<number, Paper['blocks']> = {}
    paper.blocks.forEach(b => { (m[b.page] ??= []).push(b) })
    return m
  }, [paper.blocks])

  const scrollBox = (top: number) => {
    if (!box.current) return
    quietUntil.current = Date.now() + 700
    box.current.scrollTo({ top: Math.max(0, top), behavior: 'smooth' })
  }

  useEffect(() => {
    document.querySelector('.rthumb.on')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    if (fromScroll.current) { fromScroll.current = false; return }
    if (active?.bbox && pinPage(active) === page) return       // the active pin effect scrolls to it
    const el = pageEls.current[page - 1]
    if (el) scrollBox(el.offsetTop - 12)
  }, [page]) // eslint-disable-line react-hooks/exhaustive-deps

  const activeKey = active?.bbox ? `${pinPage(active)}:${active.bbox.join(',')}` : ''
  useEffect(() => {
    // bring the selected region into view: its page offset + its position on the page
    if (!active?.bbox) return
    const p = pinPage(active)
    const el = pageEls.current[p - 1]
    const pp = paper.pages[p - 1]
    if (!el || !box.current || !pp) return
    const y = el.offsetTop + (active.bbox[1] / pp.height) * el.offsetHeight
    scrollBox(y - box.current.clientHeight / 3)
  }, [activeKey, zoom]) // eslint-disable-line react-hooks/exhaustive-deps

  const onScroll = () => {
    if (!box.current || Date.now() < quietUntil.current) return
    const mid = box.current.scrollTop + box.current.clientHeight / 3
    let cur = 1
    pageEls.current.forEach((el, i) => { if (el && el.offsetTop <= mid) cur = i + 1 })
    if (cur !== page) { fromScroll.current = true; setPage(cur) }
  }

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

  const hovered = hover ? paper.blocks.find(b => b.id === hover) : undefined
  const ordered = [...pins].sort((a, b) => Number(a.active) - Number(b.active))

  const resetZoom = () => setZoom(1)
  const zoomIn = () => setZoom(z => Math.min(2.4, +(z + 0.15).toFixed(2)))
  const zoomOut = () => setZoom(z => Math.max(0.6, +(z - 0.15).toFixed(2)))

  return (
    <div className="viewer">
      <div className="viewer-bar">
        <div className="vgroup" title="Chuyển trang (Phím tắt: ← →)">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Trang trước">‹</button>
          <span className="pg-ind">
            Trang{' '}
            <select value={page} onChange={e => setPage(Number(e.target.value))} aria-label="Chọn trang">
              {paper.pages.map(p => (
                <option key={p.page} value={p.page}>
                  {p.page} {pageMarks[p.page] ? '(!)' : ''}
                </option>
              ))}
            </select>{' '}
            / {n}
          </span>
          <button disabled={page >= n} onClick={() => setPage(page + 1)} aria-label="Trang sau">›</button>
        </div>

        <div className="vgroup" title="Tỷ lệ hiển thị">
          <button onClick={zoomOut} aria-label="Thu nhỏ">−</button>
          <button className="zoom-btn" onClick={resetZoom} title="Đặt về 100%">{Math.round(zoom * 100)}%</button>
          <button onClick={zoomIn} aria-label="Phóng to">+</button>
        </div>

        <label className="toggle push" title="Bật/tắt hiển thị các khối nội dung nhận diện bởi LayoutNet">
          <input type="checkbox" checked={layout} onChange={e => setLayout(e.target.checked)} />
          <span />
          Khối LayoutNet
        </label>
      </div>

      <div className="viewer-main">
        <nav className="rail" aria-label="Các trang tài liệu">
          {paper.pages.map(p => {
            const hasMark = pageMarks[p.page]
            return (
              <button
                key={p.page}
                className={`rthumb ${p.page === page ? 'on' : ''} ${hasMark ? `has-${hasMark}` : ''}`}
                onClick={() => setPage(p.page)}
                title={`Trang ${p.page}${hasMark ? ` · có vấn đề (${hasMark})` : ''}`}
              >
                <div className="rthumb-img-wrap">
                  <img
                    src={api.pageUrl(id, p.page, 0.3)}
                    alt=""
                    loading="lazy"
                    style={{ aspectRatio: `${p.width} / ${p.height}` }}
                  />
                  {hasMark && <span className={`mark-dot ${hasMark}`} />}
                </div>
                <span className="rthumb-lbl">{p.page}</span>
              </button>
            )
          })}
        </nav>

        <div className="page-box" ref={box} onScroll={onScroll}>
          {paper.pages.map(pp => {
            const here = ordered.filter(p => pinPage(p) === pp.page)
            const pageLevel = here.filter(p => !p.bbox)
            return (
              <div
                key={pp.page}
                ref={el => { pageEls.current[pp.page - 1] = el }}
                className="page"
                data-page={pp.page}
                style={{ aspectRatio: `${pp.width} / ${pp.height}`, width: `${zoom * 100}%`, maxWidth: `${780 * zoom}px` }}
              >
                <img src={api.pageUrl(id, pp.page, zoom > 1.2 ? 2.4 : 1.6)} alt={`Trang ${pp.page}`} loading="lazy" />
                <svg viewBox={`0 0 ${pp.width} ${pp.height}`} preserveAspectRatio="none">
                  {layout &&
                    (blocksByPage[pp.page] ?? []).map(b => (
                      <rect
                        key={b.id}
                        x={b.bbox[0] - 1}
                        y={b.bbox[1] - 1}
                        width={b.bbox[2] - b.bbox[0] + 2}
                        height={b.bbox[3] - b.bbox[1] + 2}
                        className="lblock"
                        style={{ stroke: LABEL_COLORS[b.label], fill: LABEL_COLORS[b.label] }}
                        onMouseEnter={() => setHover(b.id)}
                        onMouseLeave={() => setHover(null)}
                      />
                    ))}
                  {(() => {
                    // numbered badges sit in the left margin, level with their line; a short lead runs to the edge of
                    // the text block only, so nothing is drawn over the words besides the light evidence box
                    const textLeft = Math.min(...(blocksByPage[pp.page] ?? []).map(b => b.bbox[0]))
                    const placed: number[] = []
                    return here.filter(p => p.bbox).map((p, i) => {
                      const [x0, y0, x1, y1] = p.bbox!
                      const c = '#' + SEV_HEX[p.severity]   // same colors as the server-drawn evidence crops
                      const r = p.active ? 8 : 6.5
                      const cy = Math.max(r + 2, (y0 + y1) / 2)
                      const col = placed.filter(y => Math.abs(y - cy) < 2 * r + 1).length   // badges on the same line
                      placed.push(cy)
                      const edge = Number.isFinite(textLeft) ? Math.min(x0, textLeft) : x0
                      const cx = Math.max(r + 2, edge - 10 - r - col * (2 * r + 3))
                      return (
                        <g key={i} className={`pin ${p.active ? 'active' : ''} ${p.dim ? 'dim' : ''}`} onClick={p.onClick}>
                          {p.active && (
                            <rect className="pin-pulse" x={x0 - 3.5} y={y0 - 3.5} width={x1 - x0 + 7} height={y1 - y0 + 7}
                                  style={{ stroke: c }} rx={3} />
                          )}
                          {edge - 3 > cx + r && (
                            <line className="pin-lead" x1={cx + r} y1={cy} x2={edge - 3} y2={cy} style={{ stroke: c }} />
                          )}
                          <rect className="hit" x={x0 - 2} y={y0 - 2} width={x1 - x0 + 4} height={y1 - y0 + 4}
                                style={{ stroke: c, fill: c }} rx={2} />
                          <circle cx={cx} cy={cy} r={r} style={{ fill: c }} />
                          <text x={cx} y={cy + 3} textAnchor="middle">{p.no}</text>
                        </g>
                      )
                    })
                  })()}
                </svg>
                {pageLevel.length > 0 && (
                  <div className="page-flags" aria-label="Vấn đề toàn trang">
                    {pageLevel.map((p, i) => (
                      <button key={i} className={`flag ${p.severity} ${p.active ? 'active' : ''}`} onClick={p.onClick}
                              title={`Vấn đề toàn trang #${p.no}`}>#{p.no}</button>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {hovered && (
        <div className="hover-info">
          <i style={{ background: LABEL_COLORS[hovered.label] }} />
          <b className="mono">{hovered.label}</b>
          <span className="muted">{LABEL_DESC[hovered.label]}</span>
          <span className="muted">· độ tin cậy {(hovered.confidence * 100).toFixed(0)}% · cỡ {hovered.font_size} pt ·</span>
          <span className="clip">{hovered.text}</span>
        </div>
      )}
    </div>
  )
}
