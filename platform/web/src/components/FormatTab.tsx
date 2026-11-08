import { useEffect, useMemo, useState } from 'react'
import type { JobResult, RuleResult, Severity } from '../types'
import { buildIssues, useReview, type Issue } from '../issues'
import PageViewer, { type Pin } from './PageViewer'
import IssueBody from './IssueDetail'

type View = 'fix' | 'tips' | 'passed'
const SEV_TEXT = { error: 'Bắt buộc sửa', warning: 'Nên sửa', info: 'Gợi ý' } as const

export default function FormatTab({ id, result, focus }: { id: string; result: JobResult; focus?: string }) {
  const { format, paper } = result
  const issues = useMemo(() => buildIssues(format), [format])
  const core = issues.filter(i => !i.advisory)
  const tips = issues.filter(i => i.advisory)
  const { marks, set: mark } = useReview(id)
  const [view, setView] = useState<View>(core.length ? 'fix' : 'tips')
  const [selKey, setSelKey] = useState<string | null>(focus ?? core[0]?.key ?? null)
  const [occ, setOcc] = useState(0)
  const [page, setPage] = useState(1)

  const list = view === 'fix' ? core : view === 'tips' ? tips : []
  const sel = issues.find(i => i.key === selKey) ?? null
  const finding = sel?.findings[Math.min(occ, (sel?.findings.length ?? 1) - 1)]

  useEffect(() => {
    if (!focus) return
    if (focus.startsWith('view:')) { setView(focus.slice(5) as View); return }   // from the overview counters
    setSelKey(focus)
    const f = issues.find(i => i.key === focus)
    if (f) setView(f.advisory ? 'tips' : 'fix')
  }, [focus, issues])
  useEffect(() => {                       // jump to the page of the selected occurrence
    const e = finding?.evidence.find(x => x.page)
    if (e) setPage(e.page)
  }, [finding])
  useEffect(() => {                       // keep the open card in view when it is picked from the page
    if (selKey) document.getElementById(`issue-${selKey}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [selKey])

  const open = (i: Issue, k = 0) => { setSelKey(i.key); setOcc(k) }
  const toggle = (i: Issue) => { if (i.key === selKey) setSelKey(null); else open(i) }
  const next = () => {
    const rest = list.filter(i => i.key !== selKey && !marks[i.key])
    const after = rest.find(i => list.indexOf(i) > list.findIndex(x => x.key === selKey)) ?? rest[0]
    if (after) open(after); else setSelKey(null)
  }

  // pins: occurrences of the issues in the current list; the selected occurrence is drawn on top
  const pins: Pin[] = []
  list.forEach(i => i.findings.forEach((f, k) => f.evidence.forEach(e => {
    const same = e.page === page && !e.bbox ? pins.find(p => !p.bbox && p.no === i.no) : undefined
    if (same) { same.active ||= i.key === selKey && k === occ; return }
    if (e.page === page) pins.push({ no: i.no, severity: i.severity, bbox: e.bbox, active: i.key === selKey && k === occ,
                                     dim: !!marks[i.key] || (!!selKey && i.key !== selKey), onClick: () => open(i, k) })
  })))
  const pageMarks: Record<number, Severity> = {}
  ;[...list].reverse().forEach(i => { if (!marks[i.key]) i.pages.forEach(p => { pageMarks[p] = i.severity }) })

  const coreSum = format.summary.core
  const passed = format.rules.filter(r => r.status === 'pass' && r.tier !== 'advisory')
  const na = format.rules.filter(r => (r.status === 'not_applicable' || r.status === 'disabled') && r.tier !== 'advisory' && !r.owner)
  const skipped = format.rules.filter(r => r.status === 'disabled' && r.tier === 'advisory' && !r.owner)
  const owned = format.rules.filter(r => r.owner)
  const left = core.filter(i => !marks[i.key])
  const ordered = [...list.filter(i => !marks[i.key]), ...list.filter(i => marks[i.key])]

  return (
    <div className="ws">
      <section className="ws-doc">
        <PageViewer id={id} paper={paper} page={page} setPage={setPage} pins={pins} pageMarks={pageMarks} />
      </section>

      <aside className="ws-side">
        <header className="side-head">
          <div className="side-score">
            <span className={`side-mark ${left.length ? 'todo' : 'clean'}`} aria-hidden="true">{left.length ? left.length : '✓'}</span>
            <div>
              <b>{left.length === 0 ? 'Đúng định dạng LNCS' : `Còn ${left.length} lỗi cần sửa`}</b>
              <span>{coreSum ? `Đạt ${coreSum.pass}/${coreSum.applicable} yêu cầu bắt buộc` : `${format.summary.pass} yêu cầu đạt`}</span>
            </div>
          </div>
          <div className="seg3" role="tablist">
            <button className={view === 'fix' ? 'on' : ''} onClick={() => setView('fix')}>Cần sửa <em>{core.length}</em></button>
            <button className={view === 'tips' ? 'on' : ''} onClick={() => setView('tips')}>Gợi ý thêm <em>{tips.length}</em></button>
            <button className={view === 'passed' ? 'on' : ''} onClick={() => setView('passed')}>Đã đạt <em>{passed.length}</em></button>
          </div>
        </header>

        <div className="side-body">
          {format.rejected && <p className="side-note rejected"><b>Bài bị từ chối: không đúng mẫu Springer LNCS.</b> Cả bài được
            tính là sai định dạng, các mục khác không được kiểm tra tiếp.</p>}
          {view === 'tips' && tips.length > 0 &&
            <p className="side-note">Các mục dưới đây là gợi ý trình bày, <b>không bắt buộc</b>. Sửa nếu muốn bài gọn đẹp hơn.</p>}
          {view !== 'passed' && list.length === 0 && (
            <div className="empty-state">
              <span className="big">✓</span>
              <b>{view === 'fix' ? 'Không có lỗi định dạng bắt buộc' : 'Không có gợi ý nào'}</b>
              <span className="muted small">{view === 'fix' ? 'Bài đáp ứng các yêu cầu cốt lõi của template LNCS.' : 'Phần trình bày đã gọn.'}</span>
            </div>
          )}
          {view !== 'passed' && ordered.map(i => {
            const isOpen = i.key === selKey
            return (
              <article key={i.key} id={`issue-${i.key}`} className={`icard ${i.severity} ${isOpen ? 'open' : ''} ${marks[i.key] ? 'done' : ''}`}>
                <button className="icard-head" onClick={() => toggle(i)} aria-expanded={isOpen}>
                  <span className={`no ${i.severity}`}>{i.no}</span>
                  <span className="icard-main">
                    <span className="icard-kicker">{marks[i.key] ? (marks[i.key] === 'fixed' ? '✓ Đã sửa' : 'Đã bỏ qua') : SEV_TEXT[i.severity]}
                      <span> · {i.pages.length ? `trang ${i.pages.slice(0, 5).join(', ')}${i.pages.length > 5 ? '…' : ''}` : 'cả bài'}
                        {i.findings.length > 1 ? ` · ${i.findings.length} chỗ` : ''}</span></span>
                    <span className="icard-title">{i.rule.guide?.issue ?? i.rule.title}</span>
                    {!isOpen && <span className="icard-msg">{i.findings[0].message}</span>}
                  </span>
                  <span className="chev" aria-hidden="true"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 6l4 4 4-4" /></svg></span>
                </button>
                {isOpen && finding && (
                  <IssueBody id={id} issue={i} occ={occ} setOcc={setOcc} paper={paper} mark={marks[i.key]}
                             onMark={v => mark(i.key, v)} onNext={next} />
                )}
              </article>
            )
          })}
          {view === 'passed' && <PassedList id={id} rules={passed} na={na} skipped={skipped} owned={owned} cats={format.categories} />}
        </div>
      </aside>
    </div>
  )
}

function PassedList({ id, rules, na, skipped, owned, cats }: {
  id: string; rules: RuleResult[]; na: RuleResult[]; skipped: RuleResult[]; owned: RuleResult[]
  cats: Record<string, { name: string }>
}) {
  const [showSkipped, setShowSkipped] = useState(false)
  const groups = Object.entries(cats).map(([k, c]) => ({ name: c.name, rs: rules.filter(r => r.category === k) })).filter(g => g.rs.length)
  return (
    <div className="passed">
      {groups.map(g => (
        <section key={g.name}>
          <h4>{g.name}</h4>
          <ul>
            {g.rs.map(r => (
              <li key={r.rule_id} title={r.description}>
                <span className="ok-ico">✓</span>
                <span><b>{r.title}</b>{r.measured && <span className="m">{r.measured}</span>}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {na.length > 0 && (
        <section>
          <h4>Không áp dụng cho bài này</h4>
          <ul>{na.map(r => <li key={r.rule_id}><span className="na-ico">–</span><span><b>{r.title}</b><span className="m">{r.reason}</span></span></li>)}</ul>
        </section>
      )}
      {owned.length > 0 && (
        <section>
          <h4>Kiểm tra ở tab References</h4>
          <p className="mode-note">Trùng tài liệu, DOI và việc khớp trích dẫn với danh mục do module References kiểm tra
            (tra cứu trên Crossref, OpenAlex), nên Format không chấm lại để một lỗi không bị báo hai lần.{' '}
            <a href={`#/jobs/${id}/references`}>Mở tab References →</a></p>
          <ul>{owned.map(r => <li key={r.rule_id}><span className="na-ico">↗</span><span><b>{r.title}</b></span></li>)}
            <li><span className="na-ico">↗</span><span><b>Mọi tài liệu đều được trích dẫn</b></span></li>
            <li><span className="na-ico">↗</span><span><b>Mọi trích dẫn đều có trong danh mục</b></span></li></ul>
        </section>
      )}
      {skipped.length > 0 && (
        <section>
          <button className="more" onClick={() => setShowSkipped(!showSkipped)}>{showSkipped ? '▾' : '▸'} {skipped.length} chi tiết trình bày không kiểm tra ở chế độ tiêu chuẩn</button>
          {showSkipped && <>
            <p className="mode-note">Các chi tiết này không nằm trong bộ rule kiểm tra (nhiều bài đã được Springer xuất bản cũng không theo). Chọn “Kiểm tra nghiêm ngặt” khi tải bài lên nếu muốn soát cả các mục này.</p>
            <ul>{skipped.map(r => <li key={r.rule_id}><span className="na-ico">–</span><span><b>{r.title}</b></span></li>)}</ul>
          </>}
        </section>
      )}
    </div>
  )
}
