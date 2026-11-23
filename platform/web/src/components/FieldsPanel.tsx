import type { ReactNode } from 'react'
import type { CompatLabel, FieldName, FieldPair, FieldReport, PairType, Severity } from '../types'

/** Consistency: all linked pairs across all 4 labels (INCOMPATIBLE / UNUSUAL / COMPATIBLE / UNKNOWN)
 *  and the paper's field card (Model 2 - FieldTagger). Clicking a pair or field name jumps to its location on the PDF. */
export const FIELD_VI: Record<FieldName, string> = {
  MODEL: 'Model', DATASET: 'Dataset', METRIC: 'Metric', OPTIMIZER: 'Optimizer', STAGE: 'Stage',
  HPARAM_NAME: 'Hyperparameter', HPARAM_VALUE: 'Giá trị hyperparameter', VALUE: 'Giá trị kết quả',
}

export const PAIR_TYPES: PairType[] = ['METRIC-VALUE', 'HPARAM', 'OPTIMIZER-HPARAM', 'DATASET-METRIC']

const PAIR_VI: Record<PairType, string> = {
  'METRIC-VALUE': 'Metric – Value',
  HPARAM: 'HParam',
  'OPTIMIZER-HPARAM': 'Optimizer – HParam',
  'DATASET-METRIC': 'Dataset – Metric',
}

export const LABELS: CompatLabel[] = ['INCOMPATIBLE', 'UNUSUAL', 'COMPATIBLE', 'UNKNOWN']

export const LABEL_ORDER: Record<CompatLabel, number> = {
  INCOMPATIBLE: 0, UNUSUAL: 1, COMPATIBLE: 2, UNKNOWN: 3,
}

const LABEL_META: Record<CompatLabel, { text: string; short: string; cls: string }> = {
  INCOMPATIBLE: { text: 'Incompatible', short: 'Incompatible', cls: 'error' },
  UNUSUAL: { text: 'Unusual', short: 'Unusual', cls: 'warning' },
  COMPATIBLE: { text: 'Compatible', short: 'Compatible', cls: 'ok' },
  UNKNOWN: { text: 'Unknown', short: 'Unknown', cls: 'neutral' },
}

const BY_VI: Record<FieldPair['by'], string> = {
  rule: 'Theo rule kiến thức',
  model: 'Theo Model 3 (SciBERT)',
  paper: 'Theo ngữ cảnh trong bài',
}

export const pairPinSeverity = (p: FieldPair): Severity =>
  p.label === 'INCOMPATIBLE' ? 'error' : p.label === 'UNUSUAL' ? 'warning' : 'info'

export interface Spot { field: FieldName; name: string; k: number }

