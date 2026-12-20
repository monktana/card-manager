import { expect, test } from 'vitest'
import { countsFrom, matchList, parseLine, parseList } from './cardList'
import { buildItems } from './collection'
import type { Entry, Location } from './types'

const entry = (id: number, name: string, set_code: string, collector_number: string, extra: Partial<Entry> = {}): Entry => ({
  id, scryfall_id: `s${id}`, oracle_id: name, name, printed_name: null, set_code, set_name: 'Test', collector_number,
  lang: 'en', image_url: null, foil: false, proxy: false, lagerort_id: 1, anzahl: 1, hinzugefuegt: '', seltenheit: null, preis: null, ...extra,
})
const PLACES = new Map<number, Location>([1, 2].map((id) => [id, { id, art: 'bulk', name: `Box ${id}`, behaelter: 'box' }]))
const ITEMS = buildItems([
  entry(1, 'Angelic Gift', 'm20', '5', { lang: 'de', printed_name: 'Engelsgabe' }),
  entry(2, 'Lightning Bolt', 'm11', '149'),
  entry(3, 'Lightning Bolt', 'm11', '149', { foil: true }),
  entry(4, 'Lightning Bolt', 'm11', '149', { lagerort_id: 2 }),
  entry(5, 'An Unexpected Party // At the Door', 'hob', '29', { lang: 'de' }),
  entry(6, 'Sol Ring', 'cmm', '400'),
], PLACES, new Map())
const ids = (text: string, place: number | null = null) => matchList(parseList(text), ITEMS, place)[0]!.items.map((i) => i.entry.id)
const reason = (text: string) => matchList(parseList(text), ITEMS, null)[0]!.reason

test('liest beide Schreibweisen, Kästchen und Anzahl', () => {
  expect(parseLine('- [ ] Angelic Gift (M20 5 de)')).toMatchObject({ name: 'Angelic Gift', set: 'm20', number: '5', lang: 'de', foil: false })
  expect(parseLine('- [ ] Angelic Gift (M20 5 de)')!.count).toBeUndefined()
  expect(parseLine('1 Lightning Bolt (M11) 149')).toMatchObject({ name: 'Lightning Bolt', set: 'm11', number: '149', count: 1 })
  expect(parseLine('3x Sol Ring')).toMatchObject({ name: 'Sol Ring', count: 3 })
  expect(parseLine('2 Lightning Bolt (M11) 149 *F*')).toMatchObject({ foil: true, count: 2 })
  expect(parseLine('- [ ] Loyal Tutor (FRA 14 en), Box 1, 12.12.')).toMatchObject({ name: 'Loyal Tutor', number: '14', lang: 'en' })
  expect(parseLine('1 Karte (PLST) M11-149')).toMatchObject({ set: 'plst', number: 'M11-149' })
})

test('überspringt Leerzeilen und Überschriften', () => {
  expect(parseList('# Titel\n\n#! Bulk: Box 1\n1 Sol Ring\r\n')).toHaveLength(1)
})

test('findet eindeutige Einträge, auch deutsch und nach einer Seite', () => {
  expect(ids('Angelic Gift (M20 5 de)')).toEqual([1])
  expect(ids('engelsgabe')).toEqual([1])
  expect(ids('An Unexpected Party (HOB 29 de)')).toEqual([5])
  expect(ids('An Unexpected Party // At the Door (HOB) 29')).toEqual([5])
})

test('mehrdeutige Zeilen liefern alle Möglichkeiten, der Lagerort grenzt ein', () => {
  expect(ids('1 Lightning Bolt (M11) 149')).toEqual([2, 3, 4])
  expect(ids('1 Lightning Bolt (M11) 149 *F*')).toEqual([3])
  expect(ids('1 Lightning Bolt (M11) 149', 2)).toEqual([4])
})

test('nennt, warum nichts passt', () => {
  expect(reason('Gibt es nicht')).toBe('Nicht gefunden.')
  expect(reason('Angelic Gift (M20 5 en)')).toBe('Nur auf DE vorhanden.')
  expect(reason('Sol Ring (M11) 1')).toBe('Nur andere Druckversionen vorhanden.')
  expect(reason('Sol Ring (M11) 149')).toBe('M11 149 ist „Lightning Bolt“.')
  expect(reason('Sol Ring *F*')).toBe('Nur ohne Foil vorhanden.')
})

test('Anzahl aus der Liste, gleiche Einträge werden addiert', () => {
  const lines = parseList('2 Sol Ring\n1 Sol Ring (CMM) 400\nAngelic Gift')
  const chosen = matchList(lines, ITEMS, null).map(({ line, items }) => ({ line, item: items[0]! }))
  expect([...countsFrom(chosen)]).toEqual([[6, 3]])
})
