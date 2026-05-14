<template>
  <div class="app-container">
    <!-- 背景装饰 -->
    <div class="background-effects">
      <div class="gradient-blob blob-1"></div>
      <div class="gradient-blob blob-2"></div>
      <div class="gradient-blob blob-3"></div>
      <div class="grid-overlay"></div>
    </div>
    
    <!-- 页面内容 -->
    <div class="content-wrapper">
      <router-view v-slot="{ Component }">
        <transition name="tech-fade" mode="out-in">
          <component v-if="Component" :is="Component" />
        </transition>
      </router-view>
    </div>
    
    <!-- 底部导航 -->
    <BottomNavigation />
  </div>
</template>

<script>
import { onMounted, onUnmounted, ref, provide, watch } from 'vue'
import { useRouter } from 'vue-router'
import { authApi, getAuthState, setAppMode, subscribeAuthState, updateOnlineStatus, getAppMode } from './utils/api'

import BottomNavigation from './components/BottomNavigation.vue'

export default {
  name: 'App',
  components: {
    BottomNavigation
  },
  setup() {
    const router = useRouter()
    const isOnline = ref(false)
    const appMode = ref(getAppMode())
    const currentTheme = ref('#00ffff')
    const themeRgb = ref({ r: 0, g: 255, b: 255 })
    const enableAnimations = ref(true)
    const authState = ref(getAuthState())
    let isSyncingTheme = false
    let isApplyingThemeFromServer = false
    let unsubscribeAuthState = null

    /**
     * 将任意数值安全地转换为 0-255 范围的整数
     * @param {number|string} value - 原始数值
     * @returns {number} 0-255 之间的整数
     */
    const clampByte = (value) => {
      const n = Number(value)
      if (!Number.isFinite(n)) return 0
      return Math.max(0, Math.min(255, Math.round(n)))
    }

    /**
     * 将 RGB 对象转换为十六进制颜色字符串
     * @param {{r:number,g:number,b:number}} rgb - RGB 颜色对象
     * @returns {string} 十六进制颜色字符串
     */
    const rgbToHex = (rgb) => {
      const r = clampByte(rgb?.r)
      const g = clampByte(rgb?.g)
      const b = clampByte(rgb?.b)
      const toHex = (v) => v.toString(16).padStart(2, '0')
      return `#${toHex(r)}${toHex(g)}${toHex(b)}`.toLowerCase()
    }

    /**
     * 将十六进制颜色字符串解析为 RGB 对象
     * @param {string} hex - 十六进制颜色字符串
     * @returns {{r:number,g:number,b:number}|null} 解析后的 RGB 对象
     */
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

    /**
     * 将 rgb(...) 字符串解析为 RGB 对象
     * @param {string} value - rgb 颜色字符串
     * @returns {{r:number,g:number,b:number}|null} 解析后的 RGB 对象
     */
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

    /**
     * 将任意支持的颜色表示解析为 RGB 对象
     * @param {string|{r:number,g:number,b:number}} value - 颜色值
     * @returns {{r:number,g:number,b:number}|null} 解析后的 RGB 对象
     */
    const parseAnyColorToRgb = (value) => {
      const fromHex = parseHexToRgb(value)
      if (fromHex) return fromHex
      const fromRgb = parseRgbString(value)
      if (fromRgb) return fromRgb
      return null
    }

    /**
     * 将 sRGB 分量转换为线性空间值
     * @param {number} v - 0-255 之间的 sRGB 分量
     * @returns {number} 线性空间分量
     */
    const srgbToLinear = (v) => {
      const x = v / 255
      return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4)
    }

    /**
     * 计算颜色的相对亮度（用于对比度计算）
     * @param {{r:number,g:number,b:number}} rgb - RGB 颜色对象
     * @returns {number} 相对亮度
     */
    const relativeLuminance = (rgb) => {
      const r = srgbToLinear(clampByte(rgb?.r))
      const g = srgbToLinear(clampByte(rgb?.g))
      const b = srgbToLinear(clampByte(rgb?.b))
      return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }

    /**
     * 计算两种颜色之间的对比度
     * @param {{r:number,g:number,b:number}} a - 第一个颜色
     * @param {{r:number,g:number,b:number}} b - 第二个颜色
     * @returns {number} 对比度值
     */
    const contrastRatio = (a, b) => {
      const l1 = relativeLuminance(a)
      const l2 = relativeLuminance(b)
      const lighter = Math.max(l1, l2)
      const darker = Math.min(l1, l2)
      return (lighter + 0.05) / (darker + 0.05)
    }

    /**
     * 根据背景色动态选择更合适的前景文字颜色
     * @param {{r:number,g:number,b:number}} rgb - 背景色 RGB
     * @returns {string} 推荐的文字颜色（十六进制）
     */
    const pickOnColor = (rgb) => {
      const dark = { r: 10, g: 10, b: 26 }
      const light = { r: 255, g: 255, b: 255 }
      const darkRatio = contrastRatio(rgb, dark)
      const lightRatio = contrastRatio(rgb, light)
      return darkRatio >= lightRatio ? '#0a0a1a' : '#ffffff'
    }

    /**
     * 将主题 RGB 值同步到 CSS 变量
     * @param {{r:number,g:number,b:number}} rgb - 主题 RGB 颜色
     * @returns {string} 应用后的 CSS 颜色字符串
     */
    const applyThemeRgbToCss = (rgb) => {
      const r = clampByte(rgb?.r)
      const g = clampByte(rgb?.g)
      const b = clampByte(rgb?.b)
      const css = `rgb(${r}, ${g}, ${b})`
      const onColor = pickOnColor({ r, g, b })

      document.documentElement.style.setProperty('--theme-rgb', `${r}, ${g}, ${b}`)
      document.documentElement.style.setProperty('--primary-color', css)
      document.documentElement.style.setProperty('--theme-color', css)
      document.documentElement.style.setProperty('--accent-color', css)
      document.documentElement.style.setProperty('--theme-on', onColor)
      document.documentElement.style.setProperty('--primary-gradient', `linear-gradient(45deg, ${css}, #409eff)`)
      document.documentElement.style.setProperty('--theme-transition', '300ms')
      return css
    }

    /**
     * 将主题 RGB 配置持久化到本地存储
     * @param {{r:number,g:number,b:number}} rgb - 主题 RGB 颜色
     * @returns {void}
     */
    const persistThemeRgb = (rgb) => {
      const normalized = { r: clampByte(rgb?.r), g: clampByte(rgb?.g), b: clampByte(rgb?.b) }
      try {
        localStorage.setItem('appThemeRgb', JSON.stringify(normalized))
        localStorage.setItem('themeColor', rgbToHex(normalized))

        const raw = localStorage.getItem('uiSettings')
        let next = {}
        if (raw) {
          try {
            next = JSON.parse(raw) || {}
          } catch {
            next = {}
          }
        }
        next.themeRgb = normalized
        next.themeColor = rgbToHex(normalized)
        localStorage.setItem('uiSettings', JSON.stringify(next))
      } catch (error) {
        console.error('保存主题到本地存储失败:', error)
      }
    }

    /**
     * 设置当前主题 RGB，并按需同步到本地与其他窗口
     * @param {{r:number,g:number,b:number}} rgb - 主题 RGB 颜色
     * @param {{persist?:boolean,emit?:boolean}} [options] - 持久化与事件配置
     * @returns {void}
     */
    const setThemeRgb = (rgb, options = {}) => {
      const normalized = { r: clampByte(rgb?.r), g: clampByte(rgb?.g), b: clampByte(rgb?.b) }
      const persist = options.persist !== false
      const emit = options.emit !== false
      isSyncingTheme = true
      themeRgb.value = normalized
      currentTheme.value = rgbToHex(normalized)
      applyThemeRgbToCss(normalized)
      if (persist) persistThemeRgb(normalized)
      if (emit) window.dispatchEvent(new CustomEvent('appThemeChanged', { detail: normalized }))
      isSyncingTheme = false
    }

    /**
     * 从本地存储加载已保存的主题设置
     * @returns {{r:number,g:number,b:number}|null} 加载到的主题 RGB 或 null
     */
    const loadThemeFromStorage = () => {
      try {
        const rawUi = localStorage.getItem('uiSettings')
        if (rawUi) {
          try {
            const parsed = JSON.parse(rawUi)
            if (parsed?.themeRgb) return parseAnyColorToRgb(parsed.themeRgb) || parsed.themeRgb
            if (typeof parsed?.themeColor === 'string') return parseAnyColorToRgb(parsed.themeColor)
          } catch {
          }
        }
        const rawRgb = localStorage.getItem('appThemeRgb')
        if (rawRgb) {
          try {
            const parsed = JSON.parse(rawRgb)
            if (parsed) return parseAnyColorToRgb(parsed) || parsed
          } catch {
          }
        }
        const rawTheme = localStorage.getItem('themeColor')
        if (rawTheme) return parseAnyColorToRgb(rawTheme)
      } catch (error) {
        console.error('读取主题配置失败:', error)
      }
      return null
    }

    /**
     * 从后端拉取用户配置的主题设置
     * @returns {Promise<({r:number,g:number,b:number}|null)>} 返回服务端主题 RGB 或 null
     */
    const fetchThemeFromServer = async () => {
      if (appMode.value !== 'online') return null
      if (!isOnline.value) return null
      const state = authState.value || {}
      if (!state.token || !state.user) return null
      try {
        const data = await authApi.getTheme()
        if (!data || !data.success) return null
        if (!data.updated_at && !data.created_at) return null
        const rgb = data.theme_rgb ? data.theme_rgb : null
        if (!rgb) return null
        isApplyingThemeFromServer = true
        setThemeRgb(rgb, { persist: true, emit: true })
        isApplyingThemeFromServer = false
        return rgb
      } catch {
        isApplyingThemeFromServer = false
        return null
      }
    }

    /**
     * 处理来自全局事件的主题变更通知
     * @param {CustomEvent|string} event - 主题变更事件或颜色值
     * @returns {void}
     */
    const handleThemeChanged = (event) => {
      const detail = event?.detail
      if (detail && typeof detail === 'object') {
        setThemeRgb(detail, { persist: true, emit: false })
        return
      }
      const rgb = parseAnyColorToRgb(detail)
      if (rgb) setThemeRgb(rgb, { persist: true, emit: false })
    }

    /**
     * 根据事件更新全局字体大小
     * @param {{detail:string}} event - 包含字体大小标识的事件
     * @returns {void}
     */
    const handleFontSizeChanged = (event) => {
      const size = event.detail
      if (typeof size !== 'string' || size.length === 0) return
      document.documentElement.classList.remove('font-small', 'font-medium', 'font-large')
      document.documentElement.classList.add(`font-${size}`)
    }

    /**
     * 处理来自设置页的动效开关事件
     * @param {{detail:boolean}} event - 包含开关状态的事件
     * @returns {void}
     */
    const handleAnimationToggled = (event) => {
      enableAnimations.value = !!event.detail
    }

    /**
     * 初始化应用核心状态，包括在线检测与周期性轮询
     * @returns {Promise<void>}
     */
    const initApp = async () => {
      await checkOnlineStatus(true)
      intervalId = window.setInterval(() => checkOnlineStatus(false), 10000)
    }

    /**
     * 检查后端在线状态并根据结果更新应用模式
     * @param {boolean} [isInitialCheck=false] - 是否为初始化阶段检查
     * @returns {Promise<void>}
     */
    const checkOnlineStatus = async (isInitialCheck = false) => {
      try {
        const result = await updateOnlineStatus()
        isOnline.value = result.isOnlineNow

        const newStatus = result.isOnlineNow
        const currentStatus = localStorage.getItem('app_mode') === 'online'

        if (newStatus !== currentStatus) {
          setAppMode(newStatus ? 'online' : 'offline')
          appMode.value = newStatus ? 'online' : 'offline'

          if (!newStatus) {
            ElMessage.warning('后端连接不可用，应用已切换到离线模式')
          } else if (isInitialCheck) {
            ElMessage.success('后端连接已恢复，应用已切换到在线模式')
          }
          console.log(`后端连接状态: ${newStatus ? '在线' : '离线'}`)
        }
      } catch (error) {
        console.error('检查在线状态失败:', error)
        if (localStorage.getItem('app_mode') === 'online') {
          setAppMode('offline')
          appMode.value = 'offline'
          ElMessage.warning('后端连接不可用，应用已切换到离线模式')
          console.log('后端连接状态: 离线')
        }
      }
    }

    /**
     * 播放指定地址的音频
     * @param {string} audioUrl - 音频资源地址
     * @returns {void}
     */
    const playAudio = (audioUrl) => {
      const audio = new Audio(audioUrl)
      audio.play().catch(error => {
        console.error('播放音频失败:', error)
      })
    }

    /**
     * 从本地存储读取会话历史记录
     * @returns {Array} 历史记录数组
     */
    const getHistory = () => {
      const history = localStorage.getItem('chatHistory')
      return history ? JSON.parse(history) : []
    }

    /**
     * 将会话历史记录写入本地存储
     * @param {Array} history - 会话历史记录数组
     * @returns {void}
     */
    const saveHistory = (history) => {
      localStorage.setItem('chatHistory', JSON.stringify(history))
    }

    /**
     * 对数组数据进行简单分页计算
     * @param {Array} data - 原始数据数组
     * @param {number} page - 当前页码（从 1 开始）
     * @param {number} pageSize - 每页数量
     * @returns {Array} 当前页数据
     */
    const getPagedData = (data, page, pageSize) => {
      const start = (page - 1) * pageSize
      const end = start + pageSize
      return data.slice(start, end)
    }

    /**
     * 创建防抖包装函数
     * @param {Function} func - 需要防抖执行的函数
     * @param {number} wait - 延迟时间毫秒
     * @returns {Function} 带防抖逻辑的新函数
     */
    const debounce = (func, wait) => {
      let timeout
      return function executedFunction(...args) {
        const later = () => {
          clearTimeout(timeout)
          func(...args)
        }
        clearTimeout(timeout)
        timeout = setTimeout(later, wait)
      }
    }

    /**
     * 将主题同步到服务端的防抖函数
     * @param {{r:number,g:number,b:number}} rgb - 主题 RGB 颜色
     * @returns {Promise<void>}
     */
    const syncThemeToServerDebounced = debounce(async (rgb) => {
      if (isApplyingThemeFromServer) return
      if (appMode.value !== 'online') return
      if (!isOnline.value) return
      const state = authState.value || {}
      if (!state.token || !state.user) return
      try {
        await authApi.updateTheme({ theme_rgb: rgb })
      } catch {
      }
    }, 800)

    /**
     * 创建节流包装函数
     * @param {Function} func - 需要节流执行的函数
     * @param {number} limit - 时间窗口毫秒
     * @returns {Function} 带节流逻辑的新函数
     */
    const throttle = (func, limit) => {
      let inThrottle
      return function(...args) {
        if (!inThrottle) {
          func.apply(this, args)
          inThrottle = true
          setTimeout(() => inThrottle = false, limit)
        }
      }
    }

    /**
     * 手动触发在线状态更新
     * @returns {Promise<{isOnlineNow:boolean}>} 当前在线状态结果
     */
    const updateConnectionStatus = async () => {
      const result = await updateOnlineStatus()
      isOnline.value = result.isOnlineNow
      return result
    }

    /**
     * 将任意颜色应用为当前主题颜色
     * @param {string|{r:number,g:number,b:number}} color - 颜色表示
     * @returns {void}
     */
    const applyThemeColor = (color) => {
      const rgb = parseAnyColorToRgb(color)
      if (!rgb) return
      setThemeRgb(rgb, { persist: false, emit: false })
    }

    /**
     * 根据开关设置控制全局动画效果
     * @param {boolean} enabled - 是否启用动画
     * @returns {void}
     */
    const toggleAnimations = (enabled) => {
      if (enabled) {
        document.documentElement.classList.remove('no-animations')
      } else {
        document.documentElement.classList.add('no-animations')
      }
    }
    
    // 监听主题变化
    watch(currentTheme, (newColor) => {
      if (isSyncingTheme) return
      const rgb = parseAnyColorToRgb(newColor)
      if (!rgb) return
      setThemeRgb(rgb, { persist: true, emit: true })
    })

    watch(
      themeRgb,
      (next) => {
        if (isApplyingThemeFromServer) return
        if (!next) return
        syncThemeToServerDebounced({ r: clampByte(next.r), g: clampByte(next.g), b: clampByte(next.b) })
      },
      { deep: true }
    )
    
    // 监听动画设置变化
    watch(enableAnimations, (enabled) => {
      toggleAnimations(enabled)
    })

    provide('appMode', appMode)
    provide('isOnline', isOnline)
    provide('currentTheme', currentTheme)
    provide('themeRgb', themeRgb)
    provide('setThemeRgb', setThemeRgb)
    provide('enableAnimations', enableAnimations)

    let intervalId = null

    const applyThemeFromStorageDebounced = debounce(() => {
      const nextRgb = loadThemeFromStorage()
      if (nextRgb) {
        setThemeRgb(nextRgb, { persist: false, emit: true })
      }
    }, 32)

    /**
     * 处理来自 storage 事件的主题更新
     * @param {StorageEvent} event - 存储变更事件
     * @returns {void}
     */
    const handleThemeStorage = (event) => {
      const key = event && typeof event.key === 'string' ? event.key : ''
      if (key !== 'appThemeRgb' && key !== 'themeColor' && key !== 'uiSettings') return
      applyThemeFromStorageDebounced()
    }

    /**
     * 窗口重新获得焦点时刷新主题
     * @returns {void}
     */
    const handleWindowFocus = () => {
      fetchThemeFromServer()
    }

    onMounted(async () => {
      await initApp()

      const savedUiSettings = localStorage.getItem('uiSettings')
      if (savedUiSettings) {
        try {
          const settings = JSON.parse(savedUiSettings)
          if (typeof settings.enableAnimations === 'boolean') {
            enableAnimations.value = settings.enableAnimations
          }
          if (typeof settings.fontSize === 'string' && settings.fontSize.length > 0) {
            document.documentElement.classList.remove('font-small', 'font-medium', 'font-large')
            document.documentElement.classList.add(`font-${settings.fontSize}`)
          }
        } catch (e) {
          console.error('解析UI设置失败:', e)
        }
      } else {
        const storedFontSize = localStorage.getItem('fontSize')
        if (storedFontSize) {
          document.documentElement.classList.remove('font-small', 'font-medium', 'font-large')
          document.documentElement.classList.add(`font-${storedFontSize}`)
        }
        const storedAnimation = localStorage.getItem('animationEnabled')
        if (storedAnimation !== null) {
          enableAnimations.value = storedAnimation === 'true'
        }
      }

      const serverRgb = await fetchThemeFromServer()
      if (!serverRgb) {
        const initialRgb = loadThemeFromStorage()
        if (initialRgb) {
          setThemeRgb(initialRgb, { persist: true, emit: true })
        } else {
          setThemeRgb({ r: 0, g: 255, b: 255 }, { persist: false, emit: true })
        }
      }
      toggleAnimations(enableAnimations.value)

      window.addEventListener('themeChanged', handleThemeChanged)
      window.addEventListener('appThemeChanged', handleThemeChanged)
      window.addEventListener('fontSizeChanged', handleFontSizeChanged)
      window.addEventListener('animationToggled', handleAnimationToggled)
      window.addEventListener('storage', handleThemeStorage)
      window.addEventListener('focus', handleWindowFocus)

      unsubscribeAuthState = subscribeAuthState((state) => {
        authState.value = state
        fetchThemeFromServer()
      })
    })

    onUnmounted(() => {
      window.removeEventListener('themeChanged', handleThemeChanged)
      window.removeEventListener('appThemeChanged', handleThemeChanged)
      window.removeEventListener('fontSizeChanged', handleFontSizeChanged)
      window.removeEventListener('animationToggled', handleAnimationToggled)
      window.removeEventListener('storage', handleThemeStorage)
      window.removeEventListener('focus', handleWindowFocus)
      if (unsubscribeAuthState) unsubscribeAuthState()
      if (intervalId !== null) {
        window.clearInterval(intervalId)
        intervalId = null
      }
    })
    
    // 返回需要在模板中使用的函数和状态
    return {
      playAudio,
      getHistory,
      saveHistory,
      getPagedData,
      debounce,
      throttle,
      updateConnectionStatus,
      // 直接从router获取路径
      currentPath: router.currentRoute.value.path,
      // 从localStorage获取在线状态
      appOnlineStatus: localStorage.getItem('app_mode') === 'online',
      isOnline,
      appMode,
      currentTheme,
      enableAnimations
    }
  }
}
</script>

