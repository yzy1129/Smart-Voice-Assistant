<template>
  <div
    class="home-page"
    :class="pageClasses"
    @touchstart="handleTouchStart"
    @touchend="handleTouchEnd"
  >
    <div class="home-background" aria-hidden="true">
      <div class="bg-gradient"></div>
      <div class="bg-grid"></div>
      <canvas
        ref="particleCanvas"
        class="particle-canvas"
        :class="{ 'particles-active': particlesActive }"
      ></canvas>
    </div>

    <div class="home-container">
      <HomeHero
        :connection-dot-class="connectionDotClass"
        :header-connection-text="headerConnectionText"
        :mode-online="modeOnline"
        :mode-changing="modeChanging"
        :mode-label-detail="modeLabelDetail"
        :enable-animations-value="enableAnimationsValue"
        :hero-image-visible="heroImageVisible"
        :auth-display-name="authDisplayName"
        :auth-display-sub="authDisplaySub"
        @enter-chat="enterChat"
        @open-module="openModule"
        @handle-mode-toggle="handleModeToggle"
        @handle-hero-image-error="handleHeroImageError"
      />

      <HomeGuide
        v-if="!guideDismissed"
        :guide-steps="guideSteps"
        @dismiss-guide="dismissGuide"
        @enter-chat="enterChat"
        @open-module="openModule"
      />

      <HomeStatus
        :connection-dot-class="connectionDotClass"
        :status-main-text="statusMainText"
        :status-sub-text="statusSubText"
        :mode-online="modeOnline"
        :mode-changing="modeChanging"
        :mode-label-detail="modeLabelDetail"
        :enable-animations-value="enableAnimationsValue"
        :auth-display-name="authDisplayName"
        :auth-display-sub="authDisplaySub"
        @handle-mode-toggle="handleModeToggle"
        @open-module="openModule"
      />

      <HomeModules :module-items="moduleItems" @open-module="openModule" />
    </div>
  </div>
</template>

