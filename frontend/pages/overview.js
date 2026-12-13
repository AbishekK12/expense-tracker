/**
 * Dashboard Overview page.
 * Consumes GET /api/dashboard/summary and GET /api/analytics/monthly.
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
import { getState, navigateTo } from '../js/state.js'
import { createEmptyState, createSkeletonLoader } from '../components/alerts.js'

function createMetricCard({ label, value, detail, iconName, tone, valueClass = '', featured = false }) {
  return el('div', { className: `metric-card${featured ? ' featured' : ''}` }, [
    el('div', { className: 'metric-card-top' }, [
      el('span', { className: 'metric-label' }, label),
      el('div', { className: `metric-icon ${tone}` }, [icon(iconName, 18)]),
    ]),
    el('strong', { className: `metric-value ${valueClass}`.trim() }, value),
    el('small', { className: 'metric-detail' }, detail),
  ])
}

export async function renderOverviewPage(container, { onAddExpense, onAddBudget, onError, isStale }) {
  const state = getState()
  const month = state.selectedMonth
  const year = Number(month.slice(0, 4)) || new Date().getFullYear()
  const currency = state.selectedCurrency

  container.innerHTML = ''
  container.appendChild(createSkeletonLoader(4))

  let summary
  let monthly
  try {
    ;[summary, monthly] = await Promise.all([
      api.get(`/api/dashboard/summary${buildQuery({ month, currency })}`),
      api.get(`/api/analytics/monthly${buildQuery({ year, currency })}`),
    ])
  } catch (err) {
    if (isStale && isStale()) return
    container.innerHTML = ''
    container.appendChild(
      createEmptyState({
        title: 'Unable to load dashboard',
        text: err?.message || 'Check your API connection and try refreshing.',
      })
    )
    if (onError) onError(err?.message || 'Failed to load dashboard summary.')
    return
  }

  if (isStale && isStale()) return

  const fmt = (v) => formatCurrency(v, summary.currency || currency, state.currencies)
  const monthlyIncome = Number(summary.income || 0)
  const monthlyExpenses = Number(summary.expenses || 0)
  const monthlyBalance = Number(summary.balance || 0)
  const savingsRate =
    monthlyIncome > 0 ? ((monthlyIncome - monthlyExpenses) / monthlyIncome) * 100 : 0

  const topMetrics = el('div', { className: 'metrics-grid' }, [
    createMetricCard({
      label: 'Monthly Income',
      value: fmt(summary.income),
      detail: `Received in ${formatMonthLabel(summary.month)}`,
      iconName: 'trendingUp',
      tone: 'green',
    }),
    createMetricCard({
      label: 'Monthly Expenses',
      value: fmt(summary.expenses),
      detail: `Spent in ${formatMonthLabel(summary.month)}`,
      iconName: 'trendingDown',
      tone: 'red',
    }),
    createMetricCard({
      label: 'Monthly Net & Savings',
      value: fmt(summary.balance),
      detail:
        monthlyIncome > 0
          ? `Savings rate: ${formatPercent(savingsRate)}`
          : `${summary.transaction_count || 0} transactions this month`,
      iconName: 'income',
      tone: 'gold',
      featured: true,
      valueClass: monthlyBalance >= 0 ? 'positive' : 'negative',
    }),
    createMetricCard({
      label: 'All-Time Net Balance',
      value: fmt(summary.all_time_balance),
      detail: `In ${fmt(summary.all_time_income)} · Out ${fmt(summary.all_time_expenses)}`,
      iconName: 'dollar',
      tone: 'purple',
      valueClass: Number(summary.all_time_balance || 0) >= 0 ? '' : 'negative',
    }),
  ])

  const cashFlowBody = el('div')
  const monthlyExpenseBody = el('div')
  const categoryChartBody = el('div')

  const monthlyItems = (monthly?.items || []).map((item) => ({
    label: formatShortMonth(item.month),
    tooltipLabel: formatMonthLabel(item.month),
    income: Number(item.income || 0),
    expenses: Number(item.expenses || 0),
  }))

  renderBarChart(cashFlowBody, {
    data: monthlyItems,
    series: [
      { key: 'income', name: 'Income', color: '#178E63' },
      { key: 'expenses', name: 'Expenses', color: '#CF3E4F' },
    ],
    currencyCode: summary.currency || currency,
    formatValue: fmt,
    emptyText: `No cash-flow records found for ${year}.`,
  })

  renderBarChart(monthlyExpenseBody, {
    data: monthlyItems,
    series: [{ key: 'expenses', name: 'Expenses', color: '#493078' }],
    currencyCode: summary.currency || currency,
    formatValue: fmt,
    emptyText: `No expenses recorded in ${year}.`,
  })

  renderDonutChart(categoryChartBody, {
    items: summary.expense_categories || [],
    totalAmount: (summary.expense_categories || []).reduce((acc, c) => acc + Number(c.amount || 0), 0),
    formatValue: fmt,
    emptyText: `No expenses categorized for ${formatMonthLabel(summary.month)}.`,
  })

  const budgets = summary.budget_utilization || []
  const bSummary = summary.budget_summary || {}
  const budgetChildren = []
  if (budgets.length > 0) {
    budgetChildren.push(
      el(
        'p',
        { className: 'muted', style: { margin: '0 0 14px' } },
        `${bSummary.budget_count || budgets.length} active · ${fmt(bSummary.total_spent)} spent of ${fmt(
          bSummary.total_budgeted
        )} (${formatPercent(bSummary.utilization_percent)})`
      )
    )
    budgets.slice(0, 4).forEach((b) => {
      const pct = Math.min(100, Number(b.utilization_percent || 0))
      const barClass = b.over_budget ? 'over' : pct >= 85 ? 'warn' : ''
      budgetChildren.push(
        el('div', { className: 'mini-budget' }, [
          el('div', { className: 'mini-budget-head' }, [
            el('b', {}, b.category),
            el(
              'small',
              { className: b.over_budget ? 'negative' : '' },
              `${fmt(b.spent)} / ${fmt(b.amount)}`
            ),
          ]),
          el('div', { className: 'progress' }, [
            el('i', { className: barClass, style: { width: `${pct}%` } }),
          ]),
        ])
      )
    })
  } else {
    budgetChildren.push(
      createEmptyState({
        title: 'No budgets set',
        text: `Set monthly limits for ${formatMonthLabel(summary.month)} to track spending.`,
        actionLabel: 'Create budget',
        onAction: onAddBudget,
      })
    )
  }
  budgetChildren.push(
    el(
      'button',
      { type: 'button', className: 'text-button', onClick: () => navigateTo('budgets') },
      'Manage all budgets →'
    )
  )

  const recentRows = summary.recent_transactions || []
  const recentNode = recentRows.length
    ? el(
        'div',
        { className: 'activity-list' },
        recentRows.map((tx) => {
          const isInc = tx.type === 'income'
          return el('div', { className: 'activity-row' }, [
            el('div', { className: `activity-icon ${isInc ? 'income' : 'expense'}` }, [
              icon(isInc ? 'trendingUp' : 'trendingDown', 16),
            ]),
            el('div', { className: 'activity-desc' }, [
              el('b', {}, tx.description),
              el('small', {}, `${tx.category} · ${formatDate(tx.date)}`),
            ]),
            el(
              'strong',
              { className: `amount-cell ${isInc ? 'positive' : 'negative'}` },
              `${isInc ? '+' : '−'}${formatCurrency(tx.amount, tx.currency || summary.currency, state.currencies)}`
            ),
          ])
        })
      )
    : createEmptyState({
        title: 'No transactions yet',
        text: 'Add your first expense or income record to see activity here.',
        actionLabel: 'Add expense',
        onAction: onAddExpense,
      })

  const stack = [
    el('div', { className: 'welcome-row' }, [
      el('div', {}, [
        el('h2', {}, 'Financial Snapshot'),
        el(
          'p',
          {},
          `Period ${formatMonthLabel(summary.month)} · Reporting in ${summary.currency} (${summary.currency_symbol})`
        ),
      ]),
      el('div', { className: 'panel-actions' }, [
        el(
          'button',
          { type: 'button', className: 'secondary-button', onClick: () => navigateTo('transactions') },
          'Ledger'
        ),
        el(
          'button',
          { type: 'button', className: 'secondary-button', onClick: () => navigateTo('analytics') },
          'Analytics'
        ),
        el(
          'button',
          { type: 'button', className: 'secondary-button', onClick: () => navigateTo('reports') },
          'Reports →'
        ),
      ]),
    ]),
    topMetrics,
    el('div', { className: 'dashboard-grid' }, [
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Income vs Expenses'),
            el('p', {}, `Monthly cash flow across ${year}`),
          ]),
        ]),
        cashFlowBody,
      ]),
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Budget Watch'),
            el('p', {}, `Spending against ${formatMonthLabel(summary.month)} limits`),
          ]),
        ]),
        ...budgetChildren,
      ]),
    ]),
    el('div', { className: 'two-col-grid' }, [
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Monthly Expense Trend'),
            el('p', {}, `Outflow pattern in ${year}`),
          ]),
        ]),
        monthlyExpenseBody,
      ]),
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Spending by Category'),
            el('p', {}, `Allocation for ${formatMonthLabel(summary.month)}`),
          ]),
        ]),
        categoryChartBody,
      ]),
    ]),
    el('section', { className: 'panel' }, [
      el('div', { className: 'panel-head' }, [
        el('div', {}, [
          el('h2', {}, 'Recent Transactions'),
          el('p', {}, 'Latest ledger entries across income and expenses'),
        ]),
        el(
          'button',
          { type: 'button', className: 'text-button', onClick: () => navigateTo('transactions') },
          'Open full ledger →'
        ),
      ]),
      recentNode,
    ]),
  ]

  if ((summary.currency_summaries || []).length > 1) {
    stack.push(
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Multi-Currency Balances'),
            el('p', {}, 'Separated per currency without cross-currency mixing'),
          ]),
        ]),
        el(
          'div',
          { className: 'report-summary' },
          summary.currency_summaries.map((cs) =>
            el('div', { className: 'report-metric' }, [
              el('small', {}, `${cs.currency} (${cs.income_count + cs.expense_count} records)`),
              el('b', {}, formatCurrency(cs.balance, cs.currency, state.currencies)),
              el(
                'div',
                { className: 'muted', style: { marginTop: '4px', fontSize: '11.5px' } },
                `In: ${formatCurrency(cs.income, cs.currency, state.currencies)} · Out: ${formatCurrency(
                  cs.expenses,
                  cs.currency,
                  state.currencies
                )}`
              ),
            ])
          )
        ),
      ])
    )
  }

  container.innerHTML = ''
  container.appendChild(el('div', { className: 'content-stack' }, stack))
}
