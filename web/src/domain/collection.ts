// Filtern, Gruppieren und Sortieren der Sammlung.
// Dieselben Regeln wie `CollectionQuery.kt` in der App. Änderungen immer an beiden Stellen (ADR 0003).

import * as search from './search'
import type { Card, Deck, Entry, Location, Section } from './types'

/** Ein Eintrag mit Lagerort und Kartendaten. */
export interface Item {
  entry: Entry
  location: Location | undefined
  card: Card | undefined
}

/** Alle Einträge einer Karte, für die Ansicht „nach Karte“. */
export interface Group {
  key: string
  items: Item[]
}

export const COLOR_MODES = ['genau', 'enthält', 'höchstens'] as const
export type ColorMode = (typeof COLOR_MODES)[number]
export const TRI_STATES = ['egal', 'ja', 'nein'] as const
export type TriState = (typeof TRI_STATES)[number]

export const SORTS = {
  name: { label: 'Name', descending: false },
  manawert: { label: 'Manawert', descending: false },
  preis: { label: 'Preis', descending: true },
  hinzugefuegt: { label: 'Zuletzt hinzugefügt', descending: true },
  set: { label: 'Set', descending: false },
} as const
export type Sort = keyof typeof SORTS

/** Seltenheiten in der Reihenfolge von Scryfall. */
export const RARITIES = {
  common: 'Common', uncommon: 'Uncommon', rare: 'Rare', mythic: 'Mythic', special: 'Special', bonus: 'Bonus',
} as const

/** Alle Filter werden mit UND verknüpft. Leere Felder filtern nicht. */
export interface Filter {
  /** Schnellsuche: Name EN/DE, Set, Lagerort; jedes Wort muss vorkommen. */
  text: string
  oracleText: string
  /** Aus W, U, B, R, G; „C“ allein heißt farblos. */
  colors: string
  colorMode: ColorMode
  /** Farbidentität statt Farbe. */
  identity: boolean
  /** Typzeile (englisch); jedes Wort muss vorkommen. */
  type: string
  manaMin: number | null
  manaMax: number | null
  rarities: string[]
  /** Set-Code oder Teil des Set-Namens. */
  set: string
  locations: number[]
  freeOnly: boolean
  foil: TriState
  proxy: TriState
  languages: string[]
  priceMin: number | null
  priceMax: number | null
}

export const NO_FILTER: Filter = {
  text: '', oracleText: '', colors: '', colorMode: 'enthält', identity: false, type: '', manaMin: null, manaMax: null,
  rarities: [], set: '', locations: [], freeOnly: false, foil: 'egal', proxy: 'egal', languages: [], priceMin: null,
  priceMax: null,
}

const filled = (text: string) => text.trim() !== ''

/** Wie viele Filter außer der Schnellsuche gesetzt sind. */
export const activeCount = (f: Filter): number =>
  [
    filled(f.oracleText), f.colors !== '', filled(f.type), f.manaMin !== null || f.manaMax !== null,
    f.rarities.length > 0, filled(f.set), f.locations.length > 0, f.freeOnly, f.foil !== 'egal', f.proxy !== 'egal',
    f.languages.length > 0, f.priceMin !== null || f.priceMax !== null,
  ].filter(Boolean).length

const present = (texts: (string | null | undefined)[]): string[] => texts.filter((t): t is string => t != null)
const allows = (state: TriState, value: boolean) => state === 'egal' || (state === 'ja') === value

