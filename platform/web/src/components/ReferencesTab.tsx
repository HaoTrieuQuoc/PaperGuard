import { useEffect, useMemo, useState, useCallback } from 'react'
import { api } from '../api'
import type { RefEntry, RefReport, RefStatus } from '../types'
import { AlertIcon, ErrorIcon, InfoIcon } from './ui/icons'

const STATUS_META: Record<RefStatus, { label: string; short: string; hint: string }> = {
  VERIFIED: {
    label: 'Đã xác minh',
    short: 'Khớp chuẩn',
    hint: 'Tìm thấy đúng bài báo này trên cơ sở dữ liệu học thuật quốc tế.',
  },
  PARTIAL: {
    label: 'Lệch thông tin',
    short: 'Lệch trường',
    hint: 'Đã tìm thấy bài báo, nhưng có thông tin sai khác (năm, tác giả, hội nghị, hoặc số trang).',
  },
  MISMATCH: {
    label: 'Không khớp',
    short: 'Sai lệch lớn',
    hint: 'Thông tin có độ lệch đáng kể với bản gốc: có thể sai sót nghiêm trọng hoặc tài liệu không có thật.',
  },
  NOT_FOUND: {
    label: 'Không tìm thấy',
    short: 'Chưa lập chỉ mục',
    hint: 'Không tìm thấy trên Crossref và OpenAlex. Cần kiểm tra lại: có thể là hội thảo địa phương, sách tiếng Việt, trang web, hoặc trích dẫn bịa đặt do AI sinh ra.',
  },
  PENDING: {
    label: 'Đang tra cứu',
    short: 'Đang tra',
    hint: 'Đang tiến hành đối soát trực tuyến với các nguồn học thuật.',
  },
  ERROR: {
    label: 'Lỗi tra cứu',
    short: 'Lỗi nguồn',
    hint: 'Tạm thời không kết nối được nguồn dữ liệu học thuật cho tài liệu này.',
  },
}

type FilterType = 'all' | 'attention' | 'verified' | 'flagged' | 'missing_info' | 'uncited' | 'unresolved' | 'not_found' | 'partial'

const isWeb = (e: RefEntry) => e.flags.some(f => f.kind === 'web_resource' || f.kind?.includes('web'))

// Same rule as needs_attention() in backend/src/paperguard/references/checker.py; change both together.
// Kept here because it must follow the live entries while online verification is still running.
function needsAttention(e: RefEntry): boolean {
  if (e.status === 'PENDING' && e.cited_at.length && !e.flags.some(f => f.level !== 'info')) return false
  return e.status !== 'VERIFIED' || e.flags.some(f => f.level !== 'info') || e.cited_at.length === 0
}

function shortAuthors(a?: string[]): string | null {
  if (!a || !a.length) return null
  return a.slice(0, 6).join(', ') + (a.length > 6 ? ` và ${a.length - 6} đồng tác giả khác` : '')
}

function reason(e: RefEntry): string {
  const bad = e.flags.find(f => f.level === 'error') ?? e.flags.find(f => f.level === 'warning')
  if (bad) return bad.message
  if (e.diffs.length) {
    const fields = e.diffs.map(d => d.field.toLowerCase()).join(', ')
    return `Lệch thông tin: ${fields}.`
  }
  if (e.cited_at.length === 0) return 'Chưa được trích dẫn trong nội dung bài.'
  if (e.status === 'VERIFIED' && e.match) return `Khớp chính xác với ${e.match.source}.`
  if (e.status === 'NOT_FOUND') {
    return isWeb(e)
      ? 'Trang web / tài nguyên trực tuyến: không nằm trong CSDL học thuật.'
      : 'Không tìm thấy trong Crossref & OpenAlex (kiểm tra nguy cơ tài liệu ảo).'
  }
  return STATUS_META[e.status]?.hint ?? ''
}

