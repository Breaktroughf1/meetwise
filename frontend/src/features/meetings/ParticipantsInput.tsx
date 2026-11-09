import { useId, useState, type KeyboardEvent } from 'react'
import { Button } from '../../components/ui'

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
      <label htmlFor={id} className="block text-sm font-medium text-slate-800">
        Participants <span className="font-normal text-slate-500">(optional, up to {MAX})</span>
      </label>
      <div className="mt-1 flex gap-2">
        <input
          id={id}
          value={draft}
          maxLength={MAX_LEN}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Type a name and press Enter"
          disabled={value.length >= MAX}
          className="block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <Button variant="secondary" onClick={add} disabled={!draft.trim() || value.length >= MAX}>
          Add
        </Button>
      </div>
      {value.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-2" aria-label="Participants added">
          {value.map((name) => (
            <li
              key={name}
              className="flex items-center gap-1 rounded-full bg-slate-100 py-1 pl-3 pr-1 text-sm"
            >
              {name}
              <button
                type="button"
                onClick={() => onChange(value.filter((n) => n !== name))}
                className="rounded-full px-2 text-slate-600 hover:bg-slate-200"
                aria-label={`Remove ${name}`}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
