import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { sum } from '../domain/collection'
import { commandersOf, freePlaces, identityOf, inDeck, lineGroups, lineState, missingCount, openCount, proxyCount, type CountState } from '../domain/deck'
import { euro, moment } from '../domain/format'
import type { Deck, DeckLine, MissingCard } from '../domain/types'
import { RenameDeckDialog } from '../dialogs/RenameDeckDialog'
import { useData } from '../store'
import { PencilIcon } from '../ui/icons'
import { Markdown } from '../ui/Markdown'
import { Art, CardLink, Colors, CountCell, ManaCost, SectionHeader, Tag, TotalBox, useTitle } from '../ui/parts'
import { DeckAnalysis } from './DeckAnalysis'

const TABS = { liste: 'Liste', auswertung: 'Auswertung', offen: 'Offen', notizen: 'Notizen', protokoll: 'Protokoll' }
type Tab = keyof typeof TABS
type LineFilter = 'alle' | 'fehlen' | 'proxies'

export function DeckPage() {
  const { name, tab: wanted } = useParams()
  const { decks } = useData()
  const deck = decks.find((d) => d.name === name)
  const tab: Tab = wanted && Object.hasOwn(TABS, wanted) ? (wanted as Tab) : 'liste'
  useTitle(deck?.anzeigename ?? 'Deck')
  if (!deck) return <p className="empty">Das Deck „{name}“ gibt es nicht. <Link to="/decks">Zu den Decks</Link></p>
  return <DeckView key={deck.id} deck={deck} tab={tab} />
}

function DeckView({ deck, tab }: { deck: Deck; tab: Tab }) {
  const { valueByLocation, cards } = useData()
  const [params] = useSearchParams()
  const shown = params.get('zeige')
  const filter: LineFilter = shown === 'fehlen' || shown === 'proxies' ? shown : 'alle'
  const value = deck.lagerort_id === null ? undefined : valueByLocation.get(deck.lagerort_id)
  const commanders = commandersOf(deck)
  const [renaming, setRenaming] = useState(false)
  const [missing, proxies, open] = [missingCount(deck), proxyCount(deck), openCount(deck)]
  // Reiter und Filter sind Adressen; eine geöffnete Karte bleibt dabei offen.
  const address = (to: Tab, show: LineFilter = 'alle') => {
    const search = new URLSearchParams()
    const card = params.get('karte')
    if (card) search.set('karte', card)
    if (show !== 'alle') search.set('zeige', show)
    return { pathname: `/decks/${encodeURIComponent(deck.name)}${to === 'liste' ? '' : `/${to}`}`, search: search.toString() }
  }
  return (
    <div className="content">
      <header className="hero">
        <span className="hero-covers">{commanders.map((c) => <Art key={c.oracle_id} url={c.bild} className="cover" />)}</span>
        <div className="hero-text">
          <p><Link to="/decks">Decks</Link></p>
          <h1>{deck.anzeigename}<button type="button" className="icon-button" onClick={() => setRenaming(true)} title="Anzeigename ändern" aria-label="Anzeigename ändern"><PencilIcon /></button></h1>
          <p>{deck.gebaut ? 'Gebautes Deck' : 'Deckidee'}{value !== undefined && ` · ${euro(value)} ohne Proxies`}</p>
        </div>
        {commanders.length > 0 && <Colors colors={identityOf(deck)} />}
      </header>
      {renaming && <RenameDeckDialog deck={deck} onClose={() => setRenaming(false)} />}
      <div className="summary">
        <TotalBox count={deck.karten} target={100} />
        {(missing > 0 || filter === 'fehlen') && (
          <Link className="chip alert" aria-current={filter === 'fehlen' || undefined} to={address('liste', filter === 'fehlen' ? 'alle' : 'fehlen')}><b>{missing}</b> fehlen</Link>
        )}
        {(proxies > 0 || filter === 'proxies') && (
          <Link className="chip" aria-current={filter === 'proxies' || undefined} to={address('liste', filter === 'proxies' ? 'alle' : 'proxies')}><b>{proxies}</b> {proxies === 1 ? 'Proxy' : 'Proxies'}</Link>
        )}
        {deck.umstecken.length > 0 && <Link className="chip" to={address('offen')}><b>{deck.umstecken.length}</b> umstecken</Link>}
        {deck.lagerort_id !== null && <Link className="aside" to={`/?lagerort=${deck.lagerort_id}`}>Exemplare in der Sammlung</Link>}
      </div>
      <nav className="tabs" aria-label="Ansichten des Decks">
        {(Object.keys(TABS) as Tab[]).map((key) => (
          <Link key={key} to={address(key)} aria-current={key === tab ? 'page' : undefined}>
            {TABS[key]}{key === 'offen' && open > 0 && <b> {open}</b>}
          </Link>
        ))}
      </nav>
      {tab === 'liste' && <List deck={deck} filter={filter} all={address('liste')} />}
      {tab === 'auswertung' && <DeckAnalysis deck={deck} cards={cards} value={value} />}
      {tab === 'offen' && <Open deck={deck} />}
      {tab === 'notizen' && (deck.notizen.trim() ? <Markdown text={deck.notizen} /> : <p className="empty">Noch keine Notizen. Claude pflegt sie auf Wunsch im Chat.</p>)}
      {tab === 'protokoll' && <Log deck={deck} />}
    </div>
  )
}

