import { useEffect, useState } from 'react'
import { api } from '../api'
import type { ConsReport, JobResult, MemoryReport, RefCounts, RefReport } from '../types'
import { LABEL_COLORS, LABEL_DESC, LABEL_ORDER, STAGE_VI } from '../labels'
import { buildIssues } from '../issues'
import overviewCss from '../styles/overview.css?inline'   // mounted with the component only

const SEV_TEXT = { error: 'Bắt buộc sửa', warning: 'Nên sửa', info: 'Gợi ý' } as const
const sec = (ms: number | undefined | null) =>
  ms == null ? '—' : `${(ms / 1000).toFixed(1).replace('.', ',')} giây`

const CheckIcon = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M20 6 9 17l-5-5" />
  </svg>
)

const ShieldCheckIcon = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />
    <path d="m9 12 2 2 4-4" />
  </svg>
)

const AlertCircleIcon = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="10" />
    <line x1="12" x2="12" y1="8" y2="12" />
    <line x1="12" x2="12.01" y1="16" y2="16" />
  </svg>
)

const LoaderIcon = () => (
  <svg className="ov-spin" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round" aria-hidden="true">
    <path d="M21 12a9 9 0 1 1-6.219-8.56" />
  </svg>
)

const ChevronDownIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polyline points="6 9 12 15 18 9" />
  </svg>
)

export interface OverviewProps {
  id: string
  result: JobResult
  onGo?: (tab: string, rule?: string) => void
  onSelectTab?: (tab: string) => void
  onSelectIssue?: (ruleId: string) => void
}

type RibbonStatus = 'err' | 'ok' | 'run'
type PipeId = 'format' | 'refs' | 'cons' | 'memory'

