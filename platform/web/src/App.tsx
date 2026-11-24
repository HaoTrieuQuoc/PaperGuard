import { useEffect, useState } from 'react'
import { api } from './api'
import type { Health } from './types'
import { useRoute } from './hooks/useRoute'
import { useTheme } from './hooks/useTheme'
import { JOB_TABS } from './labels'
import Sidebar from './components/layout/Sidebar'
import ThemeButton from './components/ui/ThemeButton'
import Home from './pages/Home'
import JobView from './pages/JobView'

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

  const jobId = route[0] === 'jobs' && route[1] ? route[1] : null
  const currentTab = jobId ? (route[2] || 'overview') : null
  const tabLabel = JOB_TABS.find(t => t.id === currentTab)?.label ?? currentTab
  const engineName = health?.engine?.backend ? 'PGLayoutNet' : 'PGLayoutNet'

  return (
    <div className="app-shell">
      <Sidebar jobId={jobId} tab={currentTab} health={health} healthErr={healthErr} />

      <div className="main-wrapper">
        <header className="top-header">
          <nav className="breadcrumbs" aria-label="Điều hướng phân cấp">
            <a href="#/" className={!jobId ? 'crumb-root active' : 'crumb-root'}>
              Kho bài nộp
            </a>
            {jobId && (
              <>
                <span className="crumb-sep" aria-hidden="true">›</span>
                <a href={`#/jobs/${jobId}/overview`} className="crumb-curr">#{jobId.slice(0, 8)}</a>
                {currentTab && (
                  <>
                    <span className="crumb-sep" aria-hidden="true">›</span>
                    <span className="crumb-tab">{tabLabel}</span>
                  </>
                )}
              </>
            )}
          </nav>

          <div className="header-actions">
            <span
              className="model-pill"
              title={
                healthErr
                  ? `Lỗi kết nối máy chủ: ${healthErr}`
                  : health
                  ? `Backend: ${health.engine?.backend ?? 'FastAPI'} · Thiết bị: ${health.engine?.device_name ?? health.engine?.device ?? 'CPU'}`
                  : 'Đang kiểm tra kết nối máy chủ…'
              }
            >
              <span className="model-pill-label">Mô hình</span>
              <span className={`health-dot ${healthErr ? 'bad' : health ? 'ok' : 'warn'}`} />
              <span className="model-pill-name">{healthErr ? 'Mất kết nối' : engineName}</span>
            </span>
            <ThemeButton theme={theme} onToggle={toggleTheme} />
          </div>
        </header>

        <main className="main-content">
          {jobId ? <JobView id={jobId} tab={route[2] ?? 'overview'} focus={route[3]} /> : <Home health={health} />}
        </main>
      </div>
    </div>
  )
}
