import { useState } from 'react'
import { activeCount, COLOR_MODES, NO_FILTER, RARITIES, TRI_STATES, type Filter } from '../domain/collection'
import { COLOR_LABELS } from '../domain/deck'
import { placeName } from '../domain/format'
import type { Location } from '../domain/types'
import { Chip, Segments, Switch, Symbol, TextInput } from '../ui/parts'

const LANGUAGES = { en: 'Englisch', de: 'Deutsch' }

const toggle = <T,>(list: T[], value: T): T[] => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value])

/** Farblos schließt Farben aus und umgekehrt. */
function toggleColor(colors: string, color: string): string {
  if (colors.includes(color)) return colors.replace(color, '')
  if (color === 'C') return 'C'
  return [...'WUBRG'].filter((c) => c === color || colors.includes(c)).join('')
}

/** Alle Filter der Sammlung, dauerhaft sichtbar neben der Tabelle. */
export function FilterPanel({ filter, locations, onChange }: {
  filter: Filter
  locations: Location[]
  onChange: (filter: Filter) => void
}) {
  const set = (part: Partial<Filter>) => onChange({ ...filter, ...part })
  const active = activeCount(filter)
  return (
    <div className="filters">
      <header>
        <h2>Filter{active > 0 && <b> · {active}</b>}</h2>
        <button className="button text" disabled={active === 0} onClick={() => onChange({ ...NO_FILTER, text: filter.text })}>Zurücksetzen</button>
      </header>

      <h3>{filter.identity ? 'Farbidentität' : 'Farbe'}</h3>
      <div className="chips">
        {[...'WUBRGC'].map((color) => (
          <button
            key={color} type="button" className="color" aria-pressed={filter.colors.includes(color)} title={COLOR_LABELS[color]}
            aria-label={COLOR_LABELS[color]} onClick={() => set({ colors: toggleColor(filter.colors, color) })}
          ><Symbol name={color} /></button>
        ))}
      </div>
      <Segments label="Farben vergleichen" options={COLOR_MODES} value={filter.colorMode} onChange={(colorMode) => set({ colorMode })} />
      <Switch label="Farbidentität statt Farbe" on={filter.identity} onChange={(identity) => set({ identity })} />

      <h3>Lagerort</h3>
      <PlaceFilter locations={locations} chosen={filter.locations} onChange={(list) => set({ locations: list })} />
      <Switch label="Nur frei verfügbar" on={filter.freeOnly} onChange={(freeOnly) => set({ freeOnly })} />

      <h3>Typ und Untertyp (englisch)</h3>
      <TextInput aria-label="Typ und Untertyp" placeholder="z. B. Legendary Dwarf" value={filter.type} onChange={(type) => set({ type })} />

      <h3>Regeltext (EN oder DE)</h3>
      <TextInput aria-label="Regeltext" placeholder="z. B. draw a card" value={filter.oracleText} onChange={(oracleText) => set({ oracleText })} />

      <h3>Manawert</h3>
      <Range label="Manawert" min={filter.manaMin} max={filter.manaMax} onChange={(manaMin, manaMax) => set({ manaMin, manaMax })} />

      <h3>Seltenheit</h3>
      <div className="chips">
        {Object.entries(RARITIES).map(([key, name]) => (
          <Chip key={key} on={filter.rarities.includes(key)} onClick={() => set({ rarities: toggle(filter.rarities, key) })}>{name}</Chip>
        ))}
      </div>

      <h3>Set (Code oder Name)</h3>
      <TextInput aria-label="Set" placeholder="z. B. LTR" value={filter.set} onChange={(value) => set({ set: value })} />

      <h3>Preis je Exemplar (€)</h3>
      <Range label="Preis" decimal min={filter.priceMin} max={filter.priceMax} onChange={(priceMin, priceMax) => set({ priceMin, priceMax })} />

      <h3>Foil</h3>
      <Segments label="Foil" options={TRI_STATES} value={filter.foil} onChange={(foil) => set({ foil })} />
      <h3>Proxy</h3>
      <Segments label="Proxy" options={TRI_STATES} value={filter.proxy} onChange={(proxy) => set({ proxy })} />

      <h3>Sprache</h3>
      <div className="chips">
        {Object.entries(LANGUAGES).map(([key, name]) => (
          <Chip key={key} on={filter.languages.includes(key)} onClick={() => set({ languages: toggle(filter.languages, key) })}>{name}</Chip>
        ))}
      </div>
    </div>
  )
}

function PlaceFilter({ locations, chosen, onChange }: { locations: Location[]; chosen: number[]; onChange: (list: number[]) => void }) {
  const groups = [['Bulk', 'bulk'], ['Decks', 'deck']] as const
  return (
    <div className="places" role="group" aria-label="Lagerort">
      {groups.map(([title, kind]) => (
        <div key={kind}>
          <small>{title}</small>
          {locations.filter((l) => l.art === kind).map((place) => (
            <label key={place.id}>
              <input type="checkbox" checked={chosen.includes(place.id)} onChange={() => onChange(toggle(chosen, place.id))} />
              <span>{placeName(place)}</span>
            </label>
          ))}
        </div>
      ))}
    </div>
  )
}

const plain = (value: number | null) => (value === null ? '' : String(value).replace('.', ','))

/** Liest eine Grenze. „“ heißt keine Grenze, Unlesbares meldet `undefined`. */
function parse(text: string, decimal: boolean): number | null | undefined {
  if (text.trim() === '') return null
  const value = Number(text.trim().replace(',', '.'))
  return Number.isFinite(value) && value >= 0 && (decimal || Number.isInteger(value)) ? value : undefined
}

/** Von–bis. Leere Felder heißen: keine Grenze. */
function Range({ label, min, max, decimal = false, onChange }: {
  label: string
  min: number | null
  max: number | null
  decimal?: boolean
  onChange: (min: number | null, max: number | null) => void
}) {
  const [wrong, setWrong] = useState({ min: false, max: false })
  const take = (side: 'min' | 'max') => (text: string) => {
    const value = parse(text, decimal)
    setWrong((old) => ({ ...old, [side]: value === undefined }))
    if (value !== undefined) onChange(side === 'min' ? value : min, side === 'max' ? value : max)
  }
  const mode = decimal ? 'decimal' : 'numeric'
  return (
    <>
      <div className="range">
        <TextInput aria-label={`${label} von`} placeholder="von" inputMode={mode} value={plain(min)} onChange={take('min')} />
        <TextInput aria-label={`${label} bis`} placeholder="bis" inputMode={mode} value={plain(max)} onChange={take('max')} />
      </div>
      {(wrong.min || wrong.max) && <p className="error small" role="alert">Bitte eine {decimal ? '' : 'ganze '}Zahl eingeben.</p>}
    </>
  )
}
