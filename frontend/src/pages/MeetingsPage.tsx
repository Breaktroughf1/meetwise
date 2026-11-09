import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Spinner } from '../components/Spinner'
import { Alert } from '../components/ui'
import { MeetingsList } from '../features/meetings/MeetingsList'
import { listMeetings } from '../lib/api'

export function MeetingsPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ['meetings'], queryFn: listMeetings })
  return (
    <section aria-labelledby="meetings-title" className="space-y-4">
      <h1 id="meetings-title" className="text-2xl font-semibold">
        Meetings
      </h1>
      {isLoading && <Spinner label="Loading meetings" />}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {data &&
        (data.items.length === 0 ? (
          <p className="text-slate-600">
            No meetings yet.{' '}
            <Link to="/meetings/new" className="text-indigo-700 underline">
              Upload your first meeting
            </Link>
          </p>
        ) : (
          <MeetingsList meetings={data.items} />
        ))}
    </section>
  )
}
