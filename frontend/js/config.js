/**
 * Runtime configuration loader for PaisaFlow Vanilla JS frontend.
 * Reads public settings from window.__PAISAFLOW_ENV__, optional Vite env, or sessionStorage overrides.
 * Rejects service_role JWTs to prevent accidental privileged key exposure in the browser.
 */

const SESSION_OVERRIDE_KEY = 'paisaflow_public_client_config'

function readViteEnv(key) {
  try {
    if (typeof import.meta !== 'undefined' && import.meta.env && import.meta.env[key]) {
      return String(import.meta.env[key]).trim()
    }
  } catch {
    // Ignore when not running under a bundler
  }
  return ''
}

function readWindowEnv(key) {
  const obj = typeof window !== 'undefined' ? window.__PAISAFLOW_ENV__ : null
  if (obj && typeof obj[key] === 'string') {
    return obj[key].trim()
  }
  return ''
}

function readSessionOverride() {
  try {
    const raw = sessionStorage.getItem(SESSION_OVERRIDE_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    return parsed && typeof parsed === 'object' ? parsed : {}
  } catch {
    return {}
  }
}

export function isServiceRoleKey(token) {
  if (!token || typeof token !== 'string') return false
  const parts = token.split('.')
  if (parts.length !== 3) return false
  try {
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=')
    const payload = JSON.parse(atob(padded))
    return payload?.role === 'service_role'
  } catch {
    return false
  }
}

function isPlaceholder(value) {
  if (!value) return true
  return (
    value.includes('your-project-ref') ||
    value.includes('your-supabase-anon') ||
    value.includes('<YOUR_')
  )
}

export function getRuntimeConfig() {
  const override = readSessionOverride()

  const rawApiBase =
    override.apiBaseUrl ||
    readViteEnv('VITE_API_BASE_URL') ||
    readViteEnv('API_BASE_URL') ||
    readWindowEnv('API_BASE_URL') ||
    'http://127.0.0.1:8000'

  const rawSupabaseUrl =
    override.supabaseUrl ||
    readViteEnv('VITE_SUPABASE_URL') ||
    readViteEnv('SUPABASE_URL') ||
    readWindowEnv('SUPABASE_URL') ||
    ''

  const rawAnonKey =
    override.supabaseAnonKey ||
    readViteEnv('VITE_SUPABASE_ANON_KEY') ||
    readViteEnv('SUPABASE_ANON_KEY') ||
    readWindowEnv('SUPABASE_ANON_KEY') ||
    ''

  const apiBaseUrl = rawApiBase.replace(/\/+$/, '')
  const supabaseUrl = isPlaceholder(rawSupabaseUrl) ? '' : rawSupabaseUrl.replace(/\/+$/, '')
  const supabaseAnonKey = isPlaceholder(rawAnonKey) ? '' : rawAnonKey

  if (isServiceRoleKey(supabaseAnonKey)) {
    throw new Error(
      'Security error: A Supabase service_role key cannot be used in the browser. Use the public anon/publishable key.'
    )
  }

  return {
    apiBaseUrl,
    supabaseUrl,
    supabaseAnonKey,
    hasOverride: Boolean(override.supabaseUrl || override.supabaseAnonKey || override.apiBaseUrl),
  }
}

export function isSupabaseConfigured() {
  try {
    const cfg = getRuntimeConfig()
    return Boolean(cfg.supabaseUrl && cfg.supabaseAnonKey)
  } catch {
    return false
  }
}

export function saveDevConfigOverride({ apiBaseUrl, supabaseUrl, supabaseAnonKey }) {
  const cleanUrl = String(supabaseUrl || '').trim().replace(/\/+$/, '')
  const cleanKey = String(supabaseAnonKey || '').trim()
  const cleanApi = String(apiBaseUrl || 'http://127.0.0.1:8000').trim().replace(/\/+$/, '')

  if (isServiceRoleKey(cleanKey)) {
    throw new Error('Refused: Never enter a Supabase service_role key in the browser.')
  }
  if (!cleanUrl || !cleanKey) {
    throw new Error('Both Supabase URL and public Anon Key are required.')
  }
  try {
    const parsed = new URL(cleanUrl)
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
      throw new Error('Invalid Supabase URL protocol.')
    }
  } catch {
    throw new Error('Enter a valid Supabase project URL (e.g. https://xyz.supabase.co).')
  }

  sessionStorage.setItem(
    SESSION_OVERRIDE_KEY,
    JSON.stringify({
      apiBaseUrl: cleanApi,
      supabaseUrl: cleanUrl,
      supabaseAnonKey: cleanKey,
    })
  )
}

export function clearDevConfigOverride() {
  sessionStorage.removeItem(SESSION_OVERRIDE_KEY)
}