/** `fuzzy`: Die Schnellsuche verzeiht Tippfehler. */
export function matches(f: Filter, item: Item, fuzzy = false): boolean {
  const { entry: e, card, location } = item
  const query = search.words(f.text)
  if (query.length > 0) {
    const fields = present([e.name, e.printed_name, card?.name_de, e.set_code, e.set_name, location?.name, location?.anzeigename])
    if (!query.every((w) => (fuzzy ? search.similar(fields, w) : search.contains(fields, w)))) return false
  }
  if (filled(f.oracleText)) {
    if (!card || !search.contains(present([card.text, card.text_de]), search.normalize(f.oracleText))) return false
  }
  if (f.colors && (!card || !colorsMatch(f, f.identity ? card.farbidentitaet : card.farben))) return false
  if (filled(f.type) && (!card || !search.words(f.type).every((w) => search.contains([card.typ], w)))) return false
  if (f.manaMin !== null && (!card || card.manawert < f.manaMin)) return false
  if (f.manaMax !== null && (!card || card.manawert > f.manaMax)) return false
  if (f.rarities.length > 0 && !f.rarities.includes(e.seltenheit ?? '')) return false
  if (
    filled(f.set) &&
    e.set_code.toLowerCase() !== f.set.trim().toLowerCase() &&
    !search.normalize(e.set_name).includes(search.normalize(f.set))
  ) return false
  if (f.locations.length > 0 && !f.locations.includes(e.lagerort_id)) return false
  if (f.freeOnly && !isFree(item)) return false
  if (!allows(f.foil, e.foil) || !allows(f.proxy, e.proxy)) return false
  if (f.languages.length > 0 && !f.languages.includes(e.lang)) return false
  if (f.priceMin !== null && (e.preis === null || e.preis < f.priceMin)) return false
  if (f.priceMax !== null && (e.preis === null || e.preis > f.priceMax)) return false
  return true
}

function colorsMatch(f: Filter, cardColors: string): boolean {
  const have = [...'WUBRG'].filter((c) => cardColors.includes(c))
  if (f.colors === 'C') return have.length === 0
  const want = [...f.colors].filter((c) => c !== 'C')
  const includes = want.every((c) => have.includes(c))
  const atMost = have.every((c) => want.includes(c))
  return f.colorMode === 'genau' ? includes && atMost : f.colorMode === 'enthält' ? includes : atMost
}

/** Frei ist, was in keinem Deck steckt. */
export const isFree = (item: Item): boolean => item.location?.art !== 'deck'

/** Wert ohne Proxies; ohne Preis 0. */
export const valueOf = (item: Item): number => (item.entry.proxy ? 0 : (item.entry.preis ?? 0) * item.entry.anzahl)

export const sum = <T>(list: readonly T[], value: (item: T) => number): number => list.reduce((total, item) => total + value(item), 0)
export const quantityOf = (items: Item[]): number => sum(items, (i) => i.entry.anzahl)
export const freeQuantityOf = (items: Item[]): number => quantityOf(items.filter(isFree))

const first = (group: Group): Item => group.items[0]!
export const groupName = (group: Group): string => first(group).card?.name ?? first(group).entry.name
export const groupNameDe = (group: Group): string | null =>
  first(group).card?.name_de ?? group.items.find((i) => i.entry.printed_name)?.entry.printed_name ?? null

export function buildItems(entries: Entry[], locations: Map<number, Location>, cards: Map<string, Card>): Item[] {
  return entries.map((entry) => ({ entry, location: locations.get(entry.lagerort_id), card: cards.get(entry.oracle_id) }))
}

/** Filtert. Gibt es zur Schnellsuche keine genauen Treffer, kommen ähnliche Namen (`approximate`). */
export function filterItems(items: Item[], filter: Filter): { items: Item[]; approximate: boolean } {
  const exact = items.filter((item) => matches(filter, item))
  if (exact.length > 0 || !filled(filter.text)) return { items: exact, approximate: false }
  const close = items.filter((item) => matches(filter, item, true))
  return { items: close, approximate: close.length > 0 }
}

type Compare<T> = (a: T, b: T) => number
const order = (a: string | number, b: string | number) => (a < b ? -1 : a > b ? 1 : 0)
const byText = (a: string, b: string) => order(a.toLowerCase(), b.toLowerCase())
const manaValue = (card: Card | undefined) => card?.manawert ?? Number.MAX_SAFE_INTEGER

/** Sammlernummern wie „12“, „12a“, „★3“ in natürlicher Reihenfolge. */
function byNumber(a: string, b: string): number {
  const [x, y] = [/^\d+/.exec(a), /^\d+/.exec(b)]
  return (x && y && Number(x[0]) - Number(y[0])) || order(a, b)
}

const bySet = (a: Item, b: Item) =>
  order(a.entry.set_code, b.entry.set_code) || byNumber(a.entry.collector_number, b.entry.collector_number)

