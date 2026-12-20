// Einträge über eine eingefügte Liste markieren, auf Wunsch gleich mit der Anzahl aus der Liste.

import { useDeferredValue, useMemo, useState } from 'react'
import { countsFrom, matchList, parseList, type ListMatch } from '../domain/cardList'
import { quantityOf, type Item } from '../domain/collection'
import { cardCount, entryCount, placeLabel } from '../domain/format'
import { sortPlaces } from '../domain/places'
import { stage, type Staged } from '../domain/staging'
import { useStaging } from '../staging'
import { useData, useStore } from '../store'
import { Dialog } from '../ui/Dialog'
import { Switch, Tag } from '../ui/parts'

const PLACEHOLDER = 'Angelic Gift (M20 5 de)\n1 Lightning Bolt (M11) 149\n2 Sol Ring'

export function PasteListDialog({ onMarked, onClose }: { onMarked: () => void; onClose: () => void }) {
  const { items, locations } = useData()
  const { staged, put, selected, setSelected } = useStaging()
  const { say } = useStore()
  const [text, setText] = useState('')
  const [placeId, setPlaceId] = useState<number | null>(null)
  const [takeCounts, setTakeCounts] = useState(false)
  /** Bei mehrdeutigen Zeilen gewählt, als „Zeile:Eintrag“. */
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set())
  const wanted = useDeferredValue(text)
  const matches = useMemo(() => matchList(parseList(wanted), items, placeId), [wanted, items, placeId])

  const clear = matches.filter((m) => m.items.length === 1)
  const ambiguous = matches.flatMap((match, index) => (match.items.length > 1 ? [{ match, index }] : []))
  const missing = matches.filter((m) => m.items.length === 0)
  const chosen = matches.flatMap((match, index) =>
    (match.items.length === 1 ? match.items : match.items.filter((i) => picked.has(`${index}:${i.entry.id}`))).map((item) => ({ line: match.line, item })))
  const marked = [...new Map(chosen.map(({ item }) => [item.entry.id, item])).values()]
  const counts = countsFrom(chosen)
  const withCount = matches.some((m) => m.line.count !== undefined)

  const reset = () => setPicked(new Set())
  const submit = () => {
    setSelected(new Set(marked.map((i) => i.entry.id)))
    if (takeCounts && withCount) {
      put(marked.flatMap(({ entry }): [number, Staged | null][] => {
        const anzahl = counts.get(entry.id)
        return anzahl === undefined ? [] : [[entry.id, stage(entry, { ...staged.get(entry.id)?.aenderung, anzahl })]]
      }))
    }
    say(`${entryCount(marked.length)} markiert.`)
    onMarked()
  }
  return (
    <Dialog title="Liste einfügen" size="wide" submit={`${entryCount(marked.length)} markieren`} disabled={marked.length === 0} onSubmit={submit} onClose={onClose}>
      <label className="field">
        <span>Eine Karte je Zeile, mit oder ohne Set, Nummer, Sprache und Anzahl</span>
        <textarea
          data-focus rows={8} value={text} placeholder={PLACEHOLDER} spellCheck={false}
          onChange={(e) => {
            setText(e.target.value)
            reset()
          }}
        />
      </label>
      <label className="field-row">
        <span>Suchen in</span>
        <select
          value={placeId ?? ''}
          onChange={(e) => {
            setPlaceId(e.target.value ? Number(e.target.value) : null)
            reset()
          }}
        >
          <option value="">allen Lagerorten</option>
          {(['bulk', 'deck'] as const).flatMap((kind) => sortPlaces(locations.filter((l) => l.art === kind))).map((l) => <option key={l.id} value={l.id}>{placeLabel(l)}</option>)}
        </select>
      </label>
      {withCount && <Switch label="Anzahl aus der Liste als neue Anzahl vormerken" on={takeCounts} onChange={setTakeCounts} />}
      {matches.length > 0 && (
        <p role="status">
          <strong>{clear.length.toLocaleString('de-DE')}</strong> von {matches.length.toLocaleString('de-DE')} Zeilen eindeutig gefunden
          {ambiguous.length > 0 && <>, <strong>{ambiguous.length.toLocaleString('de-DE')}</strong> mehrdeutig</>}
          {missing.length > 0 && <>, <strong className="soft">{missing.length.toLocaleString('de-DE')}</strong> nicht gefunden</>}. Markiert: {cardCount(quantityOf(marked))}.
        </p>
      )}
      {selected.size > 0 && matches.length > 0 && <p className="muted small">Die bisherige Auswahl wird ersetzt. Vorgemerktes bleibt.</p>}
      {ambiguous.length > 0 && (
        <section>
          <h3>Mehrdeutig, bitte wählen</h3>
          <ul className="choices">
            {ambiguous.map(({ match, index }) => (
              <li key={index}>
                <span>{match.line.text}</span>
                {match.items.map((item) => {
                  const key = `${index}:${item.entry.id}`
                  return <Choice key={key} item={item} on={picked.has(key)} onChange={(on) => setPicked((old) => {
                    const next = new Set(old)
                    if (on) next.add(key)
                    else next.delete(key)
                    return next
                  })} />
                })}
              </li>
            ))}
          </ul>
        </section>
      )}
      {missing.length > 0 && <Missing matches={missing} />}
    </Dialog>
  )
}

const Choice = ({ item: { entry, location }, on, onChange }: { item: Item; on: boolean; onChange: (on: boolean) => void }) => (
  <label>
    <input type="checkbox" checked={on} onChange={(e) => onChange(e.target.checked)} />
    <span>{entry.anzahl}× {entry.set_code.toUpperCase()} {entry.collector_number} · {entry.lang.toUpperCase()} · {location ? placeLabel(location) : '–'}<Tag foil={entry.foil} proxy={entry.proxy} /></span>
  </label>
)

const Missing = ({ matches }: { matches: ListMatch[] }) => (
  <section>
    <h3>Nicht gefunden</h3>
    <ul className="choices">
      {matches.map((m, i) => <li key={i}><span>{m.line.text}</span><small className="soft">{m.reason}</small></li>)}
    </ul>
  </section>
)
