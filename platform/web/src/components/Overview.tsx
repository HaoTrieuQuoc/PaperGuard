import { useEffect, useState } from 'react'
import { api } from '../api'
import type { JobResult, RefCounts, RefReport } from '../types'
import { LABEL_COLORS, LABEL_DESC, LABEL_ORDER, STAGE_VI } from '../labels'
import { buildIssues } from '../issues'

const SEV_TEXT = { error: 'Bắt buộc sửa', warning: 'Nên sửa', info: 'Gợi ý' } as const
const sec = (ms: number) => `${(ms / 1000).toFixed(1).replace('.', ',')} giây`

export default function Overview({ id, result, onGo }: { id: string; result: JobResult; onGo: (tab: string, rule?: string) => void }) {
  const { paper, format, timings: t } = result
  const issues = buildIssues(format)
  const todo = issues.filter(i => !i.advisory)
  const tips = issues.filter(i => i.advisory).length
  const nErr = todo.filter(i => i.severity === 'error').length
  const nWarn = todo.length - nErr
  const core = format.summary.core
  const [showTech, setShowTech] = useState(false)

  const passed = format.rules.filter(r => r.status === 'pass' && r.tier !== 'advisory').length
  const rejected = format.rejected
  const verdict = rejected
    ? { cls: 'bad', head: 'Bài không đúng mẫu Springer LNCS', text: `${rejected.message} Cả bài được tính là sai định dạng, PaperGuard không kiểm tra tiếp các mục khác.` }
    : nErr > 0
    ? { cls: 'bad', head: `Còn ${nErr} lỗi định dạng bắt buộc`, text: `Bài chưa đúng chuẩn Springer LNCS ở ${nErr} điểm bắt buộc${nWarn ? ` và ${nWarn} điểm nên sửa` : ''}.` }
    : nWarn > 0
      ? { cls: 'mid', head: 'Không có lỗi bắt buộc', text: `Còn ${nWarn} điểm nên sửa theo chuẩn Springer LNCS.` }
      : { cls: 'good', head: 'Đúng định dạng LNCS', text: 'Không phát hiện lỗi định dạng nào trong các yêu cầu bắt buộc.' }

  const figs = paper.captions.filter(c => c.kind === 'figure').length
  const tabs = paper.captions.filter(c => c.kind === 'table').length
  const lvl1 = paper.sections.filter(s => s.level === 1).length
  const lvl2 = paper.sections.filter(s => s.level === 2).length
  const found: { k: string; v: string; ok: boolean }[] = [
    { k: 'Tên bài', v: paper.front.title?.text ?? 'Không tìm thấy', ok: !!paper.front.title },
    { k: 'Tóm tắt (Abstract)', v: paper.front.abstract ? `${paper.front.abstract.n_words} từ` : 'Không có', ok: !!paper.front.abstract },
    { k: 'Từ khoá (Keywords)', v: paper.front.keywords?.items.length ? `${paper.front.keywords.items.length} từ khoá` : 'Không có', ok: !!paper.front.keywords?.items.length },
    { k: 'Các mục', v: `${lvl1} mục chính${lvl2 ? `, ${lvl2} mục con` : ''}`, ok: lvl1 > 0 },
    { k: 'Hình và bảng', v: `${figs} hình, ${tabs} bảng`, ok: true },
    { k: 'Công thức có đánh số', v: `${paper.equations.length}`, ok: true },
    { k: 'Tài liệu tham khảo', v: `${paper.references.entries.length} mục`, ok: paper.references.entries.length > 0 },
    { k: 'Cỡ chữ thân bài', v: paper.body.font_size ? `${Math.round(paper.body.font_size * 2) / 2} pt` : '—', ok: true },
  ]

  const counts: Record<string, number> = {}
  paper.blocks.forEach(b => { counts[b.label] = (counts[b.label] ?? 0) + 1 })
  const stages = [
    { k: STAGE_VI.parse, v: t.parse_ms, c: '#94a3b8' },
    { k: STAGE_VI.layout, v: t.layout_ms, c: '#6366f1' },
    { k: STAGE_VI.structure, v: t.structure_ms, c: '#0ea5e9' },
    { k: STAGE_VI.format, v: t.format_ms, c: '#10b981' },
  ]

  return (
    <div className="overview">
      <section className={`summary ${verdict.cls}`}>
        <header className="sum-head">
          <h2>{verdict.head}</h2>
          <p>{verdict.text}</p>
        </header>
        <div className="sum-grid">
          {rejected ? (
            <div className="sum-mod rejected">
              <div className="mod-head"><span className="mod-tag">① Format</span><span className="rej-chip">Bị từ chối</span></div>
              <p><b>Sai mẫu:</b> {rejected.message}</p>
              <button className="mod-go" onClick={() => onGo('format', todo[0]?.key)}>Xem vùng khoanh trên bài →</button>
            </div>
          ) : <div className="sum-mod">
            <div className="mod-head"><span className="mod-tag">① Format</span>
              <button className="mod-go" onClick={() => onGo('format', todo[0]?.key)}>Xem chi tiết →</button></div>
            <div className="stats">
              <button className="stat fix" onClick={() => onGo('format', 'view:fix')}>
                <b>{todo.length}</b><span>Cần sửa</span>
                <small>{todo.length ? `${nErr} bắt buộc · ${nWarn} nên sửa` : 'không còn lỗi'}</small>
              </button>
              <button className="stat tip" onClick={() => onGo('format', 'view:tips')}>
                <b>{tips}</b><span>Gợi ý thêm</span><small>trình bày, tuỳ chọn</small>
              </button>
              <button className="stat ok" onClick={() => onGo('format', 'view:passed')}>
                <b>{passed}</b><span>Đã đạt</span><small>{core ? `trên ${core.applicable} yêu cầu` : 'yêu cầu'}</small>
              </button>
            </div>
          </div>}
          {rejected ? (
            <div className="sum-mod soon">
              <div className="mod-head"><span className="mod-tag">③ References</span></div>
              <p>Không kiểm tra vì bài sai mẫu: thứ tự đọc của bài hai cột làm danh mục tài liệu bị đảo lộn.</p>
            </div>
          ) : <RefSummary id={id} onGo={() => onGo('references')} />}
          <div className="sum-mod soon">
            <div className="mod-head"><span className="mod-tag">② Consistency</span><span className="soon-chip">Sắp có</span></div>
            <p>Đối chiếu số liệu giữa văn bản, bảng và hình: số trong câu có khớp với bảng không, kết quả có bị nêu mâu thuẫn không.</p>
          </div>
        </div>
      </section>

      <div className="ov-grid two">
        <section className="card">
          <h3>Lỗi cần sửa</h3>
          {todo.length === 0 ? <p className="muted small">Không còn lỗi nào phải sửa.</p> : (
            <ol className="todo">
              {todo.slice(0, 6).map(i => (
                <li key={i.key}>
                  <button onClick={() => onGo('format', i.key)}>
                    <span className={`no ${i.severity}`}>{i.no}</span>
                    <span className="body"><b>{i.rule.guide?.issue ?? i.rule.title}</b>
                      <span className="muted small">{SEV_TEXT[i.severity]} · {i.pages.length ? `trang ${i.pages.slice(0, 5).join(', ')}` : 'cả bài'}
                        {i.findings.length > 1 ? ` · ${i.findings.length} chỗ` : ''}</span></span>
                    <span className="go">›</span>
                  </button>
                </li>
              ))}
            </ol>
          )}
        </section>

        <section className="card">
          <h3>Kết quả theo từng phần</h3>
          <div className="cat-list">
            {Object.entries(format.categories).map(([k, c]) => {
              const app = c.pass + c.fail
              if (!app) return null
              return (
                <button key={k} className={`cat-row ${c.fail ? 'has-fail' : ''}`} onClick={() => onGo('format')}>
                  <span className="cat-name">{c.name}</span>
                  <span className="bar"><span style={{ width: `${(c.pass / app) * 100}%` }} /></span>
                  <span className="cat-val">{c.fail ? `${c.fail} lỗi` : '✓ Đạt'}</span>
                </button>
              )
            })}
          </div>
        </section>
      </div>

      {!rejected && (  /* a wrong-template paper is read in the wrong order: its outline would only mislead */
      <div className="ov-grid two">
        <section className="card">
          <h3>PaperGuard đọc được gì từ bài</h3>
          <p className="card-sub">Nếu mục nào sai, có thể PaperGuard đọc nhầm, hãy kiểm tra lại PDF.</p>
          <ul className="found">
            {found.map(f => (
              <li key={f.k}><span className={f.ok ? 'ok-ico' : 'x-ico'}>{f.ok ? '✓' : '!'}</span>
                <span className="fk">{f.k}</span><span className="fv">{f.v}</span></li>
            ))}
          </ul>
        </section>

        <section className="card">
          <h3>Dàn ý bài</h3>
          <ol className="outline">
            {paper.sections.map(s => (
              <li key={s.id} className={`lvl${Math.min(s.level, 3)}`}>
                <span className="num">{s.number ?? '•'}</span><span className="ot">{s.title}</span><span className="pg">tr. {s.page}</span>
              </li>
            ))}
          </ol>
        </section>
      </div>
      )}

      <section className="card tech">
        <button className="tech-head" onClick={() => setShowTech(!showTech)} aria-expanded={showTech}>
          <span>
            <h3>Cách PaperGuard phân tích bài này</h3>
            <span className="card-sub">{t.pages} trang · {sec(t.total_ms)} · mô hình LayoutNet v2 gắn nhãn {paper.blocks.length} khối chữ</span>
          </span>
          <span className="tech-toggle">{showTech ? 'Thu gọn ▴' : 'Xem ▾'}</span>
        </button>
        {showTech && (
          <div className="tech-body">
            <div>
              <h4>Các bước xử lý</h4>
              <ol className="steps">
                {stages.map((s, i) => (
                  <li key={s.k}><span className="sn" style={{ background: s.c }}>{i + 1}</span><span>{s.k}</span><b>{sec(s.v)}</b></li>
                ))}
              </ol>
              <div className="stack">{stages.map(s => <span key={s.k} style={{ width: `${(s.v / t.total_ms) * 100}%`, background: s.c }} title={s.k} />)}</div>
            </div>
            <div>
              <h4>Nhãn bố cục (12 lớp của LayoutNet)</h4>
              <p className="card-sub">Mỗi khối chữ trên trang được gắn một nhãn. Các quy tắc kiểm tra dựa vào nhãn này để biết đâu là tên bài, đề mục, chú thích…</p>
              <table className="labels">
                <tbody>
                  {LABEL_ORDER.map(l => (
                    <tr key={l} className={counts[l] ? '' : 'zero'}>
                      <td><i style={{ background: LABEL_COLORS[l] }} /><code>{l}</code></td>
                      <td>{LABEL_DESC[l]}</td>
                      <td className="n">{counts[l] ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

/** Check References at a glance: a ring of verified / to review / web pages, live while the lookup runs. */
function RefSummary({ id, onGo }: { id: string; onGo: () => void }) {
  const [rep, setRep] = useState<RefReport | null>(null)
  useEffect(() => {
    let stop = false, timer: number | undefined
    const load = () => api.references(id).then(r => {
      if (stop) return
      setRep(r)
      if (r.online.status === 'pending' || r.online.status === 'running') timer = window.setTimeout(load, 1500)
    }).catch(() => {})
    load()
    return () => { stop = true; window.clearTimeout(timer) }
  }, [id])
  const head = <div className="mod-head"><span className="mod-tag">③ References</span>
    {rep?.entries.length ? <button className="mod-go" onClick={onGo}>Xem chi tiết →</button> : null}</div>
  if (!rep) return <div className="sum-mod">{head}<p className="muted small">Đang tải…</p></div>
  if (!rep.entries.length) return <div className="sum-mod">{head}<p className="muted small">Không đọc được danh mục tài liệu tham khảo.</p></div>
  const on = rep.online
  const running = on.status === 'pending' || on.status === 'running'
  const total = rep.entries.length
  const c = rep.summary.counts ?? fallbackCounts(rep)
  const unresolved = rep.citations.unresolved.length
  const parts = running
    ? [{ v: on.done, c: 'var(--st-ok)' }, { v: total - on.done, c: 'var(--line)' }]
    : [{ v: c.ok, c: 'var(--st-ok)' }, { v: c.problem, c: 'var(--error)' }, { v: c.web, c: 'var(--muted)' }, { v: c.pending, c: 'var(--line)' }]
  return (
    <div className="sum-mod">
      {head}
      <button className="ref-sum" onClick={onGo}>
        <Ring parts={parts} total={total} label={running ? `${on.done}/${total}` : `${c.ok}/${total}`} sub={running ? 'đang tra' : 'đạt'} />
        <ul className="ref-legend">
          {running ? <li><i style={{ background: 'var(--st-ok)' }} />Đang tra cứu {on.done}/{total} tài liệu…</li> : <>
            <li><i style={{ background: 'var(--st-ok)' }} /><b>{c.ok}</b> đạt: có thật, ghi đúng</li>
            <li><i style={{ background: 'var(--error)' }} /><b>{c.problem}</b> không đạt: sai hoặc không tìm thấy</li>
            {c.web > 0 && <li><i style={{ background: 'var(--muted)' }} /><b>{c.web}</b> trang web, dữ liệu</li>}
            {c.pending > 0 && <li><i style={{ background: 'var(--line)' }} /><b>{c.pending}</b> chưa tra được</li>}
            {c.uncited > 0 && <li className="cite"><b>{c.uncited}</b> tài liệu không được trích dẫn trong bài</li>}
            {unresolved > 0 && <li className="cite"><b>{unresolved}</b> chỗ trích dẫn không có trong danh mục</li>}
          </>}
        </ul>
      </button>
    </div>
  )
}

/** Reports made before the server counted buckets: same rule as references/checker.py outcome(). */
function fallbackCounts(rep: RefReport): RefCounts {
  const c: RefCounts = { ok: 0, problem: 0, web: 0, pending: 0, uncited: 0 }
  for (const e of rep.entries) {
    const web = e.flags.some(f => f.kind === 'web_resource')
    if (!e.cited_at.length) c.uncited++
    if (e.status === 'PENDING' || e.status === 'ERROR') c.pending++
    else if (e.flags.some(f => f.level !== 'info')) c.problem++
    else if (e.status === 'VERIFIED') c.ok++
    else if (e.status === 'NOT_FOUND' && web) c.web++
    else c.problem++
  }
  return c
}

function Ring({ parts, total, label, sub }: { parts: { v: number; c: string }[]; total: number; label: string; sub: string }) {
  const r = 34, c = 2 * Math.PI * r
  let off = 0
  return (
    <svg className="ring" viewBox="0 0 88 88" width="96" height="96" role="img" aria-label={`${label} ${sub}`}>
      <circle cx="44" cy="44" r={r} className="ring-track" />
      {parts.filter(p => p.v > 0).map((p, i) => {
        const len = (p.v / Math.max(total, 1)) * c
        const el = <circle key={i} cx="44" cy="44" r={r} fill="none" stroke={p.c} strokeWidth="10"
                           strokeDasharray={`${len} ${c - len}`} strokeDashoffset={-off} transform="rotate(-90 44 44)" />
        off += len
        return el
      })}
      <text x="44" y="45" textAnchor="middle" className="ring-num">{label}</text>
      <text x="44" y="60" textAnchor="middle" className="ring-sub">{sub}</text>
    </svg>
  )
}
