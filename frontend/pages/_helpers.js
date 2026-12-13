export {
  el,
  formatCurrency,
  formatDate,
  formatMonthLabel,
  formatPercent,
  formatShortMonth,
  getMinorUnit,
  icon,
} from '../js/formatters.js'

export function formatDateTimeSafe(isoValue) {
  if (!isoValue) return '—'
  const dt = new Date(isoValue)
  if (Number.isNaN(dt.getTime())) return String(isoValue)
  return dt.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
