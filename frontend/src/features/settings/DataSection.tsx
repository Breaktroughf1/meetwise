import { Download } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Alert, Button, SuccessText } from '../../components/ui'
import { downloadMyData } from '../../lib/api'
import { saveFile } from '../../lib/download'

/** PRV-03: one JSON file with the profile and every meeting the user owns. */
export function DataSection() {
  const [done, setDone] = useState(false)
  const download = useMutation({
    mutationFn: () => downloadMyData(),
    onSuccess: ({ blob, filename }) => {
      saveFile(blob, filename)
      setDone(true)
    },
  })
  return (
    <section aria-labelledby="data-title" className="rounded-lg bg-surface p-5 shadow-1 sm:p-6">
      <h2 id="data-title" className="text-heading font-semibold">
        Download my data
      </h2>
      <p className="mt-1 text-small text-muted">
        A JSON file with your profile and every meeting you created: transcripts, notes, decisions, action items
        and feedback. Audio recordings are not included.
      </p>
      <div className="mt-3">
        <Button
          variant="secondary"
          icon={Download}
          type="button"
          onClick={() => {
            setDone(false)
            download.mutate()
          }}
          disabled={download.isPending}
        >
          {download.isPending ? 'Preparing…' : 'Download my data'}
        </Button>
      </div>
      {done && (
        <SuccessText className="mt-3">Downloaded</SuccessText>
      )}
      {download.error && <Alert kind="error">{(download.error as Error).message}</Alert>}
    </section>
  )
}
