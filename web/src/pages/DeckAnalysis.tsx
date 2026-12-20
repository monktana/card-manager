// Auswertung eines Decks, jede auf einer eigenen Kachel. Kandidaten zählen nicht mit.

import { useState, type ReactNode } from 'react'
import { sum } from '../domain/collection'
import { COLOR_LABELS, colorKey, commandersOf, genericMana, manaCurve, topSubtypes, TYPE_LABELS } from '../domain/deck'
import { euro } from '../domain/format'
import type { Card, Deck } from '../domain/types'
import { Art, Segments, Switch } from '../ui/parts'

// Dieselben Farben wie in der App. Mana-Farben sind vorgegeben, deshalb steht jede Zahl auch als Text dabei.
const CARD_COLORS: Record<string, string> = { W: '#f3e7b0', U: '#6b8cff', B: '#9c8ab4', R: '#ff6b6b', G: '#7ed957', C: '#d0d0d0', M: '#d9b97a' }
const TYPE_COLORS: Record<string, string> = {
  Creature: '#ff6b6b', Planeswalker: '#b388ff', Battle: '#ffa94d', Instant: '#6b8cff', Sorcery: '#7ed957', Artifact: '#c8c8c8',
  Enchantment: '#ffd966', Other: '#4dd0c4', Land: '#6a6a6a',
}
const FALLBACK = '#a8a294'
/** Namen der Farben in der Auswertung vom Server. */
const SERVER_COLORS: Record<string, string> = { Weiß: 'W', Blau: 'U', Schwarz: 'B', Rot: 'R', Grün: 'G', Farblos: 'C' }

interface Slice {
  key: string
  label: string
  value: number
  color: string
}

export function DeckAnalysis({ deck, cards, value }: { deck: Deck; cards: Map<string, Card>; value: number | undefined }) {
  const a = deck.auswertung
  const types = Object.entries(a.kartentypen).map(([type, n]) => ({ key: type, label: TYPE_LABELS[type] ?? type, value: n, color: TYPE_COLORS[type] ?? FALLBACK }))
  const subtypes = topSubtypes(deck)
  return (
    <div className="panels">
      <div className="stats">
        <Stat label="Karten" value={a.lands + a.nichtlands} />
        <Stat label="Lands" value={a.lands} />
        <Stat label="Nichtlands" value={a.nichtlands} />
        {value !== undefined && <Stat label="Wert ohne Proxies" value={euro(value)} />}
      </div>
      <Curve deck={deck} cards={cards} />
      <Costs deck={deck} />
      <Sources deck={deck} />
      <Panel title="Kartentypen" width="half"><Pie slices={types} /></Panel>
      {subtypes.length > 0 && <Panel title="Untertypen" width="half"><Bars values={subtypes} /></Panel>}
      {a.token.length > 0 && (
        <Panel title="Token" width="full">
          <ul className="lines tokens">
            {a.token.map((t, i) => (
              <li key={i}><Art url={t.bild} /><span className="grow"><span>{[t.staerke, t.token].filter(Boolean).join(' ')}</span><small>Erzeugt von: {t.karten.join(', ')}</small></span></li>
            ))}
          </ul>
        </Panel>
      )}
      {a.hinweise.map((hint) => <p key={hint} className="muted small">{hint.replace('lands_ohne_eigenes_mana', '„Lands ohne eigenes Mana“')}</p>)}
    </div>
  )
}

/** Drei schmale Kacheln je Zeile, zwei halbe oder eine ganze. Gleich hohe Auswertungen stehen nebeneinander. */
const Panel = ({ title, width = '', children }: { title: string; width?: 'half' | 'full' | ''; children: ReactNode }) => <section className={`panel-tile ${width}`}><h2>{title}</h2>{children}</section>
const Stat = ({ label, value }: { label: string; value: ReactNode }) => <div><strong>{value}</strong><span className="muted">{label}</span></div>

const Legend = ({ slices }: { slices: Slice[] }) => (
  <ul className="legend">
    {slices.map((s) => <li key={s.key}><i style={{ background: s.color }} />{s.label} <b>{s.value}</b></li>)}
  </ul>
)

