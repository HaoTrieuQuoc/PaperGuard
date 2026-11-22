import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/tokens.css'
import './styles/app.css'
import './styles/review.css'
import './styles/refs.css'
import App from './App.tsx'

// Suppress any third-party browser extension injected scroll buttons or floating widgets
const cleanForeignElements = () => {
  document.querySelectorAll('body > *:not(#root):not(script):not(style)').forEach(el => {
    try {
      el.remove()
    } catch {
      ;(el as HTMLElement).style.display = 'none'
    }
  })
}
cleanForeignElements()
const observer = new MutationObserver(cleanForeignElements)
observer.observe(document.body, { childList: true })

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
