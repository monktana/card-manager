// Der ganze Bestand liegt im Browser, gefiltert wird dort. Neu geladen wird auf Knopfdruck und wenn der Tab
// wieder in den Vordergrund kommt, denn App und Claude ändern denselben Bestand.

import { createContext, use, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { loadEverything, logOut, NotLoggedIn, type Everything } from './api'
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
  reload: () => void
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
  const [data, setData] = useState<Data | null>(null)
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
        setData(prepare(everything))
        setLoadedAt(new Date())
        setProblem(null)
        setLoggedOut(false)
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof NotLoggedIn) {
          setData(null)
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
    setData(null)
    setLoggedOut(true)
  }, [])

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
    () => ({ data, loadedAt, loading, problem, loggedOut, reload, leave }),
    [data, loadedAt, loading, problem, loggedOut, reload, leave],
  )
  return <StoreContext value={store}>{children}</StoreContext>
}
