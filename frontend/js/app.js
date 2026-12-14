/**
 * PaisaFlow Frontend Application Bootstrap & Router.
 * Coordinates Supabase Auth session lifecycle, FastAPI metadata hydration,
 * application shell rendering, and protected client-side navigation.
 */

import { api, setUnauthorizedHandler } from './api.js'
import { initAuth, resetAuthClient, signOut } from './auth.js'
import { isSupabaseConfigured } from './config.js'
import { el } from './formatters.js'
import { initPwa } from './pwa.js'
import {
  getState,
  parsePageFromHash,
  setError,
  setNotice,
  setState,
  subscribe,
} from './state.js'

import { renderAlerts } from '../components/alerts.js'
import { openRecordModal } from '../components/modal.js'
import { renderSidebar } from '../components/sidebar.js'
import { renderTopbar } from '../components/topbar.js'

import { renderAnalyticsPage } from '../pages/analytics.js'
import { renderAuthLoading, renderAuthPage } from '../pages/auth.js'
import { renderBudgetsPage } from '../pages/budgets.js'
import { renderCategoriesPage } from '../pages/categories.js'
import { renderExpensesPage } from '../pages/expenses.js'
import { renderIncomePage } from '../pages/income.js'
import { renderOverviewPage } from '../pages/overview.js'
import { renderReportsPage } from '../pages/reports.js'
import { renderSettingsPage } from '../pages/settings.js'
import { renderTransactionsPage } from '../pages/transactions.js'

const root = document.getElementById('app')

let shellNodes = null
let lastRenderedPageKey = ''
let lastAuthKey = ''
let lastSidebarKey = ''
let lastTopbarKey = ''
let renderGeneration = 0
let unauthorizedTriggered = false

function extractUserFromSession(session, meData) {
  const sUser = session?.user || {}
  const meta = sUser.user_metadata || {}
  return {
    id: meData?.user_id || sUser.id || '',
    email: meData?.email || sUser.email || '',
    role: meData?.role || sUser.role || 'authenticated',
    full_name: meta.full_name || meta.name || '',
    profile_exists: Boolean(meData?.profile_exists),
    db_auth_uid: meData?.db_auth_uid || null,
  }
}

async function hydrateWorkspaceMetadata(session = null) {
  setState({ loading: true, error: '' })
  try {
    const [meRes, currRes, catRes, expRes, cfgRes] = await Promise.all([
      api.get('/api/auth/me').catch(() => null),
      api.get('/api/currencies').catch(() => null),
      api.get('/api/categories').catch(() => ({ items: [] })),
      api.get('/api/expenses?limit=1').catch(() => ({ total: 0 })),
      api.get('/api/config', { auth: false }).catch(() => null),
    ])

    const currencies =
      currRes?.items && currRes.items.length > 0
        ? currRes.items
        : getState().currencies

    const currentCurrency = getState().selectedCurrency
    const validCurrency = currencies.some((c) => c.code === currentCurrency)
      ? currentCurrency
      : cfgRes?.currency || currencies[0]?.code || 'INR'

    const user = extractUserFromSession(session, meRes)

    setState({
      user,
      currencies,
      selectedCurrency: validCurrency,
      categories: catRes?.items || [],
      expenseCountBadge: Number(expRes?.total || 0),
    })
  } finally {
    setState({ loading: false })
  }
}

function ensureAppShell() {
  if (shellNodes && root.contains(shellNodes.shell)) {
    return shellNodes
  }
  root.innerHTML = ''
  const sidebarHost = el('div')
  const topbarHost = el('div')
  const alertsHost = el('div')
  const viewRoot = el('div', { id: 'view-root' })

  const shell = el('div', { className: 'app-shell' }, [
    sidebarHost,
    el('main', { className: 'main-content' }, [
      el('div', { className: 'main-inner' }, [topbarHost, alertsHost, viewRoot]),
    ]),
  ])

  root.appendChild(shell)
  shellNodes = { shell, sidebarHost, topbarHost, alertsHost, viewRoot }
  lastSidebarKey = ''
  lastTopbarKey = ''
  return shellNodes
}

