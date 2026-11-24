import { useMemo, useState } from 'react'
import { api } from '../../api'
import type { Job } from '../../types'

type Sort = 'new' | 'errors' | 'cons_issues' | 'memory_sim' | 'title' | 'ref_issues'
type StatusFilter = 'all' | 'errors' | 'cons_issues' | 'memory_match' | 'running' | 'clean' | 'ref_issues'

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
      // 1. Batch filter
      if (show && j.batch !== show) return false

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
  }, [jobs, q, show, statusFilter, sort])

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
              href={api.exportUrl(show)}
              title="Xuất bảng Excel gồm tên đề tài, tác giả, số lỗi định dạng và tình trạng trích dẫn"
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                <polyline points="7 10 12 15 17 10"/>
                <line x1="12" y1="15" x2="12" y2="3"/>
              </svg>
              <span>Xuất Excel{show ? ` (${show})` : ''}</span>
            </a>

            <a
              className="academic-btn btn-ghost"
              href={api.exportUrl(show, 'csv')}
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
                <polyline points="3 6 5 6 21 6"/>
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
              </svg>
              <span>Xoá tất cả</span>
            </button>
          </>
        )}
      </div>
    </div>

    {/* TOOLBAR (SEARCH + FILTERS ALL IN ONE ROW) */}
    {jobs.length > 0 && (
      <div className="ledger-toolbar">
        <div className="search-box">
          <svg className="search-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8"/>
            <line x1="21" y1="21" x2="16.65" y2="16.65"/>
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
            aria-label="Lọc theo lớp / đợt"
          >
            <option value="">Tất cả lớp học phần / đợt</option>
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
          </select>

          <select
            className="toolbar-select"
            value={sort}
            onChange={e => setSort(e.target.value as Sort)}
            aria-label="Sắp xếp"
          >
            <option value="new">Mới nhất</option>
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
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
            <line x1="16" y1="13" x2="8" y2="13"/>
            <line x1="16" y1="17" x2="8" y2="17"/>
            <polyline points="10 9 9 9 8 9"/>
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
            <col className="col-batch" style={{ width: '115px' }} />
            <col className="col-status" style={{ width: '115px' }} />
            <col className="col-findings" style={{ width: '130px' }} />
            <col className="col-cons" style={{ width: '120px' }} />
            <col className="col-refs" style={{ width: '140px' }} />
            <col className="col-memory" style={{ width: '165px' }} />
            <col className="col-pages" style={{ width: '50px' }} />
            <col className="col-time" style={{ width: '85px' }} />
            <col className="col-actions" style={{ width: '60px' }} />
          </colgroup>
          <thead>
            <tr>
              <th className="th-paper">Bài báo &amp; Tác giả</th>
              <th className="th-batch">Lớp / Đợt</th>
              <th className="th-status">Trạng thái</th>
              <th className="th-findings">Định dạng</th>
              <th className="th-cons">Nhất quán</th>
              <th className="th-refs">Tài liệu tham khảo</th>
              <th className="th-memory">Paper Memory</th>
              <th className="th-pages">Trang</th>
              <th className="th-time">Thời điểm</th>
              <th className="th-actions" aria-label="Thao tác" />
            </tr>
          </thead>
          <tbody>
            {shown.map(j => {
              const s = j.summary
              const authors = s?.authors ?? []
              const hasStrict = Boolean(j.overrides?._mode)

              return (
                <tr
                  key={j.id}
                  className="ledger-row"
                  onClick={() => { window.location.hash = `#/jobs/${j.id}/overview` }}
                >
                  {/* 1. PAPER & AUTHORS */}
                  <td className="td-paper">
                    <div className="paper-title" title={s?.title ?? j.file_name}>
                      {s?.title ?? j.file_name}
                    </div>
                    <div className="paper-subline">
                      {authors.length > 0 && (
                        <span className="paper-authors-text" title={authors.join(', ')}>
                          {authors.slice(0, 3).join(', ')}
                          {authors.length > 3 ? ` +${authors.length - 3}` : ''}
                        </span>
                      )}
                      {authors.length > 0 && <span className="subline-sep">·</span>}
                      <span className="file-chip" title={`Tên tệp: ${j.file_name}`}>
                        {j.file_name}
                      </span>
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
                      <span className="batch-pill" title={`Lớp / Đợt: ${j.batch}`}>
                        {j.batch}
                      </span>
                    ) : (
                      <span className="cell-muted">–</span>
                    )}
                  </td>

                  {/* 3. STATUS */}
                  <td className="td-status">
                    {s?.rejected ? (
                      <span className="status-badge st-rejected" title={s.rejected.message}>
                        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                          <circle cx="12" cy="12" r="10"/>
                          <line x1="15" y1="9" x2="9" y2="15"/>
                          <line x1="9" y1="9" x2="15" y2="15"/>
                        </svg>
                        Sai mẫu
                      </span>
                    ) : j.status === 'done' ? (
                      <span className="status-calm-done" title="Đã hoàn tất kiểm tra quy chuẩn">
                        <span className="calm-dot" />
                        Đã kiểm tra
                      </span>
                    ) : j.status === 'running' ? (
                      <span className="status-badge st-running">
                        <span className="pulse-dot-sm" />
                        Đang kiểm tra
                      </span>
                    ) : j.status === 'queued' ? (
                      <span className="status-calm-queued">
                        Chờ kiểm tra
                      </span>
                    ) : (
                      <span className="status-badge st-failed">
                        Lỗi
                      </span>
                    )}
                  </td>

                  {/* 4. FINDINGS / FORMAT */}
                  <td className="td-findings">
                    {s?.rejected ? (
                      <span className="format-pill pill-err" title={s.rejected.message}>
                        ✕ Sai mẫu
                      </span>
                    ) : s ? (() => {
                      const needFix = (s.by_severity.error ?? 0) + (s.by_severity.warning ?? 0)
                      const tips = s.by_severity.info ?? 0

                      if (needFix > 0) {
                        return (
                          <span
                            className="format-pill pill-err"
                            title={`${needFix} quy chuẩn cần sửa (${s.by_severity.error ?? 0} bắt buộc, ${s.by_severity.warning ?? 0} nên sửa)`}
                          >
                            <span className="pill-dot" />
                            {needFix} cần sửa
                          </span>
                        )
                      }

                      if (tips > 0) {
                        return (
                          <span
                            className="format-pill pill-tips"
                            title={`${tips} khuyến nghị`}
                          >
                            {tips} khuyến nghị
                          </span>
                        )
                      }

                      return (
                        <span className="format-pill pill-ok" title="Đáp ứng đầy đủ các tiêu chuẩn định dạng">
                          ✓ Đạt chuẩn
                        </span>
                      )
                    })() : (
                      <span className="cell-muted">–</span>
                    )}
                  </td>

                  {/* 5. CONSISTENCY */}
                  <td className="td-cons">
                    <ConsCell c={j.consistency} rejected={Boolean(s?.rejected)} status={j.status} />
                  </td>

                  {/* 6. REFERENCES */}
                  <td className="td-refs">
                    <RefCell r={j.references} />
                  </td>

                  {/* 7. PAPER MEMORY */}
                  <td className="td-memory">
                    <MemCell
                      m={j.memory}
                      status={j.status}
                      onOpen={e => {
                        e.stopPropagation()
                        window.location.hash = `#/jobs/${j.id}/memory`
                      }}
                    />
                  </td>

                  {/* 8. PAGES */}
                  <td className="td-pages">
                    <span className="pages-text">
                      {s?.pages != null ? s.pages : '–'}
                    </span>
                  </td>

                  {/* 7. TIME */}
                  <td className="td-time">
                    <span className="time-text" title={j.created_at.replace('T', ' ')}>
                      {formatDateTime(j.created_at)}
                    </span>
                  </td>

                  {/* 8. ACTIONS */}
                  <td className="td-actions">
                    <div className="row-actions">
                      <button
                        className="row-action-btn btn-open"
                        title="Xem chi tiết kết quả"
                        onClick={e => {
                          e.stopPropagation()
                          window.location.hash = `#/jobs/${j.id}/overview`
                        }}
                      >
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <line x1="5" y1="12" x2="19" y2="12" />
                          <polyline points="12 5 19 12 12 19" />
                        </svg>
                      </button>
                      <button
                        className="row-action-btn btn-del"
                        title="Xoá bài này"
                        onClick={e => {
                          e.stopPropagation()
                          remove(j.id)
                        }}
                      >
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <polyline points="3 6 5 6 21 6"/>
                          <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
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

function ConsCell({ c, rejected, status }: { c: Job['consistency']; rejected: boolean; status: Job['status'] }) {
  if (rejected || status !== 'done' || !c) return <span className="cell-muted">–</span>
  if (!c.available) return <span className="cell-muted small" title={c.error || 'Chưa chạy được model'}>Chưa chạy</span>
  if (c.findings > 0) {
    const cls = c.incompatible > 0 ? 'pill-err' : 'pill-warn'
    return (
      <span
        className={`format-pill ${cls}`}
        title={`${c.incompatible} không hợp lệ (Incompatible), ${c.unusual} bất thường (Unusual)`}
      >
        <span className="pill-dot" />
        {c.findings} lỗi
      </span>
    )
  }
  return (
    <span className="format-pill pill-ok" title="Không có cặp trường không hợp lệ hoặc bất thường">
      ✓ 0 lỗi
    </span>
  )
}

function MemCell({ m, status, onOpen }: { m: Job['memory']; status: Job['status']; onOpen: (e: React.MouseEvent) => void }) {
  if (status !== 'done') return <span className="cell-muted">–</span>
  if (!m) {
    return (
      <button
        type="button"
        className="format-pill pill-tips"
        style={{ cursor: 'pointer', border: 'none' }}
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
    const titleTip = `Văn bản khớp ${m.top_similarity.toFixed(1)}%${clsInfo}${m.top_title ? ` — ${m.top_title}` : ''} (${m.matches} bài có nhiều đoạn tương đồng)`
    return (
      <div className="ref-cell-wrap" onClick={onOpen} style={{ cursor: 'pointer' }} title={titleTip}>
        <span className="format-pill pill-err">
          <span className="pill-dot" />
          Khớp {m.top_similarity.toFixed(1)}%
        </span>
        {m.top_batch && (
          <div className="ref-stat-sub">
            <span className="muted" style={{ fontSize: 11 }}>Lớp {m.top_batch}</span>
          </div>
        )}
      </div>
    )
  }
  if ((m.local_alerts ?? 0) > 0) {
    const clsInfo = m.top_batch ? ` · Lớp ${m.top_batch}` : ''
    const semantic = (m.top_semantic ?? 0).toFixed(0)
    return (
      <div
        className="ref-cell-wrap"
        onClick={onOpen}
        style={{ cursor: 'pointer' }}
        title={`Tương đồng cục bộ (ngữ nghĩa ${semantic}/100)${clsInfo}${m.top_title ? ` — ${m.top_title}` : ''}`}
      >
        <span className="format-pill pill-warn">
          <span className="pill-dot" />
          Cục bộ · AI {semantic}/100
        </span>
        {m.top_batch && (
          <div className="ref-stat-sub">
            <span className="muted" style={{ fontSize: 11 }}>Lớp {m.top_batch}</span>
          </div>
        )}
      </div>
    )
  }
  return (
    <span
      className="format-pill pill-ok"
      style={{ cursor: 'pointer', whiteSpace: 'normal', lineHeight: 1.25 }}
      onClick={onOpen}
      title="Mở Memory để xem phạm vi và kết quả đối chiếu hiện tại"
    >
      {!m.corpus_papers ? 'Kho chưa có bài' : !m.query_chunks ? 'Chưa đủ văn bản' : 'Chưa thấy tương đồng'}
    </span>
  )
}

function RefCell({ r }: { r: Job['references'] }) {
  if (!r || r.status == null) return <span className="cell-muted">–</span>
  if (r.status === 'skipped') return <span className="cell-muted small">Không kiểm tra</span>
  if (r.status === 'pending' || r.status === 'running') {
    return (
      <span className="status-badge st-running" style={{ fontSize: 11, padding: '2px 7px' }}>
        <span className="pulse-dot-sm" />
        Đang tra cứu…
      </span>
    )
  }
  if (r.status === 'offline') return <span className="cell-muted small">Chưa kết nối CSDL</span>

  const total = (r.VERIFIED ?? 0) + (r.PARTIAL ?? 0) + (r.MISMATCH ?? 0) + (r.NOT_FOUND ?? 0) + (r.PENDING ?? 0) + (r.ERROR ?? 0)
  const c = r.counts

  if (!c) {
    return (
      <div className="ref-cell-wrap">
        <span className="ref-stat-main"><strong>{r.VERIFIED ?? 0}</strong>/{total} xác minh</span>
      </div>
    )
  }

  const invalidCount = (c.problem ?? 0) + (c.uncited ?? 0)

  return (
    <div
      className="ref-cell-wrap"
      title={`Tổng ${total} tài liệu: ${c.ok} hợp lệ${invalidCount > 0 ? `, ${invalidCount} chưa hợp lệ` : ''}`}
    >
      <div className="ref-stat-main">
        <span className={invalidCount > 0 ? 'ref-num-alert' : 'ref-num-ok'}>{c.ok}</span>
        <span className="ref-slash">/{total}</span>
        <span className="ref-label"> hợp lệ</span>
      </div>

      {invalidCount > 0 && (
        <div className="ref-stat-sub">
          <span className="ref-tag-invalid" title={`${c.problem ?? 0} tài liệu chưa hợp lệ`}>
            {invalidCount} chưa hợp lệ
          </span>
        </div>
      )}
    </div>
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