function List({ deck, filter, all }: { deck: Deck; filter: LineFilter; all: { pathname: string; search: string } }) {
  const missing = new Map(deck.fehlende_karten.map((m) => [m.name, m]))
  const lines = filter === 'fehlen' ? inDeck(deck).filter((l) => missing.has(l.name)) : filter === 'proxies' ? inDeck(deck).filter((l) => l.als_proxy_geplant) : deck.zeilen
  return (
    <>
      {filter === 'alle'
        ? deck.hinweise.map((hint) => <p key={hint} className="soft">{hint}</p>)
        : <p className="muted">{filter === 'fehlen' ? 'Nur fehlende Karten' : 'Nur Proxies'} · <Link to={all}>Alle zeigen</Link></p>}
      {lines.length === 0 && <p className="empty">{filter === 'fehlen' ? 'Nichts fehlt.' : filter === 'proxies' ? 'Keine Proxies im Deck.' : 'Die Deckliste ist leer.'}</p>}
      <div className="deck-columns">
        {lineGroups(lines).map(({ title, lines: group }) => (
          <section key={title}>
            <SectionHeader title={title} count={sum(group, (l) => l.anzahl)} />
            <ul className="lines">
              {group.map((line) => <Line key={line.oracle_id} line={line} missing={line.bereich === 'kandidaten' ? undefined : missing.get(line.name)} />)}
            </ul>
          </section>
        ))}
      </div>
    </>
  )
}

function Line({ line, missing }: { line: DeckLine; missing: MissingCard | undefined }) {
  return (
    <li className="linked">
      {/* Kandidaten stehen nicht im Deck, ihre Anzahl ist kein Bestand. */}
      {line.bereich === 'kandidaten' ? <span className="count none" /> : <CountCell count={line.anzahl} state={lineState(line, missing)} />}
      <Art url={line.bild} />
      <span className="grow">
        <span><CardLink id={line.oracle_id}>{line.name}</CardLink><Tag proxy={line.als_proxy_geplant} /></span>
        <small className={missing && 'soft'}>
          {!missing ? line.typ : (missing.zu_beschaffen ?? 0) > 0 ? 'Fehlt · zu beschaffen' : `Umstecken aus ${freePlaces(missing)}`}
        </small>
      </span>
      <ManaCost cost={line.kosten} />
    </li>
  )
}

