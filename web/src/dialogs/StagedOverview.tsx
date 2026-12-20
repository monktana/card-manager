// Übersicht vor dem Buchen: jede Zeile vorher → nachher, Summe der Exemplare und betroffene Decks.

import { useMemo, useRef, useState } from 'react'
import { NoAnswer, NotLoggedIn, type BookingAnswer } from '../api'
import { placeLabel, signed, cardCount } from '../domain/format'
import { quantityOf, type Item } from '../domain/collection'
import { balance, deckEffects, describeChange, linesOf, stage, targetsOf, type Line } from '../domain/staging'
import { useStaging } from '../staging'
import { useBooking, useData, useStore } from '../store'
import { Dialog } from '../ui/Dialog'
import { CloseIcon, PencilIcon } from '../ui/icons'
import { Art, Tag } from '../ui/parts'

/** So viele Zeilen nimmt der Server in einer Anfrage an. */
const MAX_LINES = 2_000
const changes = (count: number) => (count === 1 ? '1 Änderung' : `${count.toLocaleString('de-DE')} Änderungen`)

export function StagedOverview({ onEdit, onClose }: { onEdit: (item: Item) => void; onClose: () => void }) {
  const { items, locations, decks } = useData()
  const { staged, put, discardAll, setSelected } = useStaging()
  const { say, reload } = useStore()
  const { busy, error, run } = useBooking()
  const [discarding, setDiscarding] = useState(false)
  const places = useMemo(() => new Map(locations.map((l) => [l.id, l])), [locations])
  const lines = useMemo(() => linesOf(staged, items, places), [staged, items, places])
  const effects = useMemo(() => deckEffects(lines, places, decks), [lines, places, decks])
  const problems = lines.filter((l) => l.problem).length
  const total = quantityOf(items)
  const difference = balance(lines)
  // Eine Anfrage ohne Antwort. Sie wird unverändert wiederholt, auch wenn der Bestand inzwischen neu geladen ist.
  const unanswered = useRef<{ body: object; ids: number[] } | null>(null)
  const [unclear, setUnclear] = useState(false)

  const book = () => run(async (send) => {
    const request = unanswered.current ?? {
      ids: lines.map((l) => l.id),
      body: { zeilen: lines.map(({ id, staged: s }) => ({ id, gesehen: s.gesehen, ziele: targetsOf(s) })) },
    }
    let answer: BookingAnswer
    try {
      answer = await send('/api/sammelaenderung', request.body)
    } catch (reason) {
      unanswered.current = reason instanceof NoAnswer ? request : null
      setUnclear(reason instanceof NoAnswer)
      // Der neue Stand zeigt, welche Zeilen nicht mehr passen.
      if (!(reason instanceof NoAnswer || reason instanceof NotLoggedIn)) reload()
      throw reason
    }
    unanswered.current = null
    put(request.ids.map((id) => [id, null]))
    setSelected(new Set())
    say(`${changes(request.ids.length)} gebucht${answer.ergebnis.wiederholt ? ' (schon beim ersten Versuch)' : ''}.`)
    onClose()
  })

  if (discarding) {
    return (
      <Dialog title="Alles verwerfen?" submit="Alles verwerfen" danger onClose={() => setDiscarding(false)} onSubmit={() => {
          discardAll()
          onClose()
        }}>
        <p>{changes(staged.size)} {staged.size === 1 ? 'wird' : 'werden'} verworfen. An der Sammlung ändert sich nichts.</p>
      </Dialog>
    )
  }
  return (
    <Dialog
      title="Vorgemerkte Änderungen" size="wide" cancel="Schließen" error={error} busy={busy} onClose={onClose} onSubmit={book}
      submit={unclear ? 'Noch einmal senden' : `${changes(lines.length)} buchen`}
      disabled={!unclear && (lines.length === 0 || problems > 0 || lines.length > MAX_LINES)}
      left={lines.length > 0 && <button type="button" className="button text delete" disabled={busy} onClick={() => setDiscarding(true)}>Alles verwerfen …</button>}
    >
      {lines.length === 0 ? <p className="muted">Nichts vorgemerkt.</p> : (
        <>
          <p>
            Exemplare: {total.toLocaleString('de-DE')} → <strong>{(total + difference).toLocaleString('de-DE')}</strong> <span className="muted">({signed(difference)})</span>
            {' '}· Gebucht wird alles zusammen oder nichts.
          </p>
          {problems > 0 && <p className="error">{problems === 1 ? 'Eine Zeile hat ein Problem.' : `${problems.toLocaleString('de-DE')} Zeilen haben ein Problem.`} Löse oder entferne sie, dann kannst du buchen.</p>}
          {lines.length > MAX_LINES && <p className="error">Höchstens {MAX_LINES.toLocaleString('de-DE')} Änderungen auf einmal.</p>}
          {effects.length > 0 && (
            <section className="deck-effects">
              <h3>Betroffene Decks</h3>
              <p className="muted small">Die Decklisten ändern sich mit.</p>
              {effects.map((effect) => (
                <div key={effect.place.id}>
                  <strong>{placeLabel(effect.place)}</strong>
                  {effect.in.length > 0 && <p>Hinein: {effect.in.map((c) => `${c.count > 1 ? `${c.count}× ` : ''}${c.name}`).join(', ')}</p>}
                  {effect.out.length > 0 && <p>Hinaus: {effect.out.map((c) => `${c.count > 1 ? `${c.count}× ` : ''}${c.name}${c.commander ? ' (Commander, bleibt in der Liste)' : ''}`).join(', ')}</p>}
                </div>
              ))}
            </section>
          )}
          <ul className="lines staged-lines">
            {lines.map((line) => <StagedLine key={line.id} line={line} text={describeChange(line.staged, places)} onEdit={onEdit} />)}
          </ul>
        </>
      )}
    </Dialog>
  )
}

function StagedLine({ line: { id, staged, item, problem, outdated }, text, onEdit }: { line: Line; text: string; onEdit: (item: Item) => void }) {
  const { put } = useStaging()
  const alive = item && item.entry.name === staged.name ? item : undefined
  return (
    <li>
      <Art url={alive?.entry.image_url} />
      <span className="grow">
        <span>{staged.name}{alive && <Tag foil={alive.entry.foil} proxy={alive.entry.proxy} />}</span>
        {alive && <small>{alive.entry.set_code.toUpperCase()} {alive.entry.collector_number} · {alive.entry.lang.toUpperCase()} · {alive.location ? placeLabel(alive.location) : '–'} · {cardCount(alive.entry.anzahl)}</small>}
        <b className="staged">{text}</b>
        {problem && (
          <span className="error small">
            {problem}
            {alive && outdated && <> <button type="button" className="link" onClick={() => put([[id, stage(alive.entry, staged.aenderung)]])}>Auf den neuen Stand anwenden</button></>}
          </span>
        )}
      </span>
      {alive && <button type="button" className="icon-button muted" onClick={() => onEdit(alive)} title="Ändern" aria-label={`Vormerkung für ${staged.name} ändern`}><PencilIcon /></button>}
      <button type="button" className="icon-button muted" onClick={() => put([[id, null]])} title="Vormerkung entfernen" aria-label={`Vormerkung für ${staged.name} entfernen`}><CloseIcon /></button>
    </li>
  )
}
