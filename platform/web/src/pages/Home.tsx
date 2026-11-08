import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { Health, Job } from '../types'

type Sort = 'new' | 'errors' | 'title'
const ACCEPT = '.pdf,.zip,application/pdf,application/zip'

export default function Home({ health }: { health: Health | null }) {
  const [templates, setTemplates] = useState<{ id: string; name: string; description: string; page_limit: number | null }[]>([])
  const [template, setTemplate] = useState('springer_lncs')
  const [maxPages, setMaxPages] = useState<string>('')
  const [anonymous, setAnonymous] = useState(false)
  const [strict, setStrict] = useState(false)
  const [batch, setBatch] = useState('')
  const [batches, setBatches] = useState<string[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [notice, setNotice] = useState<{ n: number; skipped: string[] } | null>(null)
  const [drag, setDrag] = useState(false)
  const [q, setQ] = useState('')
  const [show, setShow] = useState('')            // batch filter of the list
  const [sort, setSort] = useState<Sort>('new')
  const input = useRef<HTMLInputElement>(null)

  const refresh = () => {
    api.jobs().then(setJobs).catch(() => {})
    api.batches().then(setBatches).catch(() => {})
  }
  useEffect(() => {
    api.templates().then(t => { setTemplates(t); if (t[0] && !t.find(x => x.id === template)) setTemplate(t[0].id) }).catch(() => {})
    refresh()
    const t = setInterval(refresh, 3000)
    return () => clearInterval(t)
  }, [])

  async function send(list: FileList | null | undefined) {
    const files = Array.from(list ?? [])
    if (!files.length) return
    const ok = files.filter(f => /\.(pdf|zip)$/i.test(f.name))
    if (!ok.length) { setErr('Chỉ nhận file PDF hoặc file .zip chứa các PDF.'); return }
    setBusy(true); setErr(null); setNotice(null)
    try {
      const r = await api.upload(ok, { template, maxPages: maxPages ? Number(maxPages) : null, anonymous, strict, batch: batch.trim() })
      const skipped = [...files.filter(f => !ok.includes(f)).map(f => `${f.name}: không phải PDF hoặc zip`), ...r.skipped]
      if (r.jobs.length === 1 && ok.length === 1 && !ok[0].name.toLowerCase().endsWith('.zip') && !skipped.length) {
        window.location.hash = `#/jobs/${r.jobs[0].id}/overview`
        return
      }
      setNotice({ n: r.jobs.length, skipped })
      if (batch.trim()) setShow(batch.trim())
      refresh()
    } catch (e) {
      setErr(String((e as Error).message))
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  async function remove(id: string) {
    if (!confirm('Xoá bài này và kết quả kiểm tra? Không thể hoàn tác.')) return
    await api.remove(id).catch(e => alert(e.message))
    refresh()
  }

  async function removeAll() {
    if (!confirm(`Xoá cả ${jobs.length} bài và toàn bộ kết quả kiểm tra? Không thể hoàn tác.`)) return
    const r = await api.removeAll().catch(e => { alert(e.message); return null })
    if (r?.kept.length) alert(`Đã xoá ${r.deleted} bài. ${r.kept.length} bài đang chạy được giữ lại, xoá sau khi chạy xong.`)
    refresh()
  }

  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase()
    const list = jobs.filter(j => (!show || j.batch === show) && (!needle || [j.summary?.title, j.file_name, ...(j.summary?.authors ?? [])]
      .some(v => v?.toLowerCase().includes(needle))))
    const errs = (j: Job) => j.summary?.rejected ? 1e6 : (j.summary?.by_severity.error ?? 0) * 1000 + (j.summary?.by_severity.warning ?? 0)
    if (sort === 'errors') return [...list].sort((a, b) => errs(b) - errs(a))
    if (sort === 'title') return [...list].sort((a, b) => (a.summary?.title ?? a.file_name).localeCompare(b.summary?.title ?? b.file_name))
    return list
  }, [jobs, q, show, sort])
  const running = jobs.filter(j => j.status === 'queued' || j.status === 'running').length

  return (
    <div className="home">
      <section className="hero-card">
        <div>
          <h1>Kiểm tra định dạng bài báo</h1>
          <p className="muted">Tải lên bài PDF theo mẫu Springer LNCS, một bài hoặc cả lớp cùng lúc. PaperGuard chỉ ra từng chỗ
            chưa đúng định dạng (ở trang nào, sai ra sao) và tra cứu từng tài liệu tham khảo xem có thật, có ghi đúng không.</p>
          <ol className="how">
            <li><b>1</b>Tải một hoặc nhiều file PDF (hoặc file .zip)</li>
            <li><b>2</b>Xem lỗi được khoanh trên từng trang</li>
            <li><b>3</b>Xuất danh sách lỗi của cả lớp ra Excel</li>
          </ol>
          <div className="modules">
            <span className="mod on">① Format</span>
            <span className="mod">② Consistency · sắp có</span>
            <span className="mod on">③ References</span>
            <span className="mod">④ Memory · sắp có</span>
          </div>
        </div>
        <div
          className={`dropzone ${drag ? 'drag' : ''} ${busy ? 'busy' : ''}`}
          onDragOver={e => { e.preventDefault(); setDrag(true) }}
          onDragLeave={() => setDrag(false)}
          onDrop={e => { e.preventDefault(); setDrag(false); send(e.dataTransfer.files) }}
          onClick={() => input.current?.click()}
          role="button" tabIndex={0}
          onKeyDown={e => { if (e.key === 'Enter') input.current?.click() }}
        >
          <input ref={input} type="file" accept={ACCEPT} multiple hidden onChange={e => send(e.target.files)} />
          <div className="drop-icon">⬆</div>
          <b>{busy ? 'Đang tải lên…' : 'Kéo thả file PDF hoặc .zip vào đây'}</b>
          <span className="muted">được chọn nhiều file cùng lúc · mỗi PDF tối đa 60 MB</span>
        </div>
        <div className="options">
          <label>Lớp / đợt chấm (tuỳ chọn)
            <input list="batch-list" placeholder="Ví dụ: AI401 – cuối kỳ" value={batch} maxLength={80}
                   onChange={e => setBatch(e.target.value)} />
            <datalist id="batch-list">{batches.map(b => <option key={b} value={b} />)}</datalist>
          </label>
          <label>Mẫu bài báo
            <select value={template} onChange={e => setTemplate(e.target.value)}>
              {templates.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </label>
          <label>Số trang tối đa của hội nghị (không tính References)
            <input type="number" min={1} max={100} placeholder="Để trống nếu không giới hạn" value={maxPages}
                   onChange={e => setMaxPages(e.target.value)} />
          </label>
          <label className="check">
            <input type="checkbox" checked={anonymous} onChange={e => setAnonymous(e.target.checked)} />
            Bản nộp ẩn danh (không kiểm tra tên tác giả)
          </label>
          <label className="check" title="Soát cả các chi tiết trình bày nhỏ như dấu sau số hình, cỡ chữ chú thích, nhúng font. Mặc định chỉ kiểm tra những gì thật sự bắt buộc.">
            <input type="checkbox" checked={strict} onChange={e => setStrict(e.target.checked)} />
            Kiểm tra nghiêm ngặt (soát cả chi tiết trình bày nhỏ)
          </label>
          {err && <div className="alert bad">{err}</div>}
          {notice && (
            <div className="alert ok">
              Đã nhận {notice.n} bài{batch.trim() ? ` vào “${batch.trim()}”` : ''}, đang kiểm tra lần lượt.
              {notice.skipped.length > 0 && <details><summary>Bỏ qua {notice.skipped.length} file</summary>
                <ul>{notice.skipped.slice(0, 20).map(s => <li key={s}>{s}</li>)}</ul></details>}
            </div>
          )}
          {health && !health.engine && <div className="alert bad">Máy chủ chưa sẵn sàng, hãy thử lại sau ít phút.</div>}
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Bài đã kiểm tra</h2>
          <span className="head-actions">
            <span className="muted">{shown.length === jobs.length ? `${jobs.length} bài` : `${shown.length}/${jobs.length} bài`}
              {running ? ` · ${running} đang chạy` : ''}</span>
            {jobs.length > 0 && <>
              <a className="b2" href={api.exportUrl(show)} title="Tên bài, tác giả, số lỗi của từng bài (không có điểm)">
                Xuất Excel{show ? ` (${show})` : ''}</a>
              <a className="b2 ghost" href={api.exportUrl(show, 'csv')}>CSV</a>
              <button className="b2 danger" onClick={removeAll}>Xoá tất cả</button>
            </>}
          </span>
        </div>
        {jobs.length > 0 && (
          <div className="list-tools">
            <input type="search" placeholder="Tìm theo tên bài, tác giả, tên file…" value={q} onChange={e => setQ(e.target.value)} />
            <select value={show} onChange={e => setShow(e.target.value)} aria-label="Lọc theo lớp / đợt">
              <option value="">Tất cả lớp / đợt</option>
              {batches.map(b => <option key={b} value={b}>{b}</option>)}
            </select>
            <select value={sort} onChange={e => setSort(e.target.value as Sort)} aria-label="Sắp xếp">
              <option value="new">Mới nhất</option>
              <option value="errors">Nhiều lỗi nhất (sai mẫu trước)</option>
              <option value="title">Tên bài A → Z</option>
            </select>
          </div>
        )}
        {jobs.length === 0 ? <p className="muted pad">Chưa có bài nào. Tải file PDF hoặc .zip lên ở phía trên để bắt đầu.</p> : (
          <div className="table-wrap">
            <table className="jobs">
              <thead><tr><th>Bài báo</th><th>Lớp / đợt</th><th>Trạng thái</th>
                <th title="Số lỗi bắt buộc / nên sửa / gợi ý trình bày">Bắt buộc / Nên sửa / Gợi ý</th>
                <th>Tài liệu tham khảo</th><th>Trang</th><th>Lúc</th><th /></tr></thead>
              <tbody>
                {shown.map(j => {
                  const s = j.summary
                  const authors = s?.authors ?? []
                  return (
                    <tr key={j.id} onClick={() => { window.location.hash = `#/jobs/${j.id}/overview` }}>
                      <td className="fname"><b>{s?.title ?? j.file_name}</b>
                        {authors.length > 0 && <div className="authors">{authors.slice(0, 3).join(', ')}{authors.length > 3 ? ` và ${authors.length - 3} người khác` : ''}</div>}
                        <div className="muted small">{j.file_name}{j.overrides?._mode ? ' · kiểm tra nghiêm ngặt' : ''}</div></td>
                      <td className="small">{j.batch || <span className="muted">–</span>}</td>
                      <td>{s?.rejected ? <span className="chip st-failed" title={s.rejected.message}>Sai mẫu</span>
                        : <span className={`chip st-${j.status}`}>{({ queued: 'Chờ', running: 'Đang chạy', done: 'Xong', failed: 'Lỗi' })[j.status]}</span>}</td>
                      <td>{s?.rejected ? <span className="small bad-text">Bị từ chối</span> : s ? <span className="sev-counts">
                        <span className="sev error" title="Lỗi bắt buộc">{s.by_severity.error}</span>
                        <span className="sev warning" title="Lỗi nên sửa">{s.by_severity.warning}</span>
                        <span className="sev info" title="Gợi ý trình bày">{s.by_severity.info}</span></span> : '–'}</td>
                      <td><RefCell r={j.references} /></td>
                      <td>{s?.pages ?? '–'}</td>
                      <td className="muted small">{j.created_at.replace('T', ' ')}</td>
                      <td><button className="icon" title="Xoá bài này" onClick={e => { e.stopPropagation(); remove(j.id) }}>✕</button></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}

function RefCell({ r }: { r: Job['references'] }) {
  if (!r || r.status == null) return <span className="muted">–</span>
  if (r.status === 'skipped') return <span className="muted small">không kiểm tra</span>
  if (r.status === 'pending' || r.status === 'running') return <span className="muted small">đang tra cứu…</span>
  if (r.status === 'offline') return <span className="muted small">chưa tra được</span>
  const total = (r.VERIFIED ?? 0) + (r.PARTIAL ?? 0) + (r.MISMATCH ?? 0) + (r.NOT_FOUND ?? 0) + (r.PENDING ?? 0) + (r.ERROR ?? 0)
  const c = r.counts
  if (!c) return <span className="small"><b>{r.VERIFIED ?? 0}</b>/{total} xác minh</span>
  const notes = [c.problem ? `${c.problem} không đạt` : '', c.uncited ? `${c.uncited} không trích dẫn` : ''].filter(Boolean)
  return <span className="small"><b>{c.ok}</b>/{total} đạt{notes.length ? <span className="ref-bad">, {notes.join(', ')}</span> : null}</span>
}
