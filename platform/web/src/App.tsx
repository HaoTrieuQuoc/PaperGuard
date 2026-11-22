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

  return (
    <div className="app-shell">
      <Sidebar jobId={jobId} tab={currentTab} health={health} healthErr={healthErr} theme={theme}
               onToggleTheme={toggleTheme} />

      <div className="main-wrapper">
        <header className="top-header">
          <nav className="breadcrumbs" aria-label="Breadcrumbs">
            <a href="#/">Kho bài nộp</a>
            {jobId && (
              <>
                <span className="crumb-sep">/</span>
                <span className="crumb-curr">#{jobId.slice(0, 8)}</span>
                {currentTab && (
                  <>
                    <span className="crumb-sep">/</span>
                    <span className="crumb-tab">{tabLabel}</span>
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
