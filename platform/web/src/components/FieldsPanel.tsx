import type { ReactNode } from 'react'
import type { FieldFinding, FieldName, FieldReport, PairType, Severity } from '../types'

/** Consistency v2: the paper's field card (Model 1) and field pairs that do not fit together (Model 2). */
export const FIELD_VI: Record<FieldName, string> = {
  MODEL: 'Mô hình', DATASET: 'Dataset', METRIC: 'Metric', OPTIMIZER: 'Optimizer', STAGE: 'Giai đoạn',
  HPARAM_NAME: 'Siêu tham số', HPARAM_VALUE: 'Giá trị siêu tham số', VALUE: 'Giá trị kết quả',
}
const PAIR_VI: Record<PairType, string> = {
  'METRIC-VALUE': 'Metric – giá trị', HPARAM: 'Siêu tham số – giá trị', 'OPTIMIZER-HPARAM': 'Optimizer – siêu tham số',
  'DATASET-METRIC': 'Dataset – metric',
}
const BY_VI = { rule: 'luật kiến thức', model: 'Model 2', paper: 'suy từ chính bài báo' } as const
export const fieldSeverity = (f: FieldFinding): Severity => (f.label === 'INCOMPATIBLE' ? 'error' : 'warning')

export default function FieldsPanel({ rep, sel, onSelect }: {
  rep: FieldReport | null; sel: number; onSelect: (i: number) => void
}) {
  if (!rep) return <p className="muted small">Đang chạy Model 1 và Model 2…</p>
  if (!rep.available) {
    return <div className="alert">Chưa chạy được phần kiểm tra trường: {rep.reason || 'chưa cài model'}.</div>
  }
  const card = rep.card
  const pairTypes = Object.entries(rep.by_type ?? {}) as [PairType, Record<string, number>][]
  return (
    <div className="fields">
      <p className="side-note">Model 1 nhận diện các trường trong từng câu; Model 2 kiểm tra từng cặp trường trong cùng câu có hợp
        nhau không. Đã xét {rep.n_pairs ?? 0} cặp trong {rep.n_sentences ?? 0} câu. Giảng viên là người quyết định.</p>

      {rep.findings.length === 0 && (
        <div className="empty-state"><span className="big">✓</span><b>Không thấy cặp trường nào bất thường</b>
          <span className="muted small">Các giá trị, siêu tham số và metric đều nằm trong khoảng hợp lệ.</span></div>)}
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
                <p className="muted small">{marked(f.sentence, f.a, f.b)}</p>
                <p className="hint">{f.section ? `Mục: ${f.section} · ` : ''}Kết luận bởi {BY_VI[f.by]}</p>
              </div>)}
          </article>)
      })}

      <h4 className="fields-h">Thẻ trường của bài</h4>
      {card && <dl className="field-card">
        {(Object.keys(FIELD_VI) as FieldName[]).map(k => (
          <div key={k}>
            <dt>{FIELD_VI[k]}</dt>
            <dd>{card[k] === 'NOT_MENTIONED'
              ? <span className="muted small">Không nhắc tới</span>
              : (card[k] as string[]).slice(0, 12).map(n => <i key={n} className="chip">{n}</i>)}</dd>
          </div>))}
      </dl>}

      {pairTypes.length > 0 && <details className="cons-more">
        <summary>Thống kê các cặp đã kiểm tra</summary>
        <ul className="muted small">{pairTypes.map(([t, c]) => (
          <li key={t}>{PAIR_VI[t]}: {Object.entries(c).map(([l, n]) => `${l.toLowerCase()} ${n}`).join(' · ') || '—'}</li>))}</ul>
      </details>}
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
