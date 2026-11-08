import { useCallback, useEffect, useState } from 'react'
import type { Finding, FormatReport, RuleResult, Severity } from './types'

/** One issue = one failing rule with all its occurrences (instead of one card per occurrence). */
export interface Issue {
  key: string                 // rule id
  no: number                  // display number, shown on the page pins
  rule: RuleResult
  severity: Severity          // worst severity among its findings
  advisory: boolean           // style suggestion: shown separately, not scored
  findings: Finding[]
  pages: number[]
}

const RANK: Record<Severity, number> = { error: 0, warning: 1, info: 2 }

export function buildIssues(report: FormatReport): Issue[] {
  const byRule: Record<string, Finding[]> = {}
  report.findings.forEach(f => { (byRule[f.rule_id] ??= []).push(f) })
  const issues = report.rules.filter(r => byRule[r.rule_id]).map(r => {
    const fs = byRule[r.rule_id]
    const severity = fs.reduce<Severity>((s, f) => (RANK[f.severity] < RANK[s] ? f.severity : s), 'info')
    const pages = [...new Set(fs.flatMap(f => f.evidence.map(e => e.page)).filter(Boolean))].sort((a, b) => a - b)
    return { key: r.rule_id, no: 0, rule: r, severity, advisory: r.tier === 'advisory', findings: fs, pages }
  })
  issues.sort((a, b) => Number(a.advisory) - Number(b.advisory) || RANK[a.severity] - RANK[b.severity] ||
    b.findings.length - a.findings.length)
  issues.forEach((it, i) => { it.no = i + 1 })
  return issues
}

/** Where on the page, in words: "trang 11 · nửa dưới". */
export function where(page: number, bbox: number[] | null, height?: number) {
  if (!bbox || !height) return `Trang ${page}`
  const c = (bbox[1] + bbox[3]) / 2 / height
  const part = c < 0.33 ? 'phần trên' : c < 0.66 ? 'giữa trang' : 'phần dưới'
  return `Trang ${page} · ${part}`
}

export type ReviewState = 'fixed' | 'ignored'

/** Per-viewer review marks (fixed / ignored as false positive), kept in this browser only. */
export function useReview(jobId: string) {
  const key = `pg-review-${jobId}`
  const [marks, setMarks] = useState<Record<string, ReviewState>>({})
  useEffect(() => {
    try { setMarks(JSON.parse(localStorage.getItem(key) || '{}')) } catch { setMarks({}) }
  }, [key])
  const set = useCallback((id: string, v: ReviewState | null) => {
    setMarks(prev => {
      const next = { ...prev }
      if (v) next[id] = v; else delete next[id]
      try { localStorage.setItem(key, JSON.stringify(next)) } catch { /* storage off: keep in memory */ }
      return next
    })
  }, [key])
  return { marks, set }
}

export const SEV_HEX: Record<Severity, string> = { error: 'dc2626', warning: 'd97706', info: '2563eb' }
