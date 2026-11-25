import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Job, JobResult } from '../types'
import { JOB_TABS as TABS, STAGE_VI, fmtMs } from '../labels'
import { useJobGrading, type ModuleKey } from '../hooks/useGrading'
import Overview from '../components/Overview'
import FormatTab from '../components/FormatTab'
import ConsistencyTab from '../components/ConsistencyTab'
import ReferencesTab from '../components/ReferencesTab'
import MemoryTab from '../components/MemoryTab'
import { AlertIcon } from '../components/ui/icons'

export default function JobView({ id, tab, focus }: { id: string; tab: string; focus?: string }) {
  const [job, setJob] = useState<Job | null>(null)
  const [result, setResult] = useState<JobResult | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [retrying, setRetrying] = useState(false)
  const [retryNonce, setRetryNonce] = useState(0)
  const { state: grading, setGraded, setModuleDone } = useJobGrading(id)

  async function handleRetry() {
    setRetrying(true)
    try {
      const updated = await api.retry(id)
      setJob(updated)
      setResult(null)
      setRetryNonce(n => n + 1)
    } catch (e) {
      alert((e as Error).message)
    } finally {
      setRetrying(false)
    }
  }

  useEffect(() => {
    let stop = false
    setJob(null)
    setResult(null)
    setErr(null)

    const poll = async () => {
      try {
        const j = await api.job(id)
        if (stop) return
        setJob(j)
        if (j.status === 'done') {
          const res = await api.result(id)
          if (!stop) setResult(res)
          return
        }
        if (j.status === 'failed') return
        setTimeout(poll, 400)
      } catch (e) {
        if (!stop) setErr(String((e as Error).message))
      }
    }
    poll()
    return () => {
      stop = true
    }
  }, [id, retryNonce])

  if (err) {
    return (
      <div className="card pad" style={{ maxWidth: 680, margin: '24px auto' }}>
        <div className="alert bad" style={{ marginBottom: 16 }}>
          <b>Không tải được bài nộp:</b> {err}
        </div>
        <a href="#/" className="btn ghost">← Quay lại danh sách bài</a>
      </div>
    )
  }

  if (!job) {
    return (
      <div className="card pad muted" style={{ textAlign: 'center', padding: '48px 24px' }}>
        <div className="badge-dot info pulse" style={{ width: 10, height: 10, margin: '0 auto 12px' }} />
        <p>Đang tải thông tin bài nộp…</p>
      </div>
    )
  }

  // Calculate format issues count
  const formatIssuesCount = result?.format
    ? new Set(result.format.findings.filter(f => f.tier !== 'advisory').map(f => f.rule_id)).size
    : job.summary?.rejected
    ? 1
    : ((job.summary?.by_severity.error ?? 0) + (job.summary?.by_severity.warning ?? 0))

  // Calculate references attention count
  const r = job.references
  const refCount =
    r && r.status === 'done'
      ? (r.attention ?? ((r.PARTIAL ?? 0) + (r.MISMATCH ?? 0) + (r.NOT_FOUND ?? 0) + (r.unresolved ?? 0)))
      : null

  const c = job.consistency
  const consCount = c && !c.error && c.findings != null ? c.findings : null
  const memCount = job.memory && !job.memory.error ? job.memory.matches : null
  const memLocal = job.memory && !job.memory.error ? (job.memory.local_alerts ?? 0) : 0
  const titleText = result?.paper.front.title?.text ?? job.summary?.title ?? job.file_name
  const authorsText = cleanAuthors(job.summary?.authors, result?.paper.front.authors?.text)
  const rejected = result?.format.rejected ?? job.summary?.rejected

  const go = (t: string, rule?: string) => {
    window.location.hash = `#/jobs/${id}/${t}${rule ? `/${rule}` : ''}`
  }

  const NEXT_MODULE: Record<ModuleKey, { next: string; label: string }> = {
    format: { next: 'references', label: 'Xác nhận Format → References' },
    references: { next: 'consistency', label: 'Xác nhận References → Consistency' },
    consistency: { next: 'memory', label: 'Xác nhận Consistency → Memory' },
    memory: { next: 'overview', label: 'Xác nhận Memory → Tổng quan' },
  }

  const isModuleTab = (t: string): t is ModuleKey =>
    t === 'format' || t === 'references' || t === 'consistency' || t === 'memory'

  return (
    <div className="jobview">
      {/* Unified Academic Header */}
      <section className="job-header-card">
        {/* Navigation row & status pill */}
        <div className="job-head-top">
          <a href="#/" className="back-link">
            ← Tất cả bài nộp
          </a>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {job.batch && (
              <span className="meta-pill batch" title="Lớp học phần / Đợt chấm">
                Lớp / Đợt: {job.batch}
              </span>
            )}

            {job.status === 'done' && (
              <span className="chip st-done">
                <span className="badge-dot ok" />
                Hoàn tất
              </span>
            )}
            {job.status === 'running' && (
              <span className="chip st-running">
                <span className="badge-dot running pulse" />
                Đang kiểm tra…
              </span>
            )}
            {job.status === 'queued' && (
              <span className="chip st-queued">
                <span className="badge-dot queued" />
                Chờ kiểm tra {job.queue_position != null ? `(#${job.queue_position + 1})` : ''}
              </span>
            )}
            {job.status === 'failed' && (
              <span className="chip st-failed">
                <span className="badge-dot bad" />
                Thất bại
              </span>
            )}
          </div>
        </div>

        {/* Title, Authors, and Action Bar */}
        <div className="job-head">
          <div className="job-title-block">
            <div className="job-title-row">
              <h1>{titleText}</h1>
            </div>

            {/* Authors Subline */}
            {authorsText && (
              <div className="job-meta-strip">
                <span className="meta-item" title="Tác giả / Sinh viên">
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                    <circle cx="12" cy="7" r="4" />
                  </svg>
                  <b>{authorsText}</b>
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Diagnostic Notice for Wrong Template / Rejection */}
        {rejected && (
          <div className="rejection-banner">
            <span className="rej-icon"><AlertIcon /></span>
            <div>
              <b>Chẩn đoán sai mẫu: Bài không đúng mẫu chuẩn Springer LNCS</b>
              <p>
                {rejected.message || 'Phát hiện bài trình bày theo mẫu hai cột (chuẩn IEEE/ACM) hoặc cấu trúc không tương thích. Toàn bộ đối soát chi tiết được tạm dừng để tránh báo lỗi giả định dây chuyền.'}
              </p>
            </div>
          </div>
        )}

        {/* Sub-navigation Tabs + Confirm Action */}
        {job.status === 'done' && (
          <div className="job-tabs-bar">
            <nav className="tabs" role="tablist" aria-label="Job navigation tabs">
              {TABS.map(t => {
                const isSelected = tab === t.id
                const modDone = isModuleTab(t.id) && Boolean(grading.modules[t.id])
                return (
                  <button
                    key={t.id}
                    role="tab"
                    aria-selected={isSelected}
                    className={`tab ${isSelected ? 'on' : ''} ${t.ready ? '' : 'soon'}`}
                    onClick={() => go(t.id)}
                  >
                    {modDone && (
                      <span className="tab-done-check" title={`Đã xác nhận ${t.label}`}>
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M20 6 9 17l-5-5" />
                        </svg>
                      </span>
                    )}
                    <span>{t.label}</span>

                    {/* Format issue count */}
                    {t.id === 'format' && formatIssuesCount > 0 && (
                      <span className="count bad" title={`${formatIssuesCount} lỗi định dạng cần sửa`}>
                        {formatIssuesCount}
                      </span>
                    )}

                    {/* References attention count */}
                    {t.id === 'references' && refCount != null && refCount > 0 && (
                      <span className="count warn" title={`${refCount} tài liệu tham khảo cần chú ý`}>
                        {refCount}
                      </span>
                    )}

                    {t.id === 'consistency' && consCount != null && consCount > 0 && (
                      <span className={`count ${c?.incompatible ? 'bad' : 'warn'}`} title={`${consCount} cặp field không hợp nhau`}>
                        {consCount}
                      </span>
                    )}

                    {t.id === 'memory' && memCount != null && (memCount > 0 || memLocal > 0) && (
                      <span
                        className={`count ${memCount > 0 ? 'bad' : 'warn'}`}
                        title={memCount > 0 ? `${memCount} bài tương đồng ≥ 50%` : `${memLocal} bài cảnh báo trùng cục bộ (> 40% lexical)`}
                      >
                        {memCount > 0 ? memCount : memLocal}
                      </span>
                    )}

                    {!t.ready && <span className="soon-tag">Sắp có</span>}
                  </button>
                )
              })}
            </nav>

            <div className="job-confirm-slot">
              {tab === 'overview' ? (
                <button
                  type="button"
                  className={`btn small btn-confirm-grade ${grading.graded ? 'is-done' : 'primary'}`}
                  onClick={() => setGraded(!grading.graded)}
                  title={grading.graded ? 'Bấm để chuyển lại trạng thái Chưa chấm' : 'Xác nhận bài nộp này đã được chấm xong'}
                >
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M20 6 9 17l-5-5" />
                  </svg>
                  <span>{grading.graded ? 'Đã chấm xong' : 'Xác nhận đã chấm xong'}</span>
                </button>
              ) : isModuleTab(tab) ? (
                <button
                  type="button"
                  className={`btn small btn-confirm-grade ${grading.modules[tab] ? 'is-done' : 'primary'}`}
                  onClick={() => {
                    setModuleDone(tab, true)
                    go(NEXT_MODULE[tab].next)
                  }}
                  title="Đánh dấu hoàn tất module này và chuyển ngay sang module tiếp theo"
                >
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M20 6 9 17l-5-5" />
                  </svg>
                  <span>{NEXT_MODULE[tab].label}</span>
                </button>
              ) : null}
            </div>
          </div>
        )}
      </section>

      {/* Main Content Area */}
      {job.status !== 'done' ? (
        <Progress job={job} onRetry={handleRetry} retrying={retrying} />
      ) : !result ? (
        <div className="card pad muted" style={{ textAlign: 'center', padding: '36px 20px' }}>
          Đang hoàn tất tải kết quả kiểm tra…
        </div>
      ) : (
        <>
          {tab === 'overview' && <Overview id={id} result={result} onGo={go} />}
          {tab === 'format' && <FormatTab id={id} result={result} focus={focus} />}
          {tab === 'consistency' && <ConsistencyTab id={id} result={result} />}
          {tab === 'references' && <ReferencesTab id={id} />}
          {tab === 'memory' && <MemoryTab id={id} result={result} />}
          {!['overview', 'format', 'consistency', 'references', 'memory'].includes(tab) && (
            <ComingSoon name={TABS.find(t => t.id === tab)?.label ?? tab} result={result} />
          )}
        </>
      )}
    </div>
  )
}

function cleanAuthors(summaryAuthors?: string[], rawBlock?: string | null): string | null {
  const noiseRe = /(https?:\/\/|www\.|github\.com|gitlab\.com|arxiv\.org|orcid|@|\b(university|institute|department|faculty|school|laboratory|lab|college|center|centre|corp|inc\.|ltd\.|research|hospital|academy|trường|đại học|khoa|viện|học viện)\b)/i
  const cleanName = (s: string) =>
    s
      .replace(/https?:\/\/\S+/gi, '')
      .replace(/\S+@\S+/g, '')
      .replace(/\[[^\]]*\]|\([^)]*\)/g, '')
      .replace(/[0-9*†‡§¶]+/g, '')
      .replace(/\s+/g, ' ')
      .trim()

  const filterList = (items: string[]) =>
    items
      .map(cleanName)
      .filter(s => s.length >= 2 && s.length <= 50 && !noiseRe.test(s) && /[a-zA-ZÀ-ỹ]/.test(s))

  if (summaryAuthors?.length) {
    const cleaned = filterList(summaryAuthors)
    if (cleaned.length) return cleaned.join(', ')
  }

  if (rawBlock) {
    const firstLine = rawBlock.split(/\r?\n/)[0] ?? ''
    const parts = firstLine.split(/,|;|\band\b|&/i)
    const cleaned = filterList(parts)
    if (cleaned.length) return cleaned.join(', ')
  }

  return null
}

