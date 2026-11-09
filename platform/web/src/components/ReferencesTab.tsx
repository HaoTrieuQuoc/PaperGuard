import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { RefEntry, RefReport, RefStatus } from '../types'

const STATUS: Record<RefStatus, { label: string; hint: string }> = {
  VERIFIED: { label: 'Đã xác minh', hint: 'Tìm thấy đúng bài này.' },
  PARTIAL: { label: 'Lệch thông tin', hint: 'Tìm thấy bài này, nhưng vài thông tin khác với bản gốc.' },
  MISMATCH: { label: 'Không khớp', hint: 'Thông tin không khớp với bài tìm được: có thể ghi sai, hoặc tài liệu không có thật.' },
  NOT_FOUND: { label: 'Không tìm thấy', hint: 'Crossref và OpenAlex không có bài nào trùng tên. Hội thảo nhỏ, sách hay trang web thường không có trong hai nguồn này, nên hãy tự kiểm tra lại.' },
  PENDING: { label: 'Đang tra', hint: 'Đang tra cứu tài liệu này.' },
  ERROR: { label: 'Chưa tra được', hint: 'Không kết nối được nguồn học thuật cho tài liệu này.' },
}
const FIELDS: { key: string; label: string; yours: (e: RefEntry) => unknown; found: (e: RefEntry) => unknown }[] = [
  { key: 'Tên bài', label: 'Tên bài', yours: e => e.parsed.title, found: e => e.match?.title },
  { key: 'Tác giả', label: 'Tác giả', yours: e => e.parsed.authors.join(', '), found: e => short(e.match?.authors) },
  { key: 'Năm', label: 'Năm', yours: e => e.parsed.year, found: e => e.match?.year },
  { key: 'Nơi đăng', label: 'Nơi đăng', yours: e => e.parsed.venue, found: e => e.match?.venue },
  { key: 'DOI', label: 'DOI', yours: e => e.parsed.doi, found: e => e.match?.doi },
]
function short(a?: string[]) { return a ? a.slice(0, 8).join(', ') + (a.length > 8 ? ` và ${a.length - 8} người khác` : '') : null }

type Filter = 'attention' | 'all' | RefStatus

const isWeb = (e: RefEntry) => e.flags.some(f => f.kind === 'web_resource')

/** Everything except entries that fully pass (found, correct, cited): web pages and failed lookups included. */
function needsAttention(e: RefEntry) {
  if (e.status === 'PENDING' && e.cited_at.length && !e.flags.some(f => f.level !== 'info')) return false   // nothing found offline yet
  return e.status !== 'VERIFIED' || e.flags.some(f => f.level !== 'info') || e.cited_at.length === 0
}

function reason(e: RefEntry): string {
  const bad = e.flags.find(f => f.level === 'error') ?? e.flags.find(f => f.level === 'warning')
  if (bad) return bad.message
  if (e.diffs.length) return `Khác ở: ${e.diffs.map(d => d.field.toLowerCase()).join(', ')}.`
  if (e.cited_at.length === 0) return 'Không được trích dẫn trong bài.'
  if (e.status === 'VERIFIED' && e.match) return `Khớp với ${e.match.source}.`
  if (e.status === 'NOT_FOUND') return isWeb(e) ? 'Trang web / dữ liệu: không có trong nguồn học thuật, hãy mở link kiểm tra.' : 'Không có trong Crossref và OpenAlex.'
  return STATUS[e.status].hint
}

