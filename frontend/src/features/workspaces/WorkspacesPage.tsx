import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Spinner } from '../../components/Spinner'
import { Alert, Button, TextField } from '../../components/ui'
import { createWorkspace, listWorkspaces } from '../../lib/api'

/** S-11 list: the workspaces I belong to, and creating one (TEAM-01). */
export function WorkspacesPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const list = useQuery({ queryKey: ['workspaces'], queryFn: listWorkspaces })
  const [name, setName] = useState('')
  const create = useMutation({
    mutationFn: () => createWorkspace(name.trim()),
    onSuccess: (ws) => {
      void queryClient.invalidateQueries({ queryKey: ['workspaces'] })
      navigate(`/workspaces/${ws.id}`)
    },
  })
  return (
    <section aria-labelledby="ws-title" className="max-w-2xl space-y-5">
      <h1 id="ws-title" className="text-2xl font-semibold">
        Workspaces
      </h1>
      <p className="text-sm text-slate-700">
        Share meetings with your team. Members can read the workspace&apos;s meetings and update the
        tasks linked to them.
      </p>
      {list.isLoading && <Spinner label="Loading workspaces" />}
      {list.error && <Alert kind="error">{(list.error as Error).message}</Alert>}
      {list.data &&
        (list.data.length === 0 ? (
          <p className="text-sm text-slate-600">You are not in any workspace yet.</p>
        ) : (
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {list.data.map((w) => (
              <li key={w.id} className="flex items-center justify-between p-4">
                <Link to={`/workspaces/${w.id}`} className="font-medium text-slate-900 hover:underline">
                  {w.name}
                </Link>
                <span className="text-sm text-slate-600">
                  {w.role === 'admin' ? 'Admin' : 'Member'} · {w.members} {w.members === 1 ? 'member' : 'members'}
                </span>
              </li>
            ))}
          </ul>
        ))}
      <form
        className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-end"
        onSubmit={(e) => {
          e.preventDefault()
          if (name.trim()) create.mutate()
        }}
      >
        <TextField
          className="flex-1"
          label="New workspace name"
          value={name}
          maxLength={80}
          onChange={(e) => setName(e.target.value)}
        />
        <Button type="submit" disabled={!name.trim() || create.isPending}>
          Create workspace
        </Button>
      </form>
      {create.error && <Alert kind="error">{(create.error as Error).message}</Alert>}
    </section>
  )
}
