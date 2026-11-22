import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Job } from '../types'

/** Job list and batch labels, refreshed every 3 s (jobs move through the queue on the server). */
export function useJobs() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [batches, setBatches] = useState<string[]>([])

  const refresh = () => {
    api.jobs().then(setJobs).catch(() => {})
    api.batches().then(setBatches).catch(() => {})
  }

  useEffect(() => {
    refresh()
    const t = setInterval(refresh, 3000)
    return () => clearInterval(t)
  }, [])

  return { jobs, batches, refresh }
}
