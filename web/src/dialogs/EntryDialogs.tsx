// Einträge bearbeiten, verschieben und löschen, einzeln und für eine Auswahl.

import { useState } from 'react'
import { loadPrintings, loadTranslations, ServerError } from '../api'
import { quantityOf, type Item } from '../domain/collection'
import { cardCount, entryCount, placeLabel } from '../domain/format'
import { choiceLabel, type PlaceChoice } from '../domain/places'
import { stage, type Change } from '../domain/staging'
import type { Printing } from '../domain/types'
import { useStaging } from '../staging'
import { useBooking, useData, useStore } from '../store'
import { Dialog } from '../ui/Dialog'
import { Art, Segments, Switch, Tag } from '../ui/parts'
import { Stepper } from '../ui/Stepper'
import { PlaceField, RealCardHint, resolvePlace } from './PlacePicker'

/** So viele Einträge nimmt der Server in einer Anfrage an. */
const MAX_ENTRIES = 2_000
const TOO_MANY = `Höchstens ${MAX_ENTRIES.toLocaleString('de-DE')} Einträge auf einmal. Wähle weniger aus.`

const currentPlace = (item: Item): PlaceChoice | null => (item.location ? { place: item.location } : null)

export const About = ({ item: { entry } }: { item: Item }) => (
  <div className="about">
    <Art url={entry.image_url} />
    <div>
      <strong>{entry.printed_name ?? entry.name}</strong>
      {entry.printed_name && entry.printed_name !== entry.name && <p>{entry.name}</p>}
      <p className="muted">{entry.set_name} · {entry.set_code.toUpperCase()} {entry.collector_number} · {entry.lang.toUpperCase()}</p>
    </div>
  </div>
)

export function EditEntryDialog({ item, onClose }: { item: Item; onClose: () => void }) {
  const { entry } = item
  const { locations } = useData()
  const { say } = useStore()
  const { put } = useStaging()
  const { busy, error, run } = useBooking()
  const [count, setCount] = useState(entry.anzahl)
  const [foil, setFoil] = useState(entry.foil)
  const [proxy, setProxy] = useState(entry.proxy)
  const [lang, setLang] = useState(entry.lang.toUpperCase())
  const [target, setTarget] = useState(currentPlace(item))
  const [step, setStep] = useState<'move' | 'delete' | null>(null)
  const moved = target !== null && !('place' in target && target.place.id === entry.lagerort_id)
  const otherLanguage = lang !== entry.lang.toUpperCase()
  const changed = moved || otherLanguage || count !== entry.anzahl || foil !== entry.foil || proxy !== entry.proxy
  // Andere Sprachen (z. B. JA) bleiben wählbar, wenn der Eintrag sie schon hat.
  const languages = [...new Set(['EN', 'DE', entry.lang.toUpperCase()])].filter(Boolean)

  const save = () => run(async (send) => {
    let druck: Printing | undefined
    if (otherLanguage) {
      druck = (await loadPrintings(entry.oracle_id)).find(
        (p) => p.set_code === entry.set_code && p.collector_number === entry.collector_number && p.lang === lang.toLowerCase(),
      )
      if (!druck) throw new ServerError(`${entry.set_code.toUpperCase()} ${entry.collector_number} gibt es bei Scryfall nicht auf ${lang}.`)
    }
    const lagerort_id = await resolvePlace(target!, locations, send)
    await send('/api/eintrag/aendern', { id: entry.id, anzahl: count, foil, proxy, lagerort_id, ...(druck && { druck }) })
    say(`${entry.printed_name ?? entry.name} gespeichert.`)
    onClose()
  })

  const note = () => run(async (send) => {
    const change: Change = { anzahl: count, foil, proxy, nach: { lagerort_id: await resolvePlace(target!, locations, send) } }
    if (otherLanguage) {
      const scryfall_id = (await loadTranslations([entry.scryfall_id], lang.toLowerCase()))[entry.scryfall_id]
      change.sprache = { lang: lang.toLowerCase(), ...(scryfall_id && { scryfall_id }) }
    }
    put([[entry.id, stage(entry, change)]])
    onClose()
  })

  if (step === 'move') return <MovePartDialog item={item} onBack={() => setStep(null)} onClose={onClose} />
  if (step === 'delete') return <DeleteDialog items={[item]} onClose={() => setStep(null)} onDone={onClose} />
  return (
    <Dialog
      title="Eintrag bearbeiten" submit="Speichern" disabled={!changed || !target} busy={busy} error={error} onSubmit={save} onClose={onClose}
      left={<button type="button" className="button text delete" disabled={busy} onClick={() => setStep('delete')}>Löschen …</button>}
      also={<button type="button" className="button" disabled={!changed || !target || busy} onClick={note} title="Später zusammen mit anderen Änderungen buchen">Vormerken</button>}
    >
      <About item={item} />
      <Stepper label="Anzahl" value={count} onChange={setCount} />
      <Switch label="Foil" on={foil} onChange={setFoil} />
      <Switch label="Proxy" on={proxy} onChange={setProxy} />
      <div className="field-row"><span>Sprache</span><Segments label="Sprache" options={languages} value={lang} onChange={setLang} /></div>
      <PlaceField value={target} onChange={setTarget} />
      {moved && <RealCardHint target={target} proxy={proxy} />}
      {entry.anzahl > 1 && <p><button type="button" className="button" onClick={() => setStep('move')}>Einen Teil verschieben …</button></p>}
    </Dialog>
  )
}

