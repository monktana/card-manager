// Suche, die Akzente, Groß-/Kleinschreibung und Satzzeichen ignoriert und auf Wunsch Tippfehler verzeiht.
// Dieselben Regeln wie `Search.kt` in der App. Änderungen immer an beiden Stellen (ADR 0003).

const cache = new Map<string, string>()

/** „Dáin's Forge“ → „dains forge“, „Straße“ → „strasse“, „Æther“ → „aether“. */
export function normalize(text: string): string {
  const known = cache.get(text)
  if (known !== undefined) return known
  const result = text
    .toLowerCase()
    .replaceAll('ß', 'ss').replaceAll('æ', 'ae').replaceAll('œ', 'oe').replaceAll('ø', 'o')
    // Apostrophe verbinden („Aang's“ → „aangs“), andere Zeichen trennen Wörter.
    .replace(/['’]/g, '')
    .normalize('NFD')
    .replace(/\p{Mn}+/gu, '')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim()
  // Namen und Texte wiederholen sich bei jedem Tastendruck. Die Grenze hält Eingaben im Zaum.
  if (cache.size > 20_000) cache.clear()
  cache.set(text, result)
  return result
}

export const words = (text: string): string[] => normalize(text).split(' ').filter(Boolean)

/** Kommt `word` (normalisiert) in einem der Texte vor? */
export const contains = (texts: string[], word: string): boolean => texts.some((text) => normalize(text).includes(word))

/**
 * Wie `contains`, aber mit Tippfehlern: Ein Wort des Textes (oder sein Anfang) darf sich um wenige Buchstaben
 * unterscheiden. Bis 3 Buchstaben muss alles stimmen, bis 7 ist ein Fehler erlaubt, darüber zwei.
 */
export function similar(texts: string[], word: string): boolean {
  if (contains(texts, word)) return true
  if (word.length <= 3) return false
  const allowed = word.length <= 7 ? 1 : 2
  return texts.some((text) =>
    words(text).some(
      (w) => distance(word, w) <= allowed || (w.length > word.length && distance(word, w.slice(0, word.length)) <= allowed),
    ),
  )
}

/** Editierdistanz mit Vertauschen benachbarter Buchstaben („Dian“ ↔ „Dain“ ist 1). */
export function distance(a: string, b: string): number {
  if (a === b) return 0
  let before: number[] = []
  let previous = Array.from({ length: b.length + 1 }, (_, j) => j)
  for (let i = 1; i <= a.length; i++) {
    const row = [i]
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1
      let best = Math.min(previous[j]! + 1, row[j - 1]! + 1, previous[j - 1]! + cost)
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) best = Math.min(best, before[j - 2]! + 1)
      row.push(best)
    }
    before = previous
    previous = row
  }
  return previous[b.length]!
}
