/**
 * Supabase Auth client wrapper for PaisaFlow.
 * Used strictly for user authentication and session token lifecycle.
 * Never accesses database tables directly and never logs tokens or credentials.
 */

import { getRuntimeConfig } from './config.js'

const SUPABASE_CDN_ESM = 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm'

let clientInstance = null
let clientConfigKey = ''
let authSubscription = null
let cachedSession = null

async function loadSupabaseCreateClient() {
  const mod = await import(/* @vite-ignore */ SUPABASE_CDN_ESM)
  if (!mod || typeof mod.createClient !== 'function') {
    throw new Error('Unable to initialize authentication SDK.')
  }
  return mod.createClient
}

export async function getSupabaseClient() {
  const cfg = getRuntimeConfig()
  if (!cfg.supabaseUrl || !cfg.supabaseAnonKey) {
    throw new Error(
      'Supabase Auth is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in frontend/env.js.'
    )
  }

  const nextKey = `${cfg.supabaseUrl}::${cfg.supabaseAnonKey}`
  if (clientInstance && clientConfigKey === nextKey) {
    return clientInstance
  }

  const createClient = await loadSupabaseCreateClient()
  clientInstance = createClient(cfg.supabaseUrl, cfg.supabaseAnonKey, {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
    },
  })
  clientConfigKey = nextKey
  return clientInstance
}

export function resetAuthClient() {
  if (authSubscription) {
    authSubscription.unsubscribe()
    authSubscription = null
  }
  clientInstance = null
  clientConfigKey = ''
  cachedSession = null
}

function mapAuthError(error, fallback) {
  const msg = String(error?.message || '').trim()
  if (!msg) return fallback
  const lower = msg.toLowerCase()
  if (lower.includes('invalid login credentials')) {
    return 'Invalid email or password. Please check your credentials and try again.'
  }
  if (lower.includes('email not confirmed')) {
    return 'Please verify your email address before signing in.'
  }
  if (lower.includes('user already registered')) {
    return 'An account with this email already exists. Try signing in instead.'
  }
  if (lower.includes('rate limit') || lower.includes('too many requests')) {
    return 'Too many attempts. Please wait a moment and try again.'
  }
  return msg
}

function urlIndicatesRecovery() {
  const hash = window.location.hash || ''
  const search = window.location.search || ''
  return hash.includes('type=recovery') || search.includes('type=recovery')
}

export async function initAuth(onAuthChange) {
  let cfg
  try {
    cfg = getRuntimeConfig()
  } catch (err) {
    return { configured: false, session: null, recovery: false, error: err.message }
  }

  if (!cfg.supabaseUrl || !cfg.supabaseAnonKey) {
    cachedSession = null
    return { configured: false, session: null, recovery: false, error: '' }
  }

  const recoveryHint = urlIndicatesRecovery()

  try {
    const supabase = await getSupabaseClient()

    if (authSubscription) {
      authSubscription.unsubscribe()
      authSubscription = null
    }

    const { data: subData } = supabase.auth.onAuthStateChange((event, session) => {
      cachedSession = session || null
      if (typeof onAuthChange === 'function') {
        onAuthChange(event, cachedSession)
      }
    })
    authSubscription = subData?.subscription || null

    // Handle PKCE auth code callback if present
    const params = new URLSearchParams(window.location.search)
    const code = params.get('code')
    if (code) {
      await supabase.auth.exchangeCodeForSession(code)
      const cleanUrl = `${window.location.origin}${window.location.pathname}${window.location.hash}`
      window.history.replaceState({}, document.title, cleanUrl)
    }

    const { data, error } = await supabase.auth.getSession()
    if (error) {
      return {
        configured: true,
        session: null,
        recovery: false,
        error: mapAuthError(error, 'Unable to restore authentication session.'),
      }
    }

    cachedSession = data?.session || null

    if (recoveryHint && window.location.hash.includes('access_token=')) {
      window.history.replaceState({}, document.title, `${window.location.origin}${window.location.pathname}`)
    }

    return {
      configured: true,
      session: cachedSession,
      recovery: recoveryHint && Boolean(cachedSession),
      error: '',
    }
  } catch (err) {
    return {
      configured: true,
      session: null,
      recovery: false,
      error: mapAuthError(err, 'Unable to connect to authentication service.'),
    }
  }
}

export async function signInWithPassword(email, password) {
  const supabase = await getSupabaseClient()
  const { data, error } = await supabase.auth.signInWithPassword({ email, password })
  if (error) {
    throw new Error(mapAuthError(error, 'Sign in failed.'))
  }
  cachedSession = data.session || null
  return data
}

export async function signUpWithPassword(email, password, fullName) {
  const supabase = await getSupabaseClient()
  const redirectTo = `${window.location.origin}${window.location.pathname}`
  const { data, error } = await supabase.auth.signUp({
    email,
    password,
    options: {
      emailRedirectTo: redirectTo,
      data: fullName ? { full_name: fullName.trim() } : {},
    },
  })
  if (error) {
    throw new Error(mapAuthError(error, 'Registration failed.'))
  }
  cachedSession = data.session || null
  return {
    session: data.session || null,
    user: data.user || null,
    needsEmailConfirmation: !data.session,
  }
}

export async function sendPasswordResetEmail(email) {
  const supabase = await getSupabaseClient()
  const redirectTo = `${window.location.origin}${window.location.pathname}?type=recovery`
  const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo })
  if (error) {
    throw new Error(mapAuthError(error, 'Unable to send password reset email.'))
  }
}

export async function updateUserPassword(newPassword) {
  const supabase = await getSupabaseClient()
  const { data, error } = await supabase.auth.updateUser({ password: newPassword })
  if (error) {
    throw new Error(mapAuthError(error, 'Unable to update password.'))
  }
  return data
}

export async function updateUserProfileMetadata(fullName) {
  const supabase = await getSupabaseClient()
  const { data, error } = await supabase.auth.updateUser({
    data: { full_name: String(fullName || '').trim() },
  })
  if (error) {
    throw new Error(mapAuthError(error, 'Unable to update profile display name.'))
  }
  return data
}

export async function signOut() {
  try {
    const supabase = await getSupabaseClient()
    await supabase.auth.signOut()
  } catch {
    // Clear local session state even if client isn't configured
  } finally {
    cachedSession = null
  }
}

export async function getAccessToken() {
  if (cachedSession?.access_token) {
    const expiresAt = Number(cachedSession.expires_at || 0)
    const nowSec = Math.floor(Date.now() / 1000)
    if (!expiresAt || expiresAt - nowSec > 30) {
      return cachedSession.access_token
    }
  }
  try {
    const supabase = await getSupabaseClient()
    const { data } = await supabase.auth.getSession()
    cachedSession = data?.session || null
    return cachedSession?.access_token || null
  } catch {
    return null
  }
}

export async function refreshSession() {
  try {
    const supabase = await getSupabaseClient()
    const { data, error } = await supabase.auth.refreshSession()
    if (error || !data?.session) {
      cachedSession = null
      return null
    }
    cachedSession = data.session
    return cachedSession.access_token || null
  } catch {
    cachedSession = null
    return null
  }
}

export function getCachedUser() {
  return cachedSession?.user || null
}