/** Bei Gleichstand immer nach Name, auch bei absteigender Sortierung. */
function sorted<T>(list: T[], compare: Compare<T>, descending: boolean, name: (item: T) => string): T[] {
  return [...list].sort((a, b) => (descending ? compare(b, a) : compare(a, b)) || byText(name(a), name(b)))
}

export function sortItems(items: Item[], sort: Sort, descending: boolean): Item[] {
  const compare: Record<Sort, Compare<Item>> = {
    name: (a, b) => byText(a.entry.name, b.entry.name),
    manawert: (a, b) => manaValue(a.card) - manaValue(b.card),
    preis: (a, b) => (a.entry.preis ?? -1) - (b.entry.preis ?? -1),
    hinzugefuegt: (a, b) => order(a.entry.hinzugefuegt, b.entry.hinzugefuegt),
    set: bySet,
  }
  return sorted(items, compare[sort], descending, (i) => i.entry.name)
}

/** Nach Karte gruppiert. Preis: teuerstes Exemplar; zuletzt hinzugefügt: neuestes Exemplar. */
export function groupItems(items: Item[], sort: Sort, descending: boolean): Group[] {
  const groups = [...Map.groupBy(items, (i) => i.entry.oracle_id)].map(([key, list]) => ({ key, items: sortItems(list, 'set', false) }))
  const price = (g: Group) => Math.max(...g.items.map((i) => i.entry.preis ?? -1))
  const added = (g: Group) => g.items.reduce((latest, i) => (i.entry.hinzugefuegt > latest ? i.entry.hinzugefuegt : latest), '')
  const compare: Record<Sort, Compare<Group>> = {
    name: (a, b) => byText(groupName(a), groupName(b)),
    manawert: (a, b) => manaValue(first(a).card) - manaValue(first(b).card),
    preis: (a, b) => price(a) - price(b),
    hinzugefuegt: (a, b) => order(added(a), added(b)),
    set: (a, b) => bySet(first(a), first(b)),
  }
  return sorted(groups, compare[sort], descending, groupName)
}

/** Wo eine Karte auf einer Deckliste steht. */
export interface DeckUse {
  deck: Deck
  section: Section
  quantity: number
  proxyPlanned: boolean
}

/** Alles zu einer Karte, unabhängig vom Druck: Daten, eigene Exemplare und Decklisten. */
export interface CardDetail {
  oracleId: string
  name: string
  card: Card | undefined
  copies: Item[]
  decks: DeckUse[]
  image: string | null
}

const SECTIONS: Section[] = ['commander', 'deck', 'kandidaten']

/** `key` ist die Oracle-ID oder, wo keine bekannt ist (Umsteck-Liste), der englische Name. */
export function cardDetail(key: string, items: Item[], cards: Map<string, Card>, decks: Deck[]): CardDetail | null {
  const same = (name: string) => name.toLowerCase() === key.toLowerCase()
  const lines = decks.flatMap((deck) => deck.zeilen.map((line) => ({ deck, line })))
  const oracleId =
    cards.has(key) || items.some((i) => i.entry.oracle_id === key) || lines.some((l) => l.line.oracle_id === key)
      ? key
      : ([...cards.values()].find((c) => same(c.name))?.oracle_id ??
        items.find((i) => same(i.entry.name))?.entry.oracle_id ??
        lines.find((l) => same(l.line.name))?.line.oracle_id)
  if (oracleId === undefined) return null

  const copies = sortItems(items.filter((i) => i.entry.oracle_id === oracleId), 'set', false)
  const uses = lines.filter((l) => l.line.oracle_id === oracleId)
  const card = cards.get(oracleId)
  return {
    oracleId,
    name: card?.name ?? copies[0]?.entry.name ?? uses[0]?.line.name ?? key,
    card,
    copies,
    decks: uses
      .map(({ deck, line }) => ({ deck, section: line.bereich, quantity: line.anzahl, proxyPlanned: line.als_proxy_geplant }))
      .sort((a, b) => order(a.deck.name, b.deck.name) || SECTIONS.indexOf(a.section) - SECTIONS.indexOf(b.section)),
    // Bild eines eigenen Exemplars, sonst des neuesten Drucks, sonst aus der Deckliste.
    image: copies.find((i) => i.entry.image_url)?.entry.image_url ?? card?.bild ?? uses.find((l) => l.line.bild)?.line.bild ?? null,
  }
}
