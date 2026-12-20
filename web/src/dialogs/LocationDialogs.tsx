// Lagerorte anlegen, bearbeiten, zusammenführen und löschen, wie `LocationsScreen.kt` in der App.

import { useState } from 'react'
import { cardCount, placeLabel } from '../domain/format'
import { cleanName, findPlace, isProxies, type Container, type PlaceChoice } from '../domain/places'
import type { Location } from '../domain/types'
import { useBooking, useData, useStore } from '../store'
import { Dialog } from '../ui/Dialog'
import { ContainerChoice, PlaceField, resolvePlace } from './PlacePicker'

export function NewBulkDialog({ onClose }: { onClose: () => void }) {
  const { locations } = useData()
  const { say } = useStore()
  const { busy, error, run } = useBooking()
  const [name, setName] = useState('')
  const [container, setContainer] = useState<Container>('box')
  const taken = findPlace(locations, 'bulk', name) !== undefined
  const create = () => run(async (send) => {
    await send('/api/lagerort/anlegen', { art: 'bulk', name: cleanName(name), behaelter: container })
    say(`„Bulk: ${cleanName(name)}“ angelegt.`)
    onClose()
  })
  return (
    <Dialog title="Neuer Bulk-Lagerort" submit="Anlegen" disabled={!cleanName(name) || taken} busy={busy} error={error} onSubmit={create} onClose={onClose}>
      <label className="field"><span>Name</span><input data-focus value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="z. B. Box 1" autoComplete="off" aria-invalid={taken} /></label>
      {taken && <p className="error small">Den Lagerort gibt es schon.</p>}
      <ContainerChoice value={container} onChange={setContainer} />
    </Dialog>
  )
}

export function EditLocationDialog({ place, count, onClose }: { place: Location; count: number; onClose: () => void }) {
  const { locations } = useData()
  const { say } = useStore()
  const { busy, error, setError, run } = useBooking()
  const fixed = isProxies(place)
  const [kind, setKind] = useState(place.art)
  const [name, setName] = useState(place.name)
  const [container, setContainer] = useState<Container>(place.behaelter ?? 'box')
  const [step, setStep] = useState<'merge' | 'delete' | null>(null)
  const other = locations.find((l) => l.id !== place.id && l.art === kind && l.name === cleanName(name))
  const changed = kind !== place.art || cleanName(name) !== place.name || (kind === 'bulk' && container !== place.behaelter)

  const save = (merge: boolean) => run(async (send) => {
    await send('/api/lagerort/aendern', {
      id: place.id, art: kind, name: cleanName(name), zusammenfuehren: merge, behaelter: kind === 'bulk' ? container : null,
    })
    say(merge ? `„${placeLabel(place)}“ mit „${placeLabel(other!)}“ zusammengeführt.` : 'Lagerort gespeichert.')
    onClose()
  })

  if (step === 'delete') return <DeleteLocationDialog place={place} count={count} onBack={() => setStep(null)} onClose={onClose} />
  if (step === 'merge' && (other || busy)) {
    return (
      <Dialog
        title="Zusammenführen?" submit="Zusammenführen" busy={busy} error={error} onSubmit={() => save(true)}
        onClose={() => {
          setError(null)
          setStep(null)
        }}
      >
        <p>
          „{placeLabel(other ?? place)}“ gibt es schon. Der Inhalt von „{placeLabel(place)}“ ({cardCount(count)}) wandert dorthin,
          gleiche Einträge werden addiert, und „{placeLabel(place)}“ verschwindet.
        </p>
      </Dialog>
    )
  }
  return (
    <Dialog
      title="Lagerort bearbeiten" submit="Speichern" disabled={!changed || !cleanName(name)} busy={busy} error={error}
      onSubmit={() => (other ? setStep('merge') : save(false))} onClose={onClose}
      left={!fixed && <button type="button" className="button text delete" disabled={busy} onClick={() => setStep('delete')}>Löschen …</button>}
    >
      {fixed ? <p className="muted">„Bulk: Proxies“ ist fest. Ändern lässt sich nur der Behälter.</p> : (
        <>
          <div className="segments" role="group" aria-label="Art">
            {([['deck', 'Deck'], ['bulk', 'Bulk']] as const).map(([key, label]) => (
              <button key={key} type="button" aria-pressed={key === kind} onClick={() => setKind(key)}>{label}</button>
            ))}
          </div>
          <label className="field"><span>{kind === 'deck' ? 'Technischer Name' : 'Name'}</span><input data-focus value={name} onChange={(e) => setName(e.target.value)} maxLength={60} autoComplete="off" /></label>
        </>
      )}
      {kind === 'bulk' && <ContainerChoice value={container} onChange={setContainer} />}
      {kind === 'deck' && place.art === 'bulk' && (
        <p className="muted small">
          Ein Deck braucht einen Commander. Das geht nur, wenn es schon eine Deckidee mit diesem Namen und Commander gibt.
          Sonst lege das Deck neu an und verschiebe die Karten.
        </p>
      )}
      {kind === 'bulk' && place.art === 'deck' && <p className="warning small">Die Deckliste bleibt erhalten und ist danach wieder eine Deckidee.</p>}
    </Dialog>
  )
}

function DeleteLocationDialog({ place, count, onBack, onClose }: { place: Location; count: number; onBack: () => void; onClose: () => void }) {
  const { locations } = useData()
  const { say } = useStore()
  const { busy, error, run } = useBooking()
  const [target, setTarget] = useState<PlaceChoice | null>(null)
  const remove = () => run(async (send) => {
    const ziel_id = count > 0 ? await resolvePlace(target!, locations, send) : null
    await send('/api/lagerort/loeschen', { id: place.id, ziel_id })
    say(`„${placeLabel(place)}“ gelöscht.`)
    onClose()
  })
  return (
    <Dialog title={`„${placeLabel(place)}“ löschen?`} submit="Löschen" danger cancel="Zurück" disabled={count > 0 && !target} busy={busy} error={error} onSubmit={remove} onClose={onBack}>
      {count === 0 ? <p>Der Lagerort ist leer.</p> : (
        <>
          <p>{count === 1 ? 'Wohin mit der Karte?' : `Wohin mit den ${cardCount(count)}?`}</p>
          <PlaceField label="Ziel" value={target} onChange={setTarget} without={place.id} />
          {target && 'place' in target && isProxies(target.place) && <p className="warning small">Echte Karten bleiben dabei echt, nur der Lagerort wird Proxies.</p>}
        </>
      )}
      {place.art === 'deck' && <p className="muted small">Die Deckliste bleibt erhalten und ist danach wieder eine Deckidee.</p>}
    </Dialog>
  )
}
