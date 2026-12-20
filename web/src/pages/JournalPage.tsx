import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { loadBookings, type BookingQuery } from '../api'
import { clockSeconds, moment, placeLabel, signed, technicalLabel } from '../domain/format'
import type { Booking } from '../domain/types'
import { useData, useStore } from '../store'
import { CardLink, Tag, TextInput, useTitle } from '../ui/parts'

const AUTHORS = ['App', 'Web', 'Claude', 'Import']
const PAGE = '30'

/** Jede Änderung an Sammlung und Lagerorten, die neueste zuerst. */
export function JournalPage() {
  useTitle('Buchungsprotokoll')
  const { locations, cards, items } = useData()
  const { loadedAt } = useStore()
  const [params, setParams] = useSearchParams()
  const [bookings, setBookings] = useState<Booking[]>([])
  const [next, setNext] = useState<number>()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Karten kennt der Server unter ihrer Oracle-ID. Gesucht wird nach dem Namen, englisch oder deutsch.
  const names = useMemo(() => {
    const map = new Map<string, string>()
    for (const { entry } of items) map.set((entry.printed_name ?? entry.name).toLowerCase(), entry.oracle_id)
    for (const card of cards.values()) if (card.name_de) map.set(card.name_de.toLowerCase(), card.oracle_id)
    for (const card of cards.values()) map.set(card.name.toLowerCase(), card.oracle_id)
    return map
  }, [cards, items])
  const get = (key: string) => params.get(key) ?? ''
  const cardText = get('kartenname')
  const oracleId = get('karte_id') || names.get(cardText.trim().toLowerCase())
  const unknownCard = cardText.trim() !== '' && !oracleId

  const query: BookingQuery = {
    oracle_id: oracleId ?? '', lagerort: get('ort'), wer: get('wer'), von: get('von'), bis: get('bis'), nummer: get('nummer'), limit: PAGE,
  }
  const address = new URLSearchParams(query as Record<string, string>).toString()

  useEffect(() => {
    if (unknownCard) {
      setBookings([])
      setNext(undefined)
      setLoading(false)
      return
    }
    const controller = new AbortController()
    setLoading(true)
    loadBookings(Object.fromEntries(new URLSearchParams(address)), controller.signal)
      .then((page) => {
        setBookings(page.buchungen)
        setNext(page.weiter_mit_vor)
        setError(null)
        setLoading(false)
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted) return
        setBookings([])
        setNext(undefined)
        setError(reason instanceof Error ? reason.message : String(reason))
        setLoading(false)
      })
    return () => controller.abort()
  }, [address, unknownCard, loadedAt])

  const change = (part: Record<string, string>) =>
    setParams((current) => {
      const result = new URLSearchParams(current)
      for (const [key, value] of Object.entries(part)) {
        if (value) result.set(key, value)
        else result.delete(key)
      }
      return result
    }, { replace: true })

  async function more() {
    setLoading(true)
    try {
      const page = await loadBookings({ ...query, vor: String(next) })
      setBookings((old) => [...old, ...page.buchungen])
      setNext(page.weiter_mit_vor)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    }
    setLoading(false)
  }

  const shown = new Map(locations.map((l) => [technicalLabel(l), placeLabel(l)]))
  const filtered = ['karte_id', 'kartenname', 'ort', 'wer', 'von', 'bis', 'nummer'].some((key) => params.has(key))
  return (
    <div className="content narrow">
      <h1>Buchungsprotokoll</h1>
      <div className="journal-filter">
        <label>Karte
          <TextInput
            aria-label="Karte" placeholder="Name (EN/DE)" list="kartennamen"
            value={cardText || cards.get(get('karte_id'))?.name || ''} onChange={(text) => change({ kartenname: text, karte_id: '', nummer: '' })}
          />
        </label>
        <datalist id="kartennamen">{[...cards.values()].map((c) => <option key={c.oracle_id} value={c.name} />)}</datalist>
        <label>Lagerort
          <select value={get('ort')} onChange={(e) => change({ ort: e.target.value, nummer: '' })}>
            <option value="">Alle</option>
            {locations.map((l) => <option key={l.id} value={technicalLabel(l)}>{placeLabel(l)}</option>)}
          </select>
        </label>
        <label>Urheber
          <select value={get('wer')} onChange={(e) => change({ wer: e.target.value, nummer: '' })}>
            <option value="">Alle</option>
            {AUTHORS.map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
        <label>Von<input type="date" value={get('von')} onChange={(e) => change({ von: e.target.value, nummer: '' })} /></label>
        <label>Bis<input type="date" value={get('bis')} onChange={(e) => change({ bis: e.target.value, nummer: '' })} /></label>
        {filtered && (
          <button className="button text" onClick={() => change({ karte_id: '', kartenname: '', ort: '', wer: '', von: '', bis: '', nummer: '' })}>Alle zeigen</button>
        )}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {unknownCard && <p className="empty">Keine Karte mit diesem Namen. Der Name muss ganz stimmen.</p>}
      {!loading && !error && !unknownCard && bookings.length === 0 && (
        <p className="empty">{filtered ? 'Keine passenden Buchungen.' : 'Noch keine Buchungen. Protokolliert wird seit dem 19.12.2026.'}</p>
      )}
      {bookings.map((booking) => <BookingView key={booking.nummer} booking={booking} shown={shown} onWhole={() => change({ nummer: String(booking.nummer) })} />)}
      {loading && <p className="muted" role="status">Lädt …</p>}
      {next !== undefined && !loading && <button className="button" onClick={more}>Ältere Buchungen</button>}
    </div>
  )
}

