import { useEffect, useState } from 'react'
import { api } from '../api'
import type { ConsReport, JobResult, RefCounts, RefReport } from '../types'
import { LABEL_COLORS, LABEL_DESC, LABEL_ORDER, STAGE_VI } from '../labels'
import { buildIssues } from '../issues'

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
  const [showTech, setShowTech] = useState(false)
  const [refReport, setRefReport] = useState<RefReport | null>(null)
  const [consReport, setConsReport] = useState<ConsReport | null>(null)
  const [consFailed, setConsFailed] = useState(false)

  useEffect(() => {
    let stop = false
    setConsReport(null); setConsFailed(false)
    if (format.rejected) return
    let timer: number | undefined
    const load = () => api.consistency(id).then(r => {
      if (stop) return
      setConsReport(r)
      const st = r.facttagger?.status
      if (st === 'queued' || st === 'running') timer = window.setTimeout(load, 3000)
    }).catch(() => { if (!stop) setConsFailed(true) })
    load()
    return () => { stop = true; window.clearTimeout(timer) }
  }, [id, format.rejected])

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
    { k: STAGE_VI.parse, v: t.parse_ms, c: '#94a3b8' },
    { k: STAGE_VI.layout, v: t.layout_ms, c: '#6366f1' },
    { k: STAGE_VI.structure, v: t.structure_ms, c: '#0ea5e9' },
    { k: STAGE_VI.format, v: t.format_ms, c: '#10b981' },
  ]

  return (
    <div className="overview editorial-sheet">
      {/* Scoped CSS for Editorial Review Sheet elements */}
      <style>{`
        .editorial-sheet { display: flex; flex-direction: column; gap: 10px; }
        .sheet-banner {
          background: var(--panel);
          border: 1px solid var(--line);
          border-radius: var(--radius);
          padding: 12px 16px;
          box-shadow: var(--shadow-xs);
          position: relative;
          overflow: hidden;
        }
        .sheet-banner::before {
          content: "";
          position: absolute;
          inset: 0 auto 0 0;
          width: 4px;
          background: var(--line);
        }
        .sheet-banner.bad::before { background: var(--error); }
        .sheet-banner.mid::before { background: var(--warning); }
        .sheet-banner.good::before { background: var(--ok); }
        /* soft verdict-tinted wash across the top of the banner */
        .sheet-banner { --tint: var(--line); padding: 14px 18px; border-radius: 12px; box-shadow: var(--shadow); }
        .sheet-banner.bad { --tint: var(--error); }
        .sheet-banner.mid { --tint: var(--warning); }
        .sheet-banner.good { --tint: var(--ok); }
        .sheet-banner {
          background:
            linear-gradient(180deg, color-mix(in srgb, var(--tint) 7%, var(--panel)) 0%, var(--panel) 90px);
        }
        .sheet-head h2 { font-size: 17px !important; }

        .sheet-top {
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 10px;
          margin-bottom: 4px;
          flex-wrap: wrap;
        }
        .sheet-meta-tag {
          font-size: 10.5px;
          font-weight: 700;
          letter-spacing: .06em;
          text-transform: uppercase;
          color: var(--muted);
          display: flex;
          align-items: center;
          gap: 6px;
        }
        .sheet-verdict-pill {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          font-size: 11px;
          font-weight: 700;
          padding: 2px 9px;
          border-radius: 999px;
          letter-spacing: .01em;
        }
        .sheet-verdict-pill.bad { background: var(--error-soft); color: var(--error); border: 1px solid color-mix(in srgb, var(--error) 25%, transparent); }
        .sheet-verdict-pill.mid { background: var(--warning-soft); color: var(--warning); border: 1px solid color-mix(in srgb, var(--warning) 25%, transparent); }
        .sheet-verdict-pill.good { background: var(--ok-soft); color: var(--ok); border: 1px solid color-mix(in srgb, var(--ok) 25%, transparent); }

        .sheet-head h2 { font-size: 16px; font-weight: 700; letter-spacing: -.015em; margin: 0 0 2px; color: var(--ink); }
        .sheet-head p { margin: 0; color: var(--ink2); font-size: 12px; line-height: 1.4; max-width: 900px; }

        /* Summary Modules Grid */
        .sheet-grid {
          display: grid;
          grid-template-columns: minmax(0, 1.35fr) minmax(0, 1.25fr) minmax(0, 0.9fr);
          gap: 10px;
          margin-top: 8px;
          align-items: stretch;
        }
        .sheet-mod {
          --mod: var(--accent);
          border: 1px solid var(--line);
          border-top: 3px solid var(--mod);
          border-radius: 10px;
          padding: 10px 12px;
          display: flex;
          flex-direction: column;
          justify-content: space-between;
          gap: 8px;
          min-width: 0;
          background: linear-gradient(180deg, color-mix(in srgb, var(--mod) 5%, var(--panel)) 0%, var(--panel) 60%);
          transition: box-shadow .18s ease;
        }
        .sheet-mod:hover { box-shadow: var(--shadow-md); }
        .sheet-grid > .sheet-mod:nth-child(2) { --mod: #0D9488; }
        .sheet-mod.soon-mod { --mod: var(--faint); }
        .sheet-mod.cons-mod { --mod: var(--warning); }
        .sheet-mod.rejected-mod {
          border-color: var(--error);
          background: var(--error-soft);
        }
        .sheet-mod.soon-mod {
          border-style: dashed;
          background: var(--soft);
        }
        .soon-box {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 7px;
          flex: 1;
          padding: 8px 10px;
          border-radius: 6px;
          background: var(--soft);
          border: 1px dashed var(--line);
          font-size: 11.5px;
          color: var(--muted);
          font-weight: 500;
          min-height: 48px;
        }
        .soon-box span { line-height: 1.3; }

        .mod-header {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
        }
        .mod-title {
          font-weight: 600;
          font-size: 12px;
          color: var(--ink);
          display: flex;
          align-items: center;
          gap: 6px;
        }
        .mod-link {
          background: none;
          border: none;
          color: var(--accent);
          font-weight: 600;
          font-size: 11.5px;
          cursor: pointer;
          padding: 0;
          white-space: nowrap;
        }
        .mod-link:hover { text-decoration: underline; }

        /* Metric Tiles */
        .metric-tiles {
          display: grid;
          grid-template-columns: repeat(3, minmax(0, 1fr));
          gap: 6px;
        }
        .metric-tile {
          display: grid;
          justify-items: start;
          gap: 2px;
          text-align: left;
          padding: 7px 10px;
          border-radius: 8px;
          border: 1px solid transparent;
          cursor: pointer;
          transition: border-color .15s ease, transform .15s ease, box-shadow .15s ease;
          background: var(--soft);
        }
        .metric-tile:hover { transform: translateY(-1px); box-shadow: var(--shadow-md); }
        .metric-tile:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
        .metric-tile b { font-size: 22px; line-height: 1; letter-spacing: -.03em; font-weight: 800; font-variant-numeric: tabular-nums; }
        .metric-tile span { font-weight: 600; font-size: 11px; }
        .metric-tile small { color: var(--muted); font-size: 10.5px; margin-top: 1px; }

        .metric-tile.fix { background: var(--error-soft); }
        .metric-tile.fix b, .metric-tile.fix span { color: var(--error); }
        .metric-tile.fix:hover { border-color: var(--error); }

        .metric-tile.tip { background: var(--info-soft); }
        .metric-tile.tip b, .metric-tile.tip span { color: var(--info); }
        .metric-tile.tip:hover { border-color: var(--info); }

        .metric-tile.ok { background: var(--ok-soft); }
        .metric-tile.ok b, .metric-tile.ok span { color: var(--ok); }
        .metric-tile.ok:hover { border-color: var(--ok); }

        /* Reference Summary Box */
        .ref-box {
          display: flex;
          align-items: center;
          gap: 10px;
          background: none;
          border: none;
          padding: 0;
          cursor: pointer;
          text-align: left;
          color: var(--ink);
          width: 100%;
        }
        .ref-legend-list {
          list-style: none;
          margin: 0;
          padding: 0;
          display: grid;
          gap: 3px;
          font-size: 11px;
          color: var(--ink2);
          flex: 1;
        }
        .ref-legend-list li { display: flex; align-items: center; gap: 6px; }
        .ref-legend-list i { width: 7px; height: 7px; border-radius: 2px; flex: none; }
        .ref-legend-list b { color: var(--ink); font-weight: 600; }
        .ref-audit-notes {
          margin-top: 2px;
          padding-top: 4px;
          border-top: 1px dashed var(--line);
          display: grid;
          gap: 2px;
        }
        .ref-audit-item {
          font-size: 10.5px;
          color: var(--warning);
          display: flex;
          align-items: center;
          gap: 5px;
        }
        .ref-audit-item.err { color: var(--error); }

        /* Category Breakdown Table */
        .rubric-header {
          display: flex;
          justify-content: space-between;
          align-items: baseline;
          margin-bottom: 6px;
        }
        .rubric-header h3 { font-size: 13px; margin: 0; font-weight: 600; }
        .rubric-list { display: grid; gap: 4px; }
        .rubric-row {
          display: grid;
          grid-template-columns: 160px 1fr 75px;
          gap: 10px;
          align-items: center;
          width: 100%;
          background: none;
          border: 1px solid transparent;
          border-radius: 6px;
          padding: 4px 6px;
          cursor: pointer;
          text-align: left;
          font-size: 12px;
          color: var(--ink);
          transition: background .12s ease, border-color .12s ease;
        }
        .rubric-row:hover { background: var(--soft); border-color: var(--line); }
        .rubric-name { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 12px; }
        .rubric-bar { height: 7px; background: color-mix(in srgb, var(--error) 14%, var(--soft)); border-radius: 999px; overflow: hidden; }
        .rubric-bar span { display: block; height: 100%; background: linear-gradient(90deg, #22C55E, var(--ok)); border-radius: 999px; transition: width .4s ease; }
        .rubric-row.has-fail .rubric-bar span { background: linear-gradient(90deg, #60A5FA, var(--accent)); }
        .rubric-header h3 { display: flex; align-items: center; gap: 8px; }
        .rubric-header h3::before {
          content: ""; width: 4px; height: 14px; border-radius: 2px;
          background: linear-gradient(180deg, #FBBF24, #D97706);
        }
        .ov-grid > .card { border-radius: 12px !important; box-shadow: var(--shadow); padding: 12px 16px !important; }
        .todo button { border-radius: 8px; padding: 7px 10px; transition: border-color .15s ease, background .15s ease; }
        @media (prefers-reduced-motion: reduce) {
          .metric-tile, .sheet-mod, .rubric-bar span { transition: none; }
          .metric-tile:hover { transform: none; }
        }
        .rubric-badge { font-size: 11px; text-align: right; color: var(--ok); font-weight: 600; }
        .rubric-row.has-fail .rubric-badge { color: var(--error); }

        /* Academic Outline */
        .outline-tree {
          list-style: none;
          padding: 0;
          margin: 0;
          max-height: 280px;
          overflow-y: auto;
          font-size: 12px;
          display: grid;
          gap: 2px;
        }
        .outline-node {
          display: grid;
          grid-template-columns: 38px 1fr auto;
          gap: 6px;
          align-items: center;
          padding: 2px 4px;
          border-radius: 4px;
        }
        .outline-node:hover { background: var(--soft); }
        .outline-node.lvl1 { font-weight: 600; color: var(--ink); }
        .outline-node.lvl2 { padding-left: 14px; color: var(--ink2); font-weight: 500; }
        .outline-node.lvl3 { padding-left: 24px; color: var(--muted); font-size: 11.5px; }
        .outline-num { color: var(--muted); font-variant-numeric: tabular-nums; font-weight: 500; font-size: 11px; }
        .outline-title-wrap { display: flex; align-items: center; gap: 6px; min-width: 0; }
        .outline-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 12px; }
        .outline-tag {
          font-size: 10.5px;
          font-weight: 600;
          padding: 0 5px;
          border-radius: 3px;
          background: var(--soft);
          color: var(--muted);
          border: 1px solid var(--line);
          flex: none;
        }
        .outline-pg { color: var(--muted); font-size: 11px; font-variant-numeric: tabular-nums; flex: none; }

        @media (max-width: 1040px) {
          .sheet-grid { grid-template-columns: 1fr; }
          .rubric-row { grid-template-columns: 130px 1fr 70px; }
        }
      `}</style>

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
              <span className="mod-title">③ Đối chiếu số liệu (Consistency)</span>
              {!rejected && consReport?.summary && (
                <button className="mod-link" onClick={() => navigate('consistency')}>Chi tiết →</button>
              )}
            </div>
            {rejected ? (
              <p>Không đối chiếu số liệu do bài sai cấu trúc mẫu LNCS.</p>
            ) : (
              <ConsSummary rep={consReport} failed={consFailed} onGo={() => navigate('consistency')} />
            )}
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

      {/* 4. Document Metadata & Academic Outline Presentation */}
      {!rejected && (
        <div className="ov-grid two">
          {/* Document Inspection Profile */}
          <section className="card">
            <h3>Hồ sơ tài liệu (Document Profile)</h3>
            <ul className="found">
              {docProfile.map(f => (
                <li key={f.k}>
                  <span className={f.ok ? 'ok-ico' : 'x-ico'}>{f.ok ? '✓' : '!'}</span>
                  <span className="fk">{f.k}</span>
                  <span className="fv">{f.v}</span>
                </li>
              ))}
            </ul>
          </section>

          {/* Academic Outline & Hierarchy */}
          <section className="card">
            <div className="rubric-header">
              <h3>Dàn ý bài viết (Academic Outline)</h3>
              <span className="card-sub">{paper.sections.length} đề mục nhận diện</span>
            </div>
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
          </section>
        </div>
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

/** Check References summary card with clear separation of verified vs citations */
function ConsSummary({ rep, failed, onGo }: { rep: ConsReport | null; failed: boolean; onGo: () => void }) {
  if (failed || rep?.error || (rep && !rep.summary)) {
    return <div className="ref-box"><p className="muted small">Chưa đối chiếu được số liệu{rep?.error ? `: ${rep.error}` : '.'}</p></div>
  }
  if (!rep?.summary) {
    return <div className="ref-box"><p className="muted small">Đang đối chiếu số liệu giữa Abstract, thân bài và bảng…</p></div>
  }
  const s = rep.summary
  const src = rep.source === 'rules' ? 'luật trích xuất' : rep.source === 'facttagger' ? 'FactTagger' : 'FactTagger + luật'
  if (s.n_claims_checked === 0 && !rep.findings.length) {
    return (
      <div className="ref-box cons-box" onClick={onGo} role="button" tabIndex={0} onKeyDown={e => e.key === 'Enter' && onGo()}>
        <p className="muted small">Không có số liệu kết quả nào trong câu văn để đối chiếu với bảng (nguồn: {src}).</p>
      </div>
    )
  }
  return (
    <div className="ref-box cons-box" onClick={onGo} role="button" tabIndex={0} onKeyDown={e => e.key === 'Enter' && onGo()}>
      <ul className="ref-legend-list">
        <li><i style={{ background: 'var(--error)' }} /><b>{s.n_contradiction}</b> mâu thuẫn số liệu</li>
        <li><i style={{ background: 'var(--warning)' }} /><b>{s.n_needs_review}</b> cần giảng viên xem lại</li>
        <li><i style={{ background: 'var(--ok)' }} /><b>{s.n_supported}</b>/{s.n_claims_checked} số trong câu khớp với bảng</li>
        <li className="muted small">Nguồn: {src}{rep.facttagger?.status === 'queued' || rep.facttagger?.status === 'running' ? ' · FactTagger đang phân tích…' : ''}</li>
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
                ⚠️ <b>{c.uncited}</b> tài liệu chưa được trích dẫn trong bài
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
