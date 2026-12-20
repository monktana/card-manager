// Auswahl und Vorgemerktes einer Sammeländerung. Beides übersteht Seitenwechsel und Neuladen des Browsers.

import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { readStaged, writeStaged, type Staged, type StagedMap } from './domain/staging'

const STAGED = 'vorgemerkt'
const SELECTED = 'auswahl'

interface Staging {
  staged: StagedMap
  /** Setzt oder entfernt (`null`) Vormerkungen. */
  put: (changes: Iterable<[number, Staged | null]>) => void
  discardAll: () => void
  selected: ReadonlySet<number>
  setSelected: (next: ReadonlySet<number> | ((old: ReadonlySet<number>) => ReadonlySet<number>)) => void
}

const StagingContext = createContext<Staging | null>(null)

export function useStaging(): Staging {
  const staging = use(StagingContext)
  if (!staging) throw new Error('useStaging außerhalb von StagingProvider')
  return staging
}

function readSelected(): ReadonlySet<number> {
  try {
    const ids: unknown = JSON.parse(sessionStorage.getItem(SELECTED) ?? '[]')
    return new Set(Array.isArray(ids) ? ids.filter((id) => typeof id === 'number') : [])
  } catch {
    return new Set()
  }
}

export function StagingProvider({ children }: { children: ReactNode }) {
  const [staged, setStaged] = useState<StagedMap>(() => readStaged(localStorage.getItem(STAGED)))
  const [selected, setSelected] = useState(readSelected)

  useEffect(() => sessionStorage.setItem(SELECTED, JSON.stringify([...selected])), [selected])

  // Ein zweiter Tab teilt sich das Vorgemerkte, sonst überschriebe der eine das des anderen.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === STAGED || event.key === null) setStaged(readStaged(localStorage.getItem(STAGED)))
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const store = useCallback((next: StagedMap) => {
    localStorage.setItem(STAGED, writeStaged(next))
    setStaged(next)
  }, [])

  const put = useCallback((changes: Iterable<[number, Staged | null]>) => {
    const next = new Map(readStaged(localStorage.getItem(STAGED)))
    for (const [id, change] of changes) {
      if (change) next.set(id, change)
      else next.delete(id)
    }
    store(next)
  }, [store])

  const discardAll = useCallback(() => store(new Map()), [store])

  const value = useMemo(() => ({ staged, put, discardAll, selected, setSelected }), [staged, put, discardAll, selected])
  return <StagingContext value={value}>{children}</StagingContext>
}
