import { useVirtualizer } from '@tanstack/react-virtual'
import { useDeferredValue, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import {
  activeCount, filterItems, freeQuantityOf, groupItems, groupName, groupNameDe, isFree, quantityOf, SORTS, sortItems, sum,
  valueOf, type Group, type Item, type Sort,
} from '../domain/collection'
import { readView, writeView, type View } from '../domain/filterUrl'
import { euro, placeLabel } from '../domain/format'
import { describeChange } from '../domain/staging'
import { AddCardDialog } from '../dialogs/AddCardDialog'
import { DeleteDialog, EditEntryDialog, MoveSelectedDialog } from '../dialogs/EntryDialogs'
import { PasteListDialog } from '../dialogs/PasteListDialog'
import { StagedOverview } from '../dialogs/StagedOverview'
import { StageDialog } from '../dialogs/StageDialog'
import { useStaging } from '../staging'
import { useData } from '../store'
import { DownIcon, DownloadIcon, FilterIcon, PencilIcon, PlusIcon, UpIcon } from '../ui/icons'
import { Art, CardLink, Chip, CountCell, ManaCost, Tag, TextInput, TotalBox, useTitle } from '../ui/parts'
import { FilterPanel } from './FilterPanel'

type Row = { group: Group; open: boolean } | { item: Item; indent: boolean }

const FILTERS_STORED = 'filterleiste'
/** Breite Fenster merken sich die Filterleiste. In schmalen verdeckt sie die Liste und ist anfangs zu. */
const filtersAtStart = () => window.matchMedia('(min-width: 861px)').matches && localStorage.getItem(FILTERS_STORED) !== 'aus'

export function CollectionPage() {
  useTitle('Sammlung')
  const { items, locations } = useData()
  const [params, setParams] = useSearchParams()
  const view = useMemo(() => readView(params), [params])
  const { filter, sort, descending, grouped } = view
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set())
  const [showFilters, setShowFilters] = useState(filtersAtStart)
  const { staged, selected, setSelected } = useStaging()
  const [onlySelected, setOnlySelected] = useState(false)
  const [dialog, setDialog] = useState<'add' | 'move' | 'delete' | 'paste' | 'stage' | 'overview' | Item | null>(null)

  // Aus der Übersicht geöffnet, führt das Bearbeiten dorthin zurück.
  const [backToOverview, setBackToOverview] = useState(false)

  // Die Eingabe bleibt flüssig, die Liste darf einen Moment später folgen.
  const wanted = useDeferredValue(filter)
  // Die Auswahl bleibt beim Filtern bestehen. Einträge, die es nicht mehr gibt, zählen nicht mehr mit.
  const chosen = useMemo(() => items.filter((i) => selected.has(i.entry.id)), [items, selected])
  const filtered = useMemo(() => filterItems(items, wanted), [items, wanted])
  const result = useMemo(
    () => (onlySelected && chosen.length > 0 ? { items: chosen, approximate: false } : filtered), [onlySelected, chosen, filtered],
  )
  const groups = useMemo(() => (grouped ? groupItems(result.items, sort, descending) : []), [grouped, result, sort, descending])
  const rows = useMemo<Row[]>(
    () =>
      grouped
        ? groups.flatMap((group) => {
            const open = expanded.has(group.key)
            return [{ group, open }, ...(open ? group.items.map((item) => ({ item, indent: true })) : [])]
          })
        : sortItems(result.items, sort, descending).map((item) => ({ item, indent: false })),
    [grouped, groups, expanded, result, sort, descending],
  )

  const change = (part: Partial<View>) => setParams((current) => writeView({ ...readView(current), ...part }, current), { replace: true })
  const sortBy = (key: Sort) => change({ sort: key, descending: key === sort ? !descending : SORTS[key].descending })
  const active = activeCount(filter)

  const hidden = useMemo(() => {
    const visible = new Set(result.items)
    return chosen.filter((i) => !visible.has(i)).length
  }, [chosen, result])
  const select = (list: Item[], on: boolean) => setSelected((old) => {
    const next = new Set(old)
    for (const { entry } of list) {
      if (on) next.add(entry.id)
      else next.delete(entry.id)
    }
    return next
  })
  const finish = () => {
    setSelected(new Set())
    setOnlySelected(false)
    setDialog(null)
  }

  return (
    <div className={showFilters ? 'collection filters-open' : 'collection'}>
      <aside aria-label="Filter"><FilterPanel filter={filter} locations={locations} onChange={(f) => change({ filter: f })} /></aside>
      <section className="list">
        <header className="toolbar">
          <h1 className="sr-only">Sammlung</h1>
          <button type="button" className="chip filter-toggle" aria-pressed={showFilters} onClick={() => {
              setShowFilters(!showFilters)
              localStorage.setItem(FILTERS_STORED, showFilters ? 'aus' : 'an')
            }}>
            <FilterIcon />Filter{active > 0 && ` · ${active}`}
          </button>
          <TextInput
            type="search" aria-label="Schnellsuche" placeholder="Name (EN/DE), Set oder Lagerort" value={filter.text}
            onChange={(text) => change({ filter: { ...readView(params).filter, text } })}
          />
          <Chip on={!grouped} onClick={() => change({ grouped: !grouped })}>Einzelne Einträge</Chip>
          <button type="button" className="button text paste" onClick={() => setDialog('paste')}>Liste einfügen</button>
          <button type="button" className="button primary add" onClick={() => setDialog('add')}><PlusIcon />Karte hinzufügen</button>
          <span className="exports">
            <a className="button text" href="/api/export/sammlung.txt" title="sammlung.txt herunterladen" download><DownloadIcon /><span><span>sammlung</span>.txt</span></a>
            <a className="button text" href="/api/export/sammlung.csv" title="sammlung.csv herunterladen" download><DownloadIcon /><span><span>sammlung</span>.csv</span></a>
          </span>
        </header>
        {chosen.length > 0 ? (
          <div className="summary selection" role="group" aria-label="Auswahl">
            <TotalBox count={quantityOf(chosen)} />
            <span>Karten in {chosen.length.toLocaleString('de-DE')} {chosen.length === 1 ? 'Eintrag' : 'Einträgen'} ausgewählt{hidden > 0 && `, ${hidden.toLocaleString('de-DE')} davon gerade ausgeblendet`}</span>
            <span className="aside">
              <button type="button" className="chip" aria-pressed={onlySelected} onClick={() => setOnlySelected(!onlySelected)}>Nur Auswahl zeigen</button>
              <button type="button" className="button" onClick={() => setDialog('stage')}>Vormerken …</button>
              <button type="button" className="button" onClick={() => setDialog('move')}>Verschieben …</button>
              <button type="button" className="button delete" onClick={() => setDialog('delete')}>Löschen …</button>
              <button type="button" className="button text" onClick={finish}>Auswahl aufheben</button>
            </span>
          </div>
        ) : <div className="summary">
          <TotalBox count={quantityOf(result.items)} />
          <span className="muted">{grouped ? `Karten, ${groups.length.toLocaleString('de-DE')} verschiedene` : `Karten in ${result.items.length.toLocaleString('de-DE')} ${result.items.length === 1 ? 'Eintrag' : 'Einträgen'}`}</span>
          <label className="sort">
            <span className="muted">Sortiert nach</span>
            <select value={sort} onChange={(e) => change({ sort: e.target.value as Sort, descending: SORTS[e.target.value as Sort].descending })}>
              {Object.entries(SORTS).map(([key, { label }]) => <option key={key} value={key}>{label}</option>)}
            </select>
            <button type="button" className="chip" aria-label={descending ? 'Absteigend, umkehren' : 'Aufsteigend, umkehren'} onClick={() => change({ descending: !descending })}>{descending ? '↓' : '↑'}</button>
          </label>
          <strong title="Ohne Proxies">{euro(sum(result.items, valueOf))}</strong>
        </div>}
        {result.approximate && <p className="hint">Keine genauen Treffer, ähnliche Namen:</p>}
        {rows.length === 0 ? (
          <p className="empty">{items.length === 0 ? 'Die Sammlung ist leer. Scanne Karten mit der App oder füge sie hier hinzu.' : 'Keine Treffer.'}</p>
        ) : (
          <Table
            rows={rows} sort={sort} descending={descending} onSort={sortBy}
            all={result.items} selected={selected} onSelect={select} onEdit={setDialog}
            onToggle={(key) => setExpanded((old) => {
              const next = new Set(old)
              if (!next.delete(key)) next.add(key)
              return next
            })}
          />
        )}
        {staged.size > 0 && (
          <div className="staged-bar">
            <span><b>{staged.size.toLocaleString('de-DE')}</b> {staged.size === 1 ? 'Änderung' : 'Änderungen'} vorgemerkt, noch nicht gebucht</span>
            <button type="button" className="button primary" onClick={() => setDialog('overview')}>Übersicht und buchen …</button>
          </div>
        )}
      </section>
      {dialog === 'paste' && (
        <PasteListDialog
          onClose={() => setDialog(null)}
          onMarked={() => {
            setOnlySelected(true)
            setDialog(null)
          }}
        />
      )}
      {dialog === 'stage' && <StageDialog items={chosen} onClose={() => setDialog(null)} />}
      {dialog === 'overview' && (
        <StagedOverview
          onClose={() => setDialog(null)}
          onEdit={(item) => {
            setBackToOverview(true)
            setDialog(item)
          }}
        />
      )}
      {dialog === 'add' && <AddCardDialog onClose={() => setDialog(null)} />}
      {dialog === 'move' && <MoveSelectedDialog items={chosen} onClose={() => setDialog(null)} onDone={finish} />}
      {dialog === 'delete' && <DeleteDialog items={chosen} onClose={() => setDialog(null)} onDone={finish} />}
      {dialog && typeof dialog === 'object' && (staged.has(dialog.entry.id)
        ? <StageDialog items={[dialog]} onClose={() => {
            setDialog(backToOverview ? 'overview' : null)
            setBackToOverview(false)
          }} />
        : <EditEntryDialog item={dialog} onClose={() => setDialog(null)} />)}
    </div>
  )
}

