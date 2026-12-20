import { useState } from 'react'

/** Anzahl mit − und +, auch direkt einzutippen. Ungültige Eingaben hält das Formular auf. */
export function Stepper({ label, value, onChange, max = 10_000 }: {
  label: string
  value: number
  onChange: (value: number) => void
  max?: number
}) {
  const [draft, setDraft] = useState<string | null>(null)
  const set = (next: number) => {
    setDraft(null)
    onChange(Math.min(max, Math.max(1, next)))
  }
  return (
    <div className="field-row">
      <span>{label}{max < 10_000 && <small> von {max}</small>}</span>
      <span className="stepper">
        <button type="button" onClick={() => set(value - 1)} disabled={value <= 1} aria-label="Eins weniger">−</button>
        <input
          type="number" inputMode="numeric" min={1} max={max} step={1} required aria-label={label} value={draft ?? value}
          onChange={(event) => {
            setDraft(event.target.value)
            const next = event.target.valueAsNumber
            if (Number.isInteger(next) && next >= 1 && next <= max) onChange(next)
          }}
          onBlur={(event) => event.target.validity.valid && setDraft(null)}
        />
        <button type="button" onClick={() => set(value + 1)} disabled={value >= max} aria-label="Eins mehr">+</button>
      </span>
    </div>
  )
}
