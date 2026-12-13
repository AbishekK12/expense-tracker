/**
 * Sidebar navigation component with Money Manager EX-inspired grouped personal-finance sections,
 * user profile summary, active currency indicator, and sign-out action.
 */

import { el, icon, initialsFromUser } from '../js/formatters.js'
import { getState, navigateTo, setState } from '../js/state.js'

export const NAV_ITEMS = [
  { id: 'overview', label: 'Dashboard', icon: 'dashboard', group: 'Overview' },
  { id: 'transactions', label: 'Transactions', icon: 'transactions', group: 'Cashflow & Ledger' },
  { id: 'expenses', label: 'Expenses', icon: 'expenses', group: 'Cashflow & Ledger' },
  { id: 'income', label: 'Income', icon: 'income', group: 'Cashflow & Ledger' },
  { id: 'categories', label: 'Categories', icon: 'categories', group: 'Planning' },
  { id: 'budgets', label: 'Budgets', icon: 'budgets', group: 'Planning' },
  { id: 'analytics', label: 'Analytics', icon: 'analytics', group: 'Insights & System' },
  { id: 'reports', label: 'Reports', icon: 'reports', group: 'Insights & System' },
  { id: 'settings', label: 'Settings', icon: 'settings', group: 'Insights & System' },
]

export function renderSidebar(container, { onLogout }) {
  const state = getState()
  const activeCurrency = state.currencies.find((c) => c.code === state.selectedCurrency)
  const currencyLabel = activeCurrency
    ? `${activeCurrency.code} · ${activeCurrency.name}`
    : `${state.selectedCurrency || 'INR'}`

  const groups = []
  for (const item of NAV_ITEMS) {
    let groupObj = groups.find((g) => g.title === item.group)
    if (!groupObj) {
      groupObj = { title: item.group, items: [] }
      groups.push(groupObj)
    }
    groupObj.items.push(item)
  }

  const navGroups = groups.map((group) => {
    const buttons = group.items.map((item) => {
      const isActive = state.activePage === item.id
      const children = [icon(item.icon, 18), el('span', {}, item.label)]
      if (item.id === 'expenses' && state.expenseCountBadge > 0) {
        children.push(el('span', { className: 'nav-badge' }, String(state.expenseCountBadge)))
      }
      return el(
        'button',
        {
          type: 'button',
          className: `nav-item${isActive ? ' active' : ''}`,
          'aria-current': isActive ? 'page' : null,
          onClick: () => navigateTo(item.id),
        },
        children
      )
    })

    return el('div', { className: 'nav-group' }, [
      el('div', { className: 'nav-label' }, group.title),
      ...buttons,
    ])
  })

  const user = state.user || {}
  const displayName = user.full_name || user.email?.split('@')[0] || 'Authenticated User'

  const sidebar = el('aside', {
    className: `sidebar${state.mobileMenuOpen ? ' open' : ''}`,
    'aria-label': 'Primary Navigation',
  }, [
    el('div', { className: 'brand' }, [
      el('div', { className: 'brand-mark' }, [icon('rupee', 20)]),
      el('div', {}, [
        el('span', { className: 'brand-title' }, 'PaisaFlow'),
        el('span', { className: 'brand-subtitle' }, 'Personal Finance'),
      ]),
      el(
        'button',
        {
          type: 'button',
          className: 'mobile-close',
          'aria-label': 'Close navigation menu',
          onClick: () => setState({ mobileMenuOpen: false }),
        },
        [icon('close', 20)]
      ),
    ]),
    el('nav', { className: 'sidebar-nav' }, navGroups),
    el('div', { className: 'sidebar-footer' }, [
      el('div', { className: 'currency-chip', title: 'Active display currency' }, [
        el('span', { className: 'status-dot' }),
        el('span', {}, currencyLabel),
      ]),
      el('div', { className: 'sidebar-user' }, [
        el('div', { className: 'user-avatar', 'aria-hidden': 'true' }, initialsFromUser(user)),
        el('div', { className: 'sidebar-user-meta' }, [
          el('span', { className: 'sidebar-user-name' }, displayName),
          el('span', { className: 'sidebar-user-email' }, user.email || 'Signed in'),
        ]),
      ]),
      el(
        'button',
        {
          type: 'button',
          className: 'logout-button',
          onClick: onLogout,
        },
        [icon('logout', 15), el('span', {}, 'Sign out')]
      ),
    ]),
  ])

  container.innerHTML = ''
  container.appendChild(sidebar)

  if (state.mobileMenuOpen) {
    container.appendChild(
      el('div', {
        className: 'scrim',
        'aria-hidden': 'true',
        onClick: () => setState({ mobileMenuOpen: false }),
      })
    )
  }
}
