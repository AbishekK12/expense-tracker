/**
 * Reusable alert banners, loading bar, and empty state components.
 */

import { el, icon } from '../js/formatters.js'
import { getState, setState } from '../js/state.js'

export function renderAlerts(container) {
  const { error, notice, loading } = getState()
  container.innerHTML = ''

  if (loading) {
    container.appendChild(
      el('div', { className: 'loading-line', role: 'progressbar', 'aria-label': 'Loading data' })
    )
  }

  if (error) {
    container.appendChild(
      el('div', { className: 'alert error', role: 'alert' }, [
        el('div', { className: 'alert-body' }, [icon('alert', 16), el('span', {}, error)]),
        el(
          'button',
          {
            type: 'button',
            'aria-label': 'Dismiss error',
            onClick: () => setState({ error: '' }),
          },
          [icon('close', 16)]
        ),
      ])
    )
  }

  if (notice) {
    container.appendChild(
      el('div', { className: 'alert success', role: 'status' }, [
        el('div', { className: 'alert-body' }, [icon('check', 16), el('span', {}, notice)]),
        el(
          'button',
          {
            type: 'button',
            'aria-label': 'Dismiss message',
            onClick: () => setState({ notice: '' }),
          },
          [icon('close', 16)]
        ),
      ])
    )
  }
}

export function createEmptyState({ title = 'Nothing here yet', text, actionLabel, onAction }) {
  const children = [
    el('div', { className: 'empty-icon' }, [icon('dollar', 20)]),
    el('b', {}, title),
    el('span', {}, text),
  ]
  if (actionLabel && typeof onAction === 'function') {
    children.push(
      el(
        'button',
        {
          type: 'button',
          className: 'secondary-button',
          style: { marginTop: '6px' },
          onClick: onAction,
        },
        actionLabel
      )
    )
  }
  return el('div', { className: 'empty' }, children)
}

export function createSkeletonLoader(count = 3) {
  return el(
    'div',
    { className: 'skeleton-grid', 'aria-busy': 'true', 'aria-label': 'Loading content' },
    Array.from({ length: count }, () => el('div', { className: 'skeleton-box' }))
  )
}
