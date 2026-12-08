import { useMemo, useState } from 'react'
import { api } from '../../api'
import type { Job } from '../../types'
import { countDoneModules, useGradingMap } from '../../hooks/useGrading'
import { rejectionLabel } from '../../labels'

type Sort = 'new' | 'errors' | 'cons_issues' | 'memory_sim' | 'title' | 'ref_issues'
type StatusFilter = 'all' | 'errors' | 'cons_issues' | 'memory_match' | 'running' | 'clean' | 'ref_issues' | 'graded' | 'ungraded'

const CheckStrokeIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M20 6 9 17l-5-5" />
  </svg>
)

const ShieldCheckIcon = () => (
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />
    <path d="m9 12 2 2 4-4" />
  </svg>
)

/** The class ledger: search, filters, sort, export, delete, one row per submission. */
export default function SubmissionLedger({ jobs, batches, show, setShow, refresh }: {
  jobs: Job[]
  batches: string[]
  show: string                    // batch filter ('' = all)
  setShow: (b: string) => void
  refresh: () => void
}) {
  const [q, setQ] = useState('')
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [sort, setSort] = useState<Sort>('new')
  const [retryingId, setRetryingId] = useState<string | null>(null)
  const gradingMap = useGradingMap()

  async function retry(id: string) {
    setRetryingId(id)
    try {
      await api.retry(id)
      refresh()
    } catch (e) {
      alert((e as Error).message)
    } finally {
      setRetryingId(null)
    }
  }

  async function remove(id: string) {
    if (!confirm('Xoá bài này và toàn bộ kết quả kiểm tra? Thao tác không thể hoàn tác.')) return
    await api.remove(id).catch(e => alert(e.message))
    refresh()
  }

  async function removeAll() {
    if (!confirm(`Xoá cả ${jobs.length} bài và toàn bộ kết quả kiểm tra? Thao tác không thể hoàn tác.`)) return
    const r = await api.removeAll().catch(e => { alert(e.message); return null })
    if (r?.kept.length) {
      alert(`Đã xoá ${r.deleted} bài. ${r.kept.length} bài đang chạy được giữ lại, sẽ xoá sau khi hoàn tất.`)
    }
    refresh()
  }

  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase()
    const list = jobs.filter(j => {
      // 1. Batch filter ('' = all, '__none__' = no class)
      if (show === '__none__') {
        if (j.batch?.trim()) return false
      } else if (show && j.batch !== show) {
        return false
      }

      // 2. Search query filter
      if (needle) {
        const matches = [
          j.summary?.title,
          j.file_name,
          j.batch,
          ...(j.summary?.authors ?? []),
        ].some(v => v?.toLowerCase().includes(needle))
        if (!matches) return false
      }

      // 3. Status filter
      if (statusFilter === 'errors') {
        const hasErr = j.summary?.rejected || (j.summary?.by_severity.error ?? 0) > 0
        if (!hasErr) return false
      } else if (statusFilter === 'running') {
        if (j.status !== 'queued' && j.status !== 'running') return false
      } else if (statusFilter === 'clean') {
        const isClean = j.status === 'done' && !j.summary?.rejected && (j.summary?.by_severity.error ?? 0) === 0
        if (!isClean) return false
      } else if (statusFilter === 'cons_issues') {
        if ((j.consistency?.findings ?? 0) === 0) return false
      } else if (statusFilter === 'memory_match') {
        if ((j.memory?.matches ?? 0) === 0 && (j.memory?.local_alerts ?? 0) === 0) return false
      } else if (statusFilter === 'ref_issues') {
        const counts = j.references?.counts
        const hasRefIssue = (counts?.problem ?? 0) > 0 || (counts?.uncited ?? 0) > 0 || j.references?.attention
        if (!hasRefIssue) return false
      } else if (statusFilter === 'graded') {
        if (!gradingMap[j.id]?.graded) return false
      } else if (statusFilter === 'ungraded') {
        if (gradingMap[j.id]?.graded) return false
      }

      return true
    })

    const errsScore = (j: Job) => {
      if (j.summary?.rejected) return 1e7
      const e = j.summary?.by_severity.error ?? 0
      const w = j.summary?.by_severity.warning ?? 0
      const i = j.summary?.by_severity.info ?? 0
      return e * 10000 + w * 10 + i
    }

    const consScore = (j: Job) => {
      const c = j.consistency
      if (!c?.available) return -1
      return (c.incompatible ?? 0) * 100 + (c.unusual ?? 0)
    }

    const refScore = (j: Job) => {
      const c = j.references?.counts
      return (c?.problem ?? 0) * 100 + (c?.uncited ?? 0) * 10
    }

    if (sort === 'errors') {
      return [...list].sort((a, b) => errsScore(b) - errsScore(a))
    }
    if (sort === 'cons_issues') {
      return [...list].sort((a, b) => consScore(b) - consScore(a))
    }
    if (sort === 'memory_sim') {
      return [...list].sort((a, b) => (b.memory?.top_similarity ?? -1) - (a.memory?.top_similarity ?? -1))
    }
    if (sort === 'ref_issues') {
      return [...list].sort((a, b) => refScore(b) - refScore(a))
    }
    if (sort === 'title') {
      return [...list].sort((a, b) => (a.summary?.title ?? a.file_name).localeCompare(b.summary?.title ?? b.file_name))
    }
    // Default 'new': preserve backend order (created descending)
    return list
  }, [jobs, q, show, statusFilter, sort, gradingMap])

  const runningCount = jobs.filter(j => j.status === 'queued' || j.status === 'running').length
  const totalErrorsCount = jobs.reduce((sum, j) => sum + (j.summary?.by_severity.error ?? 0), 0)

  return (
    <section className="ledger-card">
      {/* HEADER & EXPORT ACTIONS */}
      <div className="ledger-head">
        <div className="ledger-heading-row">
          <h2 className="ledger-title">Sổ theo dõi bài nộp &amp; Kết quả kiểm tra</h2>
          <span className="count-badge">
            {shown.length === jobs.length ? `${jobs.length} bài` : `${shown.length} / ${jobs.length} bài`}
          </span>
          {totalErrorsCount > 0 && (
            <span className="count-badge err-badge">
              {totalErrorsCount} lỗi bắt buộc
            </span>
          )}
          {runningCount > 0 && (
            <span className="pulse-badge">
              <span className="pulse-dot" />
              {runningCount} đang kiểm tra
            </span>
          )}
        </div>

        <div className="ledger-actions">
          {jobs.length > 0 && (
            <>
              <a
                className="academic-btn btn-export"
                href={api.exportUrl(show === '__none__' ? '' : show)}
                title="Xuất bảng Excel gồm tên đề tài, tác giả, số lỗi định dạng và tình trạng trích dẫn"
              >
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="7 10 12 15 17 10" />
                  <line x1="12" y1="15" x2="12" y2="3" />
                </svg>
                <span>Xuất Excel{show && show !== '__none__' ? ` (${show})` : ''}</span>
              </a>

              <a
                className="academic-btn btn-ghost"
                href={api.exportUrl(show === '__none__' ? '' : show, 'csv')}
                title="Tải bảng dữ liệu dạng CSV"
              >
                CSV
              </a>

              <button
                className="academic-btn btn-danger"
                onClick={removeAll}
                title="Xoá toàn bộ bài nộp trong danh sách"
              >
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                </svg>
                <span>Xoá tất cả</span>
              </button>
            </>
          )}
        </div>
      </div>

      {/* TOOLBAR (SEARCH + CLASS + STATUS + SORT) */}
      {jobs.length > 0 && (
        <div className="ledger-toolbar">
          <div className="search-box">
            <svg className="search-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
            <input
              type="search"
              className="search-input"
              placeholder="Tìm theo tên đề tài, tác giả / MSSV, tên tệp..."
              value={q}
              onChange={e => setQ(e.target.value)}
            />
            {q && (
              <button className="clear-btn" onClick={() => setQ('')} title="Xoá tìm kiếm" aria-label="Xoá tìm kiếm">
                ✕
              </button>
            )}
          </div>

          <div className="filter-group">
            <select
              className="toolbar-select"
              value={show}
              onChange={e => setShow(e.target.value)}
              aria-label="Lọc theo lớp"
            >
              <option value="">Tất cả lớp</option>
              <option value="__none__">Không có lớp</option>
              {batches.map(b => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>

            <select
              className="toolbar-select"
              value={statusFilter}
              onChange={e => setStatusFilter(e.target.value as StatusFilter)}
              aria-label="Lọc theo tình trạng"
            >
              <option value="all">Tất cả tình trạng</option>
              <option value="errors">Yêu cầu chỉnh sửa / Sai mẫu</option>
              <option value="cons_issues">Có lỗi nhất quán (Consistency)</option>
              <option value="memory_match">Có dấu hiệu đạo văn (Paper Memory)</option>
              <option value="clean">Hợp chuẩn quy cách (0 lỗi bắt buộc)</option>
              <option value="ref_issues">Cần xác minh trích dẫn / Cảnh báo ảo</option>
              <option value="running">Đang thẩm định</option>
              <option value="graded">Đã chấm xong</option>
              <option value="ungraded">Chưa chấm</option>
            </select>

            <select
              className="toolbar-select"
              value={sort}
              onChange={e => setSort(e.target.value as Sort)}
              aria-label="Sắp xếp"
            >
              <option value="new">Sắp xếp: Mới nhất</option>
              <option value="errors">Nhiều vi phạm nhất (sai mẫu trước)</option>
              <option value="cons_issues">Nhiều lỗi nhất quán nhất</option>
              <option value="memory_sim">Độ giống Paper Memory cao nhất</option>
              <option value="ref_issues">Nghi vấn trích dẫn nhiều nhất</option>
              <option value="title">Tên đề tài A → Z</option>
            </select>
          </div>
        </div>
      )}

      {/* LEDGER CONTENT */}
      {jobs.length === 0 ? (
        <div className="ledger-empty">
          <div className="empty-icon-wrap">
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <line x1="16" y1="13" x2="8" y2="13" />
              <line x1="16" y1="17" x2="8" y2="17" />
              <polyline points="10 9 9 9 8 9" />
            </svg>
          </div>
          <h3>Chưa có bài báo nào trong hệ thống</h3>
        </div>
      ) : shown.length === 0 ? (
        <div className="ledger-empty">
          <h3>Không tìm thấy bài nào khớp với bộ lọc</h3>
          <button
            className="academic-btn btn-ghost"
            style={{ marginTop: 10 }}
            onClick={() => { setQ(''); setShow(''); setStatusFilter('all') }}
          >
            Xoá bộ lọc tìm kiếm
          </button>
        </div>
      ) : (
        <div className="ledger-table-wrap">
          <table className="ledger-table">
            <colgroup>
              <col className="col-paper" />
              <col className="col-batch" style={{ width: '88px' }} />
              <col className="col-findings" style={{ width: '92px' }} />
              <col className="col-cons" style={{ width: '96px' }} />
              <col className="col-refs" style={{ width: '132px' }} />
              <col className="col-memory" style={{ width: '96px' }} />
              <col className="col-grade" style={{ width: '96px' }} />
              <col className="col-time" style={{ width: '88px' }} />
              <col className="col-actions" style={{ width: '76px' }} />
            </colgroup>
            <thead>
              <tr>
                <th className="th-paper">Bài báo &amp; Tác giả</th>
                <th className="th-batch">Lớp</th>
                <th className="th-num">Định dạng</th>
                <th className="th-num">Nhất quán</th>
                <th className="th-num">Trích dẫn</th>
                <th className="th-num">Đạo văn</th>
                <th className="th-num">Chấm bài</th>
                <th className="th-num">Nộp lúc</th>
                <th className="th-actions" aria-label="Thao tác" />
              </tr>
            </thead>
            <tbody>
              {shown.map(j => {
                const s = j.summary
                const authors = s?.authors ?? []
                const hasStrict = Boolean(j.overrides?._mode)
                const isCrit = Boolean(s?.rejected || (j.memory?.matches ?? 0) > 0)
                const isRun = j.status === 'running' || j.status === 'queued'
                const rowClass = `ledger-row${isCrit ? ' is-crit' : isRun ? ' is-run' : ''}`

                const authorsShort = authors.length > 2
                  ? `${authors.slice(0, 2).join(', ')} +${authors.length - 2}`
                  : authors.join(', ')

                return (
                  <tr
                    key={j.id}
                    className={rowClass}
                    onClick={() => { window.location.hash = `#/jobs/${j.id}/overview` }}
                  >
                    {/* 1. PAPER & AUTHORS */}
                    <td className="td-paper">
                      <div className="paper-title" title={`${s?.title ?? j.file_name}\nTệp: ${j.file_name}`}>
                        {s?.title ?? j.file_name}
                      </div>
                      <div className="paper-subline" title={`${authors.join(', ')}${authors.length ? ' · ' : ''}Tệp: ${j.file_name}`}>
                        {authorsShort ? (
                          <span className="paper-authors-text">{authorsShort}</span>
                        ) : (
                          <span className="paper-file-muted">{j.file_name}</span>
                        )}
                        {s?.pages != null && (
                          <>
                            <span className="subline-sep">·</span>
                            <span className="paper-pages-inline">{s.pages} trang</span>
                          </>
                        )}
                        {hasStrict && (
                          <span className="strict-badge" title="Bài kiểm tra theo chế độ nghiêm ngặt">
                            Strict
                          </span>
                        )}
                      </div>
                    </td>

                    {/* 2. BATCH / CLASS */}
                    <td className="td-batch">
                      {j.batch ? (
                        <span className="batch-plain" title={`Lớp / Đợt: ${j.batch}`}>
                          {j.batch}
                        </span>
                      ) : (
                        <span className="cell-muted">—</span>
                      )}
                    </td>

                    {/* 3. FORMAT */}
                    <td className="td-num">
                      <FormatCell job={j} />
                    </td>

                    {/* 4. CONSISTENCY */}
                    <td className="td-num">
                      <ConsCell c={j.consistency} rejected={Boolean(s?.rejected)} status={j.status} />
                    </td>

                    {/* 5. REFERENCES */}
                    <td className="td-num">
                      <RefCell r={j.references} rejected={Boolean(s?.rejected)} status={j.status} />
                    </td>

                    {/* 6. PAPER MEMORY */}
                    <td className="td-num">
                      <MemCell
                        m={j.memory}
                        rejected={Boolean(s?.rejected)}
                        status={j.status}
                        onOpen={e => {
                          e.stopPropagation()
                          window.location.hash = `#/jobs/${j.id}/memory`
                        }}
                      />
                    </td>

                    {/* 7. GRADING STATUS */}
                    <td className="td-num">
                      {(() => {
                        const g = gradingMap[j.id]
                        if (g?.graded) {
                          return (
                            <span className="grade-badge is-done" title="Giảng viên đã xác nhận chấm xong">
                              <CheckStrokeIcon />
                              <span>Đã chấm</span>
                            </span>
                          )
                        }
                        const doneCount = countDoneModules(g)
                        if (doneCount > 0) {
                          return (
                            <span className="grade-badge is-prog" title={`Đã xác nhận ${doneCount}/4 module`}>
                              {doneCount}/4 mục
                            </span>
                          )
                        }
                        return <span className="grade-todo">Chưa chấm</span>
                      })()}
                    </td>

                    {/* 8. TIME */}
                    <td className="td-num">
                      <span className="time-text" title={j.created_at.replace('T', ' ')}>
                        {formatDateTime(j.created_at)}
                      </span>
                    </td>

                    {/* 9. ACTIONS */}
                    <td className="td-actions">
                      <div className={`row-actions${j.status === 'failed' ? ' always-visible' : ''}`}>
                        {j.status === 'failed' ? (
                          <button
                            className="row-action-btn btn-retry"
                            title="Chấm lại bài này"
                            disabled={retryingId === j.id}
                            onClick={e => {
                              e.stopPropagation()
                              retry(j.id)
                            }}
                          >
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
                              <path d="M21 3v5h-5" />
                            </svg>
                          </button>
                        ) : (
                          <button
                            className="row-action-btn btn-open"
                            title="Xem chi tiết kết quả"
                            onClick={e => {
                              e.stopPropagation()
                              window.location.hash = `#/jobs/${j.id}/overview`
                            }}
                          >
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M7 7h10v10" />
                              <path d="M7 17 17 7" />
                            </svg>
                          </button>
                        )}
                        <button
                          className="row-action-btn btn-del"
                          title="Xoá bài này"
                          onClick={e => {
                            e.stopPropagation()
                            remove(j.id)
                          }}
                        >
                          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <polyline points="3 6 5 6 21 6" />
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                          </svg>
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function FormatCell({ job }: { job: Job }) {
  const s = job.summary
  if (job.status === 'running') {
    return <span className="n-running">Đang quét…</span>
  }
  if (job.status === 'queued') {
    return <span className="cell-muted small">Chờ quét</span>
  }
  if (job.status === 'failed') {
    return <span className="n-err" title={job.error || 'Lỗi xử lý'}>Lỗi</span>
  }
  if (s?.rejected) {
    return <span className="n-err" title={s.rejected.message}>{rejectionLabel(s.rejected)}</span>
  }
  if (!s) return <span className="cell-muted">—</span>

  const errors = s.by_severity.error ?? 0
  const warnings = s.by_severity.warning ?? 0
  const needFix = errors + warnings
  const tips = s.by_severity.info ?? 0

  if (needFix > 0) {
    const cls = needFix >= 5 ? 'n-err' : 'n-warn'
    return (
      <div
        className="metric-stack"
        title={`${needFix} quy chuẩn cần sửa (${errors} bắt buộc, ${warnings} nên sửa)`}
      >
        <span className={cls}>{needFix}</span>
        <span className="n-sub">Cần sửa</span>
      </div>
    )
  }

  return (
    <span
      className="ic-bare-ok"
      title={tips > 0 ? `Đạt chuẩn định dạng (${tips} khuyến nghị)` : 'Đáp ứng đầy đủ các tiêu chuẩn định dạng'}
    >
      <CheckStrokeIcon />
    </span>
  )
}

function ConsCell({ c, rejected, status }: { c: Job['consistency']; rejected: boolean; status: Job['status'] }) {
  if (rejected || status !== 'done' || !c) return <span className="cell-muted">—</span>
  if (!c.available) return <span className="cell-muted small" title={c.error || 'Chưa chạy được model'}>Chưa chạy</span>
  if (c.findings > 0) {
    const isErr = c.incompatible > 0
    return (
      <div
        className="metric-stack"
        title={`${c.incompatible} không hợp lệ (Incompatible), ${c.unusual} bất thường (Unusual)`}
      >
        <span className={isErr ? 'n-err' : 'n-warn'}>{c.findings}</span>
        <span className="n-sub">{isErr ? 'không hợp lệ' : 'bất thường'}</span>
      </div>
    )
  }
  return (
    <span className="ic-bare-ok" title="Nhất quán: 0 lỗi">
      <CheckStrokeIcon />
    </span>
  )
}

function RefCell({ r, rejected, status }: { r: Job['references']; rejected: boolean; status: Job['status'] }) {
  if (rejected || status === 'queued' || status === 'failed') return <span className="cell-muted">—</span>
  if (!r || r.status == null) {
    return status === 'running' ? <span className="n-running">Đang tra cứu…</span> : <span className="cell-muted">—</span>
  }
  if (r.status === 'skipped') return <span className="cell-muted" title="Không kiểm tra tài liệu tham khảo">—</span>
  if (r.status === 'pending' || r.status === 'running') {
    return <span className="n-running">Đang tra cứu…</span>
  }
  if (r.status === 'offline') return <span className="cell-muted small" title="Chưa kết nối CSDL">Ngoại tuyến</span>

  const total = (r.VERIFIED ?? 0) + (r.PARTIAL ?? 0) + (r.MISMATCH ?? 0) + (r.NOT_FOUND ?? 0) + (r.PENDING ?? 0) + (r.ERROR ?? 0)
  const c = r.counts
  const okCount = c ? c.ok : (r.VERIFIED ?? 0)
  const invalidCount = c ? (c.problem ?? 0) + (c.uncited ?? 0) : Math.max(0, total - okCount)
  const okPct = total > 0 ? Math.min(100, Math.round((okCount / total) * 100)) : 100
  const badPct = Math.max(0, 100 - okPct)
  const isAllValid = total > 0 && invalidCount === 0 && okCount >= total

  const tip = `Tổng ${total} tài liệu: ${okCount} Đạt${invalidCount > 0 ? `, ${invalidCount} chưa hợp lệ` : ''}`

  return (
    <div className="ref-seg" title={tip}>
      <div className="ref-seg-top">
        {isAllValid && (
          <span className="ic-bare-ok">
            <CheckStrokeIcon />
          </span>
        )}
        <span className="ref-seg-main">
          {okCount}
          <span className="ref-seg-denom">/{total}</span>
          <span className="ref-seg-unit"> Đạt</span>
        </span>
      </div>
      {total > 0 && (
        <div className="seg-bar" aria-hidden="true">
          <div className="seg-ok" style={{ width: `${okPct}%` }} />
          {badPct > 0 && <div className="seg-bad" style={{ width: `${badPct}%` }} />}
        </div>
      )}
    </div>
  )
}

function MemCell({ m, rejected, status, onOpen }: { m: Job['memory']; rejected?: boolean; status: Job['status']; onOpen: (e: React.MouseEvent) => void }) {
  if (rejected || status !== 'done') return <span className="cell-muted">—</span>
  if (!m) {
    return (
      <button
        type="button"
        className="mem-scan-link"
        onClick={onOpen}
        title="Bấm để mở tab Memory và đối chiếu với kho Paper Memory"
      >
        Chưa quét
      </button>
    )
  }
  if (!m.available) return <span className="cell-muted small" title={m.error || 'Paper Memory chưa sẵn sàng'}>Chưa chạy</span>
  if (m.matches > 0) {
    const clsInfo = m.top_batch ? ` · Lớp ${m.top_batch}` : ''
    const titleTip = `Giống ${m.top_similarity.toFixed(1)}%${clsInfo}${m.top_title ? ` — ${m.top_title}` : ''} (${m.matches} bài ≥ 50%)`
    return (
      <div className="metric-stack is-clickable" onClick={onOpen} title={titleTip}>
        <span className="n-err">{m.top_similarity.toFixed(1)}%</span>
        {m.top_batch && <span className="n-sub">{m.top_batch}</span>}
      </div>
    )
  }
  if ((m.local_alerts ?? 0) > 0) {
    const clsInfo = m.top_batch ? ` · Lớp ${m.top_batch}` : ''
    const maxLex = (m.max_lexical ?? 0).toFixed(0)
    return (
      <div
        className="metric-stack is-clickable"
        onClick={onOpen}
        title={`Cảnh báo trùng cục bộ (có mục trùng từ ${maxLex}% > 40%)${clsInfo}${m.top_title ? ` — ${m.top_title}` : ''}`}
      >
        <span className="n-warn">{maxLex}%</span>
        <span className="n-sub">Cục bộ</span>
      </div>
    )
  }
  return (
    <button
      type="button"
      className="ic-bare-ok ic-bare-btn"
      onClick={onOpen}
      title="Không tìm thấy bài nào giống ≥ 50% trong kho Paper Memory"
      aria-label="Không có dấu hiệu đạo văn"
    >
      <ShieldCheckIcon />
    </button>
  )
}

function formatDateTime(iso: string): string {
  try {
    const d = new Date(iso)
    if (isNaN(d.getTime())) return iso.replace('T', ' ').slice(0, 16)
    const day = String(d.getDate()).padStart(2, '0')
    const month = String(d.getMonth() + 1).padStart(2, '0')
    const hours = String(d.getHours()).padStart(2, '0')
    const minutes = String(d.getMinutes()).padStart(2, '0')
    return `${day}/${month} ${hours}:${minutes}`
  } catch {
    return iso.replace('T', ' ').slice(0, 16)
  }
}
