/**
 * Categories management page: filter by kind/search/archived, create, edit, archive, restore, permanent delete.
 */

import { api, buildQuery } from '../js/api.js'
import { el, icon } from '../js/formatters.js'
import { createEmptyState, createSkeletonLoader } from '../components/alerts.js'
import { openConfirmModal, openRecordModal } from '../components/modal.js'

const catState = {
  kind: '',
  search: '',
  includeArchived: false,
}

export async function renderCategoriesPage(container, { onDataChanged, onError, isStale }) {
  let loadSeq = 0

  const kindFilter = el(
    'select',
    { className: 'filter-control' },
    [
      el('option', { value: '', selected: catState.kind === '' }, 'All types'),
      el('option', { value: 'expense', selected: catState.kind === 'expense' }, 'Expense'),
      el('option', { value: 'income', selected: catState.kind === 'income' }, 'Income'),
      el('option', { value: 'both', selected: catState.kind === 'both' }, 'Both'),
    ]
  )
  const searchInput = el('input', {
    type: 'search',
    placeholder: 'Search categories...',
    value: catState.search,
  })
  const archivedCheckbox = el('input', {
    id: 'cat-include-archived',
    type: 'checkbox',
    checked: catState.includeArchived,
  })

  const summaryHost = el('div')
  const gridHost = el('div')

  async function loadCategories() {
    const seq = ++loadSeq
    summaryHost.innerHTML = ''
    gridHost.innerHTML = ''
    gridHost.appendChild(createSkeletonLoader(2))

    try {
      const res = await api.get(
        `/api/categories${buildQuery({
          kind: catState.kind,
          include_archived: catState.includeArchived ? 'true' : '',
          search: catState.search.trim(),
        })}`
      )
      if (seq !== loadSeq || (isStale && isStale())) return
      const items = res.items || []

      if (items.length > 0) {
        const expCount = items.filter((c) => c.kind === 'expense' || c.kind === 'both').length
        const incCount = items.filter((c) => c.kind === 'income' || c.kind === 'both').length
        const archCount = items.filter((c) => c.is_archived).length
        summaryHost.appendChild(
          el('div', { className: 'ledger-summary' }, [
            el('div', { className: 'ledger-stat' }, [
              el('small', {}, 'Visible Categories'),
              el('b', {}, String(items.length)),
            ]),
            el('div', { className: 'ledger-stat' }, [
              el('small', {}, 'Expense Capable'),
              el('b', {}, String(expCount)),
            ]),
            el('div', { className: 'ledger-stat' }, [
              el('small', {}, 'Income Capable'),
              el('b', {}, String(incCount)),
            ]),
            el('div', { className: 'ledger-stat' }, [
              el('small', {}, 'Archived'),
              el('b', {}, String(archCount)),
            ]),
          ])
        )
      }

      gridHost.innerHTML = ''

      if (!items.length) {
        gridHost.appendChild(
          createEmptyState({
            title: 'No categories found',
            text: 'Create categories to organize expenses, income sources, and monthly budgets.',
            actionLabel: 'Add category',
            onAction: () => openModal(null),
          })
        )
        return
      }

      const cards = items.map((cat) => {
        const actions = []
        if (!cat.is_archived) {
          actions.push(
            el(
              'button',
              {
                type: 'button',
                title: 'Edit category',
                'aria-label': `Edit ${cat.name}`,
                onClick: () => openModal(cat),
              },
              [icon('edit', 15)]
            ),
            el(
              'button',
              {
                type: 'button',
                title: 'Archive category',
                'aria-label': `Archive ${cat.name}`,
                onClick: () => confirmArchive(cat),
              },
              [icon('trash', 15)]
            )
          )
        } else {
          actions.push(
            el(
              'button',
              {
                type: 'button',
                title: 'Restore category',
                'aria-label': `Restore ${cat.name}`,
                onClick: () => restoreCategory(cat),
              },
              [icon('restore', 15)]
            ),
            el(
              'button',
              {
                type: 'button',
                className: 'danger',
                title: 'Delete permanently',
                'aria-label': `Permanently delete ${cat.name}`,
                onClick: () => confirmPermanentDelete(cat),
              },
              [icon('trash', 15)]
            )
          )
        }

        return el(
          'div',
          { className: `category-card${cat.is_archived ? ' archived' : ''}` },
          [
            el('span', { className: 'category-swatch', style: { background: cat.color || '#493078' } }),
            el('div', { className: 'category-card-body' }, [
              el('b', {}, cat.name),
              el('div', { className: 'category-card-meta' }, [
                el(
                  'span',
                  { className: `tag ${cat.kind === 'income' ? 'green' : cat.kind === 'both' ? 'gold' : ''}` },
                  cat.kind
                ),
                cat.is_archived ? el('span', { className: 'tag neutral' }, 'Archived') : null,
              ]),
            ]),
            el('div', { className: 'row-actions' }, actions),
          ]
        )
      })

      gridHost.appendChild(el('div', { className: 'category-grid' }, cards))
    } catch (err) {
      if (seq !== loadSeq || (isStale && isStale())) return
      gridHost.innerHTML = ''
      if (onError) onError(err?.message || 'Unable to load categories.')
    }
  }

  function openModal(cat) {
    openRecordModal({
      kind: 'category',
      initial: cat,
      onSave: async (payload) => {
        if (cat?.id) {
          await api.put(`/api/categories/${cat.id}`, payload)
          await onDataChanged('Category updated successfully.')
        } else {
          await api.post('/api/categories', payload)
          await onDataChanged('Category created successfully.')
        }
      },
    })
  }

  function confirmArchive(cat) {
    openConfirmModal({
      title: 'Archive category?',
      message: `Archive "${cat.name}"? Existing transactions and budgets linked to this category remain intact, and you can restore it later.`,
      confirmLabel: 'Archive category',
      danger: false,
      onConfirm: async () => {
        await api.delete(`/api/categories/${cat.id}`)
        await onDataChanged(`Category "${cat.name}" archived.`)
      },
    })
  }

  async function restoreCategory(cat) {
    try {
      await api.put(`/api/categories/${cat.id}`, {
        name: cat.name,
        kind: cat.kind,
        color: cat.color,
        is_archived: false,
      })
      await onDataChanged(`Category "${cat.name}" restored.`)
    } catch (err) {
      if (onError) onError(err?.message || 'Unable to restore category.')
    }
  }

  function confirmPermanentDelete(cat) {
    openConfirmModal({
      title: 'Permanently delete category?',
      message: `Permanently delete "${cat.name}"? Historical transactions and budgets keep their category label snapshot, while the category link is cleared.`,
      confirmLabel: 'Delete permanently',
      danger: true,
      onConfirm: async () => {
        await api.delete(`/api/categories/${cat.id}?permanent=true`)
        await onDataChanged(`Category "${cat.name}" permanently deleted.`)
      },
    })
  }

  let debounceTimer = null
  searchInput.addEventListener('input', () => {
    catState.search = searchInput.value
    clearTimeout(debounceTimer)
    debounceTimer = setTimeout(loadCategories, 240)
  })
  kindFilter.addEventListener('change', () => {
    catState.kind = kindFilter.value
    loadCategories()
  })
  archivedCheckbox.addEventListener('change', () => {
    catState.includeArchived = archivedCheckbox.checked
    loadCategories()
  })

  const panel = el('section', { className: 'panel' }, [
    el('div', { className: 'panel-head' }, [
      el('div', {}, [
        el('h2', {}, 'Categories'),
        el('p', {}, 'Organize expense categories and income sources with custom colors'),
      ]),
      el(
        'button',
        { type: 'button', className: 'primary-button', onClick: () => openModal(null) },
        [icon('plus', 15), el('span', {}, 'Add category')]
      ),
    ]),
    summaryHost,
    el('div', { className: 'filter-bar' }, [
      el('div', { className: 'filter-group search-group' }, [
        el('label', {}, 'Search'),
        el('div', { className: 'search-input-wrap' }, [icon('search', 15), searchInput]),
      ]),
      el('div', { className: 'filter-group' }, [el('label', {}, 'Type'), kindFilter]),
      el(
        'div',
        { className: 'filter-group', style: { justifyContent: 'center' } },
        [
          el('label', { className: 'checkbox-inline', for: 'cat-include-archived' }, [
            archivedCheckbox,
            el('span', {}, 'Show archived'),
          ]),
        ]
      ),
    ]),
    gridHost,
  ])

  container.innerHTML = ''
  container.appendChild(panel)
  await loadCategories()
}
