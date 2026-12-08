import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { JobResult, MemoryEvidence, MemoryMatch, MemoryMatchKind, MemoryReport, Severity } from '../types'
import PageViewer, { type Pin } from './PageViewer'
import '../styles/memory.css'

const KIND_VI: Record<MemoryMatchKind, { label: string; cls: string }> = {
  exact: { label: 'Trùng câu chữ', cls: 'bad' },
  high_overlap: { label: 'Trùng nội dung cao', cls: 'bad' },
  paraphrase: { label: 'Diễn đạt lại', cls: 'warn' },
  related: { label: 'Cùng chủ đề', cls: 'info' },
}

const SOURCE_VI: Record<string, string> = {
  train_corpus: 'Kho LNCS',
  submission: 'Bài đã nộp',
}

function safeUrl(value: string): string | undefined {
  try {
    const u = new URL(value)
    return ['https:', 'http:'].includes(u.protocol) ? u.href : undefined
  } catch {
    return undefined
  }
}

function sourceLink(match: MemoryMatch, page?: number): string | undefined {
  if (match.job_id && match.source_pdf_available) {
    const targetPage = Math.max(1, Math.floor(page ?? 1))
    return `/api/jobs/${encodeURIComponent(match.job_id)}/pdf#page=${targetPage}`
  }
  return safeUrl(match.source_url) ?? (match.doi ? safeUrl(`https://doi.org/${match.doi}`) : undefined)
}

/** Module ④ Paper Memory: Primary list shows matched papers (% + class); click a paper to expand overlapping evidence. */
export default function MemoryTab({ id, result }: { id: string; result: JobResult }) {
  return <MemoryWorkspace key={id} id={id} result={result} />
}

