// Vorgemerkte Änderungen einer Sammeländerung. Gespeichert wird nur, was sich ändern soll, dazu der gesehene Stand.

import { sum, type Item } from './collection'
import { placeLabel } from './format'
import type { Deck, Entry, Location } from './types'

/** Der Eintrag, wie ihn der Nutzer beim Vormerken gesehen hat. */
export interface Seen {
  scryfall_id: string
  foil: boolean
  proxy: boolean
  lagerort_id: number
  anzahl: number
}

export interface Change {
  /** Neue Anzahl, 0 löscht. */
  anzahl?: number
  /** Ziel-Lagerort. `teil`: nur so viele Exemplare, sonst alle. */
  nach?: { lagerort_id: number; teil?: number }
  foil?: boolean
  proxy?: boolean
  /** `scryfall_id` fehlt, wenn es die Druckversion in dieser Sprache nicht gibt. */
  sprache?: { lang: string; scryfall_id?: string }
}

export interface Staged {
  name: string
  gesehen: Seen
  aenderung: Change
}

export type StagedMap = ReadonlyMap<number, Staged>

export interface Target {
  anzahl: number
  foil: boolean
  proxy: boolean
  lagerort_id: number
  scryfall_id: string
}

export const seenOf = ({ scryfall_id, foil, proxy, lagerort_id, anzahl }: Entry): Seen => ({ scryfall_id, foil, proxy, lagerort_id, anzahl })

const same = (a: Seen, b: Seen): boolean =>
  a.scryfall_id === b.scryfall_id && a.foil === b.foil && a.proxy === b.proxy && a.lagerort_id === b.lagerort_id && a.anzahl === b.anzahl

/** Nur, was vom Eintrag abweicht. Ohne Abweichung gibt es nichts vorzumerken. */
export function stage(entry: Entry, change: Change): Staged | null {
  const left: Change = {}
  if (change.anzahl !== undefined && change.anzahl !== entry.anzahl) left.anzahl = Math.max(0, change.anzahl)
  const count = left.anzahl ?? entry.anzahl
  // Wer löscht, ändert sonst nichts mehr.
  if (count > 0) {
    if (change.nach && change.nach.lagerort_id !== entry.lagerort_id) {
      const { lagerort_id, teil } = change.nach
      left.nach = teil !== undefined && teil < count ? { lagerort_id, teil } : { lagerort_id }
    }
    if (change.foil !== undefined && change.foil !== entry.foil) left.foil = change.foil
    if (change.proxy !== undefined && change.proxy !== entry.proxy) left.proxy = change.proxy
    if (change.sprache && change.sprache.lang !== entry.lang) left.sprache = change.sprache
  }
  return Object.keys(left).length === 0 ? null : { name: entry.name, gesehen: seenOf(entry), aenderung: left }
}

/** Was aus dem Eintrag wird. Leer heißt gelöscht. */
export function targetsOf({ gesehen, aenderung }: Staged): Target[] {
  const count = aenderung.anzahl ?? gesehen.anzahl
  if (count === 0) return []
  const base = {
    foil: aenderung.foil ?? gesehen.foil,
    proxy: aenderung.proxy ?? gesehen.proxy,
    scryfall_id: aenderung.sprache?.scryfall_id ?? gesehen.scryfall_id,
  }
  const { nach } = aenderung
  const moved = nach ? Math.min(nach.teil ?? count, count) : 0
  const targets: Target[] = []
  if (count > moved) targets.push({ ...base, anzahl: count - moved, lagerort_id: gesehen.lagerort_id })
  if (nach && moved > 0) targets.push({ ...base, anzahl: moved, lagerort_id: nach.lagerort_id })
  return targets
}

/** In Worten, z. B. „2 → 1 · 1 nach Bulk: Box 2 · Foil“. */
export function describeChange({ gesehen, aenderung }: Staged, places: ReadonlyMap<number, Location>): string {
  const { anzahl, nach, foil, proxy, sprache } = aenderung
  if (anzahl === 0) return `${gesehen.anzahl} → 0, löschen`
  const place = nach && places.get(nach.lagerort_id)
  return [
    anzahl !== undefined && `${gesehen.anzahl} → ${anzahl}`,
    nach && `${nach.teil !== undefined ? `${nach.teil} ` : ''}nach ${place ? placeLabel(place) : '?'}`,
    foil !== undefined && (foil ? 'Foil' : 'kein Foil'),
    proxy !== undefined && (proxy ? 'Proxy' : 'kein Proxy'),
    sprache && sprache.lang.toUpperCase(),
  ].filter(Boolean).join(' · ')
}

