import { expect, test } from 'vitest'
import { buildItems } from './collection'
import { balance, deckEffects, describeChange, linesOf, readStaged, stage, targetsOf, writeStaged, type Change, type Staged } from './staging'
import type { Deck, Entry, Location } from './types'

const PLACES = new Map<number, Location>([
  [1, { id: 1, art: 'deck', name: 'zwerge', behaelter: null, anzeigename: 'Dáin' }],
  [2, { id: 2, art: 'bulk', name: 'Box 1', behaelter: 'box' }],
  [3, { id: 3, art: 'bulk', name: 'Ordner', behaelter: 'ordner' }],
])
const entry = (id: number, name: string, lagerort_id: number, anzahl: number, extra: Partial<Entry> = {}): Entry => ({
  id, scryfall_id: `s${id}`, oracle_id: name, name, printed_name: null, set_code: 'tst', set_name: 'Test', collector_number: '1',
  lang: 'en', image_url: null, foil: false, proxy: false, lagerort_id, anzahl, hinzugefuegt: '', seltenheit: null, preis: null, ...extra,
})
const RING = entry(1, 'Sol Ring', 2, 3)
const DAIN = entry(2, 'Dáin Ironfoot', 1, 1)
const MOUNTAIN = entry(3, 'Mountain', 1, 4)
const items = (list: Entry[]) => buildItems(list, PLACES, new Map())
const staged = (e: Entry, change: Change): Staged => stage(e, change)!

test('Vorgemerkt wird nur, was sich ändert', () => {
  expect(stage(RING, {})).toBeNull()
  expect(stage(RING, { anzahl: 3, foil: false, nach: { lagerort_id: 2 }, sprache: { lang: 'en' } })).toBeNull()
  expect(staged(RING, { anzahl: 3, foil: true }).aenderung).toEqual({ foil: true })
})

test('Wer löscht, ändert sonst nichts', () => {
  expect(staged(RING, { anzahl: 0, foil: true, nach: { lagerort_id: 3 } }).aenderung).toEqual({ anzahl: 0 })
  expect(staged(RING, { anzahl: -2 }).aenderung).toEqual({ anzahl: 0 })
  expect(targetsOf(staged(RING, { anzahl: 0 }))).toEqual([])
})

test('Ein Teil wird verschoben, Foil gilt für alle Exemplare', () => {
  const s = staged(RING, { anzahl: 4, foil: true, nach: { lagerort_id: 3, teil: 1 } })
  expect(targetsOf(s)).toEqual([
    { anzahl: 3, foil: true, proxy: false, lagerort_id: 2, scryfall_id: 's1' },
    { anzahl: 1, foil: true, proxy: false, lagerort_id: 3, scryfall_id: 's1' },
  ])
  expect(describeChange(s, PLACES)).toBe('3 → 4 · 1 nach Bulk: Ordner · Foil')
})

test('Ein Teil, der alle Exemplare umfasst, ist keiner', () => {
  const s = staged(RING, { anzahl: 1, nach: { lagerort_id: 3, teil: 2 } })
  expect(s.aenderung.nach).toEqual({ lagerort_id: 3 })
  expect(targetsOf(s)).toHaveLength(1)
})

test('Probleme stehen vorn und sind benannt', () => {
  const map = new Map([
    [1, staged(RING, { anzahl: 1 })],
    [2, staged(DAIN, { sprache: { lang: 'de' } })],
    [3, staged(MOUNTAIN, { nach: { lagerort_id: 99 } })],
    [4, staged(entry(4, 'Weg', 2, 1), { foil: true })],
  ])
  const problems = (list: Entry[]) => Object.fromEntries(linesOf(map, items(list), PLACES).map((l) => [l.id, l.problem]))
  expect(problems([RING, DAIN, MOUNTAIN])).toEqual({
    1: null, 2: 'Diese Druckversion gibt es nicht auf DE.', 3: 'Den Ziel-Lagerort gibt es nicht mehr.', 4: 'Diesen Eintrag gibt es nicht mehr.',
  })
  expect(linesOf(map, items([RING, DAIN, MOUNTAIN]), PLACES).at(-1)!.id).toBe(1)
  expect(problems([{ ...RING, anzahl: 2 }, DAIN, MOUNTAIN])[1]).toContain('seit dem Vormerken geändert')
  // Der Server kann die Nummer eines gelöschten Eintrags neu vergeben.
  expect(problems([entry(1, 'Andere Karte', 2, 3), DAIN, MOUNTAIN])[1]).toContain('nicht mehr')
})

test('Übersicht: Summe der Exemplare und betroffene Decks', () => {
  const more = entry(5, 'Mountain', 2, 2)
  const map = new Map([
    [1, staged(RING, { anzahl: 2, nach: { lagerort_id: 1, teil: 1 } })],
    [2, staged(DAIN, { nach: { lagerort_id: 2 } })],
    // Vier hinaus, zwei hinein: zusammen zwei hinaus.
    [3, staged(MOUNTAIN, { nach: { lagerort_id: 2 } })],
    [5, staged(more, { nach: { lagerort_id: 1 } })],
  ])
  const lines = linesOf(map, items([RING, DAIN, MOUNTAIN, more]), PLACES)
  const deck = { lagerort_id: 1, zeilen: [{ oracle_id: 'Dáin Ironfoot', bereich: 'commander' }] } as unknown as Deck
  expect(balance(lines)).toBe(-1)
  expect(deckEffects(lines, PLACES, [deck])).toEqual([{
    place: PLACES.get(1),
    in: [{ name: 'Sol Ring', count: 1 }],
    out: [{ name: 'Dáin Ironfoot', count: 1, commander: true }, { name: 'Mountain', count: 2, commander: false }],
  }])
})

test('Bleibt das Deck gleich, steht es nicht in der Übersicht', () => {
  const lines = linesOf(new Map([[3, staged(MOUNTAIN, { foil: true })]]), items([MOUNTAIN]), PLACES)
  expect(deckEffects(lines, PLACES, [])).toEqual([])
})

test('Speichern im Browser und wieder lesen', () => {
  const map = new Map([[1, staged(RING, { anzahl: 1 })]])
  expect(readStaged(writeStaged(map))).toEqual(map)
  expect(readStaged(null).size).toBe(0)
  expect(readStaged('kaputt').size).toBe(0)
  expect(readStaged('{"a":1}').size).toBe(0)
})
