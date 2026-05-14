<template>
  <div class="reminders-container">
      <div class="reminders-header">
      <el-icon @click="goBack" class="back-icon"><ArrowLeft /></el-icon>
      <h1 class="page-title" :style="headerTitleStyle">智能提醒</h1>
      <div class="header-right">
        <el-button type="primary" @click="showAddReminderDialog = true" class="add-button">
          <el-icon><Plus /></el-icon>
          添加提醒
        </el-button>
      </div>
    </div>

    <!-- 提醒列表 -->
    <div class="reminders-content">
      <!-- 始终显示标签页结构 -->
      <div class="reminders-tabs">
        <el-tabs v-model="activeTab" class="custom-tabs" @tab-change="handleTabChange">
          <el-tab-pane label="即将到来" name="upcoming">
            <div v-if="reminders.length === 0" class="empty-reminders">
              <el-icon class="empty-icon"><BellFilled /></el-icon>
              <p>暂无提醒</p>
              <el-button type="primary" @click="showAddReminderDialog = true">
                添加第一个提醒
              </el-button>
            </div>
            <div v-else-if="upcomingReminders.length === 0" class="empty-reminders">
              <p>暂无即将到来的提醒</p>
              <el-button type="primary" @click="showAddReminderDialog = true">
                添加提醒
              </el-button>
            </div>
            <div v-else class="reminders-list">
              <div 
                v-for="(reminder, index) in upcomingReminders" 
                :key="reminder.id"
                class="reminder-item"
              >
                <div class="reminder-content">
                  <div class="reminder-time">{{ formatTime(reminder.time) }}</div>
                  <div class="reminder-title">{{ reminder.title }}</div>
                  <div class="reminder-desc">{{ reminder.description }}</div>
                  <div class="reminder-actions">
                    <el-button size="small" @click="viewReminder(reminder)">
                      <el-icon><View /></el-icon>
                      查看
                    </el-button>
                    <el-button size="small" @click="editReminder(reminder)">
                      <el-icon><Edit /></el-icon>
                      编辑
                    </el-button>
                    <el-button size="small" type="danger" @click="deleteReminder(reminder.id)">
                      <el-icon><Delete /></el-icon>
                      删除
                    </el-button>
                  </div>
                </div>
                <div class="reminder-timer" :style="{ '--progress': reminderProgress(reminder) }">
                  <div class="timer-circle">
                    <div class="timer-progress"></div>
                  </div>
                  <div class="time-left">{{ getTimeLeft(reminder.time) }}</div>
                </div>
              </div>
            </div>
          </el-tab-pane>
          
          <el-tab-pane label="历史记录" name="history">
            <div v-if="historyReminders.length === 0" class="empty-reminders">
              <p>暂无历史提醒</p>
            </div>
            <div v-else class="reminders-list">
              <div 
                v-for="(reminder, index) in historyReminders" 
                :key="reminder.id"
                class="reminder-item history"
              >
                <div class="reminder-content">
                  <div class="reminder-time">{{ formatTime(reminder.time) }}</div>
                  <div class="reminder-title">{{ reminder.title }}</div>
                  <div class="reminder-desc">{{ reminder.description }}</div>
                  <div class="reminder-actions">
                    <el-button size="small" @click="viewReminder(reminder)">
                      <el-icon><View /></el-icon>
                      查看
                    </el-button>
                    <el-button size="small" @click="repeatReminder(reminder)">
                      <el-icon><Refresh /></el-icon>
                      重复
                    </el-button>
                    <el-button size="small" type="danger" @click="deleteReminder(reminder.id)">
                      <el-icon><Delete /></el-icon>
                      删除
                    </el-button>
                  </div>
                </div>
                <div class="reminder-status">
                  <el-tag type="success">已完成</el-tag>
                </div>
              </div>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>
    </div>

    <!-- 添加/编辑提醒对话框 -->
    <el-dialog
      v-model="showAddReminderDialog"
      :title="editingReminder ? '编辑提醒' : '添加提醒'"
      width="600px"
      class="reminder-dialog"
    >
      <el-form :model="formData" label-width="80px" :rules="rules" ref="formRef">
        <el-form-item label="标题" prop="title">
          <el-input v-model="formData.title" placeholder="请输入提醒标题"></el-input>
        </el-form-item>
        <el-form-item label="时间" prop="time">
          <el-date-picker
            v-model="formData.time"
            type="datetime"
            placeholder="选择日期时间"
            value-format="YYYY-MM-DD HH:mm:ss"
            :disabled-date="disabledDate"
          />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="formData.description"
            type="textarea"
            placeholder="请输入提醒描述"
            rows="3"
          ></el-input>
        </el-form-item>
        <el-form-item label="重复类型">
          <el-radio-group v-model="formData.repeatType">
            <el-radio label="none">不重复</el-radio>
            <el-radio label="daily">每天</el-radio>
            <el-radio label="weekly">每周</el-radio>
            <el-radio label="monthly">每月</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="声音提醒">
          <el-switch v-model="formData.enableSound"></el-switch>
        </el-form-item>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="closeDialog">取消</el-button>
          <el-button type="primary" @click="saveReminder">确认</el-button>
        </span>
      </template>
    </el-dialog>
    
    <!-- 查看提醒详情对话框 -->
    <el-dialog
      v-model="showViewReminderDialog"
      title="提醒详情"
      width="500px"
      class="view-reminder-dialog"
    >
      <div v-if="viewReminderData" class="reminder-details">
        <div class="detail-item">
          <span class="detail-label">标题：</span>
          <span class="detail-value">{{ viewReminderData.title }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">时间：</span>
          <span class="detail-value">{{ formatTime(viewReminderData.time) }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">描述：</span>
          <div class="detail-value">{{ viewReminderData.description || '无描述' }}</div>
        </div>
        <div class="detail-item">
          <span class="detail-label">重复类型：</span>
          <span class="detail-value">{{ getRepeatTypeName(viewReminderData.repeatType) }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">声音提醒：</span>
          <span class="detail-value">{{ viewReminderData.enableSound ? '开启' : '关闭' }}</span>
        </div>
        <div class="detail-item">
          <span class="detail-label">创建时间：</span>
          <span class="detail-value">{{ formatDateTime(viewReminderData.createdAt) }}</span>
        </div>
        <div v-if="viewReminderData.updatedAt" class="detail-item">
          <span class="detail-label">更新时间：</span>
          <span class="detail-value">{{ formatDateTime(viewReminderData.updatedAt) }}</span>
        </div>
      </div>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showViewReminderDialog = false">关闭</el-button>
          <el-button type="primary" @click="editReminder(viewReminderData)">
            <el-icon><Edit /></el-icon>
            编辑
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
import { ref, reactive, onMounted, onUnmounted, computed, watch, inject } from 'vue'
import { ArrowLeft, Plus, Edit, Delete, Refresh, BellFilled, View } from '@element-plus/icons-vue'
import { getUserId, getIsOnline } from '../utils/api.js'
import axios from 'axios'

export default {
  name: 'Reminders',
  components: {
    ArrowLeft,
    Plus,
    Edit,
    Delete,
    Refresh,
    BellFilled,
    View
  },
  setup() {
    const reminders = ref([])
    const activeTab = ref('upcoming')
    const showAddReminderDialog = ref(false)
    const showViewReminderDialog = ref(false)
    const viewReminderData = ref(null)
    const editingReminder = ref(null)
    const injectedTheme = inject('currentTheme', ref('#00ffff'))
    const headerTitleStyle = computed(() => ({
      color: injectedTheme.value
    }))
    
    const formData = reactive({
      title: '',
      time: '',
      description: '',
      repeatType: 'none',
      enableSound: true
    })
    const rules = reactive({
      title: [
        { required: true, message: '请输入提醒标题', trigger: 'blur' }
      ],
      time: [
        { required: true, message: '请选择提醒时间', trigger: 'change' }
      ]
    })
    const formRef = ref(null)
    const showNotification = ref(false)
    const notificationTitle = ref('')
    const notificationMessage = ref('')
    const notificationType = ref('success')
    let checkInterval = null
    let tickInterval = null
    const nowMs = ref(Date.now())

    // 从数据库获取提醒历史记录
    const loadReminderHistoryFromDB = async () => {
      try {
        const userId = getUserId()
        if (!userId || !getIsOnline()) {
          // 如果用户未登录或离线，返回空数组
          return []
        }
        const response = await axios.get('/api/reminders/history', {
          params: { user_id: userId, page: 1, page_size: 100 }
        })
        if (response.data && response.data.success && response.data.data) {
          return response.data.data.history || []
        }
        return []
      } catch (error) {
        console.error('获取提醒历史记录失败:', error)
        return []
      }
    }

    // 保存提醒到数据库
    const saveReminderToDB = async (reminder) => {
      try {
        const userId = getUserId()
        if (!userId || !getIsOnline()) {
          return
        }
        await axios.post('/api/reminders/history', {
          user_id: userId,
          title: reminder.title,
          description: reminder.description,
          reminder_time: reminder.time,
          repeat_type: reminder.repeatType || 'none',
          enable_sound: reminder.enableSound !== false
        })
      } catch (error) {
        console.error('保存提醒历史记录失败:', error)
      }
    }

    // 从数据库删除提醒历史记录
    const deleteReminderFromDB = async (recordId) => {
      try {
        const userId = getUserId()
        if (!userId || !getIsOnline()) {
          return
        }
        await axios.delete('/api/reminders/history', {
          data: { user_id: userId, record_id: recordId }
        })
      } catch (error) {
        console.error('删除提醒历史记录失败:', error)
      }
    }

    // 返回上一页
    const goBack = () => {
      window.history.back()
    }

    // 查看提醒详情
    const viewReminder = (reminder) => {
      viewReminderData.value = { ...reminder }
      showViewReminderDialog.value = true
    }

    // 编辑提醒
    const editReminder = (reminder) => {
      editingReminder.value = reminder
      formData.title = reminder.title
      formData.time = reminder.time
      formData.description = reminder.description
      formData.repeatType = reminder.repeatType || 'none'
      formData.enableSound = reminder.enableSound !== false
      showAddReminderDialog.value = true
    }

    // 删除提醒
    const deleteReminder = async (id) => {
      try {
        await ElMessageBox.confirm('确定要删除这个提醒吗？', '删除提醒', {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning'
        })
        const index = reminders.value.findIndex(r => r.id === id)
        if (index > -1) {
          const reminder = reminders.value[index]
          // 如果是来自数据库的记录，删除数据库中的记录
          if (reminder.fromDb && reminder.id.startsWith('db-')) {
            const dbId = reminder.id.replace('db-', '')
            await deleteReminderFromDB(dbId)
          }
          reminders.value.splice(index, 1)
          saveReminders()
          // 刷新数据
          loadReminders()
        }
      } catch (error) {
        // 用户取消删除
      }
    }

    // 重复提醒
    const repeatReminder = (reminder) => {
      const now = new Date()
      const newReminder = {
        ...reminder,
        id: Date.now().toString(),
        time: new Date(now.getTime() + 3600000).toISOString(), // 1小时后
        createdAt: now.toISOString()
      }
      reminders.value.push(newReminder)
      saveReminders()
      // 刷新数据
      loadReminders()
    }

    // 关闭对话框
    const closeDialog = () => {
      showAddReminderDialog.value = false
      editingReminder.value = null
      formRef.value?.resetFields()
    }

    // 保存提醒
    const saveReminder = () => {
      formRef.value.validate((valid) => {
        if (!valid) {
          return
        }

        const now = new Date().toISOString()
        
        if (editingReminder.value) {
          // 更新现有提醒
          const index = reminders.value.findIndex(r => r.id === editingReminder.value.id)
          if (index > -1) {
            reminders.value[index] = {
              ...reminders.value[index],
              title: formData.title,
              time: formData.time,
              description: formData.description,
              repeatType: formData.repeatType,
              enableSound: formData.enableSound,
              updatedAt: now
            }
          }
        } else {
          // 添加新提醒
          const newReminder = {
            id: Date.now().toString(),
            title: formData.title,
            time: formData.time,
            description: formData.description,
            repeatType: formData.repeatType,
            enableSound: formData.enableSound,
            createdAt: now
          }
          reminders.value.push(newReminder)
        }

        saveReminders()
        closeDialog()
        // 刷新数据
        loadReminders()
      })
    }

    // 保存提醒到本地存储
    const saveReminders = () => {
      try {
        localStorage.setItem('reminders', JSON.stringify(reminders.value))
      } catch (error) {
        console.error('保存提醒失败:', error)
      }
    }

    // 加载提醒列表
    const loadReminders = async () => {
      // 首先尝试从数据库加载历史记录
      const dbHistory = await loadReminderHistoryFromDB()
      
      // 合并本地存储的提醒和数据库的历史记录
      try {
        const data = localStorage.getItem('reminders')
        let localReminders = []
        if (data) {
          localReminders = JSON.parse(data)
        } else {
          // 添加一些预设的历史提醒数据，这样用户即使不添加任何提醒也能看到历史记录
          const now = new Date()
          const yesterday = new Date(now.getTime() - 24 * 60 * 60 * 1000)
          const twoDaysAgo = new Date(now.getTime() - 2 * 24 * 60 * 60 * 1000)
          
          // 预设的历史提醒数据
          const presetReminders = [
            {
              id: 'preset-1',
              title: '项目进度会议',
              time: yesterday.toISOString(),
              description: '讨论Q3季度项目进展情况和下一步计划',
              repeatType: 'none',
              enableSound: true,
              createdAt: yesterday.toISOString()
            },
            {
              id: 'preset-2',
              title: '健康体检',
              time: twoDaysAgo.toISOString(),
              description: '年度健康体检，记得空腹前往',
              repeatType: 'none',
              enableSound: true,
              createdAt: new Date(twoDaysAgo.getTime() - 7 * 24 * 60 * 60 * 1000).toISOString()
            },
            {
              id: 'preset-3',
              title: '支付水电费',
              time: new Date(now.getTime() - 3 * 24 * 60 * 60 * 1000).toISOString(),
              description: '每月固定日期支付水电费账单',
              repeatType: 'monthly',
              enableSound: true,
              createdAt: new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000).toISOString()
            }
          ]
          
          localReminders = presetReminders
          saveReminders()
        }
        
        // 将数据库历史记录转换为本地格式并合并
        if (dbHistory.length > 0) {
          const dbReminders = dbHistory.map(item => ({
            id: 'db-' + item.id,
            title: item.title,
            time: item.reminder_time,
            description: item.description,
            repeatType: item.repeat_type || 'none',
            enableSound: item.enable_sound !== 0,
            createdAt: item.created_at,
            fromDb: true // 标记来自数据库
          }))
          
          // 合并：本地提醒优先，然后是数据库记录
          reminders.value = [...localReminders, ...dbReminders]
        } else {
          reminders.value = localReminders
        }
      } catch (error) {
        console.error('加载提醒失败:', error)
        reminders.value = []
      }
    }

    // 显示触发记录信息
    const showTriggeredInfo = () => {
      try {
        const triggeredReminders = JSON.parse(localStorage.getItem('triggeredReminders') || '{}');
        const count = Object.keys(triggeredReminders).length;
        if (count > 0) {
          ElMessage.info(`当前有 ${count} 条触发记录`);
          console.log('触发记录详情:', triggeredReminders);
        } else {
          ElMessage.info('当前没有触发记录');
        }
      } catch (err) {
        console.error('读取触发记录失败:', err);
        ElMessage.error('读取触发记录失败');
      }
    }

    // 清理触发记录
    const clearTriggeredReminders = async () => {
      try {
        const triggeredReminders = JSON.parse(localStorage.getItem('triggeredReminders') || '{}');
        const count = Object.keys(triggeredReminders).length;
        
        // 确认清理操作
        try {
          await ElMessageBox.confirm(
            `确定要清理 ${count} 条触发记录吗？此操作不可恢复。`,
            '确认清理',
            {
              confirmButtonText: '确定',
              cancelButtonText: '取消',
              type: 'warning',
            }
          );
          
          localStorage.removeItem('triggeredReminders');
          ElMessage.success(`已清理 ${count} 条触发记录`);
          
          // 重新加载提醒数据以更新界面
          loadReminders();
          // 重新检查提醒以确保状态同步
          checkReminders();
        } catch (confirmErr) {
          // 用户取消操作
          if (confirmErr !== 'cancel') {
            throw confirmErr;
          }
        }
      } catch (err) {
        console.error('清理触发记录失败:', err);
        ElMessage.error('清理触发记录失败');
      }
    }

    // 创建测试提醒（用于测试音频播放功能）
    const createTestReminder = () => {
      const now = new Date()
      // 设置提醒时间为1分钟后触发
      const testTime = new Date(now.getTime() + 60000)
      
      const testReminder = {
        id: 'test-' + Date.now().toString(),
        title: '测试提醒',
        time: testTime.toISOString(),
        description: '这是一个用于测试音频播放功能的提醒',
        repeatType: 'none',
        enableSound: true,
        createdAt: now.toISOString()
      }
      
      reminders.value.push(testReminder)
      saveReminders()
      ElMessage.success('测试提醒已创建，将在1分钟后触发')
      console.log('测试提醒已创建，将在1分钟后触发')
    }

    // 格式化时间
    const formatTime = (timeStr) => {
      if (!timeStr) return ''
      const date = new Date(timeStr)
      return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
      })
    }

    // 格式化日期时间（用于创建/更新时间）
    const formatDateTime = (timeStr) => {
      return formatTime(timeStr)
    }

    // 获取重复类型名称
    const getRepeatTypeName = (type) => {
      const typeMap = {
        'none': '不重复',
        'daily': '每天',
        'weekly': '每周',
        'monthly': '每月'
      }
      return typeMap[type] || '不重复'
    }

    // 获取剩余时间
    const getTimeLeft = (timeStr) => {
      const now = new Date(nowMs.value)
      const reminderTime = new Date(timeStr)
      const diff = reminderTime - now
      
      if (diff < 0) return '已过期'
      
      const days = Math.floor(diff / (1000 * 60 * 60 * 24))
      const hours = Math.floor((diff % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60))
      const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60))
      const seconds = Math.floor((diff % (1000 * 60)) / 1000)
      
      if (days > 0) return `${days}天${hours}小时后`
      if (hours > 0) return `${hours}小时${minutes}分钟后`
      return `${minutes}分${seconds}秒后`
    }

    // 计算提醒进度
    const reminderProgress = (reminder) => {
      const now = new Date(nowMs.value)
      const reminderTime = new Date(reminder.time)
      const diff = reminderTime - now
      
      if (diff < 0) return '100%'
      
      // 假设最大提前提醒时间为7天
      const maxDiff = 7 * 24 * 60 * 60 * 1000
      const progress = Math.min((1 - diff / maxDiff) * 100, 100)
      return `${progress}%`
    }

    // 禁用过去的日期
    const disabledDate = (time) => {
      return time.getTime() < nowMs.value - 8.64e7
    }
    
    // 显示通知消息
    const showNotificationMessage = async (title, message) => {
      if ('Notification' in window) {
        try {
          if (Notification.permission === 'granted') {
            new Notification(title, { body: message })
          } else if (Notification.permission === 'default') {
            const permission = await Notification.requestPermission()
            if (permission === 'granted') {
              new Notification(title, { body: message })
            }
          }
        } catch (err) {
          console.warn('Notification API 调用失败:', err)
        }
      }
      notificationTitle.value = title
      notificationMessage.value = message
      notificationType.value = 'success'
      showNotification.value = true
    }

    // 关闭通知
    const closeNotification = () => {
      showNotification.value = false
    }

    // 测试声音功能
    const testSound = () => {
      playReminderSound();
    }

    const triggerDueReminders = (currentTime) => {
      const triggeredReminders = JSON.parse(localStorage.getItem('triggeredReminders') || '{}')
      const currentTriggeredReminders = { ...triggeredReminders }
      let changed = false
      
      reminders.value.forEach((reminder) => {
        const reminderTime = new Date(reminder.time).getTime()
        const timeDiff = Math.abs(reminderTime - currentTime)
        
        if (timeDiff <= 30000 &&
            reminderTime >= currentTime - 60000 &&
            !triggeredReminders[reminder.id]) {
          currentTriggeredReminders[reminder.id] = currentTime
          changed = true
          showNotificationMessage('提醒', reminder.title)
          
          // 保存到数据库历史记录
          saveReminderToDB(reminder)
          
          if (reminder.enableSound) {
            playReminderSound()
          }
          
          if (reminder.repeatType !== 'none') {
            const nextReminder = { ...reminder }
            const nextTime = new Date(reminder.time)
            
            switch (reminder.repeatType) {
              case 'daily':
                nextTime.setDate(nextTime.getDate() + 1)
                break
              case 'weekly':
                nextTime.setDate(nextTime.getDate() + 7)
                break
              case 'monthly':
                nextTime.setMonth(nextTime.getMonth() + 1)
                break
            }
            
            nextReminder.time = nextTime.toISOString()
            nextReminder.id = Date.now().toString()
            reminders.value.push(nextReminder)
          }
        }
      })
      
      if (!changed) return
      
      localStorage.setItem('triggeredReminders', JSON.stringify(currentTriggeredReminders))
      saveReminders()
      loadReminders()
    }

    const checkReminders = () => {
      triggerDueReminders(Date.now())
    }

    // 播放提醒声音
    const playReminderSound = async () => {
      try {
        // 首先尝试恢复或创建音频上下文
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        let audioContext = null;
        
        try {
          audioContext = new AudioContext();
          // 如果音频上下文处于挂起状态，需要先恢复
          if (audioContext.state === 'suspended') {
            await audioContext.resume();
          }
        } catch (contextErr) {
          console.warn('无法创建音频上下文，尝试使用用户交互方式:', contextErr);
          // 降级到使用HTML5 Audio
          throw contextErr;
        }
        
        // 创建悦耳的三音符旋律
        const playPleasantMelody = () => {
          const now = audioContext.currentTime;
          
          // 第一个音符：C5 (523.25 Hz)
          const osc1 = audioContext.createOscillator();
          const gain1 = audioContext.createGain();
          
          osc1.type = 'sine';
          osc1.frequency.value = 523.25;
          
          // 设置音量包络
          gain1.gain.setValueAtTime(0, now);
          gain1.gain.linearRampToValueAtTime(0.3, now + 0.01);
          gain1.gain.linearRampToValueAtTime(0.3, now + 0.15);
          gain1.gain.linearRampToValueAtTime(0, now + 0.2);
          
          osc1.connect(gain1);
          gain1.connect(audioContext.destination);
          
          osc1.start(now);
          osc1.stop(now + 0.2);
          
          // 第二个音符：E5 (659.25 Hz) - 延迟0.2秒播放
          setTimeout(() => {
            const osc2 = audioContext.createOscillator();
            const gain2 = audioContext.createGain();
            
            osc2.type = 'sine';
            osc2.frequency.value = 659.25;
            
            // 设置音量包络
            gain2.gain.setValueAtTime(0, audioContext.currentTime);
            gain2.gain.linearRampToValueAtTime(0.3, audioContext.currentTime + 0.01);
            gain2.gain.linearRampToValueAtTime(0.3, audioContext.currentTime + 0.15);
            gain2.gain.linearRampToValueAtTime(0, audioContext.currentTime + 0.2);
            
            osc2.connect(gain2);
            gain2.connect(audioContext.destination);
            
            osc2.start();
            osc2.stop(audioContext.currentTime + 0.2);
          }, 200);
          
          // 第三个音符：G5 (783.99 Hz) - 延迟0.4秒播放
          setTimeout(() => {
            const osc3 = audioContext.createOscillator();
            const gain3 = audioContext.createGain();
            
            osc3.type = 'sine';
            osc3.frequency.value = 783.99;
            
            // 设置音量包络
            gain3.gain.setValueAtTime(0, audioContext.currentTime);
            gain3.gain.linearRampToValueAtTime(0.3, audioContext.currentTime + 0.01);
            gain3.gain.linearRampToValueAtTime(0.3, audioContext.currentTime + 0.25);
            gain3.gain.linearRampToValueAtTime(0, audioContext.currentTime + 0.3);
            
            osc3.connect(gain3);
            gain3.connect(audioContext.destination);
            
            osc3.start();
            osc3.stop(audioContext.currentTime + 0.3);
          }, 400);
        };
        
        // 播放旋律
        playPleasantMelody();
        
        // 在播放结束后关闭音频上下文
        setTimeout(() => {
          if (audioContext && audioContext.state !== 'closed') {
            audioContext.close();
          }
        }, 2000);
        
        console.log('提醒声音已播放');
        ElMessage.success('提醒声音已播放');
      } catch (err) {
        console.error('无法播放提示音:', err);
        // 降级方案：使用简单的蜂鸣声
        try {
          const audioContext = new (window.AudioContext || window.webkitAudioContext)();
          
          // 创建简单的蜂鸣声
          const playBeep = () => {
            const oscillator = audioContext.createOscillator();
            const gainNode = audioContext.createGain();
            
            oscillator.type = 'sine';
            oscillator.frequency.value = 880; // A5
            
            // 设置音量包络
            gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
            gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);
            
            oscillator.connect(gainNode);
            gainNode.connect(audioContext.destination);
            
            oscillator.start();
            oscillator.stop(audioContext.currentTime + 0.5);
          };
          
          playBeep();
          
          // 关闭音频上下文
          setTimeout(() => {
            if (audioContext.state !== 'closed') {
              audioContext.close();
            }
          }, 1000);
          
          console.log('降级音频播放成功');
          ElMessage.success('降级音频播放成功');
        } catch (fallbackErr) {
          console.error('降级音频播放也失败了:', fallbackErr);
          ElMessage.error('音频播放失败');
        }
      }
    }

    // 处理标签页切换
    const handleTabChange = (tabName) => {
      // 立即刷新数据以确保显示最新状态
      loadReminders()
      activeTab.value = tabName
    }

    // 计算属性：即将到来的提醒
    const upcomingReminders = computed(() => {
      const now = new Date()
      return reminders.value
        .filter(r => new Date(r.time) > now)
        .sort((a, b) => new Date(a.time) - new Date(b.time))
    })

    // 计算属性：历史提醒
    const historyReminders = computed(() => {
      const now = new Date()
      return reminders.value
        .filter(r => new Date(r.time) <= now)
        .sort((a, b) => new Date(b.time) - new Date(a.time))
    })

    // 计算属性：当前显示的提醒
    const filteredReminders = computed(() => {
      return activeTab.value === 'upcoming' ? upcomingReminders.value : historyReminders.value
    })

    // 监听activeTab变化
    watch(activeTab, () => {
      // 标签页切换时刷新数据
      loadReminders()
    })

    // 清理过期的触发记录
    const cleanupTriggeredReminders = () => {
      try {
        const triggeredReminders = JSON.parse(localStorage.getItem('triggeredReminders') || '{}');
        const now = Date.now();
        const cleanedReminders = {};
        
        // 只保留24小时内的触发记录
        for (const [id, timestamp] of Object.entries(triggeredReminders)) {
          if (typeof timestamp === 'number' && (now - timestamp) < 24 * 60 * 60 * 1000) {
            cleanedReminders[id] = timestamp;
          }
        }
        
        localStorage.setItem('triggeredReminders', JSON.stringify(cleanedReminders));
      } catch (err) {
        console.error('清理触发记录失败:', err);
        // 如果清理失败，直接清除所有记录
        localStorage.removeItem('triggeredReminders');
      }
    }

    onMounted(() => {
      loadReminders()
      triggerDueReminders(Date.now())
      tickInterval = setInterval(() => {
        nowMs.value = Date.now()
        triggerDueReminders(nowMs.value)
      }, 1000)

      // 清理过期的触发记录（超过24小时的记录）
      cleanupTriggeredReminders();
    })

    // 组件卸载时
    onUnmounted(() => {
      // 清理定时器
      if (checkInterval) {
        clearInterval(checkInterval)
      }
      if (tickInterval) {
        clearInterval(tickInterval)
      }
    })

    return {
      reminders,
      activeTab,
      showAddReminderDialog,
      showViewReminderDialog,
      viewReminderData,
      editingReminder,
      formData,
      rules,
      formRef,
      showNotification,
      notificationTitle,
      notificationMessage,
      notificationType,
      upcomingReminders,
      historyReminders,
      filteredReminders,
      goBack,
      viewReminder,
      editReminder,
      deleteReminder,
      repeatReminder,
      closeDialog,
      saveReminder,
      formatTime,
      formatDateTime,
      getRepeatTypeName,
      getTimeLeft,
      reminderProgress,
      disabledDate,
      handleTabChange,
      testSound,
      playReminderSound,
      createTestReminder,
      clearTriggeredReminders,
      showTriggeredInfo,
      headerTitleStyle
    }
  }
}
</script>

