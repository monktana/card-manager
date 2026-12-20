import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { loadBookings } from '../api'
import { cardDetail, freeQuantityOf, quantityOf, sum, valueOf, type CardDetail, type Item } from '../domain/collection'
import { euro, moment, placeLabel, technicalLabel } from '../domain/format'
import type { Booking } from '../domain/types'
import { AddCardDialog } from '../dialogs/AddCardDialog'
import { EditEntryDialog } from '../dialogs/EntryDialogs'
import { StageDialog } from '../dialogs/StageDialog'
import { describeChange } from '../domain/staging'
import { useStaging } from '../staging'
import { useData, useStore } from '../store'
import { CloseIcon, PencilIcon, PlusIcon } from '../ui/icons'
import { Art, CountCell, ManaCost, Segments, SymbolText, Tag } from '../ui/parts'

const LANGUAGES = ['English', 'Deutsch'] as const
const STORED = 'kartensprache'
const SECTION_LABELS = { commander: 'Commander', deck: '', kandidaten: 'Kandidat' }

/** Kartendetail neben der aktuellen Seite. `name` ist die Oracle-ID oder der englische Name. */
export function CardPanel({ name }: { name: string }) {
  const { items, cards, decks } = useData()
  const detail = useMemo(() => cardDetail(name, items, cards, decks), [name, items, cards, decks])
  const [params, setParams] = useSearchParams()
  const [german, setGerman] = useState(() => localStorage.getItem(STORED) === 'Deutsch')
  const close = () => {
    const rest = new URLSearchParams(params)
    rest.delete('karte')
    setParams(rest)
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      // Ist ein Dialog offen, gilt die Taste ihm.
      if (event.key === 'Escape' && !(event.target instanceof HTMLInputElement) && !document.querySelector('dialog[open]')) close()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  })

  const nameDe = detail?.card?.name_de ?? null
  const title = (german && nameDe) || detail?.name || name
  const other = german && nameDe ? detail?.name : nameDe
  return (
    <aside className="panel" aria-label={`Karte ${title}`}>
      <header>
        <div><h2>{title}</h2>{other && other !== title && <p className="muted">{other}</p>}</div>
        <button className="icon-button" onClick={close} aria-label="Kartendetail schließen"><CloseIcon /></button>
      </header>
      {!detail ? (
        <p className="empty">Zu dieser Karte gibt es keine Daten.</p>
      ) : (
        <>
          <Art url={detail.image} className="hero-art" />
          <Segments
            label="Sprache von Name und Text" options={LANGUAGES} value={german ? 'Deutsch' : 'English'}
            onChange={(language) => {
              setGerman(language === 'Deutsch')
              localStorage.setItem(STORED, language)
            }}
          />
          <Text detail={detail} german={german} />
          <Prices detail={detail} />
          <Copies detail={detail} />
          <Uses detail={detail} />
          <History oracleId={detail.oracleId} />
        </>
      )}
    </aside>
  )
}

function Text({ detail: { card }, german }: { detail: CardDetail; german: boolean }) {
  if (!card) return null
  return (
    <>
      <p className="type-line"><strong>{card.typ}</strong><ManaCost cost={card.kosten} /></p>
      {card.werte && <p className="muted">{card.werte}</p>}
      <SymbolText text={(german ? card.text_de ?? card.text : card.text) || '–'} />
      {german && !card.text_de && card.text && <p className="muted small">Keinen deutschen Text gefunden, hier steht der englische.</p>}
    </>
  )
}

function Prices({ detail }: { detail: CardDetail }) {
  const from = detail.card?.preis_ab ?? null
  const value = sum(detail.copies, valueOf)
  if (from === null && value === 0) return null
  return (
    <>
      <h3>Preis</h3>
      {from !== null && <p>ab {euro(from)} <span className="muted">(günstigster englischer Druck, ohne Foil)</span></p>}
      {value > 0 && <p>Eigene Exemplare: {euro(value)} <span className="muted">ohne Proxies</span></p>}
    </>
  )
}

