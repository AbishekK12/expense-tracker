/**
 * Reusable sortable responsive data table component.
 */

import { el, icon } from '../js/formatters.js'
import { createEmptyState } from './alerts.js'

/**
 * columns: [{ key, label, sortKey?, align?, cellClass?, render(row) }]
 * actions: [{ label, icon, danger?, onClick(row) }]
 */
export function createDataTable({
  columns,
  rows,
  sortBy = '',
  sortOrder = 'desc',
  onSort,
  actions = [],
  emptyTitle = 'No matching records',
  emptyText = 'Try adjusting your filters or create a new record.',
  emptyActionLabel,
  onEmptyAction,
}) {
  if (!rows || rows.length === 0) {
    return createEmptyState({
      title: emptyTitle,
      text: emptyText,
      actionLabel: emptyActionLabel,
      onAction: onEmptyAction,
    })
  }

  const headCells = columns.map((col) => {
    const isRight = col.align === 'right' || col.cellClass === 'amount-cell'
    const thClass = [col.sortKey && typeof onSort === 'function' ? 'sortable' : '', isRight ? 'align-right' : '']
      .filter(Boolean)
      .join(' ')

    if (col.sortKey && typeof onSort === 'function') {
      const active = sortBy === col.sortKey
      const arrow = active ? (sortOrder === 'asc' ? ' ↑' : ' ↓') : ''
      return el('th', { className: thClass }, [
        el(
          'button',
          {
            type: 'button',
            className: 'th-sort-btn',
            onClick: () => onSort(col.sortKey),
          },
          [el('span', {}, `${col.label}${arrow}`), !active ? icon('sort', 12) : null]
        ),
      ])
    }
    return el('th', { className: thClass }, col.label)
  })

  if (actions.length > 0) {
    headCells.push(el('th', { className: 'align-right' }, 'Actions'))
  }

  const bodyRows = rows.map((row) => {
    const cells = columns.map((col) => {
      const content = typeof col.render === 'function' ? col.render(row) : row[col.key]
      const isRight = col.align === 'right' || col.cellClass === 'amount-cell'
      const tdClass = [col.cellClass || '', isRight && col.cellClass !== 'amount-cell' ? 'align-right' : '']
        .filter(Boolean)
        .join(' ')
      return el('td', { className: tdClass }, [content])
    })

    if (actions.length > 0) {
      const btns = actions.map((act) =>
        el(
          'button',
          {
            type: 'button',
            className: act.danger ? 'danger' : '',
            title: act.label,
            'aria-label': act.label,
            onClick: () => act.onClick(row),
          },
          [icon(act.icon, 15)]
        )
      )
      cells.push(el('td', {}, [el('div', { className: 'row-actions' }, btns)]))
    }

    return el('tr', {}, cells)
  })

  return el('div', { className: 'table-wrap' }, [
    el('table', { className: 'data-table' }, [
      el('thead', {}, [el('tr', {}, headCells)]),
      el('tbody', {}, bodyRows),
    ]),
  ])
}
