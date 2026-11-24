import { useMemo, useState } from 'react'
import type { Health } from '../types'
import { useJobs } from '../hooks/useJobs'
import UploadPanel from '../components/home/UploadPanel'
import SubmissionLedger from '../components/home/SubmissionLedger'
import homeCss from '../styles/home.css?inline'   // mounted with the page only

export const NO_CLASS_FILTER = '__none__'

export default function Home({ health }: { health: Health | null }) {
  const { jobs, batches, refresh } = useJobs()
  const [show, setShow] = useState('')            // '' = all, '__none__' = no class, else batch name

  const stats = useMemo(() => {
  const classJobs = show === NO_CLASS_FILTER
    ? jobs.filter(j => !j.batch?.trim())
    : show
      ? jobs.filter(j => j.batch === show)
      : jobs
  const total = classJobs.length
  const errors = classJobs.reduce((acc, j) => acc + (j.summary?.by_severity?.error ?? 0), 0)
  return { total, errors }
}, [jobs, show])

return (
  <div className="home-dashboard">
    <header className="home-page-head">
      <h1 className="home-page-title">Kho bài nộp</h1>
      <p className="home-page-sub">Chuẩn Springer LNCS · Kiểm tra định dạng, tài liệu tham khảo, nhất quán số liệu và Paper Memory</p>
    </header>

    <section className="kpi-strip" aria-label="Chỉ số tổng quan kho bài nộp">
      <article className="kpi-card">
        <div className="kpi-head">
          <span className="kpi-icon accent" aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="22 12 16 12 14 15 10 15 8 12 2 12" />
              <path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
            </svg>
          </span>
          <span className="kpi-label">Bài nộp trong hệ thống</span>
        </div>
        <div className="kpi-value-row">
          <span className="kpi-value tabular">{stats.total}</span>
          <span className="kpi-unit">bài</span>
        </div>
      </article>

      <article className="kpi-card">
        <div className="kpi-head">
          <span className="kpi-icon danger" aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="10" />
              <line x1="12" y1="8" x2="12" y2="12" />
              <line x1="12" y1="16" x2="12.01" y2="16" />
            </svg>
          </span>
          <span className="kpi-label">Lỗi bắt buộc chưa sửa</span>
        </div>
        <div className="kpi-value-row">
          <span className={`kpi-value tabular ${stats.errors > 0 ? 'is-danger' : ''}`}>{stats.errors}</span>
          <span className="kpi-unit">lỗi</span>
        </div>
      </article>

      <article className="kpi-card">
        <div className="kpi-head">
          <span className="kpi-icon accent" aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
              <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
            </svg>
          </span>
          <span className="kpi-label">Quy chuẩn đang áp dụng</span>
        </div>
        <div className="kpi-value-row">
          <span className="kpi-value">LNCS</span>
          <span className="kpi-unit">Springer</span>
        </div>
      </article>

      <article className="kpi-card">
        <div className="kpi-head">
          <span className="kpi-icon accent" aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <line x1="8" y1="6" x2="21" y2="6" />
              <line x1="8" y1="12" x2="21" y2="12" />
              <line x1="8" y1="18" x2="21" y2="18" />
              <line x1="3" y1="6" x2="3.01" y2="6" />
              <line x1="3" y1="12" x2="3.01" y2="12" />
              <line x1="3" y1="18" x2="3.01" y2="18" />
            </svg>
          </span>
          <label className="kpi-label" htmlFor="kpi-class-select">Lớp</label>
        </div>
        <div className="kpi-value-row">
          <select
            id="kpi-class-select"
            className="kpi-select"
            value={show}
            onChange={e => setShow(e.target.value)}
            aria-label="Chọn lớp để lọc và đếm số bài"
          >
            <option value="">Tất cả</option>
            <option value={NO_CLASS_FILTER}>Không có lớp</option>
            {batches.map(b => (
              <option key={b} value={b}>{b}</option>
            ))}
          </select>
        </div>
      </article>
    </section>

    <UploadPanel health={health} batches={batches} onUploaded={b => { if (b) setShow(b); refresh() }} />
    <SubmissionLedger jobs={jobs} batches={batches} show={show} setShow={setShow} refresh={refresh} />
    <style>{homeCss}</style>
  </div>
)
}
