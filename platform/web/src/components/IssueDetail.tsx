import { api } from '../api'
import type { Paper } from '../types'
import { SEV_HEX, where, type Issue, type ReviewState } from '../issues'

/** Body of an opened issue card: where the problem is and what exactly is wrong. */
export default function IssueBody({ id, issue, occ, setOcc, paper, mark, onMark, onNext }: {
  id: string; issue: Issue; occ: number; setOcc: (k: number) => void; paper: Paper
  mark?: ReviewState; onMark: (v: ReviewState | null) => void; onNext: () => void
}) {
  const n = issue.findings.length
  const f = issue.findings[Math.min(occ, n - 1)]
  const ev = f.evidence.find(e => e.bbox) ?? f.evidence[0]
  const pg = ev ? paper.pages[ev.page - 1] : undefined

  return (
    <div className="ibody">
      <div className="loc">
        <span className="loc-where">📍 {ev ? where(ev.page, ev.bbox, pg?.height) : 'Toàn bài'}</span>
        {n > 1 && (
          <span className="occ">
            <button onClick={() => setOcc((occ - 1 + n) % n)} aria-label="Chỗ trước">‹</button>
            <span>{Math.min(occ, n - 1) + 1}/{n}</span>
            <button onClick={() => setOcc((occ + 1) % n)} aria-label="Chỗ sau">›</button>
          </span>
        )}
      </div>

      {ev?.bbox && (
        <figure className="crop">
          <img src={api.cropUrl(id, ev.page, ev.bbox, SEV_HEX[issue.severity])} alt="Vùng có vấn đề" />
        </figure>
      )}

      <p className="msg"><b>Lỗi:</b> {f.message}</p>
      {(f.expected || f.actual) && (
        <div className="compare">
          <div className="want"><span>Theo mẫu LNCS</span><b>{f.expected ?? '—'}</b></div>
          <div className="have"><span>Bài của bạn</span><b>{f.actual ?? '—'}</b></div>
        </div>
      )}
      {f.confidence < 1 && <p className="hint">Độ tin cậy {Math.round(f.confidence * 100)}%: hãy nhìn vùng khoanh để xác nhận.</p>}

      <div className="acts">
        {mark ? (
          <button className="b2 ghost" onClick={() => onMark(null)}>Mở lại</button>
        ) : <>
          <button className="b2 primary" onClick={() => { onMark('fixed'); onNext() }}>✓ Đã sửa</button>
          <button className="b2 ghost" onClick={() => { onMark('ignored'); onNext() }} title="Phát hiện sai hoặc không áp dụng cho bài này">Bỏ qua</button>
        </>}
        <button className="b2 link" onClick={onNext}>Mục tiếp →</button>
      </div>
    </div>
  )
}