function MemoryWorkspace({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<MemoryReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [explainErrors, setExplainErrors] = useState<Record<string, string>>({})
  const [openId, setOpenId] = useState<string | null>(null)
  const [selEv, setSelEv] = useState(0)
  const [page, setPage] = useState(1)
  const alive = useRef(true)

  useEffect(() => {
    alive.current = true
    let stop = false
    if (result.format.rejected) return () => { stop = true; alive.current = false }
    api.memory(id).then(r => {
      if (!stop) setRep(r)
    }).catch(e => { if (!stop) setErr(String(e.message ?? e)) })
    return () => { stop = true; alive.current = false }
  }, [id, result.format.rejected])

  const allItems = useMemo(
    () => [...(rep?.matches ?? []), ...(rep?.local_alerts ?? []), ...(rep?.related ?? [])],
    [rep],
  )
  const opened: MemoryMatch | undefined = useMemo(
    () => (openId ? allItems.find(m => m.paper_id === openId) : undefined),
    [allItems, openId],
  )
  const activeEv: MemoryEvidence | undefined = opened?.evidence[selEv] ?? opened?.evidence[0]

  useEffect(() => {
    if (activeEv?.query_page) setPage(activeEv.query_page)
  }, [activeEv])

  const pins: Pin[] = useMemo(() => {
    if (!opened) return []
    return opened.evidence.flatMap((ev, k) => {
      if (!ev.query_bbox) return []
      const sev: Severity = ev.score >= 0.5 ? 'error' : ev.score >= 0.3 ? 'warning' : 'info'
      return [{
        no: k + 1, page: ev.query_page, severity: sev, bbox: ev.query_bbox,
        active: k === selEv, dim: k !== selEv, onClick: () => setSelEv(k),
      }]
    })
  }, [opened, selEv])

  const pageMarks: Record<number, Severity> = useMemo(() => {
    const m: Record<number, Severity> = {}
    ;(opened?.evidence ?? []).forEach(ev => {
      const sev: Severity = ev.score >= 0.5 ? 'error' : 'warning'
      if (m[ev.query_page] !== 'error') m[ev.query_page] = sev
    })
    return m
  }, [opened])

  const onToggleSave = async () => {
    if (!rep || busy) return
    setBusy('save'); setErr(null)
    try {
      if (rep.in_memory) await api.removeMemory(id)
      else await api.saveMemory(id)
      setRep(await api.memory(id))
    } catch (e) {
      setErr(String((e as Error).message ?? e))
    } finally {
      setBusy(null)
    }
  }

  const onRerun = async () => {
    if (busy) return
    setBusy('rerun'); setErr(null)
    try {
      const r = await api.rerunMemory(id)
      if (alive.current) { setRep(r); setOpenId(null); setSelEv(0); setExplainErrors({}) }
    } catch (e) {
      if (alive.current) setErr(String((e as Error).message ?? e))
    } finally {
      if (alive.current) setBusy(null)
    }
  }

  const onExplain = async (m: MemoryMatch, ev: MemoryEvidence) => {
    if (busy || !ev.evidence_id) return
    const key = `${m.paper_id}:${ev.evidence_id}`
    setBusy(`explain:${key}`)
    setExplainErrors(prev => ({ ...prev, [key]: '' }))
    try {
      const explanation = await api.explainMemory(id, m.paper_id, ev.evidence_id)
      if (alive.current) {
        setRep(prev => prev ? {
          ...prev,
          matches: prev.matches.map(x => x.paper_id === m.paper_id
            ? { ...x, evidence: x.evidence.map(item => item.evidence_id === ev.evidence_id ? { ...item, explanation } : item) }
            : x),
          local_alerts: prev.local_alerts?.map(x => x.paper_id === m.paper_id
            ? { ...x, evidence: x.evidence.map(item => item.evidence_id === ev.evidence_id ? { ...item, explanation } : item) }
            : x),
        } : prev)
      }
    } catch (e) {
      if (alive.current) setExplainErrors(prev => ({ ...prev, [key]: String((e as Error).message ?? e) }))
    } finally {
      if (alive.current) setBusy(null)
    }
  }

  if (err) return <div className="card pad"><div className="alert bad">{err}</div></div>
  if (result.format.rejected) {
    return (
      <div className="card pad">
        <div className="alert warn">
          <b>Paper Memory đã được bỏ qua:</b> {result.format.rejected.message}
        </div>
      </div>
    )
  }
  if (!rep) return <MemoryLoadingState />
  if (rep.skipped) {
    return (
      <div className="card pad">
        <div className="alert warn">
          <b>Paper Memory đã được bỏ qua</b> do bài bị từ chối ở bước kiểm tra trước đó.
        </div>
      </div>
    )
  }
  if (rep.error) return <div className="card pad"><div className="alert bad">Module lỗi: {rep.error}</div></div>

  const thresholdPct = Math.round((rep.threshold ?? 0.25) * 100)
  const semPct = Math.round((rep.semantic_threshold ?? 0.75) * 100)
  const localLexPct = Math.round((rep.local_lexical_threshold ?? 0.4) * 100)
  const nMatches = rep.matches.length
  const localAlerts = rep.local_alerts ?? []
  const nLocal = localAlerts.length
  const topMatch = rep.matches[0]
  const topLocal = localAlerts[0]
  const corpusPapers = rep.corpus?.papers ?? 0

  const togglePaper = (paperId: string) => {
    setOpenId(prev => (prev === paperId ? null : paperId))
    setSelEv(0)
  }

  return (
    <div className="ws">
      <section className="ws-doc">
        <PageViewer id={id} paper={result.paper} page={page} setPage={setPage} pins={pins} pageMarks={pageMarks} />
      </section>

      <aside className="ws-side">
        <header className="side-head mem-head">
          <div className="side-score">
            <span className={`side-mark ${nMatches || nLocal ? 'todo' : 'clean'}`}>{nMatches || nLocal || '✓'}</span>
            <div className="side-score-text">
              <b>
                {topMatch
                  ? `Phủ ${topMatch.similarity_pct.toFixed(1)}% cả bài · Lớp ${topMatch.batch || 'Chưa gắn lớp'}`
                  : topLocal
                  ? `Trùng cục bộ (${topLocal.similarity_pct.toFixed(1)}% cả bài) · Lớp ${topLocal.batch || 'Chưa gắn lớp'}`
                  : 'Không có dấu hiệu đạo văn'}
              </b>
              <span>
                {nMatches > 0 ? `${nMatches} bài ≥ ${thresholdPct}% cả bài · ` : nLocal > 0 ? `${nLocal} bài trùng cục bộ (< ${thresholdPct}% cả bài) · ` : ''}
                Kho {corpusPapers} bài ({rep.corpus?.chunks ?? 0} đoạn)
                {rep.elapsed_ms != null ? ` · ${(rep.elapsed_ms / 1000).toFixed(2)} s` : ''}
              </span>
            </div>
          </div>

          <div className="mem-actions">
            <button
              type="button"
              className={`btn small ${rep.in_memory ? 'ghost' : 'primary'}`}
              disabled={busy !== null}
              onClick={onToggleSave}
              title={rep.in_memory ? 'Gỡ bài này khỏi kho Paper Memory' : 'Lưu bài này vào kho Paper Memory để đối chiếu các bài sau'}
            >
              {busy === 'save' ? 'Đang xử lý…' : rep.in_memory ? '✓ Đã lưu Memory (Gỡ)' : '+ Lưu vào Memory'}
            </button>
            <button type="button" className="btn ghost small" disabled={busy !== null} onClick={onRerun}>
              {busy === 'rerun' ? 'Đang quét…' : 'Quét lại'}
            </button>
          </div>
        </header>

        <div className="side-body mem-body">
          <section>
            <div className="mem-sec-head">
              <b className="mem-sec-title">Tương đồng cao (≥ {thresholdPct}% cả bài)</b>
              {nMatches > 0 && <span className="mem-sec-hint">Bấm vào bài để xem đoạn trùng</span>}
            </div>

            {nMatches === 0 && nLocal === 0 ? (
              <div className="empty-state mem-empty">
                <span className="big">✓</span>
                <b>Không có dấu hiệu đạo văn</b>
                <span className="muted small">Không có bài nào đạt ngưỡng (đoạn khớp: Ngữ nghĩa &gt; {semPct}% hoặc Câu chữ &gt; {localLexPct}%) trong {corpusPapers} bài.</span>
              </div>
            ) : nMatches > 0 ? (
              <div className="mem-list">
                {rep.matches.map((m, idx) => (
                  <MatchAccordion
                    key={m.paper_id}
                    rank={idx + 1}
                    match={m}
                    isOpen={openId === m.paper_id}
                    selEv={selEv}
                    onToggle={() => togglePaper(m.paper_id)}
                    onPickEv={setSelEv}
                    highAlert
                    ragEnabled={!!rep.rag?.enabled}
                    busy={busy}
                    explainErrors={explainErrors}
                    onExplain={onExplain}
                  />
                ))}
              </div>
            ) : (
              <p className="muted small mem-note">Không có bài nào phủ ≥ {thresholdPct}% cả bài.</p>
            )}
          </section>

          {nLocal > 0 && (
            <section className="mem-sec-divider">
              <div className="mem-sec-head">
                <b className="mem-sec-title warn">
                  Trùng cục bộ (&lt; {thresholdPct}% cả bài)
                </b>
                <span className="mem-sec-hint">Ngữ nghĩa &gt; {semPct}% hoặc Câu chữ &gt; {localLexPct}%</span>
              </div>
              <div className="mem-list">
                {localAlerts.map((m, idx) => (
                  <MatchAccordion
                    key={m.paper_id}
                    rank={idx + 1}
                    match={m}
                    isOpen={openId === m.paper_id}
                    selEv={selEv}
                    onToggle={() => togglePaper(m.paper_id)}
                    onPickEv={setSelEv}
                    localAlert
                    ragEnabled={!!rep.rag?.enabled}
                    busy={busy}
                    explainErrors={explainErrors}
                    onExplain={onExplain}
                  />
                ))}
              </div>
            </section>
          )}

          {rep.related.length > 0 && (
            <details className="mem-sec-divider">
              <summary className="mem-details-summary">
                Xem {rep.related.length} bài gần nhất dưới ngưỡng {thresholdPct}% (tham khảo)
              </summary>
              <div className="mem-details-list">
                {rep.related.map((m, idx) => (
                  <MatchAccordion
                    key={m.paper_id}
                    rank={idx + 1}
                    match={m}
                    isOpen={openId === m.paper_id}
                    selEv={selEv}
                    onToggle={() => togglePaper(m.paper_id)}
                    onPickEv={setSelEv}
                    ragEnabled={false}
                    busy={busy}
                    explainErrors={explainErrors}
                  />
                ))}
              </div>
            </details>
          )}
        </div>
      </aside>
    </div>
  )
}

function MatchAccordion({ rank, match: m, isOpen, selEv, onToggle, onPickEv, highAlert, localAlert, ragEnabled, busy, explainErrors, onExplain }: {
  rank: number; match: MemoryMatch; isOpen: boolean; selEv: number
  onToggle: () => void; onPickEv: (k: number) => void; highAlert?: boolean; localAlert?: boolean
  ragEnabled: boolean; busy: string | null; explainErrors: Record<string, string>
  onExplain?: (m: MemoryMatch, ev: MemoryEvidence) => void
}) {
  const cardCls = highAlert ? 'error' : localAlert ? 'warning' : 'info'
  const pillCls = highAlert ? 'bad' : localAlert ? 'warn' : ''
  const srcHref = sourceLink(m)
  const canExplain = Boolean(onExplain && (highAlert || localAlert))
  return (
    <article className={`icard ${cardCls} ${isOpen ? 'open' : ''}`}>
      <button
        type="button"
        className="icard-head mem-card-head"
        onClick={onToggle}
        aria-expanded={isOpen}
      >
        <span className={`no ${cardCls}`}>{rank}</span>
        <span className="icard-main mem-card-main">
          <span className="icard-kicker mem-card-kicker">
            <span className={`count ${pillCls} mem-pct-pill`}>
              Phủ {m.similarity_pct.toFixed(1)}% cả bài ({m.matched_sections}/{m.total_sections} đoạn)
            </span>
            <span className={`chip ${pillCls} mem-class-chip`}>
              {highAlert || localAlert ? `Lớp ${m.batch || 'Chưa gắn lớp'}` : `Lớp ${m.batch || '—'}`}
            </span>
            <span className="muted mem-toggle-hint">
              {isOpen ? 'Thu gọn ▴' : `${m.evidence.length} đoạn ▾`}
            </span>
          </span>
          <span className="icard-title mem-card-title">{m.title}</span>
        </span>
      </button>

      {isOpen && (
        <div className="ibody mem-card-body">
          <div className="muted mem-meta-row">
            <span><b>{m.matched_sections}/{m.total_sections}</b> đoạn khớp</span>
            <span>· Semantic {m.semantic_pct.toFixed(0)}% · Lexical {m.lexical_pct.toFixed(0)}%</span>
            <span>· {SOURCE_VI[m.source] ?? m.source}{m.year ? ` (${m.year})` : ''}</span>
            {srcHref && (
              <a href={srcHref} target="_blank" rel="noopener noreferrer" className="mem-source-link">
                Mở bài gốc ↗
              </a>
            )}
          </div>

          {m.evidence_count != null && m.evidence_count > m.evidence.length && (
            <p className="muted small mem-ev-empty">
              Hiển thị {m.evidence.length}/{m.evidence_count} bằng chứng mạnh nhất.
            </p>
          )}

          {m.evidence.length === 0 ? (
            <p className="muted small mem-ev-empty">Không có đoạn đơn lẻ nào vượt ngưỡng hiển thị chi tiết.</p>
          ) : (
            <div className="mem-ev-list">
              {m.evidence.map((ev, k) => {
                const tag = KIND_VI[ev.kind] ?? KIND_VI.related
                const on = k === selEv
                const evKey = ev.evidence_id ? `${m.paper_id}:${ev.evidence_id}` : ''
                const evErr = evKey ? explainErrors[evKey] : ''
                const isExplaining = evKey !== '' && busy === `explain:${evKey}`
                const matchPageHref = m.source_pdf_available ? sourceLink(m, ev.match_page) : undefined
                return (
                  <div
                    key={ev.evidence_id ?? `${ev.query_heading}-${ev.match_heading}-${k}`}
                    onClick={() => onPickEv(k)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') onPickEv(k) }}
                    className={`mem-ev-card ${on ? 'on' : ''}`}
                  >
                    <div className="mem-ev-head">
                      <span className="mem-ev-title">
                        #{k + 1} · {ev.query_heading} <span className="muted">(tr. {ev.query_page})</span>
                      </span>
                      <span className="mem-ev-score-group">
                        <span className={`chip ${tag.cls} mem-ev-tag`}>{tag.label}</span>
                        <span className="tabular mem-ev-pct">
                          Ngữ nghĩa <b>{Math.round(ev.semantic * 100)}%</b> · Câu chữ <b>{Math.round(ev.lexical * 100)}%</b>
                        </span>
                      </span>
                    </div>
                    <div className="mem-ev-snippet">
                      <span className="muted">Bài nộp: </span>{ev.query_snippet}
                    </div>
                    <div className="mem-ev-match">
                      <span className="muted">
                        Lớp {m.batch || '—'} ({ev.match_heading},{' '}
                        {matchPageHref ? (
                          <a
                            href={matchPageHref}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mem-source-link"
                            onClick={e => e.stopPropagation()}
                          >
                            tr. {ev.match_page} ↗
                          </a>
                        ) : (
                          <>tr. {ev.match_page}</>
                        )}
                        ):{' '}
                      </span>
                      {ev.match_snippet}
                    </div>

                    {canExplain && ev.evidence_id && (
                      <section
                        className="mem-rag"
                        onClick={e => e.stopPropagation()}
                        onKeyDown={e => e.stopPropagation()}
                      >
                        <div className="mem-rag-head">
                          <span className="mem-rag-title">
                            {ev.explanation?.mode === 'evidence_fallback'
                              ? 'Bằng chứng dự phòng — chưa có giải thích AI'
                              : 'Giải thích AI'}
                          </span>
                        </div>
                        {evErr && <p className="alert warn" role="alert">{evErr}</p>}
                        {ev.explanation ? (
                          <>
                            {ev.explanation.warning && <p className="alert warn" role="status">{ev.explanation.warning}</p>}
                            <p>{ev.explanation.summary}</p>
                            {ev.explanation.claims.map((c, ci) => {
                              const ei = m.evidence.findIndex(item => item.evidence_id === c.evidence_id)
                              return (
                                <div className="mem-claim" key={ci}>
                                  {ei >= 0 && (
                                    <button
                                      type="button"
                                      className="btn small ghost"
                                      onClick={() => onPickEv(ei)}
                                    >
                                      Bằng chứng #{ei + 1}
                                    </button>
                                  )}
                                  <p>{c.explanation}</p>
                                  {c.query_quote && <blockquote>{c.query_quote}</blockquote>}
                                  {c.match_quote && <blockquote>{c.match_quote}</blockquote>}
                                </div>
                              )
                            })}
                            <p className="mem-rag-meta">
                              {ev.explanation.limitations} · {ev.explanation.model}
                            </p>
                            {ev.explanation.mode === 'evidence_fallback' && (
                              <div className="mem-rag-actions">
                                <button
                                  type="button"
                                  className="btn small"
                                  disabled={busy !== null || !ragEnabled}
                                  onClick={() => onExplain?.(m, ev)}
                                >
                                  {isExplaining ? 'Đang thử lại với AI…' : 'Thử lại với AI'}
                                </button>
                              </div>
                            )}
                          </>
                        ) : (
                          <div className="mem-rag-actions">
                            <button
                              type="button"
                              className="btn small"
                              disabled={busy !== null || !ragEnabled}
                              onClick={() => onExplain?.(m, ev)}
                            >
                              {isExplaining
                                ? 'Đang giải thích…'
                                : evErr
                                ? 'Thử giải thích lại'
                                : 'AI giải thích đoạn này'}
                            </button>
                            {!ragEnabled && (
                              <span className="small muted">Chưa cấu hình API giải thích.</span>
                            )}
                          </div>
                        )}
                      </section>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </article>
  )
}

const MEM_STEPS = [
  'Kiểm tra cache & kết nối kho Paper Memory (NumPy RAM / Qdrant)',
  'Mã hoá đoạn văn (BGE-small) & xác minh ngữ nghĩa (Cross-Encoder)',
  'Tổng hợp độ phủ từ & dẫn chứng theo trang PDF',
]

function MemoryLoadingState() {
  const [sec, setSec] = useState(0)
  useEffect(() => {
    const t0 = Date.now()
    const timer = window.setInterval(() => setSec((Date.now() - t0) / 1000), 250)
    return () => window.clearInterval(timer)
  }, [])
  const stepIdx = sec < 1.5 ? 0 : sec < 6 ? 1 : 2
  return (
    <div className="card mem-loading" role="status" aria-live="polite">
      <div className="mem-loading-head">
        <span className="mem-spinner" aria-hidden="true" />
        <span className="mem-loading-title">Đang đối chiếu với kho Paper Memory…</span>
        <span className="mem-loading-timer">{sec.toFixed(1)}s</span>
      </div>
      <ul className="mem-loading-steps">
        {MEM_STEPS.map((label, i) => (
          <li key={label} className={i < stepIdx ? 'done' : i === stepIdx ? 'active' : ''}>
            <span className="mem-step-dot" aria-hidden="true" />
            <span>{label}</span>
          </li>
        ))}
      </ul>
      {sec >= 8 && (
        <span className="muted small">
          Đang xử lý lần đầu hoặc chạy Cross-Encoder trên nhiều đoạn văn — hệ thống vẫn đang chạy bình thường.
        </span>
      )}
    </div>
  )
}