export default function ReferencesTab({ id }: { id: string }) {
  const [rep, setRep] = useState<RefReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [filter, setFilter] = useState<Filter>('attention')
  const [sel, setSel] = useState<number | null>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let stop = false, timer: number | undefined
    const load = async () => {
      try {
        const r = await api.references(id)
        if (stop) return
        setRep(r); setErr(null)
        if (r.online.status === 'pending' || r.online.status === 'running') timer = window.setTimeout(load, 900)
      } catch (e) { if (!stop) setErr(String((e as Error).message)) }
    }
    load()
    return () => { stop = true; window.clearTimeout(timer) }
  }, [id, tick])

  // numbered lists in number order (two-column pages or column breaks can scramble the reading order)
  const entries = useMemo(() => [...(rep?.entries ?? [])].sort((a, b) => a.number - b.number), [rep])
  const list = useMemo(() => entries.filter(e =>
    filter === 'all' ? true : filter === 'attention' ? needsAttention(e) : e.status === filter), [entries, filter])
  const [autoFiltered, setAutoFiltered] = useState(false)
  useEffect(() => {                                     // nothing to review once verified: show the whole list
    if (!rep || autoFiltered || rep.online.status === 'pending' || rep.online.status === 'running') return
    setAutoFiltered(true)
    if (filter === 'attention' && !rep.entries.some(needsAttention)) setFilter('all')
  }, [rep, autoFiltered, filter])
  useEffect(() => {                                     // keep a selection that is visible
    if (rep && (sel == null || !list.some(e => e.number === sel))) setSel(list[0]?.number ?? null)
  }, [rep, list, sel])

  if (err) return (
    <div className="card pad refs-empty">
      <h2>Chưa có kết quả References cho bài này</h2>
      {err.includes('không đúng mẫu')
        ? <p className="muted">{err}</p>
        : <><p className="muted">Bài được kiểm tra trước khi có module References. Tải lại file PDF ở trang chủ để kiểm tra cả phần tài liệu tham khảo.</p>
          <p className="hint">{err}</p></>}
    </div>
  )
  if (!rep) return <div className="card pad muted">Đang tải danh mục tài liệu…</div>
  if (!entries.length) return (
    <div className="card pad refs-empty">
      <h2>Không tìm thấy danh mục tài liệu tham khảo</h2>
      <p className="muted">PaperGuard không nhận ra mục References trong bài này, nên chưa có gì để đối chiếu.</p>
    </div>
  )

  const on = rep.online
  const running = on.status === 'pending' || on.status === 'running'
  const s = rep.summary.by_status
  const attention = entries.filter(needsAttention).length
  const problems = rep.citations.unresolved.length
  const uncited = rep.citations.uncited.length
  const bad = entries.filter(e => e.flags.some(f => f.level !== 'info') || (e.status !== 'PENDING' && e.status !== 'ERROR'
    && !(e.status === 'NOT_FOUND' && isWeb(e)) && e.status !== 'VERIFIED')).length
  const ok = entries.filter(e => e.status === 'VERIFIED' && !e.flags.some(f => f.level !== 'info')).length
  const web = entries.filter(e => e.status === 'NOT_FOUND' && isWeb(e) && !e.flags.some(f => f.level !== 'info')).length
  const current = entries.find(e => e.number === sel) ?? null
  const parts = [bad ? `${bad} tài liệu không đạt` : '', uncited ? `${uncited} tài liệu không được trích dẫn` : '',
    problems ? `${problems} trích dẫn không có trong danh mục` : ''].filter(Boolean)
  const headline = running ? `Đang tra cứu ${on.done}/${on.total} tài liệu`
    : on.status === 'offline' ? 'Chưa tra cứu được trực tuyến'
      : parts.length === 0 ? 'Mọi tài liệu đều đạt và được trích dẫn'
        : parts.join(' · ')

  return (
    <div className="refs">
      <section className="refs-head">
        <div className="refs-title">
          <h2>{headline}</h2>
          <p>
            {on.status === 'offline'
              ? <>{on.error || 'Không kết nối được Crossref và OpenAlex.'} Các kiểm tra trích dẫn bên dưới vẫn chạy offline.</>
              : <>{entries.length} tài liệu, tra trên Crossref và OpenAlex: <b>{ok}</b> đạt, <b>{bad}</b> không đạt
                {web ? <>, <b>{web}</b> trang web/dữ liệu</> : null}. Bài có {rep.citations.total} chỗ trích dẫn.</>}
          </p>
          {!running && <button className="b2 ghost" onClick={() => { api.reverify(id).then(() => setTick(t => t + 1)).catch(e => setErr(e.message)) }}>Tra cứu lại</button>}
        </div>
        {running && <div className="refs-progress" role="progressbar" aria-valuemin={0} aria-valuemax={on.total} aria-valuenow={on.done}>
          <span style={{ width: `${on.total ? (on.done / on.total) * 100 : 0}%` }} /></div>}
        <div className="refmap" aria-label="Bản đồ tài liệu theo số thứ tự">
          {entries.map(e => (
            <button key={e.number} className={`cell st-${e.status} ${e.cited_at.length ? '' : 'uncited'} ${e.number === sel ? 'on' : ''}`}
                    onClick={() => { setSel(e.number); if (!list.some(x => x.number === e.number)) setFilter('all') }}
                    title={`[${e.number}] ${STATUS[e.status].label}${e.cited_at.length ? '' : ', chưa được trích dẫn'}`}>
              {e.number}
            </button>
          ))}
        </div>
        <div className="ref-filters" role="tablist">
          <Chip on={filter === 'attention'} onClick={() => setFilter('attention')} n={attention}>Cần xem lại</Chip>
          <Chip on={filter === 'all'} onClick={() => setFilter('all')} n={entries.length}>Tất cả</Chip>
          {(['VERIFIED', 'PARTIAL', 'MISMATCH', 'NOT_FOUND'] as RefStatus[]).map(k => (
            <Chip key={k} st={k} on={filter === k} onClick={() => setFilter(k)} n={s[k]}>{STATUS[k].label}</Chip>
          ))}
          {s.ERROR > 0 && <Chip st="ERROR" on={filter === 'ERROR'} onClick={() => setFilter('ERROR')} n={s.ERROR}>{STATUS.ERROR.label}</Chip>}
        </div>
      </section>

      {(problems > 0 || rep.citations.uncited.length > 0 || rep.quality.duplicates.length > 0) && (
        <section className="cite-issues">
          {problems > 0 && (
            <div className="ci bad">
              <b>{problems} chỗ trích dẫn tới tài liệu không có trong danh mục</b>
              <ul>{rep.citations.unresolved.slice(0, 6).map((u, i) => (
                <li key={i}><span className="lbl">{u.label}</span> ở trang {u.page}: thiếu {u.missing.join(', ')}</li>))}</ul>
            </div>
          )}
          {rep.citations.uncited.length > 0 && (
            <div className="ci warn">
              <b>{rep.citations.uncited.length} tài liệu không được trích dẫn lần nào</b>
              <p>Số {rep.citations.uncited.join(', ')}. Mỗi tài liệu trong danh mục nên được nhắc ít nhất một lần trong bài.</p>
            </div>
          )}
          {rep.quality.duplicates.length > 0 && (
            <div className="ci warn">
              <b>{rep.quality.duplicates.length} cặp tài liệu bị lặp</b>
              <p>{rep.quality.duplicates.map(g => g.join(' và ')).join('; ')}.</p>
            </div>
          )}
        </section>
      )}

      <div className="refs-ws">
        <ol className="ref-list">
          {list.length === 0 && <li className="muted pad">Không có tài liệu nào trong nhóm này.</li>}
          {list.map(e => (
            <li key={e.number}>
              <button className={`ref-item st-${e.status} ${e.number === sel ? 'on' : ''}`} aria-current={e.number === sel}
                      onClick={() => {
                        setSel(e.number)
                        if (window.innerWidth <= 1100)            // stacked layout: the detail sits above the list
                          document.querySelector('.ref-detail')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                      }}>
                <span className="rnum">{e.number}</span>
                <span className="rbody">
                  <span className="rtext">{e.text.replace(/^\s*(\[\d+\]|\d+\.)\s*/, '')}</span>
                  <span className="rmeta"><span className={`rst st-${e.status}`}>{STATUS[e.status].label}</span>
                    <span className="rwhy">{reason(e)}</span></span>
                </span>
              </button>
            </li>
          ))}
        </ol>
        <aside className="ref-detail">{current ? <Detail id={id} e={current} /> : null}</aside>
      </div>

      <section className="refs-foot muted small">
        {rep.quality.recent_share != null && <span>{Math.round(rep.quality.recent_share * 100)}% tài liệu xuất bản trong {rep.quality.recent_window} năm trước bài ({rep.quality.paper_year}).</span>}
        {rep.quality.self_citations.length > 0 && <span>{rep.quality.self_citations.length} tài liệu có tác giả trùng với tác giả bài.</span>}
        {on.notes?.length ? <span>{on.notes.join('; ')}.</span> : null}
      </section>
    </div>
  )
}