<style scoped>
/* 调整为与全局一致的背景 */
.reminders-container {
  width: 100%;
  min-height: 100vh;
  padding: 30px;
  background: linear-gradient(135deg, #ff9a9e 0%, #fad0c4 99%, #fad0c4 100%);
  transition: background 0.5s ease;
  box-sizing: border-box;
  position: relative;
  overflow: hidden;
}

.reminders-container::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    45deg,
    transparent 0%,
    rgba(255, 255, 255, 0.1) 25%,
    transparent 50%,
    rgba(255, 255, 255, 0.1) 75%,
    transparent 100%
  );
  background-size: 200% 200%;
  animation: gradientShift 15s ease infinite;
  pointer-events: none;
}

.reminders-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
  padding-bottom: 15px;
  border-bottom: 1px solid rgba(29, 78, 216, 0.3);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}


.back-icon {
  cursor: pointer;
  font-size: 24px;
  color: #1d4ed8;
  transition: all 0.3s ease;
}

.back-icon:hover {
  color: #38bdf8;
  text-shadow: 0 0 8px rgba(56, 189, 248, 0.6);
}

.page-title {
  margin: 0;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: 1.5px;
  background: linear-gradient(90deg, #6a0dad, #8a2be2);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  position: relative;
  z-index: 10;
  text-shadow: 1px 1px 3px rgba(106, 13, 173, 0.3);
}

.theme-button {
  margin-right: 15px;
  background: linear-gradient(135deg, #8a2be2, #6a0dad);
  border: 2px solid rgba(255, 255, 255, 0.3);
  color: white;
  border-radius: 8px;
  padding: 12px 24px;
  font-weight: 600;
  font-size: 15px;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
  z-index: 10;
  box-shadow: 0 4px 15px rgba(138, 43, 226, 0.4), 0 4px 8px rgba(0, 0, 0, 0.1);
}

.theme-button:hover {
  background: linear-gradient(135deg, #2563eb, #6366f1);
  transform: translateY(-1px);
  box-shadow: 0 0 15px rgba(59, 130, 246, 0.5);
}

.add-button {
  display: flex;
  align-items: center;
  gap: 5px;
  background: linear-gradient(135deg, #ff6b6b, #ffa502);
  border: 2px solid rgba(255, 255, 255, 0.3);
  color: white;
  border-radius: 8px;
  padding: 12px 24px;
  font-weight: 600;
  font-size: 15px;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
  z-index: 10;
  box-shadow: 0 4px 15px rgba(255, 107, 107, 0.4), 0 4px 8px rgba(0, 0, 0, 0.1);
}

.add-button:hover {
  background: linear-gradient(135deg, #2563eb, #6366f1);
  transform: translateY(-1px);
  box-shadow: 0 0 15px rgba(59, 130, 246, 0.5);
}

.add-button::before {
  content: '';
  position: absolute;
  top: -50%;
  left: -50%;
  width: 200%;
  height: 200%;
  background: linear-gradient(
    45deg,
    transparent,
    rgba(255, 255, 255, 0.3),
    transparent
  );
  transform: rotate(45deg);
  animation: shimmer 2s infinite;
}

/* 主题设置对话框样式 */
.theme-settings-dialog .el-dialog__body {
  padding: 20px;
}

.theme-settings-content {
  padding: 20px 0;
}

.color-inputs {
  margin-bottom: 30px;
}

.color-input-group {
  margin-bottom: 20px;
}

.color-input-group label {
  display: block;
  margin-bottom: 10px;
  font-weight: 500;
  color: #333;
}

.color-input-group .el-slider {
  margin-left: 10px;
}

.color-preview {
  text-align: center;
  padding: 20px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.3);
}

.preview-label {
  font-weight: 500;
  margin-bottom: 15px;
  color: #333;
}

.preview-box {
  width: 100px;
  height: 100px;
  margin: 0 auto 15px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.3);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.preview-text {
  font-family: monospace;
  color: #666;
}

.dialog-footer {
  text-align: right;
}

@keyframes shimmer {
  0% {
    left: -100%;
    opacity: 0;
  }
  25% {
    opacity: 0.3;
  }
  75% {
    opacity: 0.3;
  }
  100% {
    left: 100%;
    opacity: 0;
  }
}

@keyframes gradientShift {
  0% {
    background-position: 0% 50%;
  }
  50% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0% 50%;
  }
}

.reminders-content {
  min-height: 400px;
}

.empty-reminders {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  text-align: center;
  color: #64748b;
  background-color: white;
  border-radius: 8px;
  border: 1px dashed rgba(148, 163, 184, 0.5);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.empty-icon {
  font-size: 64px;
  margin-bottom: 20px;
  opacity: 0.5;
  color: #60a5fa;
}

.empty-reminders p {
  margin-bottom: 20px;
  font-size: 16px;
  color: #cbd5e1;
  letter-spacing: 0.5px;
}

/* 标签页样式 */
.custom-tabs .el-tabs__header {
  margin-bottom: 20px;
}

.custom-tabs .el-tabs__nav {
  border-bottom: 1px solid rgba(255, 255, 255, 0.3);
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(10px);
  border-radius: 8px 8px 0 0;
}

.custom-tabs .el-tabs__item {
  color: #333;
  font-weight: 600;
  font-size: 16px;
  transition: all 0.3s ease;
  padding: 15px 25px;
  text-shadow: 0 1px 2px rgba(255, 255, 255, 0.8);
  letter-spacing: 0.5px;
}

.custom-tabs .el-tabs__item:hover {
  color: #666;
  text-shadow: 0 2px 4px rgba(255, 255, 255, 1);
  transform: translateY(-1px);
}

.custom-tabs .el-tabs__item.is-active {
  color: #4a4a4a;
  font-weight: 700;
  text-shadow: 0 2px 4px rgba(255, 255, 255, 1);
}

.custom-tabs .el-tabs__active-bar {
  background: linear-gradient(90deg, #ff6b6b, #ffa502);
  height: 4px;
  box-shadow: 0 0 15px rgba(255, 107, 107, 0.7);
  border-radius: 2px;
  transition: all 0.3s ease;
}

.reminders-list {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.reminder-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.5);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.1), 0 2px 8px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
  border-left: 4px solid #ff6b6b;
}

.reminder-item::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(56, 189, 248, 0.1),
    transparent
  );
  transition: all 0.5s ease;
}

.reminder-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15), 0 0 20px rgba(59, 130, 246, 0.1);
  border-color: rgba(56, 189, 248, 0.4);
  border-left-color: #2563eb;
}

