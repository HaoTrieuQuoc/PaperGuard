export type Severity = 'error' | 'warning' | 'info'

export type RefStatus = 'VERIFIED' | 'PARTIAL' | 'MISMATCH' | 'NOT_FOUND' | 'PENDING' | 'ERROR'

export interface RefRecord {
  source: string; title: string | null; authors: string[]; year: number | null; venue: string | null
  doi: string | null; url: string | null; type?: string | null; title_similarity?: number
}

export interface RefEntry {
  number: number
  text: string
  page: number
  bbox: [number, number, number, number]
  parsed: { authors: string[]; title: string | null; venue: string | null; year: number | null; pages: string | null
            doi: string | null; arxiv: string | null; url: string | null; style: string; confidence: number }
  status: RefStatus
  confidence: number | null
  match: RefRecord | null
  diffs: { field: string; yours: string | number | null; found: string | number | null }[]
  flags: { kind: string; level: Severity; message: string; link?: string }[]
  cited_at: { page: number; bbox: [number, number, number, number]; label: string }[]
  error?: string
}

export interface RefReport {
  style: 'numeric' | 'author-year'
  entries: RefEntry[]
  citations: { total: number; uncited: number[]
               unresolved: { label: string; page: number; bbox: [number, number, number, number]; text: string; missing: (number | string)[] }[] }
  quality: { n_entries: number; duplicates: number[][]; paper_year: number; recent_share: number | null; recent_window: number
             self_citations: number[]; own_authors: string[] }
  online: { status: 'pending' | 'running' | 'done' | 'offline' | 'skipped'; done: number; total: number
            error: string | null; notes?: string[]; calls?: Record<string, number> | null }
  summary: { by_status: Record<RefStatus, number>; flags: Record<string, number>; attention?: number
             counts?: RefCounts }
}
/** One bucket per entry (they add up to the number of entries); uncited is counted apart. */
export interface RefCounts { ok: number; problem: number; web: number; pending: number; uncited: number }
export type RuleStatus = 'pass' | 'fail' | 'not_applicable' | 'disabled' | 'error'

export interface Evidence {
  page: number
  bbox: [number, number, number, number] | null
  text: string | null
  block: string | null
}

export interface Finding {
  finding_id: string
  rule_id: string
  rule_title: string
  category: string
  severity: Severity
  message: string
  expected: string | null
  actual: string | null
  confidence: number
  suggestion: string | null
  evidence: Evidence[]
  tier?: 'core' | 'advisory'
}

export interface RuleResult {
  rule_id: string
  tier?: 'core' | 'advisory'
  category: string
  title: string
  description: string
  reference: string
  severity: Severity
  status: RuleStatus
  measured: string | null
  reason: string | null
  finding_ids: string[]
  guide: { issue?: string; why?: string; fix?: string[]; latex?: string; word?: string } | null
  owner?: string            // checked by another module (e.g. "References"), so not by Format
}

export interface Rejected { rule_id: string; title: string; message: string }

export interface FormatReport {
  template: { template_id: string; name: string; version: string; description: string }
  rejected?: Rejected | null
  summary: {
    rules: number; pass: number; fail: number; not_applicable: number; disabled: number; error: number
    findings: number; by_severity: Record<Severity, number>
    core?: { rules: number; applicable: number; pass: number; fail: number }
  }
  categories: Record<string, { name: string; rules: number; pass: number; fail: number; not_applicable: number; findings: number }>
  rules: RuleResult[]
  findings: Finding[]
  elapsed_ms: number
}

export interface Block {
  id: string; page: number; bbox: [number, number, number, number]; label: string; confidence: number
  text: string; n_words: number; font_size: number; bold: number; italic: number
}

export interface Section {
  id: string; page: number; bbox: number[]; text: string; number: string | null; level: number
  title: string; canonical: string | null; numbered: boolean; font_size: number
}

