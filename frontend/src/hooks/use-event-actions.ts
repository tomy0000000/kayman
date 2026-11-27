import { type QueryKey, useQuery } from '@tanstack/react-query'
import { useMemo, useState } from 'react'

import { type EventSheetState } from '@/components/event/event-sheet'
import { toast } from '@/components/ui/toast'
import {
  type ClearEventData,
  type DeleteEventData,
  type EventCreate,
  type EventReadDetailed,
  type Options,
  type ReadEventsData,
  createEvent,
  updateEvent
} from '@/lib/client'
import {
  clearEventMutation,
  deleteEventMutation,
  readAccountsOptions,
  readCategoriesOptions,
  readCurrenciesOptions,
  readEventsClearableOptions,
  readEventsOptions,
  readEventsQueryKey,
  readTransactionTagsOptions,
  readTransactionsQueryKey
} from '@/lib/client/@tanstack/react-query.gen'
import { type Client } from '@/lib/client/client'
import { REFERENCE_STALE_TIME } from '@/lib/constants'
import { syncEventEntries } from '@/lib/event-entries'
import {
  hasEventChanges,
  predictEvent,
  syncEventTransactions
} from '@/lib/events'
import { cacheUpdate, useOptimisticMutation } from '@/lib/optimistic'
import {
  type EventEntryPayload,
  type EventSubmit,
  type TransactionPayload
} from '@/lib/types'

interface UseEventActionsOptions {
  // Query of the list on screen; without it a create only refetches.
  listQuery?: ReadEventsData['query']
  // Rows that embed the event outside the events list, refetched after a change.
  rowsQueryKey?: QueryKey
}