.reminder-item:hover::before {
  left: 100%;
}

.reminder-item.history {
  border-color: rgba(139, 92, 246, 0.3);
  background: #f9fafb;
  opacity: 0.9;
}

.reminder-item.history:hover {
  border-color: rgba(139, 92, 246, 0.4);
  box-shadow: 0 0 20px rgba(139, 92, 246, 0.2);
}

.reminder-content {
  flex: 1;
  padding-right: 20px;
  animation: fadeInUp 0.5s ease-out;
}

.reminder-time {
  font-size: 14px;
  color: #666;
  margin-bottom: 8px;
  font-weight: 500;
  text-shadow: 0 1px 2px rgba(255, 255, 255, 0.5);
}

.reminder-title {
  font-size: 18px;
  font-weight: 700;
  color: #333;
  margin-bottom: 8px;
  text-shadow: 0 1px 2px rgba(255, 255, 255, 0.5);
  letter-spacing: 0.3px;
}

.reminder-desc {
  font-size: 15px;
  color: #555;
  margin-bottom: 12px;
  word-break: break-word;
  line-height: 1.6;
  text-shadow: 0 1px 2px rgba(255, 255, 255, 0.3);
}

@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.reminder-actions {
  display: flex;
  gap: 10px;
  margin-top: 15px;
  padding-top: 15px;
  border-top: 1px solid #e5e7eb;
}

