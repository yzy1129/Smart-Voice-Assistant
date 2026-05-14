<template>
  <div class="chat-container">
    <!-- 聊天页面顶部导航栏 -->
    <div class="chat-header">
      <div class="chat-header-top">
        <div class="title-section">
          <el-icon class="title-icon"><ChatDotRound /></el-icon>
          <h1>{{ botDisplayName }}</h1>
        </div>
        <div class="header-controls">
          <el-button @click="showConversationList = true" class="history-button" size="small">
            <el-icon><Clock /></el-icon>
            历史对话
          </el-button>
          <el-button @click="createNewConversation" class="new-conversation-button" size="small">
            <el-icon><ChatDotRound /></el-icon>
            新对话
          </el-button>
          <!-- 添加语音播放/静音切换按钮 -->
          <el-tooltip :content="autoPlayResponse ? '当前为语音播放模式，点击可静音' : '当前为静音模式，点击可播放语音'" placement="bottom">
            <el-button 
              @click="toggleAutoPlay" 
              class="voice-toggle-button" 
              size="small"
              :type="autoPlayResponse ? 'success' : 'info'"
            >
              <el-icon v-if="autoPlayResponse"><VideoPlay /></el-icon>
              <el-icon v-else><VideoPause /></el-icon>
              <span>{{ !isMobile ? (autoPlayResponse ? '语音播放' : '静音') : '' }}</span>
            </el-button>
          </el-tooltip>
          <!-- 添加主题颜色设置按钮 -->
          <el-button @click="openThemeSettings" class="settings-button" size="small">
            <el-icon><Brush /></el-icon>
            主题设置
          </el-button>
          <el-button @click="goToSettings" class="settings-button" size="small">
            <el-icon><Setting /></el-icon>
            设置
          </el-button>
        </div>
      </div>
      
      <div class="mode-switch">
        <span class="mode-label">工作模式:</span>
        <el-button 
          :class="['mode-btn', { active: currentMode === 'online' }]"
          @click="switchMode('online')"
        >
          在线模式
        </el-button>
        <el-button 
          :class="['mode-btn', { active: currentMode === 'offline' }]"
          @click="switchMode('offline')"
        >
          离线模式
        </el-button>
        <div class="status-info" :class="currentMode">
          <el-icon v-if="currentMode === 'online'"><SuccessFilled /></el-icon>
          <el-icon v-else><CircleCloseFilled /></el-icon>
          <span>{{ currentMode === 'online' ? '在线' : '离线' }}</span>
        </div>
        <div class="theme-info">
          <el-icon><Brush /></el-icon>
          <span>主题: {{ currentTheme }}</span>
        </div>
        <div class="time-info">
          <el-icon><Clock /></el-icon>
          <span>{{ currentTime }}</span>
        </div>
      </div>
    </div>

    <!-- 主题颜色设置对话框 -->
    <el-dialog
      v-model="showThemeSettings"
      title="主题颜色设置"
      width="500px"
      class="theme-settings-dialog"
      :before-close="handleThemeDialogBeforeClose"
    >
      <div class="theme-settings-content">
        <div class="color-inputs">
          <div class="color-input-group">
            <label>红色 (R):</label>
            <el-slider 
              v-model="themeColor.r" 
              :min="0" 
              :max="255" 
              show-input
              @input="updateThemePreview"
            ></el-slider>
          </div>
          
          <div class="color-input-group">
            <label>绿色 (G):</label>
            <el-slider 
              v-model="themeColor.g" 
              :min="0" 
              :max="255" 
              show-input
              @input="updateThemePreview"
            ></el-slider>
          </div>
          
          <div class="color-input-group">
            <label>蓝色 (B):</label>
            <el-slider 
              v-model="themeColor.b" 
              :min="0" 
              :max="255" 
              show-input
              @input="updateThemePreview"
            ></el-slider>
          </div>
        </div>
        
        <div class="color-preview">
          <div class="preview-label">颜色预览:</div>
          <div 
            class="preview-box" 
            :style="{ backgroundColor: `rgb(${themeColor.r}, ${themeColor.g}, ${themeColor.b})` }"
          ></div>
          <div class="preview-text">RGB({{ themeColor.r }}, {{ themeColor.g }}, {{ themeColor.b }})</div>
        </div>
      </div>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="cancelThemeSettings">取消</el-button>
          <el-button type="warning" @click="resetThemeColor">重置默认</el-button>
          <el-button type="primary" @click="saveThemeColor">保存</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 历史对话列表对话框 -->
    <el-dialog
      v-model="showConversationList"
      title="历史对话"
      width="600px"
      class="conversation-list-dialog"
      @open="loadConversations"
    >
      <div class="conversation-list-content">
        <div v-if="loadingConversations" class="loading-state">
          <el-icon class="loading-icon"><Loading /></el-icon>
          <span>加载中...</span>
        </div>
        <div v-else-if="conversations.length === 0" class="empty-state">
          <el-icon class="empty-icon"><ChatDotRound /></el-icon>
          <p>暂无历史对话</p>
          <el-button type="primary" @click="createNewConversation">创建新对话</el-button>
        </div>
        <div v-else class="conversation-list">
          <div
            v-for="conv in conversations"
            :key="conv.id"
            class="conversation-item"
            :class="{ active: currentConversationId === conv.id }"
            @click="selectConversation(conv.id)"
          >
            <div class="conversation-info">
              <div class="conversation-title">{{ conv.title }}</div>
              <div class="conversation-time">{{ formatConversationTime(conv.created_at) }}</div>
            </div>
            <div class="conversation-actions">
              <el-button
                type="danger"
                size="small"
                circle
                @click.stop="deleteConversation(conv.id)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 消息区域 -->
  <div class="messages glass-effect" ref="messagesContainer">
    <!-- 科技感背景装饰 -->
    <div class="tech-bg">
        <div class="tech-grid" :style="{ '--grid-color': 'rgba(var(--theme-rgb), 0.18)' }"></div>
        <div class="tech-lines" :style="{ '--line-color': 'rgba(var(--theme-rgb), 0.06)' }"></div>
        <div class="tech-particles" :style="{ '--theme-color': 'var(--primary-color)' }"></div>
      </div>

      <!-- 欢迎消息 -->
      <div class="welcome-message">
        <div class="welcome-icon" :style="{ '--theme-color': currentTheme }">
          <div class="pulse-animation"></div>
          <el-icon name="Bot"></el-icon>
        </div>
        <div class="welcome-text">
          <h2>{{ botDisplayName }}已就绪</h2>
          <p>你可以通过文本或语音与我交互</p>
          <div class="connection-status" :class="currentMode">
            <el-icon :name="currentMode === 'online' ? 'Check' : 'Close'"></el-icon>
            <span>{{ currentMode === 'online' ? '已连接到云端' : '离线模式运行' }}</span>
          </div>
        </div>
      </div>

      <!-- 消息列表 -->
      <div 
        v-for="(msg, index) in messages" 
        :key="index" 
        class="message-wrapper"
        :class="msg.isBot ? 'bot' : 'user'"
      >
        <div class="avatar" :style="{ backgroundColor: msg.isBot ? '#475569' : currentTheme }">
          <img
            v-if="msg.isBot ? botAvatarSrc : userAvatarSrc"
            :src="msg.isBot ? botAvatarSrc : userAvatarSrc"
            :alt="msg.isBot ? '机器人头像' : '用户头像'"
            class="avatar-image"
            @error="handleAvatarError(msg.isBot)"
          />
          <img v-else-if="msg.isBot" :src="defaultBotAvatarSrc" alt="默认机器人头像" class="avatar-image" />
          <img v-else :src="defaultUserAvatarSrc" alt="默认用户头像" class="avatar-image" />
        </div>
        <div class="message-body">
          <div class="sender-name">{{ msg.isBot ? botDisplayName : userDisplayName }}</div>
          <div class="message" :class="msg.isBot ? 'bot' : 'user'">
            <div v-if="!msg.isBot && msg.inputType === 'voice'" class="voice-message-card">
              <button
                type="button"
                class="voice-playback-button"
                :class="{ playing: isPlayingVoiceMessage(msg) }"
                @click.stop="toggleVoiceMessagePlayback(msg)"
                :title="hasVoiceAudio(msg) ? '播放语音' : '未找到语音文件'"
                :aria-label="isPlayingVoiceMessage(msg) ? '暂停语音' : '播放语音'"
              >
                <el-icon v-if="isPlayingVoiceMessage(msg)"><VideoPause /></el-icon>
                <el-icon v-else><VideoPlay /></el-icon>
              </button>
              <div class="voice-message-main">
                <div class="voice-message-meta">
                  <span class="voice-message-type">
                    <el-icon><Microphone /></el-icon>
                    语音消息
                  </span>
                  <span v-if="msg.durationMs" class="voice-message-duration">{{ formatVoiceDuration(msg.durationMs) }}</span>
                </div>
                <div class="voice-transcript">
                  <span class="voice-transcript-label">转文字</span>
                  <span class="voice-transcript-text">{{ msg.content || msg.transcript || '正在识别语音...' }}</span>
                </div>
              </div>
            </div>
            <div v-else class="message-content">{{ msg.content }}</div>
            <div v-if="msg.isBot && msg.status === 'loading'" class="message-loading">
              <el-icon class="loading-icon" name="Loading"></el-icon>
            </div>
            <div class="message-time">{{ new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) }}</div>
          </div>
        </div>
      </div>

      <div v-if="isRecording" class="voice-recognition-wrapper">
        <div class="voice-recognition-bubble" :style="{ '--theme-color': currentTheme }">
          <div class="voice-icon">
            <div class="voice-wave">
              <span></span>
              <span></span>
              <span></span>
              <span></span>
              <span></span>
            </div>
          </div>
          <div class="voice-text">
            <div class="voice-text-label">正在识别...</div>
            <div class="voice-text-content">{{ recognizedText || '[请说话...]' }}</div>
          </div>
          <div v-if="inputQualityLabel" class="voice-quality">
            <span class="voice-quality-label">{{ inputQualityLabel }}</span>
            <span v-if="inputQualityTip" class="voice-quality-tip">{{ inputQualityTip }}</span>
          </div>
          <el-button 
            class="stop-record-button" 
            @click="stopVoiceRecording"
            :style="{ backgroundColor: '#ef4444' }"
          >
            <el-icon name="Stop"></el-icon>
          </el-button>
        </div>
      </div>
    </div>
    
    <!-- 输入区域 -->
    <div class="modern-input-area">
      <!-- 文本输入区 -->
      <div class="input-container">
        <el-input
          v-model="inputText"
          @keyup.enter="sendMessage"
          placeholder="输入消息或点击麦克风语音输入..."
          :rows="2"
          type="textarea"
          class="modern-textarea"
          :style="{ 
            '--input-border': 'rgba(var(--theme-rgb), 0.18)',
            '--input-focus': 'var(--primary-color)'
          }"
        ></el-input>
        
        <!-- 输入工具栏 - 独立于输入框 -->
        <div class="modern-toolbar">
          <!-- 左侧按钮区 -->
          <div class="toolbar-left">
            <!-- 高级语音输入组件 -->
            <div class="advanced-voice-input">
              <el-tooltip 
                effect="dark" 
                :content="isRecording ? '停止录音' : '开始语音输入'" 
                placement="top"
              >
                <div 
                  class="voice-button-container"
                  :class="{ 'recording': isRecording, 'pulse': isRecording }"
                  @click="toggleVoiceRecording"
                  :style="{ 
                    '--theme-color': 'var(--primary-color)',
                    '--recording-color': '#ef4444'
                  }"
                >
                  <div class="voice-button-inner">
                    <el-icon v-if="!isRecording" name="Microphone" class="voice-icon"></el-icon>
                    <el-icon v-else name="Stop" class="voice-icon"></el-icon>
                  </div>
                  <div class="voice-ripple"></div>
                  <div class="voice-wave" v-if="isRecording">
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                </div>
              </el-tooltip>
              
              <!-- 录音状态指示器 -->
              <div 
                v-if="isRecording" 
                class="recording-status"
                :style="{ borderColor: currentTheme }"
              >
                <div class="recording-dot"></div>
                <span class="recording-time">{{ formatTime(recordingTime) }}</span>
                <span class="recording-text">正在录音...</span>
              </div>
              
              <!-- 语音输入提示 -->
              <div class="voice-input-hint" v-if="!isRecording">
                <el-icon name="Microphone" class="hint-icon"></el-icon>
                <span class="hint-text">点击开始语音输入</span>
              </div>
              
              <div class="voice-mode-toggle">
                <span class="voice-mode-label">语音发送</span>
                <el-radio-group v-model="voiceSendMode" size="small" class="voice-mode-group">
                  <el-radio-button label="auto">自动</el-radio-button>
                  <el-radio-button label="manual">手动</el-radio-button>
                </el-radio-group>
              </div>
            </div>
          </div>
          
          <!-- 右侧元素区 -->
          <div class="toolbar-right">
            <div class="input-stats">
              <el-tooltip effect="dark" content="当前输入字符数 / 最大字符数" placement="top">
                <span class="char-count">{{ inputText.length }}/500</span>
              </el-tooltip>
              <el-tooltip effect="dark" content="清空输入内容" placement="top">
                <span 
                  v-if="inputText.length > 0" 
                  @click="clearInput" 
                  class="clear-button"
                >
                  <el-icon name="Delete"></el-icon>
                  清空
                </span>
              </el-tooltip>
            </div>
            
            <el-tooltip effect="dark" content="重新发送上一次语音" placement="top">
              <el-button
                v-if="canRetryVoice && !isRecording"
                class="retry-voice-button"
                size="small"
                @click="retryLastVoice"
              >
                重试语音
              </el-button>
            </el-tooltip>
            
            <!-- 发送按钮 - 移动到右侧，更符合用户习惯 -->
            <el-tooltip effect="dark" content="发送消息" placement="top">
              <el-button 
                class="modern-send-button"
                @click="sendMessage"
                :disabled="!inputText.trim()"
                :style="{ 
                  backgroundColor: inputText.trim() ? currentTheme : '#ccc',
                  cursor: inputText.trim() ? 'pointer' : 'not-allowed'
                }"
              >
                <el-icon name="PaperPlane" style="margin-right: 6px;"></el-icon>
                <span>{{ !isMobile ? '发送' : '' }}</span>
              </el-button>
            </el-tooltip>
            
            <el-tooltip effect="dark" :content="currentMode === 'online' ? '当前为在线模式' : '当前为离线模式'" placement="top">
              <div class="connection-status" :class="currentMode">
                <el-icon :name="currentMode === 'online' ? 'Link' : 'LinkOff'"></el-icon>
                <span>{{ currentMode === 'online' ? '在线' : '离线' }}</span>
              </div>
            </el-tooltip>
          </div>
        </div>
      </div>
    </div>

    <!-- 通知气泡组件 -->
    <transition name="notification-fade">
      <div 
        v-if="notification.show" 
        class="notification"
        :class="notification.type"
      >
        <div class="notification-content">
          <el-icon :name="notification.icon || 'SuccessFilled'"></el-icon>
          <span>{{ notification.message }}</span>
        </div>
      </div>
    </transition>
  </div>
</template>