export interface Line {
  id: number
  staged: Staged
  /** Der Eintrag heute, fehlt, wenn es ihn nicht mehr gibt. */
  item: Item | undefined
  /** Warum die Zeile so nicht gebucht werden kann. */
  problem: string | null
  /** Der Eintrag hat sich seit dem Vormerken geändert. */
  outdated: boolean
}

/** Alle Vormerkungen mit ihrem heutigen Eintrag, Probleme zuerst. */
export function linesOf(staged: StagedMap, items: Item[], places: ReadonlyMap<number, Location>): Line[] {
  const byId = new Map(items.map((i) => [i.entry.id, i]))
  const lines = [...staged].map(([id, s]): Line => {
    const item = byId.get(id)
    const outdated = !item || !same(seenOf(item.entry), s.gesehen)
    const { nach, sprache } = s.aenderung
    const problem = !item || item.entry.name !== s.name ? 'Diesen Eintrag gibt es nicht mehr.'
      : outdated ? 'Der Eintrag hat sich seit dem Vormerken geändert.'
      : sprache && !sprache.scryfall_id ? `Diese Druckversion gibt es nicht auf ${sprache.lang.toUpperCase()}.`
      : nach && !places.has(nach.lagerort_id) ? 'Den Ziel-Lagerort gibt es nicht mehr.'
      : null
    return { id, staged: s, item, problem, outdated }
  })
  return lines.toSorted((a, b) => Number(b.problem !== null) - Number(a.problem !== null) || a.staged.name.localeCompare(b.staged.name, 'de') || a.id - b.id)
}

/** Exemplare mehr oder weniger. */
export const balance = (lines: Line[]): number =>
  sum(lines, ({ staged }) => sum(targetsOf(staged), (t) => t.anzahl) - staged.gesehen.anzahl)

export interface DeckEffect {
  place: Location
  in: { name: string; count: number }[]
  out: { name: string; count: number; commander: boolean }[]
}

/** Was in gebaute Decks hinein- und aus ihnen hinausgeht, je Karte verrechnet. */
export function deckEffects(lines: Line[], places: ReadonlyMap<number, Location>, decks: Deck[]): DeckEffect[] {
  const changes = new Map<number, Map<string, { name: string; count: number }>>()
  const count = (placeId: number, oracleId: string, name: string, delta: number) => {
    if (places.get(placeId)?.art !== 'deck') return
    const cards = changes.get(placeId) ?? new Map<string, { name: string; count: number }>()
    changes.set(placeId, cards.set(oracleId, { name, count: (cards.get(oracleId)?.count ?? 0) + delta }))
  }
  for (const { item, staged } of lines) {
    if (!item) continue
    const { oracle_id, name } = item.entry
    count(staged.gesehen.lagerort_id, oracle_id, name, -staged.gesehen.anzahl)
    for (const t of targetsOf(staged)) count(t.lagerort_id, oracle_id, name, t.anzahl)
  }
  return [...changes].flatMap(([placeId, cards]) => {
    const deck = decks.find((d) => d.lagerort_id === placeId)
    const commanders = new Set(deck?.zeilen.filter((l) => l.bereich === 'commander').map((l) => l.oracle_id))
    const list = [...cards].filter(([, c]) => c.count !== 0).sort(([, a], [, b]) => a.name.localeCompare(b.name, 'de'))
    if (list.length === 0) return []
    return [{
      place: places.get(placeId)!,
      in: list.filter(([, c]) => c.count > 0).map(([, c]) => c),
      out: list.filter(([, c]) => c.count < 0).map(([id, c]) => ({ name: c.name, count: -c.count, commander: commanders.has(id) })),
    }]
  })
}

/** Liest Vorgemerktes aus dem Browser-Speicher. Unlesbares zählt als leer. */
export function readStaged(text: string | null): StagedMap {
  try {
    const list: unknown = JSON.parse(text ?? '[]')
    return new Map(Array.isArray(list) ? (list as [number, Staged][]).filter(([id, s]) => typeof id === 'number' && s.gesehen && s.aenderung) : [])
  } catch {
    return new Map()
  }
}

export const writeStaged = (staged: StagedMap): string => JSON.stringify([...staged])