function Chip({ on, onClick, n, st, children }: { on: boolean; onClick: () => void; n: number; st?: RefStatus; children: React.ReactNode }) {
  return <button role="tab" aria-selected={on} className={`rchip ${st ? `st-${st}` : ''} ${on ? 'on' : ''}`} onClick={onClick}>{children}<em>{n}</em></button>
}

function Detail({ id, e }: { id: string; e: RefEntry }) {
  const [cite, setCite] = useState<number | null>(null)
  useEffect(() => setCite(null), [e.number])
  const diff = new Set(e.diffs.map(d => d.field))
  const c = cite != null ? e.cited_at[cite] : null
  const q = encodeURIComponent(e.parsed.title || e.text.slice(0, 200))
  return (
    <div className={`rd st-${e.status}`}>
      <div className="rd-head">
        <span className={`rst big st-${e.status}`}>{STATUS[e.status].label}</span>
        <span className="muted small">Tài liệu số {e.number}, trang {e.page}</span>
      </div>
      <p className="rd-hint">{e.status === 'VERIFIED' && e.match ? `Tìm thấy đúng bài này trên ${e.match.source}.` : STATUS[e.status].hint}</p>

      <figure className="rd-crop">
        <img src={api.cropUrl(id, e.page, e.bbox, '4f46e5')} alt={`Tài liệu số ${e.number} trong bài`} />
      </figure>

      {e.match && (
        <table className="rd-compare">
          <thead><tr><th /><th>Bài ghi</th><th>{e.match.source} ghi</th></tr></thead>
          <tbody>
            {FIELDS.map(f => {
              const y = f.yours(e), fo = f.found(e)
              if (y == null && fo == null) return null
              return (
                <tr key={f.key} className={diff.has(f.key) ? 'diff' : ''}>
                  <th scope="row">{f.label}</th><td>{y == null || y === '' ? <i>không có</i> : String(y)}</td>
                  <td>{fo == null || fo === '' ? <i>không có</i> : String(fo)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      {e.match?.url && <a className="rd-link" href={e.match.url} target="_blank" rel="noreferrer">Mở bản gốc trên {e.match.source}</a>}
      {e.status === 'NOT_FOUND' && (
        <a className="rd-link" href={`https://scholar.google.com/scholar?q=${q}`} target="_blank" rel="noreferrer">Tự tìm trên Google Scholar</a>
      )}

      {e.flags.length > 0 && (
        <ul className="rd-flags">
          {e.flags.map((f, i) => (
            <li key={i} className={f.level}>{f.message}{f.link && <> <a href={f.link} target="_blank" rel="noreferrer">Xem</a></>}</li>
          ))}
        </ul>
      )}

      <div className="rd-cites">
        <h4>{e.cited_at.length ? `Được trích dẫn ${e.cited_at.length} lần` : 'Không được trích dẫn trong bài'}</h4>
        {e.cited_at.length > 0 && (
          <div className="cite-chips">
            {e.cited_at.map((x, i) => (
              <button key={i} className={cite === i ? 'on' : ''} onClick={() => setCite(cite === i ? null : i)}>Trang {x.page}</button>
            ))}
          </div>
        )}
        {c && <figure className="rd-crop small"><img src={api.cropUrl(id, c.page, c.bbox, '4f46e5')} alt={`Chỗ trích dẫn ở trang ${c.page}`} /></figure>}
      </div>
      {e.error && <p className="hint">{e.error}</p>}
    </div>
  )
}
