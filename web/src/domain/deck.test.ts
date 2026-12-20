// Dieselben Fälle wie in `DeckAnalysisTest.kt` und `ArtCropTest.kt`, dazu Adresse und Formate.
import { expect, test } from 'vitest'
import { NO_FILTER } from './collection'
import { colorKey, freePlaces, genericMana, lineGroups, lineState, manaCurve, otherDecks, subtypes, topSubtypes } from './deck'
import { DEFAULT_VIEW, readView, writeView, type View } from './filterUrl'
import { artCrop, signed } from './format'
import type { Card, Deck, DeckLine } from './types'

const line = (kosten: string, extra: Partial<DeckLine> = {}): DeckLine => ({
  oracle_id: 'o', bereich: 'deck', anzahl: 1, kategorie: null, als_proxy_geplant: false, name: 'X', kosten, typ: '', manawert: 2,
  farbidentitaet: 'WU', haupttyp: 'Creature', land: false, bild: null, ...extra,
})
const card = (farben: string) => ({ farben }) as Card

test('Farbe einer Karte für die Manakurve', () => {
  expect(colorKey(line('{1}{U}'), card('U'))).toBe('U')
  expect(colorKey(line('{W}{U}'), card('WU'))).toBe('M')
  expect(colorKey(line('{3}'), card('C'))).toBe('C')
  // Ohne Kartendaten aus den Kosten, Hybrid zählt für beide Farben.
  expect(colorKey(line('{1}{G/W}'), undefined)).toBe('M')
  expect(colorKey(line('{R}'), undefined)).toBe('R')
})

test('Untertypen beider Seiten, jeder einmal', () => {
  expect(subtypes('Legendary Creature — Human Warrior Ally')).toEqual(['Human', 'Warrior', 'Ally'])
  expect(subtypes('Legendary Creature — Human Avatar Ally // Legendary Creature — Avatar Ally')).toEqual(['Human', 'Avatar', 'Ally'])
  expect(subtypes('Instant')).toEqual([])
})

const deck = {
  zeilen: [
    line('{2}{R}', { name: 'B', bereich: 'commander', typ: 'Creature — Elf', manawert: 3 }),
    line('{9}', { name: 'A', anzahl: 2, typ: 'Creature — Elf Druid', manawert: 9 }),
    line('', { name: 'Wald', haupttyp: 'Land', land: true, manawert: 0, anzahl: 30, typ: 'Land — Forest' }),
    line('{5}', { name: 'K', bereich: 'kandidaten', typ: 'Creature — Orc' }),
  ],
} as Deck

test('Auswertung ohne Lands und Kandidaten', () => {
  const curve = manaCurve(deck, () => 'x')
  expect([curve[0]!.size, curve[3]!.get('x'), curve[7]!.get('x')]).toEqual([0, 1, 2])
  expect(genericMana(deck)).toBe(2 + 2 * 9)
  expect(topSubtypes(deck)).toEqual([['Elf', 3], ['Druid', 2]])
})

test('Deckliste in Abschnitten', () => {
  expect(lineGroups(deck.zeilen).map((g) => g.title)).toEqual(['Commander', 'Kreaturen', 'Lands', 'Kandidaten'])
})

test('Zustand einer Zeile', () => {
  expect(lineState(line(''), undefined)).toBe('da')
  expect(lineState(line('', { als_proxy_geplant: true }), undefined)).toBe('teilweise')
  expect(lineState(line(''), { name: 'X', fehlt: 1, umzustecken: 1 })).toBe('teilweise')
  expect(lineState(line(''), { name: 'X', fehlt: 1, zu_beschaffen: 1 })).toBe('fehlt')
})

test('freie Exemplare nennen jeden Lagerort einmal', () => {
  const copy = (lagerort: string) => ({ anzahl: 1, lagerort, druck: 'TST 1 en' })
  expect(freePlaces({ name: 'X', fehlt: 1, liegt_in: [copy('Bulk: A'), copy('Bulk: B'), copy('Bulk: A')] })).toBe('Bulk: A, Bulk: B')
  expect(freePlaces({ name: 'X', fehlt: 1 })).toBe('')
})

test('andere Decks mit Anzeigenamen', () => {
  const decks = [{ name: 'azula', anzeigename: 'Fire Lord Azula' }] as Deck[]
  expect(otherDecks({ name: 'X', fehlt: 1, nur_in_anderen_decks: ['Deck: azula', 'Deck: neu'] }, decks)).toBe('Fire Lord Azula, neu')
  expect(otherDecks({ name: 'X', fehlt: 1 }, decks)).toBe('')
})

test('Ansicht in die Adresse und zurück', () => {
  const view: View = {
    filter: {
      text: 'sol ring', oracleText: 'draw, then', colors: 'WR', colorMode: 'höchstens', identity: true, type: 'Dwarf', manaMin: 0,
      manaMax: 4, rarities: ['rare', 'mythic'], set: 'ltr', locations: [2, 5], freeOnly: true, foil: 'ja', proxy: 'nein',
      languages: ['de'], priceMin: 1.5, priceMax: 20,
    },
    sort: 'preis', descending: false, grouped: false,
  }
  expect(readView(new URLSearchParams(writeView(view, new URLSearchParams()).toString()))).toEqual(view)
  expect(writeView(DEFAULT_VIEW, new URLSearchParams('karte=abc&suche=alt')).toString()).toBe('karte=abc')
  expect(readView(new URLSearchParams())).toEqual(DEFAULT_VIEW)
})

test('kaputte Adresse gilt als nicht gesetzt', () => {
  const view = readView(new URLSearchParams('mw_ab=x&farbe=Q&seltenheit=toString&sortierung=constructor-ab&foil=vielleicht&lagerort=a,2'))
  expect(view.filter).toEqual({ ...NO_FILTER, locations: [2] })
  expect(view.sort).toBe('name')
})

test('Kartenbild wird zum Artwork', () => {
  expect(artCrop('https://cards.scryfall.io/normal/front/6/d/6da0.jpg?1562')).toBe('https://cards.scryfall.io/art_crop/front/6/d/6da0.jpg?1562')
  expect(artCrop('https://cards.scryfall.io/png/back/1/2/12.png?9')).toBe('https://cards.scryfall.io/art_crop/back/1/2/12.jpg?9')
  expect(artCrop(null)).toBeUndefined()
})

test('Vorzeichen', () => {
  expect([signed(2), signed(-3), signed(0)]).toEqual(['+2', '−3', '±0'])
})
