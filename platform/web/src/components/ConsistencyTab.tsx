import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { ConsReport, FieldName, JobResult, Severity } from '../types'
import FieldsPanel, { fieldSeverity, type Spot } from './FieldsPanel'
import PageViewer, { type Pin } from './PageViewer'

/** Module ② Consistency: Model 1 tags the fields of every sentence, Model 2 checks that the field pairs of a
 *  sentence fit together. The lecturer decides. */
export default function ConsistencyTab({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<ConsReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [sel, setSel] = useState(0)
  const [spot, setSpot] = useState<Spot | null>(null)     // a field name of the card shown on the PDF
  const [page, setPage] = useState(1)

  useEffect(() => {
    setRep(null); setSel(0); setSpot(null)
    api.consistency(id).then(r => { setRep(r); setErr(null) }).catch(e => setErr(String(e.message ?? e)))
  }, [id])

  const findings = useMemo(() => rep?.findings ?? [], [rep])
  const cur = sel >= 0 ? findings[sel] : undefined
  const spotLoc = spot ? rep?.locations?.[spot.field]?.[spot.name]?.[spot.k] : undefined
  useEffect(() => { if (cur) setPage(cur.page) }, [cur])
  useEffect(() => { if (spotLoc) setPage(spotLoc[0]) }, [spotLoc])

  const pins: Pin[] = useMemo(() => {
    const out: Pin[] = []
    findings.forEach((x, k) => x.boxes.forEach(([p, bb]) => out.push({
      no: k + 1, page: p, severity: fieldSeverity(x), bbox: bb, active: k === sel && !spot, dim: !!spot || k !== sel,
      onClick: () => { setSpot(null); setSel(k) } })))
    if (spotLoc) out.push({ no: '•', page: spotLoc[0], severity: 'info', bbox: spotLoc[1], active: true, dim: false,
                            onClick: () => {} })
    return out
  }, [findings, sel, spot, spotLoc])
  const pageMarks: Record<number, Severity> = {}
  findings.forEach(x => { pageMarks[x.page] ??= fieldSeverity(x) })

  if (err) return <div className="card pad"><div className="alert bad">{err}</div></div>
  if (!rep) return <div className="card pad muted">Đang chạy Model 1 và Model 2…</div>
  if (rep.error) return <div className="card pad"><div className="alert bad">Module lỗi: {rep.error}</div></div>
  const inc = findings.filter(f => f.label === 'INCOMPATIBLE').length

  // clicking the same name again goes to its next mention
  const onSpot = (field: FieldName, name: string) => {
    const n = rep.locations?.[field]?.[name]?.length ?? 0
    if (!n) return
    setSel(-1)
    setSpot(s => (s && s.field === field && s.name === name ? { field, name, k: (s.k + 1) % n } : { field, name, k: 0 }))
  }

  return (
    <div className="ws">
      <section className="ws-doc">
        <PageViewer id={id} paper={result.paper} page={page} setPage={setPage} pins={pins} pageMarks={pageMarks} />
      </section>
      <aside className="ws-side">
        <header className="side-head">
          <div className="side-score">
            <span className={`side-mark ${findings.length ? 'todo' : 'clean'}`}>{findings.length || '✓'}</span>
            <div className="side-score-text">
              <b>{!rep.available ? 'Chưa chạy được model' : findings.length ? `${findings.length} cặp field cần xem lại`
                : 'Các field đều hợp nhau'}</b>
              {findings.length > 0 && <span>{inc} không hợp lệ · {findings.length - inc} bất thường</span>}
            </div>
          </div>
        </header>
        <div className="side-body">
          <FieldsPanel rep={rep} sel={sel} onSelect={i => { setSpot(null); setSel(i) }} spot={spot} onSpot={onSpot} />
        </div>
      </aside>
    </div>
  )
}