function Copies({ detail: { copies, oracleId, name } }: { detail: CardDetail }) {
  const [dialog, setDialog] = useState<'add' | Item | null>(null)
  const { staged } = useStaging()
  const { locations } = useData()
  const places = new Map(locations.map((l) => [l.id, l]))
  return (
    <>
      <h3>Eigene Exemplare: {copies.length === 0 ? 'keine' : `${quantityOf(copies)}, davon ${freeQuantityOf(copies)} frei`}</h3>
      <ul className="lines">
        {copies.map((item) => {
          const { entry, location } = item
          return <li key={entry.id}>
            <CountCell count={entry.anzahl} />
            <Art url={entry.image_url} />
            <span className="grow">
              <span>{location ? placeLabel(location) : '–'}</span>
              <small>{entry.set_code.toUpperCase()} {entry.collector_number} · {entry.lang.toUpperCase()}<Tag foil={entry.foil} proxy={entry.proxy} /></small>
              {staged.has(entry.id) && <b className="staged">Vorgemerkt: {describeChange(staged.get(entry.id)!, places)}</b>}
            </span>
            <span className="muted">{entry.preis !== null && euro(entry.preis)}</span>
            <button type="button" className="icon-button muted" onClick={() => setDialog(item)} title="Bearbeiten" aria-label={`Bearbeiten: ${location ? placeLabel(location) : ''} ${entry.set_code.toUpperCase()} ${entry.collector_number}`}><PencilIcon /></button>
          </li>
        })}
      </ul>
      <p><button type="button" className="button" onClick={() => setDialog('add')}><PlusIcon />Exemplar hinzufügen</button></p>
      {dialog === 'add' && <AddCardDialog card={{ oracle_id: oracleId, name }} onClose={() => setDialog(null)} />}
      {dialog && dialog !== 'add' && (staged.has(dialog.entry.id)
        ? <StageDialog items={[dialog]} onClose={() => setDialog(null)} />
        : <EditEntryDialog item={dialog} onClose={() => setDialog(null)} />)}
    </>
  )
}

function Uses({ detail: { decks } }: { detail: CardDetail }) {
  return (
    <>
      <h3>Decklisten{decks.length === 0 && ': keine'}</h3>
      <ul className="lines">
        {decks.map(({ deck, section, quantity, proxyPlanned }) => (
          <li key={`${deck.id}-${section}`}>
            <Link className="grow" to={`/decks/${encodeURIComponent(deck.name)}`}>{deck.anzeigename}{!deck.gebaut && ' (Idee)'}</Link>
            <span className="muted">{[quantity > 1 && `${quantity}×`, SECTION_LABELS[section], proxyPlanned && 'Proxy geplant'].filter(Boolean).join(' · ')}</span>
          </li>
        ))}
      </ul>
    </>
  )
}

/** Was mit dieser Karte gebucht wurde, aus dem Buchungsprotokoll. */
function History({ oracleId }: { oracleId: string }) {
  const { locations } = useData()
  // Nach jedem Neuladen des Bestands kann eine Buchung dazugekommen sein.
  const { loadedAt } = useStore()
  const [bookings, setBookings] = useState<Booking[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    loadBookings({ oracle_id: oracleId, limit: '10' }, controller.signal)
      .then((page) => {
        setBookings(page.buchungen)
        setError(null)
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : String(reason))
      })
    return () => controller.abort()
  }, [oracleId, loadedAt])

  const shown = new Map(locations.map((l) => [technicalLabel(l), placeLabel(l)]))
  return (
    <>
      <h3>Verlauf</h3>
      {error && <p className="error" role="alert">{error}</p>}
      {bookings?.length === 0 && <p className="muted">Noch keine Buchung. Protokolliert wird seit dem 19.12.2026.</p>}
      <ul className="history">
        {bookings?.map((booking) => (
          <li key={booking.nummer}>
            <Link to={`/protokoll?nummer=${booking.nummer}`}>{moment(booking.wann)} · {booking.wer} · {booking.art}</Link>
            {booking.posten.map((line, i) => (
              <span key={i}>{shown.get(line.lagerort) ?? line.lagerort}: {line.vorher} → {line.nachher}<Tag foil={line.foil} proxy={line.proxy} /></span>
            ))}
          </li>
        ))}
      </ul>
      {bookings && bookings.length >= 10 && <p><Link to={`/protokoll?karte_id=${encodeURIComponent(oracleId)}`}>Ganzer Verlauf im Protokoll</Link></p>}
    </>
  )
}
