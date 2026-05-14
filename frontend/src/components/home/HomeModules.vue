<template>
  <section class="card modules" aria-label="功能模块">
    <div class="modules-header">
      <div class="modules-title">功能模块</div>
    </div>
    <div class="modules-grid">
      <div
        v-for="(item, index) in moduleItems"
        :key="item.path"
        class="module-item"
        role="button"
        tabindex="0"
        :aria-label="`进入${item.label}`"
        @click="handleModuleClick(item.path)"
        @keydown.enter.prevent="handleModuleClick(item.path)"
        @keydown.space.prevent="handleModuleClick(item.path)"
        @mouseenter="handleModuleHover(index)"
        @mouseleave="handleModuleLeave(index)"
      >
        <div class="module-icon">
          <img
            v-if="item.iconSrc && item.iconSrc !== 'default'"
            :src="item.iconSrc"
            :alt="item.label"
            class="module-icon-img"
            @error="handleIconError(index)"
          />
          <span v-else class="module-icon-placeholder">{{ item.label.charAt(0) }}</span>
        </div>
        <div class="module-content">
          <div class="module-label">{{ item.label }}</div>
          <div class="module-desc">{{ item.desc }}</div>
        </div>
        <div class="module-arrow">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M9 18l6-6-6-6" />
          </svg>
        </div>
      </div>
    </div>
  </section>
</template>

<script>
import { ref } from 'vue'

export default {
  name: 'HomeModules',
  props: {
    moduleItems: {
      type: Array,
      default: () => []
    }
  },
  emits: ['open-module'],
  setup(props, { emit }) {
    const iconErrors = ref({})

    const handleModuleClick = (path) => {
      if (path) {
        emit('open-module', path)
      }
    }

    const handleModuleHover = (index) => {
      const items = document.querySelectorAll('.module-item')
      if (items[index]) {
        items[index].classList.add('hovered')
      }
    }

    const handleModuleLeave = (index) => {
      const items = document.querySelectorAll('.module-item')
      if (items[index]) {
        items[index].classList.remove('hovered')
      }
    }

    const handleIconError = (index) => {
      iconErrors.value[index] = true
    }

    return {
      handleModuleClick,
      handleModuleHover,
      handleModuleLeave,
      handleIconError
    }
  }
}
</script>

<style scoped>
.modules {
  padding: clamp(14px, 2.2vw, 22px);
}

.modules-header {
  margin-bottom: clamp(10px, 1.6vw, 16px);
}

.modules-title {
  font-size: clamp(13px, 2vw, 15px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.64);
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.modules-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(clamp(140px, 28vw, 280px), 1fr));
  gap: clamp(8px, 1.3vw, 12px);
}

.module-item {
  display: flex;
  align-items: center;
  gap: clamp(10px, 1.6vw, 14px);
  padding: clamp(10px, 1.6vw, 14px);
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  outline: none;
}

.module-item:hover,
.module-item.hovered {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(255, 255, 255, 0.1);
  transform: translateY(-1px);
}

.module-item:focus-visible {
  border-color: rgba(56, 189, 248, 0.5);
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.2);
}

.module-icon {
  width: clamp(36px, 5.8vw, 48px);
  height: clamp(36px, 5.8vw, 48px);
  border-radius: 12px;
  background: rgba(56, 189, 248, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: hidden;
}

.module-icon-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.module-icon-placeholder {
  font-size: clamp(14px, 2.2vw, 18px);
  font-weight: 600;
  color: rgb(56, 189, 248);
}

.module-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: clamp(2px, 0.4vw, 4px);
}

.module-label {
  font-size: clamp(13px, 2.1vw, 16px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.module-desc {
  font-size: clamp(11px, 1.7vw, 13px);
  color: rgba(255, 255, 255, 0.48);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.module-arrow {
  width: clamp(20px, 3.2vw, 28px);
  height: clamp(20px, 3.2vw, 28px);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.04);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  opacity: 0;
  transform: translateX(-4px);
  transition: all 0.25s ease;
  color: rgba(255, 255, 255, 0.4);
}

.module-item:hover .module-arrow,
.module-item.hovered .module-arrow {
  opacity: 1;
  transform: translateX(0);
}

@media (max-width: 480px) {
  .modules-grid {
    grid-template-columns: 1fr;
  }

  .module-item {
    padding: 12px;
  }
}
</style>
