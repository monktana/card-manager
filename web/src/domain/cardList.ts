// Eine eingefügte Liste den Einträgen der Sammlung zuordnen.

import type { Item } from './collection'
import { normalize } from './search'

export interface ListLine {
  text: string
  name: string
  set?: string
  number?: string
  lang?: string
  foil: boolean
  /** Fehlt, wenn die Zeile keine Anzahl nennt. */
  count?: number
}

export interface ListMatch {
  line: ListLine
  /** Ein Treffer ist eindeutig, mehrere muss der Nutzer entscheiden. */
  items: Item[]
  /** Warum nichts passt. */
  reason?: string
}

const SET = '[A-Za-z0-9]{2,6}'
const NUMBER = '[0-9A-Za-z★†-]*\\d[0-9A-Za-z★†-]*'
/** „Angelic Gift (M20 5 de)“, danach darf noch etwas stehen. */
const TOGETHER = new RegExp(`^(.+?)\\s*\\((${SET})\\s+(${NUMBER})(?:\\s+([A-Za-z]{2}))?\\)(.*)$`)
/** „Lightning Bolt (M11) 149“, das Format von sammlung.txt. */
const APART = new RegExp(`^(.+?)\\s*\\((${SET})\\)\\s+(${NUMBER})(?=\\s|$|,)(.*)$`)
const FOIL = /\*F\*|\bfoil\b/i

/** Eine Zeile, oder `null` für Leerzeilen und Überschriften. */
export function parseLine(raw: string): ListLine | null {
  const text = raw.trim()
  if (!text || text.startsWith('#')) return null
  // Aufzählung, Kästchen und Anzahl am Anfang.
  const rest = text.replace(/^[-*•]\s+/, '').replace(/^\[[ xX]?\]\s*/, '')
  const counted = /^(\d{1,4})\s*[x×]?\s+(.+)$/.exec(rest)
  const body = counted ? counted[2]! : rest
  const count = counted ? { count: Number(counted[1]) } : {}
  const together = TOGETHER.exec(body)
  if (together) {
    const [, name, set, number, lang, tail] = together
    return { text, name: name!, set: set!.toLowerCase(), number: number!, ...(lang && { lang: lang.toLowerCase() }), foil: FOIL.test(tail!), ...count }
  }
  const apart = APART.exec(body)
  if (apart) {
    const [, name, set, number, tail] = apart
    return { text, name: name!, set: set!.toLowerCase(), number: number!, foil: FOIL.test(tail!), ...count }
  }
  return { text, name: body.replace(/\s*\*F\*\s*$/i, ''), foil: /\*F\*\s*$/i.test(body), ...count }
}

export const parseList = (text: string): ListLine[] => text.split(/\r?\n/).flatMap((line) => parseLine(line) ?? [])

const namesOf = ({ entry, card }: Item): string[] =>
  [entry.name, entry.printed_name, card?.name_de].flatMap((name) => (name ? [name, ...name.split(' // ')] : [])).map(normalize)

/** Sucht zu jeder Zeile die Einträge. `placeId`: nur in diesem Lagerort. */
export function matchList(lines: ListLine[], items: Item[], placeId: number | null): ListMatch[] {
  const offered = placeId === null ? items : items.filter((i) => i.entry.lagerort_id === placeId)
  const byName = new Map<string, Item[]>()
  const byPrinting = new Map<string, Item[]>()
  const add = (map: Map<string, Item[]>, key: string, item: Item) => {
    const list = map.get(key)
    if (list) list.push(item)
    else map.set(key, [item])
  }
  for (const item of offered) {
    for (const name of new Set(namesOf(item))) add(byName, name, item)
    add(byPrinting, `${item.entry.set_code.toLowerCase()} ${item.entry.collector_number.toLowerCase()}`, item)
  }
  return lines.map((line): ListMatch => {
    const named = byName.get(normalize(line.name)) ?? []
    let found = named
    if (line.set !== undefined) {
      const printed = byPrinting.get(`${line.set} ${line.number!.toLowerCase()}`) ?? []
      found = printed.filter((i) => named.includes(i))
      const other = printed[0]
      if (found.length === 0) {
        return {
          line, items: [],
          reason: other ? `${line.set.toUpperCase()} ${line.number} ist „${other.entry.name}“.`
            : named.length > 0 ? 'Nur andere Druckversionen vorhanden.' : 'Nicht gefunden.',
        }
      }
    }
    if (line.lang !== undefined) {
      const languages = [...new Set(found.map((i) => i.entry.lang.toUpperCase()))]
      found = found.filter((i) => i.entry.lang === line.lang)
      if (found.length === 0) return { line, items: [], reason: languages.length > 0 ? `Nur auf ${languages.join(', ')} vorhanden.` : 'Nicht gefunden.' }
    }
    if (line.foil) {
      const foils = found.filter((i) => i.entry.foil)
      if (foils.length === 0) return { line, items: [], reason: found.length > 0 ? 'Nur ohne Foil vorhanden.' : 'Nicht gefunden.' }
      found = foils
    }
    return found.length === 0 ? { line, items: [], reason: 'Nicht gefunden.' } : { line, items: found }
  })
}

/** Neue Anzahl je Eintrag. Nennen mehrere Zeilen denselben Eintrag, zählt die Summe. Zeilen ohne Anzahl bleiben weg. */
export function countsFrom(chosen: { line: ListLine; item: Item }[]): Map<number, number> {
  const counts = new Map<number, number>()
  for (const { line, item } of chosen) {
    if (line.count !== undefined) counts.set(item.entry.id, (counts.get(item.entry.id) ?? 0) + line.count)
  }
  return counts
}
