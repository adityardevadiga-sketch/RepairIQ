import { useEffect, useState } from 'react'
import { loadSession, saveSession } from './api'
import Login from './pages/Login'
import NewRequest from './pages/NewRequest'
import RequestList from './pages/RequestList'
import RequestView from './pages/RequestView'
import Dashboard from './pages/Dashboard'
import Inventory from './pages/Inventory'
import Insights from './pages/Insights'

const PAGES = {
  customer: [['new', 'New request'], ['requests', 'My requests'], ['insights', 'Insights']],
  repairer: [['dashboard', 'Dashboard'], ['requests', 'Requests'], ['inventory', 'Inventory'], ['insights', 'Insights']],
}

export default function App() {
  const [session, setSession] = useState(loadSession())
  const [nav, setNav] = useState({ page: null, openId: null })

  useEffect(() => {
    const out = () => { saveSession(null); setSession(null) }       // the API said our token expired
    window.addEventListener('repairiq-logout', out)
    return () => window.removeEventListener('repairiq-logout', out)
  }, [])

  if (!session) {
    return <Login onLogin={s => { saveSession(s); setSession(s); setNav({ page: null, openId: null }) }} />
  }
  const { role, name } = session.user
  const pages = PAGES[role]
  const page = nav.page || pages[0][0]
  const go = (p, openId = null) => setNav({ page: p, openId })

  return (
    <div className="shell">
      <header>
        <div className="brand">RepairIQ</div>
        <nav>{pages.map(([k, label]) => <button key={k} className={page === k ? 'on' : ''} onClick={() => go(k)}>{label}</button>)}</nav>
        <div className="who">
          <span>{name} · {role}</span>
          <button className="btn small ghost" onClick={() => { saveSession(null); setSession(null) }}>Log out</button>
        </div>
      </header>
      <main>
        {page === 'new' && <NewRequest onCreated={id => go('requests', id)} />}
        {page === 'requests' && (nav.openId
          ? <RequestView key={nav.openId} id={nav.openId} role={role} onBack={() => go('requests')} />
          : <RequestList role={role} onOpen={id => go('requests', id)} />)}
        {page === 'dashboard' && <Dashboard />}
        {page === 'inventory' && <Inventory />}
        {page === 'insights' && <Insights role={role} />}
      </main>
    </div>
  )
}
