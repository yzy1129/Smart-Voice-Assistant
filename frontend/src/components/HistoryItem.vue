<template>
  <div class="history-item">
    <div class="history-header">
      <span class="history-time">{{ formatTime(timestamp) }}</span>
      <el-button 
        type="text" 
        size="small" 
        class="delete-button"
        @click="handleDelete"
        :confirm-message="'确定要删除这条对话记录吗？'"
      >
        <el-icon><Delete /></el-icon>
        删除
      </el-button>
    </div>
    
    <div class="history-content">
      <!-- 用户输入 -->
      <div class="history-user-input">
        <div class="history-label">
          <el-icon><User /></el-icon>
          <span>用户</span>
          <span v-if="isVoiceInput" class="voice-badge"><el-icon size="12"><Microphone /></el-icon></span>
        </div>
        <div class="history-text" v-if="type === 'text' || transcript">
          {{ transcript || userInput }}
        </div>
        <audio-player 
          v-else-if="type === 'voice'" 
          :src="userInput"
          :filename="`user_voice_${timestamp}`"
        />
      </div>
      
      <!-- 助手回复 -->
      <div class="history-assistant-output">
        <div class="history-label">
          <el-icon><Cpu /></el-icon>
          <span>智能助手</span>
        </div>
        <div class="history-text">
          {{ assistantOutput }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { User, Cpu, Microphone, Delete } from '@element-plus/icons-vue'
import AudioPlayer from './AudioPlayer.vue'

// 组件参数
const props = defineProps({
  id: {
    type: Number,
    required: true
  },
  userInput: {
    type: String,
    required: true
  },
  assistantOutput: {
    type: String,
    required: true
  },
  timestamp: {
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
  }
})

// 组件事件
const emit = defineEmits(['delete'])

// 处理删除操作
const handleDelete = () => {
  emit('delete', props.id)
}

// 格式化时间显示
const formatTime = (timestamp) => {
  const date = new Date(timestamp)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  
  return `${year}-${month}-${day} ${hours}:${minutes}`
}
</script>

<style scoped>
.history-item {
  background-color: white;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 12px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;
}

.history-item:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  transform: translateY(-1px);
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #f0f0f0;
}

.history-time {
  font-size: 12px;
  color: #909399;
}

.delete-button {
  color: #f56c6c;
  font-size: 12px;
  padding: 4px 8px;
}

.delete-button:hover {
  color: #f78989;
  background-color: #fef0f0;
}

.history-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.history-user-input,
.history-assistant-output {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.history-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
}

.history-user-input .history-label {
  color: #409eff;
}

.history-assistant-output .history-label {
  color: #67c23a;
}

.voice-badge {
  background-color: #f0f9ff;
  color: #409eff;
  padding: 2px 6px;
  border-radius: 10px;
  font-size: 11px;
  display: inline-flex;
  align-items: center;
}

.history-text {
  font-size: 14px;
  line-height: 1.6;
  color: #303133;
  word-wrap: break-word;
  padding: 8px 12px;
  background-color: #f5f7fa;
  border-radius: 6px;
}

.history-user-input .history-text {
  background-color: #e6f7ff;
}

.history-assistant-output .history-text {
  background-color: #f0f9ff;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .history-item {
    padding: 12px;
    margin-bottom: 10px;
  }
  
  .history-header {
    margin-bottom: 10px;
  }
  
  .history-content {
    gap: 10px;
  }
  
  .history-time {
    font-size: 11px;
  }
  
  .delete-button {
    font-size: 11px;
    padding: 2px 6px;
  }
  
  .history-label {
    font-size: 12px;
  }
  
  .history-text {
    font-size: 13px;
    padding: 6px 10px;
  }
}
</style>