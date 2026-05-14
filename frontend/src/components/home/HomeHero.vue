<template>
  <section class="card hero" aria-label="首页主引导">
    <div class="hero-left">
      <div class="hero-top">
        <div class="brand-row">
          <div
            class="brand"
            role="button"
            tabindex="0"
            aria-label="进入聊天"
            @click="$emit('enter-chat')"
            @keydown.enter.prevent="$emit('enter-chat')"
            @keydown.space.prevent="$emit('enter-chat')"
          >
            <div class="brand-name">智能语音助手</div>
          </div>
          <div class="status-badge" role="status">
            <span class="status-dot" :class="connectionDotClass" aria-hidden="true"></span>
            <span class="status-text">{{ headerConnectionText }}</span>
          </div>
        </div>
      </div>

      <h1 class="hero-title">让对话更自然，让知识始终可控</h1>
      <p class="hero-desc">
        在线模式连接云端智能，离线模式深度融合本地知识体系，为复杂任务提供稳定且可控的智能支持。
      </p>

      <div class="hero-actions">
        <button class="btn btn-primary" @click="$emit('enter-chat')">开始聊天</button>
        <button class="btn btn-secondary" @click="$emit('open-module', '/knowledge-base')">知识库管理</button>
        <button class="btn btn-ghost" @click="$emit('open-module', '/settings')">设置</button>
      </div>
    </div>

    <div class="hero-right" aria-hidden="true">
      <img
        v-if="heroImageVisible"
        class="hero-image"
        src="/home-hero.svg"
        alt=""
        loading="lazy"
        decoding="async"
        @error="$emit('handle-hero-image-error')"
      />
      <div v-else class="hero-fallback"></div>
    </div>
  </section>
</template>

<script>
export default {
  name: 'HomeHero',
  props: {
    connectionDotClass: {
      type: String,
      required: true,
    },
    headerConnectionText: {
      type: String,
      required: true,
    },
    modeOnline: {
      type: Boolean,
      required: true,
    },
    modeChanging: {
      type: Boolean,
      required: true,
    },
    modeLabelDetail: {
      type: String,
      required: true,
    },
    enableAnimationsValue: {
      type: Boolean,
      required: true,
    },
    heroImageVisible: {
      type: Boolean,
      default: true,
    },
    authDisplayName: {
      type: String,
      default: '',
    },
    authDisplaySub: {
      type: String,
      default: '',
    },
  },
  emits: ['enter-chat', 'open-module', 'handle-mode-toggle', 'handle-hero-image-error'],
}
</script>

<style scoped>
.hero {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: clamp(18px, 3vw, 32px);
  padding: clamp(20px, 3.2vw, 36px);
  background: linear-gradient(
    135deg,
    rgba(9, 12, 28, 0.94) 0%,
    rgba(9, 12, 28, 0.86) 100%
  );
  position: relative;
  overflow: hidden;
  min-height: clamp(200px, 28vw, 260px);
}

.hero::before {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  width: 400px;
  height: 100%;
  background: radial-gradient(
    280px 320px at 85% 15%,
    rgba(56, 189, 248, 0.06) 0%,
    transparent 70%
  );
  pointer-events: none;
}

.hero-left {
  display: flex;
  flex-direction: column;
  gap: clamp(10px, 1.8vw, 16px);
  position: relative;
  z-index: 1;
}

.hero-top {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.brand {
  cursor: pointer;
  padding: 6px 14px;
  border-radius: 8px;
  transition: background-color 0.2s;
}

.brand:hover {
  background: rgba(56, 189, 248, 0.1);
}

.brand:focus {
  outline: 2px solid rgba(56, 189, 248, 0.5);
  outline-offset: 2px;
}

.brand-name {
  font-size: clamp(14px, 2vw, 16px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
  letter-spacing: 0.02em;
}

.status-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px 4px 6px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 100px;
  font-size: 12px;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-dot.dot-online {
  background: #22c55e;
  box-shadow: 0 0 8px rgba(34, 197, 94, 0.5);
}

.status-dot.dot-offline {
  background: rgba(255, 255, 255, 0.36);
}

.status-dot.dot-warn {
  background: #f59e0b;
  box-shadow: 0 0 8px rgba(245, 158, 11, 0.5);
}

.status-text {
  color: rgba(255, 255, 255, 0.72);
  font-weight: 500;
}

.hero-title {
  font-size: clamp(20px, 3.6vw, 32px);
  font-weight: 700;
  color: rgba(255, 255, 255, 0.94);
  line-height: 1.25;
  letter-spacing: -0.01em;
  margin: 0;
}

.hero-desc {
  font-size: clamp(13px, 1.6vw, 15px);
  color: rgba(255, 255, 255, 0.6);
  line-height: 1.65;
  margin: 0;
  max-width: 560px;
}

.hero-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: clamp(6px, 1vw, 10px);
}

.btn {
  padding: clamp(8px, 1.2vw, 10px) clamp(16px, 2.2vw, 22px);
  border-radius: 10px;
  font-size: clamp(13px, 1.5vw, 14px);
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  border: none;
  outline: none;
}

.btn:focus {
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.4);
}

.btn-primary {
  background: linear-gradient(
    135deg,
    rgb(56, 189, 248) 0%,
    rgb(56, 180, 248) 100%
  );
  color: rgba(0, 0, 0, 0.88);
  box-shadow: 0 2px 8px rgba(56, 189, 248, 0.3);
}

.btn-primary:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(56, 189, 248, 0.4);
}

.btn-secondary {
  background: rgba(56, 189, 248, 0.12);
  color: rgb(56, 189, 248);
  border: 1px solid rgba(56, 189, 248, 0.3);
}

.btn-secondary:hover {
  background: rgba(56, 189, 248, 0.2);
}

.btn-ghost {
  background: rgba(255, 255, 255, 0.04);
  color: rgba(255, 255, 255, 0.8);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.btn-ghost:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.12);
}

.hero-right {
  position: relative;
  width: clamp(140px, 22vw, 200px);
  aspect-ratio: 1;
  flex-shrink: 0;
}

.hero-image {
  width: 100%;
  height: 100%;
  object-fit: contain;
  filter: drop-shadow(0 8px 32px rgba(0, 0, 0, 0.2));
}

.hero-fallback {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: radial-gradient(
    circle at 30% 30%,
    rgba(56, 189, 248, 0.15) 0%,
    rgba(56, 189, 248, 0.05) 50%,
    transparent 100%
  );
}

@media (max-width: 768px) {
  .hero {
    grid-template-columns: 1fr;
    gap: clamp(14px, 3vw, 20px);
    padding: clamp(16px, 4vw, 24px);
    text-align: center;
  }

  .brand-row {
    justify-content: center;
  }

  .hero-title {
    text-align: center;
  }

  .hero-desc {
    text-align: center;
    margin: 0 auto;
  }

  .hero-actions {
    justify-content: center;
  }

  .hero-right {
    display: none;
  }
}
</style>
