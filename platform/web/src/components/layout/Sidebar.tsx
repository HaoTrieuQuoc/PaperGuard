import { useEffect, useRef, useState } from 'react'
import type { Health } from '../../types'
import { JOB_TABS } from '../../labels'
import '../../styles/sidebar.css'

const PIN_KEY = 'pg-sidebar-pinned'
const OPEN_DELAY_MS = 100
const CLOSE_DELAY_MS = 140

interface Props {
  jobId: string | null
  tab: string | null
  health: Health | null
  healthErr: string | null
}

function readPinned(): boolean {
  try {
    return localStorage.getItem(PIN_KEY) === '1'
  } catch {
    return false
  }
}

function TabIcon({ id }: { id: string }) {
  switch (id) {
    case 'overview':
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="3" y="3" width="7" height="9" rx="1.5" />
          <rect x="14" y="3" width="7" height="5" rx="1.5" />
          <rect x="14" y="12" width="7" height="9" rx="1.5" />
          <rect x="3" y="16" width="7" height="5" rx="1.5" />
        </svg>
      )
    case 'format':
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="8" y1="13" x2="16" y2="13" />
          <line x1="8" y1="17" x2="13" y2="17" />
        </svg>
      )
    case 'references':
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
          <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
        </svg>
      )
    case 'consistency':
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <line x1="4" y1="21" x2="4" y2="14" />
          <line x1="4" y1="10" x2="4" y2="3" />
          <line x1="12" y1="21" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12" y2="3" />
          <line x1="20" y1="21" x2="20" y2="16" />
          <line x1="20" y1="12" x2="20" y2="3" />
          <line x1="2" y1="14" x2="6" y2="14" />
          <line x1="10" y1="8" x2="14" y2="8" />
          <line x1="18" y1="16" x2="22" y2="16" />
        </svg>
      )
    case 'memory':
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <polygon points="12 2 2 7 12 12 22 7 12 2" />
          <polyline points="2 12 12 17 22 12" />
          <polyline points="2 17 12 22 22 17" />
        </svg>
      )
    default:
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" aria-hidden="true">
          <circle cx="12" cy="12" r="4" />
        </svg>
      )
  }
}

