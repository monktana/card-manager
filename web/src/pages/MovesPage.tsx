import { sum } from '../domain/collection'
import { placeLabel, technicalLabel } from '../domain/format'
import { useData } from '../store'
import { Art, CardLink, CountCell, SectionHeader, Tag, useTitle } from '../ui/parts'

/** Was nach einem Tausch durch Claude noch von Hand umzustecken ist. */
export function MovesPage() {
  useTitle('Umstecken')
  const { moves, cards, locations } = useData()
  const byName = new Map([...cards.values()].map((c) => [c.name, c]))
  // Der Server nennt Lagerorte technisch („Deck: vivi-ornitier“), gezeigt wird der Anzeigename.
  const shown = new Map(locations.map((l) => [technicalLabel(l), placeLabel(l)]))
  return (
    <div className="content narrow">
      <h1>Umstecken</h1>
      {moves.length === 0 && <p className="empty">Nichts umzustecken. Hier erscheint, was nach einem Tausch durch Claude von Hand zu tun ist.</p>}
      {[...Map.groupBy(moves, (m) => m.deck_anzeigename)].map(([deck, list]) => (
        <section key={deck}>
          <SectionHeader title={deck} count={sum(list, (m) => m.anzahl)} />
          <ul className="lines">
            {list.map((move) => (
              <li key={move.nummer} className="linked">
                <CountCell count={move.anzahl} state="teilweise" />
                <Art url={byName.get(move.karte)?.bild} />
                <span className="grow">
                  <span><CardLink id={byName.get(move.karte)?.oracle_id ?? move.karte}>{move.karte}</CardLink><Tag foil={move.foil} proxy={move.proxy} /></span>
                  <small>{move.druck}</small>
                </span>
                <span className="way"><span className="muted">{shown.get(move.von) ?? move.von}</span><b aria-label="nach">→</b><strong>{shown.get(move.nach) ?? move.nach}</strong></span>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {moves.length > 0 && <p className="muted small">Abgehakt wird vorerst in der App.</p>}
    </div>
  )
}