<script>
import { ref, computed, onMounted, onUnmounted, inject, nextTick, watch } from 'vue'
import { useRouter } from 'vue-router'
import { setAppMode, getAppMode, getIsOnline, updateOnlineStatus, voiceChat, textChat, streamTextChat, knowledgeBaseApi, getUserId, synthesizeVoice, authApi, subscribeAuthState, getBotAvatarMeta, getBotProfile, appendCacheParam, conversationApi } from '../utils/api.js'
import { startRecording, stopRecording, checkMicrophonePermission, audioToFormData } from '../utils/audioUtils'
import { ChatDotRound, Setting, Brush, SuccessFilled, CircleCloseFilled, Clock, Delete, Loading, VideoPlay, VideoPause, Microphone } from '@element-plus/icons-vue'

export default {
  name: 'ChatView',
  components: {
    ChatDotRound,
    Setting,
    Brush,
    SuccessFilled,
    CircleCloseFilled,
    Clock,
    Delete,
    Loading,
    VideoPlay,
    VideoPause,
    Microphone
  },
  setup() {
    const router = useRouter()
    const messages = ref([
      {
        content: '您好！我是您的智能语音助手', 
        isBot: true,
        status: 'sent',
        id: Date.now()
      }
    ])
    const inputText = ref('')
    const messagesContainer = ref(null)
    const currentMode = ref('online')
    const isOnline = ref(true)
    const isRecording = ref(false)
    const recordingData = ref(null)
    const recordingTime = ref(0)
    const recordingTimer = ref(null)
    const currentTime = ref('')
    const inputRef = ref(null)
    const recognizedText = ref('')
    const lastVoiceCapture = ref(null)
    const lastVoiceStatus = ref('idle')
    const pendingVoiceMessage = ref(null)
    const playingVoiceMessageId = ref(null)
    const inputQuality = ref(null)
    const inputQualityTip = ref('')
    const inputQualityLabel = computed(() => {
      if (!inputQuality.value) return ''
      if (inputQuality.value === 'high') return '识别质量：高'
      if (inputQuality.value === 'medium') return '识别质量：中'
      if (inputQuality.value === 'low') return '识别质量：低'
      return '识别质量：未知'
    })
    const canRetryVoice = computed(() => !!lastVoiceCapture.value && lastVoiceStatus.value === 'failed')
    const autoPlayResponse = ref(true)
    const voiceVolume = ref(80)
    const voiceSpeed = ref(1.0)
    const voiceGender = ref('female')
    const voiceSensitivity = ref(5)
    const soundEnabled = ref(true)
    const speechEngine = ref('whisper')
    const voiceSendMode = ref('auto')
    const whisperBeamSize = ref(1)
    const whisperDevice = ref('auto')
    
    // 主题颜色设置相关
    const showThemeSettings = ref(false)
    const themeColor = ref({
      r: 0,
      g: 168,
      b: 255
    })
    const themeSnapshot = ref({ r: 0, g: 255, b: 255 })
    const themeDialogAction = ref('cancel')
    
    // 通知状态
    const notification = ref({
      show: false,
      message: '',
      type: 'success',
      icon: 'SuccessFilled'
    })
    
    // 注入全局状态
    const appMode = inject('appMode', ref('online'))
    const injectedThemeRgb = inject('themeRgb', ref({ r: 0, g: 255, b: 255 }))
    const injectedSetThemeRgb = inject('setThemeRgb', null)
    const currentTheme = inject('currentTheme', ref('#00ffff'))
    const enableAnimations = ref(true)
    const isMobile = ref(window.innerWidth <= 768)
    const isDarkMode = ref(false)
    const userAvatarUrl = ref('')
    const userAvatarUpdatedAt = ref('')
    const userAvatarBroken = ref(false)
    const userDisplayName = ref('用户')
    const botAvatarUrl = ref('')
    const botAvatarUpdatedAt = ref('')
    const botAvatarBroken = ref(false)
    const botDisplayName = ref('智能语音助手')
    
    const defaultUserAvatarSrc = computed(() => {
      return appendCacheParam('/assets/avatars/users/default.svg', 'default')
    })

    const defaultBotAvatarSrc = computed(() => {
      return appendCacheParam('/assets/avatars/bots/default.svg', 'default')
    })

    const userAvatarSrc = computed(() => {
      if (userAvatarBroken.value) return ''
      return appendCacheParam(userAvatarUrl.value, userAvatarUpdatedAt.value || userAvatarUrl.value)
    })

    const botAvatarSrc = computed(() => {
      if (botAvatarBroken.value) return ''
      return appendCacheParam(botAvatarUrl.value, botAvatarUpdatedAt.value || botAvatarUrl.value)
    })
    
    const conversations = ref([])
    const currentConversationId = ref(null)
    const showConversationList = ref(false)
    const loadingConversations = ref(false)

    let statusCheckInterval = null
    let timeInterval = null
    let avatarPollInterval = null
    let botAvatarPollInterval = null
    let unsubscribeAuthState = null
    let recordingStartedAtMs = 0
    let speechRecognizer = null
    let speechRecognitionResolved = false
    let silenceMonitorStop = null
    let whisperPreviewRecognizer = null
    let whisperPreviewFinalTranscript = ''
    let whisperPreviewInterimTranscript = ''
    let lastOnlineStatusCheckedAt = 0

    const resetWhisperPreviewTranscript = () => {
      whisperPreviewFinalTranscript = ''
      whisperPreviewInterimTranscript = ''
    }

    const getWhisperPreviewTranscript = () => {
      return `${whisperPreviewFinalTranscript}${whisperPreviewInterimTranscript}`
        .replace(/\s+/g, ' ')
        .trim()
    }

    const refreshOnlineStatusCached = async () => {
      await updateOnlineStatus()
      isOnline.value = getIsOnline()
      lastOnlineStatusCheckedAt = Date.now()
      return isOnline.value
    }

    const handleAvatarError = (isBot) => {
      if (isBot) {
        botAvatarBroken.value = true
      } else {
        userAvatarBroken.value = true
      }
    }

    const syncUserAvatarFromAuth = (state) => {
      const nextUser = state && state.user ? state.user : null
      const nextUrl = nextUser && typeof nextUser.avatar_url === 'string' ? nextUser.avatar_url : ''
      const nextUpdatedAt = nextUser && nextUser.updated_at ? String(nextUser.updated_at) : ''
      const nextNickname = nextUser && typeof nextUser.nickname === 'string' ? nextUser.nickname.trim() : ''
      const nextId = nextUser && typeof nextUser.id === 'string' ? nextUser.id.trim() : ''
      const nextName = nextNickname || nextId || '用户'
      if (nextUrl !== userAvatarUrl.value) {
        userAvatarBroken.value = false
      }
      userAvatarUrl.value = nextUrl
      userAvatarUpdatedAt.value = nextUpdatedAt
      userDisplayName.value = nextName
    }

    const refreshUserProfileSilently = async () => {
      try {
        await authApi.getProfile()
      } catch {
      }
    }

    const refreshBotAvatarMetaSilently = async () => {
      try {
        const data = await getBotAvatarMeta()
        const nextUrl = data && typeof data.avatar_url === 'string' ? data.avatar_url : ''
        const nextUpdatedAt = data && data.updated_at ? String(data.updated_at) : ''
        if (nextUrl !== botAvatarUrl.value) {
          botAvatarBroken.value = false
        }
        botAvatarUrl.value = nextUrl
        botAvatarUpdatedAt.value = nextUpdatedAt
      } catch {
      }
    }

    const refreshBotProfileSilently = async () => {
      try {
        const data = await getBotProfile()
        const nextBot = data && data.bot ? data.bot : null
        const nextName = nextBot && typeof nextBot.name === 'string' ? nextBot.name.trim() : ''
        if (nextName) {
          botDisplayName.value = nextName
        }
      } catch {
      }
    }

    const stopAvatarPolling = () => {
      if (avatarPollInterval) {
        clearInterval(avatarPollInterval)
        avatarPollInterval = null
      }
      if (botAvatarPollInterval) {
        clearInterval(botAvatarPollInterval)
        botAvatarPollInterval = null
      }
    }

    const startAvatarPolling = () => {
      if (avatarPollInterval || botAvatarPollInterval) return
      avatarPollInterval = setInterval(refreshUserProfileSilently, 15000)
      botAvatarPollInterval = setInterval(refreshBotAvatarMetaSilently, 30000)
    }
    
    const loadConversations = async () => {
      if (currentMode.value !== 'online') {
        showNotification('离线模式下无法加载对话列表', 'warning', 'WarningFilled')
        return
      }
      await refreshOnlineStatusCached()
      if (!isOnline.value) {
        showNotification('后端连接不可用，无法加载对话列表', 'warning', 'WarningFilled')
        return
      }
      if (!isOnline.value) {
        showNotification('后端不可用，当前无法进行语音识别。', 'warning', 'WarningFilled')
        return
        showNotification('离线模式下无法加载对话列表', 'warning', 'WarningFilled')
        return
      }
      loadingConversations.value = true
      try {
        const response = await conversationApi.getConversations()
        if (response.success && response.conversations) {
          conversations.value = response.conversations
        } else {
          showNotification(response.message || '加载对话列表失败', 'error', 'ErrorFilled')
        }
      } catch (error) {
        console.error('加载对话列表失败:', error)
        showNotification('加载对话列表失败', 'error', 'ErrorFilled')
      } finally {
        loadingConversations.value = false
      }
    }
    
    const createNewConversation = async () => {
      if (currentMode.value !== 'online') {
        showNotification('离线模式下无法创建新对话', 'warning', 'WarningFilled')
        return
      }
      try {
        const response = await conversationApi.createConversation()
        if (response.success && response.conversation) {
          currentConversationId.value = response.conversation.id
          localStorage.setItem('currentConversationId', response.conversation.id)
          messages.value = []
          await loadConversations()
          showNotification('新对话已创建', 'success', 'SuccessFilled')
        } else {
          showNotification(response.message || '创建对话失败', 'error', 'ErrorFilled')
        }
      } catch (error) {
        console.error('创建对话失败:', error)
        showNotification('创建对话失败', 'error', 'ErrorFilled')
      }
    }
    
    const selectConversation = async (conversationId) => {
      if (currentMode.value !== 'online') {
        showNotification('离线模式下无法切换对话', 'warning', 'WarningFilled')
        return
      }
      try {
        const response = await conversationApi.getConversation(conversationId)
        if (response.success && response.conversation && response.messages) {
          currentConversationId.value = conversationId
          localStorage.setItem('currentConversationId', conversationId)
          appendConversationMessages(response.messages)
          showConversationList.value = false
          scrollToBottom()
        } else {
          showNotification(response.message || '加载对话详情失败', 'error', 'ErrorFilled')
        }
      } catch (error) {
        console.error('加载对话详情失败:', error)
        showNotification('加载对话详情失败', 'error', 'ErrorFilled')
      }
    }
    
    const deleteConversation = async (conversationId) => {
      if (currentMode.value !== 'online') {
        showNotification('离线模式下无法删除对话', 'warning', 'WarningFilled')
        return
      }
      try {
        const response = await conversationApi.deleteConversation(conversationId)
        if (response.success) {
          if (currentConversationId.value === conversationId) {
            currentConversationId.value = null
            messages.value = [
              {
                content: '您好！我是您的智能语音助手', 
                isBot: true,
                status: 'sent',
                id: Date.now()
              }
            ]
          }
          await loadConversations()
          showNotification('对话已删除', 'success', 'SuccessFilled')
        } else {
          showNotification(response.message || '删除对话失败', 'error', 'ErrorFilled')
        }
      } catch (error) {
        console.error('删除对话失败:', error)
        showNotification('删除对话失败', 'error', 'ErrorFilled')
      }
    }
    
    const formatConversationTime = (timeStr) => {
      const date = new Date(timeStr)
      const now = new Date()
      const diff = now - date
      const minutes = Math.floor(diff / 60000)
      const hours = Math.floor(diff / 3600000)
      const days = Math.floor(diff / 86400000)
      
      if (minutes < 1) return '刚刚'
      if (minutes < 60) return `${minutes}分钟前`
      if (hours < 24) return `${hours}小时前`
      if (days < 7) return `${days}天前`
      return date.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' })
    }
    
    // 监听窗口大小变化
    const handleResize = () => {
      isMobile.value = window.innerWidth <= 768
    }

    const playPromptTone = async (type) => {
      if (!soundEnabled.value) return
      const AudioContextCtor = window.AudioContext || window.webkitAudioContext
      if (!AudioContextCtor) return
      try {
        const context = new AudioContextCtor()
        const oscillator = context.createOscillator()
        const gain = context.createGain()
        oscillator.type = 'sine'
        oscillator.frequency.value = type === 'start' ? 880 : 660
        gain.gain.value = 0.0001
        oscillator.connect(gain)
        gain.connect(context.destination)
        const now = context.currentTime
        gain.gain.setValueAtTime(0.0001, now)
        gain.gain.exponentialRampToValueAtTime(0.06, now + 0.01)
        gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.12)
        oscillator.start(now)
        oscillator.stop(now + 0.14)
        oscillator.addEventListener('ended', () => {
          try {
            context.close()
          } catch {
          }
        })
      } catch {
      }
    }

    const startSilenceMonitor = (recording) => {
      const audioContext = recording?.audioContext
      const stream = recording?.stream
      if (!audioContext || !stream || typeof audioContext.createAnalyser !== 'function') return () => {}
      try {
        const analyser = audioContext.createAnalyser()
        analyser.fftSize = 2048
        const source = audioContext.createMediaStreamSource(stream)
        source.connect(analyser)
        const buffer = new Uint8Array(analyser.fftSize)
        const sensitivity = Math.max(1, Math.min(10, Number(voiceSensitivity.value) || 5))
        const threshold = 0.02 - (sensitivity - 1) * 0.0015
        const silenceMs = 3000
        let heardSpeech = false
        let silenceStart = 0
        let stopped = false
        const tick = () => {
          if (stopped || !isRecording.value) return
          analyser.getByteTimeDomainData(buffer)
          let sum = 0
          for (let i = 0; i < buffer.length; i++) {
            const v = (buffer[i] - 128) / 128
            sum += v * v
          }
          const rms = Math.sqrt(sum / buffer.length)
          const now = Date.now()
          if (rms > threshold) {
            heardSpeech = true
            silenceStart = 0
          } else if (heardSpeech) {
            if (!silenceStart) silenceStart = now
            if (now - silenceStart >= silenceMs && now - recordingStartedAtMs >= 1200) {
              stopVoiceRecording()
              return
            }
          }
          requestAnimationFrame(tick)
        }
        requestAnimationFrame(tick)
        return () => {
          stopped = true
          try {
            source.disconnect()
          } catch {
          }
          try {
            analyser.disconnect()
          } catch {
          }
        }
      } catch {
        return () => {}
      }
    }

    const createSpeechRecognition = ({ continuous = false, interimResults = true } = {}) => {
      // 增强的浏览器语音识别检测和支持
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition || window.mozSpeechRecognition || window.msSpeechRecognition
      
      if (!SpeechRecognition) {
        console.warn('浏览器不支持SpeechRecognition API')
        return null
      }
      
      try {
        const recognizer = new SpeechRecognition()
        recognizer.lang = 'zh-CN'
        recognizer.interimResults = interimResults
        recognizer.continuous = continuous
        recognizer.maxAlternatives = 1
        return recognizer
        
        // 添加错误处理
        recognizer.onerror = (event) => {
          console.error('语音识别错误:', event.error)
          showNotification(`语音识别错误: ${event.error}`, 'error', 'ErrorFilled')
        }
        
        recognizer.onnomatch = () => {
          console.warn('未识别到语音')
          showNotification('未识别到语音，请重新尝试', 'warning', 'WarningFilled')
        }
        
        return recognizer
      } catch (error) {
        console.error('创建语音识别实例失败:', error)
        return null
      }
    }

    const clampByte = (value) => {
      const n = Number(value)
      if (!Number.isFinite(n)) return 0
      return Math.max(0, Math.min(255, Math.round(n)))
    }

    const applyThemePreview = (rgb) => {
      const next = { r: clampByte(rgb?.r), g: clampByte(rgb?.g), b: clampByte(rgb?.b) }
      if (typeof injectedSetThemeRgb === 'function') {
        injectedSetThemeRgb(next, { persist: false, emit: false })
        return
      }
      const color = `rgb(${next.r}, ${next.g}, ${next.b})`
      document.documentElement.style.setProperty('--primary-color', color)
      document.documentElement.style.setProperty('--theme-color', color)
      document.documentElement.style.setProperty('--accent-color', color)
      document.documentElement.style.setProperty('--theme-rgb', `${next.r}, ${next.g}, ${next.b}`)
    }

    const openThemeSettings = () => {
      const snapshot = injectedThemeRgb?.value || { r: 0, g: 255, b: 255 }
      themeSnapshot.value = { r: clampByte(snapshot.r), g: clampByte(snapshot.g), b: clampByte(snapshot.b) }
      themeColor.value = { ...themeSnapshot.value }
      themeDialogAction.value = 'cancel'
      showThemeSettings.value = true
      applyThemePreview(themeColor.value)
    }

    const cancelThemeSettings = () => {
      themeDialogAction.value = 'cancel'
      showThemeSettings.value = false
    }

    const handleThemeDialogBeforeClose = (done) => {
      if (themeDialogAction.value !== 'save') {
        applyThemePreview(themeSnapshot.value)
      }
      themeDialogAction.value = 'cancel'
      done()
    }

    const updateThemePreview = () => {
      applyThemePreview(themeColor.value)
    }

    const saveThemeColor = () => {
      const rgb = { r: clampByte(themeColor.value.r), g: clampByte(themeColor.value.g), b: clampByte(themeColor.value.b) }
      themeDialogAction.value = 'save'
      if (typeof injectedSetThemeRgb === 'function') {
        injectedSetThemeRgb(rgb, { persist: true, emit: true })
      } else {
        window.dispatchEvent(new CustomEvent('appThemeChanged', { detail: rgb }))
      }
      showThemeSettings.value = false
      ElMessage.success('主题颜色已保存')
    }

    const resetThemeColor = () => {
      const rgb = { r: 0, g: 255, b: 255 }
      themeDialogAction.value = 'save'
      themeColor.value = { ...rgb }
      if (typeof injectedSetThemeRgb === 'function') {
        injectedSetThemeRgb(rgb, { persist: true, emit: true })
      } else {
        window.dispatchEvent(new CustomEvent('appThemeChanged', { detail: rgb }))
      }
      ElMessage.success('主题颜色已重置')
    }
    
    const toggleAutoPlay = () => {
      autoPlayResponse.value = !autoPlayResponse.value
      saveAppSettingsToStorage()
      showNotification(autoPlayResponse.value ? '已开启语音播放' : '已开启静音模式', 'success', 'SuccessFilled')
    }

    const saveAppSettingsToStorage = () => {
      const settings = {
        autoPlayResponse: autoPlayResponse.value,
        voiceVolume: voiceVolume.value,
        voiceSpeed: voiceSpeed.value,
        voiceGender: voiceGender.value,
        voiceSensitivity: voiceSensitivity.value,
        soundEnabled: soundEnabled.value,
        speechEngine: speechEngine.value,
        whisperBeamSize: whisperBeamSize.value,
        whisperDevice: whisperDevice.value
      }
      localStorage.setItem('appSettings', JSON.stringify(settings))
    }
    
    // 跳转到设置页面
    const goToSettings = () => {
      router.push('/settings')
    }
    
    // 显示通知
    const showNotification = (message, type = 'success', icon = 'SuccessFilled') => {
      notification.value = {
        show: true,
        message,
        type,
        icon
      }
      
      setTimeout(() => {
        notification.value.show = false
      }, 3000)
    }

    let activeAudio = null
    let activeVoiceMessageAudio = null
    const voiceObjectUrls = new Set()

    const buildAudioUrl = (rawUrl) => {
      const value = typeof rawUrl === 'string' ? rawUrl.trim() : ''
      if (!value) return ''
      if (
        value.startsWith('/api/audio/') ||
        value.startsWith('blob:') ||
        value.startsWith('data:audio/') ||
        value.startsWith('http://') ||
        value.startsWith('https://')
      ) {
        return value
      }
      return `/api/audio/${encodeURIComponent(value)}`
    }

    const createVoiceObjectUrl = (audioCapture) => {
      const blob = audioCapture?.blob
      if (!(blob instanceof Blob)) return ''
      const url = URL.createObjectURL(blob)
      voiceObjectUrls.add(url)
      return url
    }

    const revokeVoiceObjectUrl = (url) => {
      if (!url || !voiceObjectUrls.has(url)) return
      URL.revokeObjectURL(url)
      voiceObjectUrls.delete(url)
    }

    const releaseVoiceMessageAudio = (msg) => {
      if (!msg) return
      const localUrls = [msg.localAudioUrl, msg.fallbackAudioUrl]
      if (msg.isLocalAudio) localUrls.push(msg.audioUrl)
      localUrls.forEach(revokeVoiceObjectUrl)
      msg.localAudioUrl = ''
      msg.fallbackAudioUrl = ''
      msg.isLocalAudio = false
    }

    const releaseAllVoiceObjectUrls = () => {
      for (const url of voiceObjectUrls) {
        URL.revokeObjectURL(url)
      }
      voiceObjectUrls.clear()
    }

    const stopVoiceMessagePlayback = () => {
      if (activeVoiceMessageAudio) {
        try {
          activeVoiceMessageAudio.pause()
          activeVoiceMessageAudio.currentTime = 0
        } catch {
        }
      }
      activeVoiceMessageAudio = null
      playingVoiceMessageId.value = null
    }

    const isPlayingVoiceMessage = (msg) => {
      return !!msg && playingVoiceMessageId.value === msg.id
    }

    const resolveVoiceAudioSource = (msg) => {
      if (!msg) return ''
      return (
        buildAudioUrl(msg.audioUrl) ||
        buildAudioUrl(msg.audioPath) ||
        buildAudioUrl(msg.localAudioUrl) ||
        buildAudioUrl(msg.fallbackAudioUrl)
      )
    }

    const getVoiceAudioCandidates = (msg) => {
      if (!msg) return []
      const candidates = [
        buildAudioUrl(msg.audioUrl),
        buildAudioUrl(msg.audioPath),
        buildAudioUrl(msg.localAudioUrl),
        buildAudioUrl(msg.fallbackAudioUrl),
      ].filter(Boolean)
      return [...new Set(candidates)]
    }

    const recoverLatestVoiceAudio = (msg) => {
      if (!msg || msg.isBot || msg.inputType !== 'voice') return []
      const latestVoiceMessage = [...messages.value].reverse().find((item) => !item.isBot && item.inputType === 'voice')
      if (!latestVoiceMessage || latestVoiceMessage.id !== msg.id) return []
      if (!(lastVoiceCapture.value?.blob instanceof Blob)) return []
      const localAudioUrl = createVoiceObjectUrl(lastVoiceCapture.value)
      msg.audioUrl = localAudioUrl
      msg.localAudioUrl = localAudioUrl
      msg.fallbackAudioUrl = localAudioUrl
      msg.durationMs = msg.durationMs || lastVoiceCapture.value.durationMs || null
      msg.isLocalAudio = true
      return [localAudioUrl]
    }

    const hasVoiceAudio = (msg) => !!resolveVoiceAudioSource(msg)

    const toggleVoiceMessagePlayback = async (msg) => {
      let candidates = getVoiceAudioCandidates(msg)
      if (!candidates.length) {
        candidates = recoverLatestVoiceAudio(msg)
      }
      if (!candidates.length) {
        showNotification('暂无可播放的语音', 'warning', 'WarningFilled')
        return
      }
      if (isPlayingVoiceMessage(msg)) {
        stopVoiceMessagePlayback()
        return
      }
      stopPlayingAudio()
      stopVoiceMessagePlayback()

      const startCandidate = async (index) => {
        const source = candidates[index]
        const audio = new Audio(source)
        activeVoiceMessageAudio = audio
        playingVoiceMessageId.value = msg.id

        const tryNext = () => {
          if (activeVoiceMessageAudio !== audio) return
          if (index + 1 < candidates.length) {
            startCandidate(index + 1)
            return
          }
          activeVoiceMessageAudio = null
          playingVoiceMessageId.value = null
          showNotification('语音播放失败', 'error', 'ErrorFilled')
        }

        audio.addEventListener('ended', () => {
          if (activeVoiceMessageAudio === audio) {
            activeVoiceMessageAudio = null
            playingVoiceMessageId.value = null
          }
        })
        audio.addEventListener('error', tryNext)

        try {
          await audio.play()
        } catch {
          tryNext()
        }
      }

      await startCandidate(0)
    }

    const formatVoiceDuration = (durationMs) => {
      const totalSeconds = Math.max(0, Math.round((Number(durationMs) || 0) / 1000))
      const minutes = Math.floor(totalSeconds / 60)
      const seconds = totalSeconds % 60
      return `${minutes}:${seconds.toString().padStart(2, '0')}`
    }

    const makeVoiceMessage = ({
      content = '',
      audioUrl = '',
      audioPath = '',
      durationMs = null,
      id = Date.now(),
      status = 'sent',
      isLocalAudio = false,
      localAudioUrl = '',
      fallbackAudioUrl = '',
    } = {}) => {
      const normalizedAudioUrl = buildAudioUrl(audioUrl)
      const normalizedLocalAudioUrl = buildAudioUrl(localAudioUrl || (normalizedAudioUrl.startsWith('blob:') ? normalizedAudioUrl : ''))
      return {
        content,
        transcript: content,
        inputType: 'voice',
        audioUrl: normalizedAudioUrl,
        audioPath,
        localAudioUrl: normalizedLocalAudioUrl,
        fallbackAudioUrl: buildAudioUrl(fallbackAudioUrl),
        durationMs,
        isLocalAudio: isLocalAudio || normalizedAudioUrl.startsWith('blob:'),
        isBot: false,
        status,
        id,
      }
    }

    const applyRemoteVoiceAudio = (msg, response) => {
      if (!msg || !response) return
      const nextAudioUrl = buildAudioUrl(response.user_audio_url || response.user_audio_path || '')
      if (nextAudioUrl) {
        if (msg.audioUrl?.startsWith?.('blob:') && !msg.localAudioUrl) {
          msg.localAudioUrl = msg.audioUrl
        }
        if (!msg.fallbackAudioUrl && msg.localAudioUrl) {
          msg.fallbackAudioUrl = msg.localAudioUrl
        }
        msg.audioUrl = nextAudioUrl
        msg.isLocalAudio = false
      }
      if (response.user_audio_path) {
        msg.audioPath = response.user_audio_path
      }
    }

    const appendConversationMessages = (historyRows) => {
      const nextMessages = []
      for (const msg of historyRows || []) {
        const userInputType = msg.user_input_type || 'text'
        if (userInputType === 'voice') {
          nextMessages.push(makeVoiceMessage({
            content: msg.user_input || '',
            audioUrl: msg.user_audio_url || msg.user_audio_path || '',
            audioPath: msg.user_audio_path || '',
            id: `u-${msg.id}`,
          }))
        } else {
          nextMessages.push({
            content: msg.user_input,
            isBot: false,
            inputType: userInputType,
            status: 'sent',
            id: `u-${msg.id}`,
          })
        }
        nextMessages.push({
          content: msg.assistant_output,
          isBot: true,
          status: 'sent',
          id: `b-${msg.id}`,
        })
      }
      messages.value = nextMessages
    }

    const stopPlayingAudio = () => {
      if (!activeAudio) return
      try {
        activeAudio.pause()
        activeAudio.currentTime = 0
      } catch {
      }
      activeAudio = null
    }

    const playAudioUrl = async (audioUrl, { applyPlaybackRate = true } = {}) => {
      if (typeof audioUrl !== 'string' || audioUrl.length === 0) return
      stopVoiceMessagePlayback()
      stopPlayingAudio()
      const audio = new Audio(audioUrl)
      audio.volume = Math.max(0, Math.min(1, Number(voiceVolume.value) / 100))
      audio.playbackRate = applyPlaybackRate ? Number(voiceSpeed.value) || 1.0 : 1.0
      activeAudio = audio
      audio.addEventListener('ended', () => {
        if (activeAudio === audio) activeAudio = null
      })
      audio.addEventListener('error', () => {
        if (activeAudio === audio) activeAudio = null
      })
      try {
        await audio.play()
      } catch (error) {
        if (activeAudio === audio) activeAudio = null
        showNotification('播放音频失败: ' + (error?.message || '未知错误'), 'error', 'ErrorFilled')
      }
    }

    const applyAppSettings = (settings) => {
      const next = settings && typeof settings === 'object' ? settings : {}
      if (typeof next.autoPlayResponse === 'boolean') autoPlayResponse.value = next.autoPlayResponse
      if (typeof next.voiceVolume === 'number') voiceVolume.value = next.voiceVolume
      if (typeof next.voiceSpeed === 'number') voiceSpeed.value = next.voiceSpeed
      if (typeof next.voiceGender === 'string' && (next.voiceGender === 'male' || next.voiceGender === 'female')) {
        voiceGender.value = next.voiceGender
      }
      if (typeof next.voiceSensitivity === 'number') {
        voiceSensitivity.value = Math.max(1, Math.min(10, Number(next.voiceSensitivity) || 5))
      }
      if (typeof next.soundEnabled === 'boolean') soundEnabled.value = next.soundEnabled
      if (typeof next.speechEngine === 'string' && (next.speechEngine === 'whisper' || next.speechEngine === 'default')) {
        speechEngine.value = next.speechEngine
      }
      if (typeof next.whisperBeamSize === 'number') {
        whisperBeamSize.value = Math.max(1, Math.min(10, Number(next.whisperBeamSize) || 1))
      }
      if (typeof next.whisperDevice === 'string' && ['auto', 'cpu', 'gpu', 'cuda'].includes(next.whisperDevice)) {
        whisperDevice.value = next.whisperDevice === 'cuda' ? 'gpu' : next.whisperDevice
      }
    }

    const startRealtimePreviewRecognition = () => {
      resetWhisperPreviewTranscript()
      const recognizer = createSpeechRecognition({ continuous: true, interimResults: true })
      if (!recognizer) return null

      recognizer.addEventListener('result', (event) => {
        if (!event?.results) return
        let nextInterim = ''
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i]
          const transcript = result?.[0]?.transcript || ''
          if (!transcript) continue
          if (result?.isFinal) {
            whisperPreviewFinalTranscript += transcript
          } else {
            nextInterim += transcript
          }
        }
        whisperPreviewInterimTranscript = nextInterim
        const previewText = getWhisperPreviewTranscript()
        if (previewText) {
          recognizedText.value = previewText
        }
      })

      recognizer.addEventListener('error', (event) => {
        const errorType = event?.error || ''
        if (errorType && errorType !== 'aborted' && errorType !== 'no-speech') {
          console.warn('Whisper preview recognition error:', errorType)
        }
      })

    recognizer.addEventListener('end', () => {
      if (!isRecording.value || whisperPreviewRecognizer !== recognizer) return
      try {
        recognizer.start()
      } catch {
      }
    })

      try {
        recognizer.start()
        return recognizer
      } catch {
        return null
      }
    }

    const loadAppSettingsFromStorage = () => {
      const raw = localStorage.getItem('appSettings')
      if (!raw) return
      try {
        const parsed = JSON.parse(raw)
        applyAppSettings(parsed)
      } catch {
      }
    }

    const handleAppSettingsChanged = (event) => {
      applyAppSettings(event?.detail)
    }
    
    // 循环切换主题颜色
    const cycleTheme = () => {
      const themes = ['#00a8ff', '#ff6b6b', '#4ecdc4', '#ffd166', '#6a0572', '#1a936f']
      const currentIndex = themes.indexOf(currentTheme.value)
      const nextIndex = (currentIndex + 1) % themes.length
      const next = themes[nextIndex]
      window.dispatchEvent(new CustomEvent('themeChanged', { detail: next }))
      
      showNotification(`主题颜色已切换至 ${next}`)
    }
    
    // 切换深色/浅色主题
    const toggleThemeMode = () => {
      isDarkMode.value = !isDarkMode.value
      document.documentElement.classList.toggle('dark-mode', isDarkMode.value)
      
      // 保存到localStorage
      localStorage.setItem('themeMode', isDarkMode.value ? 'dark' : 'light')
      
      showNotification(`已切换至${isDarkMode.value ? '深色' : '浅色'}主题`)
    }
    
    // 更新时间函数
    const updateTime = () => {
      const now = new Date()
      currentTime.value = now.toLocaleTimeString('zh-CN', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
      })
    }
    
    // 格式化录音时间
    const formatTime = (seconds) => {
      const mins = Math.floor(seconds / 60)
      const secs = seconds % 60
      return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
    }
    
    // 清空输入框
    const clearInput = () => {
      if (pendingVoiceMessage.value) {
        releaseVoiceMessageAudio(pendingVoiceMessage.value)
        pendingVoiceMessage.value = null
      }
      inputText.value = ''
    }
    
    // 监听设置变化
    const handleFontSizeChange = (event) => {
      document.documentElement.classList.remove('font-small', 'font-medium', 'font-large')
      document.documentElement.classList.add(`font-${event.detail}`)
    }
    
    const handleAnimationToggled = (event) => {
      enableAnimations.value = event.detail
      if (event.detail) {
        document.documentElement.classList.remove('animation-disabled')
      } else {
        document.documentElement.classList.add('animation-disabled')
      }
    }
    
    const loadSettings = () => {
      const savedAnimationEnabled = localStorage.getItem('animationEnabled')
      if (savedAnimationEnabled !== null) {
        enableAnimations.value = savedAnimationEnabled === 'true'
      }
      
      if (!enableAnimations.value) {
        document.documentElement.classList.add('animation-disabled')
      }
      
      const savedFontSize = localStorage.getItem('fontSize')
      if (savedFontSize) {
        document.documentElement.classList.remove('font-small', 'font-medium', 'font-large')
        document.documentElement.classList.add(`font-${savedFontSize}`)
      }
      
      const savedThemeMode = localStorage.getItem('themeMode')
      if (savedThemeMode) {
        document.documentElement.classList.toggle('dark-mode', savedThemeMode === 'dark')
      }
    }
    
    onMounted(async () => {
      const savedMode = getAppMode()
      if (savedMode) currentMode.value = savedMode
      
      await refreshOnlineStatusCached()
      
      const savedConversationId = localStorage.getItem('currentConversationId')
      if (savedConversationId && currentMode.value === 'online' && isOnline.value) {
        try {
          const response = await conversationApi.getConversation(savedConversationId)
          if (response.success && response.conversation && response.messages) {
            currentConversationId.value = savedConversationId
            appendConversationMessages(response.messages)
            scrollToBottom()
          }
        } catch (error) {
          const status = error?.response?.status
          if (status === 404) {
            localStorage.removeItem('currentConversationId')
            currentConversationId.value = null
            await loadConversations().catch(() => undefined)
            await createNewConversation()
          } else {
            console.error('恢复对话状态失败', error)
          }
        }
      }
      
      // 设置定期检查连接状态的定时器（5 秒检查一次）
      statusCheckInterval = setInterval(async () => {
        const currentOnlineStatus = await refreshOnlineStatusCached()
        // 当连接状态发生变化时更新UI并提示用户
        if (currentOnlineStatus !== isOnline.value) {
          if (currentOnlineStatus) {
            showNotification('后端连接已恢复，您现在可以使用在线功能了', 'success', 'SuccessFilled')
          } else {
            showNotification('后端连接已断开，已切换到离线模式', 'warning', 'WarningFilled')
          }
          isOnline.value = currentOnlineStatus
        }
      }, 5000)
      
      if (currentMode.value === 'online' && !isOnline.value) {
        console.log('连接不可用，自动切换到离线模式')
        currentMode.value = 'offline'
        setAppMode('offline')
        showNotification('连接不可用，已自动切换到离线模式', 'warning', 'WarningFilled')
      }
      
      updateTime()
      timeInterval = setInterval(updateTime, 1000)
      
      // 加载设置
      loadSettings()
      loadAppSettingsFromStorage()
      themeColor.value = {
        r: clampByte(injectedThemeRgb?.value?.r),
        g: clampByte(injectedThemeRgb?.value?.g),
        b: clampByte(injectedThemeRgb?.value?.b)
      }
      
      // 监听全局设置变化事件
      window.addEventListener('fontSizeChanged', handleFontSizeChange)
      window.addEventListener('animationToggled', handleAnimationToggled)
      window.addEventListener('appSettingsChanged', handleAppSettingsChanged)
      window.addEventListener('resize', handleResize)

      unsubscribeAuthState = subscribeAuthState((state) => {
        syncUserAvatarFromAuth(state)
      })
      await refreshBotProfileSilently()
      await refreshBotAvatarMetaSilently()
      await refreshUserProfileSilently()
      if (currentMode.value === 'online' && isOnline.value) {
        startAvatarPolling()
      }
      
      // 欢迎通知
      setTimeout(() => {
        showNotification('语音助手已就绪，开始对话吧')
      }, 1000)
    })

    onUnmounted(() => {
      if (timeInterval) clearInterval(timeInterval)
      if (statusCheckInterval) clearInterval(statusCheckInterval)
      stopAvatarPolling()
      if (unsubscribeAuthState) unsubscribeAuthState()
      stopPlayingAudio()
      stopVoiceMessagePlayback()
      if (pendingVoiceMessage.value) {
        releaseVoiceMessageAudio(pendingVoiceMessage.value)
        pendingVoiceMessage.value = null
      }
      releaseAllVoiceObjectUrls()
      window.removeEventListener('fontSizeChanged', handleFontSizeChange)
      window.removeEventListener('animationToggled', handleAnimationToggled)
      window.removeEventListener('appSettingsChanged', handleAppSettingsChanged)
      window.removeEventListener('resize', handleResize)
    })

    watch([currentMode, isOnline], ([mode, online]) => {
      if (mode === 'online' && online) {
        startAvatarPolling()
      } else {
        stopAvatarPolling()
      }
    })
    
    const scrollToBottom = () => {
      nextTick(() => {
        if (messagesContainer.value) {
          messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
        }
      })
    }
    
    const switchMode = async (mode) => {
      if (mode === 'online') {
        await refreshOnlineStatusCached()
        if (!isOnline.value) {
          console.log('连接不可用，无法切换到在线模式')
          showNotification('连接不可用，无法切换到在线模式', 'error', 'ErrorFilled')
          return
        }
      }

      currentMode.value = mode
      setAppMode(currentMode.value)
      messages.value.push({
        content: `已切换到${mode === 'online' ? '在线' : '离线'}模式`,
        isBot: true,
        id: Date.now(),
      })
      scrollToBottom()
    }

    const toggleVoiceRecording = async () => {
      try {
        if (isRecording.value) {
          await stopVoiceRecording()
        } else {
          await startVoiceRecording()
        }
      } catch (error) {
        console.error('语音录制错误:', error)
        showNotification('语音录制错误: ' + error.message, 'error', 'ErrorFilled')
      }
    }

