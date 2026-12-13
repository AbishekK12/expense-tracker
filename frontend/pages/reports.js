/**
 * Financial Reports page integrating:
 * - GET /api/reports
 * - GET /api/reports/categories
 * - GET /api/reports/monthly
 * - GET /api/reports/export (authenticated CSV download)
 */

import { api, buildQuery } from '../js/api.js'
import { renderBarChart, renderDonutChart } from '../js/charts.js'
import {
  el,
  formatCurrency,
  formatDate,
  formatMonthLabel,
  formatPercent,
  formatShortMonth,
  icon,
} from '../js/formatters.js'
import { getState, setNotice } from '../js/state.js'
import { createSkeletonLoader } from '../components/alerts.js'
import { createDataTable } from '../components/tables.js'

const reportFilters = {
  scope: 'all', // 'all' | 'month' | 'range'
  month: '',
  startDate: '',
  endDate: '',
  category: '',
  transactionType: '',
}

export async function renderReportsPage(container, { onError, isStale }) {
  const state = getState()
  const currency = state.selectedCurrency
  if (!reportFilters.month) reportFilters.month = state.selectedMonth
  let loadSeq = 0

  const scopeSelect = el(
    'select',
    { className: 'filter-control' },
    [
      el('option', { value: 'all', selected: reportFilters.scope === 'all' }, 'All time'),
      el('option', { value: 'month', selected: reportFilters.scope === 'month' }, 'Specific month'),
      el('option', { value: 'range', selected: reportFilters.scope === 'range' }, 'Custom date range'),
    ]
  )
  const monthInput = el('input', {
    type: 'month',
    className: 'filter-control',
    value: reportFilters.month || state.selectedMonth,
  })
  const startInput = el('input', { type: 'date', className: 'filter-control', value: reportFilters.startDate })
  const endInput = el('input', { type: 'date', className: 'filter-control', value: reportFilters.endDate })
  const categorySelect = el(
    'select',
    { className: 'filter-control' },
    [
      el('option', { value: '' }, 'All categories'),
      ...state.categories.map((c) =>
        el('option', { value: c.name, selected: reportFilters.category === c.name }, c.name)
      ),
    ]
  )
  const typeSelect = el(
    'select',
    { className: 'filter-control' },
    [
      el('option', { value: '', selected: reportFilters.transactionType === '' }, 'All types'),
      el('option', { value: 'expense', selected: reportFilters.transactionType === 'expense' }, 'Expenses only'),
      el('option', { value: 'income', selected: reportFilters.transactionType === 'income' }, 'Income only'),
    ]
  )

  const monthGroup = el('div', { className: 'filter-group', hidden: reportFilters.scope !== 'month' }, [
    el('label', {}, 'Month'),
    monthInput,
  ])
  const startGroup = el('div', { className: 'filter-group', hidden: reportFilters.scope !== 'range' }, [
    el('label', {}, 'Start date'),
    startInput,
  ])
  const endGroup = el('div', { className: 'filter-group', hidden: reportFilters.scope !== 'range' }, [
    el('label', {}, 'End date'),
    endInput,
  ])

  const bodyHost = el('div')
  const exportBtn = el(
    'button',
    { type: 'button', className: 'primary-button' },
    [icon('download', 15), el('span', {}, 'Export CSV')]
  )

  function buildFilterParams() {
    const params = {
      currency,
      category: reportFilters.category,
      transaction_type: reportFilters.transactionType,
    }
    if (reportFilters.scope === 'month') {
      params.month = reportFilters.month || state.selectedMonth
    } else if (reportFilters.scope === 'range') {
      params.start_date = reportFilters.startDate
      params.end_date = reportFilters.endDate
    }
    return params
  }

  async function loadReports() {
    const seq = ++loadSeq
    bodyHost.innerHTML = ''
    bodyHost.appendChild(createSkeletonLoader(3))
    const params = buildFilterParams()

    try {
      const year = Number((reportFilters.month || state.selectedMonth).slice(0, 4)) || new Date().getFullYear()
      const [report, monthlyReport, categoryReport] = await Promise.all([
        api.get(`/api/reports${buildQuery(params)}`),
        api.get(`/api/reports/monthly${buildQuery({ year, currency })}`),
        api.get(
          `/api/reports/categories${buildQuery({
            month: reportFilters.scope === 'month' ? params.month : undefined,
            start_date: reportFilters.scope === 'range' ? params.start_date : undefined,
            end_date: reportFilters.scope === 'range' ? params.end_date : undefined,
            transaction_type: reportFilters.transactionType === 'income' ? 'income' : 'expense',
            currency,
          })}`
        ),
      ])

      if (seq !== loadSeq || (isStale && isStale())) return

      const activeCurr = report.currency || currency
      const fmt = (v, c = activeCurr) => formatCurrency(v, c, state.currencies)

      const categoryItems = categoryReport?.items || report.category_breakdown || []
      const monthlyItems = monthlyReport?.items || []
      const activeMonthlyRows = monthlyItems.filter((m) => Number(m.income) > 0 || Number(m.expenses) > 0)

      const combinedRows = [
        ...(report.income || []).map((x) => ({ ...x, kind: 'Income', label: x.source })),
        ...(report.expenses || []).map((x) => ({ ...x, kind: 'Expense', label: x.category })),
      ].sort((a, b) => String(b.date).localeCompare(String(a.date)))

      const monthlyBarHost = el('div')
      renderBarChart(monthlyBarHost, {
        data: monthlyItems.map((m) => ({
          label: formatShortMonth(m.month),
          tooltipLabel: formatMonthLabel(m.month),
          income: Number(m.income || 0),
          expenses: Number(m.expenses || 0),
        })),
        series: [
          { key: 'income', name: 'Income', color: '#178E63' },
          { key: 'expenses', name: 'Expenses', color: '#CF3E4F' },
        ],
        currencyCode: activeCurr,
        formatValue: fmt,
        emptyText: `No monthly cashflow recorded in ${year}.`,
      })

      const categoryDonutHost = el('div')
      renderDonutChart(categoryDonutHost, {
        items: categoryItems,
        totalAmount: categoryItems.reduce((acc, c) => acc + Number(c.amount || 0), 0),
        formatValue: fmt,
        emptyText: 'No categorized records match the selected filters.',
      })

      bodyHost.innerHTML = ''
      bodyHost.appendChild(
        el('div', { className: 'content-stack' }, [
          el('div', { className: 'report-summary' }, [
            el('div', { className: 'report-metric' }, [
              el('small', {}, `Total Income (${report.income_count} records)`),
              el('b', { className: 'positive' }, fmt(report.total_income)),
            ]),
            el('div', { className: 'report-metric' }, [
              el('small', {}, `Total Expenses (${report.expense_count} records)`),
              el('b', { className: 'negative' }, fmt(report.total_expenses)),
            ]),
            el('div', { className: 'report-metric' }, [
              el('small', {}, `Net Balance (${activeCurr})`),
              el(
                'b',
                { className: Number(report.net_balance) >= 0 ? 'positive' : 'negative' },
                fmt(report.net_balance)
              ),
            ]),
          ]),
          el('div', { className: 'two-col-grid' }, [
            el('div', { className: 'panel', style: { boxShadow: 'none', background: 'var(--bg-hover)' } }, [
              el('div', { className: 'panel-head' }, [
                el('div', {}, [
                  el('h3', {}, `Monthly Cashflow (${year})`),
                  el('p', {}, 'Income and expense comparison across the year'),
                ]),
              ]),
              monthlyBarHost,
            ]),
            el('div', { className: 'panel', style: { boxShadow: 'none', background: 'var(--bg-hover)' } }, [
              el('div', { className: 'panel-head' }, [
                el('div', {}, [
                  el('h3', {}, 'Category Distribution'),
                  el('p', {}, 'Share of total across matching categories'),
                ]),
              ]),
              categoryDonutHost,
            ]),
          ]),
          el('div', { className: 'two-col-grid' }, [
            el('div', {}, [
              el('h3', { style: { fontSize: '14.5px', margin: '0 0 10px' } }, 'Category Breakdown'),
              createDataTable({
                columns: [
                  { key: 'category', label: 'Category', cellClass: 'cell-primary', render: (r) => r.category },
                  {
                    key: 'transaction_count',
                    label: 'Count',
                    align: 'right',
                    render: (r) => String(r.transaction_count),
                  },
                  {
                    key: 'percentage',
                    label: 'Share',
                    align: 'right',
                    render: (r) => formatPercent(r.percentage),
                  },
                  {
                    key: 'amount',
                    label: 'Total',
                    align: 'right',
                    cellClass: 'amount-cell',
                    render: (r) => fmt(r.amount),
                  },
                ],
                rows: categoryItems,
                emptyTitle: 'No category breakdown',
                emptyText: 'No categorized records match the selected filters.',
              }),
            ]),
            el('div', {}, [
              el('h3', { style: { fontSize: '14.5px', margin: '0 0 10px' } }, `Monthly Summary (${year})`),
              createDataTable({
                columns: [
                  { key: 'month', label: 'Month', cellClass: 'cell-primary', render: (r) => formatMonthLabel(r.month) },
                  {
                    key: 'income',
                    label: 'Income',
                    align: 'right',
                    cellClass: 'amount-cell',
                    render: (r) => el('span', { className: 'positive' }, fmt(r.income)),
                  },
                  {
                    key: 'expenses',
                    label: 'Expenses',
                    align: 'right',
                    cellClass: 'amount-cell',
                    render: (r) => el('span', { className: 'negative' }, fmt(r.expenses)),
                  },
                  {
                    key: 'balance',
                    label: 'Net',
                    align: 'right',
                    cellClass: 'amount-cell',
                    render: (r) =>
                      el('span', { className: Number(r.balance) >= 0 ? 'positive' : 'negative' }, fmt(r.balance)),
                  },
                ],
                rows: activeMonthlyRows,
                emptyTitle: 'No monthly activity',
                emptyText: `No activity recorded for ${year}.`,
              }),
            ]),
          ]),
          el('div', {}, [
            el(
              'h3',
              { style: { fontSize: '14.5px', margin: '0 0 10px' } },
              `Itemized Records (${combinedRows.length})`
            ),
            createDataTable({
              columns: [
                {
                  key: 'kind',
                  label: 'Type',
                  render: (r) =>
                    el('span', { className: `tag ${r.kind === 'Income' ? 'green' : 'red'}` }, r.kind),
                },
                { key: 'description', label: 'Description', cellClass: 'cell-primary', render: (r) => r.description },
                { key: 'label', label: 'Category / Source', render: (r) => el('span', { className: 'tag' }, r.label) },
                { key: 'date', label: 'Date', render: (r) => formatDate(r.date) },
                {
                  key: 'amount',
                  label: 'Amount',
                  align: 'right',
                  cellClass: 'amount-cell',
                  render: (r) =>
                    el(
                      'span',
                      { className: r.kind === 'Income' ? 'positive' : 'negative' },
                      `${r.kind === 'Income' ? '+' : '−'}${fmt(r.amount, r.currency)}`
                    ),
                },
              ],
              rows: combinedRows.slice(0, 100),
              emptyTitle: 'No report records',
              emptyText: 'Adjust your date range or filters to generate a report.',
            }),
          ]),
        ])
      )
    } catch (err) {
      if (seq !== loadSeq || (isStale && isStale())) return
      bodyHost.innerHTML = ''
      if (onError) onError(err?.message || 'Unable to generate report.')
    }
  }

  exportBtn.addEventListener('click', async () => {
    exportBtn.disabled = true
    const originalLabel = 'Export CSV'
    exportBtn.textContent = 'Exporting...'
    try {
      const filename = await api.downloadCsv(`/api/reports/export${buildQuery(buildFilterParams())}`)
      setNotice(`Downloaded ${filename}.`)
    } catch (err) {
      if (onError) onError(err?.message || 'Unable to export CSV report.')
    } finally {
      exportBtn.disabled = false
      exportBtn.innerHTML = ''
      exportBtn.append(icon('download', 15), el('span', {}, originalLabel))
    }
  })

  scopeSelect.addEventListener('change', () => {
    reportFilters.scope = scopeSelect.value
    monthGroup.hidden = reportFilters.scope !== 'month'
    startGroup.hidden = reportFilters.scope !== 'range'
    endGroup.hidden = reportFilters.scope !== 'range'
    loadReports()
  })
  monthInput.addEventListener('change', () => {
    reportFilters.month = monthInput.value
    loadReports()
  })
  startInput.addEventListener('change', () => {
    reportFilters.startDate = startInput.value
    loadReports()
  })
  endInput.addEventListener('change', () => {
    reportFilters.endDate = endInput.value
    loadReports()
  })
  categorySelect.addEventListener('change', () => {
    reportFilters.category = categorySelect.value
    loadReports()
  })
  typeSelect.addEventListener('change', () => {
    reportFilters.transactionType = typeSelect.value
    loadReports()
  })

  const panel = el('section', { className: 'panel' }, [
    el('div', { className: 'panel-head' }, [
      el('div', {}, [
        el('h2', {}, 'Financial Reports & CSV Export'),
        el('p', {}, 'Analyze monthly and category summaries or download sanitized CSV statements'),
      ]),
      exportBtn,
    ]),
    el('div', { className: 'filter-bar' }, [
      el('div', { className: 'filter-group' }, [el('label', {}, 'Report period'), scopeSelect]),
      monthGroup,
      startGroup,
      endGroup,
      el('div', { className: 'filter-group' }, [el('label', {}, 'Category'), categorySelect]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Type'), typeSelect]),
    ]),
    bodyHost,
  ])

  container.innerHTML = ''
  container.appendChild(panel)
  await loadReports()
}
