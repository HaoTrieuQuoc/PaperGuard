import { useState } from 'react'
import type { Health } from '../types'
import { useJobs } from '../hooks/useJobs'
import UploadPanel from '../components/home/UploadPanel'
import SubmissionLedger from '../components/home/SubmissionLedger'
import homeCss from '../styles/home.css?inline'   // mounted with the page only

export default function Home({ health }: { health: Health | null }) {
  const { jobs, batches, refresh } = useJobs()
  const [show, setShow] = useState('')            // batch filter, set to the batch just uploaded

  return (
    <div className="home-dashboard">
      <UploadPanel health={health} batches={batches} onUploaded={b => { if (b) setShow(b); refresh() }} />
      <SubmissionLedger jobs={jobs} batches={batches} show={show} setShow={setShow} refresh={refresh} />
      <style>{homeCss}</style>
    </div>
  )
}