/* __BROKEN_START_VOICE_RECORDING__
    const startVoiceRecording = async () => {
      await refreshOnlineStatusCached()
      if (!isOnline.value) {
        showNotification('后端不可用，当前无法进行语音识别。', 'warning', 'WarningFilled')
        return
      }
      if (!isOnline.value) {
        showNotification('请切换到在线模式以使用语音输入功能', 'warning', 'WarningFilled')
        return
      }

      // 检查麦克风权限
      const permission = await checkMicrophonePermission()
      if (!permission.supported) {
        showNotification('您的浏览器不支持语音录制功能', 'warning', 'WarningFilled')
        return
      }
      if (!permission.hasPermission) {
        showNotification('请允许访问麦克风以使用语音输入功能', 'warning', 'WarningFilled')
        return
      }

      if (speechEngine.value === 'default') {
        const recognizer = createSpeechRecognition()
        if (!recognizer) {
          showNotification('当前浏览器不支持系统语音识别，请切换到Whisper', 'warning', 'WarningFilled')
          return
        }
        speechRecognizer = recognizer
        speechRecognitionResolved = false
        recordingStartedAtMs = Date.now()
        isRecording.value = true
        recordingTime.value = 0
        recognizedText.value = ''
        } catch {}
        playPromptTone('start')
        recordingTimer.value = setInterval(() => {
          recordingTime.value++
        }, 1000)
        recognizer.addEventListener('result', (event) => {
          if (!event?.results) return
          let transcript = ''
          let isFinal = false
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const res = event.results[i]
            transcript += res?.[0]?.transcript || ''
            if (res?.isFinal) isFinal = true
          }
          const text = transcript.trim()
          if (text) {
            recognizedText.value = text
            if (voiceSendMode.value === 'manual') {
              inputText.value = text
            }
          }
          if (isFinal && !speechRecognitionResolved) {
            speechRecognitionResolved = true
            inputText.value = text
            stopVoiceRecording()
            if (text && voiceSendMode.value === 'auto') {
              nextTick(() => {
                sendMessage()
              })
            } else if (text && voiceSendMode.value === 'manual') {
              showNotification('语音已转换为文字，请确认后点击发送')
            }
          }
        })
        recognizer.addEventListener('nomatch', () => {
          showNotification('鏈瘑鍒埌璇煶锛岃閲嶆柊灏濊瘯', 'warning', 'WarningFilled')
        })
        recognizer.addEventListener('error', (event) => {
          console.error('语音识别错误:', event.error)
          if (!speechRecognitionResolved) speechRecognitionResolved = true
          stopVoiceRecording()
          let errorMessage = '语音识别失败'
          let notifyType = 'error'
          let notifyIcon = 'ErrorFilled'
          switch (event.error) {
            case 'no-speech':
              errorMessage = '未检测到语音，请重新尝试'
              notifyType = 'warning'
              notifyIcon = 'WarningFilled'
              break
            case 'audio-capture':
              errorMessage = '麦克风访问失败，请检查权限设置'
              break
            case 'network':
              errorMessage = '网络连接失败，请检查网络'
              break
            case 'not-allowed':
              errorMessage = '麦克风权限被拒绝，请在浏览器设置中允许'
              break
            default:
              errorMessage = `语音识别错误: ${event.error}`
          }
          showNotification(errorMessage, notifyType, notifyIcon)
        })
        recognizer.addEventListener('end', () => {
          if (isRecording.value) {
            stopVoiceRecording()
          }
        })
        try {
          recognizer.start()
        } catch {
          stopVoiceRecording()
          showNotification('系统语音识别启动失败，请重试或切换到Whisper', 'error', 'ErrorFilled')
          return
        }
      } else {
        recordingStartedAtMs = Date.now()
        recordingData.value = await startRecording()
        silenceMonitorStop = startSilenceMonitor(recordingData.value)
        isRecording.value = true
        recordingTime.value = 0
        recognizedText.value = ''
        resetWhisperPreviewTranscript()
        whisperPreviewRecognizer = startRealtimePreviewRecognition()
        
        // 启动静默检测监控
        function startSilenceMonitor(recordingData) {
          if (!recordingData?.stream) return null
          
          try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)()
            const analyser = audioContext.createAnalyser()
            const microphone = audioContext.createMediaStreamSource(recordingData.stream)
            microphone.connect(analyser)
            analyser.fftSize = 256
            
            let stopped = false
            let silenceStartTime = null
            // 优化灵敏度计算：灵敏度越高(10)，阈值越低(容易触发有声判定)
            // byteFrequencyData 范围 0-255，平均值通常很低
            // sens=1 -> threshold=30 (需大声)
            // sens=5 -> threshold=14
            // sens=10 -> threshold=4 (极度灵敏)
            const silenceThreshold = Math.max(4, 34 - (Number(voiceSensitivity.value) || 5) * 4)
            
            const tick = () => {
              if (stopped || !isRecording.value) return
              
              const dataArray = new Uint8Array(analyser.frequencyBinCount)
              analyser.getByteFrequencyData(dataArray)
              
              // 计算平均音量
              let sum = 0
              for (let i = 0; i < dataArray.length; i++) {
                sum += dataArray[i]
              }
              const average = sum / dataArray.length
              
              // 更新音质显示
              inputQuality.value = average > silenceThreshold ? 'high' : 'low'
              inputQualityTip.value = average > silenceThreshold 
                ? '正在接收语音...' 
                : '静默中...'
              
              // 检测静默
              if (average < silenceThreshold) {
                if (!silenceStartTime) {
                  silenceStartTime = Date.now()
                } else if (Date.now() - silenceStartTime > 1000) { // 缩短到1秒，响应极快
                  const elapsedMs = Date.now() - recordingStartedAtMs
                  if (voiceSendMode.value === 'auto' && isRecording.value && elapsedMs > 800) {
                    stopVoiceRecording()
                    return
                  }
                }
              } else {
                silenceStartTime = null
              }
              
              requestAnimationFrame(tick)
            }
            requestAnimationFrame(tick)
            
            return () => {
              stopped = true
              try {
                microphone.disconnect()
              } catch {}
              try {
                analyser.disconnect()
              } catch {}
            }
          } catch (error) {
            console.error('启动静默检测失败:', error)
            return null
          }
        }
        try {
          // 移除 whisperPreviewRecognizer 的创建，避免 no-speech 错误
        playPromptTone('start')
        recordingTimer.value = setInterval(() => {
          recordingTime.value++
        }, 1000)
      }
      
      if (navigator.vibrate) {
        navigator.vibrate([100])
      }

      messages.value.push({
        content: '开始录音，请说话...',
        isBot: true,
        id: Date.now(),
      })
      scrollToBottom()
      showNotification('开始录音，请说话...')
    }

__BROKEN_START_VOICE_RECORDING__ */

    const startVoiceRecording = async () => {
      await refreshOnlineStatusCached()
      if (!isOnline.value) {
        showNotification('后端不可用，当前无法进行语音识别。', 'warning', 'WarningFilled')
        return
      }
      if (currentMode.value !== 'online') {
        showNotification('请切换到在线模式后再使用语音输入。', 'warning', 'WarningFilled')
        return
      }

      const permission = await checkMicrophonePermission()
      if (!permission.supported) {
        showNotification('当前浏览器不支持录音能力。', 'warning', 'WarningFilled')
        return
      }
      if (!permission.hasPermission) {
        showNotification('请先允许访问麦克风。', 'warning', 'WarningFilled')
        return
      }

      if (speechEngine.value === 'default') {
        const recognizer = createSpeechRecognition()
        if (!recognizer) {
          showNotification('当前浏览器不支持系统语音识别，请切换到 Whisper。', 'warning', 'WarningFilled')
          return
        }

        speechRecognizer = recognizer
        speechRecognitionResolved = false
        recordingStartedAtMs = Date.now()
        isRecording.value = true
        recordingTime.value = 0
        recognizedText.value = ''
        playPromptTone('start')
        recordingTimer.value = setInterval(() => {
          recordingTime.value++
        }, 1000)

        recognizer.addEventListener('result', (event) => {
          if (!event?.results) return

          let transcript = ''
          let isFinal = false
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const result = event.results[i]
            transcript += result?.[0]?.transcript || ''
            if (result?.isFinal) isFinal = true
          }

          const text = transcript.trim()
          if (text) {
            recognizedText.value = text
            if (voiceSendMode.value === 'manual') {
              inputText.value = text
            }
          }

          if (isFinal && !speechRecognitionResolved) {
            speechRecognitionResolved = true
            inputText.value = text
            stopVoiceRecording()
            if (text && voiceSendMode.value === 'auto') {
              nextTick(() => {
                sendMessage()
              })
            } else if (text && voiceSendMode.value === 'manual') {
              showNotification('语音已转换为文字，请确认后发送。')
            }
          }
        })

        recognizer.addEventListener('nomatch', () => {
          showNotification('未能识别当前语音，请重试。', 'warning', 'WarningFilled')
        })

        recognizer.addEventListener('error', (event) => {
          console.error('语音识别错误:', event.error)
          if (!speechRecognitionResolved) speechRecognitionResolved = true
          stopVoiceRecording()

          let errorMessage = '语音识别失败'
          let notifyType = 'error'
          let notifyIcon = 'ErrorFilled'

          switch (event.error) {
            case 'no-speech':
              errorMessage = '未检测到语音，请重试。'
              notifyType = 'warning'
              notifyIcon = 'WarningFilled'
              break
            case 'audio-capture':
              errorMessage = '无法访问麦克风，请检查系统权限。'
              break
            case 'network':
              errorMessage = '语音识别网络请求失败，请检查连接。'
              break
            case 'not-allowed':
              errorMessage = '麦克风权限被拒绝，请在浏览器设置中允许。'
              break
            default:
              errorMessage = `语音识别错误: ${event.error}`
          }

          showNotification(errorMessage, notifyType, notifyIcon)
        })

        recognizer.addEventListener('end', () => {
          if (isRecording.value) {
            stopVoiceRecording()
          }
        })

        try {
          recognizer.start()
        } catch {
          stopVoiceRecording()
          showNotification('系统语音识别启动失败，请重试或切换到 Whisper。', 'error', 'ErrorFilled')
          return
        }
      } else {
        function startSilenceMonitor(capture) {
          if (!capture?.stream) return null

          try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)()
            const analyser = audioContext.createAnalyser()
            const microphone = audioContext.createMediaStreamSource(capture.stream)
            microphone.connect(analyser)
            analyser.fftSize = 256

            let stopped = false
            let silenceStartTime = null
            const silenceThreshold = Math.max(4, 34 - (Number(voiceSensitivity.value) || 5) * 4)

            const tick = () => {
              if (stopped || !isRecording.value) return

              const dataArray = new Uint8Array(analyser.frequencyBinCount)
              analyser.getByteFrequencyData(dataArray)

              let sum = 0
              for (let i = 0; i < dataArray.length; i++) {
                sum += dataArray[i]
              }
              const average = sum / dataArray.length

              inputQuality.value = average > silenceThreshold ? 'high' : 'low'
              inputQualityTip.value = average > silenceThreshold ? '正在接收语音...' : '静默中...'

              if (average < silenceThreshold) {
                if (!silenceStartTime) {
                  silenceStartTime = Date.now()
                } else if (Date.now() - silenceStartTime > 1000) {
                  const elapsedMs = Date.now() - recordingStartedAtMs
                  if (voiceSendMode.value === 'auto' && isRecording.value && elapsedMs > 800) {
                    stopVoiceRecording()
                    return
                  }
                }
              } else {
                silenceStartTime = null
              }

              requestAnimationFrame(tick)
            }

            requestAnimationFrame(tick)

            return () => {
              stopped = true
              try {
                microphone.disconnect()
              } catch {}
              try {
                analyser.disconnect()
              } catch {}
            }
          } catch (error) {
            console.error('启动静默检测失败:', error)
            return null
          }
        }

        recordingStartedAtMs = Date.now()
        recordingData.value = await startRecording()
        silenceMonitorStop = startSilenceMonitor(recordingData.value)
        isRecording.value = true
        recordingTime.value = 0
        recognizedText.value = ''
        resetWhisperPreviewTranscript()
        whisperPreviewRecognizer = startRealtimePreviewRecognition()
        playPromptTone('start')
        recordingTimer.value = setInterval(() => {
          recordingTime.value++
        }, 1000)
      }

      if (navigator.vibrate) {
        navigator.vibrate([100])
      }

      messages.value.push({
        content: '开始录音，请说话...',
        isBot: true,
        id: Date.now(),
      })
      scrollToBottom()
      showNotification('开始录音，请说话...')
    }

    const applyClientAudioDiagnostics = (audioCapture, { notify = false } = {}) => {
      const diagnostics = audioCapture?.diagnostics || null
      if (!diagnostics?.available) return diagnostics

      if (typeof diagnostics.meanDb === 'number') {
        if (diagnostics.meanDb <= -35) {
          inputQuality.value = 'low'
          inputQualityTip.value = '检测到输入音量偏低，建议靠近麦克风后重试'
          if (notify) {
            showNotification('检测到输入音量偏低，建议靠近麦克风后重试', 'warning', 'WarningFilled')
          }
        } else if (diagnostics.meanDb <= -20) {
          inputQuality.value = 'medium'
          inputQualityTip.value = '当前音量一般，建议放慢语速并减少环境噪声'
          if (notify) {
            showNotification('当前音量一般，建议放慢语速并减少环境噪声', 'info', 'InfoFilled')
          }
        } else {
          inputQuality.value = 'high'
          inputQualityTip.value = '本地录音质量良好，正在准备识别'
        }
      }

      if (typeof diagnostics.speechRatio === 'number' && diagnostics.speechRatio < 0.12) {
        inputQuality.value = 'low'
        inputQualityTip.value = '有效语音过少，请完整说一句话并减少停顿'
        if (notify) {
          showNotification('有效语音过少，请完整说一句话并减少停顿', 'warning', 'WarningFilled')
        }
      }

      if (diagnostics.clipped && notify) {
        showNotification('检测到录音削波，建议稍微远离麦克风或降低输入增益', 'warning', 'WarningFilled')
      }

      if (diagnostics.trimmed && diagnostics.trimmedMs > 0 && notify) {
        showNotification(`已在本地裁剪约 ${diagnostics.trimmedMs}ms 静音片段`, 'info', 'InfoFilled')
      }

      return diagnostics
    }

    const buildVoiceFailureMessage = (response, audioCapture) => {
      const errorCode = response?.error?.code || ''
      const errorDetails = response?.error?.details || {}
      const clientDiagnostics = audioCapture?.diagnostics || {}

      if (errorCode === 'AUDIO_TOO_SHORT') {
        return '录音过短或有效语音不足，请靠近麦克风后完整说一句话'
      }
      if (errorCode === 'AUDIO_DURATION_UNKNOWN') {
        return '音频读取失败，请刷新页面后重试'
      }
      if (errorCode === 'ASR_FAILED') {
        if (errorDetails?.volume?.level === 'low' || clientDiagnostics.meanDb <= -35) {
          return '识别失败：录音音量偏低，请靠近麦克风后重试'
        }
        if (typeof clientDiagnostics.speechRatio === 'number' && clientDiagnostics.speechRatio < 0.12) {
          return '识别失败：有效语音过少，请完整说一句话后重试'
        }
        return response?.message || '识别失败，请重试'
      }
      return response?.message || '未知错误'
    }

    const evaluateVoiceCapture = (audioCapture) => {
      const diagnostics = audioCapture?.diagnostics || {}
      const durationMs = Number(audioCapture?.durationMs) || 0
      const speechRatio = Number.isFinite(diagnostics.speechRatio) ? Number(diagnostics.speechRatio) : null
      const meanDb = Number.isFinite(diagnostics.meanDb) ? Number(diagnostics.meanDb) : null
      const peak = Number.isFinite(diagnostics.peak) ? Number(diagnostics.peak) : null
      const likelySpeech = (
        (speechRatio !== null && speechRatio >= 0.06) ||
        (meanDb !== null && meanDb >= -38) ||
        (peak !== null && peak >= 0.03)
      )
      const minDispatchMs = likelySpeech ? 350 : 650
      return {
        durationMs,
        diagnostics,
        likelySpeech,
        minDispatchMs,
      }
    }

