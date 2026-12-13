/**
 * Pure Vanilla JS SVG Charting Library for PaisaFlow.
 * Harmonized with Royal Purple, Champagne Gold, Soft Lavender, and Ivory surfaces.
 * Supports grouped bar charts, single-series bar charts, trend line charts, and donut charts
 * with interactive hover tooltips and responsive sizing.
 */

import { el, formatCompactCurrency, formatPercent } from './formatters.js'

const SVG_NS = 'http://www.w3.org/2000/svg'

export const CHART_PALETTE = [
  '#493078', // Royal Purple
  '#D6B66B', // Champagne Gold
  '#178E63', // Accessible Green
  '#A78BFA', // Soft Lavender
  '#CF3E4F', // Accessible Red
  '#6E56CF', // Deep Lavender
  '#2E7D9B', // Slate Teal
  '#B8933F', // Burnished Gold
]

function svgEl(tag, attrs = {}, text = null) {
  const node = document.createElementNS(SVG_NS, tag)
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined && v !== null) node.setAttribute(k, String(v))
  }
  if (text !== null) node.textContent = String(text)
  return node
}

let activeTooltip = null

function showTooltip(event, htmlLines) {
  hideTooltip()
  const tip = el('div', { className: 'chart-tooltip' })
  htmlLines.forEach((line, idx) => {
    if (idx > 0) tip.appendChild(document.createElement('br'))
    tip.appendChild(document.createTextNode(line))
  })
  document.body.appendChild(tip)
  activeTooltip = tip
  moveTooltip(event)
}

function moveTooltip(event) {
  if (!activeTooltip) return
  activeTooltip.style.left = `${event.clientX}px`
  activeTooltip.style.top = `${event.clientY - 10}px`
}

function hideTooltip() {
  if (activeTooltip) {
    activeTooltip.remove()
    activeTooltip = null
  }
}

function renderEmptyChart(container, text) {
  container.innerHTML = ''
  container.appendChild(
    el('div', { className: 'empty' }, [
      el('b', {}, 'No chart data'),
      el('span', {}, text),
    ])
  )
}

/**
 * Grouped or single-series vertical bar chart.
 */
export function renderBarChart(container, { data, series, currencyCode = 'INR', formatValue, emptyText }) {
  hideTooltip()
  if (!data || !data.length || data.every((d) => series.every((s) => Number(d[s.key] || 0) === 0))) {
    renderEmptyChart(container, emptyText || 'Add transactions to visualize cash flow.')
    return
  }

  container.innerHTML = ''
  const width = 680
  const height = 240
  const pad = { top: 16, right: 16, bottom: 30, left: 64 }
  const plotW = width - pad.left - pad.right
  const plotH = height - pad.top - pad.bottom

  let maxVal = 0
  for (const item of data) {
    for (const s of series) {
      const v = Number(item[s.key] || 0)
      if (v > maxVal) maxVal = v
    }
  }
  maxVal = maxVal > 0 ? maxVal * 1.15 : 100

  const svg = svgEl('svg', {
    class: 'chart-svg',
    viewBox: `0 0 ${width} ${height}`,
    role: 'img',
    'aria-label': 'Bar chart',
  })

  const ticks = 4
  for (let i = 0; i <= ticks; i++) {
    const ratio = i / ticks
    const y = pad.top + plotH - ratio * plotH
    const val = maxVal * ratio
    svg.appendChild(
      svgEl('line', {
        x1: pad.left,
        y1: y,
        x2: width - pad.right,
        y2: y,
        stroke: i === 0 ? '#DFD8C8' : '#ECE7DC',
        'stroke-dasharray': i === 0 ? '' : '3 3',
      })
    )
    svg.appendChild(
      svgEl(
        'text',
        {
          x: pad.left - 8,
          y: y + 4,
          'text-anchor': 'end',
          fill: '#777486',
          'font-size': '10.5',
        },
        formatCompactCurrency(val, currencyCode)
      )
    )
  }

  const groupW = plotW / data.length
  const barGap = 4
  const maxBarW = series.length === 1 ? 26 : 16
  const barW = Math.min(maxBarW, Math.max(5, (groupW - 14 - barGap * (series.length - 1)) / series.length))
  const totalGroupBarsW = series.length * barW + (series.length - 1) * barGap

  data.forEach((item, idx) => {
    const groupCenterX = pad.left + idx * groupW + groupW / 2
    const startX = groupCenterX - totalGroupBarsW / 2

    series.forEach((s, sIdx) => {
      const val = Math.max(0, Number(item[s.key] || 0))
      const barH = (val / maxVal) * plotH
      const x = startX + sIdx * (barW + barGap)
      const y = pad.top + plotH - barH

      const rect = svgEl('rect', {
        x,
        y,
        width: barW,
        height: Math.max(barH, val > 0 ? 2 : 0),
        rx: 4,
        fill: s.color,
        style: 'cursor: pointer; transition: opacity 120ms ease;',
      })

      const lines = [
        item.tooltipLabel || item.label,
        ...series.map((ser) => `${ser.name}: ${formatValue(Number(item[ser.key] || 0))}`),
      ]
      rect.addEventListener('mouseenter', (e) => {
        rect.setAttribute('opacity', '0.82')
        showTooltip(e, lines)
      })
      rect.addEventListener('mousemove', moveTooltip)
      rect.addEventListener('mouseleave', () => {
        rect.setAttribute('opacity', '1')
        hideTooltip()
      })
      svg.appendChild(rect)
    })

    svg.appendChild(
      svgEl(
        'text',
        {
          x: groupCenterX,
          y: height - 8,
          'text-anchor': 'middle',
          fill: '#777486',
          'font-size': '10.5',
        },
        item.label
      )
    )
  })

  const box = el('div', { className: 'chart-box' }, [svg])
  if (series.length > 1) {
    const legend = el(
      'div',
      { className: 'chart-legend' },
      series.map((s) =>
        el('span', { className: 'chart-legend-item' }, [
          el('span', { className: 'chart-legend-dot', style: { background: s.color } }),
          s.name,
        ])
      )
    )
    box.appendChild(legend)
  }
  container.appendChild(box)
}

