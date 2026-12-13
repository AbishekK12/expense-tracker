/**
 * Reusable FastAPI HTTP client for PaisaFlow.
 * Attaches Supabase Bearer JWT on protected routes, handles 401 refresh & error mapping,
 * and supports CSV Blob downloads.
 */

import { getRuntimeConfig } from './config.js'
import { getAccessToken, refreshSession } from './auth.js'

let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
}

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function parseErrorDetail(body, status) {
  if (body && body.detail !== undefined) {
    if (typeof body.detail === 'string' && body.detail.trim()) {
      return body.detail.trim()
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0]
      if (first && typeof first.msg === 'string') {
        const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : ''
        return field ? `${field}: ${first.msg}` : first.msg
      }
    }
  }

  switch (status) {
    case 400:
      return 'Invalid request parameters. Please check your input.'
    case 401:
      return 'Your session has expired. Please sign in again.'
    case 403:
      return 'You do not have permission to perform this action.'
    case 404:
      return 'The requested record was not found.'
    case 409:
      return 'A conflicting record already exists.'
    case 422:
      return 'Validation failed. Please check the highlighted fields.'
    default:
      return status >= 500
        ? 'The server encountered an error. Please try again shortly.'
        : `Request failed (${status}).`
  }
}

async function performFetch(path, options = {}, { auth = true, isRetry = false } = {}) {
  const { apiBaseUrl } = getRuntimeConfig()
  const headers = new Headers(options.headers || {})

  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  if (auth) {
    const token = await getAccessToken()
    if (!token) {
      if (typeof unauthorizedHandler === 'function') unauthorizedHandler()
      throw new ApiError('Authentication required. Please sign in.', 401)
    }
    headers.set('Authorization', `Bearer ${token}`)
  }

  let response
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      ...options,
      headers,
    })
  } catch {
    throw new ApiError(
      'Unable to reach the PaisaFlow API server. Check your network connection or API URL.',
      0
    )
  }

  if (response.status === 401 && auth && !isRetry) {
    const refreshedToken = await refreshSession()
    if (refreshedToken) {
      return performFetch(path, options, { auth, isRetry: true })
    }
    if (typeof unauthorizedHandler === 'function') {
      unauthorizedHandler()
    }
  }

  if (!response.ok) {
    let body = null
    try {
      const text = await response.text()
      body = text ? JSON.parse(text) : null
    } catch {
      body = null
    }
    if (response.status === 401 && auth && typeof unauthorizedHandler === 'function') {
      unauthorizedHandler()
    }
    throw new ApiError(parseErrorDetail(body, response.status), response.status)
  }

  return response
}

export async function requestJson(path, options = {}, config = {}) {
  const response = await performFetch(path, options, config)
  if (response.status === 204) return undefined
  return response.json()
}

export function buildQuery(params = {}) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    search.set(key, String(value))
  }
  const qs = search.toString()
  return qs ? `?${qs}` : ''
}

export const api = {
  get: (path, config) => requestJson(path, { method: 'GET' }, config),
  post: (path, body, config) =>
    requestJson(path, { method: 'POST', body: JSON.stringify(body) }, config),
  put: (path, body, config) =>
    requestJson(path, { method: 'PUT', body: JSON.stringify(body) }, config),
  delete: (path, config) => requestJson(path, { method: 'DELETE' }, config),

  async downloadCsv(path, fallbackFilename = 'paisaflow-report.csv') {
    const response = await performFetch(path, { method: 'GET' }, { auth: true })
    const blob = await response.blob()
    const disposition = response.headers.get('Content-Disposition') || ''
    const match = /filename="?([^";]+)"?/i.exec(disposition)
    const filename = match?.[1] || fallbackFilename

    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = filename
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    return filename
  },
}
