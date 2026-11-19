import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { ConsClaim, ConsFinding, ConsReport, JobResult, Severity, Verdict } from '../types'
import PageViewer, { type Pin } from './PageViewer'
import TableGrid from './TableGrid'

/** Module ② Consistency: numbers that disagree between Abstract, text and tables. The lecturer decides. */
const SEV: Record<ConsFinding['severity'], Severity> = { high: 'error', medium: 'warning', low: 'info' }
const VERDICT_VI = { contradiction: 'Mâu thuẫn', needs_review: 'Cần xem lại' } as const
const VERDICTS: { v: Verdict; label: string }[] = [
  { v: 'true_issue', label: 'Đúng là lỗi' }, { v: 'false_alarm', label: 'Báo nhầm' }, { v: 'unsure', label: 'Chưa chắc' }]

export default function ConsistencyTab({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<ConsReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [view, setView] = useState<'issues' | 'ok' | 'tables'>('issues')
  const [sel, setSel] = useState(0)
  const [claim, setClaim] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const [reviews, setReviews] = useState<Record<string, Verdict>>({})
  const [busy, setBusy] = useState(false)
  const [focus, setFocus] = useState<{ table_id: string; row: number; col: number } | null>(null)

  const load = () => api.consistency(id).then(r => { setRep(r); setErr(null) }).catch(e => setErr(String(e.message ?? e)))
  useEffect(() => { load() }, [id]) // eslint-disable-line react-hooks/exhaustive-deps
  const ftBusy = rep?.facttagger?.status === 'queued' || rep?.facttagger?.status === 'running'
  useEffect(() => {
    if (!ftBusy) return
    const t = window.setInterval(load, 3000)
    return () => window.clearInterval(t)
  }, [ftBusy, id]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    try { setReviews(JSON.parse(localStorage.getItem(`pg-cons-review-${id}`) || '{}')) } catch { setReviews({}) }
  }, [id])

  const findings = rep?.findings ?? []
  const f = findings[sel]
  const cur: ConsClaim | undefined = f?.claims.find(c => c.claim_id === claim) ?? f?.claims.find(c => c.is_outlier) ?? f?.claims[0]
  useEffect(() => { if (cur) setPage(cur.page) }, [cur])

  const pins: Pin[] = useMemo(() => {
    const out: Pin[] = []
    if (view === 'issues' && f) f.claims.forEach((c, k) => c.highlights.filter(h => h.page === page && h.bbox_pdf && (h.role === 'VALUE' || c === cur))
      .forEach(h => out.push({ no: k + 1, severity: h.role === 'VALUE' ? (c.is_outlier ? 'warning' : 'info') : 'info', bbox: h.bbox_pdf,
                               active: c === cur && h.role === 'VALUE', dim: c !== cur && h.role !== 'VALUE', onClick: () => setClaim(c.claim_id) })))
    return out
  }, [f, cur, page, view])
  const pageMarks: Record<number, Severity> = {}
  findings.forEach(x => x.claims.forEach(c => { pageMarks[c.page] ??= SEV[x.severity] }))

  if (err) return <div className="card pad"><div className="alert bad">{err}</div></div>
  if (!rep) return <div className="card pad muted">Đang đối chiếu số liệu giữa Abstract, thân bài và bảng…</div>
  if (rep.error || !rep.summary) return <div className="card pad"><div className="alert bad">Module lỗi: {rep.error}</div></div>
  const s = rep.summary
  const review = async (fp: string, v: Verdict) => {
    const nv = reviews[fp] === v ? null : v
    setReviews(r => { const n = { ...r }; if (nv) n[fp] = nv; else delete n[fp]
      try { localStorage.setItem(`pg-cons-review-${id}`, JSON.stringify(n)) } catch { /* storage off */ }
      return n })
  }
  const rerun = async () => { setBusy(true); await api.rerunConsistency(id).catch(() => {}); await load(); setBusy(false) }
  const upload = async (file?: File) => { if (!file) return; setBusy(true)
    await api.uploadFactTagger(id, file).catch(e => alert(e.message)); await load(); setBusy(false) }

  return (
    <div className="ws">
      <section className="ws-doc">
        <PageViewer id={id} paper={result.paper} page={page} setPage={setPage} pins={pins} pageMarks={pageMarks} />
      </section>
      <aside className="ws-side">
        <header className="side-head">
          <div className="side-score">
            <span className={`side-mark ${findings.length ? 'todo' : 'clean'}`}>{findings.length || '✓'}</span>
            <div>
              <b>{s.n_contradiction ? `${s.n_contradiction} mâu thuẫn số liệu` : findings.length ? 'Không có mâu thuẫn rõ ràng' : 'Số liệu khớp nhau'}</b>
              <span>{s.n_needs_review} cần xem lại · {s.n_supported}/{s.n_claims_checked} số trong câu khớp với bảng</span>
            </div>
          </div>
          <div className="seg3" role="tablist">
            <button className={view === 'issues' ? 'on' : ''} onClick={() => setView('issues')}>Không khớp <em>{findings.length}</em></button>
            <button className={view === 'ok' ? 'on' : ''} onClick={() => setView('ok')}>Đã khớp <em>{rep.supported.length}</em></button>
            <button className={view === 'tables' ? 'on' : ''} onClick={() => setView('tables')}>Bảng <em>{rep.tables.length}</em></button>
          </div>
        </header>
        <div className="side-body">
          <p className="side-note">Nguồn fact: <b>{rep.source !== 'rules' ? (rep.source === 'facttagger' ? 'FactTagger' : 'FactTagger + luật') : 'bộ trích xuất theo luật'}</b>.
            PaperGuard chỉ so các số cùng mô hình, metric, dataset; không kết luận “sai”, giảng viên quyết định.
            {ftBusy && <span><br />FactTagger đang phân tích bài này, kết quả sẽ tự cập nhật…</span>}
            {rep.warnings.map((w, i) => <span key={i}><br />⚠ {w}</span>)}</p>
          {view === 'issues' && findings.length === 0 && (
            <div className="empty-state"><span className="big">✓</span><b>Không thấy số liệu nào lệch nhau</b>
              <span className="muted small">Đã đối chiếu {s.n_claims_checked} số trong câu với {s.n_table_cells} ô bảng.</span></div>)}
          {view === 'issues' && findings.map((x, i) => {
            const open = i === sel
            return (
              <article key={x.finding_id} className={`icard ${SEV[x.severity]} ${open ? 'open' : ''}`}>
                <button className="icard-head" onClick={() => { setSel(open ? -1 : i); setClaim(null) }}>
                  <span className={`no ${SEV[x.severity]}`}>{i + 1}</span>
                  <span className="icard-main">
                    <span className="icard-kicker">{VERDICT_VI[x.verdict]} · tin cậy {Math.round(x.confidence * 100)}% · chênh {x.difference.label}</span>
                    <span className="icard-title">{x.title}</span>
                  </span>
                </button>
                {open && (
                  <div className="ibody">
                    <p className="msg">{x.message}</p>
                    <ul className="cons-claims">
                      {x.claims.map(c => (
                        <li key={c.claim_id} className={`${c.is_outlier ? 'outlier' : 'main'} ${c === cur ? 'on' : ''}`}>
                          <button onClick={() => { setClaim(c.claim_id); setPage(c.page) }}>
                            <b>{c.display}</b> · {c.location_label}
                            <span className="muted small"><br />{highlight(c)}</span>
                            {c.table?.table_id != null && c.table.row != null && (
                              <span className="small"><br /><a className="cell-link" onClick={e => { e.stopPropagation()
                                setFocus({ table_id: c.table!.table_id, row: c.table!.row, col: c.table!.col }); setView('tables') }}>
                                ▦ Xem ô R{c.table.row}·C{c.table.col} trong bảng</a></span>)}
                            {c.caveats.length > 0 && <span className="small"><br />{c.caveats.map(k => <i key={k} className="chip">{k}</i>)}</span>}
                          </button>
                        </li>))}
                    </ul>
                    {x.reasons.length > 0 && <p className="hint">{x.reasons.join(' · ')}</p>}
                    <div className="acts">
                      {VERDICTS.map(v => <button key={v.v} className={`b2 ${reviews[x.fingerprint] === v.v ? 'primary' : 'ghost'}`}
                                                 onClick={() => review(x.fingerprint, v.v)}>{v.label}</button>)}
                    </div>
                  </div>)}
              </article>)
          })}
          {view === 'ok' && <ul className="cons-ok">{rep.supported.map((r, i) => (
            <li key={i}><button onClick={() => setPage(r.text.page)}>✓ <b>{r.value}</b> {r.metric} · {r.model}
              <span className="muted small"><br />{r.text.location_label} ↔ {r.cell.location_label}</span></button></li>))}</ul>}
          {view === 'tables' && <TableGrid tables={rep.tables} onPage={setPage} focus={focus} />}
          <details className="cons-more">
            <summary>Chi tiết kỹ thuật & FactTagger</summary>
            <p className="muted small">Bảng đọc được: {rep.tables.map(t => `${t.label} (${t.cells_used} ô)`).join(', ') || 'không có'}.
              Bỏ qua: {Object.entries({ ...s.skipped, ...s.unresolved }).map(([k, v]) => `${k}: ${v}`).join(' · ') || '—'}</p>
            <p className="small"><a href={api.factTaggerInputUrl(id)}>Tải bảng từ (word table) làm đầu vào FactTagger</a></p>
            <label className="small">Nạp output FactTagger (<code>*_fact.json</code>): <input type="file" accept=".json" disabled={busy}
              onChange={e => upload(e.target.files?.[0])} /></label>
            <p><button className="b2 ghost" disabled={busy} onClick={rerun}>{busy ? 'Đang chạy…' : 'Chạy lại đối chiếu'}</button></p>
          </details>
        </div>
      </aside>
    </div>
  )
}

function highlight(c: ConsClaim) {
  const e = c.evidence
  if (!c.evidence_span) return e.slice(0, 220)
  const [a, b] = c.evidence_span
  const from = Math.max(0, a - 90)
  return <>{from > 0 ? '…' : ''}{e.slice(from, a)}<mark>{e.slice(a, b)}</mark>{e.slice(b, b + 110)}{b + 110 < e.length ? '…' : ''}</>
}
