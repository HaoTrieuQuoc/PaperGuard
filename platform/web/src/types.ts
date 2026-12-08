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
            error: string | null; notes?: string[]; calls?: Record<string, number> | null; elapsed_ms?: number | null }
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

export interface Rejected {
  code?: string
  stage?: string
  label?: string
  rule_id: string
  title: string
  message: string
}

export interface FormatReport {
  template: { template_id: string; name: string; version: string; description: string }
  rejected?: Rejected | null
  warnings?: (Rejected & { count: number })[]       // a precondition failed (scanned pages): results may be incomplete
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
  consistency?: { available: boolean; findings: number; incompatible: number; unusual: number; error?: string | null }
  memory?: {
    available: boolean; skipped?: boolean; matches: number; local_alerts?: number; top_similarity: number; max_lexical?: number
    top_semantic?: number; corpus_papers?: number; query_chunks?: number; schema?: string
    top_title?: string | null; top_batch?: string | null
    in_memory: boolean; error?: string | null
  }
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
  consistency_models?: string
  status: string
  engine: { backend: string; device?: string; device_name?: string; fp16?: boolean; url?: string } | null
  templates: string[]
}

// ---------------------------------------------------------------- Consistency (module 2)
/** Consistency (Model 2 FieldTagger + Model 3 FieldCompat), consistency.json schema pg-consistency-2.2 */
export type FieldName = 'MODEL' | 'DATASET' | 'METRIC' | 'OPTIMIZER' | 'STAGE' | 'HPARAM_NAME' | 'HPARAM_VALUE' | 'VALUE'
export type PairType = 'METRIC-VALUE' | 'HPARAM' | 'OPTIMIZER-HPARAM' | 'DATASET-METRIC'
export type CompatLabel = 'COMPATIBLE' | 'UNUSUAL' | 'INCOMPATIBLE' | 'UNKNOWN'
export interface FieldPair {
  id: string; type: PairType; label: CompatLabel; by: 'rule' | 'model' | 'paper'
  a: string; b: string; sentence: string; page: number; section: string
  message?: string; why?: string; fix?: string; groups?: string[]
  boxes: [number, [number, number, number, number]][]
}
export interface FieldFinding extends FieldPair {
  label: 'UNUSUAL' | 'INCOMPATIBLE'
  message: string
}
export interface FieldReport {
  schema: string; available: boolean; reason?: string | null
  card: Record<FieldName, string[] | 'NOT_MENTIONED'> | null
  n_sentences?: number; n_pairs?: number; labels?: Partial<Record<CompatLabel, number>>
  by_type?: Record<PairType, Partial<Record<CompatLabel, number>>>
  locations?: Partial<Record<FieldName, Record<string, [number, [number, number, number, number]][]>>>
  pairs?: FieldPair[]
  findings: FieldFinding[]; elapsed_ms?: number
}
export type ConsReport = FieldReport & { paper_id?: string; error?: string | null }

// ---------------------------------------------------------------- Paper Memory (module 4)
export type MemoryMatchKind = 'exact' | 'high_overlap' | 'paraphrase' | 'related'
export interface MemoryExplanation {
  mode?: 'llm' | 'evidence_fallback'; warning?: string
  summary: string; limitations: string; model: string; provider?: string; cache_key: string
  claims: { evidence_id: string; explanation: string; query_quote: string; match_quote: string }[]
}
export interface MemoryEvidence {
  evidence_id?: string
  explanation?: MemoryExplanation
  query_heading: string; query_page: number; query_bbox: [number, number, number, number] | null; query_snippet: string
  match_heading: string; match_page: number; match_snippet: string
  score: number; semantic: number; raw_cosine: number; lexical: number; kind: MemoryMatchKind
}
export interface MemoryMatch {
  paper_id: string; title: string; authors: string; year: number | null; field: string
  doi: string; source_url: string; source: string; batch: string; job_id: string | null
  similarity: number; similarity_pct: number; semantic_pct: number; lexical_pct: number
  max_lexical_pct?: number; local_overlap?: boolean; local_overlap_sections?: number
  matched_sections: number; total_sections: number; evidence: MemoryEvidence[]
  evidence_count?: number; explanation?: MemoryExplanation
  source_pdf_available?: boolean
}
export interface MemoryReport {
  schema: string; available: boolean; skipped?: boolean; error?: string | null; in_memory: boolean
  corpus?: { backend: string; search_mode?: string; papers: number; by_source: Record<string, number>; chunks: number }
  query_chunks?: number; threshold?: number; local_lexical_threshold?: number; top_k?: number
  matches: MemoryMatch[]; local_alerts?: MemoryMatch[]; related: MemoryMatch[]; elapsed_ms?: number
  semantic_threshold?: number; warnings?: string[]
  pipeline?: { embedding: string; verifier: string; verified_pairs: number; score_type: string }
  rag?: { enabled: boolean; model: string; provider?: string }
}

