// Dieselben Fälle wie in `SearchTest.kt`.
import { expect, test } from 'vitest'
import { distance, normalize, similar, words } from './search'

test('normalisiert Akzente, Apostrophe und Sonderzeichen', () => {
  expect(normalize('Dáin Ironfoot')).toBe('dain ironfoot')
  expect(normalize("Aang's Journey")).toBe('aangs journey')
  expect(normalize('Æther Vial')).toBe('aether vial')
  expect(normalize('Eisenfuß')).toBe('eisenfuss')
  expect(normalize('Fire // Ice')).toBe('fire ice')
  expect(words('  aang’s   Journey ')).toEqual(['aangs', 'journey'])
})

test('Editierdistanz zählt Vertauschen als einen Fehler', () => {
  expect(distance('dain', 'dain')).toBe(0)
  expect(distance('dian', 'dain')).toBe(1)
  expect(distance('rhystik', 'rhystic')).toBe(1)
  expect(distance('smotering', 'smothering')).toBe(1)
  expect(distance('', 'abc')).toBe(3)
})

test('ähnliche Namen', () => {
  const texts = ['Rhystic Study', 'Smothering Tithe']
  expect(similar(texts, 'rhystik')).toBe(true)
  expect(similar(texts, 'smotering')).toBe(true)
  expect(similar(texts, 'rhys')).toBe(true) // Anfang genau
  expect(similar(texts, 'rhyz')).toBe(true) // Anfang mit einem Fehler
  expect(similar(texts, 'sol')).toBe(false) // kurze Wörter müssen stimmen
  expect(similar(texts, 'counterspell')).toBe(false)
})
