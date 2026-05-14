<template>
  <div class="reminder-manager cyber-container">
    <h2 class="cyber-title">⏰ 提醒管理</h2>
    
    <!-- 添加提醒表单 -->
    <div class="reminder-form cyber-panel">
      <h3 class="cyber-subtitle">添加新提醒</h3>
      <el-form @submit.prevent="addReminder">
        <el-form-item label="提醒内容">
          <el-input
            v-model="newReminder.content"
            placeholder="输入提醒内容..."
            class="cyber-input"
          />
        </el-form-item>
        <el-form-item label="提醒时间">
          <el-date-picker
            v-model="newReminder.time"
            type="datetime"
            placeholder="选择提醒时间"
            format="YYYY-MM-DD HH:mm"
            value-format="YYYY-MM-DD HH:mm"
            class="cyber-datepicker"
          />
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            @click="addReminder"
            class="cyber-button"
          >
            添加提醒
          </el-button>
        </el-form-item>
      </el-form>
    </div>
    
    <!-- 提醒列表 -->
    <div class="reminder-list cyber-panel">
      <h3 class="cyber-subtitle">
        我的提醒 
        <span class="reminder-count">({{ reminders.length }})</span>
      </h3>
      <div class="reminder-items">
        <div
          v-for="reminder in sortedReminders"
          :key="reminder.id"
          class="reminder-item cyber-card"
          :class="{ 'expired': isExpired(reminder.time) }"
        >
          <div class="reminder-content">
            <div class="reminder-text">{{ reminder.content }}</div>
            <div class="reminder-time">
              {{ formatReminderTime(reminder.time) }}
              <span v-if="isExpired(reminder.time)" class="expired-badge">已过期</span>
            </div>
          </div>
          <el-button
            type="danger"
            icon="Delete"
            circle
            @click="deleteReminder(reminder.id)"
            class="delete-button"
          />
        </div>
        <div v-if="reminders.length === 0" class="empty-reminders">
          暂无提醒，添加一个新提醒吧！
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

export default {
  name: 'ReminderManager',
  setup() {
    // 提醒数据
    const reminders = ref([])
    const newReminder = ref({
      content: '',
      time: ''
    })
    let reminderCheckInterval = null
    
    // 从本地存储加载提醒
    const loadReminders = () => {
      const stored = localStorage.getItem('reminders')
      if (stored) {
        reminders.value = JSON.parse(stored)
      }
    }
    
    // 保存提醒到本地存储
    const saveReminders = () => {
      localStorage.setItem('reminders', JSON.stringify(reminders.value))
    }
    
    // 添加提醒
    const addReminder = () => {
      if (!newReminder.value.content.trim()) {
        ElMessage.warning('请输入提醒内容')
        return
      }
      
      if (!newReminder.value.time) {
        ElMessage.warning('请选择提醒时间')
        return
      }
      
      const reminder = {
        id: Date.now().toString(),
        content: newReminder.value.content.trim(),
        time: newReminder.value.time,
        created: new Date().toISOString()
      }
      
      reminders.value.push(reminder)
      saveReminders()
      
      ElMessage.success('提醒添加成功！')
      
      // 重置表单
      newReminder.value = {
        content: '',
        time: ''
      }
    }
    
    // 删除提醒
    const deleteReminder = (id) => {
      reminders.value = reminders.value.filter(r => r.id !== id)
      saveReminders()
      ElMessage.success('提醒已删除')
    }
    
    // 检查是否过期
    const isExpired = (timeString) => {
      return new Date(timeString) < new Date()
    }
    
    // 格式化提醒时间
    const formatReminderTime = (timeString) => {
      const date = new Date(timeString)
      const now = new Date()
      const diffMs = date - now
      
      if (diffMs < 0) {
        return `过期: ${date.toLocaleString('zh-CN')}`
      }
      
      const diffMins = Math.floor(diffMs / 60000)
      const diffHours = Math.floor(diffMs / 3600000)
      const diffDays = Math.floor(diffMs / 86400000)
      
      let relativeTime = ''
      if (diffMins < 60) {
        relativeTime = `${diffMins}分钟后`
      } else if (diffHours < 24) {
        relativeTime = `${diffHours}小时后`
      } else {
        relativeTime = `${diffDays}天后`
      }
      
      return `${relativeTime} (${date.toLocaleString('zh-CN')})`
    }
    
    // 播放清晰可辨识的三音调提示音
    const playNotificationSound = () => {
      try {
        // 创建音频上下文
        const audioContext = new (window.AudioContext || window.webkitAudioContext)()
        
        // 定义三个音调的频率 (Hz) 和持续时间 (ms)
        const notes = [
          { frequency: 1000, duration: 150 },  // 高音
          { frequency: 700, duration: 150 },   // 中音
          { frequency: 1200, duration: 200 }   // 更高音
        ]
        
        // 播放声音函数
        const playTone = (frequency, duration, startTime) => {
          // 创建振荡器节点
          const oscillator = audioContext.createOscillator()
          // 创建音量节点
          const gainNode = audioContext.createGain()
          
          // 连接节点
          oscillator.connect(gainNode)
          gainNode.connect(audioContext.destination)
          
          // 设置音频波形
          oscillator.type = 'sine' // 正弦波，更清晰
          oscillator.frequency.value = frequency
          
          // 设置音量包络
          gainNode.gain.setValueAtTime(0, startTime)
          gainNode.gain.linearRampToValueAtTime(0.3, startTime + 0.01) // 快速淡入
          gainNode.gain.exponentialRampToValueAtTime(0.01, startTime + duration / 1000) // 指数淡出
          
          // 播放声音
          oscillator.start(startTime)
          oscillator.stop(startTime + duration / 1000)
        }
        
        // 依次播放三个音调
        let currentTime = audioContext.currentTime
        notes.forEach(note => {
          playTone(note.frequency, note.duration, currentTime)
          currentTime += note.duration / 1000 + 0.05 // 每个音符之间有短暂的间隔
        })
      } catch (error) {
        console.log('无法播放提示音:', error)
      }
    }
    
    // 按时间排序的提醒列表
    const sortedReminders = computed(() => {
      return [...reminders.value].sort((a, b) => {
        const timeA = new Date(a.time).getTime()
        const timeB = new Date(b.time).getTime()
        return timeA - timeB
      })
    })
    
    // 检查提醒
    const checkReminders = () => {
      const now = new Date()
      reminders.value.forEach(reminder => {
        const reminderTime = new Date(reminder.time)
        // 检查是否在当前分钟内需要提醒
        const diffMs = reminderTime - now
        if (diffMs >= 0 && diffMs <= 60000) {
          // 检查是否已经提醒过（避免重复提醒）
          const alerted = localStorage.getItem(`reminder_alerted_${reminder.id}`)
          if (!alerted) {
            // 显示提醒
            ElMessage({
              message: `⏰ 提醒: ${reminder.content}`,
              type: 'warning',
              duration: 10000,
              showClose: true
            })
            // 播放更清晰可辨识的三音调提示音
            playNotificationSound()
            // 标记为已提醒
            localStorage.setItem(`reminder_alerted_${reminder.id}`, 'true')
          }
        }
      })
    }
    
    // 生命周期钩子
    onMounted(() => {
      loadReminders()
      // 每分钟检查一次提醒
      reminderCheckInterval = setInterval(checkReminders, 60000)
      // 立即检查一次
      checkReminders()
    })
    
    onBeforeUnmount(() => {
      if (reminderCheckInterval) {
        clearInterval(reminderCheckInterval)
      }
    })
    
    return {
      reminders,
      newReminder,
      addReminder,
      deleteReminder,
      isExpired,
      formatReminderTime,
      sortedReminders,
      playNotificationSound
    }
  }
}
</script>

