import { expect, test } from 'vitest'
import { choiceIsProxies, choiceLabel, cleanName, findPlace, searchPlaces } from './places'
import type { Location } from './types'

const place = (id: number, art: Location['art'], name: string, anzeigename?: string): Location => ({
  id, art, name, behaelter: art === 'bulk' ? 'box' : null, ...(anzeigename && { anzeigename }),
})
const PLACES = [
  place(1, 'bulk', 'Proxies'), place(2, 'bulk', 'Box 10'), place(3, 'bulk', 'Box 2'),
  place(4, 'deck', 'zwerge', 'Dáin Ironfoot'), place(5, 'deck', 'Proxies'),
]
const names = (places: Location[]) => places.map((p) => p.name)

test('Proxies steht am Ende, Zahlen sind nach Wert sortiert', () => {
  expect(names(searchPlaces(PLACES, 'bulk', ''))).toEqual(['Box 2', 'Box 10', 'Proxies'])
})

test('Suche findet technischen und angezeigten Namen', () => {
  expect(names(searchPlaces(PLACES, 'deck', 'dain'))).toEqual(['zwerge'])
  expect(names(searchPlaces(PLACES, 'deck', 'zwer'))).toEqual(['zwerge'])
  expect(names(searchPlaces(PLACES, 'bulk', 'box 1'))).toEqual(['Box 10'])
})

test('Nur der Bulk „Proxies“ ist der feste Lagerort', () => {
  expect(choiceIsProxies({ place: PLACES[0]! })).toBe(true)
  expect(choiceIsProxies({ place: PLACES[4]! })).toBe(false)
  expect(choiceIsProxies({ neu: { name: 'Kiste', behaelter: 'box' } })).toBe(false)
  expect(choiceIsProxies(null)).toBe(false)
})

test('Namen werden verglichen, wie der Server sie speichert', () => {
  expect(cleanName('  Box   2 ')).toBe('Box 2')
  expect(findPlace(PLACES, 'bulk', ' Box  2')?.id).toBe(3)
  expect(findPlace(PLACES, 'deck', 'Box 2')).toBeUndefined()
})

test('Beschriftung', () => {
  expect(choiceLabel({ place: PLACES[3]! })).toBe('Deck: Dáin Ironfoot')
  expect(choiceLabel({ neu: { name: 'Kiste', behaelter: 'ordner' } })).toBe('Bulk: Kiste')
})
