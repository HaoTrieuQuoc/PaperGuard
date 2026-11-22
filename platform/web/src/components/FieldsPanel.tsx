import type { ReactNode } from 'react'
import type { FieldFinding, FieldName, FieldReport, PairType, Severity } from '../types'

/** Consistency: Model 2 findings and the paper's field card (Model 1). A field name jumps to its mentions. */
export const FIELD_VI: Record<FieldName, string> = {
  MODEL: 'Model', DATASET: 'Dataset', METRIC: 'Metric', OPTIMIZER: 'Optimizer', STAGE: 'Stage',
  HPARAM_NAME: 'Hyperparameter', HPARAM_VALUE: 'Giá trị hyperparameter', VALUE: 'Giá trị kết quả',
}
const PAIR_VI: Record<PairType, string> = {
  'METRIC-VALUE': 'Metric – giá trị', HPARAM: 'Hyperparameter – giá trị', 'OPTIMIZER-HPARAM': 'Optimizer – hyperparameter',
  'DATASET-METRIC': 'Dataset – metric',
}
const BY_VI: Record<FieldFinding['by'], string> = { rule: 'Theo rule kiến thức', model: 'Theo Model 2 (SciBERT)', paper: 'Theo ngữ cảnh trong bài' }

export const fieldSeverity = (f: FieldFinding): Severity => (f.label === 'INCOMPATIBLE' ? 'error' : 'warning')
export interface Spot { field: FieldName; name: string; k: number }

export default function FieldsPanel({ rep, sel, onSelect, spot, onSpot }: {
  rep: FieldReport | null; sel: number; onSelect: (i: number) => void
  spot: Spot | null; onSpot: (field: FieldName, name: string) => void
}) {
  if (!rep) return <p className="muted small">Đang chạy Model 1 và Model 2…</p>
  if (!rep.available) return <div className="alert">Chưa chạy được model: {rep.reason || 'chưa cài model'}.</div>
  const card = rep.card
  return (
    <div className="fields">
      {rep.findings.length === 0 && (
        <div className="empty-state"><span className="big">✓</span><b>Không có cặp field bất thường</b></div>)}
      {rep.findings.map((f, i) => {
        const open = i === sel
        const sev = fieldSeverity(f)
        return (
          <article key={f.id} className={`icard ${sev} ${open ? 'open' : ''}`}>
            <button className="icard-head" onClick={() => onSelect(open ? -1 : i)}>
              <span className={`no ${sev}`}>{i + 1}</span>
              <span className="icard-main">
                <span className="icard-kicker">{f.label === 'INCOMPATIBLE' ? 'Không hợp lệ' : 'Bất thường'} · {PAIR_VI[f.type]} · trang {f.page}</span>
                <span className="icard-title">{f.a} ↔ {f.b}</span>
              </span>
            </button>
            {open && (
              <div className="ibody">
                <p className="msg">{f.message}</p>
                {f.why && (
                  <div className="guide-box">
                    <div className="guide-head">
                      <span>Giải thích</span>
                      <span className="guide-ref">{BY_VI[f.by]}</span>
                    </div>
                    <span className="guide-subhead">Vì sao</span>
                    <p className="guide-why">{f.why}</p>
                    {f.fix && <>
                      <span className="guide-subhead">Thế nào thì hợp lý</span>
                      <p className="guide-why">{f.fix}</p>
                    </>}
                  </div>)}
                <p className="muted small"><span className="guide-subhead">Câu trong bài</span>{marked(f.sentence, f.a, f.b)}</p>
              </div>)}
          </article>)
      })}

      <h4 className="fields-h">Các field trong bài</h4>
      {card && <dl className="field-card">
        {(Object.keys(FIELD_VI) as FieldName[]).map(k => (
          <div key={k}>
            <dt>{FIELD_VI[k]}</dt>
            <dd>{card[k] === 'NOT_MENTIONED'
              ? <span className="muted small">Không nhắc tới</span>
              : (card[k] as string[]).slice(0, 12).map(n => {
                const locs = rep.locations?.[k]?.[n] ?? []
                const on = spot?.field === k && spot.name === n
                return (
                  <button key={n} className={`chip field-chip ${on ? 'on' : ''}`} disabled={!locs.length}
                          title={locs.length ? `${locs.length} lần trong bài${on ? ` · đang xem lần ${spot!.k + 1}` : ''}` : undefined}
                          onClick={() => onSpot(k, n)}>
                    {n}{locs.length > 1 && <em>{on ? `${spot!.k + 1}/${locs.length}` : locs.length}</em>}
                  </button>)
              })}</dd>
          </div>))}
      </dl>}
    </div>
  )
}

function marked(text: string, a: string, b: string) {
  const parts: ReactNode[] = []
  const spans = [a, b].map(x => ({ x, i: text.indexOf(x) })).filter(s => s.i >= 0).sort((p, q) => p.i - q.i)
  let at = 0
  spans.forEach((s, k) => {
    if (s.i < at) return
    parts.push(text.slice(at, s.i), <mark key={k}>{s.x}</mark>)
    at = s.i + s.x.length
  })
  parts.push(text.slice(at))
  return parts
}
