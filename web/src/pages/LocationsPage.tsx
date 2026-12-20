import { Link } from 'react-router'
import { quantityOf, type Item } from '../domain/collection'
import { euro, placeName } from '../domain/format'
import type { Location } from '../domain/types'
import { useData } from '../store'
import { PlaceImage, SectionHeader, useTitle } from '../ui/parts'

export function LocationsPage() {
  useTitle('Lagerorte')
  const { locations, items } = useData()
  const contents = Map.groupBy(items, (i) => i.entry.lagerort_id)
  return (
    <div className="content narrow">
      <h1>Lagerorte</h1>
      {([['Bulk', 'bulk'], ['Decks', 'deck']] as const).map(([title, kind]) => {
        const list = locations.filter((l) => l.art === kind).toSorted((a, b) => placeName(a).localeCompare(placeName(b), 'de'))
        return list.length > 0 && (
          <section key={kind}>
            <SectionHeader title={title} count={list.length} />
            <ul className="lines">{list.map((place) => <Place key={place.id} place={place} items={contents.get(place.id) ?? []} />)}</ul>
          </section>
        )
      })}
    </div>
  )
}

function Place({ place, items }: { place: Location; items: Item[] }) {
  const { valueByLocation } = useData()
  const fixed = place.art === 'bulk' && place.name === 'Proxies'
  const about = place.art === 'deck' ? (place.name !== placeName(place) ? place.name : '') : place.behaelter === 'ordner' ? 'Ordner' : 'Box'
  return (
    <li className="linked">
      <PlaceImage place={place} />
      <span className="grow">
        <span><Link className="card-link" to={`/?lagerort=${place.id}`}>{placeName(place)}</Link></span>
        <small>{[about, fixed && 'fester Lagerort, alles hier gilt als Proxy'].filter(Boolean).join(' · ')}</small>
      </span>
      <span className="place-numbers">
        <span>{quantityOf(items).toLocaleString('de-DE')} Karten</span>
        <small>{items.length.toLocaleString('de-DE')} Einträge{!fixed && ` · ${euro(valueByLocation.get(place.id) ?? 0)}`}</small>
      </span>
    </li>
  )
}