const COLUMNS: { title: string; sort?: Sort; className?: string }[] = [
  { title: 'Anz.' }, { title: '' }, { title: 'Name', sort: 'name' }, { title: 'Kosten', sort: 'manawert' }, { title: 'Typ', className: 'wide' },
  { title: 'Set', sort: 'set' }, { title: 'Lagerort' }, { title: 'Frei', className: 'wide' }, { title: 'Preis', sort: 'preis', className: 'right' },
  { title: 'Hinzugefügt', sort: 'hinzugefuegt', className: 'widest right' }, { title: '' },
]
const ROW_HEIGHT = 44
const DAY = new Intl.DateTimeFormat('de-DE', { day: '2-digit', month: '2-digit', year: '2-digit' })

/** Dichte Tabelle. Nur sichtbare Zeilen stehen im Dokument, sonst wäre sie mit Tausenden Einträgen träge. */
function Table({ rows, all, selected, sort, descending, onSort, onToggle, onSelect, onEdit }: {
  rows: Row[]
  /** Alle Einträge in der Liste, auch die in zugeklappten Karten. */
  all: Item[]
  selected: ReadonlySet<number>
  onSelect: (items: Item[], on: boolean) => void
  onEdit: (item: Item) => void
  sort: Sort
  descending: boolean
  onSort: (sort: Sort) => void
  onToggle: (key: string) => void
}) {
  const scroller = useRef<HTMLDivElement>(null)
  const virtual = useVirtualizer({
    count: rows.length, getScrollElement: () => scroller.current, estimateSize: () => ROW_HEIGHT, overscan: 12,
    getItemKey: (index) => {
      const row = rows[index]!
      return 'group' in row ? row.group.key : row.item.entry.id
    },
  })
  return (
    <div className="table" role="table" aria-label="Sammlung" aria-rowcount={rows.length + 1} ref={scroller}>
      <div className="row head" role="row" aria-rowindex={1}>
        <span role="columnheader"><SelectBox label="Alle in der Liste auswählen" items={all} selected={selected} onSelect={onSelect} /></span>
        {COLUMNS.map((column, i) => (
          <span
            key={i} role="columnheader" className={column.className}
            aria-sort={column.sort && column.sort === sort ? (descending ? 'descending' : 'ascending') : undefined}
          >
            {column.sort ? (
              <button type="button" onClick={() => onSort(column.sort!)}>{column.title}{column.sort === sort && (descending ? ' ↓' : ' ↑')}</button>
            ) : column.title}
          </span>
        ))}
      </div>
      <div className="rows" role="rowgroup" style={{ height: virtual.getTotalSize() }}>
        {virtual.getVirtualItems().map(({ index, key, start }) => {
          const row = rows[index]!
          const its = 'group' in row ? row.group.items : [row.item]
          const name = 'group' in row ? groupName(row.group) : `${row.item.entry.name}, ${printing(row.item)}`
          return (
            <div
              key={key} role="row" aria-rowindex={index + 2} className={'item' in row && row.indent ? 'row indent' : 'row'}
              style={{ transform: `translateY(${start}px)` }} aria-selected={its.every((i) => selected.has(i.entry.id))}
            >
              <span role="cell"><SelectBox label={`${name} auswählen`} items={its} selected={selected} onSelect={onSelect} /></span>
              {'group' in row ? <GroupCells group={row.group} open={row.open} onToggle={onToggle} onEdit={onEdit} /> : <EntryCells item={row.item} onEdit={onEdit} />}
            </div>
          )
        })}
      </div>
    </div>
  )
}

