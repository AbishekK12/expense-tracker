/**
 * Accessible modal dialogs: Record Create/Edit, Record Details, and Destructive Confirmation.
 */

import { el, formatCurrency, formatDate, getMinorUnit, icon, todayISO } from '../js/formatters.js'
import {
  validateBudgetPayload,
  validateCategoryPayload,
  validateExpensePayload,
  validateIncomePayload,
} from '../js/validators.js'

let activeBackdrop = null
let previousFocus = null

function closeActiveModal() {
  if (activeBackdrop) {
    document.removeEventListener('keydown', handleEscape)
    activeBackdrop.remove()
    activeBackdrop = null
  }
  if (previousFocus && typeof previousFocus.focus === 'function') {
    previousFocus.focus()
    previousFocus = null
  }
}

function handleEscape(event) {
  if (event.key === 'Escape') {
    closeActiveModal()
  }
}

function mountModal(dialogNode) {
  closeActiveModal()
  previousFocus = document.activeElement

  const backdrop = el(
    'div',
    {
      className: 'modal-backdrop',
      role: 'dialog',
      'aria-modal': 'true',
      onMouseDown: (e) => {
        if (e.target === backdrop) closeActiveModal()
      },
    },
    [dialogNode]
  )

  document.body.appendChild(backdrop)
  activeBackdrop = backdrop
  document.addEventListener('keydown', handleEscape)

  const focusable = dialogNode.querySelector('input, select, button.primary-button, button.danger-button')
  if (focusable) focusable.focus()
}

export function openConfirmModal({
  title = 'Confirm action',
  message = 'Are you sure you want to continue?',
  confirmLabel = 'Confirm',
  danger = true,
  onConfirm,
}) {
  let busy = false
  const errorBox = el('div', { className: 'form-error', hidden: true })
  const confirmBtn = el(
    'button',
    {
      type: 'button',
      className: danger ? 'danger-button' : 'primary-button',
      onClick: async () => {
        if (busy) return
        busy = true
        confirmBtn.disabled = true
        confirmBtn.textContent = 'Working...'
        errorBox.hidden = true
        try {
          await onConfirm()
          closeActiveModal()
        } catch (err) {
          errorBox.textContent = err?.message || 'Action failed.'
          errorBox.hidden = false
          busy = false
          confirmBtn.disabled = false
          confirmBtn.textContent = confirmLabel
        }
      },
    },
    confirmLabel
  )

  const dialog = el('div', { className: 'modal' }, [
    el('div', { className: 'modal-head' }, [
      el('div', {}, [
        el('span', { className: 'eyebrow' }, 'Confirmation'),
        el('h2', {}, title),
      ]),
      el(
        'button',
        { type: 'button', className: 'icon-button', 'aria-label': 'Close', onClick: closeActiveModal },
        [icon('close', 16)]
      ),
    ]),
    el('p', { style: { margin: 0, color: 'var(--text-secondary)' } }, message),
    errorBox,
    el('div', { className: 'modal-actions' }, [
      el('button', { type: 'button', className: 'secondary-button', onClick: closeActiveModal }, 'Cancel'),
      confirmBtn,
    ]),
  ])

  mountModal(dialog)
}

export function openDetailsModal({ title, rows, onEdit }) {
  const detailRows = rows.map(([label, val]) =>
    el('div', { className: 'detail-row' }, [el('span', {}, label), el('b', {}, val || '—')])
  )

  const actions = [
    el('button', { type: 'button', className: 'secondary-button', onClick: closeActiveModal }, 'Close'),
  ]
  if (typeof onEdit === 'function') {
    actions.push(
      el(
        'button',
        {
          type: 'button',
          className: 'primary-button',
          onClick: () => {
            closeActiveModal()
            onEdit()
          },
        },
        [icon('edit', 14), el('span', {}, 'Edit record')]
      )
    )
  }

  const dialog = el('div', { className: 'modal' }, [
    el('div', { className: 'modal-head' }, [
      el('div', {}, [
        el('span', { className: 'eyebrow' }, 'Record details'),
        el('h2', {}, title),
      ]),
      el(
        'button',
        { type: 'button', className: 'icon-button', 'aria-label': 'Close', onClick: closeActiveModal },
        [icon('close', 16)]
      ),
    ]),
    el('div', { className: 'detail-grid' }, detailRows),
    el('div', { className: 'modal-actions' }, actions),
  ])

  mountModal(dialog)
}

