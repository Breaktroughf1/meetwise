import { Plus, Users } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Alert, Button, EmptyState, Icon, LoadingRegion, Page, PageHeader, Skeleton, TextField } from '../../components/ui'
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
    <Page width="reading" labelledBy="ws-title" className="space-y-6">
      <PageHeader
        id="ws-title"
        title="Workspaces"
        description="Share meetings with your team. Members can read the workspace’s meetings and update the tasks linked to them."
      />
      {list.isLoading && (
        <LoadingRegion label="Loading workspaces" className="space-y-px overflow-hidden rounded-lg bg-surface shadow-1">
          {[0, 1].map((i) => (
            <div key={i} className="p-4">
              <Skeleton className="h-4 w-1/2" />
            </div>
          ))}
        </LoadingRegion>
      )}
      {list.error && <Alert kind="error">{(list.error as Error).message}</Alert>}
      {list.data &&
        (list.data.length === 0 ? (
          <EmptyState icon={Users} title="You are not in any workspace yet.">
            Create one below, or ask a teammate to invite you.
          </EmptyState>
        ) : (
          <ul className="divide-y divide-border overflow-hidden rounded-lg bg-surface shadow-1">
            {list.data.map((w) => (
              <li key={w.id} className="relative flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-3.5 hover:bg-sunken/60 sm:px-5">
                <Link to={`/workspaces/${w.id}`} className="inline-flex min-w-0 items-center gap-2 font-medium text-text [overflow-wrap:anywhere] after:absolute after:inset-0 after:content-[''] hover:underline">
                  <Icon as={Users} className="text-muted" />
                  {w.name}
                </Link>
                <span className="text-small text-muted tabular-nums">
                  {w.role === 'admin' ? 'Admin' : 'Member'} · {w.members} {w.members === 1 ? 'member' : 'members'}
                </span>
              </li>
            ))}
          </ul>
        ))}
      <form
        className="rounded-lg bg-surface p-5 shadow-1 sm:p-6"
        onSubmit={(e) => {
          e.preventDefault()
          if (name.trim()) create.mutate()
        }}
      >
        <TextField
          label="New workspace name"
          value={name}
          maxLength={80}
          onChange={(e) => setName(e.target.value)}
          trailing={
            <Button type="submit" icon={Plus} disabled={!name.trim()} loading={create.isPending}>
              Create workspace
            </Button>
          }
        />
      </form>
      {create.error && <Alert kind="error">{(create.error as Error).message}</Alert>}
    </Page>
  )
}