export default function FieldsPanel({
  rep, allPairs, pairs, labelFilter, setLabelFilter, typeFilter, setTypeFilter, sel, onSelect, spot, onSpot,
}: {
  rep: FieldReport | null
  allPairs: FieldPair[]
  pairs: FieldPair[]
  labelFilter: 'FLAGGED' | 'ALL' | CompatLabel
  setLabelFilter: (v: 'FLAGGED' | 'ALL' | CompatLabel) => void
  typeFilter: 'ALL' | PairType
  setTypeFilter: (v: 'ALL' | PairType) => void
  sel: number
  onSelect: (i: number) => void
  spot: Spot | null
  onSpot: (field: FieldName, name: string) => void
}) {
  if (!rep) return <p className="muted small">Đang chạy Model 2 và Model 3…</p>
  if (!rep.available) return <div className="alert">Chưa chạy được model: {rep.reason || 'chưa cài model'}.</div>

  const card = rep.card
  const byLabel = (l: CompatLabel) => allPairs.filter(p => p.label === l && (typeFilter === 'ALL' || p.type === typeFilter)).length
  const flaggedCount = byLabel('INCOMPATIBLE') + byLabel('UNUSUAL')
  const byType = (t: PairType) => allPairs.filter(p =>
    p.type === t && (labelFilter === 'ALL'
      || (labelFilter === 'FLAGGED' ? (p.label === 'INCOMPATIBLE' || p.label === 'UNUSUAL') : p.label === labelFilter))
  ).length

  return (
    <div className="fields">
      {/* PRIMARY FILTER BAR: FLAGGED FIRST, THEN INDIVIDUAL LABELS & ALL */}
      <div className="pair-filters" aria-label="Lọc theo nhãn Model 3">
        <button
          className={`pf-chip pf-error ${labelFilter === 'FLAGGED' ? 'on' : ''}`}
          onClick={() => setLabelFilter('FLAGGED')}
        >
          <span className="pf-dot dot-error" />
          Cần xem lại <em>{flaggedCount}</em>
        </button>
        <button
          className={`pf-chip ${labelFilter === 'ALL' ? 'on' : ''}`}
          onClick={() => setLabelFilter('ALL')}
        >
          Tất cả <em>{allPairs.filter(p => typeFilter === 'ALL' || p.type === typeFilter).length}</em>
        </button>
        {LABELS.map(l => {
          const meta = LABEL_META[l]
          const n = byLabel(l)
          return (
            <button
              key={l}
              className={`pf-chip pf-${meta.cls} ${labelFilter === l ? 'on' : ''}`}
              onClick={() => setLabelFilter(labelFilter === l ? 'FLAGGED' : l)}
            >
              <span className={`pf-dot dot-${meta.cls}`} />
              {meta.short} <em>{n}</em>
            </button>
          )
        })}
      </div>

      {/* SECONDARY TYPE FILTER: SHOWN ONLY WHEN THERE ARE MULTIPLE PAIRS */}
      {pairs.length > 3 && (
        <div className="pair-filters pair-type-filters" aria-label="Lọc theo loại cặp ghép">
          <button
            className={`pf-chip ${typeFilter === 'ALL' ? 'on' : ''}`}
            onClick={() => setTypeFilter('ALL')}
          >
            Mọi loại cặp
          </button>
          {PAIR_TYPES.map(t => (
            <button
              key={t}
              className={`pf-chip ${typeFilter === t ? 'on' : ''}`}
              onClick={() => setTypeFilter(typeFilter === t ? 'ALL' : t)}
            >
              {PAIR_VI[t]} <em>{byType(t)}</em>
            </button>
          ))}
        </div>
      )}

      {/* PAIR LIST */}
      {pairs.length === 0 ? (
        <div className="empty-state">
          <span className="big">{allPairs.length === 0 ? '—' : '✓'}</span>
          <b>
            {allPairs.length === 0
              ? 'Chưa ghép được cặp trường nào trong bài'
              : labelFilter === 'FLAGGED'
              ? 'Không có cặp trường nào mâu thuẫn hoặc bất thường'
              : 'Không có cặp nào khớp bộ lọc'}
          </b>
          {labelFilter === 'FLAGGED' && allPairs.length > 0 && (
            <button
              type="button"
              className="btn ghost small"
              style={{ marginTop: 8 }}
              onClick={() => setLabelFilter('ALL')}
            >
              Xem toàn bộ {allPairs.length} cặp đã kiểm tra
            </button>
          )}
        </div>
      ) : (
        pairs.map((p, i) => {
          const open = i === sel
          const meta = LABEL_META[p.label]
          return (
            <article key={p.id} className={`icard ${meta.cls} ${open ? 'open' : ''}`}>
              <button className="icard-head" onClick={() => onSelect(open ? -1 : i)}>
                <span className={`no ${meta.cls}`}>{i + 1}</span>
                <span className="icard-main">
                  <span className="icard-kicker">
                    <span className={`lbl-tag lbl-${meta.cls}`}>{meta.text}</span>
                    {' · '}{PAIR_VI[p.type]} · trang {p.page}
                  </span>
                  <span className="icard-title">{p.a} ↔ {p.b}</span>
                </span>
              </button>
              {open && (
                <div className="ibody">
                  {p.message && <p className="msg">{p.message}</p>}
                  {p.why && (
                    <div className="guide-box">
                      <div className="guide-head">
                        <span>Giải thích</span>
                        <span className="guide-ref">{BY_VI[p.by]}</span>
                      </div>
                      <span className="guide-subhead">Vì sao</span>
                      <p className="guide-why">{p.why}</p>
                      {p.fix && <>
                        <span className="guide-subhead">Thế nào thì hợp lý</span>
                        <p className="guide-why">{p.fix}</p>
                      </>}
                    </div>
                  )}
                  {!p.why && (
                    <div className="pair-meta-row">
                      <span>Nguồn nhãn: <b>{BY_VI[p.by]}</b></span>
                      {p.section && <span>Mục: <b>{p.section}</b></span>}
                    </div>
                  )}
                  <p className="muted small">
                    <span className="guide-subhead">Câu trong bài</span>
                    {marked(p.sentence, p.a, p.b)}
                  </p>
                </div>
              )}
            </article>
          )
        })
      )}

      {card && (
        <details style={{ marginTop: 12, borderTop: '1px solid var(--line)', paddingTop: 10 }}>
          <summary style={{ cursor: 'pointer', fontSize: 12, fontWeight: 600, color: 'var(--muted)', userSelect: 'none' }}>
            Xem các field đã nhận diện (Model 2 – FieldTagger)
          </summary>
          <dl className="field-card" style={{ marginTop: 8 }}>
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
          </dl>
        </details>
      )}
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
