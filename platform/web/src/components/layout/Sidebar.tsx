import type { Health } from '../../types'
import type { Theme } from '../../hooks/useTheme'
import { JOB_TABS } from '../../labels'
import ThemeButton from '../ui/ThemeButton'

interface Props {
  jobId: string | null
  tab: string | null
  health: Health | null
  healthErr: string | null
  theme: Theme
  onToggleTheme: () => void
}

export default function Sidebar({ jobId, tab, health, healthErr, theme, onToggleTheme }: Props) {
  return (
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
        <a className={`nav-item ${!jobId ? 'active' : ''}`} href="#/" title="Sổ theo dõi bài nộp & kết quả kiểm tra">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <rect x="3" y="3" width="7" height="7" />
            <rect x="14" y="3" width="7" height="7" />
            <rect x="14" y="14" width="7" height="7" />
            <rect x="3" y="14" width="7" height="7" />
          </svg>
          <span>Kho bài nộp</span>
        </a>

        {jobId && (
          <>
            <div className="nav-section-title" style={{ marginTop: 12 }}>Bài đang xem</div>
            <div className="job-nav-card" title={`ID: ${jobId}`}>
              <span className="job-nav-id">#{jobId.slice(0, 8)}</span>
            </div>
            {JOB_TABS.map(t => (
              <a key={t.id} className={`nav-item sub ${tab === t.id ? 'active' : ''}`} href={`#/jobs/${jobId}/${t.id}`}>
                <span>{t.label}</span>
                {!t.ready && <span className="soon-chip">Sắp có</span>}
              </a>
            ))}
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
          <span>{healthErr ? 'Mất kết nối' : health ? 'Hệ thống sẵn sàng' : 'Đang kết nối…'}</span>
        </div>
        <ThemeButton theme={theme} onToggle={onToggleTheme} />
      </div>
    </aside>
  )
}
