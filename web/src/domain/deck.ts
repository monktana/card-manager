// Was die Deck-Ansichten aus den Daten des Servers ableiten. Regeln wie `DecksScreen.kt` und `DeckAnalysisView.kt`.

import { sum } from './collection'
import type { Card, Deck, DeckLine, MissingCard } from './types'

/** Reihenfolge und deutsche Namen der Haupttypen, wie der Server sie liefert. */
export const TYPE_LABELS: Record<string, string> = {
  Creature: 'Kreaturen', Planeswalker: 'Planeswalker', Battle: 'Schlachten', Instant: 'Spontanzauber',
  Sorcery: 'Hexereien', Artifact: 'Artefakte', Enchantment: 'Verzauberungen', Other: 'Sonstige', Land: 'Lands',
}

export const COLOR_LABELS: Record<string, string> = {
  W: 'Weiß', U: 'Blau', B: 'Schwarz', R: 'Rot', G: 'Grün', C: 'Farblos', M: 'Mehrfarbig',
}

export const symbolsIn = (text: string): string[] => [...text.matchAll(/\{([^}]+)\}/g)].map((m) => m[1]!)

export const commandersOf = (deck: Deck): DeckLine[] => deck.zeilen.filter((l) => l.bereich === 'commander')
export const inDeck = (deck: Deck): DeckLine[] => deck.zeilen.filter((l) => l.bereich !== 'kandidaten')

/** Farbidentität aller Commander in WUBRG-Reihenfolge, „C“ für farblos. */
export function identityOf(deck: Deck): string {
  const all = commandersOf(deck).map((l) => l.farbidentitaet).join('')
  return [...'WUBRG'].filter((c) => all.includes(c)).join('') || 'C'
}

export type CountState = 'da' | 'teilweise' | 'fehlt'

/** Zustand einer Zeile: fehlt ganz, liegt frei woanders (oder ist als Proxy geplant), ist da. */
export function lineState(line: DeckLine, missing: MissingCard | undefined): CountState {
  if (!missing) return line.als_proxy_geplant ? 'teilweise' : 'da'
  return (missing.zu_beschaffen ?? 0) > 0 ? 'fehlt' : 'teilweise'
}

/** Wo freie Exemplare einer fehlenden Karte liegen, jeder Lagerort einmal. */
export const freePlaces = (missing: MissingCard): string => [...new Set(missing.liegt_in?.map((copy) => copy.lagerort))].join(', ')

/** Anzeigenamen der Decks, in denen eine fehlende Karte steckt. Der Server nennt sie „Deck: <technischer Name>“. */
export const otherDecks = (missing: MissingCard, decks: Deck[]): string =>
  (missing.nur_in_anderen_decks ?? [])
    .map((label) => label.replace(/^Deck: /, ''))
    .map((name) => decks.find((d) => d.name === name)?.anzeigename ?? name)
    .join(', ')

export const missingCount = (deck: Deck): number => sum(deck.fehlende_karten, (m) => m.fehlt)
export const proxyCount = (deck: Deck): number => sum(inDeck(deck).filter((l) => l.als_proxy_geplant), (l) => l.anzahl)
export const openCount = (deck: Deck): number =>
  deck.fehlende_karten.length + deck.ueberzaehlig_im_lagerort.length + deck.geplante_tausche.length + deck.umstecken.length

/** Was an einem Deck offen ist, in einer Zeile. Leer, wenn alles stimmt. */
export function statusLine(deck: Deck): string {
  const buy = sum(deck.fehlende_karten, (m) => m.zu_beschaffen ?? 0)
  const move = sum(deck.fehlende_karten, (m) => m.umzustecken ?? 0)
  return [buy && `${buy} fehlen`, move && `${move} umstecken`, deck.umstecken.length && `${deck.umstecken.length} offen`]
    .filter(Boolean)
    .join(' · ')
}

export interface LineGroup {
  title: string
  lines: DeckLine[]
}

/** Die Deckliste in Abschnitten: Commander, Haupttypen, Kandidaten. Leere entfallen. */
export function lineGroups(lines: DeckLine[]): LineGroup[] {
  const main = lines.filter((l) => l.bereich === 'deck')
  return [
    { title: 'Commander', lines: lines.filter((l) => l.bereich === 'commander') },
    ...Object.entries(TYPE_LABELS).map(([type, title]) => ({ title, lines: main.filter((l) => l.haupttyp === type) })),
    { title: 'Weitere', lines: main.filter((l) => !(l.haupttyp in TYPE_LABELS)) },
    { title: 'Kandidaten', lines: lines.filter((l) => l.bereich === 'kandidaten') },
  ]
    .filter((group) => group.lines.length > 0)
    .map((group) => ({ ...group, lines: group.lines.toSorted((a, b) => (a.name < b.name ? -1 : 1)) }))
}

/** Farbe einer Karte für die Manakurve: eine Farbe, „M“ für mehrfarbig, „C“ für farblos. */
export function colorKey(line: DeckLine, card: Card | undefined): string {
  const colors = [...'WUBRG'].filter((c) => (card?.farben ?? symbolsIn(line.kosten).join('')).includes(c))
  return colors.length === 0 ? 'C' : colors.length === 1 ? colors[0]! : 'M'
}

/** Nichtlands je Manawert (7 steht für 7+) und Schlüssel (Farbe oder Haupttyp). */
export function manaCurve(deck: Deck, key: (line: DeckLine) => string): Map<string, number>[] {
  const curve = Array.from({ length: 8 }, () => new Map<string, number>())
  for (const line of inDeck(deck).filter((l) => !l.land)) {
    const bucket = curve[Math.min(line.manawert, 7)]!
    bucket.set(key(line), (bucket.get(key(line)) ?? 0) + line.anzahl)
  }
  return curve
}

/** Generisches Mana in den Kosten aller Nichtlands. */
export const genericMana = (deck: Deck): number =>
  sum(inDeck(deck).filter((l) => !l.land), (l) => l.anzahl * sum(symbolsIn(l.kosten), (s) => (/^\d+$/.test(s) ? Number(s) : 0)))

/** „Legendary Creature — Human Warrior Ally // …“ → Human, Warrior, Ally (jeder Untertyp einmal je Karte). */
export const subtypes = (type: string): string[] => [
  ...new Set(type.split(' // ').flatMap((face) => (face.split(' — ')[1] ?? '').split(' ').filter(Boolean))),
]

/** Untertypen der Nichtlands, die fünf häufigsten und der Rest. */
export function topSubtypes(deck: Deck): [string, number][] {
  const counts = new Map<string, number>()
  for (const line of inDeck(deck).filter((l) => !l.land)) {
    for (const type of subtypes(line.typ)) counts.set(type, (counts.get(type) ?? 0) + line.anzahl)
  }
  const all = [...counts].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))
  const rest = sum(all.slice(5), ([, n]) => n)
  return rest > 0 ? [...all.slice(0, 5), ['Andere', rest]] : all.slice(0, 5)
}
