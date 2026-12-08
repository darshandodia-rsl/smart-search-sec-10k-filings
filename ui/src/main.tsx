/**
 * Entry point of the UI: mounts the React app into the `#root` element of index.html.
 *
 * StrictMode runs extra development-only checks (it renders components twice to
 * surface side effects); it has no effect in the production build.
 */
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
