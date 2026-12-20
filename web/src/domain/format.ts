import type { Location } from './types'

const EURO = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' })
const MOMENT = new Intl.DateTimeFormat('de-DE', { dateStyle: 'medium', timeStyle: 'short' })
const TIME = new Intl.DateTimeFormat('de-DE', { timeStyle: 'short' })
const SECONDS = new Intl.DateTimeFormat('de-DE', { timeStyle: 'medium' })

export const euro = (value: number): string => EURO.format(value)
const counted = (one: string, many: string) => (count: number): string => `${count.toLocaleString('de-DE')} ${count === 1 ? one : many}`
export const cardCount = counted('Karte', 'Karten')
export const entryCount = counted('Eintrag', 'Einträge')
export const signed = (value: number): string => (value > 0 ? `+${value}` : value < 0 ? `−${-value}` : '±0')

const format = (formatter: Intl.DateTimeFormat) => (text: string) => {
  const date = new Date(text)
  return Number.isNaN(date.getTime()) ? text : formatter.format(date)
}
export const moment = format(MOMENT)
export const clock = format(TIME)
export const clockSeconds = format(SECONDS)

/**
 * Nur das Artwork einer Karte. Scryfall legt es unter demselben Pfad ab wie das Kartenbild,
 * statt „normal“ heißt der Ordner „art_crop“.
 */
export const artCrop = (url: string | null | undefined): string | undefined =>
  url?.replace(/\/(normal|large|small|png|border_crop)\//, '/art_crop/').replace(/\.png(\?|$)/, '.jpg$1')

/** Wie ein Lagerort heißt: bei Decks der Anzeigename. */
export const placeName = (place: Location): string => place.anzeigename ?? place.name
export const placeLabel = (place: Location): string => `${place.art === 'deck' ? 'Deck' : 'Bulk'}: ${placeName(place)}`
/** Wie der Server ihn in Texten nennt („Deck: vivi-ornitier“). */
export const technicalLabel = (place: Location): string => `${place.art === 'deck' ? 'Deck' : 'Bulk'}: ${place.name}`
