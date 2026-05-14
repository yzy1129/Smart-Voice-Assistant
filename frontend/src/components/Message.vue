<template>
  <div 
    class="message-wrapper"
    :class="{
      'user-message': isUser,
      'assistant-message': !isUser
    }"
  >
    <div class="avatar-container">
      <div 
        class="message-avatar"
        :class="{
          'user-avatar': isUser,
          'bot-avatar': !isUser,
          'local-mode': fromLocal
        }"
      >
        <img v-if="isUser" src="/dog-avatar.svg" alt="小狗头像" class="avatar-image">
        <div v-else class="cyber-icon-container">
          <div class="cyber-circle"></div>
          <el-icon><Cpu /></el-icon>
        </div>
      </div>
      <div v-if="fromLocal" class="mode-indicator">
        <span class="mode-dot local"></span>
        <span class="mode-text">离线</span>
      </div>
    </div>
    
    <div 
      class="message"
      :class="{
        'message-user': isUser,
        'message-assistant': !isUser,
        'message-local': fromLocal,
        'message-error': error
      }"
    >
      <!-- 消息来源 -->
      <div v-if="source" class="message-source">{{ source }}</div>
      
      <!-- 文本内容 -->
      <div v-if="type === 'text'" class="message-content cyber-text">
        {{ content }}
      </div>
      
      <!-- 语音内容 -->
      <div v-else-if="type === 'voice'" class="voice-content">
        <audio-player 
        :src="content"
        :filename="filename || `voice_${timestamp}`"
        :isLocal="fromLocal"
      />
        <span v-if="transcript" class="voice-transcript cyber-text">{{ transcript }}</span>
      </div>
      
      <!-- 消息页脚 -->
      <div class="message-footer">
        <div class="time">{{ formatTime(timestamp) }}</div>
        <div v-if="isVoiceInput" class="voice-icon-container">
          <el-icon class="voice-icon"><Microphone /></el-icon>
        </div>
        <div v-if="fromLocal && confidence !== undefined" class="confidence-container">
          <div class="confidence-bar">
            <div class="confidence-indicator" 
                 :style="{ width: `${confidence * 100}%` }"></div>
          </div>
          <span class="confidence-text">{{ Math.round(confidence * 100) }}%</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { User, Cpu, Microphone } from '@element-plus/icons-vue'
import AudioPlayer from './AudioPlayer.vue'

// 组件参数
const props = defineProps({
  isUser: {
    type: Boolean,
    default: true
  },
  content: {
    type: String,
    required: true
  },
  type: {
    type: String,
    default: 'text',
    validator: (value) => ['text', 'voice'].includes(value)
  },
  transcript: {
    type: String,
    default: ''
  },
  isVoiceInput: {
    type: Boolean,
    default: false
  },
  timestamp: {
    type: String,
    default: () => new Date().toISOString()
  },
  filename: {
    type: String,
    default: ''
  },
  fromLocal: {
    type: Boolean,
    default: false
  },
  source: {
    type: String,
    default: ''
  },
  confidence: {
    type: Number,
    default: undefined
  },
  error: {
    type: Boolean,
    default: false
  }
})

