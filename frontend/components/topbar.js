/**
 * Topbar header component with mobile drawer toggle, section breadcrumb,
 * period/currency selectors, refresh, and quick CTA.
 */

import { el, icon } from '../js/formatters.js'
import { getState, setState } from '../js/state.js'
import { NAV_ITEMS } from './sidebar.js'

export function renderTopbar(container, { onMonthChange, onCurrencyChange, onRefresh, onQuickAddExpense }) {
  const state = getState()
  const activeNav = NAV_ITEMS.find((n) => n.id === state.activePage) || NAV_ITEMS[0]

  const monthInput = el('input', {
    id: 'topbar-month-input',
    type: 'month',
    value: state.selectedMonth,
    'aria-label': 'Select period month',
    onChange: (e) => {
      if (e.target.value) onMonthChange(e.target.value)
    },
  })

  const currencySelect = el(
    'select',
    {
      id: 'topbar-currency-select',
      'aria-label': 'Select display currency',
      onChange: (e) => onCurrencyChange(e.target.value),
    },
    state.currencies.map((c) =>
      el(
        'option',
        { value: c.code, selected: c.code === state.selectedCurrency },
        `${c.code} (${c.symbol})`
      )
    )
  )

  const header = el('header', { className: 'topbar' }, [
    el('div', { className: 'topbar-title-group' }, [
      el(
        'button',
        {
          type: 'button',
          className: 'menu-button',
          'aria-label': 'Open navigation menu',
          onClick: () => setState({ mobileMenuOpen: true }),
        },
        [icon('menu', 18)]
      ),
      el('div', {}, [
        el('span', { className: 'eyebrow' }, `PaisaFlow · ${activeNav.group || 'Workspace'}`),
        el('h1', {}, activeNav.label),
      ]),
    ]),
    el('div', { className: 'top-actions' }, [
      el('div', { className: 'control-pill' }, [
        el('label', { for: 'topbar-month-input' }, 'Period'),
        monthInput,
      ]),
      el('div', { className: 'control-pill' }, [
        el('label', { for: 'topbar-currency-select' }, 'Currency'),
        currencySelect,
      ]),
      el(
        'button',
        {
          type: 'button',
          className: 'icon-button',
          title: 'Refresh data',
          'aria-label': 'Refresh data',
          onClick: onRefresh,
        },
        [icon('refresh', 16)]
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'primary-button',
          onClick: onQuickAddExpense,
        },
        [icon('plus', 16), el('span', {}, 'Add expense')]
      ),
    ]),
  ])

  container.innerHTML = ''
  container.appendChild(header)
}
