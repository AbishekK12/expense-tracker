/**
 * Authentication pages: Loading state, Login, Registration, Forgot Password, Password Reset.
 * Implements a Royal split-screen layout without developer configuration clutter in normal login.
 */

import {
  sendPasswordResetEmail,
  signInWithPassword,
  signUpWithPassword,
  updateUserPassword,
} from '../js/auth.js'
import { el, icon } from '../js/formatters.js'
import { getState, setState } from '../js/state.js'
import { validateEmail, validatePassword } from '../js/validators.js'

const SVG_NS = 'http://www.w3.org/2000/svg'

function svgNode(tag, attrs = {}, children = []) {
  const node = document.createElementNS(SVG_NS, tag)
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined && v !== null) node.setAttribute(k, String(v))
  }
  for (const child of children) {
    if (child) node.appendChild(child)
  }
  return node
}

/**
 * Pure geometric finance & ledger illustration in Midnight Purple, Soft Lavender & Champagne Gold.
 * Contains no fake balances or synthetic user figures.
 */
function buildFinanceIllustration() {
  const svg = svgNode('svg', {
    viewBox: '0 0 440 240',
    role: 'img',
    'aria-label': 'PaisaFlow financial ledger illustration',
  })

  const defs = svgNode('defs', {}, [
    svgNode('linearGradient', { id: 'pf-area-grad', x1: '0', y1: '0', x2: '0', y2: '1' }, [
      svgNode('stop', { offset: '0%', 'stop-color': '#A78BFA', 'stop-opacity': '0.35' }),
      svgNode('stop', { offset: '100%', 'stop-color': '#A78BFA', 'stop-opacity': '0.0' }),
    ]),
    svgNode('linearGradient', { id: 'pf-gold-stroke', x1: '0', y1: '0', x2: '1', y2: '0' }, [
      svgNode('stop', { offset: '0%', 'stop-color': '#A78BFA' }),
      svgNode('stop', { offset: '60%', 'stop-color': '#D6B66B' }),
      svgNode('stop', { offset: '100%', 'stop-color': '#F0D898' }),
    ]),
  ])
  svg.appendChild(defs)

  // Subtle backdrop frame
  svg.appendChild(
    svgNode('rect', {
      x: 10,
      y: 12,
      width: 420,
      height: 216,
      rx: 16,
      fill: '#1B1136',
      stroke: 'rgba(214, 182, 107, 0.25)',
      'stroke-width': 1.2,
    })
  )

  // Top header dots & stylized ledger title bar
  svg.appendChild(svgNode('circle', { cx: 34, cy: 36, r: 4, fill: '#D6B66B' }))
  svg.appendChild(svgNode('circle', { cx: 48, cy: 36, r: 4, fill: '#A78BFA', opacity: '0.6' }))
  svg.appendChild(svgNode('rect', { x: 68, y: 31, width: 92, height: 10, rx: 5, fill: 'rgba(255,255,255,0.16)' }))
  svg.appendChild(svgNode('rect', { x: 336, y: 29, width: 72, height: 14, rx: 7, fill: 'rgba(214, 182, 107, 0.18)', stroke: 'rgba(214, 182, 107, 0.45)', 'stroke-width': 1 }))

  // Horizontal subtle gridlines
  ;[74, 108, 142, 176].forEach((y) => {
    svg.appendChild(
      svgNode('line', {
        x1: 30,
        y1: y,
        x2: 410,
        y2: y,
        stroke: 'rgba(167, 139, 250, 0.14)',
        'stroke-dasharray': '4 4',
      })
    )
  })

  // Stylized monthly bars (muted royal purple & emerald/gold accents)
  const bars = [
    { x: 46, h: 42, fill: 'rgba(167, 139, 250, 0.34)' },
    { x: 76, h: 64, fill: 'rgba(167, 139, 250, 0.45)' },
    { x: 106, h: 52, fill: 'rgba(167, 139, 250, 0.34)' },
    { x: 136, h: 78, fill: 'rgba(167, 139, 250, 0.55)' },
    { x: 166, h: 68, fill: 'rgba(167, 139, 250, 0.4)' },
    { x: 196, h: 92, fill: 'rgba(214, 182, 107, 0.78)' },
  ]
  bars.forEach((b) => {
    svg.appendChild(
      svgNode('rect', {
        x: b.x,
        y: 176 - b.h,
        width: 18,
        height: b.h,
        rx: 5,
        fill: b.fill,
      })
    )
  })

  // Smooth cashflow curve + area fill
  svg.appendChild(
    svgNode('path', {
      d: 'M 42 150 C 90 144, 118 112, 162 118 C 204 124, 232 82, 278 90 C 322 98, 354 64, 398 58 L 398 176 L 42 176 Z',
      fill: 'url(#pf-area-grad)',
    })
  )
  svg.appendChild(
    svgNode('path', {
      d: 'M 42 150 C 90 144, 118 112, 162 118 C 204 124, 232 82, 278 90 C 322 98, 354 64, 398 58',
      fill: 'none',
      stroke: 'url(#pf-gold-stroke)',
      'stroke-width': 3,
      'stroke-linecap': 'round',
    })
  )

  // Highlight nodes on curve
  ;[
    [162, 118, '#A78BFA'],
    [278, 90, '#D6B66B'],
    [398, 58, '#F0D898'],
  ].forEach(([cx, cy, stroke]) => {
    svg.appendChild(svgNode('circle', { cx, cy, r: 5.5, fill: '#21163F', stroke, 'stroke-width': 2.5 }))
  })

  // Bottom stylized ledger rows
  svg.appendChild(svgNode('rect', { x: 30, y: 194, width: 120, height: 10, rx: 5, fill: 'rgba(255,255,255,0.18)' }))
  svg.appendChild(svgNode('rect', { x: 164, y: 194, width: 88, height: 10, rx: 5, fill: 'rgba(167, 139, 250, 0.28)' }))
  svg.appendChild(svgNode('rect', { x: 344, y: 194, width: 64, height: 10, rx: 5, fill: 'rgba(52, 211, 153, 0.45)' }))

  return svg
}

