// Manuelle Suche, wie `ManualSearchScreen.kt` in der App: Karte, Druckversion, dann Anzahl und Lagerort.

import { useEffect, useRef, useState } from 'react'
import { loadPrintings } from '../api'
import { choiceIsProxies, choiceLabel, type PlaceChoice } from '../domain/places'
import { contains, words } from '../domain/search'
import type { Printing } from '../domain/types'
import { useBooking, useData } from '../store'
import { Dialog } from '../ui/Dialog'
import { Art, Switch } from '../ui/parts'
import { Stepper } from '../ui/Stepper'
import { PlaceField, RealCardHint } from './PlacePicker'
import { useCardSearch } from './useCardSearch'

const LAST_PLACE = 'letzter-lagerort'
/** Standardländer haben weit über tausend Drucke. */
const SHOWN = 150
type Chosen = { oracle_id: string; name: string }

const describe = (p: Printing) => `${p.set_name} · ${p.set_code.toUpperCase()} ${p.collector_number} · ${p.lang.toUpperCase()}`

/** `card`: gleich mit den Druckversionen dieser Karte beginnen. */
export function AddCardDialog({ card: first, onClose }: { card?: Chosen; onClose: () => void }) {
  const { locations } = useData()
  const [query, setQuery] = useState('')
  const [card, setCard] = useState<Chosen | null>(first ?? null)
  const [printing, setPrinting] = useState<Printing | null>(null)
  const [done, setDone] = useState<string | null>(null)
  // Der Lagerort bleibt für mehrere Karten hintereinander gewählt, auch beim nächsten Mal.
  const [place, setPlace] = useState<PlaceChoice | null>(() => {
    const last = locations.find((l) => String(l.id) === localStorage.getItem(LAST_PLACE))
    return last ? { place: last } : null
  })
  if (printing) {
    return (
      <CopiesStep
        printing={printing} place={place} onPlace={setPlace} onBack={() => setPrinting(null)}
        onAdded={(text, added) => {
          setPlace(added)
          if ('place' in added) localStorage.setItem(LAST_PLACE, String(added.place.id))
          setDone(text)
          setPrinting(null)
          setCard(null)
        }}
      />
    )
  }
  if (card) {
    return <PrintingStep card={card} onPick={setPrinting} onBack={() => setCard(null)} onClose={onClose} />
  }
  return <SearchStep query={query} onQuery={setQuery} done={done} onPick={setCard} onClose={onClose} />
}

function SearchStep({ query, onQuery, done, onPick, onClose }: {
  query: string
  onQuery: (text: string) => void
  done: string | null
  onPick: (card: Chosen) => void
  onClose: () => void
}) {
  const { cards, more, empty, error } = useCardSearch('karten', query)
  const input = useRef<HTMLInputElement>(null)
  // Nach dem Hinzufügen ist die letzte Suche markiert, Tippen beginnt die nächste.
  useEffect(() => input.current?.select(), [])
  return (
    <Dialog title="Karte hinzufügen" size="wide" error={error} onClose={onClose} onSubmit={() => cards.length === 1 && onPick(cards[0]!)}>
      {done && <p className="done" role="status">{done}</p>}
      <input ref={input} type="search" data-focus value={query} onChange={(e) => onQuery(e.target.value)} placeholder="Name, englisch oder deutsch" aria-label="Karte suchen" autoComplete="off" spellCheck={false} />
      {empty && <p className="muted">Keine Karte zu „{query.trim()}“ gefunden. Ganz neue Karten kennt der Server erst nach dem täglichen Abruf.</p>}
      <ul className="lines">
        {cards.map((card) => (
          <li key={card.oracle_id} className="linked">
            <Art url={card.bild} />
            <span className="grow">
              <span><button type="button" className="card-link" onClick={() => onPick(card)}>{card.name}</button></span>
              <small>{[card.name_de !== card.name && card.name_de, card.typ].filter(Boolean).join(' · ')}</small>
            </span>
          </li>
        ))}
      </ul>
      {more && <p className="muted small">Es gibt weitere Treffer. Gib mehr vom Namen ein.</p>}
    </Dialog>
  )
}

