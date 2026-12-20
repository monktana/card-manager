import { useId, useLayoutEffect, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { CloseIcon } from './icons'

/**
 * Ein Dialog mit Formular. Eingabetaste und Hauptknopf lösen `onSubmit` aus, Escape schließt.
 * Er hängt direkt am Dokument, damit ein Dialog aus einem anderen heraus kein Formular im Formular ergibt.
 */
export function Dialog({ title, onClose, onSubmit, submit, disabled, busy, error, danger, size, left, also, cancel = 'Abbrechen', children }: {
  title: string
  onClose: () => void
  onSubmit?: () => void
  /** Beschriftung des Hauptknopfs. Ohne sie gibt es keinen. */
  submit?: string
  disabled?: boolean
  busy?: boolean
  error?: string | null
  /** Der Hauptknopf löscht etwas. */
  danger?: boolean
  size?: 'wide'
  /** Weitere Knöpfe links unten. */
  left?: ReactNode
  /** Ein zweiter Knopf vor dem Hauptknopf. */
  also?: ReactNode
  cancel?: string
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useLayoutEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    dialog.querySelector<HTMLElement>('[data-focus]')?.focus()
    return () => dialog.close()
  }, [])
  return createPortal(
    <dialog
      ref={ref} className={size ? `dialog ${size}` : 'dialog'} aria-labelledby={titleId}
      onCancel={(event) => {
        if (event.target !== event.currentTarget) return
        event.preventDefault()
        if (!busy) onClose()
      }}
      // Browser schließen bei wiederholtem Escape auch ohne Erlaubnis.
      onClose={() => {
        if (ref.current && !ref.current.open) onClose()
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault()
          event.stopPropagation()
          if (!disabled && !busy) onSubmit?.()
        }}
      >
        <header>
          <h2 id={titleId}>{title}</h2>
          <button type="button" className="icon-button" onClick={onClose} disabled={busy} aria-label="Schließen"><CloseIcon /></button>
        </header>
        <div className="dialog-body">{children}</div>
        {error && <p className="error" role="alert">{error}</p>}
        {(submit || left) && (
          <footer>
            {left}
            <span className="gap" />
            <button type="button" className="button text" onClick={onClose} disabled={busy}>{cancel}</button>
            {also}
            {submit && <button type="submit" className={danger ? 'button danger' : 'button primary'} disabled={disabled || busy}>{busy ? 'Moment …' : submit}</button>}
          </footer>
        )}
      </form>
    </dialog>,
    document.body,
  )
}
