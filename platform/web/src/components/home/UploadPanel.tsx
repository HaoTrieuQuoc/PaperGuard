import { useEffect, useRef, useState } from 'react'
import { api } from '../../api'
import type { Health } from '../../types'

const ACCEPT = '.pdf,.zip,application/pdf,application/zip'

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${(bytes / Math.pow(k, i)).toFixed(1)} ${sizes[i]}`
}

/** Drop zone, check options (template, page limit, anonymous, strict, class/batch) and the upload itself. */
export default function UploadPanel({ health, batches, onUploaded }: {
  health: Health | null
  batches: string[]
  onUploaded: (batch: string) => void
}) {
  const [templates, setTemplates] = useState<{ id: string; name: string; description: string; page_limit: number | null }[]>([])
  const [template, setTemplate] = useState('springer_lncs')
  const [maxPages, setMaxPages] = useState<string>('')
  const [anonymous, setAnonymous] = useState(false)
  const [strict, setStrict] = useState(false)
  const [batch, setBatch] = useState('')
  const [stagedFiles, setStagedFiles] = useState<File[]>([])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ n: number; skipped: string[] } | null>(null)
  const [drag, setDrag] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.templates().then(t => {
      setTemplates(t)
      setTemplate(curr => (t[0] && !t.find(x => x.id === curr) ? t[0].id : curr))
    }).catch(() => {})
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
      const skipped = r.skipped
      const wasSingle = r.jobs.length === 1 && stagedFiles.length === 1 && !stagedFiles[0].name.toLowerCase().endsWith('.zip') && !skipped.length
      setStagedFiles([])
      if (input.current) input.current.value = ''
      if (wasSingle) {
        window.location.hash = `#/jobs/${r.jobs[0].id}/overview`
        return
      }
      setNotice({ n: r.jobs.length, skipped })
      onUploaded(batch.trim())
    } catch (e) {
      setErr(String((e as Error).message))
    } finally {
      setBusy(false)
    }
  }

  return (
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
  )
}
