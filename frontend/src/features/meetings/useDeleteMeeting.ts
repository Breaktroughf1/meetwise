import { useMutation, useQueryClient } from '@tanstack/react-query'
import { deleteMeeting } from '../../lib/api'

export function useDeleteMeeting(onDone?: () => void) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => deleteMeeting(id),
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: ['meeting', id] })
      void queryClient.invalidateQueries({ queryKey: ['meetings'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      onDone?.()
    },
  })
}

export const DELETE_BODY =
  'This permanently deletes the recording, transcript, notes and tasks for this meeting.'