export function openRecordModal({
  kind, // 'expense' | 'income' | 'category' | 'budget'
  initial = null,
  categories = [],
  currencies = [],
  defaultCurrency = 'INR',
  defaultMonth = '',
  onSave,
}) {
  const isEdit = Boolean(initial?.id)
  const labelMap = {
    expense: 'Expense',
    income: 'Income',
    category: 'Category',
    budget: 'Budget',
  }
  const entityLabel = labelMap[kind] || 'Record'

  const errorBox = el('div', { className: 'form-error', hidden: true })
  let submitting = false

  const activeCurrencyList = currencies.length
    ? currencies
    : [{ code: 'INR', name: 'Indian Rupee', symbol: '₹', minor_unit: 2 }]

  const initialCurrency = (initial?.currency || defaultCurrency || 'INR').toUpperCase()

  const buildCurrencySelect = () =>
    el(
      'select',
      { id: 'modal-currency', name: 'currency' },
      activeCurrencyList.map((c) =>
        el(
          'option',
          { value: c.code, selected: c.code === initialCurrency },
          `${c.code} (${c.symbol}) — ${c.name}`
        )
      )
    )

  const buildCategoryPicker = (targetKind, initialLabel, initialCatId) => {
    const matching = categories.filter(
      (c) => !c.is_archived && (c.kind === targetKind || c.kind === 'both')
    )
    const matchedById = initialCatId ? matching.find((c) => c.id === initialCatId) : null
    const matchedByName = !matchedById && initialLabel
      ? matching.find((c) => c.name.toLowerCase() === initialLabel.toLowerCase())
      : null
    const preselected = matchedById || matchedByName

    const selectEl = el('select', { id: 'modal-category-select' }, [
      el('option', { value: '' }, 'Select category...'),
      ...matching.map((c) =>
        el('option', { value: c.id, selected: preselected?.id === c.id }, c.name)
      ),
      el(
        'option',
        { value: '__custom__', selected: !preselected && Boolean(initialLabel) },
        '+ Type a new category name...'
      ),
    ])

    const customInput = el('input', {
      id: 'modal-category-custom',
      type: 'text',
      maxLength: 80,
      placeholder: targetKind === 'income' ? 'e.g. Salary, Freelance' : 'e.g. Groceries, Rent',
      value: !preselected && initialLabel ? initialLabel : '',
    })

    const customWrap = el(
      'div',
      {
        className: 'field',
        hidden: !(selectEl.value === '__custom__' || matching.length === 0),
      },
      [
        el('label', { for: 'modal-category-custom' }, targetKind === 'income' ? 'Custom source name' : 'Custom category name'),
        customInput,
      ]
    )

    if (matching.length === 0) {
      selectEl.value = '__custom__'
      customWrap.hidden = false
    }

    selectEl.addEventListener('change', () => {
      const useCustom = selectEl.value === '__custom__'
      customWrap.hidden = !useCustom
      if (useCustom) customInput.focus()
    })

    return { selectEl, customInput, customWrap, matching }
  }

  const fields = []
  let readValues

  if (kind === 'expense' || kind === 'income') {
    const isIncome = kind === 'income'
    const descInput = el('input', {
      id: 'modal-description',
      type: 'text',
      maxLength: 200,
      placeholder: isIncome ? 'e.g. Monthly salary credit' : 'e.g. Weekly groceries',
      value: initial?.description || '',
      required: true,
    })

    const picker = buildCategoryPicker(
      kind,
      isIncome ? initial?.source : initial?.category,
      initial?.category_id
    )

    const currencySelect = buildCurrencySelect()
    const amountInput = el('input', {
      id: 'modal-amount',
      type: 'number',
      min: '0.01',
      step: 'any',
      placeholder: '0.00',
      value: initial?.amount != null ? String(initial.amount) : '',
      required: true,
    })
    const dateInput = el('input', {
      id: 'modal-date',
      type: 'date',
      value: (isIncome ? initial?.income_date : initial?.expense_date) || todayISO(),
      required: true,
    })

    fields.push(
      el('div', { className: 'field' }, [el('label', { for: 'modal-description' }, 'Description'), descInput]),
      el('div', { className: 'field' }, [
        el('label', { for: 'modal-category-select' }, isIncome ? 'Income source' : 'Category'),
        picker.selectEl,
      ]),
      picker.customWrap,
      el('div', { className: 'form-two' }, [
        el('div', { className: 'field' }, [el('label', { for: 'modal-amount' }, 'Amount'), amountInput]),
        el('div', { className: 'field' }, [el('label', { for: 'modal-currency' }, 'Currency'), currencySelect]),
      ]),
      el('div', { className: 'field' }, [
        el('label', { for: 'modal-date' }, isIncome ? 'Income date' : 'Expense date'),
        dateInput,
      ])
    )

    readValues = () => {
      const curr = currencySelect.value
      const minorUnit = getMinorUnit(curr, activeCurrencyList)
      const selectedVal = picker.selectEl.value
      const matched = picker.matching.find((c) => c.id === selectedVal)
      const label = selectedVal === '__custom__' ? picker.customInput.value : matched?.name || ''
      const category_id = matched ? matched.id : null

      if (isIncome) {
        return validateIncomePayload({
          description: descInput.value,
          source: label,
          category_id,
          amount: amountInput.value,
          currency: curr,
          income_date: dateInput.value,
          minorUnit,
        })
      }
      return validateExpensePayload({
        description: descInput.value,
        category: label,
        category_id,
        amount: amountInput.value,
        currency: curr,
        expense_date: dateInput.value,
        minorUnit,
      })
    }
  } else if (kind === 'category') {
    const nameInput = el('input', {
      id: 'modal-cat-name',
      type: 'text',
      maxLength: 80,
      placeholder: 'e.g. Dining Out',
      value: initial?.name || '',
      required: true,
    })
    const kindSelect = el('select', { id: 'modal-cat-kind' }, [
      el('option', { value: 'expense', selected: (initial?.kind || 'expense') === 'expense' }, 'Expense'),
      el('option', { value: 'income', selected: initial?.kind === 'income' }, 'Income'),
      el('option', { value: 'both', selected: initial?.kind === 'both' }, 'Both'),
    ])
    const colorInput = el('input', {
      id: 'modal-cat-color',
      type: 'color',
      value: initial?.color || '#493078',
    })

    fields.push(
      el('div', { className: 'field' }, [el('label', { for: 'modal-cat-name' }, 'Category name'), nameInput]),
      el('div', { className: 'form-two' }, [
        el('div', { className: 'field' }, [el('label', { for: 'modal-cat-kind' }, 'Applies to'), kindSelect]),
        el('div', { className: 'field' }, [el('label', { for: 'modal-cat-color' }, 'Badge color'), colorInput]),
      ])
    )

    readValues = () =>
      validateCategoryPayload({
        name: nameInput.value,
        kind: kindSelect.value,
        color: colorInput.value,
      })
  } else {
    // Budget
    const picker = buildCategoryPicker('expense', initial?.category, initial?.category_id)
    const currencySelect = buildCurrencySelect()
    const amountInput = el('input', {
      id: 'modal-budget-amount',
      type: 'number',
      min: '0.01',
      step: 'any',
      placeholder: '0.00',
      value: initial?.amount != null ? String(initial.amount) : '',
      required: true,
    })
    const monthInput = el('input', {
      id: 'modal-budget-month',
      type: 'month',
      value: initial?.month || defaultMonth || todayISO().slice(0, 7),
      required: true,
    })

    fields.push(
      el('div', { className: 'field' }, [el('label', { for: 'modal-category-select' }, 'Expense category'), picker.selectEl]),
      picker.customWrap,
      el('div', { className: 'form-two' }, [
        el('div', { className: 'field' }, [el('label', { for: 'modal-budget-amount' }, 'Monthly limit'), amountInput]),
        el('div', { className: 'field' }, [el('label', { for: 'modal-currency' }, 'Currency'), currencySelect]),
      ]),
      el('div', { className: 'field' }, [el('label', { for: 'modal-budget-month' }, 'Budget month'), monthInput])
    )

    readValues = () => {
      const curr = currencySelect.value
      const minorUnit = getMinorUnit(curr, activeCurrencyList)
      const selectedVal = picker.selectEl.value
      const matched = picker.matching.find((c) => c.id === selectedVal)
      const label = selectedVal === '__custom__' ? picker.customInput.value : matched?.name || ''
      const category_id = matched ? matched.id : null
      return validateBudgetPayload({
        category: label,
        category_id,
        month: monthInput.value,
        amount: amountInput.value,
        currency: curr,
        minorUnit,
      })
    }
  }

  const submitBtn = el(
    'button',
    { type: 'submit', className: 'primary-button' },
    `${isEdit ? 'Update' : 'Save'} ${entityLabel.toLowerCase()}`
  )

  const form = el(
    'form',
    {
      className: 'modal',
      noValidate: true,
      onSubmit: async (e) => {
        e.preventDefault()
        if (submitting) return
        errorBox.hidden = true

        const { error, payload } = readValues()
        if (error) {
          errorBox.textContent = error
          errorBox.hidden = false
          return
        }

        submitting = true
        submitBtn.disabled = true
        submitBtn.textContent = 'Saving...'
        try {
          await onSave(payload)
          closeActiveModal()
        } catch (err) {
          errorBox.textContent = err?.message || `Unable to save ${entityLabel.toLowerCase()}.`
          errorBox.hidden = false
          submitting = false
          submitBtn.disabled = false
          submitBtn.textContent = `${isEdit ? 'Update' : 'Save'} ${entityLabel.toLowerCase()}`
        }
      },
    },
    [
      el('div', { className: 'modal-head' }, [
        el('div', {}, [
          el('span', { className: 'eyebrow' }, 'PaisaFlow'),
          el('h2', {}, `${isEdit ? 'Edit' : 'Add'} ${entityLabel}`),
        ]),
        el(
          'button',
          { type: 'button', className: 'icon-button', 'aria-label': 'Close modal', onClick: closeActiveModal },
          [icon('close', 16)]
        ),
      ]),
      ...fields,
      errorBox,
      el('div', { className: 'modal-actions' }, [
        el('button', { type: 'button', className: 'secondary-button', onClick: closeActiveModal }, 'Cancel'),
        submitBtn,
      ]),
    ]
  )

  mountModal(form)
}