function PrintingStep({ card, onPick, onBack, onClose }: { card: Chosen; onPick: (printing: Printing) => void; onBack: () => void; onClose: () => void }) {
  const [printings, setPrintings] = useState<Printing[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    loadPrintings(card.oracle_id, controller.signal)
      .then(setPrintings)
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : String(reason))
      })
    return () => controller.abort()
  }, [card])
  const found = printings?.filter((p) => words(query).every((word) => contains([describe(p), p.printed_name ?? ''], word))) ?? []
  return (
    <Dialog
      title={card.name} size="wide" error={error} onClose={onClose} onSubmit={() => found.length === 1 && onPick(found[0]!)} cancel="Schließen"
      left={<button type="button" className="button" onClick={onBack}>Andere Karte</button>}
    >
      <p className="muted">Druckversion wählen{printings && `, ${printings.length.toLocaleString('de-DE')} zur Auswahl`}</p>
      <input type="search" data-focus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Set, Nummer oder Sprache, z. B. M11 de" aria-label="Druckversionen filtern" autoComplete="off" spellCheck={false} />
      {printings && found.length === 0 && <p className="muted">Keine passende Druckversion.</p>}
      <ul className="lines">
        {found.slice(0, SHOWN).map((p) => (
          <li key={p.scryfall_id} className="linked">
            <Art url={p.image_url} />
            <span className="grow">
              <span><button type="button" className="card-link" onClick={() => onPick(p)}>{p.printed_name ?? p.name}</button></span>
              <small>{p.set_name}</small>
            </span>
            <span className="muted">{p.set_code.toUpperCase()} {p.collector_number} · {p.lang.toUpperCase()}</span>
          </li>
        ))}
      </ul>
      {found.length > SHOWN && <p className="muted small">Gezeigt werden die ersten {SHOWN}. Gib Set oder Nummer ein.</p>}
    </Dialog>
  )
}

function CopiesStep({ printing, place, onPlace, onBack, onAdded }: {
  printing: Printing
  place: PlaceChoice | null
  onPlace: (place: PlaceChoice) => void
  onBack: () => void
  onAdded: (text: string, place: PlaceChoice) => void
}) {
  const { busy, error, run } = useBooking()
  const [count, setCount] = useState(1)
  const [foil, setFoil] = useState(false)
  // Im Lagerort „Proxies“ ist Proxy voreingestellt.
  const [proxy, setProxy] = useState(choiceIsProxies(place))
  const name = printing.printed_name ?? printing.name
  const add = () => run(async (send) => {
    const to = place!
    const lagerort = 'place' in to ? { art: to.place.art, name: to.place.name } : { art: 'bulk', ...to.neu }
    const { ergebnis, stand } = await send('/api/scan', { lagerort, karten: [{ druck: printing, foil, proxy, anzahl: count }], herkunft: 'manuell' })
    const booked = stand.lagerorte.find((l) => l.id === ergebnis.lagerort_id)
    onAdded(`${count} × ${name} hinzugefügt (${choiceLabel(to)}).`, booked ? { place: booked } : to)
  })
  return (
    <Dialog title="Karte hinzufügen" submit="Hinzufügen" cancel="Zurück" disabled={!place} busy={busy} error={error} onSubmit={add} onClose={onBack}>
      <div className="about"><Art url={printing.image_url} /><div><strong>{name}</strong>{name !== printing.name && <p>{printing.name}</p>}<p className="muted">{describe(printing)}</p></div></div>
      <Stepper label="Anzahl" value={count} onChange={setCount} />
      <Switch label="Foil" on={foil} onChange={setFoil} />
      <Switch label="Proxy" on={proxy} onChange={setProxy} />
      <PlaceField
        value={place}
        onChange={(next) => {
          if (choiceIsProxies(next) !== choiceIsProxies(place)) setProxy(choiceIsProxies(next))
          onPlace(next)
        }}
      />
      <RealCardHint target={place} proxy={proxy} />
    </Dialog>
  )
}
