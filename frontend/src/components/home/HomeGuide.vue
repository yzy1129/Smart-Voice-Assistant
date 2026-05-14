<template>
  <section class="card guide" aria-label="快速开始引导">
    <div class="guide-head">
      <div class="guide-title">快速开始</div>
      <button class="icon-btn" type="button" @click="$emit('dismiss-guide')" aria-label="关闭引导">×</button>
    </div>
    <div class="guide-steps">
      <div v-for="step in guideSteps" :key="step.num" class="guide-step">
        <div class="step-num">{{ step.num }}</div>
        <div class="step-body">
          <div class="step-title">{{ step.title }}</div>
          <div class="step-desc">{{ step.desc }}</div>
        </div>
        <button class="btn btn-small" @click="$emit('open-module', step.path)">去{{ step.title.slice(2) }}</button>
      </div>
    </div>
  </section>
</template>

<script>
export default {
  name: 'HomeGuide',
  props: {
    guideSteps: {
      type: Array,
      required: true,
    },
  },
  emits: ['dismiss-guide', 'enter-chat', 'open-module'],
}
</script>

<style scoped>
.guide {
  padding: clamp(14px, 2.2vw, 20px);
}

.guide-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: clamp(12px, 2vw, 16px);
}

.guide-title {
  font-size: clamp(14px, 1.8vw, 16px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
}

.icon-btn {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.04);
  color: rgba(255, 255, 255, 0.5);
  font-size: 18px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.icon-btn:hover {
  background: rgba(255, 255, 255, 0.08);
  color: rgba(255, 255, 255, 0.8);
}

.guide-steps {
  display: flex;
  flex-direction: column;
  gap: clamp(10px, 1.6vw, 14px);
}

.guide-step {
  display: flex;
  align-items: center;
  gap: clamp(10px, 1.6vw, 14px);
  padding: clamp(10px, 1.6vw, 14px);
  background: rgba(56, 189, 248, 0.04);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.04);
  transition: all 0.2s;
}

.guide-step:hover {
  background: rgba(56, 189, 248, 0.08);
  border-color: rgba(56, 189, 248, 0.12);
}

.step-num {
  width: clamp(26px, 3.2vw, 30px);
  height: clamp(26px, 3.2vw, 30px);
  border-radius: 50%;
  background: linear-gradient(
    135deg,
    rgba(56, 189, 248, 0.25) 0%,
    rgba(56, 189, 248, 0.15) 100%
  );
  color: rgb(56, 189, 248);
  font-size: clamp(12px, 1.4vw, 14px);
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.step-body {
  flex: 1;
  min-width: 0;
}

.step-title {
  font-size: clamp(13px, 1.5vw, 14px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
  margin-bottom: 2px;
}

.step-desc {
  font-size: clamp(11px, 1.3vw, 13px);
  color: rgba(255, 255, 255, 0.5);
  line-height: 1.45;
}

.btn-small {
  padding: 6px clamp(10px, 1.6vw, 14px);
  border-radius: 8px;
  font-size: clamp(11px, 1.3vw, 13px);
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid rgba(56, 189, 248, 0.25);
  background: rgba(56, 189, 248, 0.1);
  color: rgb(56, 189, 248);
  flex-shrink: 0;
}

.btn-small:hover {
  background: rgba(56, 189, 248, 0.2);
  border-color: rgba(56, 189, 248, 0.4);
}

@media (max-width: 640px) {
  .guide-step {
    flex-wrap: wrap;
    gap: 10px;
  }

  .btn-small {
    width: 100%;
    margin-top: 4px;
  }
}
</style>
