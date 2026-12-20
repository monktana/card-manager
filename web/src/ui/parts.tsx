// Die wiederkehrenden Teile aus DESIGN.md: Anzahl-Zelle, Summenkasten, Markierung, Artwork, Mana.

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import type { CountState } from '../domain/deck'
import { symbolsIn } from '../domain/deck'
import { artCrop } from '../domain/format'
import type { Location } from '../domain/types'

const STATE_TEXT: Record<CountState, string> = { da: '', teilweise: ', umzustecken', fehlt: ', fehlt' }

export const CountCell = ({ count, state = 'da' }: { count: number; state?: CountState }) => (
  <span className={`count ${state}`} role="img" aria-label={`${count} Stück${STATE_TEXT[state]}`}>{count}</span>
)

export const TotalBox = ({ count, target }: { count: number; target?: number }) => (
  <span className={target !== undefined && target !== count ? 'total wrong' : 'total'}>
    {count.toLocaleString('de-DE')}{target !== undefined && <small>/{target}</small>}
  </span>
)

export const Tag = ({ foil, proxy }: { foil?: boolean | undefined; proxy?: boolean | undefined }) => (
  <>
    {foil && <span className="tag foil">Foil</span>}
    {proxy && <span className="tag">Proxy</span>}
  </>
)

/** Artwork einer Karte. Die Größe kommt aus dem Stil. */
export function Art({ url, className = 'thumb' }: { url: string | null | undefined; className?: string }) {
  const source = artCrop(url)
  const [failed, setFailed] = useState<string>()
  // Das Bild wiederholt nur den Namen daneben, deshalb ohne Alternativtext.
  return source && failed !== source ? (
    <img className={className} src={source} alt="" loading="lazy" decoding="async" onError={() => setFailed(source)} />
  ) : (
    <span className={`${className} ${source ? 'broken' : ''}`} />
  )
}

export function PlaceImage({ place }: { place: Location }) {
  if (place.bilder?.length) return <span className="split">{place.bilder.map((url) => <Art key={url} url={url} />)}</span>
  const name = place.art === 'deck' ? 'deck' : place.behaelter === 'ordner' ? 'ordner' : 'box'
  return <img className="thumb placeholder" src={`/platzhalter-${name}.svg`} alt="" />
}

const SYMBOL_FILES: Record<string, string> = { '½': 'HALF', '∞': 'INFINITY' }

/** Zahlen und X, Y, Z: selbst gezeichnet, damit sie die Schrift der Oberfläche haben (wie `ManaSymbols.kt`). */
const DRAWN = /^(\d{1,2}|[XYZ])$/

export function Symbol({ name }: { name: string }) {
  const [failed, setFailed] = useState(false)
  if (DRAWN.test(name)) {
    return (
      <svg className="symbol drawn" viewBox="0 0 100 100" role="img" aria-label={`{${name}}`}>
        <circle cx="50" cy="50" r="50" />
        <text x="50" y={name.length > 1 ? 72 : 78} fontSize={name.length > 1 ? 62 : 78}>{name}</text>
      </svg>
    )
  }
  if (failed) return <>{`{${name}}`}</>
  const file = SYMBOL_FILES[name] ?? name.toUpperCase().replaceAll('/', '')
  return (
    <img className="symbol" src={`https://svgs.scryfall.io/card-symbols/${encodeURIComponent(file)}.svg`} alt={`{${name}}`} onError={() => setFailed(true)} />
  )
}

export const ManaCost = ({ cost }: { cost: string }) => (
  <span className="mana">
    {cost.split(' // ').map((part, i) => (
      <span key={i}>{i > 0 && ' // '}{symbolsIn(part).map((s, j) => <Symbol key={j} name={s} />)}</span>
    ))}
  </span>
)

export const Colors = ({ colors }: { colors: string }) => (
  <span className="mana identity">{[...colors].map((c) => <Symbol key={c} name={c} />)}</span>
)

/** Kartentext mit Symbolen, z. B. „{T}: Add {G}.“ */
export const SymbolText = ({ text }: { text: string }) => (
  <p className="rules">
    {text.split(/(\{[^}]+\})/).map((part, i) => (i % 2 ? <Symbol key={i} name={part.slice(1, -1)} /> : part))}
  </p>
)

/** Öffnet das Kartendetail neben der aktuellen Seite. `id` ist die Oracle-ID oder der englische Name. */
export function CardLink({ id, children, className }: { id: string; children: ReactNode; className?: string }) {
  const { pathname, search } = useLocation()
  const params = new URLSearchParams(search)
  params.set('karte', id)
  return <Link className={className ?? 'card-link'} to={{ pathname, search: params.toString() }}>{children}</Link>
}

export const SectionHeader = ({ title, count, note }: { title: string; count: number; note?: ReactNode }) => (
  <h2 className="section"><span>{title}</span>{note && <small>{note}</small>}<b>{count}</b></h2>
)

/**
 * Textfeld, dessen Wert in der Adresse steht. Es meldet Änderungen erst nach einer kurzen Tipppause, weil
 * Browser häufige Änderungen der Adresse drosseln.
 */
export function TextInput({ value, onChange, ...rest }: {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  inputMode?: 'numeric' | 'decimal'
  type?: 'search' | 'text'
  'aria-label': string
  list?: string
}) {
  const [draft, setDraft] = useState(value)
  const sent = useRef(value)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  // Änderungen von außen (Zurücksetzen, Zurück-Taste) übernimmt das Feld, das eigene Echo nicht.
  useEffect(() => {
    if (value === sent.current) return
    clearTimeout(timer.current)
    sent.current = value
    setDraft(value)
  }, [value])
  const latest = useRef(onChange)
  useEffect(() => {
    latest.current = onChange
  })
  useEffect(() => () => clearTimeout(timer.current), [])
  return (
    <input
      type="text" autoComplete="off" spellCheck={false} {...rest} value={draft}
      onChange={(event) => {
        const text = event.target.value
        setDraft(text)
        clearTimeout(timer.current)
        timer.current = setTimeout(() => {
          sent.current = text
          latest.current(text)
        }, 180)
      }}
    />
  )
}

/** Eine Auswahl aus wenigen Möglichkeiten, als zusammenhängende Schaltflächen. */
export function Segments<T extends string>({ label, options, value, onChange }: {
  label: string
  options: readonly T[]
  value: T
  onChange: (value: T) => void
}) {
  return (
    <div className="segments" role="group" aria-label={label}>
      {options.map((option) => (
        <button key={option} type="button" aria-pressed={option === value} onClick={() => onChange(option)}>{option}</button>
      ))}
    </div>
  )
}

export const Chip = ({ on, onClick, children, alert }: { on: boolean; onClick: () => void; children: ReactNode; alert?: boolean }) => (
  <button type="button" className={alert ? 'chip alert' : 'chip'} aria-pressed={on} onClick={onClick}>{children}</button>
)

export const Switch = ({ label, on, onChange }: { label: string; on: boolean; onChange: (on: boolean) => void }) => (
  <label className="switch"><span>{label}</span><input type="checkbox" role="switch" checked={on} onChange={(e) => onChange(e.target.checked)} /></label>
)

/** Setzt den Titel des Browser-Tabs. */
export function useTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · Card Manager`
  }, [title])
}
