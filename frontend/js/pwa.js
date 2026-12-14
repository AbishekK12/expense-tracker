/**
 * Safe Progressive Web App (PWA) service worker registration and offline status handler.
 * Registers ./sw.js only on HTTPS or localhost, avoids duplicate registrations,
 * checks for deployment updates cleanly, and keeps authentication untouched.
 */

import { getState, setError, setNotice } from './state.js'

let initialized = false
let registrationPromise = null

export function isSecurePwaOrigin() {
  if (typeof window === 'undefined' || !window.location) return false
  const { protocol, hostname } = window.location
  return (
    protocol === 'https:' ||
    hostname === 'localhost' ||
    hostname === '127.0.0.1' ||
    hostname === '[::1]'
  )
}

export async function registerServiceWorker() {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) {
    return null
  }
  if (!isSecurePwaOrigin()) {
    return null
  }
  if (registrationPromise) {
    return registrationPromise
  }

  registrationPromise = (async () => {
    try {
      const existing = await navigator.serviceWorker.getRegistration('./')
      const registration =
        existing ||
        (await navigator.serviceWorker.register('./sw.js', {
          scope: './',
          updateViaCache: 'none',
        }))

      registration.addEventListener('updatefound', () => {
        const nextWorker = registration.installing
        if (!nextWorker) return
        nextWorker.addEventListener('statechange', () => {
          if (
            nextWorker.state === 'installed' &&
            navigator.serviceWorker.controller &&
            getState().authStatus === 'authenticated'
          ) {
            setNotice('A newer version of PaisaFlow is ready. Reload to apply updates.')
          }
        })
      })

      // Check for updated static assets on startup
      registration.update().catch(() => {})

      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible' && navigator.onLine) {
          registration.update().catch(() => {})
        }
      })

      return registration
    } catch {
      // Never allow SW registration issues to break authentication or UI rendering
      return null
    }
  })()

  return registrationPromise
}

export function initPwa() {
  if (initialized || typeof window === 'undefined') return
  initialized = true

  window.addEventListener('offline', () => {
    if (getState().authStatus === 'authenticated') {
      setError(
        'You are offline. Financial data cannot be fetched or saved until connection is restored.'
      )
    }
  })

  window.addEventListener('online', () => {
    if (getState().authStatus === 'authenticated') {
      setNotice('Internet connection restored.')
    }
  })

  if (document.readyState === 'complete') {
    registerServiceWorker()
  } else {
    window.addEventListener('load', () => registerServiceWorker(), { once: true })
  }
}
