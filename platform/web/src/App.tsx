import { useEffect, useState } from 'react'
import { api } from './api'
import type { Health } from './types'
import Home from './pages/Home'
import JobView from './pages/JobView'

// Tiny hash router: #/ (home), #/jobs/<id>/<tab>
function useRoute() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const on = () => setHash(window.location.hash)
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean)
  return parts
}

export default function App() {
  const route = useRoute()
  const [health, setHealth] = useState<Health | null>(null)
  const [healthErr, setHealthErr] = useState<string | null>(null)

  useEffect(() => {
    api.health().then(setHealth).catch(e => setHealthErr(String(e.message ?? e)))
  }, [])

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="#/">
          <span className="logo">PG</span>
          <span>PaperGuard</span>
        </a>
        <span className="tagline">Kiểm tra bài báo khoa học · Springer LNCS</span>
        <span className="spacer" />
        {healthErr && <span className="chip bad" title={healthErr}>Không kết nối được máy chủ</span>}
      </header>
      <main className="content">
        {route[0] === 'jobs' && route[1]
          ? <JobView id={route[1]} tab={route[2] ?? 'overview'} focus={route[3]} />
          : <Home health={health} />}
      </main>
    </div>
  )
}