// 格式化时间
const formatTime = (timestamp) => {
  if (!timestamp) return '';
  const date = new Date(timestamp);
  const now = new Date();
  const isToday = date.toDateString() === now.toDateString();
  
  if (isToday) {
    return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
  } else {
    return `${date.getMonth() + 1}/${date.getDate()} ${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
  }
}
</script>

<style scoped>
/* 赛博朋克风格消息组件 */
.message-wrapper {
  display: flex;
  margin-bottom: 16px;
  animation: slide-up 0.3s ease-out;
}

.user-message {
  justify-content: flex-end;
}

.assistant-message {
  justify-content: flex-start;
}

/* 头像容器 */
.avatar-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin: 0 8px;
  flex-shrink: 0;
}

/* 赛博风格头像 */
.message-avatar {
  width: 44px;
  height: 44px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  box-shadow: 0 0 12px rgba(var(--theme-rgb), 0.5);
  transition: all var(--theme-transition, 300ms) ease;
}

.message-avatar:hover {
  transform: scale(1.05);
  box-shadow: 0 0 20px rgba(var(--theme-rgb), 0.8);
}

.user-avatar {
  background: linear-gradient(45deg, #ff0099, #493240);
}

.bot-avatar {
  background: linear-gradient(45deg, #00f0ff, #0066ff);
}

.local-mode {
  background: linear-gradient(45deg, #444444, #666666);
  box-shadow: 0 0 12px rgba(255, 255, 255, 0.3);
}

.local-mode:hover {
  box-shadow: 0 0 20px rgba(255, 255, 255, 0.5);
}

.message-avatar .el-icon {
  font-size: 20px;
  color: white;
  position: relative;
  z-index: 2;
}

.message-avatar .avatar-image {
  width: 32px;
  height: 32px;
  object-fit: cover;
  position: relative;
  z-index: 2;
  border-radius: 4px;
}

/* 机器人头像特效 */
.cyber-icon-container {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}

.cyber-circle {
  position: absolute;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
  border: 2px solid rgba(255, 255, 255, 0.3);
  z-index: 1;
  animation: pulse 3s infinite;
}

@keyframes pulse {
  0%, 100% {
    transform: scale(1);
    opacity: 0.7;
  }
  50% {
    transform: scale(1.1);
    opacity: 0.4;
  }
}

/* 模式指示器 */
.mode-indicator {
  display: flex;
  align-items: center;
  margin-top: 4px;
  font-size: 10px;
}

.mode-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  margin-right: 4px;
  animation: blink 2s infinite;
}

.mode-dot.local {
  background-color: #ff0055;
}

@keyframes blink {
  0%, 49% {
    opacity: 1;
  }
  50%, 100% {
    opacity: 0.3;
  }
}

.mode-text {
  color: #ff0055;
  font-weight: bold;
  letter-spacing: 0.5px;
  text-transform: uppercase;
}

/* 消息容器 */
.message {
  max-width: 70%;
  padding: 16px 20px;
  border-radius: 12px;
  position: relative;
  word-wrap: break-word;
  line-height: 1.6;
  overflow: hidden;
  border: 1px solid transparent;
  transition: all 0.3s ease;
}

/* 发光边框效果 */
.message::before {
  content: '';
  position: absolute;
  top: -2px;
  left: -2px;
  right: -2px;
  bottom: -2px;
  z-index: -1;
  border-radius: 14px;
  opacity: 0.6;
  transition: opacity 0.3s ease;
}

.message:hover::before {
  opacity: 0.8;
  animation-play-state: paused;
}

.message-user {
  background: rgba(255, 0, 153, 0.1);
  border-color: rgba(255, 0, 153, 0.3);
  border-bottom-right-radius: 4px;
}

.message-user::before {
  background: linear-gradient(45deg, #ff0099, #ff0055, #ff0099);
  animation: borderRotate 4s linear infinite;
}

.message-assistant {
  background: rgba(0, 240, 255, 0.1);
  border-color: rgba(0, 240, 255, 0.3);
  border-bottom-left-radius: 4px;
}

.message-assistant::before {
  background: linear-gradient(45deg, #00f0ff, #0066ff, #00f0ff);
  animation: borderRotate 4s linear infinite;
}

.message-local {
  background: rgba(68, 68, 68, 0.2);
  border-color: rgba(255, 255, 255, 0.3);
}

.message-local::before {
  background: linear-gradient(45deg, #888888, #ffffff, #888888);
  animation: borderRotate 6s linear infinite;
}

.message-error {
  background: rgba(255, 0, 0, 0.1);
  border-color: rgba(255, 0, 0, 0.3);
}

.message-error::before {
  background: linear-gradient(45deg, #ff0000, #ff6600, #ff0000);
  animation: borderRotate 2s linear infinite;
}

@keyframes borderRotate {
  0% {
    background-position: 0% 50%;
  }
  100% {
    background-position: 300% 50%;
  }
}

/* 消息来源 */
.message-source {
  font-size: 11px;
  margin-bottom: 8px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: #00f0ff;
}

.message-user .message-source {
  color: #ff0099;
  text-align: right;
}

.message-local .message-source {
  color: #ffffff;
}

.message-error .message-source {
  color: #ff6666;
}

/* 消息内容 */
.cyber-text {
  font-family: 'Courier New', monospace;
  position: relative;
  z-index: 1;
  text-shadow: 0 0 5px rgba(var(--theme-rgb), 0.5);
}

.message-content {
  font-size: 14px;
  margin-bottom: 10px;
}

.message-user .cyber-text {
  color: #ffffff;
  text-shadow: 0 0 5px rgba(255, 0, 153, 0.5);
}

.message-assistant .cyber-text {
  color: #ffffff;
}

.message-local .cyber-text {
  color: #cccccc;
  text-shadow: 0 0 5px rgba(255, 255, 255, 0.3);
}

.message-error .cyber-text {
  color: #ffcccc;
  text-shadow: 0 0 5px rgba(255, 0, 0, 0.5);
}

/* 语音内容 */
.voice-content {
  display: flex;
  align-items: center;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.voice-transcript {
  font-size: 13px;
  font-style: italic;
  text-align: center;
  width: 100%;
}

/* 消息页脚 */
.message-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  position: relative;
  margin-top: 8px;
}

.time {
  color: #888;
  letter-spacing: 0.5px;
  text-transform: uppercase;
}

.message-user .time {
  order: 2;
}

/* 语音图标 */
.voice-icon-container {
  position: relative;
  display: flex;
  align-items: center;
}

.voice-icon {
  background: rgba(var(--theme-rgb), 0.2);
  border-radius: 50%;
  padding: 4px;
  font-size: 14px;
  color: var(--primary-color);
  animation: pulse 2s infinite;
}

.message-user .voice-icon {
  background: rgba(255, 0, 153, 0.2);
  color: #ff0099;
}

.message-local .voice-icon {
  background: rgba(255, 255, 255, 0.1);
  color: #ffffff;
}

/* 置信度指示器 */
.confidence-container {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 10px;
}

.confidence-bar {
  width: 40px;
  height: 4px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 2px;
  overflow: hidden;
}

.confidence-indicator {
  height: 100%;
  background: linear-gradient(90deg, #00ff00, #ffff00, #ff0000);
  transition: width 0.5s ease;
}

.confidence-text {
  color: #ffffff;
  font-weight: bold;
  min-width: 30px;
  text-align: right;
}

/* 动画效果 */
@keyframes slide-up {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 响应式设计 */
@media (max-width: 768px) {
  .message {
    max-width: 85%;
    padding: 12px 16px;
  }
  
  .message-avatar {
    width: 40px;
    height: 40px;
    margin: 0 6px;
  }
  
  .message-avatar .el-icon {
    font-size: 18px;
  }
  
  .cyber-circle {
    width: 28px;
    height: 28px;
  }
  
  .message-content {
    font-size: 13px;
  }
  
  .voice-transcript {
    font-size: 12px;
  }
  
  .confidence-bar {
    width: 30px;
  }
  
  .confidence-text {
    min-width: 25px;
    font-size: 9px;
  }
}
</style>
