// Änderungen für einen oder viele Einträge vormerken. Gebucht wird erst aus der Übersicht.

import { useState } from 'react'
import { loadTranslations } from '../api'
import { quantityOf, type Item } from '../domain/collection'
import { cardCount, entryCount } from '../domain/format'
import { choiceIsProxies, type PlaceChoice } from '../domain/places'
import { stage, type Change, type Staged } from '../domain/staging'
import { useStaging } from '../staging'
import { useBooking, useData } from '../store'
import { Dialog } from '../ui/Dialog'
import { Segments, Switch } from '../ui/parts'
import { About } from './EntryDialogs'
import { PlaceField, resolvePlace } from './PlacePicker'

const COUNT_MODES = ['unverändert', 'setzen auf', 'ändern um'] as const
const MARKS = ['unverändert', 'ja', 'nein'] as const
const LANGUAGES = ['unverändert', 'EN', 'DE'] as const
type Mark = (typeof MARKS)[number]
const markOf = (value: boolean | undefined): Mark => (value === undefined ? 'unverändert' : value ? 'ja' : 'nein')

export function StageDialog({ items, onClose }: { items: Item[]; onClose: () => void }) {
  const { locations } = useData()
  const { staged, put } = useStaging()
  const { busy, error, run } = useBooking()
  // Bei einem einzelnen Eintrag zeigt der Dialog, was schon vorgemerkt ist. Bei vielen kommt nur Neues dazu.
  const single = items.length === 1 ? items[0]! : null
  const before = single ? staged.get(single.entry.id)?.aenderung : undefined
  const [countMode, setCountMode] = useState<(typeof COUNT_MODES)[number]>(before?.anzahl !== undefined ? 'setzen auf' : 'unverändert')
  const [count, setCount] = useState(String(before?.anzahl ?? (single ? single.entry.anzahl : 1)))
  const [target, setTarget] = useState<PlaceChoice | null>(() => {
    const place = locations.find((l) => l.id === before?.nach?.lagerort_id)
    return place ? { place } : null
  })
  const [onlyPart, setOnlyPart] = useState(before?.nach?.teil !== undefined)
  const [part, setPart] = useState(String(before?.nach?.teil ?? 1))
  const [foil, setFoil] = useState<Mark>(markOf(before?.foil))
  const [proxy, setProxy] = useState<Mark>(markOf(before?.proxy))
  const [lang, setLang] = useState<(typeof LANGUAGES)[number]>(before?.sprache ? (before.sprache.lang.toUpperCase() as 'EN' | 'DE') : 'unverändert')

  const number = /^[+-]?\d{1,5}$/.test(count.trim()) ? Number(count) : null
  const validCount = countMode === 'unverändert' || (number !== null && number <= 10_000 && (countMode === 'ändern um' || number >= 0))
  const parts = /^\d{1,5}$/.test(part.trim()) && Number(part) > 0 ? Number(part) : null
  const validPart = !target || !onlyPart || parts !== null

  /** Die Anzahl nach dieser Änderung. Grundlage ist, was schon vorgemerkt ist. */
  const newCount = ({ entry }: Item): number => {
    const now = staged.get(entry.id)?.aenderung.anzahl ?? entry.anzahl
    if (countMode === 'unverändert' || number === null) return single ? entry.anzahl : now
    return Math.min(10_000, Math.max(0, countMode === 'setzen auf' ? number : (single ? entry.anzahl : now) + number))
  }
  const gone = validCount ? items.filter((i) => newCount(i) === 0).length : 0
  const anything = single || countMode !== 'unverändert' || target || foil !== 'unverändert' || proxy !== 'unverändert' || lang !== 'unverändert'

  const save = () => run(async (send) => {
    const lagerort_id = target ? await resolvePlace(target, locations, send) : null
    const wanted = lang.toLowerCase()
    const other = lang === 'unverändert' ? [] : items.filter((i) => i.entry.lang !== wanted).map((i) => i.entry.scryfall_id)
    const translated = other.length > 0 ? await loadTranslations([...new Set(other)], wanted) : {}
    put(items.map((item): [number, Staged | null] => {
      const { entry } = item
      const old = single ? {} : staged.get(entry.id)?.aenderung ?? {}
      const change: Change = { ...old, anzahl: newCount(item) }
      if (lagerort_id !== null) change.nach = { lagerort_id, ...(onlyPart && parts !== null && { teil: parts }) }
      if (foil !== 'unverändert') change.foil = foil === 'ja'
      if (proxy !== 'unverändert') change.proxy = proxy === 'ja'
      if (lang !== 'unverändert') {
        const scryfall_id = translated[entry.scryfall_id]
        change.sprache = { lang: wanted, ...(scryfall_id && { scryfall_id }) }
      }
      return [entry.id, stage(entry, change)]
    }))
    onClose()
  })
  const remove = () => {
    put(items.map((i) => [i.entry.id, null]))
    onClose()
  }
  const markDeleted = () => {
    put(items.map((i) => [i.entry.id, stage(i.entry, { anzahl: 0 })]))
    onClose()
  }
  const already = items.filter((i) => staged.has(i.entry.id)).length

  return (
    <Dialog
      title="Änderung vormerken" submit="Vormerken" disabled={!validCount || !validPart || !anything} busy={busy} error={error} onSubmit={save} onClose={onClose}
      left={<button type="button" className="button text delete" disabled={busy} onClick={markDeleted}>Löschen vormerken</button>}
    >
      {single ? <About item={single} /> : <p>{entryCount(items.length)} mit {cardCount(quantityOf(items))}. Felder auf „unverändert“ bleiben bei jedem Eintrag, wie sie sind.</p>}
      {already > 0 && (
        <p className="hint-text small">
          {single ? 'Für diesen Eintrag ist schon etwas vorgemerkt.' : `Für ${entryCount(already)} ist schon etwas vorgemerkt. Die Änderung kommt dazu.`}
          {' '}<button type="button" className="link" onClick={remove}>{already === 1 ? 'Vormerkung' : 'Vormerkungen'} entfernen</button>
        </p>
      )}
      <div className="field">
        <span>Anzahl{single && ` (jetzt ${single.entry.anzahl})`}</span>
        <div className="field-pair">
          <Segments label="Anzahl" options={COUNT_MODES} value={countMode} onChange={setCountMode} />
          {countMode !== 'unverändert' && <input value={count} onChange={(e) => setCount(e.target.value)} inputMode="text" aria-label={countMode === 'setzen auf' ? 'Neue Anzahl' : 'Änderung der Anzahl, z. B. −1'} aria-invalid={!validCount} autoComplete="off" />}
        </div>
      </div>
      {!validCount && <p className="error small">Nötig ist eine ganze Zahl{countMode === 'ändern um' && ', z. B. -1 oder 2'}.</p>}
      {gone > 0 && <p className="warning small">{items.length === 1 ? 'Der Eintrag wird damit gelöscht.' : `${entryCount(gone)} ${gone === 1 ? 'kommt' : 'kommen'} auf 0 und ${gone === 1 ? 'wird' : 'werden'} gelöscht.`}</p>}
      <PlaceField label="Verschieben nach" value={target} onChange={setTarget} empty="Nicht verschieben" {...(single && { without: single.entry.lagerort_id })} />
      {target && (
        <>
          <p><button type="button" className="link small" onClick={() => setTarget(null)}>Nicht verschieben</button></p>
          <Switch label={single ? 'Nur einen Teil der Exemplare' : 'Nur einen Teil der Exemplare je Eintrag'} on={onlyPart} onChange={setOnlyPart} />
          {onlyPart && <label className="field-row"><span>So viele verschieben</span><input className="short" value={part} onChange={(e) => setPart(e.target.value)} inputMode="numeric" aria-invalid={!validPart} autoComplete="off" /></label>}
        </>
      )}
      <div className="field-row"><span>Foil</span><Segments label="Foil" options={MARKS} value={foil} onChange={setFoil} /></div>
      <div className="field-row"><span>Proxy</span><Segments label="Proxy" options={MARKS} value={proxy} onChange={setProxy} /></div>
      <div className="field-row"><span>Sprache</span><Segments label="Sprache" options={LANGUAGES} value={lang} onChange={setLang} /></div>
      {choiceIsProxies(target) && proxy !== 'ja' && items.some((i) => !i.entry.proxy) && (
        <p className="warning small">Echte Karten bleiben dabei echt, nur der Lagerort wird Proxies.</p>
      )}
    </Dialog>
  )
}