function Progress({ job, onRetry, retrying }: { job: Job; onRetry: () => void; retrying: boolean }) {
  const idx = job.stage ? job.stages.indexOf(job.stage) : -1

  return (
    <div className="card pad progress-card" style={{ maxWidth: 640, margin: '20px auto' }}>
      {job.status === 'failed' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="alert bad">
            <b>Xử lý bài nộp thất bại.</b> {job.error}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <button
              type="button"
              className="btn primary small"
              disabled={retrying}
              onClick={onRetry}
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
                <path d="M21 3v5h-5" />
              </svg>
              <span>{retrying ? 'Đang đưa vào hàng đợi…' : 'Chấm lại bài này'}</span>
            </button>
            <a href="#/" className="btn ghost small">← Quay lại danh sách</a>
          </div>
        </div>
      ) : (
        <>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
            <h3 style={{ margin: 0 }}>Tiến trình thẩm định bài báo</h3>
            {job.timings && <span className="muted small tabular">Tổng thời gian: {fmtMs(job.timings.total_ms)}</span>}
          </div>

          <ol className="stepper">
            {job.stages.map((s, i) => (
              <li key={s} className={i < idx ? 'done' : i === idx ? 'now' : ''}>
                <span className="dot">{i < idx ? '✓' : i + 1}</span>
                <span>{STAGE_VI[s] ?? s}</span>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  )
}

function ComingSoon({ name, result }: { name: string; result: JobResult }) {
  const p = result.paper
  const info: Record<string, string> = {
    Consistency: `Model 2 (FieldTagger) nhận diện các field (model, dataset, metric, hyperparameter, giá trị) trong từng câu và Model 3 (FieldCompat) kiểm tra các cặp field có hợp nhau không. PaperIR đã trích xuất sẵn ${p.sections.length} đề mục để phân tích.`,
    References: `Đối chiếu mọi trích dẫn trong thân bài với ${p.references.entries.length} mục tài liệu tham khảo, đồng thời tra cứu tự động trên Crossref, OpenAlex và Semantic Scholar để phát hiện tài liệu ảo hoặc sai lệch số trang.`,
    Memory: `Hệ thống sẽ phân đoạn bài báo theo đề mục, tạo semantic embedding và đối chiếu với kho bài đã chấm (pgvector/Qdrant) để phát hiện bài đã đăng trên arXiv, bài từng xuất bản tại hội nghị khác, hoặc tỷ lệ tự trích dẫn bất thường.`,
  }

  return (
    <div className="card pad soon-card">
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
        <h2>{name}</h2>
        <span className="soon-tag">Đang phát triển</span>
      </div>
      <p style={{ lineHeight: 1.6, color: 'var(--ink2)', margin: 0 }}>
        {info[name] ?? 'Module nâng cao này đang được hoàn thiện.'}
      </p>
    </div>
  )
}
