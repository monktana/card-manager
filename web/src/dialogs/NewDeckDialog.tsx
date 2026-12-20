import { useState } from 'react'
import { commandersOf } from '../domain/deck'
import { cleanName, findPlace } from '../domain/places'
import type { FoundCard, Location } from '../domain/types'
import { useBooking, useData } from '../store'
import { Dialog } from '../ui/Dialog'
import { CloseIcon } from '../ui/icons'
import { Art } from '../ui/parts'
import { useCardSearch } from './useCardSearch'

/** Neues Deck: technischer Name und ein oder zwei Commander. Es wird sofort angelegt. */
export function NewDeckDialog({ onCreated, onClose }: { onCreated: (place: Location) => void; onClose: () => void }) {
  const { locations, decks } = useData()
  const { busy, error, run } = useBooking()
  const [name, setName] = useState('')
  const [query, setQuery] = useState('')
  const [chosen, setChosen] = useState<Pick<FoundCard, 'oracle_id' | 'name'>[]>([])
  const search = useCardSearch('commander', query)
  const slug = cleanName(name)
  const taken = findPlace(locations, 'deck', name) !== undefined
  const idea = decks.find((d) => !d.gebaut && d.name === slug)
  // Eine Deckidee behält ihren Commander.
  const fixed = idea ? commandersOf(idea) : []
  const commanders = fixed.length > 0 ? fixed : chosen

  const create = () => run(async (send) => {
    const commander = commanders.map((c) => ({ oracle_id: c.oracle_id, name: c.name }))
    const { ergebnis, stand } = await send('/api/lagerort/anlegen', { art: 'deck', name: slug, commander })
    onCreated(stand.lagerorte.find((l) => l.id === ergebnis.lagerort_id)!)
  })
  return (
    <Dialog title="Neues Deck" submit="Anlegen" disabled={!slug || taken || commanders.length === 0} busy={busy} error={error} onSubmit={create} onClose={onClose}>
      <label className="field">
        <span>Technischer Name</span>
        <input data-focus value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder="z. B. vivi-ornitier" autoComplete="off" aria-invalid={taken} />
      </label>
      {taken && <p className="error small">Dieses Deck gibt es schon.</p>}
      {idea && <p className="hint-text small">Die Deckidee „{idea.anzeigename}“ gibt es schon. Sie wird damit zum gebauten Deck.</p>}
      <div className="field">
        <span>Commander</span>
        {commanders.length > 0 && (
          <div className="chips">
            {commanders.map((card) => fixed.length > 0 ? <span key={card.oracle_id} className="chip">{card.name}</span> : (
              <button key={card.oracle_id} type="button" className="chip" aria-pressed onClick={() => setChosen(chosen.filter((c) => c !== card))} aria-label={`${card.name} entfernen`}>
                {card.name}<CloseIcon />
              </button>
            ))}
          </div>
        )}
        {fixed.length === 0 && chosen.length < 2 && (
          <input
            type="search" value={query} onChange={(e) => setQuery(e.target.value)} autoComplete="off"
            placeholder={chosen.length === 0 ? 'Commander suchen, englisch oder deutsch' : 'Partner suchen (falls es einen gibt)'} aria-label={chosen.length === 0 ? 'Commander suchen' : 'Partner suchen'}
            // Die Eingabetaste soll hier nicht das Deck anlegen.
            onKeyDown={(e) => e.key === 'Enter' && e.preventDefault()}
          />
        )}
      </div>
      {search.error && <p className="error small" role="alert">{search.error}</p>}
      {search.empty && <p className="muted small">Kein Commander zu „{query.trim()}“ gefunden.</p>}
      {search.cards.length > 0 && chosen.length < 2 && (
        <ul className="lines results">
          {search.cards.map((card) => (
            <li key={card.oracle_id} className="linked">
              <Art url={card.bild} />
              <span className="grow">
                <span>
                  <button
                    type="button" className="card-link"
                    onClick={() => {
                      if (!chosen.some((c) => c.oracle_id === card.oracle_id)) setChosen([...chosen, card])
                      setQuery('')
                    }}
                  >{card.name}</button>
                </span>
                <small>{card.name_de && card.name_de !== card.name ? card.name_de : card.typ}</small>
              </span>
            </li>
          ))}
        </ul>
      )}
    </Dialog>
  )
}
