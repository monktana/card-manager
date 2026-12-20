// Dieselben Daten und Fälle wie in `CollectionQueryTest.kt`.
import { expect, test } from 'vitest'
import {
  activeCount, buildItems, cardDetail, filterItems, freeQuantityOf, groupItems, groupName, groupNameDe, matches, NO_FILTER,
  quantityOf, sortItems, sum, valueOf, type Filter,
} from './collection'
import type { Card, Deck, Entry, Location, Section } from './types'

const deck: Location = { id: 1, art: 'deck', name: 'zwerge', behaelter: null }
const box: Location = { id: 2, art: 'bulk', name: 'Box 1', behaelter: 'box' }
const other: Location = { id: 3, art: 'bulk', name: 'Ordner', behaelter: 'ordner' }

const card = (oracle_id: string, name: string, farben: string, extra: Partial<Card> = {}): Card => ({
  oracle_id, name, name_de: null, kosten: '', typ: 'Instant', manawert: 2, farben, farbidentitaet: farben, haupttyp: 'Instant',
  text: 'Draw a card.', text_de: null, werte: null, bild: null, preis_ab: null, ...extra,
})
const cards = [
  card('boros', 'Boros Charm', 'WR'),
  card('ring', 'Sol Ring', 'C', { typ: 'Artifact', manawert: 1 }),
  card('dain', 'Dáin Ironfoot', 'R', {
    typ: 'Legendary Creature — Dwarf Warrior', manawert: 3, name_de: 'Dáin Eisenfuß', text_de: 'Ziehe eine Karte.',
  }),
  card('signet', 'Boros Signet', 'C', { farbidentitaet: 'WR', typ: 'Artifact' }),
]
const cardMap = new Map(cards.map((c) => [c.oracle_id, c]))

const entry = (id: number, oracle_id: string, name: string, lagerort_id: number, extra: Partial<Entry> = {}): Entry => ({
  id, scryfall_id: `s${id}`, oracle_id, name, printed_name: null, set_code: 'tst', set_name: 'Test Set', collector_number: '1',
  lang: 'en', image_url: null, foil: false, proxy: false, lagerort_id, anzahl: 1, hinzugefuegt: `2026-01-0${id}`,
  seltenheit: 'rare', preis: null, ...extra,
})
const items = buildItems(
  [
    entry(1, 'boros', 'Boros Charm', 2, { preis: 1, foil: true, collector_number: '10' }),
    entry(2, 'ring', 'Sol Ring', 1, { preis: 1.5, anzahl: 2, collector_number: '2' }),
    entry(3, 'ring', 'Sol Ring', 3, { preis: 1.5, proxy: true, collector_number: '2' }),
    entry(4, 'dain', 'Dáin Ironfoot', 1, { preis: 2.5, lang: 'de', seltenheit: 'mythic' }),
    entry(5, 'signet', 'Boros Signet', 2),
  ],
  new Map([deck, box, other].map((l) => [l.id, l])),
  cardMap,
)

const ids = (filter: Partial<Filter>, fuzzy = false) =>
  items.filter((i) => matches({ ...NO_FILTER, ...filter }, i, fuzzy)).map((i) => i.entry.id)

test('Schnellsuche findet deutsche Namen und Lagerorte', () => {
  expect(ids({ text: 'eisenfuß' })).toEqual([4])
  expect(ids({ text: 'box' })).toEqual([1, 5])
  expect(ids({ text: 'boros box' })).toEqual([1, 5])
})

test('Schnellsuche ignoriert Akzente und verzeiht Tippfehler nur auf Wunsch', () => {
  expect(ids({ text: 'Dain' })).toEqual([4])
  expect(ids({ text: 'eisenfuss' })).toEqual([4])
  expect(ids({ text: 'Dian' })).toEqual([])
  expect(ids({ text: 'Dian' }, true)).toEqual([4])
  expect(ids({ text: 'sol rnig' }, true)).toEqual([2, 3])
})

test('ohne genaue Treffer kommen ähnliche', () => {
  const close = filterItems(items, { ...NO_FILTER, text: 'Dian' })
  expect([close.approximate, close.items.map((i) => i.entry.id)]).toEqual([true, [4]])
  expect(filterItems(items, { ...NO_FILTER, text: 'Dain' }).approximate).toBe(false)
  expect(filterItems(items, { ...NO_FILTER, text: 'quatschwort' })).toEqual({ items: [], approximate: false })
})

test('Farben genau, enthält, höchstens und Identität', () => {
  expect(ids({ colors: 'WR', colorMode: 'genau' })).toEqual([1])
  expect(ids({ colors: 'R', colorMode: 'enthält' })).toEqual([1, 4])
  expect(ids({ colors: 'R', colorMode: 'höchstens' })).toEqual([2, 3, 4, 5])
  expect(ids({ colors: 'C' })).toEqual([2, 3, 5])
  expect(ids({ colors: 'WR', colorMode: 'genau', identity: true })).toEqual([1, 5])
})