<script>
import { computed, inject, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { bottomNavigationItems } from '../components/bottomNavigationItems.js'
import { checkBackendConnection, getAppMode, setAppMode, subscribeAuthState } from '../utils/api.js'
import HomeHero from '../components/home/HomeHero.vue'
import HomeGuide from '../components/home/HomeGuide.vue'
import HomeStatus from '../components/home/HomeStatus.vue'
import HomeModules from '../components/home/HomeModules.vue'

export default {
  name: 'Introduction',
  components: {
    HomeHero,
    HomeGuide,
    HomeStatus,
    HomeModules,
  },
  setup() {
    const router = useRouter()
    const injectedIsOnline = inject('isOnline', ref(false))
    const injectedAppMode = inject('appMode', ref(getAppMode()))
    const injectedEnableAnimations = inject('enableAnimations', ref(true))

    const modeOnline = ref(getAppMode() === 'online')
    const modeChanging = ref(false)
    const shouldReduceMotion = ref(false)
    const guideDismissed = ref(false)
    const heroImageVisible = ref(true)
    const particleCanvas = ref(null)
    const particlesActive = ref(false)
    const helpOpen = ref(false)
    const activeSection = ref('overview')
    const touchStartX = ref(0)
    const touchStartY = ref(0)
    const authState = ref({ token: '', user: null })

    const motionEnabled = computed(() => !!(injectedEnableAnimations.value && !shouldReduceMotion.value))
    const enableAnimationsValue = computed(() => !!injectedEnableAnimations.value)
    const pageClasses = computed(() => ({
      'motion-off': !motionEnabled.value,
    }))

    const guideSteps = [
      { num: 1, title: '进入聊天', desc: '直接提问或用语音发起任务，系统自动整理上下文。', path: '/chat' },
      { num: 2, title: '整理知识', desc: '导入/管理本地知识，确保离线也能精准检索与总结。', path: '/knowledge-base' },
      { num: 3, title: '配置模式', desc: '根据环境切换在线/离线，调整主题与动效偏好。', path: '/settings' },
    ]

    const backendOnline = computed(() => !!(injectedIsOnline && injectedIsOnline.value))

    const headerConnectionText = computed(() => {
      if (!modeOnline.value) return '离线模式'
      return backendOnline.value ? '云端已连接' : '连接不可用'
    })

    const connectionDotClass = computed(() => {
      if (!modeOnline.value) return 'dot-offline'
      return backendOnline.value ? 'dot-online' : 'dot-warn'
    })

    const statusMainText = computed(() => {
      if (!modeOnline.value) return '离线就绪'
      return backendOnline.value ? '在线可用' : '在线不可用'
    })

    const statusSubText = computed(() => {
      if (!modeOnline.value) return '本地知识引擎运行中'
      return '实时语音识别与智能推理服务可用'
    })

    const modeLabelDetail = computed(() => {
      return modeOnline.value ? '在线 · 云端智能运行中' : '离线 · 本地知识引擎运行中'
    })

    const authDisplayName = computed(() => {
      const user = authState.value && authState.value.user ? authState.value.user : null
      if (!user) return ''
      return user.nickname || user.name || user.username || user.email || user.id || ''
    })

    const authDisplaySub = computed(() => {
      const user = authState.value && authState.value.user ? authState.value.user : null
      if (!user) return ''
      return user.email || user.role || ''
    })

    const moduleItems = computed(() => {
      const descByPath = {
        '/chat': '开始对话与任务协作',
        '/knowledge-base': '本地/云端知识管理',
        '/reminders': '主动提醒与跟进',
        '/bot-manager': '机器人配置与能力',
        '/user-center': '个人信息与偏好',
        '/settings': '主题、模式与系统设置',
      }
      return bottomNavigationItems
        .filter((item) => item && item.path && item.path !== '/')
        .map((item) => ({
          ...item,
          desc: descByPath[item.path] || '进入模块',
        }))
    })

    const enterChat = () => router.push('/chat')
    const openModule = (path) => path && router.push(path)

    const handleTouchStart = (event) => {
      const touches = event?.touches?.[0]
      if (touches) {
        touchStartX.value = touches.clientX
        touchStartY.value = touches.clientY
      }
    }

    const handleTouchEnd = (event) => {
      const touches = event?.changedTouches?.[0]
      if (!touches) return
      const dx = touches.clientX - touchStartX.value
      const dy = touches.clientY - touchStartY.value
      if (Math.abs(dx) < 60 || Math.abs(dx) < Math.abs(dy)) return
      activeSection.value = dx < 0 ? 'shortcuts' : 'overview'
    }

    const handleKeyDown = (event) => {
      if (event?.key === 'F1') {
        event.preventDefault?.()
        helpOpen.value = true
      }
    }

    const syncModeFromStorage = () => {
      const mode = getAppMode()
      modeOnline.value = mode === 'online'
      if (injectedAppMode && injectedAppMode.value !== mode) {
        injectedAppMode.value = mode
      }
    }

    const handleModeToggle = async (nextValue) => {
      if (modeChanging.value) return
      modeChanging.value = true

      const targetMode = nextValue ? 'online' : 'offline'
      setAppMode(targetMode)
      if (injectedAppMode) injectedAppMode.value = targetMode

      window.dispatchEvent(new CustomEvent('settingsUpdated', { detail: { mode: targetMode } }))

      if (targetMode === 'online') {
        const ok = await checkBackendConnection()
        if (!ok) {
          setAppMode('offline')
          if (injectedAppMode) injectedAppMode.value = 'offline'
          modeOnline.value = false
          ElMessage.warning('后端不可用，已保持离线模式')
        } else {
          modeOnline.value = true
          ElMessage.success('已切换到在线模式')
        }
      } else {
        modeOnline.value = false
        ElMessage.success('已切换到离线模式')
      }

      modeChanging.value = false
    }

    const setupMotionPreference = () => {
      if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return () => {}
      const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
      const apply = () => { shouldReduceMotion.value = !!mq.matches }
      apply()
      if (typeof mq.addEventListener === 'function') {
        mq.addEventListener('change', apply)
        return () => mq.removeEventListener('change', apply)
      }
      return () => {}
    }

    const dismissGuide = () => {
      guideDismissed.value = true
      try { localStorage.setItem('home_guide_dismissed', '1') } catch {}
    }

    const handleHeroImageError = () => { heroImageVisible.value = false }

    const readGuideState = () => {
      try { guideDismissed.value = localStorage.getItem('home_guide_dismissed') === '1' } catch {}
    }

    let cleanupMotion = () => {}
    let cleanupAuth = () => {}

    let particleSystem = null

    class ParticleSystem {
      constructor(canvas) {
        this.canvas = canvas
        this.ctx = canvas?.getContext('2d')
        this.dpr = Math.min(2, window.devicePixelRatio || 1)
        this.width = 0
        this.height = 0
        this.particles = []
        this.count = 36
        this.rafId = 0
        this.isRunning = false
        this.isPaused = false
        this.lastTime = 0
        this.theme = '#38bdf8'
        this.init()
      }

      init() {
        if (!this.canvas || !this.ctx) return
        this.resize()
        this.createParticles()
        this.start()
      }

      resize() {
        const rect = this.canvas.getBoundingClientRect()
        this.width = Math.max(1, Math.floor(rect.width))
        this.height = Math.max(1, Math.floor(rect.height))
        this.canvas.width = Math.floor(this.width * this.dpr)
        this.canvas.height = Math.floor(this.height * this.dpr)
        this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0)
      }

      createParticles() {
        this.particles = []
        for (let i = 0; i < this.count; i++) {
          this.particles.push({
            x: Math.random() * this.width,
            y: Math.random() * this.height,
            vx: (Math.random() - 0.5) * 0.18,
            vy: (Math.random() - 0.5) * 0.18,
            r: 1 + Math.random() * 1.6,
            a: 0.06 + Math.random() * 0.08,
          })
        }
      }

      update() {
        for (const p of this.particles) {
          p.x += p.vx * 16
          p.y += p.vy * 16
          if (p.x < -20) p.x = this.width + 20
          if (p.x > this.width + 20) p.x = -20
          if (p.y < -20) p.y = this.height + 20
          if (p.y > this.height + 20) p.y = -20
        }
      }

      draw() {
        if (!this.ctx) return
        this.ctx.clearRect(0, 0, this.width, this.height)
        this.ctx.globalCompositeOperation = 'lighter'

        for (const p of this.particles) {
          this.ctx.fillStyle = `rgba(255,255,255,${p.a})`
          this.ctx.beginPath()
          this.ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
          this.ctx.fill()
        }

        const maxDist = 160
        for (let i = 0; i < this.particles.length; i++) {
          for (let j = i + 1; j < this.particles.length; j++) {
            const a = this.particles[i]
            const b = this.particles[j]
            const dx = a.x - b.x
            const dy = a.y - b.y
            const dist2 = dx * dx + dy * dy
            if (dist2 > maxDist * maxDist) continue
            const dist = Math.sqrt(dist2) || 1
            const t = 1 - dist / maxDist
            this.ctx.strokeStyle = `rgba(56, 189, 248, ${0.02 + t * 0.04})`
            this.ctx.lineWidth = 1
            this.ctx.beginPath()
            this.ctx.moveTo(a.x, a.y)
            this.ctx.lineTo(b.x, b.y)
            this.ctx.stroke()
          }
        }
      }

      tick(timestamp) {
        if (this.isPaused || !this.isRunning) return
        const dt = Math.min(32, timestamp - this.lastTime)
        if (dt > 0) {
          this.lastTime = timestamp
          this.update()
          this.draw()
        }
        this.rafId = requestAnimationFrame((t) => this.tick(t))
      }

      start() {
        if (this.isRunning) return
        this.isRunning = true
        this.isPaused = false
        this.lastTime = performance.now()
        this.rafId = requestAnimationFrame((t) => this.tick(t))
      }

      pause() {
        this.isPaused = true
      }

      resume() {
        if (!this.isRunning) {
          this.start()
        } else {
          this.isPaused = false
          this.lastTime = performance.now()
        }
      }

      stop() {
        this.isRunning = false
        this.isPaused = true
        if (this.rafId) {
          cancelAnimationFrame(this.rafId)
          this.rafId = 0
        }
      }

      destroy() {
        this.stop()
        this.particles = []
      }

      handleResize() {
        this.resize()
        this.createParticles()
      }
    }

    const initParticleSystem = () => {
      if (!particleCanvas.value) return
      particleSystem = new ParticleSystem(particleCanvas.value)
      if (motionEnabled.value) {
        particlesActive.value = true
      }
    }

    const handleVisibilityChange = () => {
      if (!particleSystem) return
      if (document.visibilityState === 'hidden') {
        particleSystem.pause()
      } else {
        particleSystem.resume()
      }
    }

    const handleWindowResize = () => {
      if (particleSystem) {
        particleSystem.handleResize()
      }
    }

    const handlePageShow = () => {
      if (motionEnabled.value && particleSystem) {
        particlesActive.value = true
        particleSystem.resume()
      }
    }

    watch(motionEnabled, (enabled) => {
      if (!particleSystem) return
      if (enabled) {
        particlesActive.value = true
        particleSystem.resume()
      } else {
        particlesActive.value = false
        particleSystem.pause()
      }
    })

    onMounted(() => {
      readGuideState()
      syncModeFromStorage()

      cleanupMotion = setupMotionPreference()
      cleanupAuth = subscribeAuthState((next) => {
        authState.value = next || { token: '', user: null }
      })

      window.addEventListener('settingsUpdated', syncModeFromStorage)
      window.addEventListener('storage', syncModeFromStorage)
      window.addEventListener('keydown', handleKeyDown)
      document.addEventListener('visibilitychange', handleVisibilityChange)
      window.addEventListener('resize', handleWindowResize)
      window.addEventListener('pageshow', handlePageShow)

      initParticleSystem()
    })

    onUnmounted(() => {
      cleanupMotion()
      cleanupAuth()

      if (particleSystem) {
        particleSystem.destroy()
        particleSystem = null
      }

      window.removeEventListener('settingsUpdated', syncModeFromStorage)
      window.removeEventListener('storage', syncModeFromStorage)
      window.removeEventListener('keydown', handleKeyDown)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      window.removeEventListener('resize', handleWindowResize)
      window.removeEventListener('pageshow', handlePageShow)
    })

    return {
      modeOnline,
      modeChanging,
      connectionDotClass,
      headerConnectionText,
      statusMainText,
      statusSubText,
      modeLabelDetail,
      enableAnimationsValue,
      guideDismissed,
      guideSteps,
      heroImageVisible,
      authDisplayName,
      authDisplaySub,
      moduleItems,
      particlesActive,
      particleCanvas,
      pageClasses,
      enterChat,
      openModule,
      handleTouchStart,
      handleTouchEnd,
      handleModeToggle,
      dismissGuide,
      handleHeroImageError,
      helpOpen,
      activeSection,
    }
  }
}
</script>

