/**
 * Income management page: search, source/date/amount/currency filters, sorting, pagination, CRUD.
 */

import { api, buildQuery } from '../js/api.js'
import { el, formatCurrency, formatDate, formatDateTimeSafe, icon } from './_helpers.js'
import { getState } from '../js/state.js'
import { createSkeletonLoader } from '../components/alerts.js'
import { openConfirmModal, openDetailsModal, openRecordModal } from '../components/modal.js'
import { createPagination } from '../components/pagination.js'
import { createDataTable } from '../components/tables.js'

const filterState = {
  search: '',
  source: '',
  startDate: '',
  endDate: '',
  minAmount: '',
  maxAmount: '',
  currency: '',
  sortBy: 'date',
  sortOrder: 'desc',
  skip: 0,
  limit: 25,
}

export async function renderIncomePage(container, { onDataChanged, onError, isStale }) {
  const state = getState()
  const incomeCategories = state.categories.filter((c) => c.kind === 'income' || c.kind === 'both')
  let loadSeq = 0

  const searchInput = el('input', {
    type: 'search',
    placeholder: 'Search description or income source...',
    value: filterState.search,
  })
  const sourceSelect = el(
    'select',
    { className: 'filter-control' },
    [
      el('option', { value: '' }, 'All sources'),
      ...incomeCategories.map((c) =>
        el('option', { value: c.name, selected: filterState.source === c.name }, c.name)
      ),
    ]
  )
  const startInput = el('input', { type: 'date', className: 'filter-control', value: filterState.startDate })
  const endInput = el('input', { type: 'date', className: 'filter-control', value: filterState.endDate })
  const minInput = el('input', {
    type: 'number',
    min: '0.01',
    step: 'any',
    placeholder: 'Min',
    className: 'filter-control',
    value: filterState.minAmount,
  })
  const maxInput = el('input', {
    type: 'number',
    min: '0.01',
    step: 'any',
    placeholder: 'Max',
    className: 'filter-control',
    value: filterState.maxAmount,
  })
  const currencySelect = el(
    'select',
    { className: 'filter-control' },
    [
      el('option', { value: '', selected: filterState.currency === '' }, 'All currencies'),
      ...state.currencies.map((c) =>
        el('option', { value: c.code, selected: filterState.currency === c.code }, c.code)
      ),
    ]
  )

  const tableHost = el('div')
  const pagerHost = el('div')

  async function loadIncome() {
    const seq = ++loadSeq
    tableHost.innerHTML = ''
    pagerHost.innerHTML = ''
    tableHost.appendChild(createSkeletonLoader(3))

    const params = {
      search: filterState.search.trim(),
      source: filterState.source,
      start_date: filterState.startDate,
      end_date: filterState.endDate,
      min_amount: filterState.minAmount,
      max_amount: filterState.maxAmount,
      currency: filterState.currency,
      sort_by: filterState.sortBy,
      sort_order: filterState.sortOrder,
      skip: filterState.skip,
      limit: filterState.limit,
    }

    try {
      const data = await api.get(`/api/income${buildQuery(params)}`)
      if (seq !== loadSeq || (isStale && isStale())) return
      const rows = data.items || []

      tableHost.innerHTML = ''
      tableHost.appendChild(
        createDataTable({
          columns: [
            {
              key: 'description',
              label: 'Description',
              sortKey: 'description',
              cellClass: 'cell-primary',
              render: (r) => r.description,
            },
            {
              key: 'source',
              label: 'Source',
              sortKey: 'category',
              render: (r) => el('span', { className: 'tag green' }, r.source),
            },
            {
              key: 'income_date',
              label: 'Date',
              sortKey: 'date',
              render: (r) => formatDate(r.income_date),
            },
            {
              key: 'currency',
              label: 'Currency',
              render: (r) => el('span', { className: 'tag neutral' }, r.currency),
            },
            {
              key: 'amount',
              label: 'Amount',
              sortKey: 'amount',
              cellClass: 'amount-cell',
              render: (r) =>
                el(
                  'span',
                  { className: 'positive' },
                  `+${formatCurrency(r.amount, r.currency, state.currencies)}`
                ),
            },
          ],
          rows,
          sortBy: filterState.sortBy,
          sortOrder: filterState.sortOrder,
          onSort: (colKey) => {
            if (filterState.sortBy === colKey) {
              filterState.sortOrder = filterState.sortOrder === 'asc' ? 'desc' : 'asc'
            } else {
              filterState.sortBy = colKey
              filterState.sortOrder = colKey === 'date' || colKey === 'amount' ? 'desc' : 'asc'
            }
            filterState.skip = 0
            loadIncome()
          },
          actions: [
            { label: 'View details', icon: 'eye', onClick: (r) => openDetails(r.id) },
            { label: 'Edit', icon: 'edit', onClick: (r) => openModalForRecord(r) },
            { label: 'Delete', icon: 'trash', danger: true, onClick: (r) => confirmDelete(r) },
          ],
          emptyTitle: 'No income records found',
          emptyText: 'Add a salary, freelance, or other income entry to start tracking earnings.',
          emptyActionLabel: 'Add income',
          onEmptyAction: () => openModalForRecord(null),
        })
      )

      pagerHost.innerHTML = ''
      pagerHost.appendChild(
        createPagination({
          skip: data.skip ?? filterState.skip,
          limit: data.limit ?? filterState.limit,
          total: data.total ?? rows.length,
          hasMore: data.has_more,
          onPageChange: (nextSkip) => {
            filterState.skip = nextSkip
            loadIncome()
          },
          onLimitChange: (nextLimit) => {
            filterState.limit = nextLimit
            filterState.skip = 0
            loadIncome()
          },
        })
      )
    } catch (err) {
      if (seq !== loadSeq || (isStale && isStale())) return
      tableHost.innerHTML = ''
      if (onError) onError(err?.message || 'Unable to load income records.')
    }
  }

  async function openDetails(id) {
    try {
      const record = await api.get(`/api/income/${id}`)
      openDetailsModal({
        title: 'Income details',
        rows: [
          ['Description', record.description],
          ['Source', record.source],
          ['Amount', formatCurrency(record.amount, record.currency, state.currencies)],
          ['Currency', record.currency],
          ['Income date', formatDate(record.income_date)],
          ['Created at', formatDateTimeSafe(record.created_at)],
          ['Updated at', formatDateTimeSafe(record.updated_at)],
        ],
        onEdit: () => openModalForRecord(record),
      })
    } catch (err) {
      if (onError) onError(err?.message || 'Unable to fetch income details.')
    }
  }

  function openModalForRecord(record) {
    openRecordModal({
      kind: 'income',
      initial: record,
      categories: state.categories,
      currencies: state.currencies,
      defaultCurrency: record?.currency || state.selectedCurrency,
      onSave: async (payload) => {
        if (record?.id) {
          await api.put(`/api/income/${record.id}`, payload)
          await onDataChanged('Income updated successfully.')
        } else {
          await api.post('/api/income', payload)
          await onDataChanged('Income added successfully.')
        }
      },
    })
  }

  function confirmDelete(record) {
    openConfirmModal({
      title: 'Delete income record?',
      message: `Delete "${record.description}" (${formatCurrency(record.amount, record.currency, state.currencies)})? This action cannot be undone.`,
      confirmLabel: 'Delete income',
      onConfirm: async () => {
        await api.delete(`/api/income/${record.id}`)
        await onDataChanged('Income record deleted.')
      },
    })
  }

  let debounceTimer = null
  const resetAndReload = () => {
    filterState.skip = 0
    loadIncome()
  }

  searchInput.addEventListener('input', () => {
    filterState.search = searchInput.value
    clearTimeout(debounceTimer)
    debounceTimer = setTimeout(resetAndReload, 260)
  })
  sourceSelect.addEventListener('change', () => {
    filterState.source = sourceSelect.value
    resetAndReload()
  })
  startInput.addEventListener('change', () => {
    filterState.startDate = startInput.value
    resetAndReload()
  })
  endInput.addEventListener('change', () => {
    filterState.endDate = endInput.value
    resetAndReload()
  })
  minInput.addEventListener('change', () => {
    filterState.minAmount = minInput.value
    resetAndReload()
  })
  maxInput.addEventListener('change', () => {
    filterState.maxAmount = maxInput.value
    resetAndReload()
  })
  currencySelect.addEventListener('change', () => {
    filterState.currency = currencySelect.value
    resetAndReload()
  })

  const clearFiltersBtn = el(
    'button',
    {
      type: 'button',
      className: 'secondary-button',
      onClick: () => {
        Object.assign(filterState, {
          search: '',
          source: '',
          startDate: '',
          endDate: '',
          minAmount: '',
          maxAmount: '',
          currency: '',
          skip: 0,
        })
        renderIncomePage(container, { onDataChanged, onError, isStale })
      },
    },
    'Reset filters'
  )

  const panel = el('section', { className: 'panel' }, [
    el('div', { className: 'panel-head' }, [
      el('div', {}, [
        el('h2', {}, 'Income'),
        el('p', {}, 'Track salary, freelance work, dividends, and other earnings'),
      ]),
      el('div', { className: 'panel-actions' }, [
        clearFiltersBtn,
        el(
          'button',
          { type: 'button', className: 'primary-button', onClick: () => openModalForRecord(null) },
          [icon('plus', 15), el('span', {}, 'Add income')]
        ),
      ]),
    ]),
    el('div', { className: 'filter-bar' }, [
      el('div', { className: 'filter-group search-group' }, [
        el('label', {}, 'Search'),
        el('div', { className: 'search-input-wrap' }, [icon('search', 15), searchInput]),
      ]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Source'), sourceSelect]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'From date'), startInput]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'To date'), endInput]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Min amount'), minInput]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Max amount'), maxInput]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Currency'), currencySelect]),
    ]),
    tableHost,
    pagerHost,
  ])

  container.innerHTML = ''
  container.appendChild(panel)
  await loadIncome()
}
