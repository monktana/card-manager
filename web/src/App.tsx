import { useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation, useSearchParams } from 'react-router'
import { clock } from './domain/format'
import { CardPanel } from './pages/CardPanel'
import { CollectionPage } from './pages/CollectionPage'
import { DeckPage } from './pages/DeckPage'
import { DecksPage } from './pages/DecksPage'
import { JournalPage } from './pages/JournalPage'
import { LocationsPage } from './pages/LocationsPage'
import { LoginPage } from './pages/LoginPage'
import { MovesPage } from './pages/MovesPage'
import { useStore } from './store'
import { CloseIcon, DeckBoxIcon, LogIcon, RefreshIcon, ShelfIcon, StackIcon, SwapIcon } from './ui/icons'

export function App() {
  const { data, loggedOut, problem, loading, notice, say, reload } = useStore()
  const [params] = useSearchParams()
  const card = params.get('karte')
  if (loggedOut) return <LoginPage />
  if (!data) {
    return (
      <main className="start">
        <img src="/logo.svg" alt="" width="96" height="96" />
        {problem && !loading ? (
          <>
            <p className="error" role="alert">{problem}</p>
            <button className="button primary" onClick={reload}>Erneut versuchen</button>
          </>
        ) : (
          <p className="muted">Sammlung wird geladen …</p>
        )}
      </main>
    )
  }
  return (
    <div className={card ? 'shell with-panel' : 'shell'}>
      <Navigation />
      <main className="page">
        {problem && (
          <p className="banner" role="alert">
            {problem} Du siehst den zuletzt geladenen Stand.
            <button className="button text" onClick={reload}>Erneut versuchen</button>
          </p>
        )}
        <Routes>
          <Route path="/" element={<CollectionPage />} />
          <Route path="/decks" element={<DecksPage />} />
          <Route path="/decks/:name/:tab?" element={<DeckPage />} />
          <Route path="/umstecken" element={<MovesPage />} />
          <Route path="/lagerorte" element={<LocationsPage />} />
          <Route path="/protokoll" element={<JournalPage />} />
          <Route path="*" element={<p className="empty">Diese Seite gibt es nicht. <Link to="/">Zur Sammlung</Link></p>} />
        </Routes>
      </main>
      {card && <CardPanel key={card} name={card} />}
      <div className="notice-area" role="status">
        {notice && <p className="notice">{notice}<button type="button" className="icon-button" onClick={() => say(null)} aria-label="Meldung schließen"><CloseIcon /></button></p>}
      </div>
    </div>
  )
}

// Die letzte Ansicht der Sammlung, damit die Filter nach einem Ausflug zu den Decks noch da sind.
let lastCollection = ''

function Navigation() {
  const { data, loading, loadedAt, reload, leave } = useStore()
  const { pathname, search } = useLocation()
  const [failed, setFailed] = useState(false)
  if (pathname === '/') {
    const params = new URLSearchParams(search)
    params.delete('karte')
    lastCollection = params.toString()
  }
  const open = data?.moves.length ?? 0
  return (
    <nav className="nav" aria-label="Hauptnavigation">
      <Link className="brand" to="/"><img src="/logo.svg" alt="" width="32" height="32" /><span>Card Manager</span></Link>
      <NavLink to={{ pathname: '/', search: lastCollection }} end><StackIcon /><span>Sammlung</span></NavLink>
      <NavLink to="/decks"><DeckBoxIcon /><span>Decks</span></NavLink>
      <NavLink to="/umstecken">
        <SwapIcon /><span>Umstecken</span>{open > 0 && <span className="badge" aria-label={`${open} offen`}>{open}</span>}
      </NavLink>
      <NavLink to="/lagerorte"><ShelfIcon /><span>Lagerorte</span></NavLink>
      <NavLink to="/protokoll"><LogIcon /><span>Protokoll</span></NavLink>
      <div className="nav-foot">
        <button className="button text" onClick={reload} disabled={loading} title="Neu laden">
          <RefreshIcon />
          <span>{loading ? 'Lädt …' : `Stand ${loadedAt ? clock(loadedAt.toISOString()) : ''}`}</span>
        </button>
        <button className="button text leave" onClick={() => leave().catch(() => setFailed(true))}>
          {failed ? 'Abmelden fehlgeschlagen' : 'Abmelden'}
        </button>
      </div>
    </nav>
  )
}