/* __BROKEN_STOP_VOICE_RECORDING__
    const stopVoiceRecording = async () => {
      if (!isRecording.value) return
      if (speechEngine.value !== 'default' && !recordingData.value) return

      // 停止计时
      clearInterval(recordingTimer.value)
      recordingTimer.value = null
      
      isRecording.value = false
      playPromptTone('stop')
      if (silenceMonitorStop) {
        try {
          silenceMonitorStop()
        } catch {
        }
        silenceMonitorStop = null
      }
      if (speechRecognizer) {
        try {
          speechRecognizer.stop()
        } catch {
        }
        speechRecognizer = null
      }
      if (whisperPreviewRecognizer) {
        playPromptTone('start')
          whisperPreviewRecognizer.stop()
        } catch {
        }
        whisperPreviewRecognizer = null
      }
      resetWhisperPreviewTranscript()
      if (speechEngine.value === 'default') {
        recordingData.value = null
        recordingTime.value = 0
        if (!speechRecognitionResolved) recognizedText.value = ''
        setTimeout(() => {
          if (!isRecording.value) recognizedText.value = ''
        }, 500)
        return
      }

      const audioCapture = await stopRecording(recordingData.value)
      lastVoiceCapture.value = audioCapture
      lastVoiceStatus.value = 'pending'
      
      // 触发震动反馈（如果支持）
      if (navigator.vibrate) {
        navigator.vibrate([50, 50, 50])
      }
      
      const durationMs = Number(audioCapture?.durationMs) || (recordingStartedAtMs ? Date.now() - recordingStartedAtMs : 0)
      if (durationMs > 0 && durationMs < 800) {
        messages.value.push({ 
          content: '录音时间太短，请重试', 
          isBot: true,
          id: Date.now()
        })
        scrollToBottom()
        lastVoiceStatus.value = 'idle'
        lastVoiceCapture.value = null
        recordingData.value = null
        recordingTime.value = 0
        return
      }

      applyClientAudioDiagnostics(audioCapture, { notify: true })
      await simulateVoiceMessage(audioCapture)
      
      // 重置状态
      recordingData.value = null
      recordingTime.value = 0
      // 延迟清空识别文本，让用户能看到最终结果
      setTimeout(() => {
        recognizedText.value = ''
      }, 500)
    }

    // 处理语音消息并调用后端 API
__BROKEN_STOP_VOICE_RECORDING__ */

    const stopVoiceRecording = async () => {
      if (!isRecording.value) return
      if (speechEngine.value !== 'default' && !recordingData.value) return

      clearInterval(recordingTimer.value)
      recordingTimer.value = null

      isRecording.value = false
      playPromptTone('stop')

      if (silenceMonitorStop) {
        try {
          silenceMonitorStop()
        } catch {}
        silenceMonitorStop = null
      }

      if (speechRecognizer) {
        try {
          speechRecognizer.stop()
        } catch {}
        speechRecognizer = null
      }

      if (whisperPreviewRecognizer) {
        try {
          whisperPreviewRecognizer.stop()
        } catch {}
        whisperPreviewRecognizer = null
      }

      resetWhisperPreviewTranscript()

      if (speechEngine.value === 'default') {
        recordingData.value = null
        recordingTime.value = 0
        if (!speechRecognitionResolved) recognizedText.value = ''
        setTimeout(() => {
          if (!isRecording.value) recognizedText.value = ''
        }, 500)
        return
      }

      const audioCapture = await stopRecording(recordingData.value)
      lastVoiceCapture.value = audioCapture
      lastVoiceStatus.value = 'pending'

      if (navigator.vibrate) {
        navigator.vibrate([50, 50, 50])
      }

      const durationMs = Number(audioCapture?.durationMs) || (recordingStartedAtMs ? Date.now() - recordingStartedAtMs : 0)
      if (durationMs > 0 && durationMs < 800) {
        messages.value.push({
          content: '录音时间太短，请重试',
          isBot: true,
          id: Date.now()
        })
        scrollToBottom()
        lastVoiceStatus.value = 'idle'
        lastVoiceCapture.value = null
        recordingData.value = null
        recordingTime.value = 0
        return
      }

      applyClientAudioDiagnostics(audioCapture, { notify: true })
      await simulateVoiceMessage(audioCapture)

      recordingData.value = null
      recordingTime.value = 0
      setTimeout(() => {
        recognizedText.value = ''
      }, 500)
    }

