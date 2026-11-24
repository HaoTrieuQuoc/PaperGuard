import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { JobResult, MemoryEvidence, MemoryMatch, MemoryReport, Severity } from '../types'
import PageViewer, { type Pin } from './PageViewer'
import './memory.css'

const KIND = { exact: 'Trùng nguyên văn', high_overlap: 'Tương đồng nội dung', paraphrase: 'Tương đồng ngữ nghĩa', related: 'Liên quan' }
const pct = (v: number) => `${v.toFixed(1)}%`
function safeUrl(value: string): string | undefined {
  try { const u = new URL(value); return ['https:', 'http:'].includes(u.protocol) ? u.href : undefined } catch { return undefined }
}

function sourceLink(match: MemoryMatch, page?: number): string | undefined {
  if (match.job_id && match.source_pdf_available) {
    const targetPage = Math.max(1, Math.floor(page ?? 1))
    return `/api/jobs/${encodeURIComponent(match.job_id)}/pdf#page=${targetPage}`
  }
  return safeUrl(match.source_url) ?? (match.doi ? safeUrl(`https://doi.org/${match.doi}`) : undefined)
}

export default function MemoryTab({ id, result }: { id: string; result: JobResult }) {
  // Remount all request state when changing papers; old requests cannot populate another paper's tab.
  return <MemoryWorkspace key={id} id={id} result={result} />
}