/**
 * Multi-series trend line chart.
 */
export function renderTrendLineChart(container, { data, series, currencyCode = 'INR', formatValue, emptyText }) {
  hideTooltip()
  if (!data || !data.length) {
    renderEmptyChart(container, emptyText || 'No trend data available for the selected range.')
    return
  }

  container.innerHTML = ''
  const width = 680
  const height = 240
  const pad = { top: 18, right: 20, bottom: 30, left: 64 }
  const plotW = width - pad.left - pad.right
  const plotH = height - pad.top - pad.bottom

  let maxVal = 0
  for (const item of data) {
    for (const s of series) {
      const v = Number(item[s.key] || 0)
      if (v > maxVal) maxVal = v
    }
  }
  maxVal = maxVal > 0 ? maxVal * 1.15 : 100

  const svg = svgEl('svg', {
    class: 'chart-svg',
    viewBox: `0 0 ${width} ${height}`,
    role: 'img',
    'aria-label': 'Trend chart',
  })

  for (let i = 0; i <= 4; i++) {
    const ratio = i / 4
    const y = pad.top + plotH - ratio * plotH
    svg.appendChild(
      svgEl('line', {
        x1: pad.left,
        y1: y,
        x2: width - pad.right,
        y2: y,
        stroke: i === 0 ? '#DFD8C8' : '#ECE7DC',
        'stroke-dasharray': i === 0 ? '' : '3 3',
      })
    )
    svg.appendChild(
      svgEl(
        'text',
        {
          x: pad.left - 8,
          y: y + 4,
          'text-anchor': 'end',
          fill: '#777486',
          'font-size': '10.5',
        },
        formatCompactCurrency(maxVal * ratio, currencyCode)
      )
    )
  }

  const stepX = data.length > 1 ? plotW / (data.length - 1) : 0

  series.forEach((s) => {
    const points = data.map((item, idx) => {
      const x = data.length === 1 ? pad.left + plotW / 2 : pad.left + idx * stepX
      const val = Math.max(0, Number(item[s.key] || 0))
      const y = pad.top + plotH - (val / maxVal) * plotH
      return { x, y, val, item }
    })

    if (points.length > 1) {
      const d = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ')
      svg.appendChild(
        svgEl('path', {
          d,
          fill: 'none',
          stroke: s.color,
          'stroke-width': '2.6',
          'stroke-linecap': 'round',
          'stroke-linejoin': 'round',
        })
      )
    }

    points.forEach((p) => {
      const circle = svgEl('circle', {
        cx: p.x,
        cy: p.y,
        r: 4.5,
        fill: '#ffffff',
        stroke: s.color,
        'stroke-width': '2.4',
        style: 'cursor: pointer;',
      })
      circle.addEventListener('mouseenter', (e) => {
        circle.setAttribute('r', '6')
        showTooltip(e, [
          p.item.tooltipLabel || p.item.label,
          ...series.map((ser) => `${ser.name}: ${formatValue(Number(p.item[ser.key] || 0))}`),
        ])
      })
      circle.addEventListener('mousemove', moveTooltip)
      circle.addEventListener('mouseleave', () => {
        circle.setAttribute('r', '4.5')
        hideTooltip()
      })
      svg.appendChild(circle)
    })
  })

  data.forEach((item, idx) => {
    const x = data.length === 1 ? pad.left + plotW / 2 : pad.left + idx * stepX
    svg.appendChild(
      svgEl(
        'text',
        {
          x,
          y: height - 8,
          'text-anchor': 'middle',
          fill: '#777486',
          'font-size': '10.5',
        },
        item.label
      )
    )
  })

  const box = el('div', { className: 'chart-box' }, [svg])
  if (series.length > 1) {
    box.appendChild(
      el(
        'div',
        { className: 'chart-legend' },
        series.map((s) =>
          el('span', { className: 'chart-legend-item' }, [
            el('span', { className: 'chart-legend-dot', style: { background: s.color } }),
            s.name,
          ])
        )
      )
    )
  }
  container.appendChild(box)
}