/* __BROKEN_SIMULATE_VOICE_MESSAGE__
    const simulateVoiceMessage = async (audioCapture) => {
      const isManual = voiceSendMode.value === 'manual'
      const clientDiagnostics = applyClientAudioDiagnostics(audioCapture, { notify: false }) || null
      const previewText = (recognizedText.value || '').trim()
      let voiceMsgIndex = -1
      if (!isManual) {
        voiceMsgIndex = messages.value.length
        messages.value.push({ 
          content: '[正在识别语音...]', 
          previewTextLegacy: previewText || '[正在识别语音...]',
          content: previewText || '[正在识别语音...]',
          isBot: false,
          id: Date.now() + 1
        })
        scrollToBottom()
      }
      
      lastVoiceStatus.value = 'sending'
      
      try {
        const formData = audioToFormData(audioCapture)
        formData.append('recognition_only', '1')
        
        formData.append('voice_id', voiceGender.value)
        formData.append('speed', voiceSpeed.value)
        formData.append('volume', voiceVolume.value / 100)
        formData.append('beam_size', whisperBeamSize.value)
        formData.append('whisper_device', whisperDevice.value)
        formData.append('client_voice_send_mode', voiceSendMode.value)
        if (currentConversationId.value) {
          formData.append('conversation_id', currentConversationId.value)
        }
        formData.append('chat_mode', currentMode.value)

        const response = await voiceChat(formData)
        
        if (response.success) {
          recognizedText.value = response.user_input_text
          if (response.conversation_id) {
            currentConversationId.value = response.conversation_id
            localStorage.setItem('currentConversationId', response.conversation_id)
            if (currentMode.value === 'online') {
              await loadConversations()
            }
          }
          inputQuality.value = response.input_quality || inputQuality.value || null
          inputQualityTip.value = response.input_quality_tip || inputQualityTip.value || ''
          if (inputQuality.value === 'low' && inputQualityTip.value) {
            showNotification(inputQualityTip.value, 'warning', 'WarningFilled')
          } else if (inputQuality.value === 'medium' && inputQualityTip.value) {
            showNotification(inputQualityTip.value, 'info', 'InfoFilled')
          }
          const audioDiag = response.audio_diagnostics || null
          const volumeLevel = audioDiag?.volume?.level
          if (volumeLevel === 'low') {
            showNotification('检测到麦克风音量偏低，建议靠近麦克风或提高输入音量', 'warning', 'WarningFilled')
          } else if (volumeLevel === 'medium') {
            showNotification('当前音量一般，建议语速放慢并尽量减少环境噪声', 'info', 'InfoFilled')
          }
          if (audioDiag?.trimmed) {
            showNotification('已自动裁剪首尾静音以提升识别效果', 'info', 'InfoFilled')
          }
          lastVoiceStatus.value = 'success'
          const newText = (response.user_input_text || '').trim()

          if (isManual) {
            // 支持连续语音输入：如果输入框已有内容，则追加
            if (newText) {
              if (inputText.value) {
                // 根据是否有标点符号决定是否加空格或逗号（简单处理：加空格）
                inputText.value = inputText.value + ' ' + newText
              } else {
                inputText.value = newText
              }
            }
            showNotification('语音已转换为文字，请确认后点击发送')
          } else {
            if (voiceMsgIndex >= 0 && messages.value[voiceMsgIndex]) {
              messages.value[voiceMsgIndex].content = newText
            }
            
            const thinkingIndex = messages.value.length
            messages.value.push({
              content: '[正在思考...]',
              content: '[正在思考...]',
              content: '[正在思考...]',
              isBot: true,
              status: 'loading',
              id: Date.now() + 2
            })
            scrollToBottom()

            const streamResponse = await runBackendTextChat(newText, thinkingIndex, { user_input_type: 'voice' })
            if (streamResponse.success) {
              messages.value[thinkingIndex].content = streamResponse.assistant_reply
              messages.value[thinkingIndex].status = 'sent'

              if (streamResponse.conversation_id) {
                currentConversationId.value = streamResponse.conversation_id
                localStorage.setItem('currentConversationId', streamResponse.conversation_id)
              }

              if (autoPlayResponse.value && streamResponse.assistant_reply && currentMode.value === 'online') {
                const tts = await synthesizeVoice({
                  text: streamResponse.assistant_reply,
                  voice_id: voiceGender.value,
                  speed: Number(voiceSpeed.value) || 1.0,
                  volume: Math.max(0, Math.min(1, Number(voiceVolume.value) / 100)),
                })
                if (tts && tts.audio_url) {
                  await playAudioUrl(tts.audio_url, { applyPlaybackRate: false })
                }
              }
            } else {
              lastVoiceStatus.value = 'failed'
              messages.value[thinkingIndex].content = `閿欒: ${streamResponse.message || '鏈煡閿欒'}`
              messages.value[thinkingIndex].content = `错误: ${streamResponse.message || '未知错误'}`
              messages.value[thinkingIndex].status = 'error'
            }
          }
        } else {
          lastVoiceStatus.value = 'failed'
          if (isManual && localAudioUrl) {
            revokeVoiceObjectUrl(localAudioUrl)
          }
          const failureMessage = buildVoiceFailureMessage(response, audioCapture)
          if (!isManual && voiceMsgIndex >= 0 && messages.value[voiceMsgIndex]) {
            messages.value[voiceMsgIndex].content = '[语音识别失败]'
          }
          messages.value.push({ 
            content: `识别失败: ${failureMessage}`, 
            isBot: true,
            id: Date.now() + 2
          })
          showNotification(failureMessage, 'warning', 'WarningFilled')
        }
        
        scrollToBottom()
      } catch (error) {
        console.error('语音处理失败:', error)
        lastVoiceStatus.value = 'failed'
        if (isManual && localAudioUrl) {
          revokeVoiceObjectUrl(localAudioUrl)
        }
        if (!isManual && voiceMsgIndex >= 0 && messages.value[voiceMsgIndex]) {
          messages.value[voiceMsgIndex].content = '[语音上传失败]'
        }
        messages.value.push({ 
          content: '语音处理失败，请重试', 
          isBot: true,
          id: Date.now() + 2
        })
        scrollToBottom()
        if (clientDiagnostics?.meanDb <= -35) {
          showNotification('语音处理失败，且检测到输入音量偏低，请靠近麦克风后重试', 'error', 'ErrorFilled')
        } else {
          showNotification('语音处理失败，请重试', 'error', 'ErrorFilled')
        }
      }
    }

__BROKEN_SIMULATE_VOICE_MESSAGE__ */

    const simulateVoiceMessage = async (audioCapture) => {
      const isManual = voiceSendMode.value === 'manual'
      const clientDiagnostics = applyClientAudioDiagnostics(audioCapture, { notify: false }) || null
      const previewText = (recognizedText.value || '').trim()
      const localAudioUrl = createVoiceObjectUrl(audioCapture)
      let voiceMsgIndex = -1

      if (!isManual) {
        voiceMsgIndex = messages.value.length
        messages.value.push(makeVoiceMessage({
          content: previewText || '正在识别语音...',
          audioUrl: localAudioUrl,
          durationMs: audioCapture?.durationMs || null,
          id: Date.now() + 1,
          status: 'recognizing',
          isLocalAudio: !!localAudioUrl,
        }))
        scrollToBottom()
      }

      lastVoiceStatus.value = 'sending'

      try {
        const formData = audioToFormData(audioCapture)
        formData.append('recognition_only', '1')
        formData.append('voice_id', voiceGender.value)
        formData.append('speed', voiceSpeed.value)
        formData.append('volume', voiceVolume.value / 100)
        formData.append('beam_size', whisperBeamSize.value)
        formData.append('whisper_device', whisperDevice.value)
        formData.append('client_voice_send_mode', voiceSendMode.value)
        if (currentConversationId.value) {
          formData.append('conversation_id', currentConversationId.value)
        }
        formData.append('chat_mode', currentMode.value)

        const response = await voiceChat(formData)

        if (response.success) {
          recognizedText.value = response.user_input_text
          if (response.conversation_id) {
            currentConversationId.value = response.conversation_id
            localStorage.setItem('currentConversationId', response.conversation_id)
            if (currentMode.value === 'online') {
              await loadConversations()
            }
          }

          inputQuality.value = response.input_quality || inputQuality.value || null
          inputQualityTip.value = response.input_quality_tip || inputQualityTip.value || ''
          if (inputQuality.value === 'low' && inputQualityTip.value) {
            showNotification(inputQualityTip.value, 'warning', 'WarningFilled')
          } else if (inputQuality.value === 'medium' && inputQualityTip.value) {
            showNotification(inputQualityTip.value, 'info', 'InfoFilled')
          }

          const audioDiag = response.audio_diagnostics || null
          const volumeLevel = audioDiag?.volume?.level
          if (volumeLevel === 'low') {
            showNotification('检测到麦克风音量偏低，建议靠近麦克风或提高输入音量。', 'warning', 'WarningFilled')
          } else if (volumeLevel === 'medium') {
            showNotification('当前音量一般，建议放慢语速并尽量减少环境噪声。', 'info', 'InfoFilled')
          }
          if (audioDiag?.trimmed) {
            showNotification('已自动裁剪首尾静音以提升识别效果。', 'info', 'InfoFilled')
          }

          lastVoiceStatus.value = 'success'
          const newText = (response.user_input_text || '').trim()

          if (isManual) {
            if (newText) {
              if (inputText.value) {
                inputText.value = `${inputText.value} ${newText}`
              } else {
                inputText.value = newText
              }
            }
            if (pendingVoiceMessage.value) {
              releaseVoiceMessageAudio(pendingVoiceMessage.value)
            }
            pendingVoiceMessage.value = makeVoiceMessage({
              content: newText,
              audioUrl: response.user_audio_url || localAudioUrl,
              audioPath: response.user_audio_path || '',
              localAudioUrl,
              fallbackAudioUrl: localAudioUrl,
              durationMs: audioCapture?.durationMs || null,
              id: Date.now() + 1,
              isLocalAudio: !response.user_audio_url && !!localAudioUrl,
            })
            showNotification('语音已转换为文字，请确认后发送。')
          } else {
            if (voiceMsgIndex >= 0 && messages.value[voiceMsgIndex]) {
              messages.value[voiceMsgIndex].content = newText || '未识别到有效语音'
              messages.value[voiceMsgIndex].transcript = messages.value[voiceMsgIndex].content
              messages.value[voiceMsgIndex].status = 'sent'
              applyRemoteVoiceAudio(messages.value[voiceMsgIndex], response)
            }

            const thinkingIndex = messages.value.length
            messages.value.push({
              content: '[正在思考...]',
              isBot: true,
              status: 'loading',
              id: Date.now() + 2
            })
            scrollToBottom()

            const streamResponse = await runBackendTextChat(newText, thinkingIndex, {
              user_input_type: 'voice',
              user_audio_path: response.user_audio_path || '',
            })
            if (streamResponse.success) {
              messages.value[thinkingIndex].content = streamResponse.assistant_reply
              messages.value[thinkingIndex].status = 'sent'

              if (streamResponse.conversation_id) {
                currentConversationId.value = streamResponse.conversation_id
                localStorage.setItem('currentConversationId', streamResponse.conversation_id)
              }

              if (autoPlayResponse.value && streamResponse.assistant_reply && currentMode.value === 'online') {
                const tts = await synthesizeVoice({
                  text: streamResponse.assistant_reply,
                  voice_id: voiceGender.value,
                  speed: Number(voiceSpeed.value) || 1.0,
                  volume: Math.max(0, Math.min(1, Number(voiceVolume.value) / 100)),
                })
                if (tts && tts.audio_url) {
                  await playAudioUrl(tts.audio_url, { applyPlaybackRate: false })
                }
              }
            } else {
              lastVoiceStatus.value = 'failed'
              messages.value[thinkingIndex].content = `错误: ${streamResponse.message || '文本对话失败'}`
              messages.value[thinkingIndex].status = 'error'
            }
          }
        } else {
          lastVoiceStatus.value = 'failed'
          if (isManual && localAudioUrl) {
            revokeVoiceObjectUrl(localAudioUrl)
          }
          const failureMessage = buildVoiceFailureMessage(response, audioCapture)
          if (!isManual && voiceMsgIndex >= 0 && messages.value[voiceMsgIndex]) {
            messages.value[voiceMsgIndex].content = '[语音识别失败]'
          }
          messages.value.push({
            content: `识别失败: ${failureMessage}`,
            isBot: true,
            id: Date.now() + 2
          })
          showNotification(failureMessage, 'warning', 'WarningFilled')
        }

        scrollToBottom()
      } catch (error) {
        console.error('语音处理失败:', error)
        lastVoiceStatus.value = 'failed'
        if (isManual && localAudioUrl) {
          revokeVoiceObjectUrl(localAudioUrl)
        }
        if (!isManual && voiceMsgIndex >= 0 && messages.value[voiceMsgIndex]) {
          messages.value[voiceMsgIndex].content = '[语音上传失败]'
        }
        messages.value.push({
          content: '语音处理失败，请重试',
          isBot: true,
          id: Date.now() + 2
        })
        scrollToBottom()
        if (clientDiagnostics?.meanDb <= -35) {
          showNotification('语音处理失败，并且检测到输入音量偏低，请靠近麦克风后重试。', 'error', 'ErrorFilled')
        } else {
          showNotification('语音处理失败，请重试。', 'error', 'ErrorFilled')
        }
      }
    }

    const runBackendTextChat = async (trimmedText, thinkingIndex, options = {}) => {
      const extraPayload = options && typeof options === 'object' ? options : {}
      let streamConversationId = currentConversationId.value
      let usedStream = false
      let lastStreamScrollAt = 0

      const streamResponse = await streamTextChat(
        {
          user_input: trimmedText,
          conversation_id: currentConversationId.value,
          chat_mode: currentMode.value,
          ...extraPayload,
        },
        {
          onMeta: async (payload) => {
            const nextConversationId = payload?.conversation_id
            if (!nextConversationId) return
            streamConversationId = nextConversationId
            currentConversationId.value = nextConversationId
            localStorage.setItem('currentConversationId', nextConversationId)
            if (currentMode.value === 'online' && !conversations.value.some((item) => item.id === nextConversationId)) {
              await loadConversations()
            }
          },
          onDelta: (delta) => {
            if (!delta) return
            usedStream = true
            if (messages.value[thinkingIndex]) {
              if (messages.value[thinkingIndex].content === '[姝ｅ湪鎬濊€?..]') {
                messages.value[thinkingIndex].content = delta
              } else {
                messages.value[thinkingIndex].content += delta
              }
              messages.value[thinkingIndex].status = 'loading'
            }
            const now = Date.now()
            if (now - lastStreamScrollAt > 80) {
              lastStreamScrollAt = now
              scrollToBottom()
            }
          }
        }
      )

      if (streamResponse.success) {
        return streamResponse
      }

      const fallbackResponse = await textChat({
        user_input: trimmedText,
        conversation_id: currentConversationId.value || streamConversationId,
        chat_mode: currentMode.value,
        ...extraPayload,
      })

      if (usedStream) {
        showNotification('流式回复失败，已自动回退到常规模式', 'warning', 'WarningFilled')
      }

      return fallbackResponse
    }

    const retryLastVoice = async () => {
      if (!lastVoiceCapture.value) {
        showNotification('没有可重试的语音录音', 'warning', 'WarningFilled')
        return
      }
      if (isRecording.value) {
        showNotification('当前正在录音，请先结束录音再重试', 'warning', 'WarningFilled')
        return
      }
      await simulateVoiceMessage(lastVoiceCapture.value)
    }

    // 发送文本消息
    const sendMessage = async () => {
      if (!inputText.value.trim()) return
      const tempText = inputText.value
      const pendingVoice = pendingVoiceMessage.value
      const sendAsVoice = !!pendingVoice && !!(pendingVoice.audioUrl || pendingVoice.audioPath)
      
      // 添加用户消息
      if (sendAsVoice) {
        messages.value.push({
          ...pendingVoice,
          content: tempText,
          transcript: tempText,
          status: 'sent',
          id: Date.now(),
        })
        pendingVoiceMessage.value = null
      } else {
        if (pendingVoice) {
          releaseVoiceMessageAudio(pendingVoice)
          pendingVoiceMessage.value = null
        }
        messages.value.push({
          content: tempText,
          isBot: false,
          inputType: 'text',
          id: Date.now()
        })
      }
      inputText.value = ''
      scrollToBottom()
      
      // 添加“正在思考...”提示
      const thinkingIndex = messages.value.length
      messages.value.push({ 
        content: '[正在思考...]', 
        isBot: true,
        status: 'loading',
        id: Date.now() + 1
      })
      scrollToBottom()
      
      try {
        const trimmedText = tempText.trim()
        const tryOfflineReply = async () => {
          const trimmedTextClean = trimmedText.trim()
          
          // 先搜索知识库
          const results = await knowledgeBaseApi.searchKnowledge(trimmedTextClean)
          if (results.length > 0) {
            const top = results.slice(0, 3)
            const brief = top
              .map((item, idx) => {
                const title = item.title || '未命名'
                const content = (item.content || '').replace(/\s+/g, ' ').slice(0, 80)
                return `${idx + 1}. ${title}：${content}${(item.content || '').length > 80 ? '…' : ''}`
              })
              .join('  ')
            return `（离线模式：本地知识库命中 ${results.length} 条）  ${brief}`
          }

          // 知识库中没有找到，检查是否为问候语
          const normalized = trimmedTextClean.toLowerCase()
          const isGreeting = ['你好', '您好', 'hi', 'hello', 'hey'].some(word => normalized === word)
          if (isGreeting) {
            return '你好！当前为离线模式。我可以基于本地知识库帮你检索信息，或你也可以切换到在线模式获取更强的对话能力。'
          }

          const results2 = await knowledgeBaseApi.searchKnowledge(trimmedText)
          if (results2.length > 0) {
            const top = results2.slice(0, 3)
            const brief = top
              .map((item, idx) => {
                const title = item.title || '未命名'
                const content = (item.content || '').replace(/\s+/g, ' ').slice(0, 80)
                return `${idx + 1}. ${title}：${content}${(item.content || '').length > 80 ? '…' : ''}`
              })
              .join('  ')
            return `（离线模式：本地知识库命中 ${results2.length} 条）  ${brief}`
          }

          return '（离线模式）未在本地知识库中找到匹配内容。你可以先在“知识库”里新增条目，或切换到在线模式继续对话。'
        }

        const canUseBackendChat = async () => {
          const statusAge = Date.now() - lastOnlineStatusCheckedAt
          if (isOnline.value && lastOnlineStatusCheckedAt > 0 && statusAge < 4000) {
            return true
          }
          await refreshOnlineStatusCached()
          if (isOnline.value) return true
          currentMode.value = 'offline'
          setAppMode('offline')
          showNotification('后端连接不可用，已切换到离线模式', 'warning', 'WarningFilled')
          return false
        }

        if (await canUseBackendChat()) {
          const response = await runBackendTextChat(trimmedText, thinkingIndex, sendAsVoice ? {
            user_input_type: 'voice',
            user_audio_path: pendingVoice?.audioPath || '',
          } : {})

          if (response.success) {
            messages.value[thinkingIndex].content = response.assistant_reply
            messages.value[thinkingIndex].status = 'sent'
            
            if (response.conversation_id) {
              const shouldRefreshConversations = currentMode.value === 'online' && !currentConversationId.value
              currentConversationId.value = response.conversation_id
              localStorage.setItem('currentConversationId', response.conversation_id)
              if (shouldRefreshConversations) {
                await loadConversations()
              }
            }

            if (currentMode.value === 'online' && autoPlayResponse.value && response.assistant_reply) {
              const tts = await synthesizeVoice({
                text: response.assistant_reply,
                voice_id: voiceGender.value,
                speed: Number(voiceSpeed.value) || 1.0,
                volume: Math.max(0, Math.min(1, Number(voiceVolume.value) / 100)),
              })
              if (tts && tts.audio_url) {
                await playAudioUrl(tts.audio_url, { applyPlaybackRate: false })
              }
            }
          } else {
            messages.value[thinkingIndex].content = `错误: ${response.message || '未知错误'}`
            messages.value[thinkingIndex].status = 'error'
          }
        } else {
          messages.value[thinkingIndex].content = await tryOfflineReply()
          messages.value[thinkingIndex].status = 'sent'
        }
        
        scrollToBottom()
      } catch (error) {
        console.error('发送消息失败', error)
        messages.value[thinkingIndex].content = '发送消息失败，请重试'
        messages.value[thinkingIndex].status = 'error'
        scrollToBottom()
        showNotification('发送消息失败，请重试', 'error', 'ErrorFilled')
      }
    }
    
    return {
      messages,
      inputText,
      messagesContainer,
      currentMode,
      isOnline,
      currentTime,
      inputRef,
      isRecording,
      isMobile,
      recordingTime,
      recognizedText,
      voiceSendMode,
      canRetryVoice,
      inputQuality,
      inputQualityTip,
      inputQualityLabel,
      notification,
      showThemeSettings,
      themeColor,
      userAvatarSrc,
      botAvatarSrc,
      defaultUserAvatarSrc,
      defaultBotAvatarSrc,
      userDisplayName,
      botDisplayName,
      handleAvatarError,
      sendMessage,
      switchMode,
      goToSettings,
      toggleVoiceRecording,
      stopVoiceRecording,
      simulateVoiceMessage,
      retryLastVoice,
      formatTime,
      formatVoiceDuration,
      toggleVoiceMessagePlayback,
      isPlayingVoiceMessage,
      hasVoiceAudio,
      currentTheme,
      enableAnimations,
      clearInput,
      showNotification,
      updateThemePreview,
      saveThemeColor,
      resetThemeColor,
      openThemeSettings,
      cancelThemeSettings,
      handleThemeDialogBeforeClose,
      conversations,
      currentConversationId,
      showConversationList,
      loadingConversations,
      loadConversations,
      createNewConversation,
      selectConversation,
      deleteConversation,
      formatConversationTime,
      toggleAutoPlay,
      autoPlayResponse
    }
  }
}
</script>

