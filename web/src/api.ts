// Zugriff auf den Server. Das Sitzungs-Cookie schickt der Browser von selbst mit.

import type { BookingPage, Card, Deck, FoundCard, Printing, State } from './domain/types'

/** Die Sitzung fehlt oder ist abgelaufen. */
export class NotLoggedIn extends Error {}

/** Keine Antwort: Ob eine Änderung noch gebucht wurde, ist offen. */
export class NoAnswer extends Error {}

/** Meldung, die der Nutzer lesen kann. */
export class ServerError extends Error {}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(path, { credentials: 'same-origin', ...init })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new NoAnswer('Keine Verbindung zum Server.')
  }
  if (response.ok) return response
  const answer: unknown = await response.json().catch(() => null)
  const known = answer && typeof answer === 'object' && 'fehler' in answer
  const message = known ? String(answer.fehler) : `Der Server meldet Fehler ${response.status}.`
  if (response.status === 401) throw new NotLoggedIn(message)
  // Ohne eigene Meldung kommt der Fehler vom Proxy davor oder aus einem Abbruch.
  throw !known && response.status >= 500 ? new NoAnswer(message) : new ServerError(message)
}

const get = async <T>(path: string, signal?: AbortSignal): Promise<T> => (await request(path, { signal: signal ?? null })).json() as Promise<T>

export interface Everything {
  state: State
  cards: Card[]
  decks: Deck[]
}

export async function loadEverything(signal: AbortSignal): Promise<Everything> {
  const [stand, karten, decks] = await Promise.all([
    get<{ stand: State }>('/api/stand', signal),
    get<{ karten: Card[] }>('/api/karten', signal),
    get<{ decks: Deck[] }>('/api/decks', signal),
  ])
  return { state: stand.stand, cards: karten.karten, decks: decks.decks }
}

/** Filter des Buchungsprotokolls, mit den Namen der Schnittstelle. */
export type BookingQuery = Partial<Record<'oracle_id' | 'lagerort' | 'wer' | 'von' | 'bis' | 'nummer' | 'vor' | 'limit', string>>

export const loadBookings = (query: BookingQuery, signal?: AbortSignal): Promise<BookingPage> => {
  const filled = Object.entries(query).filter(([, value]) => value)
  return get<BookingPage>(`/api/buchungen?${new URLSearchParams(filled)}`, signal)
}

export const searchCards = (kind: 'karten' | 'commander', name: string, signal: AbortSignal) =>
  get<{ karten: FoundCard[]; mehr: boolean }>(`/api/suche/${kind}?${new URLSearchParams({ name })}`, signal)

export const loadPrintings = async (oracleId: string, signal?: AbortSignal): Promise<Printing[]> =>
  (await get<{ drucke: Printing[] }>(`/api/suche/drucke?${new URLSearchParams({ oracle_id: oracleId })}`, signal)).drucke

/** Zu jeder Druckversion (Scryfall-ID) dieselbe Karte in einer anderen Sprache. Was es nicht gibt, fehlt. */
export async function loadTranslations(scryfallIds: string[], sprache: string): Promise<Record<string, string>> {
  const response = await request('/api/suche/uebersetzungen', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sprache, scryfall_ids: scryfallIds }),
  })
  return ((await response.json()) as { drucke: Record<string, string> }).drucke
}

/** Was der Server nach einer Buchung meldet. Die Felder hängen von der Änderung ab. */
export interface BookingAnswer {
  ergebnis: { lagerort_id?: number; wiederholt?: boolean }
  stand: State
}

/** Schickt eine Änderung. Mit demselben `key` bucht der Server sie höchstens einmal. */
export async function sendBooking(path: string, body: object, key: string): Promise<BookingAnswer> {
  const response = await request(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify(body),
  })
  return response.json().catch(() => {
    throw new NoAnswer('Die Antwort des Servers kam nicht ganz an.')
  }) as Promise<BookingAnswer>
}

export const logIn = (passwort: string) =>
  request('/api/anmelden', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ passwort }) })

export const logOut = () => request('/api/abmelden', { method: 'POST' })
