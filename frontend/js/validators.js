/**
 * Client-side form validation matching FastAPI Pydantic v2 schemas.
 */

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/
const MONTH_RE = /^\d{4}-(0[1-9]|1[0-2])$/
const HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/
const CURRENCY_RE = /^[A-Za-z]{3}$/
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function isValidCalendarDate(dateStr) {
  if (!DATE_RE.test(dateStr)) return false
  const [y, m, d] = dateStr.split('-').map(Number)
  const dt = new Date(Date.UTC(y, m - 1, d))
  return (
    dt.getUTCFullYear() === y &&
    dt.getUTCMonth() === m - 1 &&
    dt.getUTCDate() === d
  )
}

export function validatePositiveDecimal(rawValue, minorUnit = 2, currencyCode = 'INR') {
  const text = String(rawValue ?? '').trim()
  if (!text) return { valid: false, error: 'Amount is required.' }
  if (!/^\d+(\.\d+)?$/.test(text)) {
    return { valid: false, error: 'Amount must be a valid positive number.' }
  }
  const num = Number(text)
  if (!Number.isFinite(num) || num <= 0) {
    return { valid: false, error: 'Amount must be greater than zero.' }
  }
  if (num >= 100000000000000) {
    return { valid: false, error: 'Amount exceeds the maximum supported value.' }
  }
  const dotIdx = text.indexOf('.')
  if (dotIdx !== -1) {
    const decimals = text.slice(dotIdx + 1).replace(/0+$/, '').length
    if (decimals > minorUnit) {
      return {
        valid: false,
        error: `Amount for ${currencyCode} cannot exceed ${minorUnit} decimal place(s).`,
      }
    }
  }
  return { valid: true, value: text }
}

export function validateExpensePayload({
  description,
  category,
  category_id,
  amount,
  currency,
  expense_date,
  minorUnit = 2,
}) {
  const desc = String(description || '').trim()
  if (!desc) return { error: 'Description is required.' }
  if (desc.length > 200) return { error: 'Description cannot exceed 200 characters.' }

  const cat = String(category || '').trim()
  if (!cat && !category_id) return { error: 'Category is required.' }
  if (cat.length > 80) return { error: 'Category cannot exceed 80 characters.' }

  const curr = String(currency || 'INR').trim().toUpperCase()
  if (!CURRENCY_RE.test(curr)) return { error: 'Select a valid 3-letter currency.' }

  const amt = validatePositiveDecimal(amount, minorUnit, curr)
  if (!amt.valid) return { error: amt.error }

  const dt = String(expense_date || '').trim()
  if (!isValidCalendarDate(dt)) return { error: 'Enter a valid expense date (YYYY-MM-DD).' }

  const payload = {
    description: desc,
    amount: amt.value,
    currency: curr,
    expense_date: dt,
  }
  if (category_id) payload.category_id = category_id
  if (cat) payload.category = cat
  return { payload }
}

export function validateIncomePayload({
  description,
  source,
  category_id,
  amount,
  currency,
  income_date,
  minorUnit = 2,
}) {
  const desc = String(description || '').trim()
  if (!desc) return { error: 'Description is required.' }
  if (desc.length > 200) return { error: 'Description cannot exceed 200 characters.' }

  const src = String(source || '').trim()
  if (!src && !category_id) return { error: 'Income source is required.' }
  if (src.length > 80) return { error: 'Income source cannot exceed 80 characters.' }

  const curr = String(currency || 'INR').trim().toUpperCase()
  if (!CURRENCY_RE.test(curr)) return { error: 'Select a valid 3-letter currency.' }

  const amt = validatePositiveDecimal(amount, minorUnit, curr)
  if (!amt.valid) return { error: amt.error }

  const dt = String(income_date || '').trim()
  if (!isValidCalendarDate(dt)) return { error: 'Enter a valid income date (YYYY-MM-DD).' }

  const payload = {
    description: desc,
    amount: amt.value,
    currency: curr,
    income_date: dt,
  }
  if (category_id) payload.category_id = category_id
  if (src) payload.source = src
  return { payload }
}

export function validateCategoryPayload({ name, kind, color, is_archived }) {
  const cleanName = String(name || '').trim()
  if (!cleanName) return { error: 'Category name is required.' }
  if (cleanName.length > 80) return { error: 'Category name cannot exceed 80 characters.' }

  if (!['expense', 'income', 'both'].includes(kind)) {
    return { error: 'Category type must be expense, income, or both.' }
  }
  const cleanColor = String(color || '#64748b').trim()
  if (!HEX_COLOR_RE.test(cleanColor)) {
    return { error: 'Color must be a valid hex code (e.g. #493078).' }
  }

  const payload = { name: cleanName, kind, color: cleanColor }
  if (typeof is_archived === 'boolean') payload.is_archived = is_archived
  return { payload }
}

export function validateBudgetPayload({
  category,
  category_id,
  month,
  amount,
  currency,
  minorUnit = 2,
}) {
  const cat = String(category || '').trim()
  if (!cat && !category_id) return { error: 'Expense category is required.' }
  if (cat.length > 80) return { error: 'Category name cannot exceed 80 characters.' }

  const cleanMonth = String(month || '').trim()
  if (!MONTH_RE.test(cleanMonth)) return { error: 'Month must use YYYY-MM format.' }

  const curr = String(currency || 'INR').trim().toUpperCase()
  if (!CURRENCY_RE.test(curr)) return { error: 'Select a valid 3-letter currency.' }

  const amt = validatePositiveDecimal(amount, minorUnit, curr)
  if (!amt.valid) return { error: amt.error }

  const payload = {
    month: cleanMonth,
    amount: amt.value,
    currency: curr,
  }
  if (category_id) payload.category_id = category_id
  if (cat) payload.category = cat
  return { payload }
}

export function validateEmail(email) {
  const clean = String(email || '').trim()
  if (!EMAIL_RE.test(clean)) return { valid: false, error: 'Enter a valid email address.' }
  return { valid: true, value: clean }
}

export function validatePassword(password, minLength = 8) {
  const val = String(password || '')
  if (val.length < minLength) {
    return { valid: false, error: `Password must be at least ${minLength} characters long.` }
  }
  return { valid: true, value: val }
}
