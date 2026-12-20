// Zugriff auf den Server. Das Sitzungs-Cookie schickt der Browser von selbst mit.

import type { BookingPage, Card, Deck, State } from './domain/types'

/** Die Sitzung fehlt oder ist abgelaufen. */
export class NotLoggedIn extends Error {}

/** Meldung, die der Nutzer lesen kann. */
export class ServerError extends Error {}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(path, { credentials: 'same-origin', ...init })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ServerError('Keine Verbindung zum Server.')
  }
  if (response.ok) return response
  const answer: unknown = await response.json().catch(() => null)
  const message =
    answer && typeof answer === 'object' && 'fehler' in answer ? String(answer.fehler) : `Der Server meldet Fehler ${response.status}.`
  throw response.status === 401 ? new NotLoggedIn(message) : new ServerError(message)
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

export const logIn = (passwort: string) =>
  request('/api/anmelden', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ passwort }) })

export const logOut = () => request('/api/abmelden', { method: 'POST' })
