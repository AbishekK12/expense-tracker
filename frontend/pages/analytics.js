/**
 * Analytics page integrating all FastAPI analytics endpoints:
 * - GET /api/analytics/monthly
 * - GET /api/analytics/trends
 * - GET /api/analytics/categories
 * - GET /api/analytics/budgets
 * - GET /api/analytics/comparison
 */

import { api, buildQuery } from '../js/api.js'
import { renderBarChart, renderDonutChart, renderTrendLineChart } from '../js/charts.js'
import {
  el,
  formatCurrency,
  formatMonthLabel,
  formatPercent,
  formatShortMonth,
  icon,
} from '../js/formatters.js'
import { getState } from '../js/state.js'
import { createEmptyState, createSkeletonLoader } from '../components/alerts.js'
import { createDataTable } from '../components/tables.js'

const analyticsControls = {
  trendMonths: 6,
  categoryType: 'expense',
}

export async function renderAnalyticsPage(container, { onError, isStale }) {
  const state = getState()
  const month = state.selectedMonth
  const year = Number(month.slice(0, 4)) || new Date().getFullYear()
  const currency = state.selectedCurrency

  container.innerHTML = ''
  container.appendChild(createSkeletonLoader(4))

  let monthly, trends, categories, budgets, comparison
  try {
    ;[monthly, trends, categories, budgets, comparison] = await Promise.all([
      api.get(`/api/analytics/monthly${buildQuery({ year, currency })}`),
      api.get(`/api/analytics/trends${buildQuery({ months: analyticsControls.trendMonths, currency })}`),
      api.get(
        `/api/analytics/categories${buildQuery({
          month,
          transaction_type: analyticsControls.categoryType,
          currency,
        })}`
      ),
      api.get(`/api/analytics/budgets${buildQuery({ month, currency })}`),
      api.get(`/api/analytics/comparison${buildQuery({ month, currency })}`),
    ])
  } catch (err) {
    if (isStale && isStale()) return
    container.innerHTML = ''
    container.appendChild(
      createEmptyState({
        title: 'Analytics unavailable',
        text: err?.message || 'Unable to fetch analytics data.',
      })
    )
    if (onError) onError(err?.message || 'Failed to load analytics.')
    return
  }

  if (isStale && isStale()) return

  const activeCurr = comparison?.currency || currency
  const fmt = (v) => formatCurrency(v, activeCurr, state.currencies)

  const comparisonStrip = el('div', { className: 'metrics-grid' }, [
    el('div', { className: 'metric-card' }, [
      el('div', { className: 'metric-card-top' }, [
        el('span', { className: 'metric-label' }, `${formatMonthLabel(month)} Income`),
        el('div', { className: 'metric-icon green' }, [icon('trendingUp', 18)]),
      ]),
      el('strong', { className: 'metric-value positive' }, fmt(comparison?.total_income)),
      el('small', { className: 'metric-detail' }, `${comparison?.income_count || 0} income entries`),
    ]),
    el('div', { className: 'metric-card' }, [
      el('div', { className: 'metric-card-top' }, [
        el('span', { className: 'metric-label' }, `${formatMonthLabel(month)} Expenses`),
        el('div', { className: 'metric-icon red' }, [icon('trendingDown', 18)]),
      ]),
      el('strong', { className: 'metric-value negative' }, fmt(comparison?.total_expenses)),
      el('small', { className: 'metric-detail' }, `${comparison?.expense_count || 0} expense entries`),
    ]),
    el('div', { className: 'metric-card featured' }, [
      el('div', { className: 'metric-card-top' }, [
        el('span', { className: 'metric-label' }, 'Savings Rate'),
        el('div', { className: 'metric-icon gold' }, [icon('analytics', 18)]),
      ]),
      el('strong', { className: 'metric-value' }, formatPercent(comparison?.savings_rate)),
      el(
        'small',
        { className: 'metric-detail' },
        `Expense-to-income: ${formatPercent(comparison?.expense_to_income_ratio)}`
      ),
    ]),
    el('div', { className: 'metric-card' }, [
      el('div', { className: 'metric-card-top' }, [
        el('span', { className: 'metric-label' }, `${year} Net Cash Flow`),
        el('div', { className: 'metric-icon purple' }, [icon('dollar', 18)]),
      ]),
      el(
        'strong',
        { className: `metric-value ${Number(monthly?.net_balance || 0) >= 0 ? 'positive' : 'negative'}` },
        fmt(monthly?.net_balance)
      ),
      el(
        'small',
        { className: 'metric-detail' },
        `In ${fmt(monthly?.total_income)} · Out ${fmt(monthly?.total_expenses)}`
      ),
    ]),
  ])

  // 1. Yearly Monthly Overview Bar Chart
  const monthlyChartHost = el('div')
  renderBarChart(monthlyChartHost, {
    data: (monthly?.items || []).map((i) => ({
      label: formatShortMonth(i.month),
      tooltipLabel: formatMonthLabel(i.month),
      income: Number(i.income || 0),
      expenses: Number(i.expenses || 0),
    })),
    series: [
      { key: 'income', name: 'Income', color: '#178E63' },
      { key: 'expenses', name: 'Expenses', color: '#CF3E4F' },
    ],
    currencyCode: activeCurr,
    formatValue: fmt,
    emptyText: `No monthly records for ${year}.`,
  })

  // 2. Spending Trends Line Chart
  const trendSelect = el(
    'select',
    {
      className: 'filter-control',
      style: { width: 'auto' },
      'aria-label': 'Trend window',
      onChange: (e) => {
        analyticsControls.trendMonths = Number(e.target.value)
        renderAnalyticsPage(container, { onError, isStale })
      },
    },
    [3, 6, 12].map((m) =>
      el('option', { value: m, selected: analyticsControls.trendMonths === m }, `Last ${m} months`)
    )
  )

  const trendChartHost = el('div')
  renderTrendLineChart(trendChartHost, {
    data: (trends?.items || []).map((i) => ({
      label: formatShortMonth(i.month),
      tooltipLabel: formatMonthLabel(i.month),
      income: Number(i.income || 0),
      expenses: Number(i.expenses || 0),
    })),
    series: [
      { key: 'income', name: 'Income', color: '#178E63' },
      { key: 'expenses', name: 'Expenses', color: '#493078' },
    ],
    currencyCode: activeCurr,
    formatValue: fmt,
    emptyText: 'No trend data available.',
  })

  // 3. Category Breakdown Donut Chart
  const catTypeSwitch = el('div', { className: 'segmented' }, [
    el(
      'button',
      {
        type: 'button',
        className: analyticsControls.categoryType === 'expense' ? 'active' : '',
        onClick: () => {
          analyticsControls.categoryType = 'expense'
          renderAnalyticsPage(container, { onError, isStale })
        },
      },
      'Expenses'
    ),
    el(
      'button',
      {
        type: 'button',
        className: analyticsControls.categoryType === 'income' ? 'active' : '',
        onClick: () => {
          analyticsControls.categoryType = 'income'
          renderAnalyticsPage(container, { onError, isStale })
        },
      },
      'Income'
    ),
  ])

  const catChartHost = el('div')
  renderDonutChart(catChartHost, {
    items: categories?.items || [],
    totalAmount: categories?.total_amount,
    formatValue: fmt,
    emptyText: `No ${analyticsControls.categoryType} category data for ${formatMonthLabel(month)}.`,
  })

  // 4. Budget Analysis Panel
  const bAgg = budgets?.summary || {}
  const bItems = budgets?.items || []
  const budgetPanelContent = bItems.length
    ? [
        el(
          'p',
          { className: 'muted', style: { margin: '0 0 14px' } },
          `Budgeted ${fmt(bAgg.total_budgeted)} · Spent ${fmt(bAgg.total_spent)} · Remaining ${fmt(
            bAgg.total_remaining
          )} (${formatPercent(bAgg.utilization_percent)} used)`
        ),
        ...bItems.map((b) => {
          const pct = Math.min(100, Number(b.utilization_percent || 0))
          return el('div', { className: 'mini-budget' }, [
            el('div', { className: 'mini-budget-head' }, [
              el('b', {}, `${b.category} (${formatPercent(b.utilization_percent)})`),
              el(
                'small',
                { className: b.over_budget ? 'negative' : '' },
                b.over_budget
                  ? `${fmt(b.spent)} / ${fmt(b.amount)} · Over by ${fmt(b.overspent)}`
                  : `${fmt(b.spent)} / ${fmt(b.amount)} · ${fmt(b.remaining)} left`
              ),
            ]),
            el('div', { className: 'progress' }, [
              el('i', { className: b.over_budget ? 'over' : pct >= 85 ? 'warn' : '', style: { width: `${pct}%` } }),
            ]),
          ])
        }),
      ]
    : [
        createEmptyState({
          title: 'No budgets in this period',
          text: `No budgets configured for ${formatMonthLabel(month)}.`,
        }),
      ]

  // 5. Monthly Table with MoM % changes
  const monthlyTable = createDataTable({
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
        label: 'Net Balance',
        align: 'right',
        cellClass: 'amount-cell',
        render: (r) =>
          el('span', { className: Number(r.balance) >= 0 ? 'positive' : 'negative' }, fmt(r.balance)),
      },
      {
        key: 'savings_rate',
        label: 'Savings Rate',
        align: 'right',
        render: (r) => formatPercent(r.savings_rate),
      },
      {
        key: 'expense_change_pct',
        label: 'Expense MoM',
        align: 'right',
        render: (r) =>
          r.expense_change_pct === null || r.expense_change_pct === undefined
            ? '—'
            : `${Number(r.expense_change_pct) > 0 ? '+' : ''}${formatPercent(r.expense_change_pct)}`,
      },
    ],
    rows: monthly?.items || [],
    emptyTitle: 'No monthly rows',
    emptyText: `No monthly records for ${year}.`,
  })

  container.innerHTML = ''
  container.appendChild(
    el('div', { className: 'content-stack' }, [
      comparisonStrip,
      el('div', { className: 'two-col-grid' }, [
        el('section', { className: 'panel' }, [
          el('div', { className: 'panel-head' }, [
            el('div', {}, [
              el('h2', {}, 'Income vs Expenses'),
              el('p', {}, `Monthly comparison for ${year} (${activeCurr})`),
            ]),
          ]),
          monthlyChartHost,
        ]),
        el('section', { className: 'panel' }, [
          el('div', { className: 'panel-head' }, [
            el('div', {}, [
              el('h2', {}, 'Cashflow Trends'),
              el('p', {}, `${formatMonthLabel(trends?.start_month)} – ${formatMonthLabel(trends?.end_month)}`),
            ]),
            trendSelect,
          ]),
          trendChartHost,
        ]),
      ]),
      el('div', { className: 'two-col-grid' }, [
        el('section', { className: 'panel' }, [
          el('div', { className: 'panel-head' }, [
            el('div', {}, [
              el('h2', {}, 'Category Breakdown'),
              el('p', {}, `${formatMonthLabel(month)} (${activeCurr})`),
            ]),
            catTypeSwitch,
          ]),
          catChartHost,
        ]),
        el('section', { className: 'panel' }, [
          el('div', { className: 'panel-head' }, [
            el('div', {}, [
              el('h2', {}, 'Budget Analysis'),
              el('p', {}, `Spending against ${formatMonthLabel(month)} targets`),
            ]),
          ]),
          ...budgetPanelContent,
        ]),
      ]),
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, `${year} Monthly Breakdown`),
            el('p', {}, 'Exact monthly income, expenses, net balance, savings rate, and month-over-month change'),
          ]),
        ]),
        monthlyTable,
      ]),
    ])
  )
}
