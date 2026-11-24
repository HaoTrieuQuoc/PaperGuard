import { useEffect, useState } from 'react'
import { api } from '../api'
import type { ConsReport, JobResult, MemoryReport, RefCounts, RefReport } from '../types'
import { LABEL_COLORS, LABEL_DESC, LABEL_ORDER, STAGE_VI } from '../labels'
import { buildIssues } from '../issues'
import overviewCss from '../styles/overview.css?inline'   // mounted with the component only
import { AlertIcon } from './ui/icons'

const SEV_TEXT = { error: 'Bắt buộc sửa', warning: 'Nên sửa', info: 'Gợi ý' } as const
const sec = (ms: number) => `${(ms / 1000).toFixed(1).replace('.', ',')} giây`

export interface OverviewProps {
  id: string
  result: JobResult
  onGo?: (tab: string, rule?: string) => void
  onSelectTab?: (tab: string) => void
  onSelectIssue?: (ruleId: string) => void
}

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
  const [refReport, setRefReport] = useState<RefReport | null>(null)
  const [consReport, setConsReport] = useState<ConsReport | null>(null)
  const [consFailed, setConsFailed] = useState(false)
  const [memReport, setMemReport] = useState<MemoryReport | null>(null)
  const [memFailed, setMemFailed] = useState(false)

  useEffect(() => {
    let stop = false
    setConsReport(null); setConsFailed(false)
    if (format.rejected) return
    api.consistency(id).then(r => { if (!stop) setConsReport(r) }).catch(() => { if (!stop) setConsFailed(true) })
    return () => { stop = true }
  }, [id, format.rejected])

  useEffect(() => {
    let stop = false
    setMemReport(null); setMemFailed(false)
    api.memory(id).then(r => { if (!stop) setMemReport(r) }).catch(() => { if (!stop) setMemFailed(true) })
    return () => { stop = true }
  }, [id])

  // Unified navigation helper supporting both onGo and onSelectTab/onSelectIssue
  const navigate = (tab: string, rule?: string) => {
    if (onGo) onGo(tab, rule)
    if (onSelectTab) onSelectTab(tab)
    if (rule && onSelectIssue) onSelectIssue(rule)
  }

  // Load references report at overview level for live reference metrics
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
  const rejected = format.rejected

  // Authoritative Compliance Verdict calculation (Academic Editorial Sheet)
  const verdict = rejected
    ? {
        cls: 'bad',
        badge: 'BỊ TỪ CHỐI (REJECTED)',
        title: 'Bài không đúng mẫu Springer LNCS',
        text: `${rejected.message} Cả bài được tính là sai định dạng, PaperGuard không kiểm tra tiếp các mục khác.`,
      }
    : nErr > 0
    ? {
        cls: 'bad',
        badge: 'CẦN ĐIỀU CHỈNH ĐỊNH DẠNG (REVISION REQUIRED)',
        title: `Phát hiện ${nErr} lỗi định dạng bắt buộc`,
        text: `Bài báo chưa đáp ứng đầy đủ quy chuẩn xuất bản Springer LNCS ở ${nErr} tiêu chí bắt buộc${nWarn ? ` và có ${nWarn} điểm nên sửa` : ''}.`,
      }
    : nWarn > 0
    ? {
        cls: 'mid',
        badge: 'KHUYẾN NGHỊ ĐIỀU CHỈNH (WARNINGS)',
        title: 'Không có lỗi bắt buộc',
        text: `Còn ${nWarn} điểm nên sửa theo chuẩn Springer LNCS.`,
      }
    : {
        cls: 'good',
        badge: 'ĐẠT CHUẨN (PASS)',
        title: 'Đúng định dạng LNCS',
        text: 'Không phát hiện lỗi định dạng nào trong các yêu cầu bắt buộc.',
      }

  // Reference statistics
  const refTotal = refReport?.entries.length ?? paper.references.entries.length
  const refCounts = refReport ? (refReport.summary.counts ?? fallbackCounts(refReport)) : null

  // Document metadata items
  const figs = paper.captions.filter(c => c.kind === 'figure').length
  const tabs = paper.captions.filter(c => c.kind === 'table').length
  const lvl1 = paper.sections.filter(s => s.level === 1).length
  const lvl2 = paper.sections.filter(s => s.level === 2).length
  const bodyPt = paper.body.font_size ? `${Math.round(paper.body.font_size * 2) / 2} pt` : '10 pt'
  const pageWidth = paper.pages[0]?.width ? Math.round(paper.pages[0].width) : null
  const pageHeight = paper.pages[0]?.height ? Math.round(paper.pages[0].height) : null

  const docProfile: { k: string; v: string; ok: boolean; desc?: string }[] = [
    {
      k: 'Tên bài báo',
      v: paper.front.title?.text ?? 'Không tìm thấy tiêu đề',
      ok: !!paper.front.title,
    },
    {
      k: 'Tác giả & Đơn vị',
      v: paper.front.authors?.text ? paper.front.authors.text.replace(/\s+/g, ' ').slice(0, 80) : 'Chưa nhận diện hoặc bản ẩn danh',
      ok: !!paper.front.authors,
    },
    {
      k: 'Tóm tắt (Abstract)',
      v: paper.front.abstract ? `${paper.front.abstract.n_words} từ (trang ${paper.front.abstract.page})` : 'Không có đoạn tóm tắt',
      ok: !!paper.front.abstract,
    },
    {
      k: 'Từ khoá (Keywords)',
      v: paper.front.keywords?.items.length ? `${paper.front.keywords.items.length} từ khoá: ${paper.front.keywords.items.slice(0, 4).join(', ')}${paper.front.keywords.items.length > 4 ? '…' : ''}` : 'Không có từ khoá',
      ok: !!paper.front.keywords?.items.length,
    },
    {
      k: 'Cấu trúc đề mục',
      v: `${lvl1} mục chính${lvl2 ? `, ${lvl2} mục con` : ''}`,
      ok: lvl1 > 0,
    },
    {
      k: 'Minh hoạ & Dữ liệu',
      v: `${figs} hình, ${tabs} bảng biểu`,
      ok: true,
    },
    {
      k: 'Công thức toán có đánh số',
      v: `${paper.equations.length} công thức`,
      ok: true,
    },
    {
      k: 'Danh mục tài liệu tham khảo',
      v: `${refTotal} mục tài liệu`,
      ok: refTotal > 0,
    },
    {
      k: 'Cỡ chữ thân bài & Khổ trang',
      v: `${bodyPt}${pageWidth && pageHeight ? ` · Khổ ${pageWidth} × ${pageHeight} pt` : ''}`,
      ok: true,
    },
  ]

  // Pipeline execution & LayoutNet counts
  const counts: Record<string, number> = {}
  paper.blocks.forEach(b => { counts[b.label] = (counts[b.label] ?? 0) + 1 })
  const stages = [
    { k: STAGE_VI.parse, v: t.parse_ms, c: 'var(--chart-1)' },
    { k: STAGE_VI.layout, v: t.layout_ms, c: 'var(--chart-2)' },
    { k: STAGE_VI.structure, v: t.structure_ms, c: 'var(--chart-3)' },
    { k: STAGE_VI.format, v: t.format_ms, c: 'var(--chart-4)' },
  ]

  return (
    <div className="overview editorial-sheet">
      <style>{overviewCss}</style>

      {/* 1. Authoritative Compliance Summary Card (Editorial Review Sheet) */}
      <section className={`sheet-banner ${verdict.cls}`}>
        <div className="sheet-top">
          <div className="sheet-meta-tag">
            <span>CHUẨN: {format.template.name ?? 'SPRINGER LNCS'} · {paper.n_pages} TRANG</span>
          </div>
          <span className={`sheet-verdict-pill ${verdict.cls}`}>{verdict.badge}</span>
        </div>

        <header className="sheet-head">
          <h2>{verdict.title}</h2>
        </header>

        {/* Modules & Key Metrics (3 Cards) */}
        <div className="sheet-grid">
          {/* Module 1: Format Compliance */}
          {rejected ? (
            <div className="sheet-mod rejected-mod">
              <div className="mod-header">
                <span className="mod-title">① Quy chuẩn định dạng (Format)</span>
                <span className="rej-chip">Bị từ chối</span>
              </div>
              <p><b>Sai mẫu:</b> {rejected.message}</p>
              <button className="mod-link" onClick={() => navigate('format', todo[0]?.key)}>
                Xem vị trí khoanh trên PDF →
              </button>
            </div>
          ) : (
            <div className="sheet-mod">
              <div className="mod-header">
                <span className="mod-title">① Quy chuẩn định dạng (Format)</span>
                <button className="mod-link" onClick={() => navigate('format', todo[0]?.key)}>
                  Chi tiết từng lỗi →
                </button>
              </div>
              <div className="metric-tiles">
                <button className="metric-tile fix" onClick={() => navigate('format', 'view:fix')} title="Xem các lỗi bắt buộc">
                  <b>{todo.length}</b>
                  <span>Cần sửa</span>
                  <small>{todo.length ? `${nErr} bắt buộc · ${nWarn} nên sửa` : 'Không có lỗi'}</small>
                </button>
                <button className="metric-tile tip" onClick={() => navigate('format', 'view:tips')} title="Xem các khuyến nghị biên tập">
                  <b>{tips}</b>
                  <span>Khuyến nghị</span>
                  <small>Trình bày &amp; tuỳ chọn</small>
                </button>
                <button className="metric-tile ok" onClick={() => navigate('format', 'view:passed')} title="Xem các quy chuẩn đã đạt">
                  <b>{passed}</b>
                  <span>Đã đạt</span>
                  <small>{core ? `Trên ${core.applicable} tiêu chí` : 'Quy chuẩn đạt'}</small>
                </button>
              </div>
            </div>
          )}

          {/* Module 2: References Verification */}
          {rejected ? (
            <div className="sheet-mod soon-mod">
              <div className="mod-header">
                <span className="mod-title">② Tài liệu tham khảo (References)</span>
              </div>
              <p>Không thực hiện kiểm tra tra cứu do bài sai cấu trúc mẫu LNCS.</p>
            </div>
          ) : (
            <div className="sheet-mod">
              <div className="mod-header">
                <span className="mod-title">② Tài liệu tham khảo (References)</span>
                {refTotal > 0 && (
                  <button className="mod-link" onClick={() => navigate('references')}>
                    Bảng đối chiếu →
                  </button>
                )}
              </div>
              <RefSummary rep={refReport} onGo={() => navigate('references')} />
            </div>
          )}

          {/* Module 3: Consistency Check */}
          <div className="sheet-mod cons-mod">
            <div className="mod-header">
              <span className="mod-title">③ Kiểm tra field (Consistency)</span>
              {!rejected && consReport?.available && (
                <button className="mod-link" onClick={() => navigate('consistency')}>Chi tiết →</button>
              )}
            </div>
            {rejected ? (
              <p>Không kiểm tra do bài sai cấu trúc mẫu LNCS.</p>
            ) : (
              <ConsSummary rep={consReport} failed={consFailed} onGo={() => navigate('consistency')} />
            )}
          </div>

          {/* Module 4: Paper Memory */}
          <div className="sheet-mod mem-mod">
            <div className="mod-header">
              <span className="mod-title">④ Paper Memory</span>
              {memReport?.available && (
                <button className="mod-link" onClick={() => navigate('memory')}>Chi tiết →</button>
              )}
            </div>
            <MemSummary rep={memReport} failed={memFailed} onGo={() => navigate('memory')} />
          </div>
        </div>
      </section>

      {/* 2 & 3. Scannable Category Rows & Priority Issues */}
      <div className="ov-grid two">
        {/* Priority Issues Table */}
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

        {/* Scannable Category Rows with Direct Click-to-Navigate */}
        <section className="card">
          <div className="rubric-header">
            <h3>Đánh giá theo từng phần quy chuẩn</h3>
          </div>
          <div className="rubric-list">
            {Object.entries(format.categories).map(([k, c]) => {
              const app = c.pass + c.fail
              if (!app) return null
              // First issue key in this category if available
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

            {/* References row linking directly to ReferencesTab if not already counted */}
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

      {/* 4. Secondary: Document Profile & Academic Outline (Collapsed by default) */}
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
            <span className="tech-toggle">{showProfile ? 'Thu gọn ▴' : 'Xem chi tiết ▾'}</span>
          </button>

          {showProfile && (
            <div className="ov-grid two" style={{ marginTop: 12 }}>
              {/* Document Inspection Profile */}
              <div>
                <h4 style={{ margin: '0 0 8px', fontSize: 12.5 }}>Hồ sơ tài liệu</h4>
                <ul className="found">
                  {docProfile.map(f => (
                    <li key={f.k}>
                      <span className={f.ok ? 'ok-ico' : 'x-ico'}>{f.ok ? '✓' : '!'}</span>
                      <span className="fk">{f.k}</span>
                      <span className="fv">{f.v}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Academic Outline & Hierarchy */}
              <div>
                <h4 style={{ margin: '0 0 8px', fontSize: 12.5 }}>Dàn ý bài viết ({paper.sections.length} đề mục)</h4>
                {paper.sections.length === 0 ? (
                  <p className="muted small">Không nhận diện được tiêu đề mục. Vui lòng kiểm tra lại cấu trúc PDF.</p>
                ) : (
                  <ol className="outline-tree">
                    {paper.sections.map(s => {
                      const tag = getSectionBadge(s.title, s.canonical)
                      return (
                        <li key={s.id} className={`outline-node lvl${Math.min(s.level, 3)}`}>
                          <span className="outline-num">{s.number ?? '•'}</span>
                          <span className="outline-title-wrap">
                            <span className="outline-text" title={s.title}>{s.title}</span>
                            {tag && <span className="outline-tag">{tag}</span>}
                          </span>
                          <span className="outline-pg">tr. {s.page}</span>
                        </li>
                      )
                    })}
                  </ol>
                )}
              </div>
            </div>
          )}
        </section>
      )}

      {/* 5. Technical Analysis Details Disclosure (Collapsible) */}
      <section className="card tech">
        <button
          className="tech-head"
          onClick={() => setShowTech(!showTech)}
          aria-expanded={showTech}
        >
          <span>
            <h3>Chi tiết phân tích kỹ thuật (Technical Pipeline &amp; LayoutNet)</h3>
          </span>
          <span className="tech-toggle">{showTech ? 'Thu gọn ▴' : 'Xem chi tiết ▾'}</span>
        </button>

        {showTech && (
          <div className="tech-body">
            <div>
              <h4>Quy trình xử lý phân tích bài</h4>
              <ol className="steps">
                {stages.map((s, i) => (
                  <li key={s.k}>
                    <span className="sn" style={{ background: s.c }}>{i + 1}</span>
                    <span>{s.k}</span>
                    <b>{sec(s.v)}</b>
                  </li>
                ))}
              </ol>
              <div className="stack">
                {stages.map(s => (
                  <span
                    key={s.k}
                    style={{ width: `${(s.v / Math.max(t.total_ms, 1)) * 100}%`, background: s.c }}
                    title={`${s.k}: ${sec(s.v)}`}
                  />
                ))}
              </div>
            </div>

            <div>
              <h4>Phân bố 12 nhãn bố cục (LayoutNet v2)</h4>
              <table className="labels">
                <tbody>
                  {LABEL_ORDER.map(l => (
                    <tr key={l} className={counts[l] ? '' : 'zero'}>
                      <td>
                        <i style={{ background: LABEL_COLORS[l] }} />
                        <code>{l}</code>
                      </td>
                      <td>{LABEL_DESC[l]}</td>
                      <td className="n">{counts[l] ?? 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

function MemSummary({ rep, failed, onGo }: { rep: MemoryReport | null; failed: boolean; onGo: () => void }) {
  if (failed || rep?.error || (rep && !rep.available)) {
    return <div className="ref-box"><p className="muted small">Chưa kiểm tra được{rep?.error ? `: ${rep.error}` : '.'}</p></div>
  }
  if (!rep) return <div className="ref-box"><p className="muted small">Đang đối chiếu kho Paper Memory…</p></div>
  const top = rep.matches[0]
  const topLocal = rep.local_alerts?.[0]
  return (
    <div className="ref-box cons-box" onClick={onGo} role="button" tabIndex={0} onKeyDown={e => e.key === 'Enter' && onGo()}>
      <ul className="ref-legend-list">
        {top ? (
          <>
            <li><i style={{ background: 'var(--error)' }} /><b>Văn bản khớp {top.similarity_pct.toFixed(1)}%</b> · Lớp {top.batch || '—'}</li>
            <li><i style={{ background: 'var(--warning)' }} /><b>{rep.matches.length}</b> bài đạt ngưỡng ≥ {Math.round((rep.threshold ?? 0.5) * 100)}%</li>
          </>
        ) : topLocal ? (
          <>
            <li><i style={{ background: 'var(--warning)' }} /><b>Tương đồng cục bộ · AI {topLocal.semantic_pct.toFixed(0)}/100</b> · Lớp {topLocal.batch || '—'}</li>
            <li><i style={{ background: 'var(--line)' }} />Có bằng chứng vượt ngưỡng ngữ nghĩa</li>
          </>
        ) : (
          <li><i style={{ background: 'var(--ok)' }} /><b>{!rep.corpus?.papers ? 'Kho chưa có bài đối chiếu' : !rep.query_chunks ? 'Chưa đủ văn bản' : 'Chưa tìm thấy tương đồng vượt ngưỡng'}</b></li>
        )}
        <li><i style={{ background: 'var(--line)' }} />Kho {rep.corpus?.papers ?? 0} bài</li>
      </ul>
    </div>
  )
}

/** Check References summary card with clear separation of verified vs citations */
function ConsSummary({ rep, failed, onGo }: { rep: ConsReport | null; failed: boolean; onGo: () => void }) {
  if (failed || rep?.error || (rep && !rep.available)) {
    return <div className="ref-box"><p className="muted small">Chưa kiểm tra được{rep?.error || rep?.reason ? `: ${rep.error || rep.reason}` : '.'}</p></div>
  }
  if (!rep) return <div className="ref-box"><p className="muted small">Đang chạy Model 2 và Model 3…</p></div>
  const inc = rep.findings.filter(f => f.label === 'INCOMPATIBLE').length
  const unu = rep.findings.length - inc
  const named = rep.card ? (['MODEL', 'DATASET', 'METRIC'] as const).filter(k => rep.card![k] !== 'NOT_MENTIONED').length : 0
  return (
    <div className="ref-box cons-box" onClick={onGo} role="button" tabIndex={0} onKeyDown={e => e.key === 'Enter' && onGo()}>
      <ul className="ref-legend-list">
        <li><i style={{ background: 'var(--error)' }} /><b>{inc}</b> cặp field không hợp lệ</li>
        <li><i style={{ background: 'var(--warning)' }} /><b>{unu}</b> cặp field bất thường</li>
        <li><i style={{ background: 'var(--ok)' }} /><b>{rep.n_pairs ?? 0}</b> cặp đã kiểm tra · {named}/3 field model, dataset, metric có trong bài</li>
      </ul>
    </div>
  )
}

function RefSummary({ rep, onGo }: { rep: RefReport | null; onGo: () => void }) {
  if (!rep) {
    return (
      <div className="ref-box" onClick={onGo}>
        <p className="muted small">Đang kết nối cơ sở dữ liệu học thuật…</p>
      </div>
    )
  }

  if (!rep.entries.length) {
    return (
      <div className="ref-box" onClick={onGo}>
        <p className="muted small">Không đọc được danh mục tài liệu tham khảo từ PDF.</p>
      </div>
    )
  }

  const on = rep.online
  const running = on.status === 'pending' || on.status === 'running'
  const total = rep.entries.length
  const c = rep.summary.counts ?? fallbackCounts(rep)
  const unresolved = rep.citations.unresolved.length

  // Separating verified / problems / web resources clearly without contradiction
  const parts = running
    ? [{ v: on.done, c: 'var(--ok)' }, { v: Math.max(0, total - on.done), c: 'var(--line)' }]
    : [
        { v: c.ok, c: 'var(--ok)' },
        { v: c.problem, c: 'var(--error)' },
        { v: c.web, c: 'var(--muted)' },
        { v: c.pending, c: 'var(--line)' },
      ]

  return (
    <div className="ref-box" onClick={onGo} role="button" tabIndex={0} onKeyDown={e => e.key === 'Enter' && onGo()}>
      <Ring
        parts={parts}
        total={total}
        label={running ? `${on.done}/${total}` : `${c.ok}/${total}`}
        sub={running ? 'đang tra' : 'hợp lệ'}
      />
      <div style={{ flex: 1, minWidth: 0 }}>
        <ul className="ref-legend-list">
          {running ? (
            <li>
              <i style={{ background: 'var(--ok)' }} />
              Đang tra cứu trực tuyến {on.done}/{total} tài liệu…
            </li>
          ) : (
            <>
              <li>
                <i style={{ background: 'var(--ok)' }} />
                <b>{c.ok}</b> hợp lệ: có thật trên Crossref / OpenAlex
              </li>
              {c.problem > 0 && (
                <li>
                  <i style={{ background: 'var(--error)' }} />
                  <b>{c.problem}</b> nghi vấn: không tìm thấy hoặc sai lệch
                </li>
              )}
              {c.web > 0 && (
                <li>
                  <i style={{ background: 'var(--muted)' }} />
                  <b>{c.web}</b> tài nguyên web, phần mềm, bộ dữ liệu
                </li>
              )}
              {c.pending > 0 && (
                <li>
                  <i style={{ background: 'var(--line)' }} />
                  <b>{c.pending}</b> chưa kiểm tra được trực tuyến
                </li>
              )}
            </>
          )}
        </ul>

        {/* Citation Alignment Warnings (Separated from item existence) */}
        {(c.uncited > 0 || unresolved > 0) && (
          <div className="ref-audit-notes">
            {c.uncited > 0 && (
              <span className="ref-audit-item">
                <AlertIcon /> <b>{c.uncited}</b> tài liệu chưa được trích dẫn trong bài
              </span>
            )}
            {unresolved > 0 && (
              <span className="ref-audit-item err">
                ✕ <b>{unresolved}</b> vị trí trích dẫn thiếu trong danh mục
              </span>
            )}
          </div>
        )}
      </div>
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

function Ring({ parts, total, label, sub }: { parts: { v: number; c: string }[]; total: number; label: string; sub: string }) {
  const r = 34
  const c = 2 * Math.PI * r
  let off = 0
  return (
    <svg className="ring" viewBox="0 0 88 88" width="64" height="64" role="img" aria-label={`${label} ${sub}`}>
      <circle cx="44" cy="44" r={r} className="ring-track" />
      {parts.filter(p => p.v > 0).map((p, i) => {
        const len = (p.v / Math.max(total, 1)) * c
        const el = (
          <circle
            key={i}
            cx="44"
            cy="44"
            r={r}
            fill="none"
            stroke={p.c}
            strokeWidth="10"
            strokeDasharray={`${len} ${c - len}`}
            strokeDashoffset={-off}
            transform="rotate(-90 44 44)"
          />
        )
        off += len
        return el
      })}
      <text x="44" y="44" textAnchor="middle" className="ring-num">{label}</text>
      <text x="44" y="58" textAnchor="middle" className="ring-sub">{sub}</text>
    </svg>
  )
}

/** Standard academic IMRaD section tags */
function getSectionBadge(title: string, canonical: string | null): string | null {
  const t = (canonical || title).toLowerCase()
  if (/intro/i.test(t)) return 'Introduction'
  if (/relat|backg/i.test(t)) return 'Related Work'
  if (/meth|prop|framew|arch/i.test(t)) return 'Method'
  if (/exp|eval|resul/i.test(t)) return 'Experiments'
  if (/disc/i.test(t)) return 'Discussion'
  if (/concl/i.test(t)) return 'Conclusion'
  if (/ref/i.test(t)) return 'References'
  return null
}
