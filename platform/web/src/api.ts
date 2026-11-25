import type { ConsReport, Health, Job, JobResult, MemoryExplanation, MemoryReport, RefReport } from './types'

export interface UploadOptions { template: string; maxPages: number | null; anonymous: boolean; strict: boolean; batch: string }

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`
    try { msg = (await r.json()).detail ?? msg } catch { /* not json */ }
    throw new Error(msg)
  }
  return r.json() as Promise<T>
}

export const api = {
  health: () => fetch('/api/health').then(json<Health>),
  templates: () => fetch('/api/templates').then(json<{ id: string; name: string; description: string; page_limit: number | null }[]>),
  jobs: () => fetch('/api/jobs').then(json<Job[]>),
  job: (id: string) => fetch(`/api/jobs/${id}`).then(json<Job>),
  retry: (id: string) => fetch(`/api/jobs/${id}/retry`, { method: 'POST' }).then(json<Job>),
  result: (id: string) => fetch(`/api/jobs/${id}/result`).then(json<JobResult>),
  remove: (id: string) => fetch(`/api/jobs/${id}`, { method: 'DELETE' }).then(json<{ deleted: string }>),
  removeAll: () => fetch('/api/jobs', { method: 'DELETE' }).then(json<{ deleted: number; kept: string[] }>),
  /** One PDF, or many PDFs / zips of PDFs at once (each PDF becomes its own job). */
  upload: (files: File[], o: UploadOptions) => {
    const fd = new FormData()
    files.forEach(f => fd.append('files', f))
    fd.append('template', o.template)
    if (o.maxPages) fd.append('max_pages', String(o.maxPages))
    if (o.anonymous) fd.append('anonymous', 'true')
    if (o.strict) fd.append('strict', 'true')
    if (o.batch) fd.append('batch', o.batch)
    return fetch('/api/jobs/batch', { method: 'POST', body: fd }).then(json<{ jobs: Job[]; skipped: string[] }>)
  },
  batches: () => fetch('/api/batches').then(json<string[]>),
  exportUrl: (batch: string, format: 'xlsx' | 'csv' = 'xlsx') =>
    `/api/export?format=${format}${batch ? `&batch=${encodeURIComponent(batch)}` : ''}`,
  references: (id: string) => fetch(`/api/jobs/${id}/references`, { cache: 'no-store' }).then(json<RefReport>),
  reverify: (id: string) => fetch(`/api/jobs/${id}/references/verify`, { method: 'POST' }).then(json<{ queued: string }>),
  pageUrl: (id: string, page: number, scale = 1.6) => `/api/jobs/${id}/pages/${page}.png?scale=${scale}`,
  cropUrl: (id: string, page: number, b: number[], color: string) =>
    `/api/jobs/${id}/crop.png?page=${page}&x0=${b[0].toFixed(1)}&y0=${b[1].toFixed(1)}&x1=${b[2].toFixed(1)}&y1=${b[3].toFixed(1)}&color=${color}`,
  reportUrl: (id: string) => `/api/jobs/${id}/report`,
  pdfUrl: (id: string) => `/api/jobs/${id}/pdf`,
  consistency: (id: string) => fetch(`/api/jobs/${id}/consistency`, { cache: 'no-store' }).then(json<ConsReport>),
  rerunConsistency: (id: string) => fetch(`/api/jobs/${id}/consistency/rerun`, { method: 'POST' }).then(json<unknown>),
  memory: (id: string) => fetch(`/api/jobs/${id}/memory`, { cache: 'no-store' }).then(json<MemoryReport>),
  rerunMemory: (id: string) => fetch(`/api/jobs/${id}/memory/rerun`, { method: 'POST' }).then(json<MemoryReport>),
  saveMemory: (id: string) => fetch(`/api/jobs/${id}/memory/save`, { method: 'POST' }).then(json<{ saved: boolean }>),
  removeMemory: (id: string) => fetch(`/api/jobs/${id}/memory/save`, { method: 'DELETE' }).then(json<{ removed: boolean }>),
  explainMemory: (id: string, paperId: string, evidenceId: string) => fetch(`/api/jobs/${id}/memory/explain`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ paper_id: paperId, evidence_id: evidenceId }),
  }).then(json<MemoryExplanation>),
}