export default function Overview({ id, result, onGo, onSelectTab, onSelectIssue }: OverviewProps) {
  const { paper, format, timings: t } = result
  const issues = buildIssues(format)
  const todo = issues.filter(i => !i.advisory)
  const tips = issues.filter(i => i.advisory).length
  const nErr = todo.filter(i => i.severity === 'error').length
  const nWarn = todo.length - nErr
  const core = format.summary.core

  const [showProfile, setShowProfile] = useState(false)
  const [showTech, setShowTech] = useState(false)
  const [activePipe, setActivePipe] = useState<PipeId>('format')

  const [refReport, setRefReport] = useState<RefReport | null>(null)
  const [consReport, setConsReport] = useState<ConsReport | null>(null)
  const [consFailed, setConsFailed] = useState(false)
  const [memReport, setMemReport] = useState<MemoryReport | null>(null)
  const [memFailed, setMemFailed] = useState(false)

  useEffect(() => {
    let stop = false
    setConsReport(null)
    setConsFailed(false)
    if (format.rejected) return
    api.consistency(id).then(r => { if (!stop) setConsReport(r) }).catch(() => { if (!stop) setConsFailed(true) })
    return () => { stop = true }
  }, [id, format.rejected])

  useEffect(() => {
    let stop = false
    setMemReport(null)
    setMemFailed(false)
    api.memory(id).then(r => { if (!stop) setMemReport(r) }).catch(() => { if (!stop) setMemFailed(true) })
    return () => { stop = true }
  }, [id])

  const navigate = (tab: string, rule?: string) => {
    if (onGo) onGo(tab, rule)
    if (onSelectTab) onSelectTab(tab)
    if (rule && onSelectIssue) onSelectIssue(rule)
  }

  useEffect(() => {
    let stop = false
    let timer: number | undefined
    const loadRefs = () => {
      api.references(id).then(r => {
        if (stop) return
        setRefReport(r)
        if (r.online.status === 'pending' || r.online.status === 'running') {
          timer = window.setTimeout(loadRefs, 1500)
        }
      }).catch(() => {})
    }
    loadRefs()
    return () => { stop = true; window.clearTimeout(timer) }
  }, [id])

  const passed = format.rules.filter(r => r.status === 'pass' && r.tier !== 'advisory').length
  const totalCore = core?.applicable ?? (passed + todo.length)
  const rejected = format.rejected

  // Reference statistics
  const refTotal = refReport?.entries.length ?? paper.references.entries.length
  const refCounts = refReport ? (refReport.summary.counts ?? fallbackCounts(refReport)) : null
  const refRunning = Boolean(refReport && (refReport.online.status === 'pending' || refReport.online.status === 'running'))

  // Consistency statistics
  const consInc = consReport?.findings.filter(f => f.label === 'INCOMPATIBLE').length ?? 0
  const consUnu = (consReport?.findings.length ?? 0) - consInc
  const consNamed = consReport?.card
    ? (['MODEL', 'DATASET', 'METRIC'] as const).filter(k => consReport.card![k] !== 'NOT_MENTIONED').length
    : 0

  // Memory statistics
  const memTop = memReport?.matches[0]
  const memLocal = memReport?.local_alerts?.[0]

  // Build 4-module Ribbon data (strict 3 colors: err=red, ok=green, run=blue)
  const formatRibbon: { status: RibbonStatus; val: string; sub: string } = rejected
    ? { status: 'err', val: 'Sai mẫu', sub: rejected.message }
    : todo.length > 0
    ? { status: 'err', val: `${todo.length} cần sửa`, sub: `${passed}/${totalCore} đạt${tips ? ` · ${tips} gợi ý` : ''}` }
    : { status: 'ok', val: 'Đạt chuẩn', sub: `${passed}/${totalCore} đạt${tips ? ` · ${tips} gợi ý` : ''}` }

  const refRibbon: { status: RibbonStatus; val: string; sub: string } = rejected
    ? { status: 'err', val: 'Bỏ qua', sub: 'Bài sai cấu trúc mẫu LNCS' }
    : !refReport
    ? { status: 'run', val: 'Đang tải…', sub: 'Kết nối Crossref / OpenAlex' }
    : refRunning
    ? { status: 'run', val: 'Đang tra cứu…', sub: `${refReport.online.done}/${refTotal} mục` }
    : !refTotal
    ? { status: 'ok', val: '0 mục', sub: 'Không có danh mục TLTK' }
    : (refCounts?.problem ?? 0) > 0
    ? {
        status: 'err',
        val: `${refCounts?.ok ?? 0}/${refTotal} đạt`,
        sub: `${refCounts?.problem ?? 0} nghi vấn${refCounts?.web ? ` · ${refCounts.web} nguồn web` : ''}`,
      }
    : {
        status: 'ok',
        val: `${refCounts?.ok ?? 0}/${refTotal} đạt`,
        sub: refCounts?.web ? `${refCounts.web} nguồn web` : 'Tất cả đã xác minh',
      }

  const consRibbon: { status: RibbonStatus; val: string; sub: string } = rejected
    ? { status: 'err', val: 'Bỏ qua', sub: 'Bài sai cấu trúc mẫu LNCS' }
    : consFailed || consReport?.error || (consReport && !consReport.available)
    ? { status: 'err', val: 'Chưa chạy', sub: consReport?.error || consReport?.reason || 'Model chưa sẵn sàng' }
    : !consReport
    ? { status: 'run', val: 'Đang chạy…', sub: 'FieldTagger & FieldCompat' }
    : consReport.findings.length > 0
    ? {
        status: 'err',
        val: consInc > 0 ? `${consInc} không hợp lệ` : `${consUnu} bất thường`,
        sub: `${consReport.n_pairs ?? 0} cặp kiểm tra · ${consNamed}/3 field`,
      }
    : {
        status: 'ok',
        val: 'Đạt chuẩn',
        sub: `${consReport.n_pairs ?? 0} cặp kiểm tra · ${consNamed}/3 field`,
      }

  const memRibbon: { status: RibbonStatus; val: string; sub: string } =
    memFailed || memReport?.error || (memReport && !memReport.available)
      ? { status: 'err', val: 'Chưa chạy', sub: memReport?.error || 'Paper Memory chưa sẵn sàng' }
      : !memReport
      ? { status: 'run', val: 'Đang quét…', sub: 'Đối chiếu ngữ nghĩa & từ vựng' }
      : memTop
      ? {
          status: 'err',
          val: `Giống ${memTop.similarity_pct.toFixed(1)}%`,
          sub: `${memReport.matches.length} bài khớp${memTop.batch ? ` · Lớp ${memTop.batch}` : ''}`,
        }
      : memLocal
      ? {
          status: 'err',
          val: `Trùng cục bộ ${(memLocal.max_lexical_pct ?? 0).toFixed(0)}%`,
          sub: memLocal.batch ? `Lớp ${memLocal.batch}` : 'Phát hiện trùng đoạn cục bộ',
        }
      : {
          status: 'ok',
          val: 'Sạch',
          sub: 'Không có dấu hiệu đạo văn',
        }

  // LayoutNet v2 12-label distribution
  const counts: Record<string, number> = {}
  paper.blocks.forEach(b => { counts[b.label] = (counts[b.label] ?? 0) + 1 })

  // Full 4-module Technical Pipeline (each module has its own distinct color)
  const formatMs = t.total_ms || (t.parse_ms + t.layout_ms + t.structure_ms + t.format_ms)
  const consMs = consReport?.elapsed_ms ?? 0
  const memMs = memReport?.elapsed_ms ?? 0
  const refEstMs = refReport ? Math.max(400, refTotal * 35) : 0
  const totalPipelineMs = Math.max(formatMs + refEstMs + consMs + memMs, 1)

  const pipelines: {
    id: PipeId
    no: string
    name: string
    engine: string
    elapsed: string
    ms: number
    color: string
    output: string
    steps: { name: string; time: string }[]
  }[] = [
    {
      id: 'format',
      no: '01',
      name: 'Format',
      engine: 'PyMuPDF + LayoutNet v2',
      elapsed: sec(formatMs),
      ms: formatMs,
      color: 'var(--chart-2)',
      output: `${totalCore} tiêu chí · ${paper.blocks.length} khối bố cục`,
      steps: [
        { name: STAGE_VI.parse, time: sec(t.parse_ms) },
        { name: STAGE_VI.layout, time: sec(t.layout_ms) },
        { name: STAGE_VI.structure, time: sec(t.structure_ms) },
        { name: STAGE_VI.format, time: sec(t.format_ms) },
      ],
    },
    {
      id: 'refs',
      no: '02',
      name: 'Reference',
      engine: 'Crossref · OpenAlex · arXiv',
      elapsed: refRunning ? 'Đang chạy…' : refReport ? `${refTotal} mục` : '—',
      ms: refEstMs,
      color: 'var(--chart-3)',
      output: refReport ? `${refCounts?.ok ?? 0}/${refTotal} xác minh` : 'Chờ kết quả',
      steps: [
        { name: 'Tách danh mục TLTK & ánh xạ trích dẫn trong bài', time: `${refTotal} mục` },
        { name: 'Tra cứu song song Crossref / OpenAlex / arXiv', time: refReport?.online.status === 'done' ? 'Hoàn tất' : refReport?.online.status ?? '—' },
        { name: 'So khớp tác giả, năm, tiêu đề & mục chưa trích dẫn', time: refCounts ? `${refCounts.problem} nghi vấn` : '—' },
      ],
    },
    {
      id: 'cons',
      no: '03',
      name: 'Consistency',
      engine: 'FieldTagger (M2) + FieldCompat (M3)',
      elapsed: consReport?.elapsed_ms != null ? sec(consReport.elapsed_ms) : '—',
      ms: consMs || 600,
      color: '#7C3AED',
      output: consReport ? `${consReport.n_pairs ?? 0} cặp · ${consReport.findings.length} phát hiện` : 'Chờ kết quả',
      steps: [
        { name: 'Gán nhãn 8 thực thể khoa học (Model, Dataset, Metric…)', time: `${consReport?.n_sentences ?? 0} câu` },
        { name: 'Ghép cặp thực thể trong từng câu thực nghiệm', time: `${consReport?.n_pairs ?? 0} cặp` },
        { name: 'Phân loại tương thích (Compatible / Unusual / Incompatible)', time: consReport?.elapsed_ms != null ? sec(consReport.elapsed_ms) : '—' },
      ],
    },
    {
      id: 'memory',
      no: '04',
      name: 'Paper Memory',
      engine: 'Hybrid Semantic + Lexical Index',
      elapsed: memReport?.elapsed_ms != null ? sec(memReport.elapsed_ms) : '—',
      ms: memMs || 400,
      color: 'var(--chart-4)',
      output: memReport ? `${memReport.query_chunks ?? 0} đoạn phân tích` : 'Chờ kết quả',
      steps: [
        { name: 'Phân đoạn văn bản theo từng đề mục bài viết', time: `${memReport?.query_chunks ?? 0} đoạn` },
        { name: 'Nhúng vector ngữ nghĩa & tính chồng lấn từ vựng', time: memReport?.corpus?.search_mode ?? 'Hybrid' },
        { name: 'Truy vấn top-K & kiểm tra ngưỡng đạo văn cục bộ', time: memReport?.elapsed_ms != null ? sec(memReport.elapsed_ms) : '—' },
      ],
    },
  ]

  const activePipeline = pipelines.find(p => p.id === activePipe) ?? pipelines[0]

  const renderRibbonIcon = (status: RibbonStatus, isMemory = false) => {
    if (status === 'run') return <LoaderIcon />
    if (status === 'err') return <AlertCircleIcon />
    return isMemory ? <ShieldCheckIcon /> : <CheckIcon />
  }

  return (
    <div className="overview editorial-sheet">
      <style>{overviewCss}</style>

      {/* 1. UNIFIED 4-MODULE RIBBON (3-COLOR SEMANTIC: RED=ERR, GREEN=OK, BLUE=RUNNING) */}
      <section className="ov-ribbon" aria-label="Tổng quan 4 lớp kiểm tra">
        <div className="ov-ribbon-grid">
          <div
            className={`ov-r-cell ${formatRibbon.status}`}
            onClick={() => navigate('format', todo[0]?.key)}
            role="button"
            tabIndex={0}
            onKeyDown={e => e.key === 'Enter' && navigate('format', todo[0]?.key)}
          >
            <div className="ov-r-head">
              <span>Format</span>
              <span className="ov-r-link">Chi tiết →</span>
            </div>
            <div className={`ov-r-val ${formatRibbon.status}`}>
              {renderRibbonIcon(formatRibbon.status)}
              <span>{formatRibbon.val}</span>
            </div>
            <div className="ov-r-sub" title={formatRibbon.sub}>{formatRibbon.sub}</div>
          </div>

          <div
            className={`ov-r-cell ${refRibbon.status}`}
            onClick={() => !rejected && navigate('references')}
            role="button"
            tabIndex={0}
            onKeyDown={e => e.key === 'Enter' && !rejected && navigate('references')}
          >
            <div className="ov-r-head">
              <span>Reference</span>
              {!rejected && <span className="ov-r-link">Chi tiết →</span>}
            </div>
            <div className={`ov-r-val ${refRibbon.status}`}>
              {renderRibbonIcon(refRibbon.status)}
              <span>{refRibbon.val}</span>
            </div>
            <div className="ov-r-sub" title={refRibbon.sub}>{refRibbon.sub}</div>
          </div>

          <div
            className={`ov-r-cell ${consRibbon.status}`}
            onClick={() => !rejected && consReport?.available && navigate('consistency')}
            role="button"
            tabIndex={0}
            onKeyDown={e => e.key === 'Enter' && !rejected && consReport?.available && navigate('consistency')}
          >
            <div className="ov-r-head">
              <span>Consistency</span>
              {!rejected && consReport?.available && <span className="ov-r-link">Chi tiết →</span>}
            </div>
            <div className={`ov-r-val ${consRibbon.status}`}>
              {renderRibbonIcon(consRibbon.status)}
              <span>{consRibbon.val}</span>
            </div>
            <div className="ov-r-sub" title={consRibbon.sub}>{consRibbon.sub}</div>
          </div>

          <div
            className={`ov-r-cell ${memRibbon.status}`}
            onClick={() => memReport?.available && navigate('memory')}
            role="button"
            tabIndex={0}
            onKeyDown={e => e.key === 'Enter' && memReport?.available && navigate('memory')}
          >
            <div className="ov-r-head">
              <span>Paper Memory</span>
              {memReport?.available && <span className="ov-r-link">Chi tiết →</span>}
            </div>
            <div className={`ov-r-val ${memRibbon.status}`}>
              {renderRibbonIcon(memRibbon.status, true)}
              <span>{memRibbon.val}</span>
            </div>
            <div className="ov-r-sub" title={memRibbon.sub}>{memRibbon.sub}</div>
          </div>
        </div>
      </section>

      {/* 2 & 3. Priority Issues & Category Breakdown (preserved) */}
      <div className="ov-grid two">
        <section className="card">
          <div className="rubric-header">
            <h3>Yêu cầu chỉnh sửa quy chuẩn cần ưu tiên</h3>
            <span className="card-sub">{todo.length ? `${nErr} bắt buộc · ${nWarn} nên sửa` : 'Đã đạt chuẩn'}</span>
          </div>
          {todo.length === 0 ? (
            <p className="muted small" style={{ margin: '14px 0' }}>Không ghi nhận lỗi định dạng nào trong các tiêu chí bắt buộc.</p>
          ) : (
            <ol className="todo">
              {todo.slice(0, 6).map(i => (
                <li key={i.key}>
                  <button onClick={() => navigate('format', i.key)}>
                    <span className={`no ${i.severity}`}>{i.no}</span>
                    <span className="body">
                      <b>{i.rule.guide?.issue ?? i.rule.title}</b>
                      <span className="muted small">
                        {SEV_TEXT[i.severity]} · {i.pages.length ? `trang ${i.pages.slice(0, 5).join(', ')}` : 'cả bài'}
                        {i.findings.length > 1 ? ` · ${i.findings.length} vị trí` : ''}
                      </span>
                    </span>
                    <span className="go">›</span>
                  </button>
                </li>
              ))}
            </ol>
          )}
          {todo.length > 6 && (
            <button className="btn ghost small" style={{ marginTop: 12, width: '100%', justifyContent: 'center' }} onClick={() => navigate('format', 'view:fix')}>
              Xem toàn bộ {todo.length} lỗi trên bài →
            </button>
          )}
        </section>

        <section className="card">
          <div className="rubric-header">
            <h3>Đánh giá theo từng phần quy chuẩn</h3>
          </div>
          <div className="rubric-list">
            {Object.entries(format.categories).map(([k, c]) => {
              const app = c.pass + c.fail
              if (!app) return null
              const firstCatIssue = issues.find(i => i.rule.category === k)?.key
              const isRefCat = k === 'references'
              return (
                <button
                  key={k}
                  className={`rubric-row ${c.fail ? 'has-fail' : ''}`}
                  onClick={() => isRefCat ? navigate('references') : navigate('format', firstCatIssue)}
                  title={`Xem quy chuẩn: ${c.name}`}
                >
                  <span className="rubric-name">{c.name}</span>
                  <span className="rubric-bar">
                    <span style={{ width: `${(c.pass / app) * 100}%` }} />
                  </span>
                  <span className="rubric-badge">{c.fail ? `${c.fail} lỗi` : '✓ Đạt'}</span>
                </button>
              )
            })}

            {refReport && (
              <button
                className={`rubric-row ${refCounts && refCounts.problem > 0 ? 'has-fail' : ''}`}
                onClick={() => navigate('references')}
                title="Mở tab đối chiếu tài liệu tham khảo"
              >
                <span className="rubric-name">Xác minh tài liệu (Crossref/OpenAlex)</span>
                <span className="rubric-bar">
                  <span style={{ width: `${refTotal > 0 ? ((refCounts?.ok ?? 0) / refTotal) * 100 : 100}%` }} />
                </span>
                <span className="rubric-badge">
                  {refCounts && refCounts.problem > 0 ? `${refCounts.problem} nghi vấn` : '✓ Đã kiểm chứng'}
                </span>
              </button>
            )}
          </div>
        </section>
      </div>

      {/* 4. Document Profile + 12-Label Bento Grid (3x4) & Clean Dotted Outline */}
      {!rejected && (
        <section className="card tech">
          <button
            className="tech-head"
            onClick={() => setShowProfile(!showProfile)}
            aria-expanded={showProfile}
          >
            <span>
              <h3>Hồ sơ tài liệu &amp; Dàn ý bài viết ({paper.sections.length} đề mục)</h3>
            </span>
            <span className="tech-toggle">
              {showProfile ? 'Thu gọn' : 'Xem chi tiết'}
              <span className={`ov-chev${showProfile ? ' is-open' : ''}`}><ChevronDownIcon /></span>
            </span>
          </button>

          {showProfile && (
            <div className="ov-profile-split">
              {/* Left: Metadata + 12-Label Bento Grid (3x4) */}
              <div>
                <div className="ov-meta-rows">
                  <div className="ov-meta-row">
                    <span className="ov-meta-k">Tên bài báo</span>
                    <span className={`ov-meta-v${paper.front.title ? '' : ' is-miss'}`}>
                      {paper.front.title?.text ?? 'Không tìm thấy tiêu đề'}
                    </span>
                  </div>
                  <div className="ov-meta-row">
                    <span className="ov-meta-k">Tác giả &amp; Đơn vị</span>
                    <span className={`ov-meta-v is-sub${paper.front.authors ? '' : ' is-miss'}`}>
                      {paper.front.authors?.text
                        ? paper.front.authors.text.replace(/\s+/g, ' ').slice(0, 140)
                        : 'Chưa nhận diện hoặc bản ẩn danh'}
                    </span>
                  </div>
                  <div className="ov-meta-row">
                    <span className="ov-meta-k">Từ khoá (Keywords)</span>
                    <span className={`ov-meta-v is-sub${paper.front.keywords?.items.length ? '' : ' is-miss'}`}>
                      {paper.front.keywords?.items.length
                        ? paper.front.keywords.items.join(', ')
                        : 'Chưa phát hiện từ khoá'}
                    </span>
                  </div>
                </div>

                <div className="ov-meta-k" style={{ marginBottom: 8 }}>Phân bố 12 nhãn bố cục (LayoutNet v2)</div>
                <div className="ov-bento12">
                  {LABEL_ORDER.map(label => {
                    const cnt = counts[label] ?? 0
                    return (
                      <div key={label} className={`ov-b-chip${cnt === 0 ? ' is-zero' : ''}`} title={LABEL_DESC[label]}>
                        <div className="ov-b-top">
                          <span className="ov-b-code">
                            <span className="ov-b-dot" style={{ background: LABEL_COLORS[label] }} />
                            <span>{label}</span>
                          </span>
                          <span className="ov-b-num">{cnt}</span>
                        </div>
                        <div className="ov-b-desc">{LABEL_DESC[label]}</div>
                      </div>
                    )
                  })}
                </div>
              </div>

              {/* Right: Clean Dotted Outline (NO gray canonical badges) */}
              <div>
                <div className="ov-meta-k" style={{ marginBottom: 8 }}>Dàn ý bài viết ({paper.sections.length} đề mục)</div>
                {paper.sections.length === 0 ? (
                  <p className="muted small">Không nhận diện được tiêu đề mục. Vui lòng kiểm tra lại cấu trúc PDF.</p>
                ) : (
                  <ol className="ov-outline-list">
                    {paper.sections.map(s => (
                      <li key={s.id} className={`ov-out-row lvl${Math.min(s.level, 3)}`}>
                        <span className="ov-out-num">{s.number ?? '•'}</span>
                        <span className="ov-out-text" title={s.title}>{s.title}</span>
                        <span className="ov-out-dots" aria-hidden="true" />
                        <span className="ov-out-pg">tr. {s.page}</span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            </div>
          )}
        </section>
      )}

      {/* 5. Collapsible 4-Module Technical Pipeline (Collapsed by default, distinct color per module) */}
      <section className="card tech">
        <button
          className="tech-head"
          onClick={() => setShowTech(!showTech)}
          aria-expanded={showTech}
        >
          <div>
            <h3>Quy trình xử lý kỹ thuật (4 module)</h3>
            <span className="ov-tech-sub">Format · Reference · Consistency · Paper Memory · {format.template.name ?? 'Springer LNCS'} · {paper.n_pages} trang</span>
          </div>
          <span className="tech-toggle">
            {showTech ? 'Thu gọn' : 'Xem quy trình'}
            <span className={`ov-chev${showTech ? ' is-open' : ''}`}><ChevronDownIcon /></span>
          </span>
        </button>

        {showTech && (
          <div className="ov-pipe-body">
            {/* Multi-color Timeline Bar (4 distinct module colors) */}
            <div className="ov-tl-bar" aria-hidden="true">
              {pipelines.map(p => (
                <span
                  key={p.id}
                  style={{ width: `${Math.max(6, (p.ms / totalPipelineMs) * 100)}%`, background: p.color }}
                  title={`${p.name}: ${p.elapsed}`}
                />
              ))}
            </div>

            {/* 4 Module Tabs (distinct color dot per module) */}
            <div className="ov-tl-tabs" role="tablist" aria-label="Chọn module kỹ thuật">
              {pipelines.map(p => (
                <button
                  key={p.id}
                  type="button"
                  role="tab"
                  aria-selected={p.id === activePipe}
                  className={`ov-tl-tab${p.id === activePipe ? ' is-active' : ''}`}
                  onClick={() => setActivePipe(p.id)}
                >
                  <span className="ov-tl-dot" style={{ background: p.color }} />
                  <span>{p.no}. {p.name}</span>
                  <span className="ov-tl-time">{p.elapsed}</span>
                </button>
              ))}
            </div>

            {/* Active Module Steps */}
            <div className="ov-tl-detail">
              <div className="ov-tl-det-head">
                <div className="ov-tl-det-title">
                  <span className="ov-tl-dot" style={{ background: activePipeline.color }} />
                  <strong>{activePipeline.name}</strong>
                  <span className="ov-tl-eng">{activePipeline.engine}</span>
                </div>
                <span className="ov-tl-out">{activePipeline.output}</span>
              </div>
              <ol className="ov-tl-steps">
                {activePipeline.steps.map((s, idx) => (
                  <li key={s.name} className="ov-tl-step">
                    <div className="ov-tl-step-top">
                      <span>Bước {idx + 1}</span>
                      <span>{s.time}</span>
                    </div>
                    <div className="ov-tl-step-txt">{s.name}</div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

/** Reports made before the server counted buckets: same rule as references/checker.py outcome(). */
function fallbackCounts(rep: RefReport): RefCounts {
  const c: RefCounts = { ok: 0, problem: 0, web: 0, pending: 0, uncited: 0 }
  for (const e of rep.entries) {
    const web = e.flags.some(f => f.kind === 'web_resource')
    if (!e.cited_at.length) c.uncited++
    if (e.flags.some(f => f.level !== 'info')) c.problem++
    else if (e.status === 'PENDING' || e.status === 'ERROR') c.pending++
    else if (e.status === 'VERIFIED') c.ok++
    else if (e.status === 'NOT_FOUND' && web) c.web++
    else c.problem++
  }
  return c
}