/**
 * Category donut chart with interactive segments and legend.
 */
export function renderDonutChart(container, { items, totalAmount, formatValue, emptyText }) {
  hideTooltip()
  if (!items || !items.length || Number(totalAmount || 0) <= 0) {
    renderEmptyChart(container, emptyText || 'No category spending recorded for this period.')
    return
  }

  container.innerHTML = ''
  const size = 184
  const cx = size / 2
  const cy = size / 2
  const radius = 64
  const circumference = 2 * Math.PI * radius
  const total = items.reduce((acc, item) => acc + Math.max(0, Number(item.amount || 0)), 0)

  const svg = svgEl('svg', {
    width: size,
    height: size,
    viewBox: `0 0 ${size} ${size}`,
    role: 'img',
    'aria-label': 'Category breakdown donut chart',
  })

  let offset = 0
  const legendRows = []

  items.forEach((item, idx) => {
    const val = Math.max(0, Number(item.amount || 0))
    const color = CHART_PALETTE[idx % CHART_PALETTE.length]
    const fraction = total > 0 ? val / total : 0
    const segmentLen = fraction * circumference

    const circle = svgEl('circle', {
      cx,
      cy,
      r: radius,
      fill: 'none',
      stroke: color,
      'stroke-width': '24',
      'stroke-dasharray': `${Math.max(0, segmentLen - 2)} ${circumference}`,
      'stroke-dashoffset': -offset,
      transform: `rotate(-90 ${cx} ${cy})`,
      style: 'cursor: pointer; transition: stroke-width 120ms ease;',
    })

    circle.addEventListener('mouseenter', (e) => {
      circle.setAttribute('stroke-width', '28')
      showTooltip(e, [
        item.category,
        `${formatValue(val)} (${formatPercent(item.percentage)})`,
      ])
    })
    circle.addEventListener('mousemove', moveTooltip)
    circle.addEventListener('mouseleave', () => {
      circle.setAttribute('stroke-width', '24')
      hideTooltip()
    })

    svg.appendChild(circle)
    offset += segmentLen

    legendRows.push(
      el('div', { className: 'legend-row' }, [
        el('span', { className: 'chart-legend-dot', style: { background: color } }),
        el('span', { className: 'legend-row-label', title: item.category }, item.category),
        el('span', { className: 'muted' }, formatPercent(item.percentage)),
        el('b', {}, formatValue(val)),
      ])
    )
  })

  // Center label
  svg.appendChild(
    svgEl(
      'text',
      {
        x: cx,
        y: cy - 5,
        'text-anchor': 'middle',
        fill: '#777486',
        'font-size': '10',
        'font-weight': '700',
      },
      'Total'
    )
  )
  svg.appendChild(
    svgEl(
      'text',
      {
        x: cx,
        y: cy + 14,
        'text-anchor': 'middle',
        fill: '#242333',
        'font-size': '12.5',
        'font-weight': '800',
      },
      formatValue(totalAmount ?? total)
    )
  )

  container.appendChild(
    el('div', { className: 'donut-layout' }, [
      el('div', { style: { display: 'grid', placeItems: 'center' } }, [svg]),
      el('div', { className: 'donut-list' }, legendRows),
    ])
  )
}
