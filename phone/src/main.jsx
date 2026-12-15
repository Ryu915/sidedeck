import { createRoot } from 'react-dom/client'
import App from './App'
import Preview from './Preview'
import Settings from './Settings'
import './style.css'

const pages = { '/settings': Settings, '/preview': Preview }
const Page = pages[location.pathname] ?? App
createRoot(document.getElementById('root')).render(<Page />)
