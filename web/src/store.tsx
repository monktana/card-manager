// Der ganze Bestand liegt im Browser, gefiltert wird dort. Neu geladen wird auf Knopfdruck und wenn der Tab
// wieder in den Vordergrund kommt, denn App und Claude ändern denselben Bestand.

import { createContext, use, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { loadEverything, logOut, NoAnswer, NotLoggedIn, sendBooking, type BookingAnswer, type Everything } from './api'
import { buildItems, sum, valueOf, type Item } from './domain/collection'
import type { Card, Deck, Location, Move } from './domain/types'

export interface Data {
  items: Item[]
  cards: Map<string, Card>
  decks: Deck[]
  locations: Location[]
  moves: Move[]
  /** Wert je Lagerort ohne Proxies. */
  valueByLocation: Map<number, number>
}

interface Store {
  data: Data | null
  loadedAt: Date | null
  loading: boolean
  problem: string | null
  loggedOut: boolean
  /** Kurze Meldung nach einer Buchung. */
  notice: string | null
  say: (notice: string | null) => void
  reload: () => void
  book: (path: string, body: object, key: string) => Promise<BookingAnswer>
  leave: () => Promise<void>
}

const StoreContext = createContext<Store | null>(null)

export function useStore(): Store {
  const store = use(StoreContext)
  if (!store) throw new Error('useStore außerhalb von StoreProvider')
  return store
}

/** Die geladenen Daten. Nur innerhalb von Seiten, die erst nach dem Laden erscheinen. */
export function useData(): Data {
  const { data } = useStore()
  if (!data) throw new Error('useData vor dem Laden')
  return data
}

function prepare({ state, cards, decks }: Everything): Data {
  const cardMap = new Map(cards.map((c) => [c.oracle_id, c]))
  const items = buildItems(state.eintraege, new Map(state.lagerorte.map((l) => [l.id, l])), cardMap)
  return {
    items,
    cards: cardMap,
    decks,
    locations: state.lagerorte,
    moves: state.umstecken,
    valueByLocation: new Map([...Map.groupBy(items, (i) => i.entry.lagerort_id)].map(([id, list]) => [id, sum(list, valueOf)])),
  }
}

export function StoreProvider({ children }: { children: ReactNode }) {
  const [loaded, setLoaded] = useState<Everything | null>(null)
  const data = useMemo(() => loaded && prepare(loaded), [loaded])
  const [notice, say] = useState<string | null>(null)
  const [loadedAt, setLoadedAt] = useState<Date | null>(null)
  const [loading, setLoading] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const [loggedOut, setLoggedOut] = useState(false)
  const running = useRef<AbortController | null>(null)

  const reload = useCallback(() => {
    // Eine neue Anfrage ersetzt die laufende, damit nie ein älterer Stand den neueren überschreibt.
    running.current?.abort()
    const controller = new AbortController()
    running.current = controller
    setLoading(true)
    loadEverything(controller.signal)
      .then((everything) => {
        if (controller.signal.aborted) return
        setLoaded(everything)
        setLoadedAt(new Date())
        setProblem(null)
        setLoggedOut(false)
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof NotLoggedIn) {
          setLoaded(null)
          setLoggedOut(true)
        } else {
          setProblem(error instanceof Error ? error.message : String(error))
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
  }, [])

  const leave = useCallback(async () => {
    await logOut()
    running.current?.abort()
    setLoading(false)
    setLoaded(null)
    setLoggedOut(true)
  }, [])

  const book = useCallback(async (path: string, body: object, key: string) => {
    try {
      const answer = await sendBooking(path, body, key)
      // Der neue Bestand steht sofort da, Karten und Decklisten holt das Neuladen.
      setLoaded((old) => old && { ...old, state: answer.stand })
      reload()
      return answer
    } catch (error) {
      if (error instanceof NotLoggedIn) {
        running.current?.abort()
        setLoading(false)
        setLoaded(null)
        setLoggedOut(true)
      }
      throw error
    }
  }, [reload])

  useEffect(() => {
    if (!notice) return
    const timer = setTimeout(() => say(null), 7_000)
    return () => clearTimeout(timer)
  }, [notice])

  useEffect(() => {
    reload()
    return () => running.current?.abort()
  }, [reload])

  useEffect(() => {
    if (loggedOut) return
    const onVisible = () => {
      if (document.visibilityState === 'visible') reload()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => document.removeEventListener('visibilitychange', onVisible)
  }, [loggedOut, reload])

  const store = useMemo(
    () => ({ data, loadedAt, loading, problem, loggedOut, notice, say, reload, book, leave }),
    [data, loadedAt, loading, problem, loggedOut, notice, reload, book, leave],
  )
  return <StoreContext value={store}>{children}</StoreContext>
}

/**
 * Eine Änderung buchen und dabei zeigen, was läuft und was schiefging.
 *
 * Bleibt die Antwort aus, kann die Änderung trotzdem gebucht sein. Dieselbe Anfrage behält deshalb ihren Schlüssel,
 * bis sie beantwortet ist: Noch einmal klicken bucht nicht doppelt.
 */
export function useBooking() {
  const { book } = useStore()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const open = useRef<{ request: string; key: string } | null>(null)

  const send = async (path: string, body: object): Promise<BookingAnswer> => {
    const request = path + JSON.stringify(body)
    const key = open.current?.request === request ? open.current.key : crypto.randomUUID()
    open.current = { request, key }
    try {
      const answer = await book(path, body, key)
      open.current = null
      return answer
    } catch (reason) {
      if (!(reason instanceof NoAnswer)) open.current = null
      throw reason
    }
  }

  const run = async (action: (send: (path: string, body: object) => Promise<BookingAnswer>) => Promise<void>): Promise<void> => {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      await action(send)
    } catch (reason) {
      setError(
        reason instanceof NoAnswer ? 'Keine Antwort vom Server. Versuche es noch einmal, gebucht wird nur einmal.'
          : reason instanceof Error ? reason.message : String(reason),
      )
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, setError, run }
}