.reminder-actions .el-button {
  background: white;
  border: 1px solid rgba(59, 130, 246, 0.3);
  color: #374151;
  transition: all 0.3s ease;
  border-radius: 6px;
  font-weight: 500;
}

.el-button {
  border-radius: 6px;
  transition: all 0.3s ease;
  font-weight: 500;
  border: 1px solid transparent;
}

.el-button--primary {
  background-color: #3b82f6;
  border-color: #3b82f6;
  box-shadow: 0 2px 4px rgba(59, 130, 246, 0.3);
}

.el-button--primary:hover {
  background-color: #2563eb;
  border-color: #2563eb;
  box-shadow: 0 4px 8px rgba(59, 130, 246, 0.4);
}

.reminder-actions .el-button:hover {
  color: #1d4ed8;
  border-color: #1d4ed8;
  box-shadow: 0 0 10px rgba(59, 130, 246, 0.3);
  background: white;
}

.reminder-actions .el-button--danger {
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.3);
  color: #dc2626;
}

.reminder-actions .el-button--danger:hover {
  background: rgba(239, 68, 68, 0.2);
  border-color: #fca5a5;
  color: #ef4444;
  box-shadow: 0 0 10px rgba(239, 68, 68, 0.3);
}

.reminder-timer {
  position: relative;
  width: 100px;
  height: 100px;
}