export default function ReferencesTab({ id }: { id: string }) {
  const [rep, setRep] = useState<RefReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [filter, setFilter] = useState<FilterType>('flagged')
  const [initFilterDone, setInitFilterDone] = useState(false)
  const [showMap, setShowMap] = useState(false)
  const [search, setSearch] = useState('')
  const [sel, setSel] = useState<number | null>(null)
  const [tick, setTick] = useState(0)
  const [isReverifying, setIsReverifying] = useState(false)

  useEffect(() => { setFilter('flagged'); setInitFilterDone(false); setShowMap(false) }, [id])

  useEffect(() => {
    if (!rep || initFilterDone) return
    if (rep.online.status === 'pending' || rep.online.status === 'running') return
    const hasAttention = rep.entries.some(needsAttention)
    if (!hasAttention) setFilter('all')
    setInitFilterDone(true)
  }, [rep, initFilterDone])

  useEffect(() => {
    let stop = false
    let timer: number | undefined
    const load = async () => {
      try {
        const r = await api.references(id)
        if (stop) return
        setRep(r)
        setErr(null)
        if (r.online.status === 'pending' || r.online.status === 'running') {
          timer = window.setTimeout(load, 1000)
        } else {
          setIsReverifying(false)
        }
      } catch (e) {
        if (!stop) {
          setErr(String((e as Error).message))
          setIsReverifying(false)
        }
      }
    }
    load()
    return () => {
      stop = true
      window.clearTimeout(timer)
    }
  }, [id, tick])

  // Sort references numerically
  const entries = useMemo(() => [...(rep?.entries ?? [])].sort((a, b) => a.number - b.number), [rep])

  // Collect unresolved missing reference IDs
  const unresolvedMissingSet = useMemo(() => {
    const set = new Set<string | number>()
    if (rep?.citations?.unresolved) {
      for (const u of rep.citations.unresolved) {
        for (const m of u.missing) {
          set.add(m)
        }
      }
    }
    return set
  }, [rep])

  // Counts for each filter
  const counts = useMemo(() => {
    let verifiedCount = 0
    let attentionCount = 0
    let missingInfoCount = 0
    let uncitedCount = 0
    let partialCount = 0
    let notFoundCount = 0

    for (const e of entries) {
      if (needsAttention(e)) attentionCount++
      if (e.status === 'VERIFIED' && !e.flags.some(f => f.level === 'error')) verifiedCount++
      if (e.status === 'PARTIAL' || e.status === 'MISMATCH') partialCount++
      if (e.status === 'NOT_FOUND') notFoundCount++
      if (e.parsed.year == null || !e.parsed.doi) missingInfoCount++
      if (e.cited_at.length === 0) uncitedCount++
    }

    return {
      all: entries.length,
      attention: attentionCount,
      verified: verifiedCount,
      partial: partialCount,
      notFound: notFoundCount,
      missingInfo: missingInfoCount,
      uncited: uncitedCount,
      unresolved: rep?.citations?.unresolved?.length ?? 0,
    }
  }, [entries, rep])

  // Filtered and searched list
  const list = useMemo(() => {
    const q = search.trim().toLowerCase()
    return entries.filter(e => {
      // 1. Filter condition
      if (filter === 'attention' && !needsAttention(e)) return false
      if (filter === 'flagged' && !needsAttention(e)) return false
      if (filter === 'verified' && (e.status !== 'VERIFIED' || e.flags.some(f => f.level === 'error'))) return false
      if (filter === 'partial' && e.status !== 'PARTIAL' && e.status !== 'MISMATCH') return false
      if (filter === 'not_found' && e.status !== 'NOT_FOUND') return false
      if (filter === 'missing_info' && e.parsed.year != null && e.parsed.doi) return false
      if (filter === 'uncited' && e.cited_at.length > 0) return false
      if (filter === 'unresolved' && !unresolvedMissingSet.has(e.number) && !unresolvedMissingSet.has(String(e.number))) return false

      // 2. Search query
      if (q) {
        if (String(e.number) === q || `[${e.number}]` === q) return true
        if (e.text.toLowerCase().includes(q)) return true
        if (e.parsed.title?.toLowerCase().includes(q)) return true
        if (e.parsed.authors.some(a => a.toLowerCase().includes(q))) return true
        if (e.parsed.venue?.toLowerCase().includes(q)) return true
        if (e.parsed.doi?.toLowerCase().includes(q)) return true
        if (e.match?.title?.toLowerCase().includes(q)) return true
        if (e.match?.doi?.toLowerCase().includes(q)) return true
        if (e.match?.authors?.some(a => a.toLowerCase().includes(q))) return true
        return false
      }

      return true
    })
  }, [entries, filter, search, unresolvedMissingSet])

  // Auto-focus first visible item if current selection not in list
  useEffect(() => {
    if (rep && entries.length > 0) {
      if (sel == null || !entries.some(e => e.number === sel)) {
        setSel(list[0]?.number ?? entries[0].number)
      }
    }
  }, [rep, entries, list, sel])

  // Keyboard navigation J / K / ArrowUp / ArrowDown
  const handleKeyDown = useCallback(
    (event: KeyboardEvent) => {
      // Ignore if user is typing in search input
      const target = event.target as HTMLElement
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) {
        return
      }

      if (!list.length) return

      const currentIndex = list.findIndex(e => e.number === sel)
      if (event.key === 'ArrowDown' || event.key === 'j') {
        event.preventDefault()
        const nextIndex = currentIndex < list.length - 1 ? currentIndex + 1 : 0
        setSel(list[nextIndex].number)
      } else if (event.key === 'ArrowUp' || event.key === 'k') {
        event.preventDefault()
        const prevIndex = currentIndex > 0 ? currentIndex - 1 : list.length - 1
        setSel(list[prevIndex].number)
      } else if (event.key === 'Escape') {
        if (search) setSearch('')
      }
    },
    [list, sel, search]
  )

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [handleKeyDown])

  const handleReverify = async () => {
    try {
      setIsReverifying(true)
      await api.reverify(id)
      setTick(t => t + 1)
    } catch (e) {
      setErr(String((e as Error).message))
      setIsReverifying(false)
    }
  }

  if (err) {
    return (
      <div className="card pad refs-empty">
        <div className="refs-empty-icon"><AlertIcon /></div>
        <h2>Chưa thể tải kết quả đối chiếu tài liệu tham khảo</h2>
        {err.includes('không đúng mẫu') ? (
          <p className="muted">{err}</p>
        ) : (
          <>
            <p className="muted">
              Hệ thống chưa tìm thấy dữ liệu đối chiếu hoặc phiên bản này chưa được phân tích module References.
            </p>
            <p className="hint">{err}</p>
            <button className="btn small" onClick={handleReverify} disabled={isReverifying}>
              {isReverifying ? 'Đang gửi yêu cầu…' : 'Tra cứu lại'}
            </button>
          </>
        )}
      </div>
    )
  }

  if (!rep) {
    return (
      <div className="refs-loading-panel">
        <div className="refs-loading-spinner" />
        <p className="muted">Đang phân tích danh mục tài liệu tham khảo và đối chiếu cơ sở dữ liệu học thuật…</p>
      </div>
    )
  }

  if (!entries.length) {
    return (
      <div className="card pad refs-empty">
        <div className="refs-empty-icon">📚</div>
        <h2>Không tìm thấy danh mục tài liệu tham khảo</h2>
        <p className="muted">
          PaperGuard không phát hiện phần References trong bài báo này. Vui lòng kiểm tra lại cấu trúc tiêu đề hoặc định dạng tệp PDF.
        </p>
      </div>
    )
  }

  const on = rep.online
  const running = on.status === 'pending' || on.status === 'running' || isReverifying
  const current = entries.find(e => e.number === sel) ?? list[0] ?? entries[0]
  const problems = rep.citations.unresolved.length
  const uncitedCount = rep.citations.uncited.length
  const okCount = entries.filter(e => e.status === 'VERIFIED' && !e.flags.some(f => f.level !== 'info')).length
  const mismatchCount = entries.filter(e => e.status === 'MISMATCH' || e.status === 'PARTIAL').length
  const notFoundCount = entries.filter(e => e.status === 'NOT_FOUND').length

  return (
    <div className="refs">
      {/* 1. Header & Live Online Verification Status */}
      <section className="refs-header-card">
        <div className="refs-header-top">
          <div className="refs-headline-wrap">
            <div className="refs-title-row">
              <span className="refs-badge-title">Kiểm định thư mục & Trích dẫn</span>
              {running ? (
                <span className="refs-status-tag running">Đang tra cứu trực tuyến</span>
              ) : on.status === 'offline' ? (
                <span className="refs-status-tag offline">Chế độ ngoại tuyến</span>
              ) : (
                <span className="refs-status-tag done">Hoàn tất đối soát</span>
              )}
            </div>
            <h2 className="refs-main-heading">
              {running
                ? `Đang tra cứu Crossref & OpenAlex (${on.done}/${on.total})…`
                : on.status === 'offline'
                ? 'Không kết nối được dịch vụ học thuật bên ngoài'
                : `Đối soát ${entries.length} tài liệu tham khảo`}
            </h2>
          </div>

          <div className="refs-actions-top">
            <button
              className="btn ghost small refs-btn-refresh"
              onClick={handleReverify}
              disabled={running}
              title="Gửi lại yêu cầu tra cứu Crossref và OpenAlex"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67" />
              </svg>
              {running ? 'Đang tra cứu…' : 'Tra cứu lại'}
            </button>
          </div>
        </div>

        {running && (
          <div className="refs-progress-bar" role="progressbar" aria-valuemin={0} aria-valuemax={on.total} aria-valuenow={on.done}>
            <div
              className="refs-progress-fill"
              style={{ width: `${on.total > 0 ? Math.min(100, Math.round((on.done / on.total) * 100)) : 10}%` }}
            />
          </div>
        )}

        {/* 2. Three Editorial Metric Cards (Fixing Feedback 2.2: Distinct Academic Verification vs Citation Linkage) */}
        <div className="refs-metrics-grid">
          {/* Tile 1: Academic Verification */}
          <div className="refs-metric-tile" onClick={() => setFilter('verified')}>
            <div className="refs-metric-label">Xác thực học thuật (Crossref / OpenAlex)</div>
            <div className="refs-metric-stat">
              <span className="metric-val text-ok">{okCount}</span>
              <span className="metric-total">/ {entries.length}</span>
            </div>
            <div className="refs-metric-desc">
              <span className="badge-micro ok">{okCount} chuẩn xác</span>
              {mismatchCount > 0 && <span className="badge-micro warn">{mismatchCount} lệch thông tin</span>}
              {notFoundCount > 0 && <span className="badge-micro nf">{notFoundCount} chưa tìm thấy</span>}
            </div>
          </div>

          {/* Tile 2: In-Text Citations Linkage */}
          <div className="refs-metric-tile" onClick={() => setFilter(uncitedCount > 0 ? 'uncited' : 'all')}>
            <div className="refs-metric-label">Mạng lưới trích dẫn trong bài</div>
            <div className="refs-metric-stat">
              <span className="metric-val">{rep.citations.total}</span>
              <span className="metric-total">chỗ trích dẫn</span>
            </div>
            <div className="refs-metric-desc">
              {uncitedCount === 0 ? (
                <span className="badge-micro ok">100% tài liệu được trích dẫn</span>
              ) : (
                <span className="badge-micro warn"><AlertIcon /> {uncitedCount} tài liệu chưa nhắc tới</span>
              )}
              {problems > 0 && <span className="badge-micro err"><ErrorIcon /> {problems} trích dẫn thiếu mục</span>}
            </div>
          </div>

          {/* Tile 3: Academic Integrity & Recency */}
          <div className="refs-metric-tile">
            <div className="refs-metric-label">Liêm chính học thuật & Niên đại</div>
            <div className="refs-metric-stat">
              {rep.quality.recent_share != null ? (
                <>
                  <span className="metric-val">{Math.round(rep.quality.recent_share * 100)}%</span>
                  <span className="metric-total">gần đây ({rep.quality.recent_window} năm)</span>
                </>
              ) : (
                <span className="metric-val text-muted">–</span>
              )}
            </div>
            <div className="refs-metric-desc">
              {rep.quality.self_citations.length > 0 ? (
                <span className="badge-micro warn" title={`Trùng tác giả: ${rep.quality.own_authors.join(', ')}`}>
                  {rep.quality.self_citations.length} tự trích dẫn
                </span>
              ) : (
                <span className="badge-micro neutral">0 tự trích dẫn</span>
              )}
              {rep.quality.duplicates.length > 0 && (
                <span className="badge-micro err">{rep.quality.duplicates.length} cặp bị trùng</span>
              )}
            </div>
          </div>
        </div>

        {/* 3. Secondary: Numbered Reference Matrix Map (Collapsed by default) */}
        <div className="refs-map-section">
          <div className="refs-map-header" style={{ cursor: 'pointer' }} onClick={() => setShowMap(s => !s)}>
            <span className="refs-map-title">
              Bản đồ kiểm tra theo số thứ tự (1–{entries.length})
            </span>
            <button
              type="button"
              className="btn ghost small"
              onClick={e => { e.stopPropagation(); setShowMap(s => !s) }}
              aria-expanded={showMap}
            >
              {showMap ? 'Thu gọn ▴' : 'Xem bản đồ ▾'}
            </button>
          </div>

          {showMap && (
            <>
              <div className="refs-map-legend" style={{ marginTop: 8, marginBottom: 8 }}>
                <span className="leg-item leg-ok">Đã xác minh</span>
                <span className="leg-item leg-part">Lệch thông tin</span>
                <span className="leg-item leg-mismatch">Không khớp</span>
                <span className="leg-item leg-nf">Không tìm thấy</span>
                <span className="leg-item leg-uncited">Chưa trích dẫn</span>
              </div>
              <div className="refmap" role="group" aria-label="Bản đồ tài liệu theo số thứ tự">
                {entries.map(e => {
                  const isUncited = e.cited_at.length === 0
                  const isSelected = e.number === sel
                  return (
                    <button
                      key={e.number}
                      className={`cell st-${e.status} ${isUncited ? 'uncited' : ''} ${isSelected ? 'on' : ''}`}
                      onClick={() => {
                        setSel(e.number)
                        if (!list.some(x => x.number === e.number)) {
                          setFilter('all')
                        }
                      }}
                      title={`[${e.number}] ${STATUS_META[e.status]?.label ?? e.status}${
                        isUncited ? ' (Chưa được trích dẫn trong bài)' : ` (${e.cited_at.length} chỗ trích dẫn)`
                      }: ${e.parsed.title || e.text.slice(0, 80)}`}
                    >
                      <span className="cell-num">{e.number}</span>
                      {isUncited && <span className="cell-uncited-dot" aria-hidden="true" />}
                    </button>
                  )
                })}
              </div>
            </>
          )}
        </div>
      </section>

      {/* 4. Critical In-Text Citation Issues Banner */}
      {(problems > 0 || rep.quality.duplicates.length > 0) && (
        <section className="refs-callouts-grid">
          {problems > 0 && (
            <div className="ref-callout err">
              <div className="ref-callout-icon"><ErrorIcon /></div>
              <div className="ref-callout-content">
                <div className="ref-callout-title">
                  <b>{problems} vị trí trích dẫn mồ côi (không có trong danh mục References)</b>
                </div>
                <div className="ref-unresolved-chips">
                  {rep.citations.unresolved.map((u, i) => (
                    <span key={i} className="unresolved-pill">
                      <b>{u.label}</b> (Trang {u.page}): thiếu [{u.missing.join(', ')}]
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}

          {rep.quality.duplicates.length > 0 && (
            <div className="ref-callout warn">
              <div className="ref-callout-icon"><AlertIcon /></div>
              <div className="ref-callout-content">
                <div className="ref-callout-title">
                  <b>{rep.quality.duplicates.length} cặp tài liệu trùng lặp</b>: {rep.quality.duplicates.map(g => `[${g.join('] và [')}]`).join('; ')}
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {/* 5. Filter Tabs & Search Bar */}
      <section className="refs-controls-bar">
        <div className="refs-filter-tabs" role="tablist">
          <FilterButton active={filter === 'all'} onClick={() => setFilter('all')} count={counts.all}>
            Tất cả
          </FilterButton>
          <FilterButton active={filter === 'verified'} onClick={() => setFilter('verified')} count={counts.verified} variant="ok">
            Đã xác minh
          </FilterButton>
          <FilterButton
            active={filter === 'flagged' || filter === 'attention'}
            onClick={() => setFilter('flagged')}
            count={counts.attention}
            variant="warn"
          >
            Cần xem lại
          </FilterButton>
          <FilterButton
            active={filter === 'partial'}
            onClick={() => setFilter('partial')}
            count={counts.partial}
            variant="part"
          >
            Lệch thông tin
          </FilterButton>
          <FilterButton
            active={filter === 'not_found'}
            onClick={() => setFilter('not_found')}
            count={counts.notFound}
            variant="nf"
          >
            Không tìm thấy
          </FilterButton>
          <FilterButton
            active={filter === 'missing_info'}
            onClick={() => setFilter('missing_info')}
            count={counts.missingInfo}
            variant="neutral"
          >
            Thiếu Năm / DOI
          </FilterButton>
          <FilterButton
            active={filter === 'uncited'}
            onClick={() => setFilter('uncited')}
            count={counts.uncited}
            variant={counts.uncited > 0 ? 'warn' : 'neutral'}
          >
            Chưa trích dẫn
          </FilterButton>
          {counts.unresolved > 0 && (
            <FilterButton
              active={filter === 'unresolved'}
              onClick={() => setFilter('unresolved')}
              count={counts.unresolved}
              variant="err"
            >
              Trích dẫn mồ côi
            </FilterButton>
          )}
        </div>

        <div className="refs-search-box">
          <svg className="refs-search-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            type="text"
            className="refs-search-input"
            placeholder="Tìm theo số [1], tên bài, tác giả, DOI hoặc nơi xuất bản…"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
          {search && (
            <button className="refs-search-clear" onClick={() => setSearch('')} title="Xóa tìm kiếm">
              ✕
            </button>
          )}
          <span className="refs-search-count">
            {list.length}/{entries.length}
          </span>
        </div>
      </section>

      {/* 6. Main Workspace: Reference List (Left) + Detail Inspector Panel (Right) */}
      <div className="refs-workspace">
        {/* Left: References Ledger */}
        <section className="refs-list-container">
          <div className="refs-list-header">
            <span className="refs-list-title">Danh mục bài viết ({list.length} mục)</span>
          </div>

          <ol className="ref-list" role="list">
            {list.length === 0 ? (
              <li className="refs-empty-list">
                <p>Không có tài liệu nào phù hợp với bộ lọc và từ khóa tìm kiếm.</p>
                {(filter !== 'all' || search) && (
                  <button
                    className="btn ghost small"
                    onClick={() => {
                      setFilter('all')
                      setSearch('')
                    }}
                  >
                    Đặt lại bộ lọc
                  </button>
                )}
              </li>
            ) : (
              list.map(e => {
                const isSelected = e.number === sel
                const hasMismatch = e.status === 'PARTIAL' || e.status === 'MISMATCH'
                const isUncited = e.cited_at.length === 0
                const cleanText = e.text.replace(/^\s*(\[\d+\]|\d+\.)\s*/, '')
                const year = e.parsed.year ?? e.match?.year
                const doi = e.parsed.doi ?? e.match?.doi
                const venue = e.parsed.venue ?? e.match?.venue

                return (
                  <li key={e.number} className="ref-list-item-wrapper">
                    <button
                      className={`ref-item st-${e.status} ${isSelected ? 'on' : ''}`}
                      aria-current={isSelected}
                      onClick={() => {
                        setSel(e.number)
                        if (window.innerWidth <= 1100) {
                          document.querySelector('.ref-detail')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                        }
                      }}
                    >
                      <div className="ref-item-left">
                        <span className={`rnum st-${e.status}`}>{e.number}</span>
                      </div>

                      <div className="ref-item-main">
                        <div className="ref-item-topbar">
                          <span className={`rst-badge st-${e.status}`}>
                            {STATUS_META[e.status]?.short ?? STATUS_META[e.status]?.label ?? e.status}
                          </span>

                          {e.match?.source && (
                            <span className="ref-source-pill" title={`Tìm thấy trên ${e.match.source}`}>
                              {e.match.source}
                            </span>
                          )}

                          {isWeb(e) && <span className="ref-source-pill web">Web / Dữ liệu</span>}

                          {year && <span className="ref-meta-tag year">{year}</span>}

                          {isUncited ? (
                            <span className="ref-meta-tag uncited"><AlertIcon /> Chưa trích dẫn</span>
                          ) : (
                            <span className="ref-meta-tag cited" title={`Trang: ${e.cited_at.map(c => c.page).join(', ')}`}>
                              📍 {e.cited_at.length} lần dẫn (Trang {e.cited_at.map(c => c.page).slice(0, 3).join(', ')}
                              {e.cited_at.length > 3 ? '…' : ''})
                            </span>
                          )}

                          {hasMismatch && <span className="ref-meta-tag diff">Lệch thông tin</span>}
                        </div>

                        <p className="rtext">{cleanText}</p>

                        <div className="ref-item-submeta">
                          {doi && (
                            <span className="rdoi-tag" title={doi}>
                              DOI: {doi.length > 35 ? `${doi.slice(0, 35)}…` : doi}
                            </span>
                          )}
                          {venue && <span className="rvenue-tag">{venue}</span>}
                          <span className="rwhy-text">{reason(e)}</span>
                        </div>
                      </div>
                    </button>
                  </li>
                )
              })
            )}
          </ol>
        </section>

        {/* Right: Detail Inspector Panel */}
        <aside className="ref-detail-container">
          {current ? <DetailPanel id={id} e={current} /> : null}
        </aside>
      </div>
    </div>
  )
}

function FilterButton({
  active,
  onClick,
  count,
  variant,
  children,
}: {
  active: boolean
  onClick: () => void
  count: number
  variant?: 'ok' | 'warn' | 'err' | 'part' | 'nf' | 'neutral'
  children: React.ReactNode
}) {
  return (
    <button
      role="tab"
      aria-selected={active}
      className={`rchip ${variant ? `v-${variant}` : ''} ${active ? 'on' : ''}`}
      onClick={onClick}
    >
      <span className="rchip-label">{children}</span>
      <span className="rchip-count">{count}</span>
    </button>
  )
}

interface FieldDef {
  key: string
  label: string
  yours: (e: RefEntry) => unknown
  found: (e: RefEntry) => unknown
}

const COMPARISON_FIELDS: FieldDef[] = [
  { key: 'Tên bài', label: 'Tên bài báo', yours: e => e.parsed.title, found: e => e.match?.title },
  { key: 'Tác giả', label: 'Tác giả', yours: e => e.parsed.authors.join(', '), found: e => shortAuthors(e.match?.authors) },
  { key: 'Năm', label: 'Năm xuất bản', yours: e => e.parsed.year, found: e => e.match?.year },
  { key: 'Nơi đăng', label: 'Nơi xuất bản / Venue', yours: e => e.parsed.venue, found: e => e.match?.venue },
  { key: 'DOI', label: 'Mã số DOI', yours: e => e.parsed.doi, found: e => e.match?.doi },
  { key: 'Loại ấn phẩm', label: 'Loại tài liệu', yours: () => null, found: e => e.match?.type },
]

function cleanRefText(text: string): string {
  return text.replace(/^\s*(?:\[\d+\]|\d+\.)\s*/, '').trim()
}

function scholarQuery(e: RefEntry): string {
  const title = (e.parsed.title ?? '').trim()
  const words = title.split(/\s+/).filter(Boolean)
  if (title.length >= 12 && words.length >= 2 && !/^\d{4}[a-z]?$/i.test(title)) {
    return title
  }
  return cleanRefText(e.text).slice(0, 240)
}

function DetailPanel({ id, e }: { id: string; e: RefEntry }) {
  const [citeIdx, setCiteIdx] = useState<number | null>(null)
  const [copied, setCopied] = useState(false)

  // Reset citation index when selection changes
  useEffect(() => {
    setCiteIdx(null)
    setCopied(false)
  }, [e.number])

  const diffSet = useMemo(() => new Set(e.diffs.map(d => d.field.toLowerCase())), [e.diffs])
  const activeCite = citeIdx != null && e.cited_at[citeIdx] ? e.cited_at[citeIdx] : null
  const queryParam = encodeURIComponent(scholarQuery(e))
  const cleanDOI = (e.parsed.doi || e.match?.doi || '').replace(/^https?:\/\/(dx\.)?doi\.org\//i, '')

  const handleCopyText = () => {
    navigator.clipboard.writeText(cleanRefText(e.text))
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className={`rd-panel st-${e.status}`}>
      {/* Panel Top Heading */}
      <div className="rd-header">
        <div className="rd-header-badge-row">
          <span className={`rnum large st-${e.status}`}>[{e.number}]</span>
          <span className={`rst-badge-lg st-${e.status}`}>
            {STATUS_META[e.status]?.label ?? e.status}
          </span>
          <span className="rd-page-tag">Trang {e.page} trong bài</span>
        </div>

        <div className="rd-quick-actions">
          <button className="rd-action-btn" onClick={handleCopyText} title="Sao chép toàn bộ văn bản trích dẫn này">
            {copied ? (
              <>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polyline points="20 6 9 17 4 12" />
                </svg>
                <span>Đã sao chép</span>
              </>
            ) : (
              <>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                </svg>
                <span>Sao chép</span>
              </>
            )}
          </button>

          {cleanDOI && (
            <a
              className="rd-action-btn"
              href={`https://doi.org/${cleanDOI}`}
              target="_blank"
              rel="noreferrer"
              title="Mở tài liệu gốc theo liên kết DOI"
            >
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                <polyline points="15 3 21 3 21 9" />
                <line x1="10" y1="14" x2="21" y2="3" />
              </svg>
              <span>Mở DOI</span>
            </a>
          )}

          {e.match?.url && !cleanDOI && (
            <a className="rd-action-btn" href={e.match.url} target="_blank" rel="noreferrer" title="Mở trang gốc từ nhà xuất bản">
              <span>{e.match.source}</span>
            </a>
          )}

          <a
            className="rd-action-btn"
            href={`https://scholar.google.com/scholar?q=${queryParam}`}
            target="_blank"
            rel="noreferrer"
            title="Tìm kiếm bài báo này trên Google Scholar"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
            </svg>
            <span>Google Scholar</span>
          </a>
        </div>
      </div>

      {/* Snippet from PDF (Crop) */}
      <div className="rd-section">
        <div className="rd-section-label">Trích dẫn trong bài (Trang {e.page})</div>
        <figure className="rd-crop-box">
          <img
            src={api.cropUrl(id, e.page, e.bbox, '4f46e5')}
            alt={`Ảnh chụp trích dẫn số [${e.number}] tại trang ${e.page}`}
            loading="lazy"
          />
        </figure>
      </div>

      {/* Side-by-side / Comparison Table ("Trong bài" vs "[Nguồn] ghi") */}
      {e.match ? (
        <div className="rd-section">
          <div className="rd-section-header">
            <span className="rd-section-label">Bảng đối soát thông tin chi tiết</span>
            {e.match.title_similarity != null && (
              <span className="rd-similarity-pill" title="Mức độ tương đồng tiêu đề bài báo">
                Độ tương đồng tiêu đề: {Math.round(e.match.title_similarity * 100)}%
              </span>
            )}
          </div>

          <div className="rd-table-wrapper">
            <table className="rd-compare-table">
              <thead>
                <tr>
                  <th className="col-field">Trường thông tin</th>
                  <th className="col-manuscript">Trong bài</th>
                  <th className="col-source">{e.match.source || 'Nguồn đối soát'} ghi</th>
                </tr>
              </thead>
              <tbody>
                {COMPARISON_FIELDS.map(f => {
                  const y = f.yours(e)
                  const fo = f.found(e)
                  if (y == null && fo == null) return null
                  const isFieldDiff =
                    diffSet.has(f.key.toLowerCase()) ||
                    diffSet.has(f.label.toLowerCase()) ||
                    (f.key === 'Năm' && diffSet.has('year')) ||
                    (f.key === 'Tác giả' && diffSet.has('authors')) ||
                    (f.key === 'Tên bài' && diffSet.has('title')) ||
                    (f.key === 'DOI' && diffSet.has('doi')) ||
                    (f.key === 'Nơi đăng' && diffSet.has('venue'))

                  return (
                    <tr key={f.key} className={isFieldDiff ? 'diff-row' : ''}>
                      <th scope="row" className="field-name">
                        <span>{f.label}</span>
                        {isFieldDiff && <span className="diff-badge">Lệch</span>}
                      </th>
                      <td className="field-manuscript">
                        {y == null || y === '' ? <span className="empty-field">Không có trong bài</span> : String(y)}
                      </td>
                      <td className="field-source">
                        {fo == null || fo === '' ? <span className="empty-field">Chưa ghi nhận</span> : String(fo)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="rd-section">
          <div className="rd-not-found-card">
            <b>Chưa có dữ liệu đối chiếu trực tuyến</b>
          </div>
        </div>
      )}

      {/* Diagnostics / Flags List */}
      {e.flags.length > 0 && (
        <div className="rd-section">
          <div className="rd-section-label">Cảnh báo & Đánh giá định dạng ({e.flags.length})</div>
          <ul className="rd-flags-list">
            {e.flags.map((f, i) => (
              <li key={i} className={`rd-flag-item lvl-${f.level}`}>
                <div className="flag-icon">
                  {f.level === 'error' ? <ErrorIcon /> : f.level === 'warning' ? <AlertIcon /> : <InfoIcon />}
                </div>
                <div className="flag-body">
                  <div className="flag-msg">{f.message}</div>
                  {f.link && (
                    <a className="flag-link" href={f.link} target="_blank" rel="noreferrer">
                      Tài liệu tham chiếu chuẩn
                    </a>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* In-Text Citations Navigation */}
      <div className="rd-section">
        <div className="rd-section-header">
          <span className="rd-section-label">
            Vị trí xuất hiện trong bài ({e.cited_at.length} chỗ trích dẫn)
          </span>
        </div>

        {e.cited_at.length > 0 ? (
          <>
            <div className="rd-cite-chips-row">
              {e.cited_at.map((c, i) => {
                const active = citeIdx === i
                return (
                  <button
                    key={i}
                    className={`rd-cite-chip ${active ? 'on' : ''}`}
                    onClick={() => setCiteIdx(active ? null : i)}
                    title={`Xem ngữ cảnh trích dẫn tại trang ${c.page}`}
                  >
                    <span className="cite-dot" />
                    Trang {c.page}
                    {c.label && <span className="cite-sublabel">({c.label})</span>}
                  </button>
                )
              })}
            </div>

            {activeCite ? (
              <figure className="rd-crop-box in-text">
                <figcaption className="rd-crop-caption">
                  Ngữ cảnh trích dẫn <b>[{activeCite.label || e.number}]</b> tại trang {activeCite.page}:
                </figcaption>
                <img
                  src={api.cropUrl(id, activeCite.page, activeCite.bbox, '4f46e5')}
                  alt={`Ngữ cảnh trích dẫn tại trang ${activeCite.page}`}
                  loading="lazy"
                />
              </figure>
            ) : (
              <p className="rd-cite-hint muted small">
                Bấm vào các nút trang ở trên để xem trích đoạn ngữ cảnh chứa vị trí trích dẫn tài liệu này trong thân bài.
              </p>
            )}
          </>
        ) : (
          <div className="rd-uncited-warning">
            <b><AlertIcon /> Tài liệu mồ côi: Không được trích dẫn trong thân bài</b>
            <p>
              Tài liệu số [{e.number}] xuất hiện trong danh mục References nhưng không tìm thấy vị trí trích dẫn tương ứng trong
              toàn bộ các trang thân bài. Giảng viên nên nhắc sinh viên kiểm tra lại việc trích dẫn hoặc loại bỏ tài liệu này.
            </p>
          </div>
        )}
      </div>

      {e.error && (
        <div className="rd-section">
          <div className="rd-error-box">
            <b>Lưu ý kỹ thuật:</b> {e.error}
          </div>
        </div>
      )}
    </div>
  )
}