export default function Sidebar({ jobId, tab, health, healthErr }: Props) {
  const [pinned, setPinned] = useState<boolean>(readPinned)
  const [hovered, setHovered] = useState(false)
  const [focused, setFocused] = useState(false)
  const timerRef = useRef<number | null>(null)

  const expanded = pinned || hovered || focused
  const floating = expanded && !pinned

  const deviceLabel = health?.engine?.device ? health.engine.device.toUpperCase() : 'CPU'
  const statusTooltip = healthErr
    ? `Mất kết nối: ${healthErr}`
    : health
    ? `Hệ thống sẵn sàng · ${health.engine?.device_name ?? deviceLabel}`
    : 'Đang kiểm tra kết nối…'

  const clearTimer = () => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }

  useEffect(() => () => clearTimer(), [])

  const handleMouseEnter = () => {
    clearTimer()
    if (pinned) return
    timerRef.current = window.setTimeout(() => setHovered(true), OPEN_DELAY_MS)
  }

  const handleMouseLeave = () => {
    clearTimer()
    if (pinned) return
    timerRef.current = window.setTimeout(() => setHovered(false), CLOSE_DELAY_MS)
  }

  const handleTogglePin = () => {
    clearTimer()
    setPinned(prev => {
      const next = !prev
      try {
        localStorage.setItem(PIN_KEY, next ? '1' : '0')
      } catch {
        // ignore storage restrictions
      }
      if (!next) setHovered(false)
      return next
    })
  }

  const collapseOnNavigate = (e: React.MouseEvent<HTMLAnchorElement>) => {
    clearTimer()
    e.currentTarget.blur()
    if (!pinned) {
      setHovered(false)
      setFocused(false)
    }
  }

  return (
    <div className={`sidebar-slot ${pinned ? 'is-pinned' : ''}`}>
      <aside
        className={`sidebar ${expanded ? 'is-expanded' : ''} ${floating ? 'is-floating' : ''}`}
        aria-label="Điều hướng chính"
        onMouseEnter={handleMouseEnter}
        onMouseLeave={handleMouseLeave}
        onFocus={e => {
          if (e.target.matches(':focus-visible')) setFocused(true)
        }}
        onBlur={e => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocused(false)
        }}
        onKeyDown={e => {
          if (e.key === 'Escape' && !pinned) {
            setHovered(false)
            setFocused(false)
          }
        }}
      >
        <div className="sidebar-brand">
          <a
            className="brand-link"
            href="#/"
            onClick={collapseOnNavigate}
            title="PaperGuard - Thẩm định & Đối soát bài báo học thuật"
          >
            <span className="brand-logo-wrap" aria-hidden="true">
              <span className="brand-logo">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 2L4 5v6c0 5.5 3.8 10.7 8 12 4.2-1.3 8-6.5 8-12V5l-8-3z" />
                  <polyline points="9 12 11 14 15 10" />
                </svg>
              </span>
            </span>
            <span className="brand-name">PaperGuard</span>
          </a>

          <button
            type="button"
            className={`sidebar-pin-btn ${pinned ? 'active' : ''}`}
            onClick={handleTogglePin}
            title={pinned ? 'Bỏ ghim thanh bên (về chế độ nổi thu gọn)' : 'Ghim thanh bên cố định'}
            aria-label={pinned ? 'Bỏ ghim thanh bên' : 'Ghim thanh bên'}
            aria-pressed={pinned}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill={pinned ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M12 17v5" />
              <path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z" />
            </svg>
          </button>
        </div>

        <nav className="sidebar-nav">
          <a
            className={`nav-item ${!jobId ? 'active' : ''}`}
            href="#/"
            onClick={collapseOnNavigate}
            title="Kho bài nộp"
          >
            <span className="nav-icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <polyline points="22 12 16 12 14 15 10 15 8 12 2 12" />
                <path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />
              </svg>
            </span>
            <span className="nav-label">Kho bài nộp</span>
          </a>

          {jobId && (
            <div className="nav-job-group">
              <div className="nav-meta-header" title={`ID: ${jobId}`}>
                <span className="nav-section-title">Bài đang xem</span>
                <span className="job-nav-id">#{jobId.slice(0, 8)}</span>
              </div>
              {JOB_TABS.map(t => (
                <a
                  key={t.id}
                  className={`nav-item ${tab === t.id ? 'active' : ''}`}
                  href={`#/jobs/${jobId}/${t.id}`}
                  onClick={collapseOnNavigate}
                  title={t.label}
                >
                  <span className="nav-icon">
                    <TabIcon id={t.id} />
                  </span>
                  <span className="nav-label">{t.label}</span>
                  {!t.ready && <span className="soon-chip">Sắp có</span>}
                </a>
              ))}
            </div>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="status-rail-badge" title={statusTooltip} aria-label={statusTooltip}>
            <span className={`health-dot ${healthErr ? 'bad' : health ? 'ok' : 'warn'}`} />
          </div>

          <div className="sidebar-status-card" title={statusTooltip}>
            <div className="status-card-title">Trạng thái hệ thống</div>
            <div className="status-card-row">
              <span className="status-card-label">
                {healthErr ? 'Mất kết nối' : health ? 'Sẵn sàng' : 'Đang kết nối…'}
              </span>
              <span className={`health-dot ${healthErr ? 'bad' : health ? 'ok' : 'warn'}`} />
            </div>
            <div className="status-card-engine">
              <span className="status-card-label">Máy chủ xử lý</span>
              <span className="status-card-device">{healthErr ? 'Offline' : deviceLabel}</span>
            </div>
          </div>
        </div>
      </aside>
    </div>
  )
}
