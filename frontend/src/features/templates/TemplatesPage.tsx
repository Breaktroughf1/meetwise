import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Copy, FileText, LayoutTemplate, Pencil, Plus, RotateCw, Sparkles, Trash } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import {
  Alert,
  Button,
  Card,
  Chip,
  Dialog,
  EmptyState,
  IconButton,
  LoadingRegion,
  Notice,
  Page,
  PageHeader,
  SectionHeader,
  Skeleton,
  TextArea,
  TextField,
  useToast,
} from '../../components/ui'
import { createTemplate, deleteTemplate, listTemplates, updateTemplate } from '../../lib/api'
import type { MeetingTemplate } from '../../lib/types'

type EditorState =
  | { mode: 'create'; initial?: { name: string; description: string; instructions: string } }
  | { mode: 'edit'; template: MeetingTemplate }

function TemplateFormDialog({
  state,
  onClose,
}: {
  state: EditorState
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const toast = useToast()
  const isEdit = state.mode === 'edit'
  const [name, setName] = useState(
    isEdit ? state.template.name : (state.initial?.name ?? ''),
  )
  const [description, setDescription] = useState(
    isEdit ? state.template.description : (state.initial?.description ?? ''),
  )
  const [instructions, setInstructions] = useState(
    isEdit ? state.template.instructions : (state.initial?.instructions ?? ''),
  )
  const [formError, setFormError] = useState<string | null>(null)

  const save = useMutation({
    mutationFn: () => {
      if (isEdit) {
        return updateTemplate(state.template.id, {
          name: name.trim(),
          description: description.trim(),
          instructions: instructions.trim(),
        })
      }
      return createTemplate({
        name: name.trim(),
        description: description.trim(),
        instructions: instructions.trim(),
      })
    },
    onSuccess: (saved) => {
      void queryClient.invalidateQueries({ queryKey: ['templates'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      toast({ tone: 'success', message: isEdit ? `Updated “${saved.name}”` : `Created “${saved.name}”` })
      onClose()
    },
  })

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!name.trim()) {
      setFormError('Enter a template name.')
      return
    }
    if (instructions.trim().length < 10) {
      setFormError('Enter at least 10 characters of extraction instructions.')
      return
    }
    setFormError(null)
    save.mutate()
  }

  return (
    <Dialog
      title={isEdit ? 'Edit template' : 'New meeting template'}
      description="Custom templates guide how MeetWise summarizes and extracts decisions and tasks for a specific meeting type."
      size="lg"
      onClose={onClose}
      footer={
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose} disabled={save.isPending}>
            Cancel
          </Button>
          <Button type="submit" form="template-form" loading={save.isPending}>
            {isEdit ? 'Save changes' : 'Create template'}
          </Button>
        </div>
      }
    >
      <form id="template-form" onSubmit={handleSubmit} className="space-y-4">
        {(formError || save.error) && (
          <Alert kind="error">{formError ?? (save.error as Error).message}</Alert>
        )}
        <TextField
          id="tpl-name"
          label="Template name"
          required
          maxLength={80}
          placeholder="e.g. Architecture Design Review, Candidate Interview, Incident Postmortem"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <TextField
          id="tpl-desc"
          label="Short description"
          maxLength={240}
          placeholder="Shown in the template picker when creating a new meeting."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
        <TextArea
          id="tpl-instructions"
          label="AI extraction focus instructions"
          required
          rows={6}
          maxLength={4000}
          hint={`${instructions.trim().length} / 4000 characters · Tell the AI what topics, criteria, risks or commitments to prioritize.`}
          placeholder={
            '- Group key points under: Problem Statement, Proposed Architecture, Trade-offs, and Security Risks.\n' +
            '- Highlight all unresolved design debates as open questions.\n' +
            '- Ensure every follow-up task has a clear owner and target date.'
          }
          value={instructions}
          onChange={(e) => setInstructions(e.target.value)}
        />
      </form>
    </Dialog>
  )
}

function TemplatesSkeleton() {
  return (
    <LoadingRegion label="Loading templates" className="grid gap-3 sm:grid-cols-2">
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className="rounded-lg bg-surface p-4 shadow-1">
          <Skeleton className="h-5 w-44" />
          <Skeleton className="mt-2 h-3.5 w-4/5" />
          <Skeleton className="mt-3 h-14 w-full" />
        </div>
      ))}
    </LoadingRegion>
  )
}

