import { useState } from 'react'
import { Link } from 'react-router'
import { quantityOf, type Item } from '../domain/collection'
import { EditLocationDialog, NewBulkDialog } from '../dialogs/LocationDialogs'
import { NewDeckDialog } from '../dialogs/NewDeckDialog'
import { cardCount, entryCount, euro, placeLabel, placeName } from '../domain/format'
import { isProxies, sortPlaces } from '../domain/places'
import type { Location } from '../domain/types'
import { useData, useStore } from '../store'
import { PencilIcon, PlusIcon } from '../ui/icons'
import { PlaceImage, SectionHeader, useTitle } from '../ui/parts'

export function LocationsPage() {
  useTitle('Lagerorte')
  const { locations, items } = useData()
  const { say } = useStore()
  const [dialog, setDialog] = useState<'bulk' | 'deck' | Location | null>(null)
  const close = () => setDialog(null)
  const contents = Map.groupBy(items, (i) => i.entry.lagerort_id)
  return (
    <div className="content narrow">
      <header className="page-head">
        <h1>Lagerorte</h1>
        <button type="button" className="button" onClick={() => setDialog('bulk')}><PlusIcon />Neuer Bulk</button>
        <button type="button" className="button" onClick={() => setDialog('deck')}><PlusIcon />Neues Deck</button>
      </header>
      {locations.length === 0 && <p className="empty">Noch keine Lagerorte.</p>}
      {([['Bulk', 'bulk'], ['Decks', 'deck']] as const).map(([title, kind]) => {
        const list = sortPlaces(locations.filter((l) => l.art === kind))
        return list.length > 0 && (
          <section key={kind}>
            <SectionHeader title={title} count={list.length} />
            <ul className="lines">{list.map((place) => <Place key={place.id} place={place} items={contents.get(place.id) ?? []} onEdit={() => setDialog(place)} />)}</ul>
          </section>
        )
      })}
      {dialog === 'bulk' && <NewBulkDialog onClose={close} />}
      {dialog === 'deck' && (
        <NewDeckDialog
          onClose={close}
          onCreated={(place) => {
            say(`„${placeLabel(place)}“ angelegt.`)
            close()
          }}
        />
      )}
      {dialog && typeof dialog === 'object' && <EditLocationDialog place={dialog} count={quantityOf(contents.get(dialog.id) ?? [])} onClose={close} />}
    </div>
  )
}

function Place({ place, items, onEdit }: { place: Location; items: Item[]; onEdit: () => void }) {
  const { valueByLocation } = useData()
  const fixed = isProxies(place)
  const about = place.art === 'deck' ? (place.name !== placeName(place) ? place.name : '') : place.behaelter === 'ordner' ? 'Ordner' : 'Box'
  return (
    <li className="linked">
      <PlaceImage place={place} />
      <span className="grow">
        <span><Link className="card-link" to={`/?lagerort=${place.id}`}>{placeName(place)}</Link></span>
        <small>{[about, fixed && 'fester Lagerort, alles hier gilt als Proxy'].filter(Boolean).join(' · ')}</small>
      </span>
      <span className="place-numbers">
        <span>{cardCount(quantityOf(items))}</span>
        <small>{entryCount(items.length)}{!fixed && ` · ${euro(valueByLocation.get(place.id) ?? 0)}`}</small>
      </span>
      <button type="button" className="icon-button muted over" onClick={onEdit} title="Bearbeiten" aria-label={`${placeLabel(place)} bearbeiten`}><PencilIcon /></button>
    </li>
  )
}
