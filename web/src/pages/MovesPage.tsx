import { useState } from 'react'
import { sum } from '../domain/collection'
import { placeLabel, technicalLabel } from '../domain/format'
import { useBooking, useData, useStore } from '../store'
import { Art, CardLink, CountCell, SectionHeader, Tag, useTitle } from '../ui/parts'

/** Was nach einem Tausch durch Claude noch von Hand umzustecken ist. */
export function MovesPage() {
  useTitle('Umstecken')
  const { moves, cards, locations } = useData()
  const { say } = useStore()
  const { busy, error, run } = useBooking()
  const [marked, setMarked] = useState<ReadonlySet<number>>(new Set())
  const ids = moves.filter((m) => marked.has(m.nummer)).map((m) => m.nummer)
  const mark = (numbers: number[], on: boolean) => setMarked((old) => {
    const next = new Set(old)
    for (const number of numbers) {
      if (on) next.add(number)
      else next.delete(number)
    }
    return next
  })
  const checkOff = () => run(async (send) => {
    await send('/api/umstecken/abhaken', { ids })
    say(ids.length === 1 ? 'Eine Zeile abgehakt.' : `${ids.length} Zeilen abgehakt.`)
    setMarked(new Set())
  })
  const byName = new Map([...cards.values()].map((c) => [c.name, c]))
  // Der Server nennt Lagerorte technisch („Deck: vivi-ornitier“), gezeigt wird der Anzeigename.
  const shown = new Map(locations.map((l) => [technicalLabel(l), placeLabel(l)]))
  return (
    <div className="content narrow">
      <h1>Umstecken</h1>
      {moves.length === 0 && <p className="empty">Nichts umzustecken. Hier erscheint, was nach einem Tausch durch Claude von Hand zu tun ist.</p>}
      {[...Map.groupBy(moves, (m) => m.deck_anzeigename)].map(([deck, list]) => (
        <section key={deck}>
          <SectionHeader
            title={deck} count={sum(list, (m) => m.anzahl)}
            note={list.length > 1 && <button type="button" className="link" onClick={() => mark(list.map((m) => m.nummer), !list.every((m) => marked.has(m.nummer)))}>{list.every((m) => marked.has(m.nummer)) ? 'Keine markieren' : 'Alle markieren'}</button>}
          />
          <ul className="lines">
            {list.map((move) => (
              <li key={move.nummer} className={marked.has(move.nummer) ? 'linked marked' : 'linked'}>
                <label className="select-box"><input type="checkbox" checked={marked.has(move.nummer)} onChange={(e) => mark([move.nummer], e.target.checked)} aria-label={`${move.karte} umgesteckt`} /></label>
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
      {moves.length > 0 && (
        <div className="sticky-foot">
          {error && <p className="error" role="alert">{error}</p>}
          <button type="button" className="button primary" disabled={ids.length === 0 || busy} onClick={checkOff}>{busy ? 'Moment …' : ids.length === 0 ? 'Umgestecktes markieren' : `${ids.length} abhaken`}</button>
        </div>
      )}
    </div>
  )
}
