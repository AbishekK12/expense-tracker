/**
 * Central lightweight state store for PaisaFlow.
 */

import { currentMonthISO } from './formatters.js'

const VALID_PAGES = new Set([
  'overview',
  'transactions',
  'expenses',
  'income',
  'categories',
  'budgets',
  'analytics',
  'reports',
  'settings',
])

const listeners = new Set()

const state = {
  authStatus: 'loading', // 'loading' | 'authenticated' | 'unauthenticated' | 'recovery'
  authMode: 'login', // 'login' | 'register' | 'forgot' | 'reset'
  authMessage: '',
  authError: '',
  supabaseConfigured: false,

  user: null, // { id, email, role, full_name, profile_exists, db_auth_uid }
  activePage: 'overview',
  mobileMenuOpen: false,

  selectedMonth: currentMonthISO(),
  selectedCurrency: 'INR',
  currencies: [
    { code: 'INR', name: 'Indian Rupee', symbol: '₹', minor_unit: 2 },
  ],
  categories: [],
  expenseCountBadge: 0,

  loading: false,
  error: '',
  notice: '',
}

let noticeTimer = null

export function getState() {
  return state
}

export function subscribe(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function setState(patch) {
  Object.assign(state, patch)
  for (const fn of listeners) {
    fn(state)
  }
}

export function setNotice(message) {
  if (noticeTimer) {
    clearTimeout(noticeTimer)
    noticeTimer = null
  }
  setState({ notice: message, error: '' })
  if (message) {
    noticeTimer = setTimeout(() => {
      setState({ notice: '' })
    }, 3500)
  }
}

export function setError(message) {
  setState({ error: message })
}

export function clearMessages() {
  setState({ error: '', notice: '' })
}

export function parsePageFromHash() {
  const hash = (window.location.hash || '').replace(/^#\/?/, '').trim().toLowerCase()
  return VALID_PAGES.has(hash) ? hash : 'overview'
}

export function navigateTo(page) {
  const target = VALID_PAGES.has(page) ? page : 'overview'
  if (window.location.hash !== `#${target}`) {
    window.history.pushState(null, '', `#${target}`)
  }
  setState({ activePage: target, mobileMenuOpen: false, error: '' })
}
