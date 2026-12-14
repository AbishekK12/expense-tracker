/**
 * PaisaFlow Service Worker — App-Shell Caching Only.
 *
 * Security invariants:
 * - Never intercepts cross-origin API (Render) or Supabase Auth requests.
 * - Never caches non-GET requests (POST, PUT, PATCH, DELETE).
 * - Never caches requests with Authorization headers, /api/, /auth/, or auth callback URLs.
 * - Never fabricates offline financial saves or cached personal records.
 * - Uses Network-First for same-origin static shell files so deployments propagate immediately.
 */

const CACHE_VERSION = 'paisaflow-shell-v1'

const APP_SHELL_ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './env.js',
  './assets/favicon.svg',
  './assets/icon-192.png',
  './assets/icon-512.png',
  './assets/icon-maskable-192.png',
  './assets/icon-maskable-512.png',
  './assets/apple-touch-icon.png',
  './css/tokens.css',
  './css/layout.css',
  './css/components.css',
  './css/responsive.css',
  './js/api.js',
  './js/app.js',
  './js/auth.js',
  './js/charts.js',
  './js/config.js',
  './js/formatters.js',
  './js/pwa.js',
  './js/state.js',
  './js/validators.js',
  './components/alerts.js',
  './components/modal.js',
  './components/pagination.js',
  './components/sidebar.js',
  './components/tables.js',
  './components/topbar.js',
  './pages/_helpers.js',
  './pages/analytics.js',
  './pages/auth.js',
  './pages/budgets.js',
  './pages/categories.js',
  './pages/expenses.js',
  './pages/income.js',
  './pages/overview.js',
  './pages/reports.js',
  './pages/settings.js',
  './pages/transactions.js',
]

const STATIC_EXT_RE = /\.(?:html|css|js|svg|png|webmanifest)$/i

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_VERSION)
      .then((cache) =>
        Promise.allSettled(
          APP_SHELL_ASSETS.map((asset) =>
            cache.add(new Request(asset, { cache: 'reload' }))
          )
        )
      )
      .then(() => self.skipWaiting())
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key !== CACHE_VERSION)
            .map((oldKey) => caches.delete(oldKey))
        )
      )
      .then(() => self.clients.claim())
  )
})

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting()
  }
})

function isAuthCallbackUrl(url) {
  const s = url.search || ''
  return s.includes('code=') || s.includes('access_token=') || s.includes('type=recovery')
}

function isCacheableStaticRequest(request, url) {
  if (request.method !== 'GET') return false
  if (url.origin !== self.location.origin) return false
  if (request.headers.has('authorization')) return false
  if (url.pathname.endsWith('/sw.js')) return false
  if (url.pathname.startsWith('/api/') || url.pathname.includes('/auth/')) return false
  if (isAuthCallbackUrl(url)) return false

  if (request.mode === 'navigate') return true
  if (url.pathname === '/' || url.pathname.endsWith('/')) return true
  return STATIC_EXT_RE.test(url.pathname)
}

async function networkFirstNavigation(request) {
  try {
    const response = await fetch(request)
    if (response && response.ok && response.type === 'basic') {
      const cache = await caches.open(CACHE_VERSION)
      await cache.put('./index.html', response.clone())
    }
    return response
  } catch {
    const cached = (await caches.match('./index.html')) || (await caches.match('./'))
    if (cached) return cached
    return new Response('Offline — PaisaFlow shell is unavailable.', {
      status: 503,
      statusText: 'Service Unavailable',
      headers: { 'Content-Type': 'text/plain; charset=utf-8' },
    })
  }
}

async function networkFirstAsset(request) {
  try {
    const response = await fetch(request)
    if (
      response &&
      response.ok &&
      response.type === 'basic' &&
      !response.headers.has('set-cookie')
    ) {
      const cache = await caches.open(CACHE_VERSION)
      await cache.put(request, response.clone())
    }
    return response
  } catch {
    const cached = await caches.match(request)
    if (cached) return cached
    throw new Error('Asset unavailable offline')
  }
}

self.addEventListener('fetch', (event) => {
  const { request } = event
  let url
  try {
    url = new URL(request.url)
  } catch {
    return
  }

  if (!isCacheableStaticRequest(request, url)) {
    return
  }

  if (request.mode === 'navigate') {
    event.respondWith(networkFirstNavigation(request))
    return
  }

  event.respondWith(networkFirstAsset(request))
})
