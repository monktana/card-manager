// Das einfache Markdown der Notizen: Überschriften, Listen, Tabellen, Linien, fett, kursiv, Code.
// Baut nur React-Elemente, HTML im Text bleibt sichtbarer Text.

import { Fragment, type ReactNode } from 'react'

const INLINE = /\*\*(.+?)\*\*|__(.+?)__|(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])|`(.+?)`/g
const RULE = /^\s*([-*_])\s*\1\s*\1[\s\-*_]*$/
const LIST = /^(\s*)(?:([-*+])|(\d+[.)]))\s+(.*)/

function inline(text: string): ReactNode[] {
  const parts: ReactNode[] = []
  let last = 0
  for (const match of text.matchAll(INLINE)) {
    const [whole, bold, bold2, italic, code] = match
    parts.push(text.slice(last, match.index))
    if (bold ?? bold2) parts.push(<strong key={match.index}>{bold ?? bold2}</strong>)
    else if (italic) parts.push(<em key={match.index}>{italic}</em>)
    else parts.push(<code key={match.index}>{code}</code>)
    last = match.index + whole.length
  }
  return [...parts, text.slice(last)]
}

const cells = (line: string) => line.trim().replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim())

function table(lines: string[], key: number) {
  const [head = [], ...body] = lines.map(cells).filter((row) => !row.every((cell) => /^:?-{2,}:?$/.test(cell)))
  return (
    <div className="scroll-x" key={key}>
      <table>
        <thead><tr>{head.map((cell, i) => <th key={i}>{inline(cell)}</th>)}</tr></thead>
        <tbody>{body.map((row, r) => <tr key={r}>{row.map((cell, i) => <td key={i}>{inline(cell)}</td>)}</tr>)}</tbody>
      </table>
    </div>
  )
}

export function Markdown({ text }: { text: string }) {
  const lines = text.split('\n').map((line) => line.trimEnd())
  const blocks: ReactNode[] = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]!
    const heading = /^(#{1,6})\s+(.*)/.exec(line)
    const item = LIST.exec(line)
    if (line.trimStart().startsWith('|')) {
      const start = i
      while (lines[i]?.trimStart().startsWith('|')) i++
      blocks.push(table(lines.slice(start, i), start))
      continue
    }
    if (heading) {
      const Level = heading[1]!.length === 1 ? 'h2' : heading[1]!.length === 2 ? 'h3' : 'h4'
      blocks.push(<Level key={i}>{inline(heading[2]!)}</Level>)
    } else if (RULE.test(line)) {
      blocks.push(<hr key={i} />)
    } else if (item) {
      const depth = Math.min(Math.floor(item[1]!.length / 2), 4)
      blocks.push(<div key={i} className={`li depth-${depth}`}><span>{item[3] ?? '•'}</span><span>{inline(item[4]!)}</span></div>)
    } else if (line !== '') {
      const start = i
      // Aufeinanderfolgende Zeilen sind ein Absatz, der Umbruch bleibt wie in der App.
      while (lines[i + 1] && !/^(\s*\||#{1,6}\s)/.test(lines[i + 1]!) && !LIST.test(lines[i + 1]!) && !RULE.test(lines[i + 1]!)) i++
      blocks.push(<p key={start}>{lines.slice(start, i + 1).map((l, n) => <Fragment key={n}>{n > 0 && <br />}{inline(l)}</Fragment>)}</p>)
    }
    i++
  }
  return <div className="markdown">{blocks}</div>
}
