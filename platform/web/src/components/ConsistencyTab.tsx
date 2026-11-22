import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { ConsReport, JobResult, Severity } from '../types'
import FieldsPanel, { fieldSeverity } from './FieldsPanel'
import PageViewer, { type Pin } from './PageViewer'

/** Module ② Consistency: Model 1 tags the fields of every sentence, Model 2 checks that the field pairs of a
 *  sentence fit together (metric–value, hyperparameter–value, optimizer–hyperparameter, dataset–metric).
 *  The lecturer decides. */
export default function ConsistencyTab({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<ConsReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [sel, setSel] = useState(0)
  const [page, setPage] = useState(1)
  const [busy, setBusy] = useState(false)

  const load = () => api.consistency(id).then(r => { setRep(r); setErr(null) }).catch(e => setErr(String(e.message ?? e)))
  useEffect(() => { setRep(null); setSel(0); load() }, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  const findings = useMemo(() => rep?.findings ?? [], [rep])
  const cur = findings[sel]
  useEffect(() => { if (cur) setPage(cur.page) }, [cur])

  const pins: Pin[] = useMemo(() => {
    const out: Pin[] = []
    findings.forEach((x, k) => x.boxes.filter(([p]) => p === page).forEach(([, bb]) => out.push({
      no: k + 1, severity: fieldSeverity(x), bbox: bb, active: k === sel, dim: k !== sel, onClick: () => setSel(k) })))
    return out
  }, [findings, page, sel])
  const pageMarks: Record<number, Severity> = {}
  findings.forEach(x => { pageMarks[x.page] ??= fieldSeverity(x) })

  if (err) return <div className="card pad"><div className="alert bad">{err}</div></div>
  if (!rep) return <div className="card pad muted">Đang chạy Model 1 (nhận diện trường) và Model 2 (kiểm tra cặp trường)…</div>
  if (rep.error) return <div className="card pad"><div className="alert bad">Module lỗi: {rep.error}</div></div>
  const inc = findings.filter(f => f.label === 'INCOMPATIBLE').length
  const rerun = async () => { setBusy(true); await api.rerunConsistency(id).catch(() => {}); await load(); setBusy(false) }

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
              <b>{!rep.available ? 'Chưa chạy được mô hình' : findings.length ? `${findings.length} cặp trường cần xem lại`
                : 'Các trường hợp nhau'}</b>
              <span>{inc} không hợp lệ · {findings.length - inc} bất thường · {rep.n_pairs ?? 0} cặp đã kiểm tra</span>
            </div>
          </div>
        </header>
        <div className="side-body">
          <FieldsPanel rep={rep} sel={sel} onSelect={setSel} />
          <details className="cons-more">
            <summary>Chi tiết kỹ thuật</summary>
            <p className="muted small">{rep.n_sentences ?? 0} câu · {rep.n_pairs ?? 0} cặp
              {rep.elapsed_ms != null ? ` · ${(rep.elapsed_ms / 1000).toFixed(1)} s` : ''}</p>
            <p><button className="b2 ghost" disabled={busy} onClick={rerun}>{busy ? 'Đang chạy…' : 'Chạy lại'}</button></p>
          </details>
        </div>
      </aside>
    </div>
  )
}