function MemoryWorkspace({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<MemoryReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [explanationErrors, setExplanationErrors] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState<string | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)
  const [selected, setSelected] = useState(0)
  const [page, setPage] = useState(1)
  const alive = useRef(true)
  const pending = useRef(false)
  useEffect(() => {
    alive.current = true
    let cancelled = false
    api.memory(id).then(r => { if (!cancelled) setRep(r) }).catch(e => { if (!cancelled) setError(String(e.message)) })
    return () => { cancelled = true; alive.current = false }
  }, [id])
  const items = useMemo(() => [...(rep?.matches ?? []), ...(rep?.local_alerts ?? [])], [rep])
  const opened = items.find(m => m.paper_id === openId)
  const active = opened?.evidence[selected]
  useEffect(() => { if (active) setPage(active.query_page) }, [active])
  const pins: Pin[] = useMemo(() => (opened?.evidence ?? []).flatMap((e, i) => e.query_bbox ? [{
    no: i + 1, page: e.query_page, bbox: e.query_bbox, severity: 'warning' as Severity,
    active: i === selected, dim: i !== selected, onClick: () => setSelected(i),
  }] : []), [opened, selected])
  const marks = useMemo(() => Object.fromEntries((opened?.evidence ?? []).map(e => [e.query_page, 'warning' as Severity])), [opened])

  async function action(name: string, run: () => Promise<void>) {
    if (pending.current) return
    pending.current = true; setBusy(name); setError(null)
    try { await run() } catch (e) { if (alive.current) setError(String((e as Error).message)) }
    finally { pending.current = false; if (alive.current) setBusy(null) }
  }
  const refresh = async () => {
    const r = await api.rerunMemory(id)
    if (alive.current) { setRep(r); setOpenId(null); setSelected(0) }
  }
  const toggleSave = async () => {
    if (!rep) return
    if (rep.in_memory) await api.removeMemory(id)
    else await api.saveMemory(id)
    const r = await api.memory(id)
    if (alive.current) setRep(r)
  }
  const explain = async (m: MemoryMatch, e: MemoryEvidence) => {
    const requestKey = `${m.paper_id}:${e.evidence_id}`
    setExplanationErrors(errors => ({ ...errors, [requestKey]: '' }))
    try {
      const explanation = await api.explainMemory(id, m.paper_id, e.evidence_id)
      if (alive.current) setRep(r => r ? { ...r,
        matches: r.matches.map(x => x.paper_id === m.paper_id ? { ...x, evidence: x.evidence.map(ev => ev.evidence_id === e.evidence_id ? { ...ev, explanation } : ev) } : x),
        local_alerts: r.local_alerts?.map(x => x.paper_id === m.paper_id ? { ...x, evidence: x.evidence.map(ev => ev.evidence_id === e.evidence_id ? { ...ev, explanation } : ev) } : x),
      } : r)
    } catch (e) {
      if (alive.current) setExplanationErrors(errors => ({ ...errors, [requestKey]: String((e as Error).message) }))
    }
  }
  if (!rep) return <div className="card pad" role="status">
    {error ? <><p className="alert bad" role="alert">{error}</p><button className="btn" disabled={!!busy} onClick={() => action('rerun', refresh)}>Thử lại</button></>
      : 'AI đang đối chiếu nội dung với kho Memory…'}
  </div>
  const ready = rep.available && !rep.error
  const corpus = rep.corpus?.papers ?? 0
  const noText = rep.query_chunks === 0
  const title = !ready ? 'Chưa thể xác minh ngữ nghĩa'
    : !corpus ? 'Kho Memory chưa có bài đối chiếu'
    : noText ? 'Chưa đủ văn bản để đối chiếu'
    : items.length ? `${items.length} bài cần đối chiếu`
    : 'Chưa có đoạn vượt ngưỡng'
  return <div className="ws memory-workspace">
    <section className="ws-doc"><PageViewer id={id} paper={result.paper} page={page} setPage={setPage} pins={pins} pageMarks={marks} /></section>
    <aside className="ws-side">
      <header className="side-head memory-head">
        <span className="memory-eyebrow">PAPER MEMORY</span>
        <h2>{title}</h2>
        <p className="muted small">{corpus} bài trong kho
          {rep.elapsed_ms != null && ` · ${(rep.elapsed_ms / 1000).toFixed(2)} giây`}</p>
        <div className="memory-actions">
          <button className="btn small primary" disabled={!!busy || !ready || noText} onClick={() => action('save', toggleSave)}>
            {busy === 'save' ? 'Đang cập nhật kho…' : rep.in_memory ? 'Gỡ bài khỏi Memory' : '+ Lưu bài vào Memory'}
          </button>
          <button className="btn small ghost" disabled={!!busy} onClick={() => action('rerun', refresh)}>
            {busy === 'rerun' ? 'AI đang xác minh…' : 'Quét lại'}
          </button>
        </div>
      </header>
      <div className="side-body memory-body" aria-busy={!!busy}>
        {(error || rep.error) && <div className="alert bad" role="alert">{error || rep.error}</div>}
        {rep.warnings?.map(w => <div className="alert warn" key={w}>{w}</div>)}
        {ready && <>
          {renderGroup("Tương đồng cao", rep.matches)}
          {renderGroup("Tương đồng cục bộ", rep.local_alerts ?? [])}
          {!items.length && corpus > 0 && !noText && <div className="empty-state memory-empty">
            <b>Không có bằng chứng đạt ngưỡng</b>
            <span className="muted small">Chỉ áp dụng cho nội dung đã đọc được và các bài hiện có trong kho.</span>
          </div>}
          <details className="memory-method"><summary>Thông tin đối chiếu</summary>
            <p className="small muted">Ngưỡng ngữ nghĩa: {Math.round((rep.semantic_threshold ?? .5) * 100)}/100.
              Tỷ lệ khớp tính trên các đoạn được kiểm tra, không phải kết luận đạo văn.</p>
            <p className="small muted">AI giải thích chỉ dựa trên bằng chứng đã tìm được. Khi bấm nút, chỉ cặp đoạn được chọn được gửi tới
              {rep.rag?.provider === 'openrouter' ? ' OpenRouter và nhà cung cấp model được định tuyến.' : rep.rag?.provider === 'openai' ? ' OpenAI.' : ' Google Gemini; free tier có thể dùng nội dung để cải thiện sản phẩm.'}</p>
          </details>
        </>}
      </div>
    </aside>
  </div>

  function renderGroup(groupTitle: string, groupItems: MemoryMatch[]) {
    if (!groupItems.length) return null
    return <section className="memory-group"><h3>{groupTitle} <span className="muted">({groupItems.length})</span></h3>
      {groupItems.map(m => {
        const open = openId === m.paper_id
        const url = sourceLink(m)
        return <article className={`memory-card ${open ? 'is-open' : ''}`} key={m.paper_id}>
          <button className="memory-card-toggle" aria-expanded={open} onClick={() => { setOpenId(open ? null : m.paper_id); setSelected(0) }}>
            <span className="memory-card-metrics"><strong>{pct(m.similarity_pct)} văn bản khớp</strong><span>Ngữ nghĩa {m.semantic_pct.toFixed(0)}/100</span></span>
            <b>{m.title}</b>
            <span className="muted small">{m.batch || (m.source === 'train_corpus' ? 'Kho LNCS' : 'Bài đã lưu')} · {m.matched_sections}/{m.total_sections} đoạn {open ? '▴' : '▾'}</span>
          </button>
          {open && <div className="memory-card-content">
            <div className="memory-source-actions">
              {url ? <a className="btn small ghost" href={url} target="_blank" rel="noopener noreferrer">Mở bài gốc ↗</a>
                : <span className="small muted">Chưa có PDF hoặc liên kết bài gốc.</span>}
            </div>
            {m.evidence_count != null && m.evidence_count > m.evidence.length && <p className="small muted">Hiển thị {m.evidence.length}/{m.evidence_count} bằng chứng mạnh nhất.</p>}
            {m.evidence.map((e, i) => <div className={`memory-evidence ${selected === i ? 'active' : ''}`} key={e.evidence_id}>
              <button className="memory-evidence-select" aria-pressed={selected === i} onClick={() => setSelected(i)}>
                <b>#{i + 1} · {KIND[e.kind]}</b><span>Ngữ nghĩa {Math.round(e.semantic * 100)}/100</span>
              </button>
              <div className="memory-passages">
                <div><span className="memory-label">BÀI ĐANG XÉT · TRANG {e.query_page}</span><b>{e.query_heading}</b><p>{e.query_snippet}</p></div>
                <div><span className="memory-label">BÀI NGUỒN · {m.source_pdf_available
                  ? <a href={sourceLink(m, e.match_page)} target="_blank" rel="noopener noreferrer">TRANG {e.match_page} ↗</a>
                  : <>TRANG {e.match_page}</>}</span><b>{e.match_heading}</b><p>{e.match_snippet}</p></div>
              </div>

            <section className="memory-rag">
              <h4>{e.explanation?.mode === 'evidence_fallback' ? 'Bằng chứng dự phòng — chưa có giải thích AI' : 'Giải thích AI'}</h4>
              {explanationErrors[`${m.paper_id}:${e.evidence_id}`] && <p className="alert warn" role="alert">{explanationErrors[`${m.paper_id}:${e.evidence_id}`]}</p>}
              {e.explanation ? <>
                {e.explanation.warning && <p className="alert warn" role="status">{e.explanation.warning}</p>}
                <p>{e.explanation.summary}</p>
                {e.explanation.claims.map((c, i) => {
                  const ei = m.evidence.findIndex(e => e.evidence_id === c.evidence_id)
                  return <div className="memory-claim" key={i}>
                    <button className="btn small ghost" onClick={() => setSelected(Math.max(0, ei))}>Bằng chứng #{ei + 1}</button>
                    <p>{c.explanation}</p><blockquote>{c.query_quote}</blockquote><blockquote>{c.match_quote}</blockquote>
                  </div>
                })}
                <p className="muted small">{e.explanation.limitations} · {e.explanation.model}</p>
                {e.explanation.mode === 'evidence_fallback' && <button className="btn small" disabled={!!busy || !rep?.rag?.enabled}
                  onClick={() => action(`explain:${m.paper_id}:${e.evidence_id}`, () => explain(m, e))}>
                  {busy === `explain:${m.paper_id}:${e.evidence_id}` ? 'Đang thử lại với AI…' : 'Thử lại với AI'}
                </button>}
              </> : <>
                <button className="btn small" disabled={!!busy || !rep?.rag?.enabled} onClick={() => action(`explain:${m.paper_id}:${e.evidence_id}`, () => explain(m, e))}>
                  {busy === `explain:${m.paper_id}:${e.evidence_id}` ? 'Đang giải thích, có thể tự thử lại…' : explanationErrors[`${m.paper_id}:${e.evidence_id}`] ? 'Thử giải thích lại' : 'AI giải thích đoạn này'}
                </button>
                {!rep?.rag?.enabled && <p className="small muted">Chưa cấu hình API giải thích.</p>}
              </>}
            </section>
            </div>)}

          </div>}
        </article>
      })}
    </section>
  }
}
