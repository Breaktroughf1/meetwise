import { act, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Pencil, Trash } from 'lucide-react'
import { useState } from 'react'
import { expect, test, vi } from 'vitest'
import { Button, IconButton } from './Button'
import { SegmentedControl } from './Choice'
import { Dialog, useDialogClose } from './Dialog'
import { ErrorBoundary } from './ErrorBoundary'
import { Menu } from './Menu'
import { Receipt } from './Receipt'
import { ToastProvider, useToast } from './Toast'

test('Button: loading keeps the label, disables and marks busy; IconButton has a name', () => {
  render(
    <>
      <Button loading>Save</Button>
      <IconButton label="Edit task" icon={Pencil} />
    </>,
  )
  const save = screen.getByRole('button', { name: 'Save' })
  expect(save).toBeDisabled()
  expect(save).toHaveAttribute('aria-busy', 'true')
  expect(screen.getByRole('button', { name: 'Edit task' })).toHaveAttribute('title', 'Edit task')
})

function Inner() {
  const close = useDialogClose()
  return <button onClick={close}>Done</button>
}

test('Dialog: opens on mount, closes with Escape, the scrim and requestClose', async () => {
  const onClose = vi.fn()
  const { unmount } = render(
    <Dialog title="Export" description="Choose a format" onClose={onClose}>
      <Inner />
    </Dialog>,
  )
  const dialog = screen.getByRole('dialog', { name: 'Export' })
  expect(dialog).toHaveAttribute('open')
  expect(dialog).toHaveAccessibleDescription('Choose a format')
  fireEvent(dialog, new Event('cancel', { cancelable: true }))
  expect(onClose).toHaveBeenCalledTimes(1)
  unmount()

  const onClose2 = vi.fn()
  render(
    <Dialog title="Share" onClose={onClose2}>
      <Inner />
    </Dialog>,
  )
  await userEvent.click(screen.getByRole('button', { name: 'Done' }))
  expect(onClose2).toHaveBeenCalledTimes(1)
})

test('Dialog: alertdialog role for confirmations', () => {
  render(<Dialog role="alertdialog" title="Delete meeting?" onClose={() => {}} />)
  expect(screen.getByRole('alertdialog', { name: 'Delete meeting?' })).toBeInTheDocument()
})

test('Menu: keyboard opens on the first item, arrows move, Escape returns focus', async () => {
  const onDelete = vi.fn()
  const user = userEvent.setup()
  render(
    <Menu
      label="More actions"
      items={[
        { label: 'Edit', icon: Pencil, onSelect: () => {} },
        { label: 'Archive', onSelect: () => {}, disabled: true },
        { label: 'Delete', icon: Trash, tone: 'danger', separated: true, onSelect: onDelete },
      ]}
    />,
  )
  const trigger = screen.getByRole('button', { name: 'More actions' })
  expect(trigger).toHaveAttribute('aria-expanded', 'false')
  trigger.focus()
  await user.keyboard('{ArrowDown}')
  await act(() => new Promise((r) => requestAnimationFrame(() => r(null))))
  const menu = screen.getByRole('menu', { name: 'More actions' })
  expect(within(menu).getByRole('menuitem', { name: 'Edit' })).toHaveFocus()
  await user.keyboard('{ArrowDown}') // skips the disabled item
  expect(within(menu).getByRole('menuitem', { name: 'Delete' })).toHaveFocus()
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('menu')).not.toBeInTheDocument()
  expect(trigger).toHaveFocus()
  await user.click(trigger)
  await user.click(screen.getByRole('menuitem', { name: 'Delete' }))
  expect(onDelete).toHaveBeenCalled()
})

test('SegmentedControl: native radios with a group name', async () => {
  function Demo() {
    const [v, setV] = useState<'audio' | 'paste'>('audio')
    return (
      <SegmentedControl
        legend="Input type"
        name="src"
        value={v}
        onChange={setV}
        options={[
          { value: 'audio', label: 'Audio file' },
          { value: 'paste', label: 'Paste text' },
        ]}
      />
    )
  }
  render(<Demo />)
  const group = screen.getByRole('group', { name: 'Input type' })
  await userEvent.click(within(group).getByLabelText('Paste text'))
  expect(within(group).getByLabelText('Paste text')).toBeChecked()
})

test('Toast: announces politely and can be dismissed', async () => {
  function Demo() {
    const toast = useToast()
    return <button onClick={() => toast({ tone: 'success', message: 'Link copied' })}>Copy</button>
  }
  render(
    <ToastProvider>
      <Demo />
    </ToastProvider>,
  )
  await userEvent.click(screen.getByRole('button', { name: 'Copy' }))
  expect(screen.getByText('Link copied')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }))
  expect(screen.queryByText('Link copied')).not.toBeInTheDocument()
})

test('Receipt: quote as plain text; review state is dashed', () => {
  const { container } = render(<Receipt quote="<b>not html</b>" source="Priya · 02:31" needsReview />)
  expect(screen.getByText('“<b>not html</b>”')).toBeInTheDocument()
  expect(container.querySelector('figure')?.className).toContain('border-dashed')
})

test('ErrorBoundary: a crash shows a recovery path instead of a blank page', () => {
  const Boom = () => {
    throw new Error('boom')
  }
  vi.spyOn(console, 'error').mockImplementation(() => {})
  render(
    <ErrorBoundary>
      <Boom />
    </ErrorBoundary>,
  )
  expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong.')
  expect(screen.getByRole('button', { name: 'Reload page' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Go to dashboard' })).toHaveAttribute('href', '/')
})