<style scoped>
/* 科技感背景装饰 */
.tech-bg {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  overflow: hidden;
  z-index: 0;
}

.tech-grid {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image: linear-gradient(var(--grid-color, rgba(var(--theme-rgb), 0.1)) 1px, transparent 1px),
                    linear-gradient(90deg, var(--grid-color, rgba(var(--theme-rgb), 0.1)) 1px, transparent 1px);
  background-size: 40px 40px;
  animation: gridMove 20s linear infinite;
}

.tech-lines {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: repeating-linear-gradient(
    0deg,
    transparent,
    transparent 2px,
    var(--line-color, rgba(var(--theme-rgb), 0.05)) 2px,
    var(--line-color, rgba(var(--theme-rgb), 0.05)) 4px
  );
  animation: linesMove 10s linear infinite;
}

.tech-particles {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
}

.tech-particles::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image: 
    radial-gradient(circle at 10% 20%, var(--theme-color) 2px, transparent 2px),
    radial-gradient(circle at 30% 40%, var(--theme-color) 1px, transparent 1px),
    radial-gradient(circle at 70% 80%, var(--theme-color) 1px, transparent 1px),
    radial-gradient(circle at 90% 30%, var(--theme-color) 2px, transparent 2px);
  background-size: 100px 100px;
  animation: particlesFloat 20s linear infinite;
  opacity: 0.3;
}

