import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/inter'
import '@fontsource-variable/noto-sans-kannada'
import '@fontsource-variable/noto-sans-devanagari'
import '@fontsource-variable/noto-sans-telugu'
import '@fontsource-variable/noto-sans-tamil'
import '@fontsource-variable/noto-sans-malayalam'
import 'leaflet/dist/leaflet.css'
import './i18n'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