// Everything a page listing events needs to act on a row: the create/edit
// sheet, the delete confirmation, and the reference data both of them read.
// Routes still own the rendering (and what a page shows around it), they just
// share this wiring instead of repeating it.
export function useEventActions(
  client: Client,
  { listQuery, rowsQueryKey }: UseEventActionsOptions = {}
) {
  const rowsRefetch = rowsQueryKey ? [{ queryKey: rowsQueryKey }] : []

  // The state outlives `open` so the sheet keeps its body while closing.
  const [sheet, setSheet] = useState<{
    open: boolean
    state: EventSheetState
  }>({ open: false, state: { mode: 'new' } })

  const editingEvent = sheet.state.mode === 'edit' ? sheet.state.event : null

  const [viewEventId, setViewEventId] = useState<number | null>(null)

  const openSheet = (state: EventSheetState) => setSheet({ open: true, state })

  const openEventView = (eventId: number) => {
    setViewEventId(eventId)
    setSheet({ open: true, state: { mode: 'view', event: null } })
  }

  const { data: viewEvents } = useQuery({
    ...readEventsOptions({
      query: { event_ids: viewEventId != null ? [viewEventId] : [] }
    }),
    enabled: viewEventId != null,
    meta: { errorMessage: 'Failed to fetch event' }
  })

  // Resolved during render rather than pushed into state by an effect, so the
  // receipt swaps in the moment the fetch lands.
  const sheetState: EventSheetState =
    sheet.state.mode === 'view' && sheet.state.event === null
      ? { mode: 'view', event: viewEvents?.[0] ?? null }
      : sheet.state

  const viewingEvent = sheetState.mode === 'view' ? sheetState.event : null

  const { data: accounts } = useQuery({
    ...readAccountsOptions(),
    enabled: sheet.open
  })

  const { mutate, isPending: isMutationPending } = useOptimisticMutation(
    {
      mutationFn: async ({ body, transactions, entries }: EventSubmit) => {
        let event: { id: number }
        if (!editingEvent) {
          const { data } = await createEvent({
            client,
            body,
            throwOnError: true
          })
          event = data
        } else if (hasEventChanges(body, editingEvent)) {
          const { data } = await updateEvent({
            client,
            path: { event_id: editingEvent.id },
            body,
            throwOnError: true
          })
          event = data
        } else {
          // Only the transactions or entries changed, so the event needs no patch.
          event = editingEvent
        }

        await syncEventTransactions({
          client,
          eventId: event.id,
          transactions,
          previousEvent: editingEvent,
          createdAt: body.timestamp
        })

        await syncEventEntries({
          client,
          eventId: event.id,
          entries,
          previousEntries: editingEvent?.entries ?? []
        })

        return event
      },
      onSuccess: () =>
        toast.add({
          title: `Event ${editingEvent ? 'updated' : 'created'}`,
          type: 'success'
        }),
      meta: {
        errorMessage: `Failed to ${editingEvent ? 'update' : 'create'} event`
      }
    },
    [
      editingEvent
        ? cacheUpdate<EventReadDetailed[], EventSubmit>(
            readEventsQueryKey(),
            (events, { body, transactions, entries }) =>
              events.map((event) =>
                event.id === editingEvent.id
                  ? predictEvent(
                      body,
                      transactions,
                      entries,
                      accounts ?? [],
                      event
                    )
                  : event
              )
          )
        : listQuery
          ? cacheUpdate<EventReadDetailed[], EventSubmit>(
              readEventsQueryKey({ query: listQuery }),
              (events, { body, transactions, entries }) => {
                const instant = Date.parse(body.timestamp)
                // Mirror the backend's half-open [start, end) filter.
                if (
                  (listQuery.start && instant < Date.parse(listQuery.start)) ||
                  (listQuery.end && Date.parse(listQuery.end) <= instant)
                )
                  return events
                const created = predictEvent(
                  body,
                  transactions,
                  entries,
                  accounts ?? []
                )
                let at = events.findIndex(
                  (event) => Date.parse(event.timestamp) > instant
                )
                if (at === -1) at = events.length
                return [...events.slice(0, at), created, ...events.slice(at)]
              }
            )
          : { queryKey: readEventsQueryKey() },
      { queryKey: readEventsQueryKey() },
      { queryKey: readTransactionsQueryKey() },
      ...rowsRefetch
    ]
  )

  // The event outlives `open` so the dialog keeps its body while closing.
  const [deletion, setDeletion] = useState<{
    open: boolean
    event: EventReadDetailed | null
  }>({ open: false, event: null })

  const { mutate: mutateDelete, isPending: isDeletePending } =
    useOptimisticMutation(
      {
        ...deleteEventMutation(),
        onSuccess: () => toast.add({ title: 'Event deleted', type: 'success' }),
        meta: { errorMessage: 'Failed to delete event' }
      },
      [
        cacheUpdate<EventReadDetailed[], Options<DeleteEventData>>(
          readEventsQueryKey(),
          (events, { path }) => events.filter((event) => event.id !== path.id)
        ),
        { queryKey: readTransactionsQueryKey() },
        ...rowsRefetch
      ]
    )

  const { mutate: mutateClear, isPending: isClearPending } =
    useOptimisticMutation(
      {
        ...clearEventMutation(),
        onSuccess: () => toast.add({ title: 'Event cleared', type: 'success' }),
        meta: { errorMessage: 'Failed to clear event' }
      },
      [
        cacheUpdate<EventReadDetailed[], Options<ClearEventData>>(
          readEventsQueryKey(),
          (events, { path, body }) =>
            events.map((event) =>
              event.id === path.event_id
                ? { ...event, cleared_at: body.cleared_at }
                : event
            )
        )
      ]
    )

  const isFormOpen = sheet.open && sheet.state.mode !== 'view'

  const { data: currencies } = useQuery({
    ...readCurrenciesOptions(),
    enabled: isFormOpen,
    staleTime: REFERENCE_STALE_TIME
  })

  const { data: transactionTags } = useQuery({
    ...readTransactionTagsOptions(),
    enabled: isFormOpen,
    staleTime: REFERENCE_STALE_TIME
  })

  const { data: clearable, isLoading: isClearableLoading } = useQuery({
    ...readEventsClearableOptions({
      query: { ids: viewingEvent ? [viewingEvent.id] : [] }
    }),
    enabled: sheet.open && !!viewingEvent && !viewingEvent.cleared_at
  })

  // Categories back both the form and the table's summary column.
  const { data: categories } = useQuery({
    ...readCategoriesOptions(),
    staleTime: REFERENCE_STALE_TIME
  })

  // An id -> name lookup so entries (which reference `category_id`) can render
  // names.
  const categoryNames = useMemo(
    () =>
      new Map(
        (categories ?? []).map((category) => [category.id, category.name])
      ),
    [categories]
  )

  return {
    categoryNames,
    openSheet,
    openEventView,
    // Spread onto EventsTable.
    tableHandlers: {
      onEventView: (event: EventReadDetailed) =>
        openSheet({ mode: 'view', event }),
      onEventEdit: (event: EventReadDetailed) =>
        openSheet({ mode: 'edit', event }),
      onEventDuplicate: (event: EventReadDetailed) =>
        openSheet({ mode: 'duplicate', event }),
      onEventDelete: (event: EventReadDetailed) =>
        setDeletion({ open: true, event })
    },
    // Spread onto EventSheet. `seedDate` stays with the page, which is the only
    // one that knows which day a new event should default to.
    sheetProps: {
      open: sheet.open,
      state: sheetState,
      onOpenChange: (open: boolean) =>
        setSheet((current) => ({ ...current, open })),
      accounts: accounts ?? [],
      categories: categories ?? [],
      categoryNames,
      currencies: currencies ?? [],
      transactionTags: transactionTags ?? [],
      onSubmit: (
        body: EventCreate,
        transactions: TransactionPayload[],
        entries: EventEntryPayload[]
      ) => {
        setSheet((current) => ({ ...current, open: false }))
        mutate({ body, transactions, entries })
      },
      isPending: isMutationPending,
      clearErrors: viewingEvent
        ? (clearable?.[viewingEvent.id]?.errors ?? [])
        : [],
      isClearableLoading,
      isClearPending,
      onClear: () => {
        if (!viewingEvent) return
        setSheet((current) => ({ ...current, open: false }))
        mutateClear({
          path: { event_id: viewingEvent.id },
          body: { cleared_at: new Date().toISOString() }
        })
      }
    },
    // Spread onto EventDeleteDialog.
    deleteDialogProps: {
      open: deletion.open,
      onOpenChange: (open: boolean) =>
        setDeletion((current) => ({ ...current, open })),
      event: deletion.event,
      isPending: isDeletePending,
      onConfirm: () => {
        if (!deletion.event) return
        setDeletion((current) => ({ ...current, open: false }))
        mutateDelete({ path: { id: deletion.event.id } })
      }
    }
  }
}