@keyframes gridMove {
  0% { background-position: 0 0; }
  100% { background-position: 40px 40px; }
}

@keyframes linesMove {
  0% { transform: translateX(0); }
  100% { transform: translateX(-51px); }
}

@keyframes particlesFloat {
  0% { background-position: 0 0; }
  100% { background-position: 100px 100px; }
}

/* 聊天容器 */
.chat-container {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 70px);
  background: linear-gradient(135deg, #0a0a1a 0%, #16162d 100%);
  color: #ffffff;
  position: relative;
  overflow: hidden;
}

/* 聊天头部 */
.chat-header {
  padding: 15px 20px;
  background: rgba(26, 26, 46, 0.8);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(68, 174, 255, 0.2);
  z-index: 10;
}

.chat-header-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
}

.title-section {
  display: flex;
  align-items: center;
  gap: 10px;
}

.title-icon {
  font-size: 24px;
  color: var(--theme-color);
}

.chat-header h1 {
  margin: 0;
  font-size: 24px;
  background: linear-gradient(45deg, var(--theme-color), var(--accent-color, #3b82f6));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  font-weight: 700;
}

.header-controls {
  display: flex;
  gap: 10px;
}

.mode-switch {
  display: flex;
  align-items: center;
  gap: 15px;
  flex-wrap: wrap;
}

.mode-label {
  font-size: 14px;
  color: #8884d8;
}

.mode-btn {
  background-color: #1e3a8a;
  color: #93c5fd;
  border: 1px solid #3b82f6;
  padding: 5px 10px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.3s ease;
  font-size: 14px;
}

.mode-btn:hover {
  background-color: #3b82f6;
  color: white;
  box-shadow: 0 0 10px rgba(96, 165, 250, 0.5);
}

.mode-btn.active {
  background-color: #3b82f6;
  color: white;
  box-shadow: 0 0 10px rgba(96, 165, 250, 0.5);
}

.status-info {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 15px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: 500;
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.3);
}

.status-info.online {
  background: rgba(74, 222, 128, 0.1);
  border: 1px solid rgba(74, 222, 128, 0.3);
  color: #4ade80;
}

.status-info.offline {
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.3);
  color: #f59e0b;
}

.theme-info, .time-info {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 14px;
  color: #8884d8;
}

/* 设置按钮样式 */
.settings-button {
  background-color: var(--btn-bg);
  color: var(--btn-color);
  border: 1px solid var(--btn-color);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  padding: 8px 16px;
  border-radius: 24px;
  font-weight: 500;
  backdrop-filter: blur(10px);
}

/* 语音播放/静音切换按钮样式 */
.voice-toggle-button {
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  padding: 8px 16px;
  border-radius: 24px;
  font-weight: 500;
  backdrop-filter: blur(10px);
}

.voice-toggle-button[type="success"] {
  background: linear-gradient(135deg, #10b981 0%, #059669 100%);
  border: none;
  color: white;
}

.voice-toggle-button[type="info"] {
  background: linear-gradient(135deg, #6b7280 0%, #4b5563 100%);
  border: none;
  color: white;
}

.voice-toggle-button:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
}

.voice-toggle-button:active {
  transform: translateY(0);
}

.settings-button::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 50%;
  width: 0;
  height: 0;
  background: rgba(255, 255, 255, 0.3);
  border-radius: 50%;
  transform: translate(-50%, -50%);
  transition: width 0.6s, height 0.6s;
}

.settings-button:hover {
  background-color: var(--btn-hover);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
}

.settings-button:hover::before {
  width: 300px;
  height: 300px;
}

.settings-button:active {
  transform: translateY(0);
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
  color: #ffffff;
}

.color-input-group .el-slider {
  margin-left: 10px;
}

.color-preview {
  text-align: center;
  padding: 20px;
  background: rgba(26, 26, 46, 0.8);
  border-radius: 8px;
  border: 1px solid rgba(68, 174, 255, 0.2);
}

.preview-label {
  font-weight: 500;
  margin-bottom: 15px;
  color: #ffffff;
}

.preview-box {
  width: 100px;
  height: 100px;
  margin: 0 auto 15px;
  border-radius: 50%;
  border: 2px solid rgba(68, 174, 255, 0.3);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.preview-text {
  font-family: monospace;
  color: #8884d8;
}

.dialog-footer {
  text-align: right;
}

/* 消息区域 */
.messages {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 20px;
  position: relative;
  z-index: 1;
}

/* 欢迎消息 */
.welcome-message {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 30px;
  margin: 20px auto;
  max-width: 600px;
  background: rgba(26, 26, 46, 0.7);
  border: 1px solid rgba(68, 174, 255, 0.2);
  border-radius: 15px;
  backdrop-filter: blur(10px);
}

.welcome-icon {
  position: relative;
  width: 80px;
  height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--theme-color);
  color: #0a0a1a;
  font-size: 40px;
  box-shadow: 0 0 30px var(--theme-color);
}

.welcome-icon .pulse-animation {
  position: absolute;
  top: -10px;
  left: -10px;
  right: -10px;
  bottom: -10px;
  border-radius: 50%;
  border: 2px solid var(--theme-color);
  animation: pulse 2s infinite;
}

.welcome-text h2 {
  margin: 0 0 10px 0;
  font-size: 24px;
  color: #ffffff;
}

.welcome-text p {
  margin: 0 0 15px 0;
  color: #8884d8;
  line-height: 1.6;
}

.connection-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 15px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: 500;
}

.connection-status.online {
  background: rgba(74, 222, 128, 0.1);
  border: 1px solid rgba(74, 222, 128, 0.3);
  color: #4ade80;
}

.connection-status.offline {
  background: rgba(245, 158, 11, 0.1);
  border: 1px solid rgba(245, 158, 11, 0.3);
  color: #f59e0b;
}

@keyframes pulse {
  0% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.7; transform: scale(1.05); }
  100% { opacity: 1; transform: scale(1); }
}

/* 消息样式 */
.message-wrapper {
  display: flex;
  gap: 15px;
  margin-bottom: 20px;
  animation: fadeIn 0.3s ease;
}

.message-wrapper.bot {
  align-self: flex-start;
}

.message-wrapper.user {
  align-self: flex-end;
  justify-content: flex-end;
}

.message-body {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: 70%;
}

.message-wrapper.user .message-body {
  align-items: flex-end;
}

.sender-name {
  font-size: 12px;
  color: #94a3b8;
  margin: 0 0 6px 4px;
}

.message-wrapper.user .sender-name {
  margin: 0 4px 6px 0;
}

.avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: white;
  font-size: 18px;
}

.avatar-image {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: inherit;
  display: block;
}

.avatar-fallback-text {
  font-weight: 700;
  font-size: 18px;
  line-height: 1;
}

.message {
  display: inline-block;
  max-width: 100%;
  padding: 15px;
  border-radius: 18px;
  position: relative;
  word-wrap: break-word;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.message.bot {
  background-color: var(--bg-secondary);
  border: 1px solid var(--border-color);
  color: var(--text-primary);
  border-bottom-left-radius: 5px;
}

.message.user {
  background: linear-gradient(45deg, var(--theme-color), var(--accent-color, #3b82f6));
  color: white;
  border-bottom-right-radius: 5px;
  box-shadow: 0 2px 8px var(--theme-color);
}

.message-content {
  line-height: 1.5;
  margin-bottom: 10px;
  white-space: pre-wrap;
  word-break: break-word;
}

.voice-message-card {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: min(320px, 62vw);
  max-width: 100%;
}

.voice-playback-button {
  width: 42px;
  height: 42px;
  border: 1px solid rgba(255, 255, 255, 0.45);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex: 0 0 auto;
  transition: transform 0.2s ease, background 0.2s ease;
}

.voice-playback-button:hover:not(:disabled),
.voice-playback-button.playing {
  transform: scale(1.06);
  background: rgba(255, 255, 255, 0.28);
}

.voice-playback-button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.voice-message-main {
  min-width: 0;
  flex: 1;
}

.voice-message-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 12px;
  opacity: 0.92;
}

.voice-message-type {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-weight: 700;
}

.voice-message-duration {
  font-variant-numeric: tabular-nums;
}

.voice-transcript {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  line-height: 1.45;
}

.voice-transcript-label {
  flex: 0 0 auto;
  padding: 2px 6px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.18);
  font-size: 12px;
  font-weight: 700;
}

.voice-transcript-text {
  min-width: 0;
  word-break: break-word;
  white-space: pre-wrap;
}

.message-time {
  font-size: 12px;
  opacity: 0.7;
  text-align: right;
}

.message-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  font-style: italic;
}

.loading-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 640px) {
  .message-wrapper {
    gap: 12px;
  }

  .message {
    max-width: 78%;
  }
}

/* 语音识别区域样式 */
.voice-recognition-wrapper {
  margin-top: 1rem;
}

