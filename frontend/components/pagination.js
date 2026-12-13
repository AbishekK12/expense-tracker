/**
 * Reusable pagination controls wired to FastAPI skip/limit/total/has_more responses.
 */

import { el, icon } from '../js/formatters.js'

export function createPagination({ skip, limit, total, hasMore, onPageChange, onLimitChange }) {
  const safeTotal = Number(total || 0)
  const start = safeTotal === 0 ? 0 : skip + 1
  const end = Math.min(safeTotal, skip + limit)
  const canPrev = skip > 0
  const canNext = Boolean(hasMore) || end < safeTotal

  return el('div', { className: 'pagination-bar' }, [
    el(
      'span',
      {},
      safeTotal === 0
        ? 'Showing 0 records'
        : `Showing ${start}–${end} of ${safeTotal} record${safeTotal === 1 ? '' : 's'}`
    ),
    el('div', { className: 'pagination-controls' }, [
      el('label', { for: 'page-size-select' }, 'Rows:'),
      el(
        'select',
        {
          id: 'page-size-select',
          'aria-label': 'Rows per page',
          onChange: (e) => onLimitChange(Number(e.target.value)),
        },
        [10, 25, 50, 100].map((size) =>
          el('option', { value: size, selected: size === limit }, String(size))
        )
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'icon-button',
          disabled: !canPrev,
          'aria-label': 'Previous page',
          onClick: () => onPageChange(Math.max(0, skip - limit)),
        },
        [icon('chevronLeft', 16)]
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'icon-button',
          disabled: !canNext,
          'aria-label': 'Next page',
          onClick: () => onPageChange(skip + limit),
        },
        [icon('chevronRight', 16)]
      ),
    ]),
  ])
}