function destroyShell() {
  shellNodes = null
  lastRenderedPageKey = ''
  lastSidebarKey = ''
  lastTopbarKey = ''
}

async function handleLogout() {
  await signOut()
  destroyShell()
  lastAuthKey = ''
  setState({
    authStatus: 'unauthenticated',
    authMode: 'login',
    authMessage: 'You have been signed out.',
    authError: '',
    user: null,
    categories: [],
    expenseCountBadge: 0,
    error: '',
    notice: '',
  })
}

function openQuickAddExpense() {
  const state = getState()
  openRecordModal({
    kind: 'expense',
    categories: state.categories,
    currencies: state.currencies,
    defaultCurrency: state.selectedCurrency,
    onSave: async (payload) => {
      await api.post('/api/expenses', payload)
      await refreshAll('Expense added successfully.')
    },
  })
}

function openQuickAddBudget() {
  const state = getState()
  openRecordModal({
    kind: 'budget',
    categories: state.categories,
    currencies: state.currencies,
    defaultCurrency: state.selectedCurrency,
    defaultMonth: state.selectedMonth,
    onSave: async (payload) => {
      await api.post('/api/budgets', payload)
      await refreshAll('Budget created successfully.')
    },
  })
}

async function refreshAll(noticeMsg = '') {
  await hydrateWorkspaceMetadata(null)
  if (noticeMsg) setNotice(noticeMsg)
  await renderActivePage(true)
}

async function renderActivePage(force = false) {
  const state = getState()
  if (state.authStatus !== 'authenticated') return

  const nodes = ensureAppShell()
  const pageKey = `${state.activePage}::${state.selectedMonth}::${state.selectedCurrency}`
  if (!force && pageKey === lastRenderedPageKey) return

  lastRenderedPageKey = pageKey
  const gen = ++renderGeneration
  const viewRoot = nodes.viewRoot

  const callbacks = {
    isStale: () => gen !== renderGeneration || getState().authStatus !== 'authenticated',
    onDataChanged: async (msg) => {
      await refreshAll(msg)
    },
    onError: (msg) => setError(msg),
    onAddExpense: openQuickAddExpense,
    onAddBudget: openQuickAddBudget,
    onCurrencyChange: (code) => {
      setState({ selectedCurrency: code })
    },
    onLogout: handleLogout,
  }

  switch (state.activePage) {
    case 'overview':
      await renderOverviewPage(viewRoot, callbacks)
      break
    case 'transactions':
      await renderTransactionsPage(viewRoot, callbacks)
      break
    case 'expenses':
      await renderExpensesPage(viewRoot, callbacks)
      break
    case 'income':
      await renderIncomePage(viewRoot, callbacks)
      break
    case 'categories':
      await renderCategoriesPage(viewRoot, callbacks)
      break
    case 'budgets':
      await renderBudgetsPage(viewRoot, callbacks)
      break
    case 'analytics':
      await renderAnalyticsPage(viewRoot, callbacks)
      break
    case 'reports':
      await renderReportsPage(viewRoot, callbacks)
      break
    case 'settings':
      await renderSettingsPage(viewRoot, callbacks)
      break
    default:
      await renderOverviewPage(viewRoot, callbacks)
  }
}

