<template>
  <section class="card status" aria-label="系统状态">
    <div class="status-left">
      <div class="status-header">
        <div class="status-icon">
          <div class="status-dot" :class="connectionDotClass"></div>
        </div>
        <div class="status-info">
          <div class="status-main">{{ statusMainText }}</div>
          <div class="status-sub">{{ statusSubText }}</div>
        </div>
      </div>
    </div>
    <div class="status-right">
      <div class="status-toggle">
        <button
          type="button"
          class="toggle-btn"
          :class="{ active: modeOnline }"
          :disabled="modeChanging"
          @click="handleModeToggle(!modeOnline)"
        >
          <span class="toggle-track">
            <span class="toggle-thumb"></span>
          </span>
          <span class="toggle-label">{{ modeLabelDetail }}</span>
        </button>
      </div>
      <div class="status-user" v-if="authDisplayName">
        <div class="user-avatar">
          <span class="avatar-placeholder">{{ userInitials }}</span>
        </div>
        <div class="user-info">
          <div class="user-name">{{ authDisplayName }}</div>
          <div class="user-sub" v-if="authDisplaySub">{{ authDisplaySub }}</div>
        </div>
      </div>
    </div>
  </section>
</template>

<script>
import { computed, ref } from 'vue'

export default {
  name: 'HomeStatus',
  props: {
    connectionDotClass: {
      type: String,
      default: 'dot-offline'
    },
    statusMainText: {
      type: String,
      default: ''
    },
    statusSubText: {
      type: String,
      default: ''
    },
    modeOnline: {
      type: Boolean,
      default: false
    },
    modeChanging: {
      type: Boolean,
      default: false
    },
    modeLabelDetail: {
      type: String,
      default: ''
    },
    enableAnimationsValue: {
      type: Boolean,
      default: true
    },
    authDisplayName: {
      type: String,
      default: ''
    },
    authDisplaySub: {
      type: String,
      default: ''
    }
  },
  emits: ['handle-mode-toggle', 'open-module'],
  setup(props, { emit }) {
    const userInitials = computed(() => {
      const name = props.authDisplayName || ''
      if (!name) return ''
      return name.charAt(0).toUpperCase()
    })

    const handleModeToggle = (value) => {
      emit('handle-mode-toggle', value)
    }

    const openModule = (path) => {
      emit('open-module', path)
    }

    return {
      userInitials,
      handleModeToggle,
      openModule
    }
  }
}
</script>

<style scoped>
.status {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: clamp(12px, 2vw, 18px) clamp(14px, 2.4vw, 22px);
  flex-wrap: wrap;
  gap: clamp(10px, 1.8vw, 16px);
}

.status-left {
  display: flex;
  align-items: center;
  gap: clamp(10px, 1.8vw, 16px);
}

.status-header {
  display: flex;
  align-items: center;
  gap: clamp(10px, 1.8vw, 16px);
}

.status-icon {
  width: clamp(28px, 4.5vw, 38px);
  height: clamp(28px, 4.5vw, 38px);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.06);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08);
}

.status-dot {
  width: clamp(8px, 1.3vw, 11px);
  height: clamp(8px, 1.3vw, 11px);
  border-radius: 50%;
  background: #ef4444;
  box-shadow: 0 0 10px rgba(239, 68, 68, 0.5);
  transition: all 0.3s ease;
}

.status-dot.dot-online {
  background: #22c55e;
  box-shadow: 0 0 10px rgba(34, 197, 94, 0.5);
}

.status-dot.dot-offline {
  background: #f97316;
  box-shadow: 0 0 10px rgba(249, 115, 22, 0.5);
}

.status-dot.dot-warn {
  background: #eab308;
  box-shadow: 0 0 10px rgba(234, 179, 8, 0.5);
}

.status-info {
  display: flex;
  flex-direction: column;
  gap: clamp(2px, 0.4vw, 4px);
}

.status-main {
  font-size: clamp(14px, 2.2vw, 17px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
  letter-spacing: 0.02em;
}

.status-sub {
  font-size: clamp(11px, 1.7vw, 13px);
  color: rgba(255, 255, 255, 0.52);
  font-weight: 400;
}

.status-right {
  display: flex;
  align-items: center;
  gap: clamp(14px, 2.2vw, 22px);
}

.status-toggle {
  position: relative;
}

.toggle-btn {
  display: flex;
  align-items: center;
  gap: clamp(8px, 1.3vw, 11px);
  padding: clamp(5px, 0.8vw, 7px) clamp(10px, 1.6vw, 14px);
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 22px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.toggle-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.07);
  border-color: rgba(255, 255, 255, 0.12);
}

.toggle-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.toggle-track {
  width: clamp(28px, 4.5vw, 36px);
  height: clamp(15px, 2.4vw, 19px);
  background: rgba(255, 255, 255, 0.16);
  border-radius: 20px;
  position: relative;
  transition: background 0.3s ease;
}

.toggle-btn.active .toggle-track {
  background: rgba(34, 197, 94, 0.4);
}

.toggle-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: clamp(11px, 1.8vw, 15px);
  height: clamp(11px, 1.8vw, 15px);
  background: white;
  border-radius: 50%;
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
}

.toggle-btn.active .toggle-thumb {
  transform: translateX(calc(clamp(28px, 4.5vw, 36px) - clamp(13px, 2.1vw, 17px)));
}

.toggle-label {
  font-size: clamp(11px, 1.8vw, 13px);
  color: rgba(255, 255, 255, 0.72);
  font-weight: 400;
}

.status-user {
  display: flex;
  align-items: center;
  gap: clamp(8px, 1.3vw, 12px);
  padding: clamp(4px, 0.7vw, 6px) clamp(10px, 1.6vw, 14px);
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 26px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.status-user:hover {
  background: rgba(255, 255, 255, 0.07);
  border-color: rgba(255, 255, 255, 0.12);
}

.user-avatar {
  width: clamp(26px, 4.2vw, 34px);
  height: clamp(26px, 4.2vw, 34px);
  border-radius: 50%;
  background: rgba(56, 189, 248, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-placeholder {
  font-size: clamp(11px, 1.8vw, 14px);
  font-weight: 600;
  color: rgb(56, 189, 248);
}

.user-info {
  display: flex;
  flex-direction: column;
  gap: clamp(1px, 0.2vw, 2px);
}

.user-name {
  font-size: clamp(12px, 1.9vw, 14px);
  font-weight: 500;
  color: rgba(255, 255, 255, 0.92);
}

.user-sub {
  font-size: clamp(10px, 1.6vw, 12px);
  color: rgba(255, 255, 255, 0.48);
}

@media (max-width: 768px) {
  .status {
    flex-direction: column;
    align-items: flex-start;
  }

  .status-right {
    width: 100%;
    justify-content: space-between;
  }
}
</style>
