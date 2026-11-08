import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Job, JobResult } from '../types'
import { STAGE_VI, fmtMs } from '../labels'
import Overview from '../components/Overview'
import FormatTab from '../components/FormatTab'
import ReferencesTab from '../components/ReferencesTab'

const TABS = [
  { id: 'overview', label: 'Tổng quan', ready: true },
  { id: 'format', label: 'Format', ready: true },
  { id: 'consistency', label: 'Consistency', ready: false },
  { id: 'references', label: 'References', ready: true },
  { id: 'memory', label: 'Memory', ready: false },
]

export default function JobView({ id, tab, focus }: { id: string; tab: string; focus?: string }) {
  const [job, setJob] = useState<Job | null>(null)
  const [result, setResult] = useState<JobResult | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    let stop = false
    setJob(null); setResult(null); setErr(null)
    const poll = async () => {
      try {
        const j = await api.job(id)
        if (stop) return
        setJob(j)
        if (j.status === 'done') { setResult(await api.result(id)); return }
        if (j.status === 'failed') return
        setTimeout(poll, 300)
      } catch (e) { if (!stop) setErr(String((e as Error).message)) }
    }
    poll()
    return () => { stop = true }
  }, [id])

  if (err) return <div className="card pad"><div className="alert bad">{err}</div><a href="#/">← Về trang chính</a></div>
  if (!job) return <div className="card pad muted">Đang tải…</div>

  const r = job.references
  const refCount = r && r.status === 'done' ? (r.attention ?? (r.PARTIAL ?? 0) + (r.MISMATCH ?? 0) + (r.NOT_FOUND ?? 0)) : null
  const go = (t: string, rule?: string) => { window.location.hash = `#/jobs/${id}/${t}${rule ? `/${rule}` : ''}` }
  return (
    <div className="jobview">
      <div className="job-head">
        <a href="#/" className="back">← Tất cả bài</a>
        <div className="job-title">
          <h1>{result?.paper.front.title?.text ?? job.file_name}</h1>
          <div className="muted small">{job.file_name}{result ? ` · ${result.paper.n_pages} trang` : ''} · mẫu {result?.format.template.name ?? job.template}
            {job.overrides['F-PAGE-07'] ? ` · tối đa ${String(job.overrides['F-PAGE-07'].max_pages)} trang` : ''}
            {job.overrides['F-FRONT-04'] ? ' · bản ẩn danh' : ''}{job.overrides['_mode'] ? ' · kiểm tra nghiêm ngặt' : ''}</div>
        </div>
        {result && <div className="job-actions">
          <a className="btn" href={api.reportUrl(id)}>Tải báo cáo (JSON)</a>
          <a className="btn ghost" href={api.pdfUrl(id)} target="_blank" rel="noreferrer">Mở PDF</a>
        </div>}
      </div>

      {job.status !== 'done' ? <Progress job={job} /> : !result ? <div className="card pad muted">Đang tải kết quả…</div> : (
        <>
          <nav className="tabs" role="tablist">
            {TABS.map(t => (
              <button key={t.id} role="tab" aria-selected={tab === t.id} className={`tab ${tab === t.id ? 'on' : ''} ${t.ready ? '' : 'soon'}`}
                      onClick={() => go(t.id)}>
                {t.label}{t.id === 'references' && refCount != null && refCount > 0 && <span className="count">{refCount}</span>}{t.id === 'format' && <span className="count">{new Set(result.format.findings.filter(f => f.tier !== 'advisory').map(f => f.rule_id)).size}</span>}
                {!t.ready && <span className="soon-tag">sắp có</span>}
              </button>
            ))}
          </nav>
          {tab === 'overview' && <Overview id={id} result={result} onGo={go} />}
          {tab === 'format' && <FormatTab id={id} result={result} focus={focus} />}
          {tab === 'references' && <ReferencesTab id={id} />}
          {!['overview', 'format', 'references'].includes(tab) && <ComingSoon name={TABS.find(t => t.id === tab)?.label ?? tab} result={result} />}
        </>
      )}
    </div>
  )
}

function Progress({ job }: { job: Job }) {
  const idx = job.stage ? job.stages.indexOf(job.stage) : -1
  return (
    <div className="card pad progress">
      {job.status === 'failed' ? (
        <div className="alert bad"><b>Xử lý thất bại.</b> {job.error}</div>
      ) : (
        <>
          <p className="muted">{job.status === 'queued' ? `Đang chờ trong hàng đợi${job.queue_position ? ` (vị trí ${job.queue_position + 1})` : ''}…` : 'Đang kiểm tra bài, thường mất vài giây…'}</p>
          <ol className="stepper">
            {job.stages.map((s, i) => (
              <li key={s} className={i < idx ? 'done' : i === idx ? 'now' : ''}>
                <span className="dot">{i < idx ? '✓' : i + 1}</span>{STAGE_VI[s] ?? s}
              </li>
            ))}
          </ol>
        </>
      )}
      {job.timings && <p className="muted small">Tổng {fmtMs(job.timings.total_ms)}</p>}
    </div>
  )
}

function ComingSoon({ name, result }: { name: string; result: JobResult }) {
  const p = result.paper
  const info: Record<string, string> = {
    Consistency: `Sẽ dùng PG-FactTagger và PG-ClaimMatcher để so số liệu giữa Abstract, Method, Results, Conclusion và bảng. PaperIR của bài này đã sẵn ${p.sections.length} đề mục và ${p.captions.filter(c => c.kind === 'table').length} bảng để module dùng lại.`,
    References: `Sẽ đối chiếu citation trong bài với ${p.references.entries.length} mục tài liệu đã tách sẵn, và kiểm tra DOI/tên bài với Crossref, OpenAlex, Semantic Scholar.`,
    Memory: 'Sẽ cắt bài theo đề mục, tạo embedding và tìm bài/đoạn tương tự trong kho bài đã xử lý (pgvector/Qdrant).',
  }
  return (
    <div className="card pad soon-card">
      <h2>{name} · sắp có</h2>
      <p>{info[name] ?? 'Module này đang được phát triển.'}</p>
      <p className="muted small">Các module sau đọc chung PaperIR do bước “Dựng cấu trúc” tạo ra, nên không cần chạy lại LayoutNet.</p>
    </div>
  )
}