function renderChrome() {
  const state = getState()

  if (state.authStatus === 'loading') {
    destroyShell()
    const key = 'loading'
    if (lastAuthKey !== key) {
      lastAuthKey = key
      renderAuthLoading(root)
    }
    return
  }

  if (state.authStatus === 'unauthenticated' || state.authStatus === 'recovery') {
    destroyShell()
    const key = [
      state.authStatus,
      state.authMode,
      state.authError,
      state.authMessage,
      state.supabaseConfigured,
    ].join('::')
    if (lastAuthKey !== key) {
      lastAuthKey = key
      renderAuthPage(root, {
        onAuthenticated: handleAuthenticatedSession,
      })
    }
    return
  }

  lastAuthKey = ''
  const nodes = ensureAppShell()

  const sidebarKey = [
    state.activePage,
    state.mobileMenuOpen,
    state.selectedCurrency,
    state.expenseCountBadge,
    state.user?.id || '',
    state.user?.full_name || '',
    state.user?.email || '',
    state.currencies.length,
  ].join('::')

  if (sidebarKey !== lastSidebarKey) {
    lastSidebarKey = sidebarKey
    renderSidebar(nodes.sidebarHost, { onLogout: handleLogout })
  }

  const topbarKey = [
    state.activePage,
    state.selectedMonth,
    state.selectedCurrency,
    state.currencies.map((c) => c.code).join(','),
  ].join('::')

  if (topbarKey !== lastTopbarKey) {
    lastTopbarKey = topbarKey
    renderTopbar(nodes.topbarHost, {
      onMonthChange: (month) => setState({ selectedMonth: month }),
      onCurrencyChange: (code) => setState({ selectedCurrency: code }),
      onRefresh: () => refreshAll('Data refreshed.'),
      onQuickAddExpense: openQuickAddExpense,
    })
  }

  renderAlerts(nodes.alertsHost)
  renderActivePage(false)
}

async function handleAuthenticatedSession(session = null) {
  unauthorizedTriggered = false
  const initialPage = parsePageFromHash()
  await hydrateWorkspaceMetadata(session)
  if (unauthorizedTriggered) return
  lastRenderedPageKey = ''
  setState({
    authStatus: 'authenticated',
    activePage: initialPage,
    authError: '',
    authMessage: '',
  })
}

async function bootstrapAuth() {
  unauthorizedTriggered = false
  resetAuthClient()
  setState({
    authStatus: 'loading',
    authError: '',
    supabaseConfigured: isSupabaseConfigured(),
  })

  const result = await initAuth(async (event, session) => {
    if (event === 'PASSWORD_RECOVERY') {
      destroyShell()
      setState({
        authStatus: 'recovery',
        authMode: 'reset',
        authError: '',
        authMessage: '',
      })
      return
    }
    if (event === 'SIGNED_OUT') {
      destroyShell()
      setState({
        authStatus: 'unauthenticated',
        authMode: 'login',
        user: null,
      })
      return
    }
    if ((event === 'SIGNED_IN' || event === 'TOKEN_REFRESHED') && session) {
      if (getState().authStatus !== 'authenticated' && getState().authStatus !== 'recovery') {
        await handleAuthenticatedSession(session)
      } else if (getState().authStatus === 'authenticated') {
        setState({ user: extractUserFromSession(session, getState().user) })
      }
    }
  })

  if (result.recovery) {
    setState({
      supabaseConfigured: result.configured,
      authStatus: 'recovery',
      authMode: 'reset',
      authError: result.error || '',
    })
    return
  }

  if (result.session) {
    setState({ supabaseConfigured: result.configured })
    await handleAuthenticatedSession(result.session)
    return
  }

  setState({
    supabaseConfigured: result.configured,
    authStatus: 'unauthenticated',
    authMode: 'login',
    authError: result.error || '',
  })
}

setUnauthorizedHandler(() => {
  unauthorizedTriggered = true
  destroyShell()
  setState({
    authStatus: 'unauthenticated',
    authMode: 'login',
    authError: 'Your session expired. Please sign in again.',
    user: null,
  })
})

window.addEventListener('hashchange', () => {
  if (getState().authStatus === 'authenticated') {
    const nextPage = parsePageFromHash()
    if (nextPage !== getState().activePage) {
      setState({ activePage: nextPage, mobileMenuOpen: false, error: '' })
    }
  }
})

subscribe(renderChrome)
bootstrapAuth()
initPwa()
