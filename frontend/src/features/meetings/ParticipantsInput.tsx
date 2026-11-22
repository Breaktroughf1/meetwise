import { Plus, X } from 'lucide-react'
import { useId, useState, type KeyboardEvent } from 'react'
import { Button, controlClasses, FieldShell, Icon } from '../../components/ui'

const MAX = 20
const MAX_LEN = 60

export function ParticipantsInput({
  value,
  onChange,
}: {
  value: string[]
  onChange: (names: string[]) => void
}) {
  const id = useId()
  const [draft, setDraft] = useState('')

  function add() {
    const name = draft.trim().slice(0, MAX_LEN)
    if (!name || value.length >= MAX || value.includes(name)) return
    onChange([...value, name])
    setDraft('')
  }

  function onKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault()
      add()
    }
  }

  return (
    <div>
      <FieldShell
        inputId={id}
        label="Participants"
        labelSuffix={`(optional, up to ${MAX})`}
        hint="Names help the notes assign owners. Press Enter after each name."
        trailing={
          <Button variant="secondary" icon={Plus} onClick={add} disabled={!draft.trim() || value.length >= MAX}>
            Add
          </Button>
        }
      >
        <input
          id={id}
          value={draft}
          maxLength={MAX_LEN}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Type a name and press Enter"
          disabled={value.length >= MAX}
          className={controlClasses}
        />
      </FieldShell>
      {value.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2" aria-label="Participants added">
          {value.map((name) => (
            <li key={name} className="flex max-w-full items-center gap-0.5 rounded-full bg-sunken py-0.5 pr-0.5 pl-3 text-small">
              <span className="truncate" title={name}>
                {name}
              </span>
              <button
                type="button"
                onClick={() => onChange(value.filter((n) => n !== name))}
                className="relative flex size-8 items-center justify-center rounded-full text-muted before:absolute before:-inset-1.5 before:content-[''] hover:bg-border hover:text-text"
                aria-label={`Remove ${name}`}
              >
                <Icon as={X} size="sm" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
