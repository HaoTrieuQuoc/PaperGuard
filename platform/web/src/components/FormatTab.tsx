import { useEffect, useMemo, useState } from 'react'
import type { JobResult, RuleResult, Severity } from '../types'
import { buildIssues, useReview, type Issue } from '../issues'
import PageViewer, { type Pin } from './PageViewer'
import IssueBody from './IssueDetail'

type View = 'fix' | 'tips' | 'passed'
const SEV_TEXT: Record<Severity, string> = {
  error: 'Bắt buộc sửa',
  warning: 'Nên sửa',
  info: 'Gợi ý',
}

export default function FormatTab({ id, result, focus }: { id: string; result: JobResult; focus?: string }) {
  const { format, paper } = result
  const issues = useMemo(() => buildIssues(format), [format])
  const core = issues.filter(i => !i.advisory)
  const tips = issues.filter(i => i.advisory)
  const { marks, set: mark } = useReview(id)
  const [view, setView] = useState<View>(core.length ? 'fix' : 'tips')
  const [selKey, setSelKey] = useState<string | null>(focus ?? null)
  const [occ, setOcc] = useState(0)
  const [page, setPage] = useState(1)
  const [catFilter, setCatFilter] = useState<string>('all')

  const list = useMemo(() => (view === 'fix' ? core : view === 'tips' ? tips : []), [view, core, tips])
  const sel = issues.find(i => i.key === selKey) ?? null
  const finding = sel?.findings[Math.min(occ, (sel?.findings.length ?? 1) - 1)]

  // Categories present in current view's issues
  const availableCats = useMemo(() => {
    const set = new Set(list.map(i => i.rule.category))
    return Array.from(set).map(catKey => ({
      key: catKey,
      name: format.categories[catKey]?.name ?? catKey,
      count: list.filter(i => i.rule.category === catKey).length,
    }))
  }, [list, format.categories])

  // Filter list by category if selected
  const filteredList = useMemo(() => {
    if (catFilter === 'all') return list
    return list.filter(i => i.rule.category === catFilter)
  }, [list, catFilter])

  // Reset category filter when switching views
  useEffect(() => {
    setCatFilter('all')
  }, [view])

  useEffect(() => {
    if (!focus) return
    if (focus.startsWith('view:')) {
      setView(focus.slice(5) as View)
      return
    }
    setSelKey(focus)
    const f = issues.find(i => i.key === focus)
    if (f) setView(f.advisory ? 'tips' : 'fix')
  }, [focus, issues])

  useEffect(() => {
    // Jump to the page of the selected occurrence
    const e = finding?.evidence.find(x => x.page)
    if (e && e.page) setPage(e.page)
  }, [finding])

  useEffect(() => {
    // Keep the open card in view when picked
    if (selKey) {
      document.getElementById(`issue-${selKey}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    }
  }, [selKey])

  const open = (i: Issue, k = 0) => {
    setSelKey(i.key)
    setOcc(k)
  }

  const toggle = (i: Issue) => {
    if (i.key === selKey) {
      setSelKey(null)
    } else {
      open(i)
    }
  }

  const next = () => {
    const rest = filteredList.filter(i => i.key !== selKey && !marks[i.key])
    const after = rest.find(i => filteredList.indexOf(i) > filteredList.findIndex(x => x.key === selKey)) ?? rest[0]
    if (after) {
      open(after)
    } else {
      setSelKey(null)
    }
  }

  // Ordered: active unmarked issues first, marked issues grouped at end
  const ordered = useMemo(() => {
    return [
      ...filteredList.filter(i => !marks[i.key]),
      ...filteredList.filter(i => marks[i.key]),
    ]
  }, [filteredList, marks])

  // J / K Keyboard shortcuts for quick navigation between issues
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) return
      if ((e.target as HTMLElement)?.isContentEditable) return
      if (e.ctrlKey || e.metaKey || e.altKey) return
      if (view === 'passed') return

      if (e.key === 'j' || e.key === 'J') {
        e.preventDefault()
        if (!ordered.length) return
        const idx = ordered.findIndex(i => i.key === selKey)
        const nextIdx = idx === -1 ? 0 : (idx + 1) % ordered.length
        const target = ordered[nextIdx]
        if (target) {
          open(target, 0)
          const el = document.getElementById(`issue-${target.key}`)
          el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
          el?.querySelector<HTMLElement>('button.icard-head')?.focus({ preventScroll: true })
        }
      } else if (e.key === 'k' || e.key === 'K') {
        e.preventDefault()
        if (!ordered.length) return
        const idx = ordered.findIndex(i => i.key === selKey)
        const prevIdx = idx === -1 ? ordered.length - 1 : (idx - 1 + ordered.length) % ordered.length
        const target = ordered[prevIdx]
        if (target) {
          open(target, 0)
          const el = document.getElementById(`issue-${target.key}`)
          el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
          el?.querySelector<HTMLElement>('button.icard-head')?.focus({ preventScroll: true })
        }
      } else if (e.key === 'Escape') {
        setSelKey(null)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [ordered, selKey, view])

  // Pins: occurrences of issues in the current list; selected occurrence is drawn on top
  const pins: Pin[] = []
  list.forEach(i =>
    i.findings.forEach((f, k) =>
      f.evidence.forEach(e => {
        // all pages: the viewer scrolls through the whole paper
        const same = !e.bbox ? pins.find(p => !p.bbox && p.no === i.no && p.page === e.page) : undefined
        if (same) {
          same.active ||= i.key === selKey && k === occ
          return
        }
        if (e.page) {
          pins.push({
            no: i.no,
            page: e.page,
            severity: i.severity,
            bbox: e.bbox,
            active: i.key === selKey && k === occ,
            dim: !!marks[i.key] || (!!selKey && i.key !== selKey),
            onClick: () => open(i, k),
          })
        }
      })
    )
  )

  const pageMarks: Record<number, Severity> = {}
  ;[...list].reverse().forEach(i => {
    if (!marks[i.key]) {
      i.pages.forEach(p => {
        pageMarks[p] = i.severity
      })
    }
  })

  const coreSum = format.summary.core
  const passed = format.rules.filter(r => r.status === 'pass' && r.tier !== 'advisory')
  const na = format.rules.filter(
    r => (r.status === 'not_applicable' || r.status === 'disabled') && r.tier !== 'advisory' && !r.owner
  )
  const skipped = format.rules.filter(r => r.status === 'disabled' && r.tier === 'advisory' && !r.owner)
  const owned = format.rules.filter(r => r.owner)
  const left = core.filter(i => !marks[i.key])

  return (
    <div className="ws">
      {/* Center PDF Canvas pane */}
      <section className="ws-doc" aria-label="Khung hiển thị tài liệu">
        <PageViewer
          id={id}
          paper={paper}
          page={page}
          setPage={setPage}
          pins={pins}
          pageMarks={pageMarks}
        />
      </section>

      {/* Right Editorial Issue Inspector pane */}
      <aside className="ws-side" aria-label="Bảng thanh tra định dạng">
        <header className="side-head">
          <div className="side-score">
            <span className={`side-mark ${left.length ? 'todo' : 'clean'}`} aria-hidden="true">
              {left.length ? left.length : '✓'}
            </span>
            <div className="side-score-text">
              <b>{left.length === 0 ? 'Đúng định dạng LNCS' : `Còn ${left.length} lỗi cần sửa`}</b>
              <span>
                {coreSum
                  ? `Đạt ${coreSum.pass}/${coreSum.applicable} yêu cầu bắt buộc`
                  : `${format.summary.pass} yêu cầu đạt`}
              </span>
            </div>
            <div className="side-head-hint" title="Sử dụng phím J / K để duyệt nhanh các lỗi">
              <kbd>J</kbd> <kbd>K</kbd> duyệt
            </div>
          </div>

          <div className="seg3" role="tablist">
            <button
              role="tab"
              aria-selected={view === 'fix'}
              className={view === 'fix' ? 'on' : ''}
              onClick={() => setView('fix')}
            >
              Cần sửa <em>{core.length}</em>
            </button>
            <button
              role="tab"
              aria-selected={view === 'tips'}
              className={view === 'tips' ? 'on' : ''}
              onClick={() => setView('tips')}
            >
              Gợi ý thêm <em>{tips.length}</em>
            </button>
            <button
              role="tab"
              aria-selected={view === 'passed'}
              className={view === 'passed' ? 'on' : ''}
              onClick={() => setView('passed')}
            >
              Đã đạt <em>{passed.length}</em>
            </button>
          </div>

          {/* Scannable Category Filter Chips (shown only when >= 4 issues) */}
          {view !== 'passed' && list.length >= 4 && availableCats.length > 1 && (
            <div className="cat-filter-rail" aria-label="Lọc theo nhóm yêu cầu">
              <button
                type="button"
                className={`cat-chip ${catFilter === 'all' ? 'on' : ''}`}
                onClick={() => setCatFilter('all')}
              >
                Tất cả <span>{list.length}</span>
              </button>
              {availableCats.map(cat => (
                <button
                  key={cat.key}
                  type="button"
                  className={`cat-chip ${catFilter === cat.key ? 'on' : ''}`}
                  onClick={() => setCatFilter(cat.key)}
                  title={cat.name}
                >
                  {cat.name} <span>{cat.count}</span>
                </button>
              ))}
            </div>
          )}
        </header>

        <div className="side-body">
          {format.rejected && (
            <div className="side-note rejected">
              <b>Bài không đúng mẫu Springer LNCS:</b> Cả bài được tính là sai định dạng, các mục khác
              không được kiểm tra tiếp để tránh kết quả dây chuyền.
            </div>
          )}
          {format.warnings?.map(w => (
            <div key={w.rule_id} className="side-note warn">
              <b>{w.message}</b> Phần chữ trên trang này không đọc được nên kết quả có thể thiếu.
            </div>
          ))}

          {view !== 'passed' && ordered.length === 0 && (
            <div className="empty-state">
              <span className="big">✓</span>
              <b>{view === 'fix' ? 'Không có lỗi định dạng bắt buộc' : 'Không có gợi ý nào'}</b>
            </div>
          )}

          {view !== 'passed' &&
            ordered.map(i => {
              const isOpen = i.key === selKey
              const isMarked = !!marks[i.key]
              const catName = format.categories[i.rule.category]?.name ?? i.rule.category
              return (
                <article
                  key={i.key}
                  id={`issue-${i.key}`}
                  className={`icard ${i.severity} ${isOpen ? 'open' : ''} ${isMarked ? 'done' : ''}`}
                >
                  <button
                    type="button"
                    className="icard-head"
                    onClick={() => toggle(i)}
                    aria-expanded={isOpen}
                  >
                    <span className={`no ${i.severity}`}>{i.no}</span>
                    <span className="icard-main">
                      <span className="icard-kicker">
                        <span className={`sev-badge ${i.severity}`}>
                          {isMarked
                            ? marks[i.key] === 'fixed'
                              ? '✓ Đã xác nhận'
                              : 'Đã bỏ qua'
                            : SEV_TEXT[i.severity]}
                        </span>
                        <span className="cat-badge">{catName}</span>
                        <span className="loc-badge">
                          · {i.pages.length ? `trang ${i.pages.slice(0, 4).join(', ')}${i.pages.length > 4 ? '…' : ''}` : 'cả bài'}
                          {i.findings.length > 1 ? ` · ${i.findings.length} vị trí` : ''}
                        </span>
                      </span>

                      <span className="icard-title">{i.rule.guide?.issue ?? i.rule.title}</span>

                      {!isOpen && <span className="icard-msg">{i.findings[0]?.message}</span>}
                    </span>

                    <span className="chev" aria-hidden="true">
                      <svg
                        viewBox="0 0 16 16"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="M4 6l4 4 4-4" />
                      </svg>
                    </span>
                  </button>

                  {isOpen && finding && (
                    <IssueBody
                      id={id}
                      issue={i}
                      occ={occ}
                      setOcc={setOcc}
                      paper={paper}
                      mark={marks[i.key]}
                      onMark={v => mark(i.key, v)}
                      onNext={next}
                      onJumpPage={p => setPage(p)}
                    />
                  )}
                </article>
              )
            })}

          {view === 'passed' && (
            <PassedList
              id={id}
              rules={passed}
              na={na}
              skipped={skipped}
              owned={owned}
              cats={format.categories}
            />
          )}
        </div>
      </aside>
    </div>
  )
}

function PassedList({
  id,
  rules,
  na,
  skipped,
  owned,
  cats,
}: {
  id: string
  rules: RuleResult[]
  na: RuleResult[]
  skipped: RuleResult[]
  owned: RuleResult[]
  cats: Record<string, { name: string }>
}) {
  const [showSkipped, setShowSkipped] = useState(false)
  const groups = Object.entries(cats)
    .map(([k, c]) => ({ name: c.name, rs: rules.filter(r => r.category === k) }))
    .filter(g => g.rs.length)

  return (
    <div className="passed">
      {groups.map(g => (
        <section key={g.name} className="passed-section">
          <h4>{g.name}</h4>
          <ul>
            {g.rs.map(r => (
              <li key={r.rule_id} title={r.description}>
                <span className="ok-ico">✓</span>
                <span className="passed-text">
                  <b>{r.title}</b>
                  {r.measured && <span className="m">{r.measured}</span>}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ))}

      {na.length > 0 && (
        <section className="passed-section na">
          <h4>Không áp dụng cho bài này</h4>
          <ul>
            {na.map(r => (
              <li key={r.rule_id}>
                <span className="na-ico">–</span>
                <span className="passed-text">
                  <b>{r.title}</b>
                  <span className="m">{r.reason}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {owned.length > 0 && (
        <section className="passed-section owned">
          <h4>Kiểm tra tại tab References</h4>
          <p className="mode-note">
            Tính toàn vẹn tài liệu tham khảo (DOI, Crossref, OpenAlex, trích dẫn) được xác minh độc lập
            trong tab References để tránh trùng lặp báo cáo.{' '}
            <a href={`#/jobs/${id}/references`}>Mở tab References →</a>
          </p>
          <ul>
            {owned.map(r => (
              <li key={r.rule_id}>
                <span className="na-ico">↗</span>
                <span className="passed-text">
                  <b>{r.title}</b>
                </span>
              </li>
            ))}
            <li>
              <span className="na-ico">↗</span>
              <span className="passed-text">
                <b>Mọi tài liệu đều được trích dẫn trong nội dung</b>
              </span>
            </li>
            <li>
              <span className="na-ico">↗</span>
              <span className="passed-text">
                <b>Mọi trích dẫn đều tồn tại trong danh mục tham khảo</b>
              </span>
            </li>
          </ul>
        </section>
      )}

      {skipped.length > 0 && (
        <section className="passed-section skipped">
          <button
            type="button"
            className="more"
            onClick={() => setShowSkipped(!showSkipped)}
          >
            {showSkipped ? '▾' : '▸'} {skipped.length} chi tiết trình bày không kiểm tra ở chế độ tiêu chuẩn
          </button>
          {showSkipped && (
            <>
              <p className="mode-note">
                Các quy định chi tiết này được kiểm tra khi chọn chế độ “Kiểm tra nghiêm ngặt”.
              </p>
              <ul>
                {skipped.map(r => (
                  <li key={r.rule_id}>
                    <span className="na-ico">–</span>
                    <span className="passed-text">
                      <b>{r.title}</b>
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}
    </div>
  )
}
