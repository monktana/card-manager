import { useEffect, useState } from 'react'
import { searchCards } from '../api'
import type { FoundCard } from '../domain/types'

/** Sucht beim Tippen nach einer kurzen Pause. Eine neue Eingabe bricht die alte Suche ab. */
export function useCardSearch(kind: 'karten' | 'commander', text: string) {
  const [result, setResult] = useState<{ text: string; cards: FoundCard[]; more: boolean } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const wanted = text.trim()
  useEffect(() => {
    if (!wanted) {
      setResult(null)
      setError(null)
      return
    }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      searchCards(kind, wanted, controller.signal)
        .then(({ karten, mehr }) => {
          if (controller.signal.aborted) return
          setResult({ text: wanted, cards: karten, more: mehr })
          setError(null)
        })
        .catch((reason: unknown) => {
          if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : String(reason))
        })
    }, 200)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [kind, wanted])
  return { cards: result?.cards ?? [], more: result?.more ?? false, empty: result !== null && result.text === wanted && result.cards.length === 0, error }
}