<style>
:root {
  --primary-color: rgb(var(--theme-rgb));
  --primary-gradient: linear-gradient(45deg, var(--primary-color), var(--accent-color));
  --theme-color: var(--primary-color);
  --accent-color: #409eff;
  --theme-rgb: 0, 255, 255;
  --theme-on: #0a0a1a;
  --theme-transition: 300ms;
  --bg-primary: #12122b;
  --bg-secondary: #181836;
  --text-primary: #e0e0e0;
  --text-secondary: #b0b0b0;
  --border-color: #333;
}

/* 禁用动画类 */
.no-animations * {
  animation-duration: 0ms !important;
  transition-duration: 0ms !important;
}

/* 兼容旧的动画禁用类名 */
.animation-disabled * {
  animation-duration: 0ms !important;
  transition-duration: 0ms !important;
}

html.font-small {
  font-size: 14px;
}

html.font-medium {
  font-size: 16px;
}

html.font-large {
  font-size: 18px;
}

/* 全局样式重置 */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

/* 应用容器 */
.app-container {
  width: 100vw;
  min-height: 100vh;
  background-color: #12122b;
  color: #ffffff;
  position: relative;
  overflow-x: hidden;
  overflow-y: hidden;
  font-family: 'Inter', 'SF Pro Display', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* 背景装饰效果 */
.background-effects {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  z-index: 0;
}

/* 渐变气泡效果 */
.gradient-blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(60px);
  opacity: 0.15;
  animation: float 20s ease-in-out infinite;
}

