<template>
  <nav class="tech-bottom-nav">
    <div 
      v-for="(item, index) in navigationItems" 
      :key="item.name" 
      @click="navigate(item.path)"
      :class="['tech-nav-item', { active: currentPath === item.path }]"
    >
      <div class="nav-icon-container">
        <el-icon class="tech-nav-icon"><component :is="item.icon" /></el-icon>
        <div v-if="currentPath === item.path" class="active-glow"></div>
      </div>
      <span class="tech-nav-text">{{ item.label }}</span>
    </div>
  </nav>
</template>

<script>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { bottomNavigationItems } from './bottomNavigationItems.js'

export default {
  name: 'BottomNavigation',
  setup() {
    const route = useRoute()
    const router = useRouter()
    const currentPath = ref(route.path)

    // 监听路由变化
    watch(() => route.path, (newPath) => {
      currentPath.value = newPath
    })
    
    const clampByte = (value) => {
      const n = Number(value)
      if (!Number.isFinite(n)) return 0
      return Math.max(0, Math.min(255, Math.round(n)))
    }

    const parseHexToRgb = (value) => {
      if (typeof value !== 'string') return null
      const raw = value.trim()
      const match = /^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.exec(raw)
      if (!match) return null
      let hex = match[1]
      if (hex.length === 3) hex = hex.split('').map((c) => c + c).join('')
      const r = clampByte(parseInt(hex.slice(0, 2), 16))
      const g = clampByte(parseInt(hex.slice(2, 4), 16))
      const b = clampByte(parseInt(hex.slice(4, 6), 16))
      return { r, g, b }
    }

    const normalizeThemeDetail = (detail) => {
      if (detail && typeof detail === 'object') {
        const r = clampByte(detail.r)
        const g = clampByte(detail.g)
        const b = clampByte(detail.b)
        return { css: `rgb(${r}, ${g}, ${b})`, rgb: `${r}, ${g}, ${b}` }
      }
      if (typeof detail === 'string') {
        const raw = detail.trim()
        const rgbMatch = /^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i.exec(raw)
        if (rgbMatch) {
          const r = clampByte(rgbMatch[1])
          const g = clampByte(rgbMatch[2])
          const b = clampByte(rgbMatch[3])
          return { css: `rgb(${r}, ${g}, ${b})`, rgb: `${r}, ${g}, ${b}` }
        }
        const hexRgb = parseHexToRgb(raw)
        if (hexRgb) return { css: `rgb(${hexRgb.r}, ${hexRgb.g}, ${hexRgb.b})`, rgb: `${hexRgb.r}, ${hexRgb.g}, ${hexRgb.b}` }
        return { css: raw, rgb: null }
      }
      return { css: null, rgb: null }
    }

    const handleThemeChangeLocal = (event) => {
      const { css, rgb } = normalizeThemeDetail(event?.detail)
      if (!css) return
      document.documentElement.style.setProperty('--primary-color', css)
      document.documentElement.style.setProperty('--theme-color', css)
      if (rgb) document.documentElement.style.setProperty('--theme-rgb', rgb)
    }
    
    // 组件挂载时监听主题颜色变化
    onMounted(() => {
      window.addEventListener('themeChanged', handleThemeChangeLocal)
      
      // 监听App.vue中的主题颜色变化事件
      window.addEventListener('appThemeChanged', handleThemeChangeLocal)
    })
    
    // 组件卸载时移除事件监听器
    onUnmounted(() => {
      window.removeEventListener('themeChanged', handleThemeChangeLocal)
      window.removeEventListener('appThemeChanged', handleThemeChangeLocal)
    })
    
    // 导航项配置
    const navigationItems = bottomNavigationItems
    
    // 导航到指定路径
    const navigate = (path) => {
      if (path !== currentPath.value) {
        router.push(path)
      }
    }
    
    return {
      currentPath,
      navigationItems,
      navigate
    }
  }
}
</script>

<style scoped>
/* 科技风格底部导航栏 */
.tech-bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 70px;
  background: rgba(10, 10, 26, 0.85);
  backdrop-filter: blur(15px);
  display: flex;
  justify-content: space-around;
  align-items: center;
  z-index: 100;
  border-top: 1px solid rgba(68, 174, 255, 0.2);
  box-shadow: 0 -5px 30px rgba(0, 0, 0, 0.3);
  padding-bottom: env(safe-area-inset-bottom, 0);
}

/* 导航项 */
.tech-nav-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 8px 15px;
  cursor: pointer;
  transition: all var(--theme-transition, 300ms) ease;
  position: relative;
  flex: 1;
}

.tech-nav-item:hover {
  transform: translateY(-3px);
}

/* 图标容器 */
.nav-icon-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
}

/* 导航图标 */
.tech-nav-icon {
  font-size: 24px;
  color: rgba(255, 255, 255, 0.6);
  transition: all var(--theme-transition, 300ms) ease;
  position: relative;
  z-index: 2;
}

.tech-nav-item.active .tech-nav-icon {
  color: var(--primary-color);
  text-shadow: 0 0 15px rgba(var(--theme-rgb), 0.6);
}

/* 活动状态发光效果 */
.active-glow {
  position: absolute;
  width: 40px;
  height: 40px;
  background: radial-gradient(circle, rgba(var(--theme-rgb), 0.3) 0%, rgba(var(--theme-rgb), 0) 70%);
  border-radius: 50%;
  animation: glowPulse 2s infinite;
  z-index: 1;
}

/* 导航文本 */
.tech-nav-text {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.6);
  transition: all var(--theme-transition, 300ms) ease;
  letter-spacing: 0.5px;
}

.tech-nav-item.active .tech-nav-text {
  color: var(--primary-color);
  font-weight: 500;
}

/* 动画效果 */
@keyframes glowPulse {
  0%, 100% {
    transform: scale(1);
    opacity: 0.7;
  }
  50% {
    transform: scale(1.1);
    opacity: 1;
  }
}

/* 响应式设计 */
@media (max-width: 768px) {
  .tech-bottom-nav {
    height: 65px;
  }
  
  .tech-nav-icon {
    font-size: 22px;
  }
  
  .tech-nav-text {
    font-size: 10px;
  }
  
  .active-glow {
    width: 36px;
    height: 36px;
  }
}

@media (max-width: 375px) {
  .tech-nav-item {
    padding: 8px 10px;
  }
}

/* 为主要内容区域添加底部padding，避免被导航栏遮挡 */
:deep(.page-content) {
  padding-bottom: 80px;
}
</style>
