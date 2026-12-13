/**
 * Unified Financial Ledger (Transactions) page combining Expenses and Income from FastAPI.
 * Supports type tabs, search, category/source, date range, amount range, currency filters,
 * sorting, summary totals (for single-currency selections), and pagination.
 */

import { api, buildQuery } from '../js/api.js'
import { el, formatCurrency, formatDate, icon } from '../js/formatters.js'
import { getState } from '../js/state.js'
import { createSkeletonLoader } from '../components/alerts.js'
import { openConfirmModal, openDetailsModal, openRecordModal } from '../components/modal.js'
import { createPagination } from '../components/pagination.js'
import { createDataTable } from '../components/tables.js'

const filterState = {
  type: 'all', // 'all' | 'expense' | 'income'
  search: '',
  category: '',
  startDate: '',
  endDate: '',
  minAmount: '',
  maxAmount: '',
  currency: '',
  sortBy: 'date', // 'date' | 'amount' | 'description'
  sortOrder: 'desc',
  skip: 0,
  limit: 25,
}

export async function renderTransactionsPage(container, { onDataChanged, onError, isStale }) {
  const state = getState()
  const activeCurrency = filterState.currency || state.selectedCurrency
  let loadSeq = 0

  const typeTabs = el('div', { className: 'segmented', role: 'tablist', 'aria-label': 'Transaction type' }, [
    el(
      'button',
      {
        type: 'button',
        className: filterState.type === 'all' ? 'active' : '',
        onClick: () => {
          filterState.type = 'all'
          filterState.category = ''
          filterState.skip = 0
          renderTransactionsPage(container, { onDataChanged, onError, isStale })
        },
      },
      'All'
    ),
    el(
      'button',
      {
        type: 'button',
        className: filterState.type === 'expense' ? 'active' : '',
        onClick: () => {
          filterState.type = 'expense'
          filterState.category = ''
          filterState.skip = 0
          renderTransactionsPage(container, { onDataChanged, onError, isStale })
        },
      },
      'Expenses'
    ),
    el(
      'button',
      {
        type: 'button',
        className: filterState.type === 'income' ? 'active' : '',
        onClick: () => {
          filterState.type = 'income'
          filterState.category = ''
          filterState.skip = 0
          renderTransactionsPage(container, { onDataChanged, onError, isStale })
        },
      },
      'Income'
    ),
  ])

  const filteredCategories = state.categories.filter((c) => {
    if (filterState.type === 'expense') return c.kind === 'expense' || c.kind === 'both'
    if (filterState.type === 'income') return c.kind === 'income' || c.kind === 'both'
    return true
  })

  const searchInput = el('input', {
    type: 'search',
    placeholder: 'Search description or category...',
    value: filterState.search,
  })
  const catSelect = el(
    'select',
    { className: 'filter-control', 'aria-label': 'Filter by category or source' },
    [
      el('option', { value: '' }, 'All categories'),
      ...filteredCategories.map((c) =>
        el('option', { value: c.name, selected: filterState.category === c.name }, c.name)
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
      el('option', { value: '', selected: filterState.currency === '' }, `Selected (${state.selectedCurrency})`),
      el('option', { value: 'ALL', selected: filterState.currency === 'ALL' }, 'All currencies'),
      ...state.currencies.map((c) =>
        el('option', { value: c.code, selected: filterState.currency === c.code }, c.code)
      ),
    ]
  )

  const summaryHost = el('div')
  const tableHost = el('div')
  const pagerHost = el('div')

  async function loadRows() {
    const seq = ++loadSeq
    summaryHost.innerHTML = ''
    tableHost.innerHTML = ''
    pagerHost.innerHTML = ''
    tableHost.appendChild(createSkeletonLoader(3))

    const queryCurrency = filterState.currency === 'ALL' ? '' : activeCurrency
    const baseParams = {
      search: filterState.search.trim(),
      start_date: filterState.startDate,
      end_date: filterState.endDate,
      min_amount: filterState.minAmount,
      max_amount: filterState.maxAmount,
      currency: queryCurrency,
      sort_by: filterState.sortBy,
      sort_order: filterState.sortOrder,
      limit: 200,
    }

    try {
      const requests = []
      if (filterState.type === 'all' || filterState.type === 'expense') {
        requests.push(
          api
            .get(`/api/expenses${buildQuery({ ...baseParams, category: filterState.category })}`)
            .then((res) =>
              (res.items || []).map((item) => ({
                ...item,
                tx_type: 'expense',
                label: item.category,
                tx_date: item.expense_date,
              }))
            )
        )
      }
      if (filterState.type === 'all' || filterState.type === 'income') {
        requests.push(
          api
            .get(`/api/income${buildQuery({ ...baseParams, source: filterState.category })}`)
            .then((res) =>
              (res.items || []).map((item) => ({
                ...item,
                tx_type: 'income',
                label: item.source,
                tx_date: item.income_date,
              }))
            )
        )
      }

      const chunks = await Promise.all(requests)
      if (seq !== loadSeq || (isStale && isStale())) return

      const combined = chunks.flat().sort((a, b) => {
        let cmp = 0
        if (filterState.sortBy === 'amount') {
          cmp = Number(a.amount) - Number(b.amount)
        } else if (filterState.sortBy === 'description') {
          cmp = String(a.description).localeCompare(String(b.description))
        } else {
          cmp = String(a.tx_date).localeCompare(String(b.tx_date))
        }
        return filterState.sortOrder === 'asc' ? cmp : -cmp
      })

      const total = combined.length
      if (filterState.skip >= total && total > 0) {
        filterState.skip = Math.max(0, Math.floor((total - 1) / filterState.limit) * filterState.limit)
      }
      const pageRows = combined.slice(filterState.skip, filterState.skip + filterState.limit)

      // Ledger summary strip (never mix currencies when 'ALL' contains multiple currencies)
      const distinctCurrencies = [...new Set(combined.map((r) => r.currency))]
      if (combined.length > 0) {
        if (distinctCurrencies.length <= 1) {
          const currCode = distinctCurrencies[0] || activeCurrency
          const totalIn = combined
            .filter((r) => r.tx_type === 'income')
            .reduce((acc, r) => acc + Number(r.amount || 0), 0)
          const totalOut = combined
            .filter((r) => r.tx_type === 'expense')
            .reduce((acc, r) => acc + Number(r.amount || 0), 0)
          const net = totalIn - totalOut

          summaryHost.appendChild(
            el('div', { className: 'ledger-summary' }, [
              el('div', { className: 'ledger-stat' }, [
                el('small', {}, 'Matched Entries'),
                el('b', {}, String(total)),
              ]),
              el('div', { className: 'ledger-stat' }, [
                el('small', {}, 'Filtered Inflow'),
                el('b', { className: 'positive' }, formatCurrency(totalIn, currCode, state.currencies)),
              ]),
              el('div', { className: 'ledger-stat' }, [
                el('small', {}, 'Filtered Outflow'),
                el('b', { className: 'negative' }, formatCurrency(totalOut, currCode, state.currencies)),
              ]),
              el('div', { className: 'ledger-stat' }, [
                el('small', {}, 'Net Ledger Delta'),
                el(
                  'b',
                  { className: net >= 0 ? 'positive' : 'negative' },
                  formatCurrency(net, currCode, state.currencies)
                ),
              ]),
            ])
          )
        } else {
          summaryHost.appendChild(
            el('div', { className: 'ledger-summary' }, [
              el('div', { className: 'ledger-stat' }, [
                el('small', {}, 'Matched Entries'),
                el('b', {}, String(total)),
              ]),
              el('div', { className: 'ledger-stat' }, [
                el('small', {}, 'Currencies Shown'),
                el('b', {}, distinctCurrencies.join(', ')),
              ]),
            ])
          )
        }
      }

      tableHost.innerHTML = ''
      tableHost.appendChild(
        createDataTable({
          columns: [
            {
              key: 'tx_type',
              label: 'Type',
              render: (r) =>
                el(
                  'span',
                  { className: `tag ${r.tx_type === 'income' ? 'green' : 'red'}` },
                  r.tx_type === 'income' ? 'Income' : 'Expense'
                ),
            },
            {
              key: 'description',
              label: 'Description',
              sortKey: 'description',
              cellClass: 'cell-primary',
              render: (r) => r.description,
            },
            {
              key: 'label',
              label: 'Category / Source',
              render: (r) => el('span', { className: 'tag' }, r.label),
            },
            {
              key: 'tx_date',
              label: 'Date',
              sortKey: 'date',
              render: (r) => formatDate(r.tx_date),
            },
            {
              key: 'amount',
              label: 'Amount',
              sortKey: 'amount',
              cellClass: 'amount-cell',
              render: (r) =>
                el(
                  'span',
                  { className: r.tx_type === 'income' ? 'positive' : 'negative' },
                  `${r.tx_type === 'income' ? '+' : '−'}${formatCurrency(r.amount, r.currency, state.currencies)}`
                ),
            },
          ],
          rows: pageRows,
          sortBy: filterState.sortBy,
          sortOrder: filterState.sortOrder,
          onSort: (colKey) => {
            if (filterState.sortBy === colKey) {
              filterState.sortOrder = filterState.sortOrder === 'desc' ? 'asc' : 'desc'
            } else {
              filterState.sortBy = colKey
              filterState.sortOrder = colKey === 'date' || colKey === 'amount' ? 'desc' : 'asc'
            }
            filterState.skip = 0
            loadRows()
          },
          actions: [
            {
              label: 'View details',
              icon: 'eye',
              onClick: (row) =>
                openDetailsModal({
                  title: row.tx_type === 'income' ? 'Income record' : 'Expense record',
                  rows: [
                    ['Type', row.tx_type === 'income' ? 'Income' : 'Expense'],
                    ['Description', row.description],
                    [row.tx_type === 'income' ? 'Source' : 'Category', row.label],
                    ['Amount', formatCurrency(row.amount, row.currency, state.currencies)],
                    ['Currency', row.currency],
                    ['Date', formatDate(row.tx_date)],
                  ],
                  onEdit: () => openEdit(row),
                }),
            },
            { label: 'Edit', icon: 'edit', onClick: (row) => openEdit(row) },
            { label: 'Delete', icon: 'trash', danger: true, onClick: (row) => confirmDelete(row) },
          ],
          emptyTitle: 'No transactions found',
          emptyText: 'No matching expenses or income records for the current ledger filters.',
        })
      )

      pagerHost.innerHTML = ''
      pagerHost.appendChild(
        createPagination({
          skip: filterState.skip,
          limit: filterState.limit,
          total,
          hasMore: filterState.skip + filterState.limit < total,
          onPageChange: (nextSkip) => {
            filterState.skip = nextSkip
            loadRows()
          },
          onLimitChange: (nextLimit) => {
            filterState.limit = nextLimit
            filterState.skip = 0
            loadRows()
          },
        })
      )
    } catch (err) {
      if (seq !== loadSeq || (isStale && isStale())) return
      tableHost.innerHTML = ''
      if (onError) onError(err?.message || 'Unable to load transactions.')
    }
  }

  function openEdit(row) {
    const kind = row.tx_type === 'income' ? 'income' : 'expense'
    const base = kind === 'income' ? '/api/income' : '/api/expenses'
    openRecordModal({
      kind,
      initial: row,
      categories: state.categories,
      currencies: state.currencies,
      defaultCurrency: row.currency || state.selectedCurrency,
      onSave: async (payload) => {
        await api.put(`${base}/${row.id}`, payload)
        await onDataChanged(`${kind === 'income' ? 'Income' : 'Expense'} updated successfully.`)
      },
    })
  }

  function confirmDelete(row) {
    const base = row.tx_type === 'income' ? '/api/income' : '/api/expenses'
    openConfirmModal({
      title: `Delete ${row.tx_type}?`,
      message: `Delete "${row.description}" (${formatCurrency(row.amount, row.currency, state.currencies)})? This action cannot be undone.`,
      confirmLabel: 'Delete',
      onConfirm: async () => {
        await api.delete(`${base}/${row.id}`)
        await onDataChanged('Transaction deleted.')
      },
    })
  }

  let debounceTimer = null
  const resetAndReload = () => {
    filterState.skip = 0
    loadRows()
  }

  searchInput.addEventListener('input', () => {
    filterState.search = searchInput.value
    clearTimeout(debounceTimer)
    debounceTimer = setTimeout(resetAndReload, 260)
  })
  catSelect.addEventListener('change', () => {
    filterState.category = catSelect.value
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
          type: 'all',
          search: '',
          category: '',
          startDate: '',
          endDate: '',
          minAmount: '',
          maxAmount: '',
          currency: '',
          skip: 0,
        })
        renderTransactionsPage(container, { onDataChanged, onError, isStale })
      },
    },
    'Reset filters'
  )

  const panel = el('section', { className: 'panel' }, [
    el('div', { className: 'panel-head' }, [
      el('div', {}, [
        el('h2', {}, 'Financial Ledger'),
        el('p', {}, 'Unified view of expenses and income with search, range filters, and pagination'),
      ]),
      el('div', { className: 'panel-actions' }, [
        typeTabs,
        clearFiltersBtn,
        el(
          'button',
          {
            type: 'button',
            className: 'secondary-button',
            onClick: () =>
              openRecordModal({
                kind: 'income',
                categories: state.categories,
                currencies: state.currencies,
                defaultCurrency: state.selectedCurrency,
                onSave: async (payload) => {
                  await api.post('/api/income', payload)
                  await onDataChanged('Income saved successfully.')
                },
              }),
          },
          [icon('plus', 15), el('span', {}, 'Add income')]
        ),
        el(
          'button',
          {
            type: 'button',
            className: 'primary-button',
            onClick: () =>
              openRecordModal({
                kind: 'expense',
                categories: state.categories,
                currencies: state.currencies,
                defaultCurrency: state.selectedCurrency,
                onSave: async (payload) => {
                  await api.post('/api/expenses', payload)
                  await onDataChanged('Expense saved successfully.')
                },
              }),
          },
          [icon('plus', 15), el('span', {}, 'Add expense')]
        ),
      ]),
    ]),
    summaryHost,
    el('div', { className: 'filter-bar' }, [
      el('div', { className: 'filter-group search-group' }, [
        el('label', {}, 'Search'),
        el('div', { className: 'search-input-wrap' }, [icon('search', 15), searchInput]),
      ]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Category / Source'), catSelect]),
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
  await loadRows()
}
