// Filter und Ansicht der Sammlung in der Adresse, damit Zurück-Taste und Lesezeichen funktionieren.
// Nur was vom Standard abweicht, steht darin.

import {
  COLOR_MODES, NO_FILTER, RARITIES, SORTS, TRI_STATES, type ColorMode, type Filter, type Sort, type TriState,
} from './collection'

export interface View {
  filter: Filter
  sort: Sort
  descending: boolean
  /** Nach Karte gruppiert oder einzelne Einträge. */
  grouped: boolean
}

export const DEFAULT_VIEW: View = { filter: NO_FILTER, sort: 'name', descending: false, grouped: true }

const KEYS = [
  'suche', 'text', 'farbe', 'farbmodus', 'identitaet', 'typ', 'mw_ab', 'mw_bis', 'seltenheit', 'set', 'lagerort', 'frei',
  'foil', 'proxy', 'sprache', 'preis_ab', 'preis_bis', 'sortierung', 'ansicht',
]

/** Schreibt die Ansicht in die Adresse. Fremde Parameter, z. B. die geöffnete Karte, bleiben. */
export function writeView(view: View, current: URLSearchParams): URLSearchParams {
  const params = new URLSearchParams(current)
  for (const key of KEYS) params.delete(key)
  const f = view.filter
  const set = (key: string, value: string | number | null | false) => {
    if (value !== null && value !== false && value !== '') params.set(key, String(value))
  }
  set('suche', f.text)
  set('text', f.oracleText)
  set('farbe', f.colors)
  set('farbmodus', f.colorMode !== NO_FILTER.colorMode && f.colorMode)
  set('identitaet', f.identity && 'ja')
  set('typ', f.type)
  set('mw_ab', f.manaMin)
  set('mw_bis', f.manaMax)
  set('seltenheit', f.rarities.join(','))
  set('set', f.set)
  set('lagerort', f.locations.join(','))
  set('frei', f.freeOnly && 'ja')
  set('foil', f.foil !== 'egal' && f.foil)
  set('proxy', f.proxy !== 'egal' && f.proxy)
  set('sprache', f.languages.join(','))
  set('preis_ab', f.priceMin)
  set('preis_bis', f.priceMax)
  const usual = SORTS[view.sort].descending
  if (view.sort !== 'name' || view.descending !== usual) {
    set('sortierung', view.descending === usual ? view.sort : `${view.sort}-${view.descending ? 'ab' : 'auf'}`)
  }
  set('ansicht', !view.grouped && 'eintraege')
  return params
}

/** Liest die Ansicht. Was nicht passt, gilt als nicht gesetzt. */
export function readView(params: URLSearchParams): View {
  const text = (key: string) => params.get(key) ?? ''
  const list = (key: string) => text(key).split(',').filter(Boolean)
  const number = (key: string) => {
    const value = Number.parseFloat(text(key))
    return Number.isFinite(value) ? value : null
  }
  const oneOf = <T extends string>(key: string, values: readonly T[], fallback: T): T => values.find((v) => v === text(key)) ?? fallback
  const [sortName = '', direction] = text('sortierung').split('-')
  const sort: Sort = Object.hasOwn(SORTS, sortName) ? (sortName as Sort) : 'name'
  const colors = [...'WUBRG'].filter((c) => text('farbe').includes(c)).join('')
  return {
    filter: {
      text: text('suche'), oracleText: text('text'), colors: text('farbe') === 'C' ? 'C' : colors,
      colorMode: oneOf<ColorMode>('farbmodus', COLOR_MODES, NO_FILTER.colorMode), identity: text('identitaet') === 'ja',
      type: text('typ'), manaMin: number('mw_ab'), manaMax: number('mw_bis'),
      rarities: list('seltenheit').filter((r) => Object.hasOwn(RARITIES, r)), set: text('set'),
      locations: list('lagerort').map(Number).filter(Number.isInteger), freeOnly: text('frei') === 'ja',
      foil: oneOf<TriState>('foil', TRI_STATES, 'egal'), proxy: oneOf<TriState>('proxy', TRI_STATES, 'egal'),
      languages: list('sprache'), priceMin: number('preis_ab'), priceMax: number('preis_bis'),
    },
    sort,
    descending: direction === 'ab' ? true : direction === 'auf' ? false : SORTS[sort].descending,
    grouped: text('ansicht') !== 'eintraege',
  }
}
