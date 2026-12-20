import { Link } from 'react-router'
import { commandersOf, identityOf, statusLine } from '../domain/deck'
import { euro } from '../domain/format'
import type { Deck } from '../domain/types'
import { useData } from '../store'
import { DeckBoxIcon } from '../ui/icons'
import { Art, Colors, SectionHeader, useTitle } from '../ui/parts'

export function DecksPage() {
  useTitle('Decks')
  const { decks } = useData()
  const groups = [['Gebaut', decks.filter((d) => d.gebaut)], ['Deckideen', decks.filter((d) => !d.gebaut)]] as const
  return (
    <div className="content wide-content">
      <h1>Decks</h1>
      {decks.length === 0 && <p className="empty">Noch keine Decks. Decklisten legt Claude an.</p>}
      {groups.map(([title, list]) => list.length > 0 && (
        <section key={title}>
          <SectionHeader title={title} count={list.length} />
          <div className="tiles">{list.map((deck) => <DeckTile key={deck.id} deck={deck} />)}</div>
        </section>
      ))}
      <p className="muted small">Decklisten ändert Claude.</p>
    </div>
  )
}

function DeckTile({ deck }: { deck: Deck }) {
  const { valueByLocation } = useData()
  const commanders = commandersOf(deck)
  const value = deck.lagerort_id === null ? undefined : valueByLocation.get(deck.lagerort_id)
  const status = statusLine(deck)
  return (
    <Link className="tile" to={`/decks/${encodeURIComponent(deck.name)}`}>
      <span className="tile-art">
        {commanders.length === 0 ? <DeckBoxIcon /> : commanders.map((c) => <Art key={c.oracle_id} url={c.bild} className="cover" />)}
        {commanders.length > 0 && <Colors colors={identityOf(deck)} />}
      </span>
      <span className="tile-text">
        <strong>{deck.anzeigename}</strong>
        <span className="tile-numbers">
          <b className={deck.karten === 100 ? 'complete' : 'incomplete'}>{deck.karten}/100</b>
          {value !== undefined && <span className="muted">{euro(value)}</span>}
        </span>
        {status && <small className="soft">{status}</small>}
      </span>
    </Link>
  )
}
