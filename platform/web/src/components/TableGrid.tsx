import { useEffect, useState } from 'react'
import type { ConsReport } from '../types'

type T = ConsReport['tables'][number]
const ROLE_VI: Record<string, string> = {
  metric: 'metric', aggregate_metric: 'metric tổng hợp', dataset_metric: 'dataset × metric', label: 'nhãn',
  method: 'phương pháp', baseline: 'baseline', ours: 'của tác giả', ablation: 'ablation', variant: 'biến thể'}

/** Each extracted table as a grid: click a value to see its row, its column and what PaperGuard read from them. */
export default function TableGrid({ tables, onPage, focus }: { tables: T[]; onPage: (p: number) => void
                                    focus?: { table_id: string; row: number; col: number } | null }) {
  const [ti, setTi] = useState(0)
  const [pick, setPick] = useState<{ r: number; c: number } | null>(null)
  useEffect(() => {                                  // a finding's cell: open its table, select it
    if (!focus) return
    const i = tables.findIndex(x => x.table_id === focus.table_id)
    if (i < 0) return
    setTi(i); onPage(tables[i].page)
    const g0 = tables[i].grid
    const r = g0 ? g0.rows.findIndex(x => x.row === focus.row) : -1
    setPick(r >= 0 ? { r, c: focus.col } : null)
    window.setTimeout(() => document.querySelector('.tgrid td.on')?.scrollIntoView({ block: 'center', inline: 'center' }), 50)
  }, [focus, tables]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!tables.length) return <p className="muted small">Không đọc được bảng nào.</p>
  const t = tables[Math.min(ti, tables.length - 1)]
  const g = t.grid
  const row = pick && g ? g.rows[pick.r] : null
  const col = pick && g ? g.columns[pick.c] : null
  const cell = row && pick ? row.cells[pick.c] : null
  return (
    <div className="tgrid">
      <div className="tgrid-tabs">
        {tables.map((x, i) => <button key={x.table_id} className={`b2 ${i === ti ? 'primary' : 'ghost'}`}
          onClick={() => { setTi(i); setPick(null); onPage(x.page) }}>{x.label}</button>)}
      </div>
      <p className="muted small">{t.caption} · trang {t.page} · {t.rows}×{t.cols}</p>
      {!g ? <p className="muted small">Báo cáo này được tạo trước khi có lưới bảng, hãy bấm “Chạy lại đối chiếu”.</p> : (
        <div className="tgrid-wrap">
          <table>
            <thead><tr><th className="rh">#</th><th className="rh">Hàng \ Cột</th>
              {g.columns.map(c => <th key={c.col} className={pick?.c === c.col ? 'hl' : ''} title={c.header.join(' › ')}>
                <span className="cidx">C{c.col}</span>{c.header.join(' › ') || '—'}</th>)}</tr></thead>
            <tbody>{g.rows.map((r, ri) => (
              <tr key={r.row} className={pick?.r === ri ? 'hl' : ''}>
                <th className="rh">R{r.row}</th>
                <th className="rh lbl" title={r.label}>{r.groups.length > 0 && <i className="muted">{r.groups.join(' › ')} › </i>}{r.label}</th>
                {r.cells.map((c, ci) => <td key={ci}
                  className={`${c?.used ? 'used' : ''} ${pick?.r === ri && pick?.c === ci ? 'on' : ''} ${c?.value == null ? 'txt' : ''}`}
                  title={c ? `Hàng R${r.row}: ${r.label}\nCột C${ci}: ${g.columns[ci].header.join(' › ')}` : ''}
                  onClick={() => c && setPick({ r: ri, c: ci })}>{c?.text ?? ''}</td>)}
              </tr>))}</tbody>
          </table>
        </div>)}
      {cell && row && col && (
        <dl className="tgrid-info">
          <dt>Giá trị</dt><dd><b>{cell.text}</b>{cell.used ? ' · đã dùng để đối chiếu' : ''}</dd>
          <dt>Hàng R{row.row}</dt><dd>{[...row.groups, row.label].join(' › ')}
            {row.role && <i className="chip">{ROLE_VI[row.role] ?? row.role}</i>}
            {row.model && <span className="muted small"><br />mô hình: {row.model}</span>}
            {row.variant && <span className="muted small"> · biến thể: {row.variant}</span>}
            {row.condition && <span className="muted small"> · điều kiện: {row.condition}</span>}</dd>
          <dt>Cột C{col.col}</dt><dd>{col.header.join(' › ') || '—'}
            {col.role && <i className="chip">{ROLE_VI[col.role] ?? col.role}</i>}
            {(col.metric || col.dataset) && <span className="muted small"><br />
              {col.metric && `metric: ${col.metric}`}{col.metric && col.dataset && ' · '}{col.dataset && `dataset: ${col.dataset}`}</span>}</dd>
        </dl>)}
    </div>
  )
}
