import { useEffect, useState } from 'react'
import { loadSession, saveSession } from './api'
import Login from './pages/Login'
import NewRequest from './pages/NewRequest'
import RequestList from './pages/RequestList'
import RequestView from './pages/RequestView'
import Dashboard from './pages/Dashboard'
import Inventory from './pages/Inventory'
import Insights from './pages/Insights'
import Shops from './pages/Shops'

const PAGES = {
  customer: [['new', 'New request'], ['requests', 'My requests'], ['shops', 'Shops'], ['insights', 'Insights']],
  repairer: [['dashboard', 'Dashboard'], ['requests', 'Requests'], ['inventory', 'Inventory'], ['shops', 'Shops'], ['insights', 'Insights']],
}

function BrandMark() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
      </svg>
    </span>
  )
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
  const initial = (name || '?').trim().charAt(0)

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand"><BrandMark /><span>Repair<b>IQ</b></span></div>
          <nav aria-label="Primary navigation">
            {pages.map(([k, label]) => (
              <button key={k} className={page === k ? 'on' : ''} onClick={() => go(k)}>{label}</button>
            ))}
          </nav>
          <div className="who">
            <span className="user-pill">
              <span className="avatar" aria-hidden="true">{initial}</span>
              <span>{name}</span>
            </span>
            <button className="btn small ghost" onClick={() => { saveSession(null); setSession(null) }}>Log out</button>
          </div>
        </div>
      </header>
      <div className="shell">
        <main className="page-enter" key={`${page}-${nav.openId || 'list'}`}>
          {page === 'new' && <NewRequest onCreated={id => go('requests', id)} />}
          {page === 'requests' && (nav.openId
            ? <RequestView key={nav.openId} id={nav.openId} role={role} onBack={() => go('requests')} />
            : <RequestList role={role} onOpen={id => go('requests', id)} />)}
          {page === 'dashboard' && <Dashboard />}
          {page === 'inventory' && <Inventory />}
          {page === 'shops' && <Shops />}
          {page === 'insights' && <Insights role={role} />}
        </main>
        <p className="demo-note">The ten listed shops and their locations are real. Technicians, prices and all repair history are demo data made for this project, not records of these businesses.</p>
      </div>
    </>
  )
}
