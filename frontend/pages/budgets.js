/**
 * Monthly Budgets page: aggregate overview, category budgets, utilization progress, CRUD.
 * Uses exact Decimal-computed metrics returned by FastAPI.
 */

import { api, buildQuery } from '../js/api.js'
import { el, formatCurrency, formatMonthLabel, formatPercent, icon } from '../js/formatters.js'
import { getState } from '../js/state.js'
import { createEmptyState, createSkeletonLoader } from '../components/alerts.js'
import { openConfirmModal, openRecordModal } from '../components/modal.js'
import { createPagination } from '../components/pagination.js'

const budgetFilter = {
  category: '',
  overBudgetOnly: false,
  allMonths: false,
  skip: 0,
  limit: 25,
}

export async function renderBudgetsPage(container, { onDataChanged, onError, isStale }) {
  const state = getState()
  const month = state.selectedMonth
  const currency = state.selectedCurrency
  let loadSeq = 0

  const searchInput = el('input', {
    type: 'search',
    placeholder: 'Filter by category name...',
    value: budgetFilter.category,
  })
  const overBudgetCheck = el('input', {
    id: 'budget-over-only',
    type: 'checkbox',
    checked: budgetFilter.overBudgetOnly,
  })
  const allMonthsCheck = el('input', {
    id: 'budget-all-months',
    type: 'checkbox',
    checked: budgetFilter.allMonths,
  })

  const summaryHost = el('div')
  const listHost = el('div')
  const pagerHost = el('div')

  async function loadBudgets() {
    const seq = ++loadSeq
    summaryHost.innerHTML = ''
    listHost.innerHTML = ''
    pagerHost.innerHTML = ''
    listHost.appendChild(createSkeletonLoader(3))

    const queryMonth = budgetFilter.allMonths ? '' : month

    try {
      const [listData, perfData] = await Promise.all([
        api.get(
          `/api/budgets${buildQuery({
            month: queryMonth,
            category: budgetFilter.category.trim(),
            currency,
            over_budget: budgetFilter.overBudgetOnly ? 'true' : '',
            skip: budgetFilter.skip,
            limit: budgetFilter.limit,
          })}`
        ),
        api.get(`/api/analytics/budgets${buildQuery({ month, currency })}`),
      ])

      if (seq !== loadSeq || (isStale && isStale())) return

      const fmt = (v, curr = currency) => formatCurrency(v, curr, state.currencies)
      const agg = perfData?.summary

      summaryHost.innerHTML = ''
      if (agg && agg.budget_count > 0) {
        summaryHost.appendChild(
          el('div', { className: 'report-summary', style: { marginBottom: '18px' } }, [
            el('div', { className: 'report-metric' }, [
              el('small', {}, `Total Budgeted (${formatMonthLabel(month)})`),
              el('b', {}, fmt(agg.total_budgeted)),
              el(
                'div',
                { className: 'muted', style: { fontSize: '11.5px', marginTop: '4px' } },
                `${agg.budget_count} active budget(s)`
              ),
            ]),
            el('div', { className: 'report-metric' }, [
              el('small', {}, 'Spent vs Remaining'),
              el('b', {}, fmt(agg.total_spent)),
              el(
                'div',
                { className: 'muted', style: { fontSize: '11.5px', marginTop: '4px' } },
                `${fmt(agg.total_remaining)} remaining (${formatPercent(agg.utilization_percent)} used)`
              ),
            ]),
            el('div', { className: 'report-metric' }, [
              el('small', {}, 'Exceeded Budgets'),
              el(
                'b',
                { className: agg.over_budget_count > 0 ? 'negative' : 'positive' },
                String(agg.over_budget_count)
              ),
              el(
                'div',
                { className: 'muted', style: { fontSize: '11.5px', marginTop: '4px' } },
                agg.total_overspent > 0
                  ? `${fmt(agg.total_overspent)} total overspend`
                  : 'All categories within limits'
              ),
            ]),
          ])
        )
      }

      const items = listData.items || []
      listHost.innerHTML = ''

      if (!items.length) {
        listHost.appendChild(
          createEmptyState({
            title: 'No budgets found',
            text: budgetFilter.allMonths
              ? 'No budgets match your current filter.'
              : `No budgets set for ${formatMonthLabel(month)}. Create a monthly spending cap to monitor expenses.`,
            actionLabel: 'Create budget',
            onAction: () => openBudgetModal(null),
          })
        )
      } else {
        const rows = items.map((b) => {
          const pct = Math.min(100, Number(b.utilization_percent || 0))
          const barClass = b.over_budget ? 'over' : pct >= 85 ? 'warn' : ''
          const statusTag = b.over_budget
            ? el('span', { className: 'tag red' }, `Overspent by ${fmt(b.overspent, b.currency)}`)
            : pct >= 85
              ? el('span', { className: 'tag amber' }, 'Approaching limit')
              : el('span', { className: 'tag green' }, 'On track')

          return el(
            'div',
            { className: `budget-row${b.over_budget ? ' over-budget' : ''}` },
            [
              el('div', { className: 'budget-head' }, [
                el('div', {}, [
                  el('div', { style: { display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' } }, [
                    el('b', {}, b.category),
                    statusTag,
                  ]),
                  el('small', {}, `${formatMonthLabel(b.month)} · ${b.currency}`),
                ]),
                el('div', { className: 'budget-numbers' }, [
                  el('strong', {}, [
                    fmt(b.spent, b.currency),
                    ' ',
                    el('span', {}, `/ ${fmt(b.amount, b.currency)}`),
                  ]),
                  el(
                    'small',
                    { className: b.over_budget ? 'negative' : 'positive' },
                    b.over_budget
                      ? `${fmt(b.overspent, b.currency)} over limit`
                      : `${fmt(b.remaining, b.currency)} remaining`
                  ),
                ]),
              ]),
              el('div', { className: 'progress' }, [
                el('i', { className: barClass, style: { width: `${pct}%` } }),
              ]),
              el('div', { className: 'budget-foot' }, [
                el('small', {}, `${formatPercent(b.utilization_percent)} utilized`),
                el('div', { className: 'row-actions' }, [
                  el(
                    'button',
                    {
                      type: 'button',
                      title: 'Edit budget',
                      'aria-label': `Edit ${b.category} budget`,
                      onClick: () => openBudgetModal(b),
                    },
                    [icon('edit', 15)]
                  ),
                  el(
                    'button',
                    {
                      type: 'button',
                      className: 'danger',
                      title: 'Delete budget',
                      'aria-label': `Delete ${b.category} budget`,
                      onClick: () => confirmDelete(b),
                    },
                    [icon('trash', 15)]
                  ),
                ]),
              ]),
            ]
          )
        })
        listHost.appendChild(el('div', { className: 'budget-list' }, rows))
      }

      pagerHost.innerHTML = ''
      pagerHost.appendChild(
        createPagination({
          skip: listData.skip ?? budgetFilter.skip,
          limit: listData.limit ?? budgetFilter.limit,
          total: listData.total ?? items.length,
          hasMore: listData.has_more,
          onPageChange: (nextSkip) => {
            budgetFilter.skip = nextSkip
            loadBudgets()
          },
          onLimitChange: (nextLimit) => {
            budgetFilter.limit = nextLimit
            budgetFilter.skip = 0
            loadBudgets()
          },
        })
      )
    } catch (err) {
      if (seq !== loadSeq || (isStale && isStale())) return
      listHost.innerHTML = ''
      if (onError) onError(err?.message || 'Unable to load budgets.')
    }
  }

  function openBudgetModal(record) {
    openRecordModal({
      kind: 'budget',
      initial: record,
      categories: state.categories,
      currencies: state.currencies,
      defaultCurrency: record?.currency || currency,
      defaultMonth: month,
      onSave: async (payload) => {
        if (record?.id) {
          await api.put(`/api/budgets/${record.id}`, payload)
          await onDataChanged('Budget updated successfully.')
        } else {
          await api.post('/api/budgets', payload)
          await onDataChanged('Budget created successfully.')
        }
      },
    })
  }

  function confirmDelete(record) {
    openConfirmModal({
      title: 'Delete budget?',
      message: `Remove the ${formatMonthLabel(record.month)} budget for "${record.category}" (${formatCurrency(record.amount, record.currency, state.currencies)})?`,
      confirmLabel: 'Delete budget',
      onConfirm: async () => {
        await api.delete(`/api/budgets/${record.id}`)
        await onDataChanged('Budget deleted.')
      },
    })
  }

  let debounceTimer = null
  searchInput.addEventListener('input', () => {
    budgetFilter.category = searchInput.value
    budgetFilter.skip = 0
    clearTimeout(debounceTimer)
    debounceTimer = setTimeout(loadBudgets, 250)
  })
  overBudgetCheck.addEventListener('change', () => {
    budgetFilter.overBudgetOnly = overBudgetCheck.checked
    budgetFilter.skip = 0
    loadBudgets()
  })
  allMonthsCheck.addEventListener('change', () => {
    budgetFilter.allMonths = allMonthsCheck.checked
    budgetFilter.skip = 0
    loadBudgets()
  })

  const panel = el('section', { className: 'panel' }, [
    el('div', { className: 'panel-head' }, [
      el('div', {}, [
        el('h2', {}, 'Monthly Budgets'),
        el('p', {}, 'Track category spending limits, remaining allowances, and overspend alerts'),
      ]),
      el(
        'button',
        { type: 'button', className: 'primary-button', onClick: () => openBudgetModal(null) },
        [icon('plus', 15), el('span', {}, 'Create budget')]
      ),
    ]),
    summaryHost,
    el('div', { className: 'filter-bar' }, [
      el('div', { className: 'filter-group search-group' }, [
        el('label', {}, 'Category'),
        el('div', { className: 'search-input-wrap' }, [icon('search', 15), searchInput]),
      ]),
      el('div', { className: 'filter-group', style: { justifyContent: 'center' } }, [
        el('label', { className: 'checkbox-inline', for: 'budget-over-only' }, [
          overBudgetCheck,
          el('span', {}, 'Over budget only'),
        ]),
      ]),
      el('div', { className: 'filter-group', style: { justifyContent: 'center' } }, [
        el('label', { className: 'checkbox-inline', for: 'budget-all-months' }, [
          allMonthsCheck,
          el('span', {}, 'Show all months'),
        ]),
      ]),
    ]),
    listHost,
    pagerHost,
  ])

  container.innerHTML = ''
  container.appendChild(panel)
  await loadBudgets()
}