function TemplateCard({
  tpl,
  onEdit,
  onDuplicate,
  onDelete,
}: {
  tpl: MeetingTemplate
  onEdit?: (t: MeetingTemplate) => void
  onDuplicate: (t: MeetingTemplate) => void
  onDelete?: (t: MeetingTemplate) => void
}) {
  return (
    <Card className="flex flex-col justify-between gap-3">
      <div className="space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="font-semibold text-text [overflow-wrap:anywhere]">{tpl.name}</h3>
            {tpl.description && <p className="mt-0.5 text-small text-muted">{tpl.description}</p>}
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <Chip tone={tpl.is_builtin ? 'neutral' : 'accent'} icon={tpl.is_builtin ? LayoutTemplate : Sparkles}>
              {tpl.is_builtin ? 'Built-in' : 'Custom'}
            </Chip>
          </div>
        </div>
        <p className="line-clamp-3 whitespace-pre-line rounded-md bg-sunken/70 px-3 py-2 text-caption text-muted">
          {tpl.instructions}
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5">
        <Link
          to={`/meetings?template=${encodeURIComponent(tpl.slug)}`}
          className="inline-flex items-center gap-1.5 text-caption font-medium text-accent hover:underline"
        >
          <FileText className="h-3.5 w-3.5" aria-hidden="true" />
          {tpl.meeting_count} {tpl.meeting_count === 1 ? 'meeting' : 'meetings'}
        </Link>
        <div className="flex items-center gap-1">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            icon={Copy}
            onClick={() => onDuplicate(tpl)}
          >
            Duplicate
          </Button>
          {!tpl.is_builtin && onEdit && (
            <IconButton
              label={`Edit ${tpl.name}`}
              icon={Pencil}
              variant="ghost"
              onClick={() => onEdit(tpl)}
            />
          )}
          {!tpl.is_builtin && onDelete && (
            <IconButton
              label={`Delete ${tpl.name}`}
              icon={Trash}
              variant="ghost"
              className="text-muted hover:text-danger"
              onClick={() => onDelete(tpl)}
            />
          )}
        </div>
      </div>
    </Card>
  )
}

export function TemplatesPage() {
  const queryClient = useQueryClient()
  const toast = useToast()
  const [editor, setEditor] = useState<EditorState | null>(null)
  const [pendingDelete, setPendingDelete] = useState<MeetingTemplate | null>(null)

  const { data, isLoading, error, refetch, isRefetching } = useQuery({
    queryKey: ['templates'],
    queryFn: listTemplates,
  })

  const remove = useMutation({
    mutationFn: (id: string) => deleteTemplate(id),
    onSuccess: () => {
      const deletedName = pendingDelete?.name ?? 'template'
      setPendingDelete(null)
      void queryClient.invalidateQueries({ queryKey: ['templates'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      toast({ tone: 'success', message: `Deleted “${deletedName}”` })
    },
  })

  const items = data?.items ?? []
  const customTemplates = items.filter((t) => !t.is_builtin)
  const builtinTemplates = items.filter((t) => t.is_builtin)

  const handleDuplicate = (tpl: MeetingTemplate) => {
    setEditor({
      mode: 'create',
      initial: {
        name: `${tpl.name} (Copy)`.slice(0, 80),
        description: tpl.description,
        instructions: tpl.instructions,
      },
    })
  }

  return (
    <Page labelledBy="templates-title">
      <PageHeader
        id="templates-title"
        title="Meeting templates"
        description="Create and manage custom AI extraction templates, or duplicate a built-in persona."
        actions={
          <Button icon={Plus} onClick={() => setEditor({ mode: 'create' })}>
            New template
          </Button>
        }
      />

      {isLoading && <TemplatesSkeleton />}
      {error && (
        <Notice
          tone="danger"
          title="Couldn’t load templates."
          action={
            <Button size="sm" variant="secondary" icon={RotateCw} loading={isRefetching} onClick={() => void refetch()}>
              Try again
            </Button>
          }
        >
          {(error as Error).message}
        </Notice>
      )}
      {remove.error && <Alert kind="error">{(remove.error as Error).message}</Alert>}

      {data && (
        <div className="space-y-8">
          <section aria-labelledby="custom-templates-title" className="space-y-3">
            <SectionHeader
              id="custom-templates-title"
              title={`Your custom templates (${customTemplates.length})`}
              size="heading"
            />
            {customTemplates.length === 0 ? (
              <EmptyState
                icon={Sparkles}
                title="No custom templates yet"
                action={
                  <Button icon={Plus} onClick={() => setEditor({ mode: 'create' })}>
                    Create your first template
                  </Button>
                }
              >
                Create a custom template to tailor meeting summaries for standups, client reviews, interviews, or postmortems.
              </EmptyState>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {customTemplates.map((tpl) => (
                  <TemplateCard
                    key={tpl.id}
                    tpl={tpl}
                    onEdit={(t) => setEditor({ mode: 'edit', template: t })}
                    onDuplicate={handleDuplicate}
                    onDelete={(t) => setPendingDelete(t)}
                  />
                ))}
              </div>
            )}
          </section>

          <section aria-labelledby="builtin-templates-title" className="space-y-3">
            <SectionHeader
              id="builtin-templates-title"
              title={`Built-in templates (${builtinTemplates.length})`}
              size="heading"
            />
            <div className="grid gap-3 sm:grid-cols-2">
              {builtinTemplates.map((tpl) => (
                <TemplateCard key={tpl.id} tpl={tpl} onDuplicate={handleDuplicate} />
              ))}
            </div>
          </section>
        </div>
      )}

      {editor && <TemplateFormDialog state={editor} onClose={() => setEditor(null)} />}

      {pendingDelete && (
        <ConfirmDialog
          title={`Delete “${pendingDelete.name}”?`}
          body="This removes the custom template from your template picker. Existing meetings created with it keep all of their notes and remain filterable."
          confirmLabel="Delete template"
          busy={remove.isPending}
          onConfirm={() => remove.mutate(pendingDelete.id)}
          onCancel={() => setPendingDelete(null)}
        />
      )}
    </Page>
  )
}
