import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { CompatLabel, ConsReport, FieldName, FieldPair, JobResult, Severity } from '../types'
import FieldsPanel, { LABEL_ORDER, pairPinSeverity, type Spot } from './FieldsPanel'
import PageViewer, { type Pin } from './PageViewer'

/** Module ② Consistency: Model 2 (FieldTagger) tags fields per sentence, links pairs (METRIC-VALUE, HPARAM,
 *  OPTIMIZER-HPARAM, DATASET-METRIC), Model 3 (FieldCompat) labels every pair COMPATIBLE / UNUSUAL / INCOMPATIBLE / UNKNOWN. */
export default function ConsistencyTab({ id, result }: { id: string; result: JobResult }) {
  const [rep, setRep] = useState<ConsReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [labelFilter, setLabelFilter] = useState<'FLAGGED' | 'ALL' | CompatLabel>('FLAGGED')
  const [sel, setSel] = useState(-1)
  const [spot, setSpot] = useState<Spot | null>(null)
  const [page, setPage] = useState(1)

  useEffect(() => {
    setRep(null); setSel(-1); setSpot(null); setLabelFilter('FLAGGED')
    api.consistency(id).then(r => { setRep(r); setErr(null) }).catch(e => setErr(String(e.message ?? e)))
  }, [id])

  const allPairs: FieldPair[] = useMemo(() => {
    const raw = rep?.pairs ?? rep?.findings ?? []
    return [...raw].sort((a, b) => LABEL_ORDER[a.label] - LABEL_ORDER[b.label] || a.page - b.page)
  }, [rep])

  const shownPairs = useMemo(() => allPairs.filter(p =>
    labelFilter === 'ALL'
      || (labelFilter === 'FLAGGED' ? (p.label === 'INCOMPATIBLE' || p.label === 'UNUSUAL') : p.label === labelFilter)
  ), [allPairs, labelFilter])

  useEffect(() => {
    setSel(-1)
    setSpot(null)
  }, [labelFilter, rep])

  const cur = sel >= 0 ? shownPairs[sel] : undefined
  const spotLoc = spot ? rep?.locations?.[spot.field]?.[spot.name]?.[spot.k] : undefined
  useEffect(() => { if (cur) setPage(cur.page) }, [cur])
  useEffect(() => { if (spotLoc) setPage(spotLoc[0]) }, [spotLoc])

  const pins: Pin[] = useMemo(() => {
    const out: Pin[] = []
    shownPairs.forEach((x, k) => {
      const isActive = k === sel && !spot
      // Show all flagged pins, plus the active pin for COMPATIBLE / UNKNOWN so the PDF stays readable
      if (!isActive && x.label !== 'INCOMPATIBLE' && x.label !== 'UNUSUAL') return
      x.boxes.forEach(([p, bb]) => out.push({
        no: k + 1, page: p, severity: pairPinSeverity(x), bbox: bb, active: isActive, dim: !!spot || !isActive,
        onClick: () => { setSpot(null); setSel(k) },
      }))
    })
    if (spotLoc) out.push({ no: '•', page: spotLoc[0], severity: 'info', bbox: spotLoc[1], active: true, dim: false,
                            onClick: () => {} })
    return out
  }, [shownPairs, sel, spot, spotLoc])

  const pageMarks: Record<number, Severity> = {}
  allPairs.forEach(x => {
    if (x.label === 'INCOMPATIBLE') pageMarks[x.page] = 'error'
    else if (x.label === 'UNUSUAL' && pageMarks[x.page] !== 'error') pageMarks[x.page] = 'warning'
  })

  if (err) return <div className="card pad"><div className="alert bad">{err}</div></div>
  if (!rep) return <ConsistencyLoadingState />
  if (rep.error) return <div className="card pad"><div className="alert bad">Module lỗi: {rep.error}</div></div>

  const counts = {
    INCOMPATIBLE: rep.labels?.INCOMPATIBLE ?? allPairs.filter(p => p.label === 'INCOMPATIBLE').length,
    UNUSUAL: rep.labels?.UNUSUAL ?? allPairs.filter(p => p.label === 'UNUSUAL').length,
    COMPATIBLE: rep.labels?.COMPATIBLE ?? allPairs.filter(p => p.label === 'COMPATIBLE').length,
    UNKNOWN: rep.labels?.UNKNOWN ?? allPairs.filter(p => p.label === 'UNKNOWN').length,
  }
  const nFlagged = counts.INCOMPATIBLE + counts.UNUSUAL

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
            <span className={`side-mark ${nFlagged ? 'todo' : 'clean'}`}>{nFlagged || '✓'}</span>
            <div className="side-score-text">
              <b>{!rep.available ? 'Chưa chạy được model'
                : `${allPairs.length} cặp ghép · ${nFlagged ? `${nFlagged} cần xem lại` : 'không có lỗi'}`}</b>
              {rep.available && (
                <span>
                  {counts.INCOMPATIBLE} Incompatible · {counts.UNUSUAL} Unusual · {counts.COMPATIBLE} Compatible · {counts.UNKNOWN} Unknown
                </span>
              )}
            </div>
          </div>
        </header>
        <div className="side-body">
          <FieldsPanel
            rep={rep}
            allPairs={allPairs}
            pairs={shownPairs}
            labelFilter={labelFilter}
            setLabelFilter={setLabelFilter}
            sel={sel}
            onSelect={i => { setSpot(null); setSel(i) }}
            spot={spot}
            onSpot={onSpot}
          />
        </div>
      </aside>
    </div>
  )
}

function ConsistencyLoadingState() {
  const [sec, setSec] = useState(0)
  useEffect(() => {
    const t0 = Date.now()
    const timer = window.setInterval(() => setSec((Date.now() - t0) / 1000), 250)
    return () => window.clearInterval(timer)
  }, [])
  return (
    <div className="card mem-loading" role="status" aria-live="polite">
      <div className="mem-loading-head">
        <span className="mem-spinner" aria-hidden="true" />
        <span className="mem-loading-title">Đang chạy Model 2 (FieldTagger) và Model 3 (FieldCompat)…</span>
        <span className="mem-loading-timer">{sec.toFixed(1)}s</span>
      </div>
    </div>
  )
}