.timer-circle {
  position: relative;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: conic-gradient(#3b82f6 var(--progress, 0%), #f0f9ff 0%);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 10px rgba(59, 130, 246, 0.2);
}

.timer-circle::after {
  content: '';
  position: absolute;
  width: 80%;
  height: 80%;
  border-radius: 50%;
  background: #fff;
}

.time-left {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  font-size: 14px;
  color: #1d4ed8;
  font-weight: 600;
  text-align: center;
  z-index: 1;
  text-shadow: 0 0 5px rgba(59, 130, 246, 0.2);
}

.reminder-status {
  width: 100px;
  text-align: center;
}

.reminder-status .el-tag--success {
  background: rgba(52, 211, 153, 0.1);
  border: 1px solid rgba(52, 211, 153, 0.3);
  color: #059669;
}

/* 详情页样式 */
.reminder-details {
  background: white;
  border: 1px solid rgba(29, 78, 216, 0.3);
  border-radius: 8px;
  padding: 20px;
}

.detail-item {
  display: flex;
  margin-bottom: 15px;
  align-items: flex-start;
}

.detail-label {
  font-weight: 600;
  color: #6b7280;
  width: 80px;
}

.detail-value {
  color: #1f2937;
  flex: 1;
  word-break: break-word;
  line-height: 1.5;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .reminders-container {
    padding: 20px;
    margin: 0;
    background-color: #f5f7fa;
  }
  
  .reminders-header {
    flex-direction: column;
    gap: 15px;
    text-align: center;
  }
  
  .page-title {
    font-size: 20px;
  }
  
  .reminder-item {
    flex-direction: column;
    align-items: flex-start;
    gap: 15px;
    padding: 15px;
  }
  
  .reminder-content {
    padding-right: 0;
    width: 100%;
  }
  
  .reminder-actions {
    width: 100%;
    justify-content: space-between;
  }
  
  .reminder-actions .el-button {
    flex: 1;
    margin: 0 2px;
    font-size: 12px;
  }
  
  .reminder-status {
    width: 100%;
    text-align: left;
    margin-top: 10px;
  }
  
  .reminder-timer {
    width: 80px;
    height: 80px;
    margin: 0 auto;
  }
  
  .detail-item {
    flex-direction: column;
    gap: 5px;
  }
  
  .detail-label {
    width: 100%;
    margin-bottom: 5px;
  }
}
</style>