.voice-recognition-bubble {
  background-color: var(--bg-secondary);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 1rem;
  display: flex;
  align-items: center;
  gap: 1rem;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
  backdrop-filter: blur(10px);
  border-left: 3px solid var(--theme-color);
}

.voice-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 50px;
  height: 50px;
  background-color: var(--bg-primary);
  border-radius: 50%;
  border: 2px solid var(--theme-color);
}

.voice-wave {
  display: flex;
  align-items: center;
  gap: 2px;
  height: 40px;
  justify-content: center;
}

.voice-wave span {
  width: 3px;
  height: 10px;
  background-color: var(--theme-color);
  border-radius: 2px;
  animation: voiceWave 1.2s ease-in-out infinite;
}

.voice-wave span:nth-child(1) { animation-delay: 0s; }
.voice-wave span:nth-child(2) { animation-delay: 0.1s; }
.voice-wave span:nth-child(3) { animation-delay: 0.2s; }
.voice-wave span:nth-child(4) { animation-delay: 0.3s; }
.voice-wave span:nth-child(5) { animation-delay: 0.4s; }

@keyframes voiceWave {
  0%, 100% { height: 10px; opacity: 0.7; }
  50% { height: 30px; opacity: 1; transform: translateY(-5px); }
}

.voice-text {
  flex: 1;
}

.voice-text-label {
  font-size: 0.9rem;
  color: var(--theme-color);
  margin-bottom: 4px;
  font-weight: 500;
}

.voice-text-content {
  font-family: 'Courier New', monospace;
  background-color: var(--bg-primary);
  padding: 8px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-color);
  word-break: break-all;
}

.voice-quality {
  display: flex;
  flex-direction: column;
  margin-left: 12px;
  font-size: 12px;
  color: #a5b4fc;
  max-width: 180px;
}

.voice-quality-label {
  font-weight: 500;
}

.voice-quality-tip {
  margin-top: 2px;
  opacity: 0.9;
}

.voice-mode-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}

.voice-mode-label {
  font-size: 12px;
  color: #a5b4fc;
}

.voice-mode-group :deep(.el-radio-button__inner) {
  padding: 4px 10px;
  font-size: 12px;
}

.retry-voice-button {
  margin-right: 8px;
}

.stop-record-button {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s ease;
  border: none !important;
  box-shadow: 0 0 15px rgba(239, 68, 68, 0.5);
}

.stop-record-button:hover {
  transform: scale(1.1);
  box-shadow: 0 0 20px rgba(239, 68, 68, 0.7);
}

@keyframes particleFloat {
  0%, 100% { transform: translate(0, 0); }
  25% { transform: translate(5px, -5px); }
  50% { transform: translate(0, 10px); }
  75% { transform: translate(-5px, -5px); }
}

@keyframes gridMove {
  0% { background-position: 0 0; }
  100% { background-position: 40px 40px; }
}

@keyframes linesMove {
  0% { transform: translateX(0); }
  100% { transform: translateX(-51px); }
}

/* 现代输入区域样式 */
.modern-input-area {
  padding: 1.5rem;
  background-color: var(--bg-secondary);
  border-top: 1px solid var(--border-color);
  box-shadow: 0 -2px 4px rgba(0, 0, 0, 0.1);
  position: sticky;
  bottom: 0;
  z-index: 20;
}

.input-container {
  width: 100%;
}

/* 文本输入框样式 */
.modern-textarea {
  width: 100%;
  border: 1px solid #334155;
  border-radius: 16px;
  background-color: #1e293b;
  color: #f8fafc;
  font-size: 16px;
  line-height: 1.5;
  transition: all 0.3s ease;
  margin-bottom: 1rem;
}

.modern-textarea .el-textarea__inner {
  background-color: transparent !important;
  border: none !important;
  color: #f8fafc !important;
  padding: 16px !important;
  font-size: 16px !important;
  min-height: 80px !important;
  border-radius: 16px !important;
  resize: vertical;
}

.modern-textarea .el-textarea__inner:focus {
  box-shadow: 0 0 0 3px var(--input-focus)30 !important;
  outline: none;
}

/* 工具栏样式 */
.modern-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
}

.toolbar-left {
  display: flex;
  gap: 16px;
  align-items: center;
}

.toolbar-right {
  display: flex;
  gap: 20px;
  align-items: center;
}

/* 高级语音输入组件 */
.advanced-voice-input {
  display: flex;
  align-items: center;
  gap: 12px;
}

.voice-button-container {
  position: relative;
  width: 56px;
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  cursor: pointer;
  transition: all 0.3s ease;
  background-color: var(--theme-color);
  color: white;
  box-shadow: 0 0 15px var(--theme-color);
}

.voice-button-container:hover {
  transform: scale(1.1);
  box-shadow: 0 0 25px var(--theme-color);
}

.voice-button-container.recording {
  background-color: var(--recording-color, #ef4444);
  box-shadow: 0 0 15px var(--recording-color, #ef4444);
}

.voice-button-container.recording .voice-icon {
  /* 移除可能覆盖输入框的pulse动画 */
  animation: none;
  box-shadow: 0 0 8px var(--recording-color, #ef4444);
}

.voice-button-inner {
  position: relative;
  z-index: 2;
}

.voice-ripple {
  position: absolute;
  top: 5px;
  left: 5px;
  width: calc(100% - 10px);
  height: calc(100% - 10px);
  border-radius: 50%;
  background-color: var(--theme-color);
  opacity: 0.3;
  animation: ripple 2s infinite;
}

.voice-button-container.recording .voice-ripple {
  background-color: var(--recording-color, #ef4444);
}

@keyframes ripple {
  0% {
    transform: scale(1);
    opacity: 0.3;
  }
  100% {
    transform: scale(1.2); /* 减小扩散范围，从1.5改为1.2 */
    opacity: 0;
  }
}

.voice-wave {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  align-items: center;
  gap: 2px;
}

.voice-wave span {
  width: 2px;
  height: 10px;
  background-color: white;
  border-radius: 2px;
  animation: wave 1.2s ease-in-out infinite;
}

.voice-wave span:nth-child(1) { animation-delay: 0s; }
.voice-wave span:nth-child(2) { animation-delay: 0.1s; }
.voice-wave span:nth-child(3) { animation-delay: 0.2s; }
.voice-wave span:nth-child(4) { animation-delay: 0.3s; }
.voice-wave span:nth-child(5) { animation-delay: 0.4s; }

@keyframes wave {
  0%, 100% { height: 10px; opacity: 0.7; }
  50% { height: 20px; opacity: 1; }
}

.recording-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border: 1px solid;
  border-radius: 20px;
  font-size: 14px;
  background: rgba(239, 68, 68, 0.1);
  color: #ef4444;
}

.recording-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: #ef4444;
  animation: blink 1s infinite;
}

@keyframes blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.recording-time {
  font-family: 'Courier New', monospace;
  font-weight: bold;
}

.voice-input-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: #8884d8;
}

/* 输入统计 */
.input-stats {
  display: flex;
  align-items: center;
  gap: 15px;
}

.char-count {
  font-size: 14px;
  color: #8884d8;
}

.clear-button {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  color: #8884d8;
  cursor: pointer;
  transition: color 0.3s;
}

.clear-button:hover {
  color: #ef4444;
}

/* 发送按钮 */
.modern-send-button {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 12px 24px;
  border-radius: 24px;
  font-weight: 500;
  transition: all 0.3s ease;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.modern-send-button:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.2);
}

.modern-send-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

/* 连接状态 */
.connection-status {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: 500;
  background: rgba(59, 130, 246, 0.1);
  color: #3b82f6;
  border: 1px solid rgba(59, 130, 246, 0.3);
}

.connection-status.online {
  background: rgba(74, 222, 128, 0.1);
  color: #4ade80;
  border-color: rgba(74, 222, 128, 0.3);
}

.connection-status.offline {
  background: rgba(245, 158, 11, 0.1);
  color: #f59e0b;
  border-color: rgba(245, 158, 11, 0.3);
}

/* 通知气泡样式 */
.notification {
  position: fixed;
  top: 20px;
  right: 20px;
  background-color: var(--bg-secondary);
  color: var(--text-primary);
  padding: 12px 20px;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
  z-index: 1000;
  display: flex;
  align-items: center;
  gap: 10px;
  backdrop-filter: blur(10px);
  border: 1px solid var(--border-color);
  max-width: 300px;
  word-wrap: break-word;
  transition: all 0.3s ease;
}

.notification:hover {
  transform: translateX(-5px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.4);
}

.notification.success {
  border-left: 4px solid #4ade80;
  background-color: rgba(74, 222, 128, 0.1);
  border-color: #4ade8030;
}

.notification.error {
  border-left: 4px solid #ef4444;
  background-color: rgba(239, 68, 68, 0.1);
  border-color: #ef444430;
}

.notification.warning {
  border-left: 4px solid #f59e0b;
  background-color: rgba(245, 158, 11, 0.1);
  border-color: #f59e0b30;
}

.notification.info {
  border-left: 4px solid #3b82f6;
  background-color: rgba(59, 130, 246, 0.1);
  border-color: #3b82f630;
}

.notification-content {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

/* 通知动画 */
.notification-fade-enter-active,
.notification-fade-leave-active {
  transition: all 0.3s cubic-bezier(0.68, -0.55, 0.27, 1.55);
}

.notification-fade-enter-from {
  opacity: 0;
  transform: translateX(100%) translateY(-20px);
}

.notification-fade-leave-to {
  opacity: 0;
  transform: translateX(100%) translateY(20px);
}

.chat-container {
  -ms-overflow-style: none;
  scrollbar-width: none;
}

.chat-container::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.chat-container * {
  -ms-overflow-style: none;
  scrollbar-width: none;
}

.chat-container *::-webkit-scrollbar {
  width: 0;
  height: 0;
}

@media (max-width: 768px) {
  .chat-container {
    height: calc(100vh - 65px);
  }
}

/* 响应式设置 */
@media (max-width: 768px) {
  .chat-header {
    padding: 10px;
  }
  
  .chat-header-top {
    flex-direction: column;
    gap: 10px;
    text-align: center;
  }
  
  .mode-switch {
    justify-content: center;
    flex-wrap: wrap;
  }
  
  .message {
    max-width: 90%;
  }
  
  .real-time-updates {
    flex-direction: column;
    gap: 4px;
    font-size: 10px;
    padding: 4px 8px;
  }
  
  .update-item {
    text-align: center;
  }
}

/* 实时更新区域样式 */
.real-time-updates {
  display: flex;
  justify-content: space-between;
  padding: 6px 12px;
  background-color: rgba(59, 130, 246, 0.1);
  border-radius: 6px;
  font-size: 11px;
  backdrop-filter: blur(10px);
  margin-top: 8px;
}

.real-time-updates:hover {
  opacity: 1;
}

.update-item {
  padding: 0.5rem;
  border-radius: 8px;
  font-size: 0.9rem;
  background-color: var(--bg-secondary);
  border: 1px solid var(--border-color);
  transition: all 0.3s ease;
  color: var(--text-primary);
}

.update-item.status-info.online {
  border-left: 4px solid #4caf50;
  background-color: rgba(76, 175, 80, 0.1);
}

.update-item.status-info.offline {
  border-left: 4px solid #ff9800;
  background-color: rgba(255, 152, 0, 0.1);
}

.update-item.theme-info {
  border-left: 4px solid var(--theme-color) !important;
  background-color: var(--theme-color)20 !important;
  color: var(--theme-color) !important;
  transition: all 0.3s ease;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.update-item.time-info {
  background-color: rgba(139, 92, 246, 0.1);
  color: #a855f7;
  animation: pulse 2s infinite;
}

/* 确保输入框功能正常 */
input:focus {
  outline: none;
  box-shadow: 0 0 0 3px var(--focus-glow, rgba(59, 130, 246, 0.5));
  border-color: var(--theme-color, #3b82f6);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* 科技感加载动画 */
.loading-spin {
  animation: spin 1s linear infinite;
  color: var(--theme-color, #3b82f6);
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* 光标样式 */
.cursor-pointer {
  cursor: pointer;
  transition: transform 0.2s ease;
}

.cursor-pointer:hover {
  transform: translateY(-1px);
}

/* 增强的按钮悬停效果 */
.btn-hover-effect {
  position: relative;
  overflow: hidden;
}

.btn-hover-effect::after {
  content: '';
  position: absolute;
  top: 50%;
  left: 50%;
  width: 5px;
  height: 5px;
  background: rgba(255, 255, 255, 0.5);
  opacity: 0;
  border-radius: 100%;
  transform: scale(1, 1) translate(-50%, -50%);
  transform-origin: 50% 50%;
}

.btn-hover-effect:hover::after {
  animation: ripple 0.5s ease-out;
}

@keyframes ripple {
  0% {
    transform: scale(0, 0);
    opacity: 0.5;
  }
  100% {
    transform: scale(20, 20);
    opacity: 0;
  }
}

/* 历史对话按钮样式 */
.history-button {
  background-color: var(--btn-bg);
  color: var(--btn-color);
  border: 1px solid var(--btn-color);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  padding: 8px 16px;
  border-radius: 24px;
  font-weight: 500;
  backdrop-filter: blur(10px);
}

.history-button:hover {
  background-color: var(--btn-hover);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
}

/* 新对话按钮样式 */
.new-conversation-button {
  background-color: var(--btn-bg);
  color: var(--btn-color);
  border: 1px solid var(--btn-color);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  padding: 8px 16px;
  border-radius: 24px;
  font-weight: 500;
  backdrop-filter: blur(10px);
}

.new-conversation-button:hover {
  background-color: var(--btn-hover);
  color: white;
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.25);
}

/* 历史对话列表对话框样式 */
.conversation-list-dialog .el-dialog__body {
  padding: 20px;
}

.conversation-list-content {
  min-height: 300px;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 15px;
  padding: 60px 20px;
  color: #8884d8;
}

.loading-state .loading-icon {
  font-size: 32px;
  animation: spin 1s linear infinite;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 20px;
  padding: 60px 20px;
  color: #8884d8;
}

.empty-state .empty-icon {
  font-size: 64px;
  opacity: 0.5;
}

.empty-state p {
  margin: 0;
  font-size: 16px;
}

.conversation-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 400px;
  overflow-y: auto;
}

.conversation-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 15px 20px;
  background: rgba(26, 26, 46, 0.7);
  border: 1px solid rgba(68, 174, 255, 0.2);
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s ease;
  backdrop-filter: blur(10px);
}

.conversation-item:hover {
  background: rgba(68, 174, 255, 0.1);
  border-color: rgba(68, 174, 255, 0.4);
  transform: translateX(5px);
}

.conversation-item.active {
  background: rgba(68, 174, 255, 0.15);
  border-color: rgba(68, 174, 255, 0.6);
  box-shadow: 0 0 15px rgba(68, 174, 255, 0.3);
}

.conversation-info {
  flex: 1;
  min-width: 0;
}

.conversation-title {
  font-size: 16px;
  font-weight: 500;
  color: #ffffff;
  margin-bottom: 5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conversation-time {
  font-size: 12px;
  color: #8884d8;
}

.conversation-actions {
  display: flex;
  gap: 10px;
  margin-left: 15px;
}

.conversation-actions .el-button {
  opacity: 0;
  transition: opacity 0.3s ease;
}

.conversation-item:hover .conversation-actions .el-button {
  opacity: 1;
}
</style>