<style scoped>
.home-page {
  --theme-rgb: 56, 189, 248;
  --primary-color: rgb(56, 189, 248);
  --accent-color: #22c55e;
  --card-bg: rgba(9, 12, 28, 0.9);
  --card-border: rgba(255, 255, 255, 0.08);
  --text-0: rgba(255, 255, 255, 0.92);
  --text-1: rgba(255, 255, 255, 0.72);
  --radius: 18px;
  --t: var(--theme-transition, 300ms) ease;
  background-color: #12122b;
  position: relative;
  min-height: calc(100vh - 70px);
  padding: clamp(18px, 3vw, 28px);
  color: var(--text-0);
  overflow: visible;
}

.home-background {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
}

.bg-gradient {
  position: absolute;
  inset: 0;
  background: radial-gradient(800px 520px at 55% -10%, rgba(56, 189, 248, 0.35), transparent 60%);
  opacity: 0.85;
  will-change: opacity;
}

.bg-grid {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 220px;
  background-image:
    linear-gradient(to right, rgba(15, 23, 42, 0.9), rgba(15, 23, 42, 0.9)),
    linear-gradient(to right, rgba(30, 64, 175, 0.22) 1px, transparent 1px),
    linear-gradient(to top, rgba(30, 64, 175, 0.24) 1px, transparent 1px);
  background-size: 100% 100%, 40px 40px, 40px 40px;
  opacity: 0.32;
}

.particle-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  transition: opacity 0.5s ease;
  will-change: opacity;
}

.particle-canvas.particles-active {
  opacity: 0.22;
}

.home-page.motion-off * {
  transition: none !important;
  animation: none !important;
}

.home-page.motion-off .particle-canvas {
  transition: none !important;
}

.home-container {
  position: relative;
  height: 100%;
  max-width: 1120px;
  margin: 0 auto;
  display: grid;
  grid-auto-rows: min-content;
  gap: clamp(14px, 2.2vw, 22px);
  overflow: hidden;
  z-index: 1;
}

.card {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: var(--radius);
  backdrop-filter: blur(14px);
  box-shadow: 0 20px 44px rgba(0, 0, 0, 0.24);
  will-change: transform, opacity;
}

@media (max-width: 768px) {
  .home-page {
    padding: 12px;
  }

  .bg-grid {
    background-size: 100% 100%, 30px 30px, 30px 30px;
  }
}
</style>
