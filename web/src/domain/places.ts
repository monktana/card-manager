// Auswahl eines Lagerorts, wie `LocationChoice.kt` in der App.

import { placeName, placeLabel } from './format'
import { contains, words } from './search'
import type { Location } from './types'

export type Container = NonNullable<Location['behaelter']>

/** Ein vorhandener Lagerort oder ein neuer Bulk, der erst beim Speichern angelegt wird. */
export type PlaceChoice = { place: Location } | { neu: { name: string; behaelter: Container } }

/** Der feste Lagerort „Bulk: Proxies“. */
export const isProxies = (place: Pick<Location, 'art' | 'name'>): boolean => place.art === 'bulk' && place.name === 'Proxies'

export const choiceLabel = (choice: PlaceChoice): string => ('place' in choice ? placeLabel(choice.place) : `Bulk: ${choice.neu.name}`)

export const choiceIsProxies = (choice: PlaceChoice | null): boolean => choice !== null && 'place' in choice && isProxies(choice.place)

/** Wie der Server Namen speichert: ohne Leerzeichen am Rand und ohne doppelte. */
export const cleanName = (name: string): string => name.trim().split(/\s+/).join(' ')

export const findPlace = (places: Location[], art: Location['art'], name: string): Location | undefined =>
  places.find((p) => p.art === art && p.name === cleanName(name))

/** Alphabetisch nach dem gezeigten Namen, „Proxies“ am Ende. */
export const sortPlaces = (places: Location[]): Location[] =>
  places.toSorted((a, b) => Number(isProxies(a)) - Number(isProxies(b)) || placeName(a).localeCompare(placeName(b), 'de', { numeric: true }))

/** Lagerorte einer Art, deren technischer oder angezeigter Name alle Wörter enthält. */
export const searchPlaces = (places: Location[], art: Location['art'], text: string): Location[] =>
  sortPlaces(places.filter((p) => p.art === art && words(text).every((word) => contains([p.name, placeName(p)], word))))