.blob-1 {
  width: 60vh;
  height: 60vh;
  background: var(--primary-gradient);
  top: -20vh;
  left: -20vh;
  animation-delay: 0s;
}

.blob-2 {
  width: 40vh;
  height: 40vh;
  background: linear-gradient(45deg, #8a2be2, #4b0082);
  bottom: -10vh;
  right: -10vh;
  animation-delay: -5s;
}

.blob-3 {
  width: 30vh;
  height: 30vh;
  background: linear-gradient(45deg, var(--primary-color), #00bfff);
  top: 40%;
  right: 20%;
  animation-delay: -10s;
}

/* 网格覆盖层 */
.grid-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image: 
    linear-gradient(rgba(68, 174, 255, 0.1) 1px, transparent 1px),
    linear-gradient(90deg, rgba(68, 174, 255, 0.1) 1px, transparent 1px);
  background-size: 40px 40px;
  pointer-events: none;
}

/* 内容包装器 */
.content-wrapper {
  position: relative;
  z-index: 1;
  height: 100vh;
  height: 100dvh;
  overflow-y: auto;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
  scroll-behavior: smooth;
  scrollbar-gutter: stable;
  padding-bottom: calc(70px + env(safe-area-inset-bottom, 0px));
}

/* 科技风格的过渡动画 */
.tech-fade-enter-active,
.tech-fade-leave-active {
  transition: all 0.3s ease;
}

.tech-fade-enter-from {
  opacity: 0;
  transform: translateY(20px);
}

.tech-fade-leave-to {
  opacity: 0;
  transform: translateY(-20px);
}

/* 浮动动画 */
@keyframes float {
  0%, 100% {
    transform: translate(0, 0) scale(1);
  }
  50% {
    transform: translate(20px, 20px) scale(1.1);
  }
}

/* 加载动画 */
@keyframes pulse {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}

/* 文本发光效果 */
.text-glow {
  text-shadow: 0 0 10px var(--primary-color);
}

/* 边框发光效果 */
.border-glow {
  box-shadow: 0 0 10px var(--primary-color);
}

/* 响应式设计 */
@media (max-width: 768px) {
  .gradient-blob {
    filter: blur(40px);
    opacity: 0.1;
  }
  
  .blob-1 {
    width: 40vh;
    height: 40vh;
  }
  
  .blob-2 {
    width: 30vh;
    height: 30vh;
  }
  
  .blob-3 {
    width: 20vh;
    height: 20vh;
  }
  
  .grid-overlay {
    background-size: 30px 30px;
  }
}
</style>