/** Auswahlkästchen für einen oder mehrere Einträge. Sind nur manche gewählt, zeigt es einen Strich. */
function SelectBox({ label, items, selected, onSelect }: {
  label: string
  items: Item[]
  selected: ReadonlySet<number>
  onSelect: (items: Item[], on: boolean) => void
}) {
  const count = items.filter((i) => selected.has(i.entry.id)).length
  const all = count > 0 && count === items.length
  return (
    <label className="select-box">
      <input
        type="checkbox" aria-label={label} checked={all} onChange={() => onSelect(items, !all)}
        ref={(box) => {
          if (box) box.indeterminate = count > 0 && !all
        }}
      />
    </label>
  )
}

/** Was für einen Eintrag vorgemerkt ist. */
function StagedNote({ item }: { item: Item }) {
  const { staged } = useStaging()
  const { locations } = useData()
  const change = staged.get(item.entry.id)
  if (!change) return null
  const text = describeChange(change, new Map(locations.map((l) => [l.id, l])))
  return <b className="staged" title={`Vorgemerkt: ${text}`}>{text}</b>
}

const EditButton = ({ item, onEdit }: { item: Item; onEdit: (item: Item) => void }) => (
  <button type="button" className="expand" aria-label={`${item.entry.name} bearbeiten`} title="Bearbeiten" onClick={() => onEdit(item)}><PencilIcon /></button>
)

