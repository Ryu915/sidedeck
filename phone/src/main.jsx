import { createRoot } from 'react-dom/client'
import App from './App'
import Settings from './Settings'
import './style.css'

const isSettings = location.pathname === '/settings'
createRoot(document.getElementById('root')).render(isSettings ? <Settings /> : <App />)
