/**
 * Settings and Profile page.
 * Displays verified account details from GET /api/auth/me and active currencies from GET /api/currencies.
 * Supports display name & password updates via Supabase Auth, plus session currency switching.
 */

import { api } from '../js/api.js'
import { updateUserPassword, updateUserProfileMetadata } from '../js/auth.js'
import { el, icon } from '../js/formatters.js'
import { getState, setNotice, setState } from '../js/state.js'
import { validatePassword } from '../js/validators.js'

export async function renderSettingsPage(container, { onCurrencyChange, onLogout, onError, isStale }) {
  const state = getState()
  let authContext = null
  try {
    authContext = await api.get('/api/auth/me')
  } catch (err) {
    if (isStale && isStale()) return
    if (onError) onError(err?.message || 'Unable to verify account status.')
  }

  if (isStale && isStale()) return

  const user = state.user || {}
  const nameInput = el('input', {
    id: 'settings-fullname',
    type: 'text',
    maxLength: 120,
    value: user.full_name || '',
    placeholder: 'Your display name',
  })
  const nameMsg = el('div', { className: 'form-error', hidden: true })
  const saveNameBtn = el('button', { type: 'submit', className: 'primary-button' }, 'Update display name')

  const profileForm = el(
    'form',
    {
      className: 'form-stack',
      onSubmit: async (e) => {
        e.preventDefault()
        nameMsg.hidden = true
        const clean = nameInput.value.trim()
        saveNameBtn.disabled = true
        saveNameBtn.textContent = 'Saving...'
        try {
          await updateUserProfileMetadata(clean)
          setState({ user: { ...getState().user, full_name: clean } })
          setNotice('Display name updated.')
        } catch (err) {
          nameMsg.textContent = err?.message || 'Unable to update display name.'
          nameMsg.hidden = false
        } finally {
          saveNameBtn.disabled = false
          saveNameBtn.textContent = 'Update display name'
        }
      },
    },
    [
      el('div', { className: 'field' }, [
        el('label', { for: 'settings-fullname' }, 'Display name'),
        nameInput,
      ]),
      nameMsg,
      el('div', {}, [saveNameBtn]),
    ]
  )

  const newPwInput = el('input', {
    id: 'settings-new-pw',
    type: 'password',
    placeholder: 'At least 8 characters',
    autocomplete: 'new-password',
  })
  const confirmPwInput = el('input', {
    id: 'settings-confirm-pw',
    type: 'password',
    placeholder: 'Confirm new password',
    autocomplete: 'new-password',
  })
  const pwMsg = el('div', { className: 'form-error', hidden: true })
  const savePwBtn = el('button', { type: 'submit', className: 'secondary-button' }, 'Change password')

  const passwordForm = el(
    'form',
    {
      className: 'form-stack',
      onSubmit: async (e) => {
        e.preventDefault()
        pwMsg.hidden = true
        const check = validatePassword(newPwInput.value, 8)
        if (!check.valid) {
          pwMsg.textContent = check.error
          pwMsg.hidden = false
          return
        }
        if (newPwInput.value !== confirmPwInput.value) {
          pwMsg.textContent = 'Passwords do not match.'
          pwMsg.hidden = false
          return
        }
        savePwBtn.disabled = true
        savePwBtn.textContent = 'Updating...'
        try {
          await updateUserPassword(newPwInput.value)
          newPwInput.value = ''
          confirmPwInput.value = ''
          setNotice('Password updated successfully.')
        } catch (err) {
          pwMsg.textContent = err?.message || 'Unable to update password.'
          pwMsg.hidden = false
        } finally {
          savePwBtn.disabled = false
          savePwBtn.textContent = 'Change password'
        }
      },
    },
    [
      el('div', { className: 'field' }, [el('label', { for: 'settings-new-pw' }, 'New password'), newPwInput]),
      el('div', { className: 'field' }, [el('label', { for: 'settings-confirm-pw' }, 'Confirm password'), confirmPwInput]),
      pwMsg,
      el('div', {}, [savePwBtn]),
    ]
  )

  const currencySelect = el(
    'select',
    {
      id: 'settings-currency',
      onChange: (e) => onCurrencyChange(e.target.value),
    },
    state.currencies.map((c) =>
      el(
        'option',
        { value: c.code, selected: c.code === state.selectedCurrency },
        `${c.code} (${c.symbol}) — ${c.name}`
      )
    )
  )

  container.innerHTML = ''
  container.appendChild(
    el('div', { className: 'settings-grid' }, [
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Account Profile'),
            el('p', {}, 'Verified identity and workspace profile details'),
          ]),
        ]),
        el('div', { className: 'kv-list' }, [
          el('div', { className: 'kv-item' }, [
            el('span', {}, 'Email address'),
            el('b', {}, authContext?.email || user.email || '—'),
          ]),
          el('div', { className: 'kv-item' }, [
            el('span', {}, 'Account ID'),
            el('code', {}, authContext?.user_id || user.id || '—'),
          ]),
          el('div', { className: 'kv-item' }, [
            el('span', {}, 'Session status'),
            el(
              'span',
              { className: 'tag green' },
              `${authContext?.role || 'authenticated'} · ${authContext?.profile_exists ? 'Profile active' : 'Pending'}`
            ),
          ]),
        ]),
        el('div', { style: { marginTop: '20px' } }, [profileForm]),
      ]),
      el('section', { className: 'panel' }, [
        el('div', { className: 'panel-head' }, [
          el('div', {}, [
            el('h2', {}, 'Preferences & Security'),
            el('p', {}, 'Display currency, password management, and session sign-out'),
          ]),
        ]),
        el('div', { className: 'form-stack' }, [
          el('div', { className: 'field' }, [
            el('label', { for: 'settings-currency' }, 'Session display currency'),
            currencySelect,
            el(
              'span',
              { className: 'field-hint' },
              'Applies to dashboard, analytics, and report views for the current session.'
            ),
          ]),
          el('hr', { style: { border: 0, borderTop: '1px solid var(--border-light)', width: '100%' } }),
          passwordForm,
          el('hr', { style: { border: 0, borderTop: '1px solid var(--border-light)', width: '100%' } }),
          el('div', {}, [
            el(
              'button',
              { type: 'button', className: 'danger-button', onClick: onLogout },
              [icon('logout', 15), el('span', {}, 'Sign out of PaisaFlow')]
            ),
          ]),
        ]),
      ]),
    ])
  )
}
