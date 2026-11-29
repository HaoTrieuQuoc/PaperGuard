import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import hao from '../../assets/signatures/hao.png'
import thu from '../../assets/signatures/thu.png'
import thong from '../../assets/signatures/thong.png'
import bao from '../../assets/signatures/bao.png'
import '../../styles/signature.css'

type Member = { name: string; github: string; src: string; ratio: number }

const MEMBERS: Member[] = [
  { name: 'Triệu Quốc Hào', github: 'HaoTrieuQuoc', src: hao, ratio: 285 / 136 },
  { name: 'Nguyễn Thị Minh Thư', github: 'MinhThuNT', src: thu, ratio: 316 / 128 },
  { name: 'Mai Nhất Thống', github: 'Thong-Mai', src: thong, ratio: 339 / 142 },
  { name: 'Nguyễn Lê Gia Bảo', github: 'gbaooo2407', src: bao, ratio: 266 / 130 },
]

const WRITE_MS = 1500
const HOLD_MS = 2800
const OUT_MS = 520

const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Team signatures written in turn in the top header; clicking the one on screen shows who it is. */
export default function TeamSignature() {
  const [index, setIndex] = useState(0)
  const [leaving, setLeaving] = useState(false)
  const [open, setOpen] = useState(false)
  const boxRef = useRef<HTMLDivElement>(null)
  const member = MEMBERS[index]

  useEffect(() => {
    if (open || prefersReducedMotion()) return
    let swap: number | undefined
    const out = window.setTimeout(() => {
      setLeaving(true)
      swap = window.setTimeout(() => {
        setLeaving(false)
        setIndex(i => (i + 1) % MEMBERS.length)
      }, OUT_MS)
    }, WRITE_MS + HOLD_MS)
    return () => {
      window.clearTimeout(out)
      if (swap !== undefined) window.clearTimeout(swap)
    }
  }, [index, open])

  const close = useCallback(() => setOpen(false), [])

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) close()
    }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') close() }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, close])

  const inkStyle = { '--sig-src': `url("${member.src}")`, '--sig-ratio': member.ratio } as CSSProperties

  return (
    <div className="team-sig" ref={boxRef}>
      <button
        type="button"
        className="team-sig-btn"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`Chữ ký của ${member.name}`}
        onClick={() => { setLeaving(false); setOpen(v => !v) }}
        style={inkStyle}
      >
        <span key={index} className={`team-sig-ink${leaving ? ' is-out' : ''}`} aria-hidden="true">
          <span className="team-sig-paint" />
          <span className="team-sig-glint" />
        </span>
      </button>

      {open && (
        <div className="team-sig-card" role="dialog" aria-label="Thành viên PaperGuard">
          <img
            className="team-sig-avatar"
            src={`https://github.com/${member.github}.png?size=88`}
            alt=""
            width={44}
            height={44}
          />
          <div>
            <div className="team-sig-kicker">Thành viên PaperGuard</div>
            <div className="team-sig-name">{member.name}</div>
            <a className="team-sig-link" href={`https://github.com/${member.github}`} target="_blank" rel="noopener noreferrer">
              github.com/{member.github}
            </a>
          </div>
        </div>
      )}
    </div>
  )
}