test('Typ, Manawert, Text und Seltenheit', () => {
  expect(ids({ type: 'legendary dwarf' })).toEqual([4])
  expect(ids({ manaMin: 2 })).toEqual([1, 4, 5])
  expect(ids({ manaMax: 1 })).toEqual([2, 3])
  expect(ids({ oracleText: 'ziehe' })).toEqual([4])
  expect(ids({ rarities: ['mythic'] })).toEqual([4])
})

test('Lagerort, frei, Foil, Proxy, Sprache, Preis, Set', () => {
  expect(ids({ locations: [box.id] })).toEqual([1, 5])
  expect(ids({ freeOnly: true })).toEqual([1, 3, 5])
  expect(ids({ foil: 'ja' })).toEqual([1])
  expect(ids({ proxy: 'nein' })).toEqual([1, 2, 4, 5])
  expect(ids({ languages: ['de'] })).toEqual([4])
  expect(ids({ priceMin: 1.5 })).toEqual([2, 3, 4])
  expect(ids({ priceMax: 1.2 })).toEqual([1])
  expect(ids({ set: 'TST' })).toHaveLength(5)
  expect(ids({ set: 'anderes' })).toEqual([])
})

test('alle Filter zusammen mit UND', () => {
  const filter: Filter = { ...NO_FILTER, colors: 'C', proxy: 'nein', freeOnly: true }
  expect(ids(filter)).toEqual([5])
  expect(activeCount(filter)).toBe(3)
  expect(matches(NO_FILTER, items[0]!)).toBe(true)
  expect(matches({ ...NO_FILTER, type: 'Artifact' }, { ...items[0]!, card: undefined })).toBe(false)
})

test('Wert ohne Proxies', () => {
  expect(sum(items, valueOf)).toBeCloseTo(1 + 3 + 2.5)
})

test('Sortierung nach Preis, Manawert und Set', () => {
  expect(sortItems(items, 'preis', true).map((i) => i.entry.id)).toEqual([4, 2, 3, 1, 5])
  expect(sortItems(items, 'manawert', false).map((i) => i.entry.id)).toEqual([2, 3, 1, 5, 4])
  expect(sortItems(items, 'set', false).map((i) => i.entry.collector_number)).toEqual(['1', '1', '2', '2', '10'])
})

test('nach Karte gruppiert', () => {
  const groups = groupItems(items, 'name', false)
  expect(groups.map(groupName)).toEqual(['Boros Charm', 'Boros Signet', 'Dáin Ironfoot', 'Sol Ring'])
  const ring = groups.at(-1)!.items
  expect([quantityOf(ring), sum(ring, valueOf), freeQuantityOf(ring)]).toEqual([3, 3, 1])
  expect(groupNameDe(groups[2]!)).toBe('Dáin Eisenfuß')
  expect(groupName(groupItems(items, 'hinzugefuegt', true)[0]!)).toBe('Boros Signet')
})

const line = (oracle_id: string, bereich: Section) => ({
  oracle_id, bereich, anzahl: 1, kategorie: null, als_proxy_geplant: oracle_id === 'bolt', name: oracle_id[0]!.toUpperCase() + oracle_id.slice(1),
  kosten: '', typ: '', manawert: 1, farbidentitaet: 'R', haupttyp: 'Instant', land: false, bild: `https://example/${oracle_id}.jpg`,
})
const decks = [
  { name: 'zwerge', gebaut: true, zeilen: [line('dain', 'commander'), line('ring', 'deck'), line('bolt', 'deck')] },
  { name: 'idee', gebaut: false, zeilen: [line('ring', 'kandidaten')] },
] as Deck[]

test('Kartendetail mit Exemplaren und Decklisten', () => {
  const detail = cardDetail('ring', items, cardMap, decks)!
  expect(detail.name).toBe('Sol Ring')
  expect(detail.copies.map((i) => i.entry.id)).toEqual([2, 3])
  expect(detail.decks.map((d) => [d.deck.name, d.section])).toEqual([['idee', 'kandidaten'], ['zwerge', 'deck']])
})

test('Kartendetail über den Namen, etwa aus der Umsteck-Liste', () => {
  expect(cardDetail('Dáin Ironfoot', items, cardMap, decks)!.oracleId).toBe('dain')
})

test('Karte nur auf einer Deckliste und unbekannte Karte', () => {
  const bolt = cardDetail('bolt', items, cardMap, decks)!
  expect([bolt.copies, bolt.image, bolt.decks[0]!.proxyPlanned]).toEqual([[], 'https://example/bolt.jpg', true])
  expect(cardDetail('Unbekannt', items, cardMap, decks)).toBeNull()
})