export interface Paper {
  file_name: string
  n_pages: number
  metadata: Record<string, string>
  fonts: { name: string; type: string; embedded: boolean; pages: number[] }[]
  pages: { page: number; width: number; height: number; n_words: number; label_counts: Record<string, number> }[]
  blocks: Block[]
  body: Record<string, unknown> & { font_size?: number; text_width?: number; main_family?: string }
  front: {
    title: { text: string; font_size: number } | null
    authors: { text: string } | null
    abstract: { text: string; n_words: number; page: number } | null
    keywords: { items: string[] } | null
  }
  sections: Section[]
  captions: { id: string; kind: string; number: number | string; page: number; text: string; bbox: number[] }[]
  objects: { id: string; page: number; kind: string; bbox: number[]; caption: string | null }[]
  equations: { number: number; page: number }[]
  references: { entries: { number: number | null; text: string; page: number }[]; style: string | null }
}

export interface Timings {
  parse_ms: number; layout_ms: number; structure_ms: number; format_ms: number; total_ms: number
  pages: number; ms_per_page: number
  layout_detail?: { prepare_ms: number; model_ms: number; post_ms: number; chunks: number }
}

export interface Job {
  id: string
  file_name: string
  size_bytes: number
  template: string
  overrides: Record<string, Record<string, unknown>>
  references?: { status: string | null; attention?: number | null; counts?: RefCounts; unresolved?: number }
    & Partial<Record<RefStatus, number>>
  consistency?: { source: string | null; contradiction: number; needs_review: number; supported: number; error?: string | null }
  batch?: string
  status: 'queued' | 'running' | 'done' | 'failed'
  stage: string | null
  stages: string[]
  created_at: string
  started_at: string | null
  finished_at: string | null
  error: string | null
  timings: Timings | null
  summary: { findings: number; by_severity: Record<Severity, number>; pages: number; title: string | null
             authors?: string[]; rejected?: Rejected | null; passed?: number
             core?: { rules: number; applicable: number; pass: number; fail: number } } | null
  queue_position?: number
}

export interface JobResult {
  paper: Paper
  format: FormatReport
  timings: Timings
  job: { id: string; file_name: string; template: string; created_at: string }
  engine: Record<string, unknown>
}

export interface Health {
  status: string
  engine: { backend: string; device?: string; device_name?: string; fp16?: boolean; url?: string } | null
  templates: string[]
}

// ---------------------------------------------------------------- Consistency (module 2)
export interface ConsHighlight { page: number; bbox_pdf: [number, number, number, number] | null; role: string; text: string | null; source: string }
export interface ConsClaim {
  claim_id: string; source: string; value_text: string; display: string; cluster: number; is_outlier: boolean
  page: number; bbox_pdf: [number, number, number, number] | null; section_kind: string; record_kind: 'text' | 'table' | 'computed'
  location_label: string; metric: string | null; model: string | null; dataset: string | null; caveats: string[]
  evidence: string; evidence_span: [number, number] | null; highlights: ConsHighlight[]; confidence: number | null
  table?: { table_id: string; row: number; col: number } | null
  cell_fact?: { cell_id: string; table_id: string; row: number; col: number; ref: string } | null
}
export interface ConsFinding {
  finding_id: string; rule_id: string; verdict: 'contradiction' | 'needs_review'; severity: 'high' | 'medium' | 'low'
  confidence: number; tier: 'A' | 'B'; fingerprint: string; title: string; message: string
  values: { cluster: number; display: string; n_claims: number }[]; difference: { label: string }
  claims: ConsClaim[]; reasons: string[]; page: number
}
export interface ConsReport {
  source: 'rules' | 'facttagger' | 'facttagger+rules'; error?: string; warnings: string[]
  facttagger?: { status: 'queued' | 'running' | 'done' | 'failed'; ms?: number }
  summary: { n_claims_checked: number; n_table_cells: number; n_supported: number; n_contradiction: number
             n_needs_review: number; unresolved: Record<string, number>; skipped: Record<string, number> } | null
  findings: ConsFinding[]
  supported: { text: ConsClaim; cell: ConsClaim; value: string; metric: string; model: string }[]
  tables: { table_id: string; label: string; page: number; caption: string; rows: number; cols: number; cells_used: number
            notes: string[]; grid?: ConsGrid }[]
}
export type Verdict = 'true_issue' | 'false_alarm' | 'unsure'

export interface ConsGridCell { text: string; value: number | null; used: boolean }
export interface ConsGrid {
  columns: { col: number; header: string[]; role: string | null; metric: string | null; dataset: string | null }[]
  rows: { row: number; label: string; groups: string[]; role: string | null; model: string | null; variant: string | null
          condition: string | null; cells: (ConsGridCell | null)[] }[]
}
