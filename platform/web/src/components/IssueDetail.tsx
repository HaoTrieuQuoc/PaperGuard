import { useState } from 'react'
import { api } from '../api'
import type { Paper } from '../types'
import { SEV_HEX, where, type Issue, type ReviewState } from '../issues'

/** Body of an opened issue card: where the problem is, what is wrong, and editorial guidance. */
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

  const [copied, setCopied] = useState(false)
  const [showNotes, setShowNotes] = useState(false)
  const noteKey = `pg-note-${id}-${issue.key}`
  const [note, setNote] = useState(() => {
    try {
      return localStorage.getItem(noteKey) || ''
    } catch {
      return ''
    }
  })

  const copyLatex = (latex: string) => {
    navigator.clipboard.writeText(latex)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const saveNote = (val: string) => {
    setNote(val)
    try {
      if (val.trim()) {
        localStorage.setItem(noteKey, val)
      } else {
        localStorage.removeItem(noteKey)
      }
    } catch {
      // storage unavailable: keep in memory
    }
  }

  const guide = issue.rule.guide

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

      {/* Finding message */}
      <div className="issue-msg-box">
        <p className="msg">
          <b>Chi tiết:</b> {f.message}
        </p>
      </div>

      {/* Comparison: Expected vs Actual (changed to 'Trong bài' for academic editorial calm) */}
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

      {/* Editorial Rule Guidelines & Recommendations */}
      {(guide || issue.rule.description || issue.rule.reference) && (
        <div className="guide-box">
          <div className="guide-head">
            <span>Quy định Springer LNCS</span>
            {issue.rule.reference && (
              <span className="guide-ref" title={issue.rule.reference}>
                {issue.rule.reference}
              </span>
            )}
          </div>

          {(guide?.why || issue.rule.description) && (
            <p className="guide-why">{guide?.why ?? issue.rule.description}</p>
          )}

          {guide?.fix && guide.fix.length > 0 && (
            <div className="guide-fix-block">
              <span className="guide-subhead">Hướng dẫn khắc phục:</span>
              <ol className="guide-steps">
                {guide.fix.map((step, idx) => (
                  <li key={idx}>{step}</li>
                ))}
              </ol>
            </div>
          )}

          {guide?.latex && (
            <div className="guide-code-box">
              <div className="guide-code-bar">
                <span>LaTeX mẫu</span>
                <button
                  type="button"
                  onClick={() => copyLatex(guide.latex!)}
                  title="Sao chép đoạn mã LaTeX"
                >
                  {copied ? '✓ Đã sao chép' : 'Sao chép'}
                </button>
              </div>
              <pre>{guide.latex}</pre>
            </div>
          )}
        </div>
      )}

      {/* Teacher Notes / Comments section */}
      <div className="comment-section">
        {!showNotes && !note && (
          <button
            type="button"
            className="comment-toggle-btn"
            onClick={() => setShowNotes(true)}
          >
            💬 Thêm nhận xét của giảng viên…
          </button>
        )}

        {(showNotes || note) && (
          <div className="comment-box">
            <div className="comment-header">
              <span className="comment-title">Nhận xét của giảng viên:</span>
              <button
                type="button"
                className="comment-close-btn"
                onClick={() => setShowNotes(false)}
              >
                Ẩn
              </button>
            </div>
            <textarea
              className="comment-textarea"
              placeholder="Ghi chú đánh giá dành riêng cho bài này (ví dụ: Yêu cầu sinh viên chỉnh sửa trước khi nộp)…"
              value={note}
              onChange={e => saveNote(e.target.value)}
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

        <button
          type="button"
          className="b2 link next-btn"
          onClick={onNext}
          title="Chuyển sang mục tiếp theo (Phím tắt: J)"
        >
          Mục tiếp → <kbd className="act-kbd">J</kbd>
        </button>
      </div>
    </div>
  )
}
