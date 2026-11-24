import { useState } from 'react'
import { api } from '../api'
import type { Paper } from '../types'
import { SEV_HEX, where, type Issue, type ReviewState } from '../issues'

interface TeacherComment {
  id: string
  text: string
  time: string
}

function loadComments(commentsKey: string, legacyNoteKey: string): TeacherComment[] {
  try {
    const raw = localStorage.getItem(commentsKey)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) return parsed
    }
    const legacy = localStorage.getItem(legacyNoteKey)?.trim()
    if (legacy) {
      return [{ id: 'legacy', text: legacy, time: '' }]
    }
  } catch {
    // storage unavailable
  }
  return []
}

function nowTime(): string {
  const d = new Date()
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

/** Body of an opened issue card: where the problem is, detail + LNCS guideline, and lecturer comments. */
export default function IssueBody({
  id,
  issue,
  occ,
  setOcc,
  paper,
  mark,
  onMark,
  onNext,
  onJumpPage,
}: {
  id: string
  issue: Issue
  occ: number
  setOcc: (k: number) => void
  paper: Paper
  mark?: ReviewState
  onMark: (v: ReviewState | null) => void
  onNext: () => void
  onJumpPage?: (p: number) => void
}) {
  const n = issue.findings.length
  const f = issue.findings[Math.min(occ, n - 1)]
  const ev = f.evidence.find(e => e.bbox) ?? f.evidence[0]
  const pg = ev ? paper.pages[ev.page - 1] : undefined

  const commentsKey = `pg-comments-${id}-${issue.key}`
  const legacyNoteKey = `pg-note-${id}-${issue.key}`

  const [comments, setComments] = useState<TeacherComment[]>(() => loadComments(commentsKey, legacyNoteKey))
  const [draft, setDraft] = useState('')
  const [showNotes, setShowNotes] = useState(() => loadComments(commentsKey, legacyNoteKey).length > 0)

  const persistComments = (next: TeacherComment[]) => {
    setComments(next)
    try {
      if (next.length) {
        localStorage.setItem(commentsKey, JSON.stringify(next))
      } else {
        localStorage.removeItem(commentsKey)
      }
      localStorage.removeItem(legacyNoteKey)
    } catch {
      // storage unavailable: keep in memory
    }
  }

  const pushComment = () => {
    const text = draft.trim()
    if (!text) return
    const item: TeacherComment = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      text,
      time: nowTime(),
    }
    persistComments([...comments, item])
    setDraft('')
  }

  const deleteComment = (cid: string) => {
    persistComments(comments.filter(c => c.id !== cid))
  }

  const guide = issue.rule.guide
  const guidelineText = guide?.why ?? issue.rule.description

  return (
    <div className="ibody">
      {/* Location & Occurrence Stepper */}
      <div className="loc-bar">
        <div className="loc-left">
          <span className="loc-where">
            📍 {ev ? where(ev.page, ev.bbox, pg?.height) : 'Toàn bài'}
          </span>
          {issue.pages.length > 1 && (
            <div className="loc-pages">
              <span className="loc-pages-lbl">Các trang:</span>
              {issue.pages.map(p => (
                <button
                  key={p}
                  type="button"
                  className={`page-pill ${ev?.page === p ? 'active' : ''}`}
                  onClick={() => onJumpPage?.(p)}
                  title={`Chuyển đến trang ${p}`}
                >
                  {p}
                </button>
              ))}
            </div>
          )}
        </div>

        {n > 1 && (
          <div className="occ-stepper" aria-label="Điều hướng các vị trí lỗi">
            <button
              type="button"
              onClick={() => setOcc((occ - 1 + n) % n)}
              aria-label="Vị trí trước"
              title="Vị trí trước"
            >
              ‹
            </button>
            <span className="occ-count">
              Vị trí {Math.min(occ, n - 1) + 1}/{n}
            </span>
            <button
              type="button"
              onClick={() => setOcc((occ + 1) % n)}
              aria-label="Vị trí sau"
              title="Vị trí sau"
            >
              ›
            </button>
          </div>
        )}
      </div>

      {/* Visual Crop of problem area */}
      {ev?.bbox && (
        <figure className="crop" title="Ảnh chụp trích đoạn vị trí khoanh trên trang">
          <img
            src={api.cropUrl(id, ev.page, ev.bbox, SEV_HEX[issue.severity])}
            alt="Trích xuất vùng có vấn đề"
            loading="lazy"
          />
        </figure>
      )}

      {/* Finding message + Springer LNCS Guideline merged into Detail box */}
      <div className="issue-msg-box">
        <p className="msg">
          <b>Chi tiết:</b> {f.message}
        </p>
        {(guidelineText || issue.rule.reference) && (
          <div className="msg-guideline">
            <div className="guide-head">
              <span>Quy định Springer LNCS</span>
              {issue.rule.reference && (
                <span className="guide-ref" title={issue.rule.reference}>
                  {issue.rule.reference}
                </span>
              )}
            </div>
            {guidelineText && <p className="guide-why">{guidelineText}</p>}
          </div>
        )}
      </div>

      {/* Comparison: Expected vs Actual */}
      {(f.expected || f.actual) && (
        <div className="compare">
          <div className="want">
            <span className="compare-label">Theo mẫu LNCS</span>
            <b className="compare-val">{f.expected ?? '—'}</b>
          </div>
          <div className="have">
            <span className="compare-label">Trong bài</span>
            <b className="compare-val">{f.actual ?? '—'}</b>
          </div>
        </div>
      )}

      {/* Teacher Comments section (Enter to push comment immediately) */}
      <div className="comment-section">
        {!showNotes && comments.length === 0 ? (
          <button
            type="button"
            className="comment-toggle-btn"
            onClick={() => setShowNotes(true)}
          >
            💬 Thêm nhận xét của giảng viên…
          </button>
        ) : (
          <div className="comment-box">
            <div className="comment-header">
              <span className="comment-title">
                Nhận xét của giảng viên{comments.length > 0 ? ` (${comments.length})` : ''}
              </span>
              {comments.length === 0 && (
                <button
                  type="button"
                  className="comment-close-btn"
                  onClick={() => setShowNotes(false)}
                >
                  Ẩn
                </button>
              )}
            </div>

            {comments.length > 0 && (
              <ul className="comment-list">
                {comments.map(c => (
                  <li key={c.id} className="comment-item">
                    <span className="comment-item-text">{c.text}</span>
                    <span className="comment-item-meta">
                      {c.time && <span className="comment-item-time">{c.time}</span>}
                      <button
                        type="button"
                        className="comment-del-btn"
                        onClick={() => deleteComment(c.id)}
                        title="Xoá nhận xét"
                        aria-label="Xoá nhận xét"
                      >
                        ✕
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            )}

            <textarea
              className="comment-textarea"
              rows={2}
              placeholder="Nhập nhận xét rồi nhấn Enter để gửi…"
              value={draft}
              onChange={e => setDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  pushComment()
                }
              }}
            />
          </div>
        )}
      </div>

      {/* Reviewer / Teacher Actions */}
      <div className="acts">
        {mark ? (
          <div className="mark-status-group">
            <span className={`mark-status ${mark}`}>
              {mark === 'fixed' ? '✓ Đã xác nhận lỗi' : 'Đã bỏ qua'}
            </span>
            <button
              type="button"
              className="b2 ghost small"
              onClick={() => onMark(null)}
              title="Đặt lại trạng thái chưa duyệt"
            >
              Mở lại
            </button>
          </div>
        ) : (
          <div className="action-buttons">
            <button
              type="button"
              className="b2 primary"
              onClick={() => {
                onMark('fixed')
                onNext()
              }}
              title="Xác nhận đây là lỗi cần xử lý và chuyển mục tiếp"
            >
              ✓ Xác nhận lỗi
            </button>
            <button
              type="button"
              className="b2 ghost"
              onClick={() => {
                onMark('ignored')
                onNext()
              }}
              title="Bỏ qua vì không phải lỗi hoặc không áp dụng"
            >
              Không phải lỗi
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