/** Verschiebt einen Teil der Exemplare, z. B. 1 von 3 aus der Box ins Deck. Foil und Proxy bleiben. */
function MovePartDialog({ item, onBack, onClose }: { item: Item; onBack: () => void; onClose: () => void }) {
  const { entry } = item
  const { locations } = useData()
  const { say } = useStore()
  const { put } = useStaging()
  const { busy, error, run } = useBooking()
  const [count, setCount] = useState(1)
  const [target, setTarget] = useState<PlaceChoice | null>(null)
  const move = () => run(async (send) => {
    const lagerort_id = await resolvePlace(target!, locations, send)
    await send('/api/verschieben', { eintraege: [{ id: entry.id, anzahl: count }], lagerort_id })
    say(`${count} × ${entry.printed_name ?? entry.name} nach „${choiceLabel(target!)}“ verschoben.`)
    onClose()
  })
  const note = () => run(async (send) => {
    put([[entry.id, stage(entry, { nach: { lagerort_id: await resolvePlace(target!, locations, send), teil: count } })]])
    onClose()
  })
  return (
    <Dialog
      title="Exemplare verschieben" submit="Verschieben" cancel="Zurück" disabled={!target} busy={busy} error={error} onSubmit={move} onClose={onBack}
      also={<button type="button" className="button" disabled={!target || busy} onClick={note}>Vormerken</button>}
    >
      <About item={item} />
      <p className="muted">Von: {item.location ? placeLabel(item.location) : '–'}<Tag foil={entry.foil} proxy={entry.proxy} /></p>
      <Stepper label="Anzahl" value={count} onChange={setCount} max={entry.anzahl} />
      <PlaceField label="Nach" value={target} onChange={setTarget} without={entry.lagerort_id} />
      <RealCardHint target={target} proxy={entry.proxy} />
    </Dialog>
  )
}

/** Verschiebt alle Exemplare der Auswahl. */
export function MoveSelectedDialog({ items, onClose, onDone }: { items: Item[]; onClose: () => void; onDone: () => void }) {
  const { locations } = useData()
  const { say } = useStore()
  const { busy, error, run } = useBooking()
  const [target, setTarget] = useState<PlaceChoice | null>(null)
  const parts = target && 'place' in target ? items.filter((i) => i.entry.lagerort_id !== target.place.id) : items
  const move = () => run(async (send) => {
    if (parts.length > MAX_ENTRIES) throw new ServerError(TOO_MANY)
    const lagerort_id = await resolvePlace(target!, locations, send)
    await send('/api/verschieben', { eintraege: parts.map(({ entry }) => ({ id: entry.id, anzahl: entry.anzahl })), lagerort_id })
    say(`${cardCount(quantityOf(parts))} nach „${choiceLabel(target!)}“ verschoben.`)
    onDone()
  })
  return (
    <Dialog title="Auswahl verschieben" submit="Verschieben" disabled={!target || parts.length === 0} busy={busy} error={error} onSubmit={move} onClose={onClose}>
      <p>{entryCount(items.length)} mit {cardCount(quantityOf(items))}, alle Exemplare.</p>
      <PlaceField label="Nach" value={target} onChange={setTarget} />
      {parts.length < items.length && <p className="muted small">{parts.length === 0 ? 'Alles liegt schon dort.' : `${entryCount(items.length - parts.length)} davon liegen schon dort.`}</p>}
      <RealCardHint target={target} proxy={parts.every((i) => i.entry.proxy)} />
      <DeckNote items={parts} />
    </Dialog>
  )
}

/** Löscht ganze Einträge, immer nach Rückfrage. */
export function DeleteDialog({ items, onClose, onDone }: { items: Item[]; onClose: () => void; onDone: () => void }) {
  const { say } = useStore()
  const { busy, error, run } = useBooking()
  const remove = () => run(async (send) => {
    if (items.length > MAX_ENTRIES) throw new ServerError(TOO_MANY)
    await send('/api/loeschen', { ids: items.map((i) => i.entry.id) })
    say(`${entryCount(items.length)} (${cardCount(quantityOf(items))}) gelöscht.`)
    onDone()
  })
  return (
    <Dialog title={items.length === 1 ? 'Eintrag löschen?' : 'Auswahl löschen?'} submit="Löschen" danger busy={busy} error={error} onSubmit={remove} onClose={onClose}>
      {items.length === 1 && <About item={items[0]!} />}
      <p>{entryCount(items.length)} mit {cardCount(quantityOf(items))} {items.length === 1 ? 'wird' : 'werden'} aus der Sammlung gelöscht. Das lässt sich nicht rückgängig machen.</p>
      <DeckNote items={items} />
    </Dialog>
  )
}

/** Welche Decklisten sich mitändern, weil Karten aus dem Deck genommen werden. */
function DeckNote({ items }: { items: Item[] }) {
  const decks = [...new Set(items.flatMap(({ location }) => (location?.art === 'deck' ? [placeLabel(location).slice('Deck: '.length)] : [])))]
  if (decks.length === 0) return null
  return <p className="warning small">Es sind Karten aus {decks.length === 1 ? 'einem gebauten Deck' : 'gebauten Decks'} dabei ({decks.join(', ')}). Die Deckliste ändert sich mit.</p>
}