function Curve({ deck, cards }: { deck: Deck; cards: Map<string, Card> }) {
  const [by, setBy] = useState<'Farbe' | 'Kartentyp'>('Farbe')
  const [colors, labels] = by === 'Farbe' ? [CARD_COLORS, COLOR_LABELS] : [TYPE_COLORS, TYPE_LABELS]
  const curve = manaCurve(deck, (line) => (by === 'Farbe' ? colorKey(line, cards.get(line.oracle_id)) : line.haupttyp))
  const totals = curve.map((bucket) => sum([...bucket.values()], (n) => n))
  const max = Math.max(1, ...totals)
  const keys = Object.keys(colors)
  const legend = keys
    .map((key) => ({ key, label: labels[key] ?? key, value: sum(curve, (bucket) => bucket.get(key) ?? 0), color: colors[key]! }))
    .filter((s) => s.value > 0)
  return (
    <Panel title="Manakurve">
      <Legend slices={legend} />
      <div className="curve">
        {curve.map((bucket, value) => {
          const name = value === 7 ? '7+' : String(value)
          const parts = keys.filter((key) => bucket.has(key)).map((key) => `${bucket.get(key)} ${labels[key]}`)
          return (
            // Maus oder Tastatur auf einer Säule zeigt ihre Zahlen.
            <div key={value} className="bar" tabIndex={0} role="img" aria-label={`Manawert ${name}: ${parts.join(', ') || 'keine Karten'}`}>
              <span className="tip">Manawert {name}{parts.map((part) => <span key={part}>{part}</span>)}{parts.length === 0 && <span>keine Karten</span>}</span>
              {totals[value]! > 0 && <b>{totals[value]}</b>}
              <span className="stack" style={{ height: `${(totals[value]! / max) * 100}%` }}>
                {keys.filter((key) => bucket.has(key)).map((key) => <i key={key} style={{ flexGrow: bucket.get(key), background: colors[key] }} />)}
              </span>
              <span className="axis">{name}</span>
            </div>
          )
        })}
      </div>
      <div className="panel-foot">
        <Segments label="Manakurve nach" options={['Farbe', 'Kartentyp']} value={by} onChange={setBy} />
        <span><span className="muted">Ø </span><b>{deck.auswertung.durchschnittlicher_manawert.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b></span>
      </div>
    </Panel>
  )
}

const colorSlices = (values: Map<string, number>): Slice[] =>
  Object.keys(CARD_COLORS)
    .filter((c) => (values.get(c) ?? 0) > 0)
    .map((c) => ({ key: c, label: COLOR_LABELS[c]!, value: values.get(c)!, color: CARD_COLORS[c]! }))

const serverColors = (deck: Deck, value: (color: Deck['auswertung']['farben'][string]) => number) =>
  new Map(Object.entries(deck.auswertung.farben).map(([name, color]) => [SERVER_COLORS[name] ?? name, value(color)]))

/** Farbsymbole in den Manakosten, auf Wunsch mit generischem Mana. */
function Costs({ deck }: { deck: Deck }) {
  const [generic, setGeneric] = useState(false)
  const slices = colorSlices(serverColors(deck, (c) => c.farbsymbole))
  const count = genericMana(deck)
  if (generic && count > 0) slices.push({ key: 'generisch', label: 'Generisch', value: count, color: '#8a8a8a' })
  return <Panel title="Manakosten"><Pie slices={slices} /><Switch label="Generisches Mana" on={generic} onChange={setGeneric} /></Panel>
}

/** Manaquellen je Farbe: Lands und andere Karten. Ohne „Alle Farben“ nur die der Farbidentität. */
function Sources({ deck }: { deck: Deck }) {
  const [all, setAll] = useState(false)
  const identity = commandersOf(deck).map((l) => l.farbidentitaet).join('').replace(/[^WUBRG]/g, '')
  const slices = colorSlices(serverColors(deck, (c) => c.lands + c.nichtland_quellen.length)).filter((s) => all || identity === '' || s.key === 'C' || identity.includes(s.key))
  const without = deck.auswertung.lands_ohne_eigenes_mana
  return (
    <Panel title="Manaquellen">
      <Pie slices={slices} />
      <Switch label="Alle Farben" on={all} onChange={setAll} />
      {without.length > 0 && <p className="muted small">Lands ohne eigenes Mana: {without.join(', ')}</p>}
    </Panel>
  )
}

const percent = (value: number, total: number) => `${Math.round((value / total) * 100)} %`

function Pie({ slices }: { slices: Slice[] }) {
  const total = sum(slices, (s) => s.value)
  if (total === 0) return <p className="muted">Keine Daten.</p>
  const point = (share: number) => {
    const angle = 2 * Math.PI * share - Math.PI / 2
    return `${50 * Math.cos(angle)} ${50 * Math.sin(angle)}`
  }
  let start = 0
  return (
    <div className="pie">
      <svg viewBox="-51 -51 102 102" role="img" aria-label={slices.map((s) => `${s.label} ${s.value}`).join(', ')}>
        {slices.map((s) => {
          const from = start
          start += s.value / total
          return (
            <path
              key={s.key} fill={s.color}
              d={slices.length === 1 ? 'M0 -50A50 50 0 1 1 0 50A50 50 0 1 1 0 -50Z' : `M0 0L${point(from)}A50 50 0 ${s.value / total > 0.5 ? 1 : 0} 1 ${point(start)}Z`}
            ><title>{`${s.label}: ${s.value} (${percent(s.value, total)})`}</title></path>
          )
        })}
      </svg>
      <Legend slices={slices} />
    </div>
  )
}

function Bars({ values }: { values: [string, number][] }) {
  const max = Math.max(...values.map(([, n]) => n))
  return (
    <dl className="bars">
      {values.map(([name, n]) => <div key={name}><dt>{name}</dt><dd><i style={{ width: `${(n / max) * 100}%` }} /><b>{n}</b></dd></div>)}
    </dl>
  )
}
