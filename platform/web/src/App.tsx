import { useEffect, useState } from 'react'
import { api } from './api'
import type { Health } from './types'
import Home from './pages/Home'
import JobView from './pages/JobView'

// Hash router: #/ (home), #/jobs/<id>/<tab>/<focus>
function useRoute() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const on = () => setHash(window.location.hash)
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean)
  return parts
}

function useTheme() {
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('pg-theme')
    if (saved === 'light' || saved === 'dark') return saved
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('pg-theme', theme)
  }, [theme])

  const toggle = () => setTheme(t => (t === 'dark' ? 'light' : 'dark'))
  return { theme, toggle }
}

const TAB_LABELS: Record<string, string> = {
  overview: 'Tổng quan',
  format: 'Format',
  references: 'References',
  consistency: 'Consistency',
  memory: 'Memory',
}

export default function App() {
  const route = useRoute()
  const { theme, toggle: toggleTheme } = useTheme()
  const [health, setHealth] = useState<Health | null>(null)
  const [healthErr, setHealthErr] = useState<string | null>(null)

  useEffect(() => {
    api.health()
      .then(setHealth)
      .catch(e => setHealthErr(String(e.message ?? e)))
  }, [])

  const isJob = route[0] === 'jobs' && !!route[1]
  const jobId = isJob ? route[1] : null
  const currentTab = isJob ? (route[2] || 'overview') : null

  return (
    <div className="app-shell">
      {/* LEFT SIDEBAR */}
      <aside className="sidebar" aria-label="Sidebar Navigation">
        <div className="sidebar-brand">
          <a className="brand-link" href="#/" title="PaperGuard - Thẩm định & Đối soát bài báo học thuật">
            <span className="brand-logo">PG</span>
            <div className="brand-text">
              <span className="brand-name">PaperGuard</span>
            </div>
          </a>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-section-title">Danh mục</div>
          <a
            className={`nav-item ${!isJob ? 'active' : ''}`}
            href="#/"
            title="Sổ theo dõi bài nộp & kết quả kiểm tra"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="3" width="7" height="7" />
              <rect x="14" y="3" width="7" height="7" />
              <rect x="14" y="14" width="7" height="7" />
              <rect x="3" y="14" width="7" height="7" />
            </svg>
            <span>Kho bài nộp</span>
          </a>

          {isJob && jobId && (
            <>
              <div className="nav-section-title" style={{ marginTop: 12 }}>Bài đang xem</div>
              <div className="job-nav-card" title={`ID: ${jobId}`}>
                <span className="job-nav-id">#{jobId.slice(0, 8)}</span>
              </div>

              <a
                className={`nav-item sub ${currentTab === 'overview' ? 'active' : ''}`}
                href={`#/jobs/${jobId}/overview`}
              >
                <span>Tổng quan</span>
              </a>
              <a
                className={`nav-item sub ${currentTab === 'format' ? 'active' : ''}`}
                href={`#/jobs/${jobId}/format`}
              >
                <span>Format</span>
              </a>
              <a
                className={`nav-item sub ${currentTab === 'references' ? 'active' : ''}`}
                href={`#/jobs/${jobId}/references`}
              >
                <span>References</span>
              </a>
              <a
                className={`nav-item sub ${currentTab === 'consistency' ? 'active' : ''}`}
                href={`#/jobs/${jobId}/consistency`}
              >
                <span>Consistency</span>
                <span className="soon-chip">Sắp có</span>
              </a>
              <a
                className={`nav-item sub ${currentTab === 'memory' ? 'active' : ''}`}
                href={`#/jobs/${jobId}/memory`}
              >
                <span>Memory</span>
                <span className="soon-chip">Sắp có</span>
              </a>
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <div
            className="sidebar-health"
            title={
              healthErr
                ? `Lỗi: ${healthErr}`
                : health
                ? `FastAPI ${health.engine?.device_name ?? health.engine?.device ?? 'CPU'} · Mẫu: ${health.templates.join(', ')}`
                : 'Đang kiểm tra kết nối…'
            }
          >
            <span className={`health-dot ${healthErr ? 'bad' : health ? 'ok' : 'warn'}`} />
            <span>
              {healthErr ? 'Mất kết nối' : health ? 'Hệ thống sẵn sàng' : 'Đang kết nối…'}
            </span>
          </div>

          <button
            className="theme-btn"
            onClick={toggleTheme}
            title={theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
            aria-label="Toggle theme"
          >
            {theme === 'dark' ? (
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="5" />
                <line x1="12" y1="1" x2="12" y2="3" />
                <line x1="12" y1="21" x2="12" y2="23" />
                <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
                <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
                <line x1="1" y1="12" x2="3" y2="12" />
                <line x1="21" y1="12" x2="23" y2="12" />
                <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
                <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
              </svg>
            ) : (
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
              </svg>
            )}
          </button>
        </div>
      </aside>

      {/* MAIN WRAPPER */}
      <div className="main-wrapper">
        <header className="top-header">
          <nav className="breadcrumbs" aria-label="Breadcrumbs">
            <a href="#/">Kho bài nộp</a>
            {isJob && jobId && (
              <>
                <span className="crumb-sep">/</span>
                <span className="crumb-curr">#{jobId.slice(0, 8)}</span>
                {currentTab && (
                  <>
                    <span className="crumb-sep">/</span>
                    <span className="crumb-tab">{TAB_LABELS[currentTab] ?? currentTab}</span>
                  </>
                )}
              </>
            )}
          </nav>

          <div className="header-actions">
            {healthErr ? (
              <span className="health-pill" title={`Lỗi kết nối máy chủ: ${healthErr}`}>
                <span className="health-dot bad" />
                <span>Mất kết nối</span>
              </span>
            ) : health ? (
              <span
                className="health-pill"
                title={`Backend: ${health.engine?.backend ?? 'FastAPI'} | Thiết bị: ${health.engine?.device_name ?? health.engine?.device ?? 'CPU'} | Mẫu hỗ trợ: ${health.templates.join(', ')}`}
              >
                <span className="health-dot ok" />
                <span>
                  Sẵn sàng
                  {health.engine?.device && (
                    <span className="muted" style={{ marginLeft: 4 }}>
                      · {health.engine.device.toUpperCase()}
                    </span>
                  )}
                </span>
              </span>
            ) : (
              <span className="health-pill" title="Đang kiểm tra kết nối máy chủ...">
                <span className="health-dot warn" />
                <span className="muted">Đang kết nối…</span>
              </span>
            )}

            <button
              className="theme-btn"
              onClick={toggleTheme}
              title={theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="5" />
                  <line x1="12" y1="1" x2="12" y2="3" />
                  <line x1="12" y1="21" x2="12" y2="23" />
                  <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
                  <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
                  <line x1="1" y1="12" x2="3" y2="12" />
                  <line x1="21" y1="12" x2="23" y2="12" />
                  <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
                  <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
                </svg>
              ) : (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
            </button>
          </div>
        </header>

        <main className="main-content">
          {route[0] === 'jobs' && route[1] ? (
            <JobView id={route[1]} tab={route[2] ?? 'overview'} focus={route[3]} />
          ) : (
            <Home health={health} />
          )}
        </main>
      </div>
    </div>
  )
}
