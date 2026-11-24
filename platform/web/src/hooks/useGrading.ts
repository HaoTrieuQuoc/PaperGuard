import { useCallback, useEffect, useState } from 'react'

export type ModuleKey = 'format' | 'references' | 'consistency' | 'memory'

export interface JobGrading {
  graded: boolean
  modules: Partial<Record<ModuleKey, boolean>>
  updatedAt?: string
}

const STORAGE_KEY = 'pg-grading-v1'
const SYNC_EVENT = 'pg-grading-change'

function readAll(): Record<string, JobGrading> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {}
  }
}

function writeAll(map: Record<string, JobGrading>) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(map))
    window.dispatchEvent(new Event(SYNC_EVENT))
  } catch {
    // ignore storage quota / privacy mode
  }
}

export function countDoneModules(g?: JobGrading): number {
  if (!g?.modules) return 0
  return (['format', 'references', 'consistency', 'memory'] as ModuleKey[]).filter(k => g.modules[k]).length
}

/** Reactive map of all jobs' grading states (used by SubmissionLedger). */
export function useGradingMap(): Record<string, JobGrading> {
  const [map, setMap] = useState<Record<string, JobGrading>>(readAll)

  useEffect(() => {
    const sync = () => setMap(readAll())
    window.addEventListener(SYNC_EVENT, sync)
    window.addEventListener('storage', sync)
    return () => {
      window.removeEventListener(SYNC_EVENT, sync)
      window.removeEventListener('storage', sync)
    }
  }, [])

  return map
}

/** Reactive grading controller for one job (used by JobView). */
export function useJobGrading(jobId: string) {
  const map = useGradingMap()
  const state: JobGrading = map[jobId] ?? { graded: false, modules: {} }

  const setGraded = useCallback((graded: boolean) => {
    const all = readAll()
    const cur = all[jobId] ?? { graded: false, modules: {} }
    all[jobId] = { ...cur, graded, updatedAt: new Date().toISOString() }
    writeAll(all)
  }, [jobId])

  const setModuleDone = useCallback((mod: ModuleKey, done = true) => {
    const all = readAll()
    const cur = all[jobId] ?? { graded: false, modules: {} }
    all[jobId] = {
      ...cur,
      modules: { ...cur.modules, [mod]: done },
      updatedAt: new Date().toISOString(),
    }
    writeAll(all)
  }, [jobId])

  return { state, setGraded, setModuleDone }
}
