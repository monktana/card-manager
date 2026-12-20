// Die Antworten des Servers, unverändert (`/api/stand`, `/api/karten`, `/api/decks`, `/api/buchungen`).

export interface Location {
  id: number
  art: 'deck' | 'bulk'
  /** Technischer Name. */
  name: string
  behaelter: 'box' | 'ordner' | null
  anzeigename?: string
  bilder?: string[]
}

export interface Entry {
  id: number
  scryfall_id: string
  oracle_id: string
  name: string
  printed_name: string | null
  set_code: string
  set_name: string
  collector_number: string
  lang: string
  image_url: string | null
  foil: boolean
  proxy: boolean
  lagerort_id: number
  anzahl: number
  hinzugefuegt: string
  seltenheit: string | null
  preis: number | null
}

/** Eine Zeile der Umsteck-Liste. */
export interface Move {
  nummer: number
  deck: string
  deck_anzeigename: string
  karte: string
  anzahl: number
  druck: string
  von: string
  nach: string
  foil?: boolean
  proxy?: boolean
}

/** Eine Druckversion aus der Suche. Geht unverändert als `druck` in eine Buchung. */
export interface Printing {
  scryfall_id: string
  oracle_id: string
  name: string
  set_code: string
  set_name: string
  collector_number: string
  lang: string
  printed_name: string | null
  image_url: string | null
}

/** Treffer der Karten- oder Commander-Suche. */
export interface FoundCard {
  oracle_id: string
  name: string
  name_de: string | null
  kosten: string
  typ: string
  bild: string | null
}

export interface State {
  lagerorte: Location[]
  eintraege: Entry[]
  umstecken: Move[]
}

/** Kartendaten unabhängig vom Druck. */
export interface Card {
  oracle_id: string
  name: string
  name_de: string | null
  kosten: string
  typ: string
  manawert: number
  /** Farben aus WUBRG, „C“ für farblos. */
  farben: string
  farbidentitaet: string
  haupttyp: string
  text: string
  text_de: string | null
  werte: string | null
  bild: string | null
  preis_ab: number | null
}

export type Section = 'commander' | 'deck' | 'kandidaten'

export interface DeckLine {
  oracle_id: string
  bereich: Section
  anzahl: number
  kategorie: string | null
  als_proxy_geplant: boolean
  name: string
  kosten: string
  typ: string
  manawert: number
  farbidentitaet: string
  haupttyp: string
  land: boolean
  bild: string | null
}

export interface MissingCard {
  name: string
  fehlt: number
  umzustecken?: number
  /** Freie Exemplare. */
  liegt_in?: { anzahl: number; lagerort: string; druck: string; foil?: boolean; proxy?: boolean; eur?: number }[]
  zu_beschaffen?: number
  /** Technische Namen. */
  nur_in_anderen_decks?: string[]
}

export interface PlannedSwap {
  nummer: number
  raus: string | null
  rein: string | null
  anzahl: number
  grund: string | null
  jetzt_möglich: boolean
  zu_beschaffen?: number
  als_proxy_geplant?: boolean
}

export interface Token {
  token: string
  staerke: string
  farben: string
  typ: string
  text: string
  karten: string[]
  bild: string | null
}

export interface Analysis {
  lands: number
  nichtlands: number
  durchschnittlicher_manawert: number
  farben: Record<string, { farbsymbole: number; lands: number; nichtland_quellen: string[] }>
  kartentypen: Record<string, number>
  lands_ohne_eigenes_mana: string[]
  hinweise: string[]
  token: Token[]
}

export interface Deck {
  id: number
  /** Technischer Name. */
  name: string
  anzeigename: string
  eigener_anzeigename: boolean
  gebaut: boolean
  lagerort_id: number | null
  karten: number
  hinweise: string[]
  notizen: string
  zeilen: DeckLine[]
  fehlende_karten: MissingCard[]
  ueberzaehlig_im_lagerort: { name: string; anzahl: number }[]
  geplante_tausche: PlannedSwap[]
  umstecken: Move[]
  auswertung: Analysis
  protokoll: { wann: string; wer: string; was: string }[]
}

export interface BookingLine {
  karte: string
  druck: string
  foil?: boolean
  proxy?: boolean
  lagerort: string
  vorher: number
  nachher: number
  oracle_id: string
  scryfall_id: string
}

export interface Booking {
  nummer: number
  wann: string
  wer: string
  art: string
  grund?: string
  exemplare_mehr_oder_weniger: number
  lagerorte?: { vorher: string | null; nachher: string | null }[]
  posten: BookingLine[]
  weitere_posten?: number
  zahl_einzelner_scans?: number
  einzelne_scans?: { wann: string; karte: string; druck: string; quelle: string; foil?: boolean; proxy?: boolean }[]
}

export interface BookingPage {
  buchungen: Booking[]
  weiter_mit_vor?: number
}