/** Alle gleich: der Wert, sonst „3 Sets“. */
function common(items: Item[], value: (item: Item) => string, plural: string): string {
  const values = new Set(items.map(value))
  return values.size === 1 ? [...values][0]! : `${values.size} ${plural}`
}

const printing = ({ entry }: Item) => `${entry.set_code.toUpperCase()} ${entry.collector_number} · ${entry.lang.toUpperCase()}`
const place = ({ location }: Item) => (location ? placeLabel(location) : '–')
const day = (text: string) => {
  const date = new Date(text)
  return Number.isNaN(date.getTime()) ? '' : DAY.format(date)
}

function GroupCells({ group, open, onToggle, onEdit }: { group: Group; open: boolean; onToggle: (key: string) => void; onEdit: (item: Item) => void }) {
  const { items } = group
  const { staged } = useStaging()
  const waiting = items.filter((i) => staged.has(i.entry.id)).length
  const { entry, card } = items[0]!
  const name = groupName(group)
  const german = groupNameDe(group)
  const [total, free, value] = [quantityOf(items), freeQuantityOf(items), sum(items, valueOf)]
  return (
    <>
      <span role="cell"><CountCell count={total} /></span>
      <span role="cell"><Art url={entry.image_url} /></span>
      <span role="cell" className="name">
        <CardLink id={group.key}>{name}</CardLink>{german && german !== name && <small>{german}</small>}
        <Tag foil={items.every((i) => i.entry.foil)} proxy={items.every((i) => i.entry.proxy)} />
        {items.length === 1 ? <StagedNote item={items[0]!} /> : waiting > 0 && <b className="staged">{waiting} vorgemerkt</b>}
      </span>
      <span role="cell"><ManaCost cost={card?.kosten ?? ''} /></span>
      <span role="cell" className="wide muted">{card?.typ}</span>
      <span role="cell" className="muted">{common(items, printing, 'Drucke')}</span>
      <span role="cell" className="muted" title={[...new Set(items.map(place))].join('\n')}>{common(items, place, 'Lagerorte')}</span>
      <span role="cell" className={free === 0 ? 'wide muted' : 'wide'}>{free === total ? 'frei' : free === 0 ? 'in Decks' : `${free} frei`}</span>
      <span role="cell" className="right">{value > 0 ? euro(value) : '–'}</span>
      <span role="cell" className="widest right muted">{day(items.reduce((a, b) => (b.entry.hinzugefuegt > a ? b.entry.hinzugefuegt : a), ''))}</span>
      <span role="cell">
        {items.length === 1 ? <EditButton item={items[0]!} onEdit={onEdit} /> : (
          <button type="button" className="expand" aria-expanded={open} aria-label={open ? 'Einträge zuklappen' : `${items.length} Einträge zeigen`} onClick={() => onToggle(group.key)}>
            {open ? <UpIcon /> : <DownIcon />}
          </button>
        )}
      </span>
    </>
  )
}

function EntryCells({ item, onEdit }: { item: Item; onEdit: (item: Item) => void }) {
  const { entry, card } = item
  return (
    <>
      <span role="cell"><CountCell count={entry.anzahl} /></span>
      <span role="cell"><Art url={entry.image_url} /></span>
      <span role="cell" className="name">
        <CardLink id={entry.oracle_id}>{entry.printed_name ?? entry.name}</CardLink><Tag foil={entry.foil} proxy={entry.proxy} /><StagedNote item={item} />
      </span>
      <span role="cell"><ManaCost cost={card?.kosten ?? ''} /></span>
      <span role="cell" className="wide muted">{card?.typ}</span>
      <span role="cell" className="muted" title={entry.set_name}>{printing(item)}</span>
      <span role="cell" title={place(item)}>{place(item)}</span>
      <span role="cell" className={isFree(item) ? 'wide' : 'wide muted'}>{isFree(item) ? 'frei' : 'im Deck'}</span>
      <span role="cell" className="right">{entry.preis === null ? '–' : euro(entry.preis)}</span>
      <span role="cell" className="widest right muted">{day(entry.hinzugefuegt)}</span>
      <span role="cell"><EditButton item={item} onEdit={onEdit} /></span>
    </>
  )
}