function OpenRow({ count, state, title, card, detail, tone }: {
  count: number
  state: CountState
  title: string
  /** Name der Karte, wenn die Zeile für eine Karte steht. */
  card?: string
  detail?: string
  tone?: 'soft' | 'sky'
}) {
  return (
    <li className={card && 'linked'}>
      <CountCell count={count} state={state} />
      <span className="grow"><span>{card ? <CardLink id={card}>{title}</CardLink> : title}</span>{detail && <small className={tone}>{detail}</small>}</span>
    </li>
  )
}

function Open({ deck }: { deck: Deck }) {
  const { decks } = useData()
  if (openCount(deck) === 0) return <p className="empty">Nichts offen. Liste und Lagerort stimmen überein.</p>
  const join = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(' · ')
  return (
    <div className="narrow">
      {deck.fehlende_karten.length > 0 && <SectionHeader title={deck.gebaut ? 'Fehlt im Lagerort' : 'Fehlt'} count={missingCount(deck)} />}
      <ul className="lines">
        {deck.fehlende_karten.map((m) => {
          const buy = m.zu_beschaffen ?? 0
          const elsewhere = m.nur_in_anderen_decks?.length ? `, steckt in ${m.nur_in_anderen_decks.map((name) => decks.find((d) => d.name === name)?.anzeigename ?? name).join(', ')}` : ''
          return (
            <OpenRow
              key={m.name} count={m.fehlt} state={buy > 0 ? 'fehlt' : 'teilweise'} title={m.name} card={m.name} {...(buy > 0 && { tone: 'soft' as const })}
              detail={join((m.umzustecken ?? 0) > 0 && `${m.umzustecken} frei in ${freePlaces(m)}`, buy > 0 && `${buy} zu beschaffen${elsewhere}`)}
            />
          )
        })}
      </ul>
      {deck.ueberzaehlig_im_lagerort.length > 0 && <SectionHeader title="Im Lagerort, nicht auf der Liste" count={sum(deck.ueberzaehlig_im_lagerort, (s) => s.anzahl)} />}
      <ul className="lines">
        {deck.ueberzaehlig_im_lagerort.map((s) => <OpenRow key={s.name} count={s.anzahl} state="da" title={s.name} card={s.name} />)}
      </ul>
      {deck.geplante_tausche.length > 0 && <SectionHeader title="Geplante Tausche" count={deck.geplante_tausche.length} />}
      <ul className="lines">
        {deck.geplante_tausche.map((s) => (
          <OpenRow
            key={s.nummer} count={s.anzahl} state={s.jetzt_möglich ? 'teilweise' : 'fehlt'} title={`${s.raus ?? '–'} → ${s.rein ?? '–'}`} {...(s.jetzt_möglich && { tone: 'sky' as const })}
            detail={join(s.jetzt_möglich ? 'jetzt möglich, Claude fragen' : `${s.zu_beschaffen ?? s.anzahl} zu beschaffen`, s.als_proxy_geplant && 'als Proxy geplant', s.grund)}
          />
        ))}
      </ul>
      {deck.umstecken.length > 0 && <SectionHeader title="Umstecken" count={sum(deck.umstecken, (m) => m.anzahl)} note={<Link to="/umstecken">zur Umsteck-Liste</Link>} />}
      <ul className="lines">
        {deck.umstecken.map((m) => (
          <OpenRow key={m.nummer} count={m.anzahl} state="teilweise" title={m.karte} card={m.karte} detail={join(`${m.von} → ${m.nach}`, m.druck, m.foil && 'Foil', m.proxy && 'Proxy')} />
        ))}
      </ul>
    </div>
  )
}

const Log = ({ deck }: { deck: Deck }) =>
  deck.protokoll.length === 0 ? <p className="empty">Noch keine Änderungen.</p> : (
    <ul className="log narrow">
      {deck.protokoll.map((entry, i) => <li key={i}><small>{moment(entry.wann)} · {entry.wer}</small><p>{entry.was}</p></li>)}
    </ul>
  )