function BookingView({ booking: b, shown, onWhole }: { booking: Booking; shown: Map<string, string>; onWhole: () => void }) {
  const label = (name: string) => shown.get(name) ?? name
  const hidden = (b.weitere_posten ?? 0) > 0 || (b.zahl_einzelner_scans ?? 0) > 0
  return (
    <article className="booking">
      <header>
        <h2>{b.art}</h2>
        <span className="muted">{moment(b.wann)} · {b.wer} · Nr. {b.nummer}</span>
        <b>{signed(b.exemplare_mehr_oder_weniger)}</b>
      </header>
      {b.grund && <p className="muted">{b.grund}</p>}
      {b.lagerorte?.map((change, i) => (
        <p key={i}>
          {change.vorher === null ? `Neuer Lagerort ${label(change.nachher!)}`
            : change.nachher === null ? `Lagerort ${label(change.vorher)} entfernt`
            : `Lagerort ${label(change.vorher)} → ${label(change.nachher)}`}
        </p>
      ))}
      {b.posten.length > 0 && (
        <div className="scroll-x">
          <table className="booking-lines">
            <thead><tr><th>Karte</th><th>Druck</th><th>Lagerort</th><th className="right">Vorher</th><th className="right">Nachher</th></tr></thead>
            <tbody>
              {b.posten.map((line, i) => (
                <tr key={i}>
                  <td><CardLink id={line.oracle_id} className="plain">{line.karte}</CardLink><Tag foil={line.foil} proxy={line.proxy} /></td>
                  <td className="muted">{line.druck}</td>
                  <td>{label(line.lagerort)}</td>
                  <td className="right muted">{line.vorher}</td>
                  <td className="right"><b>{line.nachher}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {b.einzelne_scans && (
        <details open>
          <summary>{b.einzelne_scans.length} einzelne Scans</summary>
          <ul className="scans">
            {b.einzelne_scans.map((scan, i) => <li key={i}><span className="muted">{clockSeconds(scan.wann)}</span> {scan.karte} <span className="muted">{scan.druck} · {scan.quelle}</span><Tag foil={scan.foil} proxy={scan.proxy} /></li>)}
          </ul>
        </details>
      )}
      {hidden && (
        <button className="button text" onClick={onWhole}>
          {[b.weitere_posten && `${b.weitere_posten} weitere Posten`, b.zahl_einzelner_scans && `${b.zahl_einzelner_scans} einzelne Scans`].filter(Boolean).join(' und ')} zeigen
        </button>
      )}
    </article>
  )
}
