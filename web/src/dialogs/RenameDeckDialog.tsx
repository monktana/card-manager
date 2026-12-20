import { useState } from 'react'
import { commandersOf } from '../domain/deck'
import type { Deck } from '../domain/types'
import { useBooking, useStore } from '../store'
import { Dialog } from '../ui/Dialog'

/** Anzeigename eines Decks. Leer heißt: wieder der Name des Commanders. */
export function RenameDeckDialog({ deck, onClose }: { deck: Deck; onClose: () => void }) {
  const { say } = useStore()
  const { busy, error, run } = useBooking()
  const before = deck.eigener_anzeigename ? deck.anzeigename : ''
  const [name, setName] = useState(before)
  const usual = commandersOf(deck).map((c) => c.name).join(' + ') || deck.name
  const save = () => run(async (send) => {
    await send('/api/deck/anzeigename', { deck_id: deck.id, anzeigename: name.trim() || null })
    say('Anzeigename gespeichert.')
    onClose()
  })
  return (
    <Dialog title="Anzeigename" submit="Speichern" disabled={name.trim() === before} busy={busy} error={error} onSubmit={save} onClose={onClose}>
      <label className="field"><span>Anzeigename</span><input data-focus value={name} onChange={(e) => setName(e.target.value)} maxLength={60} placeholder={usual} autoComplete="off" /></label>
      <p className="muted small">Leer lassen für „{usual}“. Der technische Name „{deck.name}“ bleibt.</p>
    </Dialog>
  )
}