<style scoped>
.reminder-manager {
  padding: 20px;
  color: #00f0ff;
}

.cyber-container {
  background: rgba(0, 10, 30, 0.95);
  border: 1px solid #00f0ff;
  border-radius: 8px;
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.3);
  overflow: hidden;
  position: relative;
}

.cyber-container::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, #00f0ff, transparent);
  animation: scanline 2s linear infinite;
}

.cyber-title {
  color: #00f0ff;
  text-align: center;
  font-size: 24px;
  margin-bottom: 20px;
  text-shadow: 0 0 10px rgba(0, 240, 255, 0.7);
}

.cyber-panel {
  margin-bottom: 20px;
  padding: 20px;
  background: rgba(0, 20, 40, 0.8);
  border: 1px solid #00a0ff;
  border-radius: 8px;
  box-shadow: 0 0 10px rgba(0, 160, 255, 0.2);
}

.cyber-subtitle {
  color: #00a0ff;
  font-size: 18px;
  margin-bottom: 15px;
  text-shadow: 0 0 8px rgba(0, 160, 255, 0.5);
}

.reminder-count {
  color: #ff00ff;
  font-size: 14px;
}

.cyber-input,
.cyber-datepicker {
  background: rgba(0, 10, 30, 0.7);
  border: 1px solid #00a0ff;
  color: #00f0ff;
}

.cyber-input:focus,
.cyber-datepicker:focus {
  border-color: #00f0ff !important;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.5) !important;
}

.cyber-button {
  background: linear-gradient(90deg, #00a0ff, #00f0ff);
  border: none;
  color: #000a1e;
  font-weight: bold;
  padding: 10px 20px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.3s ease;
}

.cyber-button:hover {
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.7);
  transform: translateY(-2px);
}

.cyber-card {
  background: rgba(0, 10, 30, 0.7);
  border: 1px solid #00a0ff;
  border-radius: 8px;
  padding: 15px;
  margin-bottom: 10px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.cyber-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 4px;
  height: 100%;
  background: linear-gradient(to bottom, #00a0ff, #00f0ff);
}

.cyber-card:hover {
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.5);
  border-color: #00f0ff;
}

.cyber-card.expired {
  border-color: #ff0040;
  opacity: 0.7;
}

.cyber-card.expired::before {
  background: linear-gradient(to bottom, #ff0040, #ff6699);
}

.reminder-content {
  flex: 1;
}

.reminder-text {
  color: #00f0ff;
  font-size: 16px;
  margin-bottom: 5px;
}

.reminder-time {
  color: #00a0ff;
  font-size: 14px;
}

.expired-badge {
  background: #ff0040;
  color: #fff;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 12px;
  margin-left: 8px;
}

.delete-button {
  background: #ff0040 !important;
  border: none !important;
  transition: all 0.3s ease;
}

.delete-button:hover {
  background: #ff6699 !important;
  box-shadow: 0 0 10px rgba(255, 0, 64, 0.7);
}

.empty-reminders {
  text-align: center;
  padding: 40px;
  color: #666;
  font-style: italic;
}

@keyframes scanline {
  0% { transform: translateY(0); }
  100% { transform: translateY(100vh); }
}

/* 响应式设计 */
@media (max-width: 768px) {
  .reminder-manager {
    padding: 10px;
  }
  
  .cyber-panel {
    padding: 15px;
  }
  
  .cyber-card {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .delete-button {
    margin-top: 10px;
    align-self: flex-end;
  }
}
</style>
