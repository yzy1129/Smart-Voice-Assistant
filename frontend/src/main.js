import { createApp } from 'vue'
import App from './App.vue'
import './style.css'
import router from './router'

const clampByte = (value) => {
  const n = Number(value)
  if (!Number.isFinite(n)) return 0
  return Math.max(0, Math.min(255, Math.round(n)))
}

const parseHexToRgb = (hex) => {
  if (typeof hex !== 'string') return null
  const raw = hex.trim()
  const match = /^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.exec(raw)
  if (!match) return null
  let v = match[1]
  if (v.length === 3) v = v.split('').map((c) => c + c).join('')
  return {
    r: parseInt(v.slice(0, 2), 16),
    g: parseInt(v.slice(2, 4), 16),
    b: parseInt(v.slice(4, 6), 16),
  }
}

const parseRgbString = (value) => {
  if (typeof value !== 'string') return null
  const raw = value.trim()
  const match = /^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i.exec(raw)
  if (!match) return null
  return {
    r: clampByte(match[1]),
    g: clampByte(match[2]),
    b: clampByte(match[3]),
  }
}

const parseAnyColorToRgb = (value) => {
  const fromHex = parseHexToRgb(value)
  if (fromHex) return fromHex
  const fromRgb = parseRgbString(value)
  if (fromRgb) return fromRgb
  if (value && typeof value === 'object') {
    return {
      r: clampByte(value.r),
      g: clampByte(value.g),
      b: clampByte(value.b),
    }
  }
  return null
}

const srgbToLinear = (v) => {
  const x = v / 255
  return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4)
}

const relativeLuminance = (rgb) => {
  const r = srgbToLinear(clampByte(rgb?.r))
  const g = srgbToLinear(clampByte(rgb?.g))
  const b = srgbToLinear(clampByte(rgb?.b))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

const contrastRatio = (a, b) => {
  const l1 = relativeLuminance(a)
  const l2 = relativeLuminance(b)
  const lighter = Math.max(l1, l2)
  const darker = Math.min(l1, l2)
  return (lighter + 0.05) / (darker + 0.05)
}

const pickOnColor = (rgb) => {
  const dark = { r: 10, g: 10, b: 26 }
  const light = { r: 255, g: 255, b: 255 }
  const darkRatio = contrastRatio(rgb, dark)
  const lightRatio = contrastRatio(rgb, light)
  return darkRatio >= lightRatio ? '#0a0a1a' : '#ffffff'
}

const bootstrapThemeFromStorage = () => {
  if (typeof window === 'undefined' || typeof document === 'undefined') return
  const root = document.documentElement
  if (!root || !window.localStorage) return

  let rgb = null

  try {
    const rawUi = window.localStorage.getItem('uiSettings')
    if (rawUi) {
      try {
        const parsed = JSON.parse(rawUi) || {}
        if (parsed && parsed.themeRgb) {
          const parsedRgb = parseAnyColorToRgb(parsed.themeRgb)
          if (parsedRgb) rgb = parsedRgb
        } else if (typeof parsed.themeColor === 'string') {
          const parsedRgb = parseAnyColorToRgb(parsed.themeColor)
          if (parsedRgb) rgb = parsedRgb
        }
      } catch {
      }
    }

    if (!rgb) {
      const rawRgb = window.localStorage.getItem('appThemeRgb')
      if (rawRgb) {
        try {
          const parsed = JSON.parse(rawRgb)
          const parsedRgb = parseAnyColorToRgb(parsed)
          if (parsedRgb) rgb = parsedRgb
        } catch {
        }
      }
    }

    if (!rgb) {
      const rawTheme = window.localStorage.getItem('themeColor')
      if (rawTheme) {
        const parsedRgb = parseAnyColorToRgb(rawTheme)
        if (parsedRgb) rgb = parsedRgb
      }
    }
  } catch (error) {
    console.error('初始化主题配置失败:', error)
  }

  if (!rgb) return

  const r = clampByte(rgb.r)
  const g = clampByte(rgb.g)
  const b = clampByte(rgb.b)
  const css = `rgb(${r}, ${g}, ${b})`
  const onColor = pickOnColor({ r, g, b })
  const style = root.style

  style.setProperty('--theme-rgb', `${r}, ${g}, ${b}`)
  style.setProperty('--primary-color', css)
  style.setProperty('--theme-color', css)
  style.setProperty('--accent-color', css)
  style.setProperty('--theme-on', onColor)
  style.setProperty('--primary-gradient', `linear-gradient(45deg, ${css}, #409eff)`)
}

bootstrapThemeFromStorage()

const app = createApp(App)

app.use(router)

app.mount('#app')