export function renderAuthLoading(container) {
  container.innerHTML = ''
  container.appendChild(
    el('div', { className: 'auth-splash' }, [
      el('div', { className: 'auth-splash-card' }, [
        el('div', { className: 'brand-mark' }, [icon('rupee', 20)]),
        el('strong', {}, 'Verifying your PaisaFlow session...'),
        el('div', { className: 'loading-line', style: { width: '210px', margin: '0' } }),
      ]),
    ])
  )
}

export function renderAuthPage(container, { onAuthenticated }) {
  const state = getState()
  const mode = state.authStatus === 'recovery' ? 'reset' : state.authMode

  const titles = {
    login: {
      eyebrow: 'Member Access',
      heading: 'Welcome back',
      subtitle: 'Sign in to open your PaisaFlow financial ledger and budgets.',
      submit: 'Sign in to workspace',
    },
    register: {
      eyebrow: 'New Account',
      heading: 'Create your account',
      subtitle: 'Set up your personal workspace for expenses, income, and monthly budgets.',
      submit: 'Create account',
    },
    forgot: {
      eyebrow: 'Account Recovery',
      heading: 'Reset your password',
      subtitle: 'Enter your registered email and we will send a recovery link.',
      submit: 'Send reset link',
    },
    reset: {
      eyebrow: 'Security Update',
      heading: 'Set a new password',
      subtitle: 'Choose a strong password for your PaisaFlow account.',
      submit: 'Update password',
    },
  }
  const meta = titles[mode] || titles.login

  const nameInput = el('input', {
    id: 'auth-fullname',
    type: 'text',
    maxLength: 120,
    placeholder: 'e.g. Aarav Sharma',
    autocomplete: 'name',
  })
  const emailInput = el('input', {
    id: 'auth-email',
    type: 'email',
    placeholder: 'you@example.com',
    autocomplete: 'email',
    required: mode !== 'reset',
  })
  const passwordInput = el('input', {
    id: 'auth-password',
    type: 'password',
    placeholder: mode === 'register' || mode === 'reset' ? 'At least 8 characters' : 'Enter your password',
    autocomplete: mode === 'login' ? 'current-password' : 'new-password',
    required: mode !== 'forgot',
  })
  const confirmInput = el('input', {
    id: 'auth-confirm-password',
    type: 'password',
    placeholder: 'Re-enter your password',
    autocomplete: 'new-password',
    required: mode === 'register' || mode === 'reset',
  })

  const errorBox = el('div', { className: 'form-error', hidden: !state.authError }, state.authError)
  const successBox = el('div', { className: 'form-success', hidden: !state.authMessage }, state.authMessage)

  let submitting = false
  const submitBtn = el('button', { type: 'submit', className: 'primary-button btn-full' }, meta.submit)

  const formFields = []
  if (mode === 'register') {
    formFields.push(
      el('div', { className: 'field' }, [el('label', { for: 'auth-fullname' }, 'Full name (optional)'), nameInput])
    )
  }
  if (mode !== 'reset') {
    formFields.push(
      el('div', { className: 'field' }, [el('label', { for: 'auth-email' }, 'Email address'), emailInput])
    )
  }
  if (mode !== 'forgot') {
    formFields.push(
      el('div', { className: 'field' }, [
        el('label', { for: 'auth-password' }, mode === 'reset' ? 'New password' : 'Password'),
        passwordInput,
      ])
    )
  }
  if (mode === 'register' || mode === 'reset') {
    formFields.push(
      el('div', { className: 'field' }, [
        el('label', { for: 'auth-confirm-password' }, 'Confirm password'),
        confirmInput,
      ])
    )
  }

  const form = el(
    'form',
    {
      className: 'form-stack',
      noValidate: true,
      onSubmit: async (e) => {
        e.preventDefault()
        if (submitting) return
        errorBox.hidden = true
        successBox.hidden = true
        setState({ authError: '', authMessage: '' })

        if (!state.supabaseConfigured) {
          errorBox.textContent =
            'Authentication service is not configured yet. Set SUPABASE_URL and SUPABASE_ANON_KEY in frontend/env.js.'
          errorBox.hidden = false
          return
        }

        if (mode !== 'reset') {
          const emailCheck = validateEmail(emailInput.value)
          if (!emailCheck.valid) {
            errorBox.textContent = emailCheck.error
            errorBox.hidden = false
            return
          }
        }

        if (mode === 'login' && !passwordInput.value) {
          errorBox.textContent = 'Enter your password.'
          errorBox.hidden = false
          return
        }

        if (mode === 'register' || mode === 'reset') {
          const pwCheck = validatePassword(passwordInput.value, 8)
          if (!pwCheck.valid) {
            errorBox.textContent = pwCheck.error
            errorBox.hidden = false
            return
          }
          if (passwordInput.value !== confirmInput.value) {
            errorBox.textContent = 'Passwords do not match.'
            errorBox.hidden = false
            return
          }
        }

        submitting = true
        submitBtn.disabled = true
        submitBtn.textContent = 'Please wait...'

        try {
          if (mode === 'login') {
            await signInWithPassword(emailInput.value.trim(), passwordInput.value)
            await onAuthenticated()
            return
          }
          if (mode === 'register') {
            const res = await signUpWithPassword(
              emailInput.value.trim(),
              passwordInput.value,
              nameInput.value.trim()
            )
            if (res.needsEmailConfirmation) {
              setState({
                authMode: 'login',
                authMessage:
                  'Account created. Check your email inbox to confirm your address before signing in.',
                authError: '',
              })
              return
            }
            await onAuthenticated()
            return
          }
          if (mode === 'forgot') {
            await sendPasswordResetEmail(emailInput.value.trim())
            setState({
              authMessage:
                'If an account exists for that email, a password reset link has been sent.',
              authError: '',
            })
            return
          }
          if (mode === 'reset') {
            await updateUserPassword(passwordInput.value)
            setState({
              authStatus: 'authenticated',
              authMode: 'login',
              authMessage: '',
              authError: '',
            })
            await onAuthenticated()
            return
          }
        } catch (err) {
          errorBox.textContent = err?.message || 'Authentication request failed.'
          errorBox.hidden = false
        } finally {
          submitting = false
          submitBtn.disabled = false
          submitBtn.textContent = meta.submit
        }
      },
    },
    [...formFields, errorBox, successBox, submitBtn]
  )

  const links = []
  if (mode === 'login') {
    links.push(
      el(
        'button',
        {
          type: 'button',
          className: 'text-button',
          onClick: () => setState({ authMode: 'forgot', authError: '', authMessage: '' }),
        },
        'Forgot password?'
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'text-button',
          onClick: () => setState({ authMode: 'register', authError: '', authMessage: '' }),
        },
        'Create an account'
      )
    )
  } else if (mode === 'register' || mode === 'forgot') {
    links.push(
      el(
        'button',
        {
          type: 'button',
          className: 'text-button',
          onClick: () => setState({ authMode: 'login', authError: '', authMessage: '' }),
        },
        '← Back to sign in'
      )
    )
  } else if (mode === 'reset') {
    links.push(
      el(
        'button',
        {
          type: 'button',
          className: 'text-button',
          onClick: () =>
            setState({ authStatus: 'unauthenticated', authMode: 'login', authError: '', authMessage: '' }),
        },
        'Cancel and return to sign in'
      )
    )
  }

  const showcasePane = el('aside', { className: 'auth-showcase', 'aria-label': 'PaisaFlow Overview' }, [
    el('div', { className: 'auth-showcase-brand' }, [
      el('div', { className: 'brand-mark' }, [icon('rupee', 22)]),
      el('div', {}, [
        el('span', { className: 'auth-showcase-title' }, 'PaisaFlow'),
        el('span', { className: 'auth-showcase-sub' }, 'Personal Finance Ledger'),
      ]),
    ]),
    el('div', { className: 'auth-showcase-body' }, [
      el('span', { className: 'auth-pill' }, 'Private Wealth & Cashflow'),
      el('h2', {}, 'Clarity over every rupee, budget, and month.'),
      el(
        'p',
        {},
        'Organize income and expenses in a structured financial ledger, monitor category spending limits, and export clean reports from one secure workspace.'
      ),
      el('div', { className: 'auth-illustration-wrap' }, [buildFinanceIllustration()]),
    ]),
    el('div', { className: 'auth-highlights' }, [
      el('div', { className: 'auth-highlight-item' }, [
        el('strong', {}, 'Structured Ledger'),
        el('span', {}, 'Searchable income & expense entries'),
      ]),
      el('div', { className: 'auth-highlight-item' }, [
        el('strong', {}, 'Budget Guardrails'),
        el('span', {}, 'Monthly category limit tracking'),
      ]),
      el('div', { className: 'auth-highlight-item' }, [
        el('strong', {}, 'Verified Security'),
        el('span', {}, 'Token-authenticated data isolation'),
      ]),
    ]),
  ])

  const formPane = el('section', { className: 'auth-form-pane' }, [
    el('div', { className: 'auth-card' }, [
      el('div', { className: 'auth-mobile-brand' }, [
        el('div', { className: 'brand-mark' }, [icon('rupee', 18)]),
        el('div', {}, [
          el('strong', {}, 'PaisaFlow'),
          el('span', {}, 'Personal Finance Ledger'),
        ]),
      ]),
      el('div', { className: 'auth-header' }, [
        el('span', { className: 'eyebrow' }, meta.eyebrow),
        el('h1', { style: { marginTop: '6px' } }, meta.heading),
        el('p', {}, meta.subtitle),
      ]),
      form,
      el('div', { className: 'auth-links' }, links),
    ]),
  ])

  container.innerHTML = ''
  container.appendChild(el('main', { className: 'auth-split' }, [showcasePane, formPane]))
}
