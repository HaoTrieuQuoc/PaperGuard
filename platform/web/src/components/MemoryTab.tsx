import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { JobResult, MemoryEvidence, MemoryMatch, MemoryMatchKind, MemoryReport, Severity } from '../types'
import PageViewer, { type Pin } from './PageViewer'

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

/** Module ④ Paper Memory: Primary list shows matched papers (% + class); click a paper to expand overlapping evidence. */
export default function MemoryTab({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<MemoryReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState<'save' | 'rerun' | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)
  const [selEv, setSelEv] = useState(0)
  const [page, setPage] = useState(1)

  useEffect(() => {
    let stop = false
    setRep(null); setErr(null); setOpenId(null); setSelEv(0)
    api.memory(id).then(r => {
      if (!stop) setRep(r)
    }).catch(e => { if (!stop) setErr(String(e.message ?? e)) })
    return () => { stop = true }
  }, [id])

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
      setRep(await api.rerunMemory(id))
      setOpenId(null); setSelEv(0)
    } catch (e) {
      setErr(String((e as Error).message ?? e))
    } finally {
      setBusy(null)
    }
  }

  if (err) return <div className="card pad"><div className="alert bad">{err}</div></div>
  if (!rep) return <div className="card pad muted">Đang đối chiếu với kho Paper Memory…</div>
  if (rep.error) return <div className="card pad"><div className="alert bad">Module lỗi: {rep.error}</div></div>

  const thresholdPct = Math.round((rep.threshold ?? 0.5) * 100)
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
        {/* PRIMARY VERDICT HEADER */}
        <header className="side-head" style={{ flexDirection: 'column', alignItems: 'stretch', gap: 10 }}>
          <div className="side-score">
            <span className={`side-mark ${nMatches || nLocal ? 'todo' : 'clean'}`}>{nMatches || nLocal || '✓'}</span>
            <div className="side-score-text">
              <b>
                {topMatch
                  ? `Giống ${topMatch.similarity_pct.toFixed(1)}% · Lớp ${topMatch.batch || 'Chưa gắn lớp'}`
                  : topLocal
                  ? `Cảnh báo trùng cục bộ (${(topLocal.max_lexical_pct ?? 0).toFixed(0)}%) · Lớp ${topLocal.batch || 'Chưa gắn lớp'}`
                  : 'Không có dấu hiệu đạo văn'}
              </b>
              <span>
                {nMatches > 0 ? `${nMatches} bài ≥ ${thresholdPct}% · ` : nLocal > 0 ? `${nLocal} bài trùng cục bộ (> ${localLexPct}% lexical) · ` : ''}
                Kho {corpusPapers} bài ({rep.corpus?.chunks ?? 0} đoạn)
                {rep.elapsed_ms != null ? ` · ${(rep.elapsed_ms / 1000).toFixed(2)} s` : ''}
              </span>
            </div>
          </div>

          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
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

        <div className="side-body" style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: 12 }}>
          {corpusPapers === 0 && (
            <div className="alert warn">
              Kho Paper Memory đang trống. Chạy <code>python platform/backend/scripts/build_memory_index.py</code> để nạp 640 bài train.
            </div>
          )}

          {/* PRIMARY: TOP-K MATCHES >= 50% (COMPACT ACCORDION LIST) */}
          <section>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 8 }}>
              <b style={{ fontSize: 12.5, color: 'var(--ink)' }}>
                Bài tương đồng cao (≥ {thresholdPct}%)
              </b>
              {nMatches > 0 && <span className="muted" style={{ fontSize: 11 }}>Bấm vào bài để xem đoạn trùng</span>}
            </div>

            {nMatches === 0 && nLocal === 0 ? (
              <div className="empty-state" style={{ padding: '20px 12px' }}>
                <span className="big">✓</span>
                <b>Không có dấu hiệu đạo văn</b>
                <span className="muted small">Không có bài nào đạt ≥ {thresholdPct}% hay trùng cục bộ &gt; {localLexPct}% trong {corpusPapers} bài.</span>
              </div>
            ) : nMatches > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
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
                  />
                ))}
              </div>
            ) : (
              <p className="muted small" style={{ margin: '2px 0 0' }}>Không có bài nào đạt tổng ≥ {thresholdPct}%.</p>
            )}
          </section>

          {/* LOCAL OVERLAP ALERTS (lexical > 40% on at least one section, overall < 50%) */}
          {nLocal > 0 && (
            <section style={{ borderTop: '1px solid var(--line)', paddingTop: 10 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 8 }}>
                <b style={{ fontSize: 12.5, color: 'var(--warning)' }}>
                  Cảnh báo trùng cục bộ (có mục trùng từ &gt; {localLexPct}%)
                </b>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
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
                  />
                ))}
              </div>
            </section>
          )}

          {/* SECONDARY: RELATED PAPERS < 50% (COLLAPSED BY DEFAULT) */}
          {rep.related.length > 0 && (
            <details style={{ borderTop: '1px solid var(--line)', paddingTop: 10 }}>
              <summary style={{ cursor: 'pointer', fontSize: 12, fontWeight: 600, color: 'var(--muted)', userSelect: 'none' }}>
                Xem {rep.related.length} bài gần nhất dưới ngưỡng {thresholdPct}% (tham khảo)
              </summary>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 8 }}>
                {rep.related.map((m, idx) => (
                  <MatchAccordion
                    key={m.paper_id}
                    rank={idx + 1}
                    match={m}
                    isOpen={openId === m.paper_id}
                    selEv={selEv}
                    onToggle={() => togglePaper(m.paper_id)}
                    onPickEv={setSelEv}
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

function MatchAccordion({ rank, match: m, isOpen, selEv, onToggle, onPickEv, highAlert, localAlert }: {
  rank: number; match: MemoryMatch; isOpen: boolean; selEv: number
  onToggle: () => void; onPickEv: (k: number) => void; highAlert?: boolean; localAlert?: boolean
}) {
  const cardCls = highAlert ? 'error' : localAlert ? 'warning' : 'info'
  const pillCls = highAlert ? 'bad' : localAlert ? 'warn' : ''
  return (
    <article className={`icard ${cardCls} ${isOpen ? 'open' : ''}`}>
      {/* COLLAPSED HEADER: ONLY PRIMARY INFO (RANK, % SIMILARITY, TITLE, CLASS) */}
      <button
        type="button"
        className="icard-head"
        onClick={onToggle}
        aria-expanded={isOpen}
        style={{ width: '100%', alignItems: 'flex-start' }}
      >
        <span className={`no ${cardCls}`}>{rank}</span>
        <span className="icard-main" style={{ minWidth: 0, flex: 1 }}>
          <span className="icard-kicker" style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span className={`count ${pillCls}`} style={{ fontSize: 11.5, padding: '1px 7px' }}>
              {localAlert ? `Trùng mục ${(m.max_lexical_pct ?? 0).toFixed(0)}%` : `Giống ${m.similarity_pct.toFixed(1)}%`}
            </span>
            <span className={`chip ${pillCls}`} style={{ fontSize: 10.5, padding: '1px 6px', fontWeight: 600 }}>
              {highAlert || localAlert ? `Lớp ${m.batch || 'Chưa gắn lớp'}` : `Lớp ${m.batch || '—'}`}
            </span>
            <span className="muted" style={{ marginLeft: 'auto', fontSize: 11 }}>
              {isOpen ? 'Thu gọn ▴' : `${m.evidence.length} đoạn ▾`}
            </span>
          </span>
          <span className="icard-title" style={{ marginTop: 3 }}>{m.title}</span>
        </span>
      </button>

      {/* SECONDARY DETAILS: EXPANDED ONLY WHEN CLICKED */}
      {isOpen && (
        <div className="ibody" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="muted" style={{ fontSize: 11.5, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <span><b>{m.matched_sections}/{m.total_sections}</b> đoạn khớp</span>
            <span>· Semantic {m.semantic_pct.toFixed(0)}% · Lexical {m.lexical_pct.toFixed(0)}%</span>
            <span>· {SOURCE_VI[m.source] ?? m.source}{m.year ? ` (${m.year})` : ''}</span>
            {m.source_url && (
              <a href={m.source_url} target="_blank" rel="noreferrer" style={{ color: 'var(--accent)', fontWeight: 600 }}>
                Mở bài gốc ↗
              </a>
            )}
          </div>

          {m.evidence.length === 0 ? (
            <p className="muted small" style={{ margin: 0 }}>Không có đoạn đơn lẻ nào vượt ngưỡng hiển thị chi tiết.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {m.evidence.map((ev, k) => {
                const tag = KIND_VI[ev.kind] ?? KIND_VI.related
                const on = k === selEv
                return (
                  <div
                    key={`${ev.query_heading}-${ev.match_heading}-${k}`}
                    onClick={() => onPickEv(k)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') onPickEv(k) }}
                    style={{
                      border: `1px solid ${on ? 'var(--accent)' : 'var(--line)'}`,
                      borderRadius: 8, padding: '8px 10px', cursor: 'pointer',
                      background: on ? 'color-mix(in srgb, var(--accent) 6%, var(--panel))' : 'var(--panel)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                      <span style={{ fontSize: 12, fontWeight: 600 }}>
                        #{k + 1} · {ev.query_heading} <span className="muted">(tr. {ev.query_page})</span>
                      </span>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                        <span className={`chip ${tag.cls}`} style={{ fontSize: 10.5, padding: '1px 6px' }}>{tag.label}</span>
                        <b className="tabular" style={{ fontSize: 11.5 }}>{Math.round(ev.score * 100)}%</b>
                      </span>
                    </div>
                    <div style={{ fontSize: 11.5, color: 'var(--ink2)', lineHeight: 1.45, marginBottom: 5 }}>
                      <span className="muted">Bài nộp: </span>{ev.query_snippet}
                    </div>
                    <div style={{ fontSize: 11.5, color: 'var(--ink2)', lineHeight: 1.45, paddingTop: 5, borderTop: '1px dashed var(--line)' }}>
                      <span className="muted">
                        Lớp {m.batch || '—'} ({ev.match_heading}, tr. {ev.match_page}):{' '}
                      </span>
                      {ev.match_snippet}
                    </div>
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
