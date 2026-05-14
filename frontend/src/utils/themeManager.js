const KEY_PREFIX = 'pageTheme:'

const LEGACY_KEYS = {
  ChatView: 'chatThemeColor'
}

const normalizeTheme = (value) => {
  if (!value) return null
  const r = typeof value.r === 'number' ? value.r : null
  const g = typeof value.g === 'number' ? value.g : null
  const b = typeof value.b === 'number' ? value.b : null
  if (r === null || g === null || b === null) return null
  return { r, g, b }
}

export const themeToCssColor = (theme) => {
  if (!theme) return ''
  return `rgb(${theme.r}, ${theme.g}, ${theme.b})`
}

export const applyTheme = (theme) => {
  const color = themeToCssColor(theme)
  if (!color) return ''
  const r = typeof theme.r === 'number' ? theme.r : 0
  const g = typeof theme.g === 'number' ? theme.g : 0
  const b = typeof theme.b === 'number' ? theme.b : 0
  document.documentElement.style.setProperty('--primary-color', color)
  document.documentElement.style.setProperty('--theme-color', color)
  document.documentElement.style.setProperty('--accent-color', color)
  document.documentElement.style.setProperty('--theme-rgb', `${r}, ${g}, ${b}`)
  return color
}

export const getStoredTheme = (routeName) => {
  if (!routeName) return null
  const key = `${KEY_PREFIX}${routeName}`
  const raw = localStorage.getItem(key)
  if (raw) {
    try {
      const parsed = JSON.parse(raw)
      return normalizeTheme(parsed)
    } catch {
      return null
    }
  }
  const legacyKey = LEGACY_KEYS[routeName]
  if (!legacyKey) return null
  const legacyRaw = localStorage.getItem(legacyKey)
  if (!legacyRaw) return null
  try {
    const parsed = JSON.parse(legacyRaw)
    const normalized = normalizeTheme(parsed)
    if (!normalized) return null
    localStorage.setItem(key, JSON.stringify(normalized))
    return normalized
  } catch {
    return null
  }
}

export const saveTheme = (routeName, theme) => {
  if (!routeName) return ''
  const normalized = normalizeTheme(theme)
  if (!normalized) return ''
  const key = `${KEY_PREFIX}${routeName}`
  localStorage.setItem(key, JSON.stringify(normalized))
  return applyTheme(normalized)
}

export const loadAndApplyTheme = (routeName, defaultTheme) => {
  const stored = getStoredTheme(routeName)
  const theme = stored || normalizeTheme(defaultTheme)
  if (!theme) return { theme: null, color: '' }
  const color = applyTheme(theme)
  return { theme, color }
}

export const resetTheme = (routeName, defaultTheme) => {
  if (!routeName) return ''
  const key = `${KEY_PREFIX}${routeName}`
  localStorage.removeItem(key)
  const legacyKey = LEGACY_KEYS[routeName]
  if (legacyKey) {
    localStorage.removeItem(legacyKey)
  }
  const theme = normalizeTheme(defaultTheme)
  if (!theme) return ''
  return applyTheme(theme)
}

