// Lagerort wählen, wie `LocationPicker.kt` in der App: Kacheln mit Suche, erst Bulk, dann Decks.

import { useState, type ReactNode } from 'react'
import type { BookingAnswer } from '../api'
import { cardCount, placeName } from '../domain/format'
import { choiceIsProxies, choiceLabel, cleanName, findPlace, searchPlaces, type Container, type PlaceChoice } from '../domain/places'
import type { Location } from '../domain/types'
import { useData } from '../store'
import { Dialog } from '../ui/Dialog'
import { PlusIcon } from '../ui/icons'
import { PlaceImage } from '../ui/parts'
import { NewDeckDialog } from './NewDeckDialog'

/** Die gewählte ID. Ein neuer Bulk wird dafür jetzt angelegt. */
export async function resolvePlace(
  choice: PlaceChoice, places: Location[], send: (path: string, body: object) => Promise<BookingAnswer>,
): Promise<number> {
  if ('place' in choice) return choice.place.id
  const known = findPlace(places, 'bulk', choice.neu.name)
  if (known) return known.id
  return (await send('/api/lagerort/anlegen', { art: 'bulk', ...choice.neu })).ergebnis.lagerort_id!
}

export function PlaceField({ label = 'Lagerort', value, onChange, without, empty = 'Lagerort wählen …' }: {
  label?: string
  value: PlaceChoice | null
  onChange: (choice: PlaceChoice) => void
  /** Dieser Lagerort steht nicht zur Wahl. */
  without?: number
  /** Beschriftung, solange nichts gewählt ist. */
  empty?: string
}) {
  const [picking, setPicking] = useState(false)
  return (
    <div className="field">
      <span>{label}</span>
      <button type="button" className="place-field" onClick={() => setPicking(true)} aria-label={`${label}: ${value ? choiceLabel(value) : 'wählen'}`}>
        {value && <ChoiceImage choice={value} />}
        <span className="grow"><span>{value ? choiceLabel(value) : empty}</span></span>
        {value && <span className="muted">ändern</span>}
      </button>
      {picking && (
        <PlacePicker
          current={value} without={without} onClose={() => setPicking(false)}
          onPick={(choice) => {
            setPicking(false)
            onChange(choice)
          }}
        />
      )}
    </div>
  )
}

const ChoiceImage = ({ choice }: { choice: PlaceChoice }) => (
  <PlaceImage place={'place' in choice ? choice.place : { id: 0, art: 'bulk', ...choice.neu }} />
)

/** Warnt, wenn eine echte Karte in den Lagerort „Proxies“ soll. Sie wird dabei nicht zum Proxy. */
export const RealCardHint = ({ target, proxy }: { target: PlaceChoice | null; proxy: boolean }) =>
  choiceIsProxies(target) && !proxy ? (
    <p className="warning small">
      Achtung: Das ist eine echte Karte, kein Proxy. Sie landet im Lagerort Proxies, bleibt aber als echt markiert.
      Ist es ein Proxy, schalte „Proxy“ ein.
    </p>
  ) : null

function PlacePicker({ current, without, onPick, onClose }: {
  current: PlaceChoice | null
  without: number | undefined
  onPick: (choice: PlaceChoice) => void
  onClose: () => void
}) {
  const { locations, items } = useData()
  const [query, setQuery] = useState('')
  const [creating, setCreating] = useState<'bulk' | 'deck' | null>(null)
  const counts = new Map<number, number>()
  for (const { entry } of items) counts.set(entry.lagerort_id, (counts.get(entry.lagerort_id) ?? 0) + entry.anzahl)
  const offered = locations.filter((l) => l.id !== without)
  const [bulk, decks] = [searchPlaces(offered, 'bulk', query), searchPlaces(offered, 'deck', query)]
  const only = query.trim() && bulk.length + decks.length === 1 ? (bulk[0] ?? decks[0]) : undefined

  const tiles = (places: Location[]) => places.map((place) => (
    <Tile
      key={place.id} title={placeName(place)} note={cardCount(counts.get(place.id) ?? 0)}
      image={<PlaceImage place={place} />} chosen={current !== null && 'place' in current && current.place.id === place.id}
      onClick={() => onPick({ place })}
    />
  ))
  return (
    <Dialog title="Lagerort wählen" size="wide" onClose={onClose} onSubmit={() => only && onPick({ place: only })}>
      <input type="search" data-focus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Lagerort suchen" aria-label="Lagerort suchen" autoComplete="off" />
      <h3>Bulk</h3>
      <div className="place-tiles">
        {tiles(bulk)}
        {current && 'neu' in current && (
          <Tile title={current.neu.name} note="neu" image={<ChoiceImage choice={current} />} chosen onClick={() => onPick(current)} />
        )}
        <Tile title="Neuer Bulk" note="anlegen" image={<PlusIcon />} onClick={() => setCreating('bulk')} />
      </div>
      <h3>Decks</h3>
      <div className="place-tiles">
        {tiles(decks)}
        <Tile title="Neues Deck" note="anlegen" image={<PlusIcon />} onClick={() => setCreating('deck')} />
      </div>
      {creating === 'bulk' && (
        <NewBulkChoice
          places={locations} onClose={() => setCreating(null)}
          onDone={(choice) => {
            if ('place' in choice && choice.place.id === without) return setCreating(null)
            onPick(choice)
          }}
        />
      )}
      {creating === 'deck' && <NewDeckDialog onClose={() => setCreating(null)} onCreated={(place) => onPick({ place })} />}
    </Dialog>
  )
}

const Tile = ({ title, note, image, chosen = false, onClick }: {
  title: string
  note: string
  image: ReactNode
  chosen?: boolean
  onClick: () => void
}) => (
  <button type="button" className="place-tile" aria-pressed={chosen} onClick={onClick}>
    <span className="place-art">{image}</span><strong>{title}</strong><small>{note}</small>
  </button>
)

export const ContainerChoice = ({ value, onChange }: { value: Container; onChange: (value: Container) => void }) => (
  <div className="segments" role="group" aria-label="Behälter">
    {([['box', 'Box'], ['ordner', 'Ordner']] as const).map(([key, label]) => (
      <button key={key} type="button" aria-pressed={key === value} onClick={() => onChange(key)}>{label}</button>
    ))}
  </div>
)

function NewBulkChoice({ places, onDone, onClose }: { places: Location[]; onDone: (choice: PlaceChoice) => void; onClose: () => void }) {
  const [name, setName] = useState('')
  const [container, setContainer] = useState<Container>('box')
  const existing = findPlace(places, 'bulk', name)
  return (
    <Dialog
      title="Neuer Bulk-Lagerort" submit="Übernehmen" disabled={!cleanName(name)} onClose={onClose}
      onSubmit={() => onDone(existing ? { place: existing } : { neu: { name: cleanName(name), behaelter: container } })}
    >
      <label className="field"><span>Name</span><input data-focus value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="z. B. Box 1" autoComplete="off" /></label>
      <ContainerChoice value={container} onChange={setContainer} />
      <p className="muted small">{existing ? 'Den gibt es schon, er wird gewählt.' : 'Angelegt wird er erst beim Speichern.'}</p>
    </Dialog>
  )
}
