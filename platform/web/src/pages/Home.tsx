import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { Health, Job } from '../types'

type Sort = 'new' | 'errors' | 'title' | 'ref_issues'
type StatusFilter = 'all' | 'errors' | 'running' | 'clean' | 'ref_issues'
const ACCEPT = '.pdf,.zip,application/pdf,application/zip'

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${(bytes / Math.pow(k, i)).toFixed(1)} ${sizes[i]}`
}

export default function Home({ health }: { health: Health | null }) {
  const [templates, setTemplates] = useState<{ id: string; name: string; description: string; page_limit: number | null }[]>([])
  const [template, setTemplate] = useState('springer_lncs')
  const [maxPages, setMaxPages] = useState<string>('')
  const [anonymous, setAnonymous] = useState(false)
  const [strict, setStrict] = useState(false)
  const [batch, setBatch] = useState('')
  const [batches, setBatches] = useState<string[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [stagedFiles, setStagedFiles] = useState<File[]>([])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ n: number; skipped: string[] } | null>(null)
  const [drag, setDrag] = useState(false)
  const [q, setQ] = useState('')
  const [show, setShow] = useState('')            // batch filter
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [sort, setSort] = useState<Sort>('new')
  const input = useRef<HTMLInputElement>(null)

  const refresh = () => {
    api.jobs().then(setJobs).catch(() => {})
    api.batches().then(setBatches).catch(() => {})
  }

  useEffect(() => {
    api.templates().then(t => {
      setTemplates(t)
      setTemplate(curr => (t[0] && !t.find(x => x.id === curr) ? t[0].id : curr))
    }).catch(() => {})
    refresh()
    const t = setInterval(refresh, 3000)
    return () => clearInterval(t)
  }, [])

  function handleFileSelect(list: FileList | null | undefined) {
    const files = Array.from(list ?? [])
    if (!files.length) return
    const ok = files.filter(f => /\.(pdf|zip)$/i.test(f.name))
    if (!ok.length) {
      setErr('Chỉ nhận file định dạng PDF hoặc file .zip chứa các tài liệu PDF.')
      return
    }
    setErr(null)
    setNotice(null)
    setStagedFiles(ok)
  }

  function clearStagedFiles() {
    setStagedFiles([])
    if (input.current) input.current.value = ''
  }

  async function handleStartScan() {
    if (!stagedFiles.length) {
      input.current?.click()
      return
    }
    setBusy(true)
    setErr(null)
    setNotice(null)
    try {
      const r = await api.upload(stagedFiles, {
        template,
        maxPages: maxPages ? Number(maxPages) : null,
        anonymous,
        strict,
        batch: batch.trim(),
      })
      const skipped = [
        ...stagedFiles.filter(f => !stagedFiles.includes(f)).map(f => `${f.name}: không phải PDF hoặc zip`),
        ...r.skipped,
      ]
      const wasSingle = r.jobs.length === 1 && stagedFiles.length === 1 && !stagedFiles[0].name.toLowerCase().endsWith('.zip') && !skipped.length
      setStagedFiles([])
      if (input.current) input.current.value = ''
      if (wasSingle) {
        window.location.hash = `#/jobs/${r.jobs[0].id}/overview`
        return
      }
      setNotice({ n: r.jobs.length, skipped })
      if (batch.trim()) setShow(batch.trim())
      refresh()
    } catch (e) {
      setErr(String((e as Error).message))
    } finally {
      setBusy(false)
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

    const refScore = (j: Job) => {
      const c = j.references?.counts
      return (c?.problem ?? 0) * 100 + (c?.uncited ?? 0) * 10
    }

    if (sort === 'errors') {
      return [...list].sort((a, b) => errsScore(b) - errsScore(a))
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
    <div className="home-dashboard">
      {/* -------------------- COMPACT UPLOAD & SETUP STRIP -------------------- */}
      <section className="setup-panel">
        <div className="setup-grid">
          {/* LEFT: DROPZONE / STAGED FILE */}
          <div
            className={`compact-dropzone ${drag ? 'drag-over' : ''} ${stagedFiles.length > 0 ? 'has-files' : ''} ${busy ? 'is-busy' : ''}`}
            onDragOver={e => { e.preventDefault(); setDrag(true) }}
            onDragLeave={() => setDrag(false)}
            onDrop={e => { e.preventDefault(); setDrag(false); handleFileSelect(e.dataTransfer.files) }}
            onClick={() => { if (stagedFiles.length === 0) input.current?.click() }}
            role="button"
            tabIndex={0}
            onKeyDown={e => { if ((e.key === 'Enter' || e.key === ' ') && stagedFiles.length === 0) input.current?.click() }}
            aria-label="Kéo thả file PDF hoặc zip vào đây để tải lên"
          >
            <input
              ref={input}
              type="file"
              accept={ACCEPT}
              multiple
              hidden
              onChange={e => handleFileSelect(e.target.files)}
            />

            {stagedFiles.length === 0 ? (
              <div className="dropzone-inner">
                <div className="drop-icon-box">
                  {busy ? (
                    <svg className="spin-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <circle cx="12" cy="12" r="10" strokeOpacity="0.25" />
                      <path d="M12 2a10 10 0 0 1 10 10" />
                    </svg>
                  ) : (
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <polyline points="17 8 12 3 7 8" />
                      <line x1="12" y1="3" x2="12" y2="15" />
                    </svg>
                  )}
                </div>
                <div className="drop-texts">
                  <div className="drop-title">
                    Tiếp nhận bản thảo đồ án &amp; bài báo khoa học (PDF / ZIP)
                  </div>
                  <div className="drop-sub">
                    Kéo thả nhiều file PDF hoặc file .zip của lớp, hoặc <span className="browse-link" onClick={e => { e.stopPropagation(); input.current?.click() }}>chọn tệp từ máy tính</span>
                  </div>
                </div>
              </div>
            ) : (
              <div className="staged-file-card" onClick={e => e.stopPropagation()}>
                <div className="staged-icon-wrap">
                  {stagedFiles.some(f => f.name.toLowerCase().endsWith('.zip')) ? (
                    <span className="file-type-pill zip">ZIP</span>
                  ) : (
                    <span className="file-type-pill pdf">PDF</span>
                  )}
                </div>
                <div className="staged-info">
                  <div className="staged-name" title={stagedFiles.map(f => f.name).join(', ')}>
                    {stagedFiles.length === 1 ? stagedFiles[0].name : `${stagedFiles.length} tệp bản thảo đã chọn`}
                  </div>
                  <div className="staged-meta">
                    {formatFileSize(stagedFiles.reduce((acc, f) => acc + f.size, 0))} · Sẵn sàng thẩm định học thuật
                  </div>
                </div>
                <button
                  type="button"
                  className="btn-change-file"
                  onClick={clearStagedFiles}
                  title="Gỡ bỏ và chọn tệp khác"
                >
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <line x1="18" y1="6" x2="6" y2="18"/>
                    <line x1="6" y1="6" x2="18" y2="18"/>
                  </svg>
                  <span>Đổi tệp</span>
                </button>
              </div>
            )}
          </div>

          {/* RIGHT: COMPACT SETUP CONFIGURATION & SCAN BUTTON */}
          <div className="compact-config">
            <div className="config-row-fields">
              <div className="field-col flex-template">
                <label className="field-label" htmlFor="template-select">
                  Quy chuẩn xuất bản
                </label>
                <select
                  id="template-select"
                  className="config-select"
                  value={template}
                  onChange={e => setTemplate(e.target.value)}
                >
                  {templates.map(t => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>

              <div className="field-col flex-batch">
                <label className="field-label" htmlFor="batch-input">
                  Lớp học phần / Đợt chấm
                </label>
                <input
                  id="batch-input"
                  list="batch-list"
                  className="config-input"
                  placeholder="Ví dụ: AI401 – KLTN 2026, Đợt 1"
                  value={batch}
                  maxLength={80}
                  onChange={e => setBatch(e.target.value)}
                />
                <datalist id="batch-list">
                  {batches.map(b => <option key={b} value={b} />)}
                </datalist>
              </div>

              <div className="field-col flex-pages">
                <label className="field-label" htmlFor="max-pages-input">
                  Trang tối đa
                </label>
                <input
                  id="max-pages-input"
                  type="number"
                  min={1}
                  max={100}
                  className="config-input"
                  placeholder="Không giới hạn"
                  value={maxPages}
                  onChange={e => setMaxPages(e.target.value)}
                />
              </div>
            </div>

            <div className="config-bottom-action-row">
              <div className="config-row-toggles">
                <label className="academic-toggle" title="Không kiểm tra tên tác giả và cơ quan công tác nếu đang chấm thi ẩn danh (Blind review).">
                  <input
                    type="checkbox"
                    checked={anonymous}
                    onChange={e => setAnonymous(e.target.checked)}
                  />
                  <span className="toggle-box" />
                  <span className="toggle-text">Bản nộp ẩn danh (Blind review)</span>
                </label>

                <label className="academic-toggle" title="Soát cả các chi tiết trình bày nhỏ như dấu sau số hình, cỡ chữ chú thích, nhúng font. Mặc định chỉ kiểm tra những gì bắt buộc.">
                  <input
                    type="checkbox"
                    checked={strict}
                    onChange={e => setStrict(e.target.checked)}
                  />
                  <span className="toggle-box" />
                  <span className="toggle-text">Kiểm tra nghiêm ngặt (Strict mode)</span>
                </label>
              </div>

              {/* ACTION BUTTON: BẮT ĐẦU QUÉT */}
              <button
                type="button"
                className={`btn-scan-main ${stagedFiles.length > 0 ? 'ready' : ''}`}
                disabled={busy}
                onClick={handleStartScan}
                title={stagedFiles.length === 0 ? 'Chọn tệp PDF hoặc ZIP rồi bấm Quét' : 'Bắt đầu quá trình đối soát và kiểm tra'}
              >
                {busy ? (
                  <>
                    <svg className="spin-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                      <circle cx="12" cy="12" r="10" strokeOpacity="0.25" />
                      <path d="M12 2a10 10 0 0 1 10 10" />
                    </svg>
                    <span>Đang thẩm định…</span>
                  </>
                ) : (
                  <>
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor">
                      <polygon points="5 3 19 12 5 21 5 3" />
                    </svg>
                    <span>Thẩm định bài nộp {stagedFiles.length > 0 ? `(${stagedFiles.length})` : ''}</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>

        {/* FEEDBACK BANNERS */}
        {err && (
          <div className="academic-banner banner-err">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="10"/>
              <line x1="12" y1="8" x2="12" y2="12"/>
              <line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
            <div>{err}</div>
          </div>
        )}

        {notice && (
          <div className="academic-banner banner-ok">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
              <polyline points="22 4 12 14.01 9 11.01"/>
            </svg>
            <div className="banner-content">
              <div>
                Đã nhận <strong>{notice.n} bài</strong>
                {batch.trim() ? ` vào đợt “${batch.trim()}”` : ''}, hệ thống đang tiến hành đối soát lần lượt.
              </div>
              {notice.skipped.length > 0 && (
                <details className="skipped-details">
                  <summary>Bỏ qua {notice.skipped.length} tệp không hợp lệ</summary>
                  <ul>
                    {notice.skipped.slice(0, 20).map(s => <li key={s}>{s}</li>)}
                  </ul>
                </details>
              )}
            </div>
          </div>
        )}

        {health && !health.engine && (
          <div className="academic-banner banner-warn">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
              <line x1="12" y1="9" x2="12" y2="13"/>
              <line x1="12" y1="17" x2="12.01" y2="17"/>
            </svg>
            <div>Máy chủ phân tích định dạng chưa sẵn sàng. Vui lòng thử lại sau ít phút.</div>
          </div>
        )}
      </section>

      {/* -------------------- SUBMISSION TABLE LEDGER -------------------- */}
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
                <button className="clear-btn" onClick={() => setQ('')} title="Xoá tìm kiếm">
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
                <col className="col-findings" style={{ width: '140px' }} />
                <col className="col-refs" style={{ width: '155px' }} />
                <col className="col-pages" style={{ width: '60px' }} />
                <col className="col-time" style={{ width: '85px' }} />
                <col className="col-actions" style={{ width: '60px' }} />
              </colgroup>
              <thead>
                <tr>
                  <th className="th-paper">Bài báo &amp; Tác giả</th>
                  <th className="th-batch">Lớp / Đợt</th>
                  <th className="th-status">Trạng thái</th>
                  <th className="th-findings">Định dạng</th>
                  <th className="th-refs">Tài liệu tham khảo</th>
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

                      {/* 5. REFERENCES */}
                      <td className="td-refs">
                        <RefCell r={j.references} />
                      </td>

                      {/* 6. PAGES */}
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

      {/* -------------------- SCOPED HUMANIZED STYLES -------------------- */}
      <style>{`
        .home-dashboard {
          display: flex;
          flex-direction: column;
          gap: 16px;
          color: var(--ink);
          width: 100%;
        }

        /* ----- ACADEMIC PORTAL HEADER STRIP ----- */
        .portal-header-card {
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: var(--radius-lg);
          padding: 18px 22px;
          box-shadow: var(--shadow);
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        [data-theme='dark'] .portal-header-card {
          background: #111827;
          border-color: #1F2D42;
        }
        .portal-header-top {
          display: flex;
          align-items: center;
          justify-content: space-between;
          flex-wrap: wrap;
          gap: 8px;
        }
        .portal-badges {
          display: flex;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
        }
        .portal-title-row {
          display: flex;
          align-items: flex-start;
          justify-content: space-between;
          gap: 16px;
        }
        .portal-title {
          font-size: 21px;
          font-weight: 700;
          color: var(--ink);
          margin: 0 0 4px;
          letter-spacing: -0.015em;
        }
        .portal-subtitle {
          font-size: 13.5px;
          color: var(--ink2);
          margin: 0;
          line-height: 1.5;
        }

        /* ----- COMPACT SETUP PANEL ----- */
        .setup-panel {
          background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFD 100%);
          border: 1px solid #DCE4EF;
          border-radius: 12px;
          box-shadow: 0 4px 20px -2px rgba(16, 35, 63, 0.05), 0 1px 3px rgba(16, 35, 63, 0.02);
          padding: 14px 16px;
          display: flex;
          flex-direction: column;
          gap: 12px;
          transition: background 0.15s ease, border-color 0.15s ease;
        }

        [data-theme='dark'] .setup-panel {
          background: linear-gradient(180deg, #111A29 0%, #0D1522 100%);
          border-color: #1E2D42;
          box-shadow: 0 6px 24px -2px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.04);
        }

        .setup-grid {
          display: grid;
          grid-template-columns: minmax(280px, 1.05fr) minmax(440px, 1.8fr);
          gap: 14px;
          align-items: stretch;
        }

        /* COMPACT DROPZONE - VIBRANT & PROMINENT */
        .compact-dropzone {
          border: 1.5px dashed #3B82F6;
          border-radius: 10px;
          background: linear-gradient(135deg, #F0F6FF 0%, #E2EEFE 100%);
          display: flex;
          align-items: center;
          justify-content: center;
          padding: 13px 16px;
          cursor: pointer;
          transition: all 0.18s cubic-bezier(0.16, 1, 0.3, 1);
          outline: none;
          min-height: 86px;
          position: relative;
          box-shadow: inset 0 1px 2px rgba(255, 255, 255, 0.8), 0 2px 8px rgba(37, 99, 235, 0.08);
        }

        .compact-dropzone:hover,
        .compact-dropzone.drag-over {
          border-color: #1D4ED8;
          background: linear-gradient(135deg, #E5F0FF 0%, #D4E5FE 100%);
          box-shadow: 0 4px 16px rgba(37, 99, 235, 0.18);
          transform: translateY(-1px);
        }

        .compact-dropzone.has-files {
          border-style: solid;
          border-color: #93C5FD;
          background: #FFFFFF;
          padding: 11px 15px;
          box-shadow: 0 2px 8px rgba(37, 99, 235, 0.08);
        }

        .compact-dropzone.is-busy {
          opacity: 0.65;
          pointer-events: none;
        }

        .dropzone-inner {
          display: flex;
          align-items: center;
          gap: 13px;
        }

        .drop-icon-box {
          width: 42px;
          height: 42px;
          border-radius: 10px;
          background: #FFFFFF;
          border: 1px solid #BFDBFE;
          display: grid;
          place-items: center;
          color: #2563EB;
          flex-shrink: 0;
          box-shadow: 0 2px 8px rgba(37, 99, 235, 0.16);
        }

        .spin-icon {
          animation: spin 1s linear infinite;
        }

        @keyframes spin {
          100% { transform: rotate(360deg); }
        }

        .drop-texts {
          display: flex;
          flex-direction: column;
          gap: 3px;
        }

        .drop-title {
          font-size: 13.5px;
          font-weight: 700;
          color: #1E3A8A;
          line-height: 1.3;
          letter-spacing: -0.01em;
        }

        .drop-sub {
          font-size: 11.5px;
          color: #475569;
          line-height: 1.3;
        }

        .browse-link {
          color: #2563EB;
          text-decoration: underline;
          text-underline-offset: 3px;
          font-weight: 600;
        }

        [data-theme='dark'] .compact-dropzone {
          border-color: #3B82F6;
          background: linear-gradient(135deg, rgba(30, 58, 138, 0.35) 0%, rgba(15, 23, 42, 0.75) 100%);
          box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 2px 12px rgba(0, 0, 0, 0.3);
        }

        [data-theme='dark'] .compact-dropzone:hover,
        [data-theme='dark'] .compact-dropzone.drag-over {
          border-color: #60A5FA;
          background: linear-gradient(135deg, rgba(37, 99, 235, 0.45) 0%, rgba(15, 23, 42, 0.9) 100%);
          box-shadow: 0 4px 20px rgba(37, 99, 235, 0.25);
        }

        [data-theme='dark'] .compact-dropzone.has-files {
          background: #111A29;
          border-color: #3B82F6;
        }

        [data-theme='dark'] .drop-icon-box {
          background: #172554;
          border-color: #2563EB;
          color: #93C5FD;
          box-shadow: 0 2px 10px rgba(0, 0, 0, 0.4);
        }

        [data-theme='dark'] .drop-title {
          color: #BFDBFE;
        }

        [data-theme='dark'] .drop-sub {
          color: #94A3B8;
        }

        [data-theme='dark'] .browse-link {
          color: #60A5FA;
        }

        /* STAGED FILE CARD */
        .staged-file-card {
          width: 100%;
          display: flex;
          align-items: center;
          gap: 12px;
        }

        .staged-icon-wrap {
          flex-shrink: 0;
        }

        .file-type-pill {
          display: inline-block;
          font-size: 10.5px;
          font-weight: 800;
          letter-spacing: 0.5px;
          padding: 4px 6px;
          border-radius: 5px;
        }

        .file-type-pill.pdf {
          background: #FEE2E2;
          color: #DC2626;
          border: 1px solid #FECACA;
        }

        .file-type-pill.zip {
          background: #EEF2FF;
          color: #4F46E5;
          border: 1px solid #C7D2FE;
        }

        .staged-info {
          flex: 1;
          min-width: 0;
          display: flex;
          flex-direction: column;
          gap: 2px;
        }

        .staged-name {
          font-size: 13px;
          font-weight: 600;
          color: var(--ink);
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }

        .staged-meta {
          font-size: 11px;
          color: var(--ok);
          font-weight: 500;
        }

        .btn-change-file {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 4px 8px;
          border-radius: 5px;
          border: 1px solid var(--line);
          background: var(--soft);
          color: var(--ink2);
          font-size: 11.5px;
          font-weight: 500;
          cursor: pointer;
          transition: all 0.12s ease;
          flex-shrink: 0;
        }

        .btn-change-file:hover {
          background: var(--soft-hover);
          color: var(--ink);
          border-color: var(--line-strong);
        }

        /* COMPACT CONFIG */
        .compact-config {
          display: flex;
          flex-direction: column;
          justify-content: center;
          gap: 9px;
          background: #F8FAFD;
          border: 1px solid #E2E8F0;
          border-radius: 9px;
          padding: 10px 14px;
        }

        [data-theme='dark'] .compact-config {
          background: rgba(15, 23, 42, 0.55);
          border-color: #1E293B;
        }

        .config-row-fields {
          display: flex;
          gap: 10px;
          align-items: flex-end;
        }

        .field-col {
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        .flex-template { flex: 1.3 1 180px; }
        .flex-batch { flex: 1.1 1 140px; }
        .flex-pages { flex: 0.8 1 100px; }

        .field-label {
          font-size: 11.5px;
          font-weight: 600;
          color: var(--ink2);
        }

        .config-select,
        .config-input {
          height: 32px;
          padding: 0 10px;
          border: 1px solid var(--line);
          border-radius: 6px;
          background: var(--panel);
          color: var(--ink);
          font-size: 12.5px;
          outline: none;
          transition: border-color 0.15s ease;
          width: 100%;
          box-sizing: border-box;
        }

        [data-theme='dark'] .config-select,
        [data-theme='dark'] .config-input {
          background: #131D2D;
          border-color: #28374D;
          color: #F1F5F9;
        }

        .config-select:focus,
        .config-input:focus {
          border-color: var(--accent);
        }

        .config-bottom-action-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding-top: 2px;
        }

        .config-row-toggles {
          display: flex;
          align-items: center;
          gap: 14px;
          flex-wrap: wrap;
        }

        .academic-toggle {
          display: flex;
          align-items: center;
          gap: 6px;
          cursor: pointer;
          user-select: none;
        }

        .academic-toggle input {
          position: absolute;
          opacity: 0;
          pointer-events: none;
        }

        .toggle-box {
          width: 14px;
          height: 14px;
          border-radius: 4px;
          border: 1.5px solid var(--line-strong);
          background: var(--panel);
          display: inline-grid;
          place-items: center;
          flex-shrink: 0;
          transition: all 0.12s ease;
        }

        .academic-toggle input:checked + .toggle-box {
          background: var(--accent);
          border-color: var(--accent);
        }

        .academic-toggle input:checked + .toggle-box::after {
          content: '';
          width: 3px;
          height: 6px;
          border: solid #ffffff;
          border-width: 0 1.5px 1.5px 0;
          transform: rotate(45deg);
          margin-bottom: 2px;
        }

        .toggle-text {
          font-size: 11.5px;
          font-weight: 500;
          color: var(--ink2);
        }

        /* PRIMARY SCAN BUTTON */
        .btn-scan-main {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 6px 14px;
          border-radius: 6px;
          font-size: 12.5px;
          font-weight: 600;
          cursor: pointer;
          border: 1px solid transparent;
          background: var(--soft-hover);
          color: var(--ink2);
          transition: all 0.15s ease;
          white-space: nowrap;
          flex-shrink: 0;
        }

        .btn-scan-main.ready {
          background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%);
          color: #ffffff;
          box-shadow: 0 2px 6px rgba(37, 99, 235, 0.3);
        }

        .btn-scan-main.ready:hover {
          background: linear-gradient(135deg, #1D4ED8 0%, #1E40AF 100%);
          box-shadow: 0 3px 8px rgba(37, 99, 235, 0.4);
          transform: translateY(-0.5px);
        }

        .btn-scan-main:disabled {
          opacity: 0.65;
          pointer-events: none;
        }

        /* BANNERS */
        .academic-banner {
          display: flex;
          align-items: flex-start;
          gap: 8px;
          padding: 8px 12px;
          border-radius: 6px;
          font-size: 12.5px;
          line-height: 1.4;
        }

        .banner-err {
          background: var(--error-soft);
          color: var(--error);
          border: 1px solid var(--error-border);
        }

        .banner-ok {
          background: var(--ok-soft);
          color: var(--ok);
          border: 1px solid var(--ok-border);
        }

        .banner-warn {
          background: var(--warning-soft);
          color: var(--warning);
          border: 1px solid var(--warning-border);
        }

        .banner-content {
          flex: 1;
        }

        .skipped-details {
          margin-top: 4px;
          font-size: 11.5px;
        }

        .skipped-details summary {
          cursor: pointer;
          font-weight: 600;
        }

        .skipped-details ul {
          margin: 4px 0 0;
          padding-left: 16px;
          max-height: 100px;
          overflow-y: auto;
        }

        /* ----- SUBMISSION TABLE LEDGER ----- */
        .ledger-card {
          background: #FFFFFF;
          border: 1px solid #DCE4EF;
          border-radius: 12px;
          box-shadow: 0 4px 20px -2px rgba(16, 35, 63, 0.05), 0 1px 3px rgba(16, 35, 63, 0.02);
          overflow: hidden;
          width: 100%;
        }

        [data-theme='dark'] .ledger-card {
          background: #0E1624;
          border-color: #1E2D42;
          box-shadow: 0 6px 24px -2px rgba(0, 0, 0, 0.4);
        }

        .ledger-head {
          display: flex;
          align-items: center;
          justify-content: space-between;
          padding: 12px 18px;
          border-bottom: 1px solid var(--line);
          gap: 12px;
          flex-wrap: wrap;
        }

        .ledger-heading-row {
          display: flex;
          align-items: center;
          gap: 8px;
          flex-wrap: wrap;
        }

        .ledger-title {
          font-size: 15.5px;
          font-weight: 700;
          color: var(--ink);
          letter-spacing: -0.015em;
          margin: 0;
        }

        .count-badge {
          display: inline-flex;
          align-items: center;
          padding: 2px 8px;
          border-radius: 999px;
          background: var(--soft);
          border: 1px solid var(--line);
          font-size: 11.5px;
          color: var(--muted);
          font-variant-numeric: tabular-nums;
        }

        .count-badge.err-badge {
          color: var(--error);
          background: var(--error-soft);
          border-color: var(--error-border);
          font-weight: 600;
        }

        .pulse-badge {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          padding: 2px 8px;
          border-radius: 999px;
          background: var(--info-soft);
          color: var(--info);
          font-size: 11.5px;
          font-weight: 500;
        }

        .pulse-dot {
          width: 6px;
          height: 6px;
          border-radius: 50%;
          background: var(--info);
          animation: pulse 1.2s infinite;
        }

        .ledger-actions {
          display: flex;
          align-items: center;
          gap: 6px;
        }

        .academic-btn {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          padding: 5px 11px;
          border-radius: 6px;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
          border: 1px solid transparent;
          text-decoration: none;
          transition: all 0.12s ease;
          line-height: 1.2;
        }

        .btn-export {
          background: var(--accent);
          color: #ffffff !important;
          border-color: var(--accent);
        }

        .btn-export:hover {
          background: var(--accent-hover);
          border-color: var(--accent-hover);
        }

        .btn-ghost {
          background: var(--soft);
          color: var(--ink);
          border-color: var(--line);
        }

        .btn-ghost:hover {
          background: var(--panel);
          border-color: var(--accent);
          color: var(--accent);
        }

        .btn-danger {
          background: var(--panel);
          color: var(--error);
          border-color: var(--error-border);
        }

        .btn-danger:hover {
          background: var(--error-soft);
          border-color: var(--error);
        }

        /* LEDGER TOOLBAR (CLEAN SINGLE ROW) */
        .ledger-toolbar {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding: 9px 18px;
          background: var(--panel-muted);
          border-bottom: 1px solid var(--line);
        }

        .search-box {
          position: relative;
          display: flex;
          align-items: center;
          flex: 1 1 240px;
          max-width: 340px;
        }

        .search-icon {
          position: absolute;
          left: 12px;
          top: 50%;
          transform: translateY(-50%);
          width: 14px;
          height: 14px;
          color: var(--muted);
          pointer-events: none;
          z-index: 2;
        }

        .search-box input[type="search"].search-input,
        .search-box input.search-input {
          width: 100%;
          height: 32px;
          padding: 0 28px 0 36px !important;
          border-radius: 6px;
          border: 1px solid var(--line);
          background: var(--panel);
          color: var(--ink);
          font-size: 12px;
          outline: none;
          transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }

        .search-box input[type="search"].search-input:focus,
        .search-box input.search-input:focus {
          border-color: var(--accent);
          box-shadow: 0 0 0 2px var(--accent-soft);
        }

        .clear-btn {
          position: absolute;
          right: 7px;
          background: none;
          border: none;
          color: var(--muted);
          cursor: pointer;
          padding: 2px 4px;
          font-size: 11px;
        }

        .filter-group {
          display: flex;
          align-items: center;
          gap: 8px;
          flex-wrap: nowrap;
        }

        .toolbar-select {
          width: auto !important;
          min-width: 135px;
          height: 32px;
          font-size: 12px;
          padding: 0 10px;
          border: 1px solid var(--line);
          border-radius: 6px;
          background: var(--panel);
          color: var(--ink);
          outline: none;
          transition: border-color 0.15s ease;
          box-sizing: border-box;
        }

        .toolbar-select:focus {
          border-color: var(--accent);
        }

        /* LEDGER EMPTY */
        .ledger-empty {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          padding: 48px 20px;
          text-align: center;
        }

        .empty-icon-wrap {
          width: 52px;
          height: 52px;
          border-radius: 50%;
          background: var(--soft);
          border: 1px solid var(--line);
          display: grid;
          place-items: center;
          color: var(--muted);
          margin-bottom: 10px;
        }

        .ledger-empty h3 {
          font-size: 15px;
          font-weight: 600;
          color: var(--ink);
          margin: 0;
        }

        /* TABLE WRAPPER & TABLE FIXED SIZING */
        .ledger-table-wrap {
          overflow-x: auto;
          width: 100%;
          background: var(--panel);
        }

        .ledger-table {
          width: 100%;
          table-layout: fixed;
          border-collapse: collapse;
          font-size: 12.5px;
        }

        .ledger-table thead th {
          text-align: left;
          padding: 9px 10px;
          font-size: 12px;
          font-weight: 600;
          color: var(--ink3);
          letter-spacing: normal;
          text-transform: none;
          border-bottom: 1px solid var(--line);
          background: var(--panel-muted);
          white-space: nowrap;
          box-sizing: border-box;
        }

        .th-pages { text-align: center !important; }
        .th-time { text-align: left !important; }
        .th-actions { text-align: right !important; }

        .ledger-row {
          cursor: pointer;
          transition: background 0.1s ease;
          border-bottom: 1px solid var(--line);
        }

        .ledger-row:hover {
          background: var(--soft-hover);
        }

        .ledger-table td {
          padding: 8px 10px;
          vertical-align: middle;
          box-sizing: border-box;
          overflow: hidden;
        }

        /* CELL: PAPER */
        .paper-title {
          font-weight: 600;
          font-size: 13px;
          color: var(--ink);
          display: -webkit-box;
          -webkit-line-clamp: 2;
          -webkit-box-orient: vertical;
          overflow: hidden;
          text-overflow: ellipsis;
          line-height: 1.35;
          word-break: break-word;
        }

        .paper-subline {
          display: flex;
          align-items: center;
          gap: 6px;
          font-size: 11.5px;
          color: var(--muted);
          margin-top: 3px;
          overflow: hidden;
          white-space: nowrap;
        }

        .paper-authors-text {
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          color: var(--ink2);
          max-width: 220px;
        }

        .subline-sep {
          color: var(--faint);
          font-size: 11px;
        }

        .file-chip {
          font-family: var(--font-mono);
          font-size: 10.5px;
          color: var(--muted);
          background: var(--soft);
          border: 1px solid var(--line);
          padding: 0 5px;
          border-radius: 3px;
          max-width: 160px;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          flex-shrink: 0;
        }

        .strict-badge {
          font-size: 9.5px;
          font-weight: 700;
          color: var(--accent);
          background: var(--accent-soft);
          border: 1px solid var(--accent-border);
          padding: 0 4px;
          border-radius: 3px;
          text-transform: uppercase;
          flex-shrink: 0;
        }

        /* CELL: BATCH */
        .batch-pill {
          display: inline-block;
          font-size: 11.5px;
          font-weight: 500;
          color: var(--ink2);
          background: var(--soft);
          border: 1px solid var(--line);
          padding: 2px 7px;
          border-radius: 4px;
          max-width: 100px;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }

        /* CELL: STATUS (CALM & EDITORIAL) */
        .status-calm-done {
          display: inline-flex;
          align-items: center;
          gap: 5.5px;
          font-size: 11.5px;
          font-weight: 500;
          color: var(--ink2);
          white-space: nowrap;
        }

        .calm-dot {
          width: 6px;
          height: 6px;
          border-radius: 50%;
          background: #10B981;
          flex-shrink: 0;
        }

        .status-calm-queued {
          font-size: 11.5px;
          color: var(--muted);
          white-space: nowrap;
        }

        .status-badge {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          font-size: 11px;
          font-weight: 600;
          padding: 2px 7px;
          border-radius: 4px;
          white-space: nowrap;
          border: 1px solid transparent;
        }

        .st-rejected {
          background: var(--error-soft);
          color: var(--error-ink);
          border-color: var(--error-border);
        }

        .st-running {
          background: var(--info-soft);
          color: var(--info-ink);
          border-color: var(--info-border);
        }

        .st-failed {
          background: var(--error-soft);
          color: var(--error-ink);
          border-color: var(--error-border);
        }

        .pulse-dot-sm {
          width: 5px;
          height: 5px;
          border-radius: 50%;
          background: currentColor;
          animation: pulse 1s infinite;
        }

        /* CELL: FINDINGS FORMAT (CONCISE VERDICT) */
        .format-pill {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 2.5px 8px;
          border-radius: 4px;
          font-size: 11.5px;
          font-weight: 600;
          line-height: 1.35;
          white-space: nowrap;
          border: 1px solid transparent;
        }

        .format-pill.pill-err {
          background: var(--error-soft);
          color: var(--error-ink);
          border-color: var(--error-border);
        }

        .format-pill.pill-tips {
          background: var(--info-soft);
          color: var(--info-ink);
          border-color: var(--info-border);
          font-weight: 500;
        }

        .format-pill.pill-ok {
          background: var(--ok-soft);
          color: var(--ok-ink);
          border-color: var(--ok-border);
          font-weight: 500;
        }

        .pill-dot {
          width: 5px;
          height: 5px;
          border-radius: 50%;
          background: currentColor;
        }

        /* CELL: REFERENCES (SIMPLIFIED TOTAL INVALID) */
        .ref-cell-wrap {
          display: flex;
          flex-direction: column;
          gap: 2px;
          font-size: 11.5px;
          line-height: 1.3;
        }

        .ref-stat-main {
          font-weight: 600;
          font-variant-numeric: tabular-nums;
          color: var(--ink);
          white-space: nowrap;
          display: flex;
          align-items: baseline;
          gap: 1px;
        }

        .ref-num-ok {
          color: var(--ok);
          font-weight: 700;
        }

        .ref-num-alert {
          color: var(--ink);
          font-weight: 700;
        }

        .ref-slash {
          color: var(--muted);
          font-weight: 400;
        }

        .ref-label {
          color: var(--ink3);
          font-weight: 400;
          font-size: 11px;
          margin-left: 2px;
        }

        .ref-stat-sub {
          display: flex;
          align-items: center;
          gap: 4px;
          font-size: 10.5px;
          white-space: nowrap;
        }

        .ref-tag-invalid {
          font-weight: 600;
          color: var(--error-ink);
          background: var(--error-soft);
          padding: 1px 6px;
          border-radius: 3px;
          border: 1px solid var(--error-border);
          font-size: 10.5px;
          display: inline-block;
          white-space: nowrap;
        }

        .ref-tag-clean {
          font-size: 10.5px;
          color: var(--muted);
        }

        /* CELL: PAGES & TIME */
        .td-pages {
          text-align: center;
        }

        .pages-text {
          font-size: 12px;
          color: var(--ink2);
          font-variant-numeric: tabular-nums;
          white-space: nowrap;
        }

        .time-text {
          font-size: 11px;
          font-family: var(--font-mono);
          color: var(--muted);
          font-variant-numeric: tabular-nums;
          white-space: nowrap;
        }

        .cell-muted {
          color: var(--muted);
        }

        /* CELL: ACTIONS */
        .row-actions {
          display: flex;
          align-items: center;
          justify-content: flex-end;
          gap: 3px;
        }

        .row-action-btn {
          width: 26px;
          height: 26px;
          border-radius: 5px;
          display: grid;
          place-items: center;
          background: transparent;
          border: 1px solid transparent;
          color: var(--muted);
          cursor: pointer;
          transition: all 0.12s ease;
        }

        .row-action-btn:hover {
          background: var(--soft);
          border-color: var(--line);
          color: var(--ink);
        }

        .btn-del:hover {
          background: var(--error-soft);
          border-color: var(--error-border);
          color: var(--error);
        }

        /* RESPONSIVE */
        @media (max-width: 1024px) {
          .setup-grid {
            grid-template-columns: 1fr;
          }
          .ledger-table {
            min-width: 860px;
          }
        }

        @media (max-width: 768px) {
          .config-row-fields {
            flex-direction: column;
          }
          .config-bottom-action-row {
            flex-direction: column;
            align-items: stretch;
          }
          .ref-tag-ghost {
            display: inline-flex;
            align-items: center;
            gap: 3px;
            font-size: 10.5px;
            font-weight: 600;
            padding: 1px 6px;
            border-radius: 4px;
            background: var(--warning-soft);
            color: var(--warning-ink);
            border: 1px solid var(--warning-border);
          }
          .btn-scan-main {
            justify-content: center;
          }
        }
      `}</style>
    </div>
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
