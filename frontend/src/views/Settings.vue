<template>
  <div class="settings-container">
    <!-- 机器人风格背景装饰 -->
    <div class="robot-bg-decoration">
      <div class="floating-particles"></div>
      <div class="scan-lines"></div>
      <div class="hologram-effect"></div>
    </div>
    
    <div class="settings-header">
      <div class="back-button" @click="goBack">
        <el-icon><ArrowLeft /></el-icon>
        <span>返回</span>
      </div>
      <h1 class="page-title" :style="pageTitleStyle">系统设置</h1>
      <div class="settings-actions">
        <el-button @click="resetSettings">重置</el-button>
        <el-button type="primary" @click="saveSettings">保存设置</el-button>
      </div>
    </div>

      <div class="settings-content">
      <!-- 工作模式设置 -->
      <div class="settings-card" :style="cardStyle">
        <div class="card-header">
          <el-icon class="card-icon"><Connection /></el-icon>
          <h2>工作模式</h2>
        </div>
        <div class="mode-switch-container">
          <div 
            class="mode-option" 
            :class="{ 'active': mode === 'online' }" 
            @click="handleModeChange('online')"
          >
            <h3>在线模式</h3>
            <p>云端AI处理，提供增强语音识别与智能响应</p>
          </div>
          <div 
            class="mode-option" 
            :class="{ 'active': mode === 'offline' }" 
            @click="handleModeChange('offline')"
          >
            <h3>离线模式</h3>
            <p>本地处理，保护隐私，无需网络连接</p>
          </div>
        </div>
      </div>

      <!-- 语音设置 -->
      <div class="settings-card" :style="cardStyle">
        <div class="card-header">
          <el-icon class="card-icon"><Microphone /></el-icon>
          <h2>语音设置</h2>
        </div>
        <div class="form-item">
          <label>语音识别灵敏度</label>
          <el-slider v-model="voiceSensitivity" :min="1" :max="10"></el-slider>
        </div>
        <div class="form-item">
          <label>语音提示音</label>
          <el-switch v-model="soundEnabled"></el-switch>
        </div>
        <div class="form-item">
          <label>语音合成音量</label>
          <el-slider v-model="voiceVolume" :min="0" :max="100"></el-slider>
        </div>
        <div class="form-item">
          <label>语音合成语速</label>
          <el-slider v-model="voiceSpeed" :min="0.5" :max="2" :step="0.1"></el-slider>
        </div>
        <div class="form-item">
          <label>语音性别</label>
          <el-radio-group v-model="voiceGender">
            <el-radio label="female">女声</el-radio>
            <el-radio label="male">男声</el-radio>
          </el-radio-group>
        </div>
        <div class="form-item">
          <label>语音测试</label>
          <div class="voice-test-container">
            <el-input 
              v-model="testText" 
              placeholder="输入测试文本" 
              class="test-input"
            ></el-input>
            <el-button 
              @click="testVoice" 
              type="primary" 
              class="test-button"
            >
              测试语音
            </el-button>
          </div>
        </div>
      </div>

      <!-- 界面设置 -->
      <div class="settings-card" :style="cardStyle">
        <div class="card-header">
          <el-icon class="card-icon"><Monitor /></el-icon>
          <h2>界面设置</h2>
        </div>
        <div class="form-item">
          <label>字体大小</label>
          <el-select v-model="fontSize">
            <el-option label="小" value="small"></el-option>
            <el-option label="中" value="medium"></el-option>
            <el-option label="大" value="large"></el-option>
          </el-select>
        </div>
        <div class="form-item">
          <label>动画效果</label>
          <el-switch v-model="animationsEnabled"></el-switch>
        </div>
      </div>

      <!-- 主题设置 -->
      <div class="settings-card" :style="cardStyle">
        <div class="card-header">
          <el-icon class="card-icon"><Brush /></el-icon>
          <h2>主题设置</h2>
        </div>
        <div class="form-item">
          <label>调色板</label>
          <div class="theme-row">
            <input class="theme-color-picker" type="color" v-model="themeHex" @input="updateThemeFromHex" />
            <el-input class="theme-hex-input" v-model="themeHex" @input="updateThemeFromHex" />
            <div class="theme-preview" :style="{ backgroundColor: themeHex }"></div>
          </div>
        </div>
        <div class="form-item">
          <label>自定义 RGB</label>
          <div class="theme-sliders">
            <div class="theme-slider">
              <div class="theme-slider-label">R</div>
              <el-slider v-model="themeDraft.r" :min="0" :max="255" show-input @input="updateThemeFromRgb" />
            </div>
            <div class="theme-slider">
              <div class="theme-slider-label">G</div>
              <el-slider v-model="themeDraft.g" :min="0" :max="255" show-input @input="updateThemeFromRgb" />
            </div>
            <div class="theme-slider">
              <div class="theme-slider-label">B</div>
              <el-slider v-model="themeDraft.b" :min="0" :max="255" show-input @input="updateThemeFromRgb" />
            </div>
          </div>
        </div>
        <div class="form-item">
          <label>预设方案</label>
          <div class="theme-presets">
            <button
              v-for="preset in themePresets"
              :key="preset.name"
              type="button"
              class="theme-preset"
              @click="applyThemePreset(preset)"
            >
              <span class="theme-preset-swatch" :style="{ backgroundColor: preset.hex }"></span>
              <span class="theme-preset-name">{{ preset.name }}</span>
            </button>
          </div>
        </div>
        <div class="form-item theme-actions">
          <el-button type="warning" @click="resetTheme">重置默认主题</el-button>
        </div>
      </div>

      <!-- 高级设置 -->
      <div class="settings-card" :style="cardStyle">
        <div class="card-header">
          <el-icon class="card-icon"><Setting /></el-icon>
          <h2>高级设置</h2>
        </div>
        <div class="form-item">
          <label>语音识别引擎</label>
          <el-select v-model="speechEngine">
            <el-option label="Whisper" value="whisper"></el-option>
            <el-option label="系统默认" value="default"></el-option>
          </el-select>
        </div>
        <div class="form-item" v-if="speechEngine === 'whisper'">
          <label>Whisper Beam Size</label>
          <div class="beam-size-container" style="width: 100%">
            <el-slider v-model="whisperBeamSize" :min="1" :max="10" show-input></el-slider>
            <div class="setting-hint" style="font-size: 12px; color: #999; margin-top: 5px;">值越大识别越准确但速度越慢 (推荐: 1-2，连续语音场景优先 1)</div>
          </div>
        </div>
        <div class="form-item" v-if="speechEngine === 'whisper'">
          <label>Whisper 设备</label>
          <el-select v-model="whisperDevice">
            <el-option label="自动" value="auto"></el-option>
            <el-option label="GPU" value="gpu"></el-option>
            <el-option label="CPU" value="cpu"></el-option>
          </el-select>
          <div class="whisper-runtime-panel" :class="whisperRuntimePanelClass">
            <div class="whisper-runtime-row">
              <span class="whisper-runtime-label">实际使用</span>
              <span class="whisper-runtime-value">{{ whisperRuntimeDeviceLabel }}</span>
            </div>
            <div class="whisper-runtime-meta">
              <span>GPU 检测: {{ whisperCudaAvailabilityLabel }}</span>
              <span>引擎: {{ whisperEngineLabel }}</span>
              <span v-if="whisperModelName">模型: {{ whisperModelName }}</span>
            </div>
            <div class="setting-hint whisper-runtime-hint">{{ whisperRuntimeHint }}</div>
          </div>
        </div>
        <div class="form-item">
          <label>自动播放回复</label>
          <el-switch v-model="autoPlayResponse"></el-switch>
        </div>
      </div>

      <!-- 关于 -->
      <div class="settings-card" :style="cardStyle">
        <div class="card-header">
          <el-icon class="card-icon"><InfoFilled /></el-icon>
          <h2>关于</h2>
        </div>
        <div class="about-content">
          <div class="app-name"><el-icon class="robot-icon"><Cpu /></el-icon> 智能语音助手</div>
          <div class="app-version">版本: {{ appVersion }}</div>
          <div class="app-description">智能语音交互系统，为您提供便捷的语音服务体验</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, inject, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, Connection, Microphone, Monitor, Setting, InfoFilled, Cpu, Brush } from '@element-plus/icons-vue'
import { getAppMode, getAsrStatus, getIsOnline, setAppMode, updateOnlineStatus } from '../utils/api.js'

export default {
  name: 'Settings',
  components: {
    ArrowLeft,
    Connection,
    Microphone,
    Monitor,
    Setting,
    InfoFilled,
    Cpu,
    Brush
  },
  setup() {
    const router = useRouter()
    const injectedAppMode = inject('appMode', ref(getAppMode()))
    const injectedEnableAnimations = inject('enableAnimations', ref(true))
    const injectedTheme = inject('currentTheme', ref('#00ffff'))
    const injectedThemeRgb = inject('themeRgb', ref({ r: 0, g: 255, b: 255 }))
    const injectedSetThemeRgb = inject('setThemeRgb', null)

    const mode = ref(getAppMode())
    const voiceSensitivity = ref(5)
    const soundEnabled = ref(true)
    const voiceVolume = ref(80)
    const voiceSpeed = ref(1.0)
    const voiceGender = ref('female') // 'male' or 'female'
    const fontSize = ref('medium')
    const animationsEnabled = ref(injectedEnableAnimations.value)
    const speechEngine = ref('whisper')
    const whisperBeamSize = ref(1)
    const whisperDevice = ref('auto')
    const autoPlayResponse = ref(true)
    const appVersion = ref('1.0.0')
    const whisperRuntimeStatus = ref({
      loading: false,
      checked: false,
      error: '',
      engine: '',
      modelName: '',
      cudaAvailable: false,
      cudaBackend: '',
      deviceUsed: '',
      runtimeError: '',
      cudaRuntimeBroken: false,
    })
    const testText = ref('你好，这是一个语音测试')
    const pageTitleStyle = computed(() => ({
      color: injectedTheme.value
    }))
    const cardStyle = computed(() => ({
      borderColor: injectedTheme.value
    }))

    const clampByte = (value) => {
      const n = Number(value)
      if (!Number.isFinite(n)) return 0
      return Math.max(0, Math.min(255, Math.round(n)))
    }

    const rgbToHex = (rgb) => {
      const r = clampByte(rgb?.r)
      const g = clampByte(rgb?.g)
      const b = clampByte(rgb?.b)
      const toHex = (v) => v.toString(16).padStart(2, '0')
      return `#${toHex(r)}${toHex(g)}${toHex(b)}`.toLowerCase()
    }

    const parseHexToRgb = (hex) => {
      if (typeof hex !== 'string') return null
      const raw = hex.trim()
      const match = /^#?([0-9a-fA-F]{6})$/.exec(raw)
      if (!match) return null
      const v = match[1]
      return {
        r: parseInt(v.slice(0, 2), 16),
        g: parseInt(v.slice(2, 4), 16),
        b: parseInt(v.slice(4, 6), 16),
      }
    }

    const themeDraft = ref({ r: 0, g: 255, b: 255 })
    const themeHex = ref('#00ffff')
    const themePresets = ref([
      { name: '默认青', hex: '#00ffff', rgb: { r: 0, g: 255, b: 255 } },
      { name: '天空蓝', hex: '#00a8ff', rgb: { r: 0, g: 168, b: 255 } },
      { name: '薄荷绿', hex: '#4ecdc4', rgb: { r: 78, g: 205, b: 196 } },
      { name: '霓虹粉', hex: '#ff6b6b', rgb: { r: 255, g: 107, b: 107 } },
      { name: '紫电', hex: '#8a2be2', rgb: { r: 138, g: 43, b: 226 } },
    ])

    const syncThemeDraft = (rgb) => {
      const normalized = { r: clampByte(rgb?.r), g: clampByte(rgb?.g), b: clampByte(rgb?.b) }
      themeDraft.value = normalized
      themeHex.value = rgbToHex(normalized)
    }

    let themeApplyTimer = null
    const applyThemeDebounced = (rgb) => {
      if (themeApplyTimer) window.clearTimeout(themeApplyTimer)
      themeApplyTimer = window.setTimeout(() => {
        if (typeof injectedSetThemeRgb === 'function') {
          injectedSetThemeRgb(rgb, { persist: true, emit: true })
        } else {
          window.dispatchEvent(new CustomEvent('themeChanged', { detail: rgb }))
        }
      }, 150)
    }

    const updateThemeFromRgb = () => {
      const rgb = { r: clampByte(themeDraft.value.r), g: clampByte(themeDraft.value.g), b: clampByte(themeDraft.value.b) }
      themeHex.value = rgbToHex(rgb)
      applyThemeDebounced(rgb)
    }

    const updateThemeFromHex = (value) => {
      const next = typeof value === 'string' ? value : themeHex.value
      const rgb = parseHexToRgb(next)
      if (!rgb) return
      syncThemeDraft(rgb)
      applyThemeDebounced(rgb)
    }

    const applyThemePreset = (preset) => {
      if (!preset) return
      syncThemeDraft(preset.rgb)
      applyThemeDebounced(preset.rgb)
    }

    const resetTheme = () => {
      const rgb = { r: 0, g: 255, b: 255 }
      syncThemeDraft(rgb)
      applyThemeDebounced(rgb)
    }

    const applyFontSizeClass = (size) => {
      if (typeof size !== 'string' || size.trim().length === 0) return
      document.documentElement.classList.remove('font-small', 'font-medium', 'font-large')
      document.documentElement.classList.add(`font-${size}`)
    }

    const applyAnimationsSetting = (enabled) => {
      const isEnabled = !!enabled
      document.documentElement.classList.toggle('no-animations', !isEnabled)
      document.documentElement.classList.toggle('animation-disabled', !isEnabled)
    }

    const formatWhisperDeviceLabel = (device) => {
      if (device === 'cuda' || device === 'gpu') return 'GPU'
      if (device === 'cpu') return 'CPU'
      if (device === 'auto') return '自动'
      return '--'
    }

    const whisperEngineLabel = computed(() => {
      if (!whisperRuntimeStatus.value.engine) return '--'
      if (whisperRuntimeStatus.value.engine === 'faster-whisper') return 'faster-whisper'
      if (whisperRuntimeStatus.value.engine === 'openai-whisper') return 'openai-whisper'
      return whisperRuntimeStatus.value.engine
    })

    const whisperModelName = computed(() => whisperRuntimeStatus.value.modelName || '')

    const whisperRuntimeDeviceLabel = computed(() => {
      if (whisperRuntimeStatus.value.loading) return '检测中...'
      if (whisperRuntimeStatus.value.error) return '--'
      return formatWhisperDeviceLabel(whisperRuntimeStatus.value.deviceUsed)
    })

    const whisperCudaAvailabilityLabel = computed(() => {
      if (whisperRuntimeStatus.value.loading) return '检测中'
      if (whisperRuntimeStatus.value.error) return '未知'

      const backendMap = {
        ctranslate2: 'CTranslate2',
        torch: 'PyTorch',
      }
      const backendLabel = backendMap[whisperRuntimeStatus.value.cudaBackend] || whisperRuntimeStatus.value.cudaBackend || ''
      const suffix = backendLabel ? ` (${backendLabel})` : ''
      return `${whisperRuntimeStatus.value.cudaAvailable ? '可用' : '不可用'}${suffix}`
    })

/* __BROKEN_WHISPER_RUNTIME_BLOCK__
    const whisperRuntimeHint = computed(() => {
      if (whisperRuntimeStatus.value.loading) {
        return '正在检测后端 Whisper 运行环境...'
      }
      if (whisperRuntimeStatus.value.error) {
        return `未能获取后端状态：${whisperRuntimeStatus.value.error}`
      }
      if (whisperDevice.value === 'gpu' && whisperRuntimeStatus.value.deviceUsed !== 'cuda') {
        return '已选择 GPU，但后端当前无法使用 CUDA，实际会自动回退到 CPU。'
      }
      if (whisperDevice.value === 'cpu') {
        return '当前已固定为 CPU 模式，新的语音识别请求会直接使用 CPU。'
      }
      if (whisperDevice.value === 'auto') {
        return `自动模式会按后端能力选择设备，当前将使用 ${whisperRuntimeDeviceLabel.value}。`
      }
      return '当前设置已切换为 GPU 模式，新的语音识别请求会优先使用 GPU。'
    })

    const whisperRuntimePanelClass = computed(() => {
      if (whisperRuntimeStatus.value.loading) return 'is-loading'
      if (whisperRuntimeStatus.value.error) return 'is-offline'
      if (whisperDevice.value === 'gpu' && whisperRuntimeStatus.value.deviceUsed !== 'cuda') return 'is-warning'
      if (whisperRuntimeStatus.value.deviceUsed === 'cuda') return 'is-gpu'
      return 'is-cpu'
    })

    const refreshWhisperRuntimeStatus = async () => {
      if (speechEngine.value !== 'whisper') return

      whisperRuntimeStatus.value = {
        ...whisperRuntimeStatus.value,
        loading: true,
        error: '',
      }

      const result = await getAsrStatus(whisperDevice.value)
      if (!result || !result.success) {
        whisperRuntimeStatus.value = {
          loading: false,
          checked: true,
          error: result?.message || '后端不可用',
          engine: '',
          modelName: '',
          cudaAvailable: false,
          cudaBackend: '',
          deviceUsed: '',
        }
        return
      }

      whisperRuntimeStatus.value = {
        loading: false,
        checked: true,
        error: '',
        engine: typeof result.engine === 'string' ? result.engine : '',
        modelName: typeof result.model_name === 'string' ? result.model_name.trim() : '',
        cudaAvailable: !!result.cuda_available,
        cudaBackend: typeof result.cuda_backend === 'string' ? result.cuda_backend : '',
        deviceUsed: typeof result.device_used === 'string' ? result.device_used : '',
      }
    }
__BROKEN_WHISPER_RUNTIME_BLOCK__ */

    const whisperRuntimeHint = computed(() => {
      if (whisperRuntimeStatus.value.loading) {
        return '正在检测后端 Whisper 运行环境...'
      }
      if (whisperRuntimeStatus.value.error) {
        return `未能获取后端状态：${whisperRuntimeStatus.value.error}`
      }
      if (whisperRuntimeStatus.value.runtimeError) {
        return `后端检测到 CUDA 运行时异常，已自动回退到 CPU：${whisperRuntimeStatus.value.runtimeError}`
      }
      if (whisperDevice.value === 'gpu' && whisperRuntimeStatus.value.deviceUsed !== 'cuda') {
        return '已选择 GPU，但后端当前无法使用 CUDA，实际会自动回退到 CPU。'
      }
      if (whisperDevice.value === 'cpu') {
        return '当前已固定为 CPU 模式，新的语音识别请求会直接使用 CPU。'
      }
      if (whisperDevice.value === 'auto') {
        return `自动模式会按后端能力选择设备，当前将使用 ${whisperRuntimeDeviceLabel.value}。`
      }
      return '当前设置已切换为 GPU 模式，新的语音识别请求会优先使用 GPU。'
    })

    const whisperRuntimePanelClass = computed(() => {
      if (whisperRuntimeStatus.value.loading) return 'is-loading'
      if (whisperRuntimeStatus.value.error) return 'is-offline'
      if (whisperRuntimeStatus.value.runtimeError) return 'is-warning'
      if (whisperDevice.value === 'gpu' && whisperRuntimeStatus.value.deviceUsed !== 'cuda') return 'is-warning'
      if (whisperRuntimeStatus.value.deviceUsed === 'cuda') return 'is-gpu'
      return 'is-cpu'
    })

    const refreshWhisperRuntimeStatus = async () => {
      if (speechEngine.value !== 'whisper') return

      whisperRuntimeStatus.value = {
        ...whisperRuntimeStatus.value,
        loading: true,
        error: '',
        runtimeError: '',
        cudaRuntimeBroken: false,
      }

      const result = await getAsrStatus(whisperDevice.value)
      if (!result || !result.success) {
        whisperRuntimeStatus.value = {
          loading: false,
          checked: true,
          error: result?.message || '后端不可用',
          engine: '',
          modelName: '',
          cudaAvailable: false,
          cudaBackend: '',
          deviceUsed: '',
          runtimeError: '',
          cudaRuntimeBroken: false,
        }
        return
      }

      whisperRuntimeStatus.value = {
        loading: false,
        checked: true,
        error: '',
        engine: typeof result.engine === 'string' ? result.engine : '',
        modelName: typeof result.model_name === 'string' ? result.model_name.trim() : '',
        cudaAvailable: !!result.cuda_available,
        cudaBackend: typeof result.cuda_backend === 'string' ? result.cuda_backend : '',
        deviceUsed: typeof result.device_used === 'string' ? result.device_used : '',
        runtimeError: typeof result.cuda_runtime_error === 'string' ? result.cuda_runtime_error.trim() : '',
        cudaRuntimeBroken: !!result.cuda_runtime_broken,
      }
    }

    let whisperStatusWatchReady = false
    
    // 返回上一页
    const goBack = () => {
      router.back()
    }
    
    // 处理模式切换
    const handleModeChange = async (newMode) => {
      if (newMode === 'online') {
        await updateOnlineStatus()
        if (!getIsOnline()) {
          ElMessage.error('后端不可用，无法切换到在线模式')
          mode.value = 'offline'
          setAppMode('offline')
          injectedAppMode.value = 'offline'
          return
        }
      }
      mode.value = newMode
      setAppMode(newMode)
      injectedAppMode.value = newMode
    }
    
    // 保存设置
    const saveSettings = () => {
      // 保存到localStorage
      const settings = {
        mode: mode.value,
        voiceSensitivity: voiceSensitivity.value,
        soundEnabled: soundEnabled.value,
        voiceVolume: voiceVolume.value,
        voiceSpeed: voiceSpeed.value,
        voiceGender: voiceGender.value,
        fontSize: fontSize.value,
        animationsEnabled: animationsEnabled.value,
        speechEngine: speechEngine.value,
        whisperBeamSize: whisperBeamSize.value,
        whisperDevice: whisperDevice.value,
        autoPlayResponse: autoPlayResponse.value
      }
      
      localStorage.setItem('appSettings', JSON.stringify(settings))
      localStorage.setItem('whisperBeamSize', whisperBeamSize.value)
      localStorage.setItem('whisperDevice', whisperDevice.value)
      localStorage.setItem('fontSize', fontSize.value)
      localStorage.setItem('animationEnabled', String(animationsEnabled.value))
      const rawUi = localStorage.getItem('uiSettings')
      let uiSettings = {}
      if (rawUi) {
        try {
          uiSettings = JSON.parse(rawUi) || {}
        } catch {
          uiSettings = {}
        }
      }
      uiSettings.fontSize = fontSize.value
      uiSettings.enableAnimations = animationsEnabled.value
      localStorage.setItem('uiSettings', JSON.stringify(uiSettings))

      setAppMode(mode.value)
      injectedAppMode.value = mode.value
      injectedEnableAnimations.value = animationsEnabled.value

      applyFontSizeClass(fontSize.value)
      applyAnimationsSetting(animationsEnabled.value)

      window.dispatchEvent(new CustomEvent('fontSizeChanged', { detail: fontSize.value }))
      window.dispatchEvent(new CustomEvent('animationToggled', { detail: animationsEnabled.value }))
      window.dispatchEvent(new CustomEvent('appSettingsChanged', { detail: settings }))

      ElMessage.success('设置已保存')
    }
    
    // 重置设置
    const resetSettings = () => {
      ElMessageBox.confirm('确定要重置所有设置吗？', '确认重置', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(() => {
        mode.value = 'online'
        voiceSensitivity.value = 5
        soundEnabled.value = true
        voiceVolume.value = 80
        voiceSpeed.value = 1.0
        voiceGender.value = 'female'
        fontSize.value = 'medium'
        animationsEnabled.value = true
        speechEngine.value = 'whisper'
        whisperBeamSize.value = 1
        whisperDevice.value = 'auto'
        autoPlayResponse.value = true
        
        localStorage.removeItem('appSettings')
        localStorage.removeItem('uiSettings')
        localStorage.removeItem('fontSize')
        localStorage.removeItem('animationEnabled')
        localStorage.removeItem('whisperBeamSize')
        localStorage.removeItem('whisperDevice')

        setAppMode('online')
        injectedAppMode.value = 'online'
        injectedEnableAnimations.value = true

        applyFontSizeClass(fontSize.value)
        applyAnimationsSetting(animationsEnabled.value)

        window.dispatchEvent(new CustomEvent('fontSizeChanged', { detail: fontSize.value }))
        window.dispatchEvent(new CustomEvent('animationToggled', { detail: animationsEnabled.value }))
        window.dispatchEvent(new CustomEvent('appSettingsChanged', { detail: {
          mode: mode.value,
          voiceSensitivity: voiceSensitivity.value,
          soundEnabled: soundEnabled.value,
          voiceVolume: voiceVolume.value,
          voiceSpeed: voiceSpeed.value,
          voiceGender: voiceGender.value,
          fontSize: fontSize.value,
          animationsEnabled: animationsEnabled.value,
          speechEngine: speechEngine.value,
          whisperBeamSize: whisperBeamSize.value,
          whisperDevice: whisperDevice.value,
          autoPlayResponse: autoPlayResponse.value
        } }))
        ElMessage.success('设置已重置')
      }).catch(() => {
        // 用户取消重置
      })
    }
    
    // 语音测试功能
    const testVoice = async () => {
      if (!testText.value.trim()) {
        ElMessage.warning('请输入测试文本')
        return
      }
      
      try {
        // 调用后端语音合成API
        const response = await fetch('/api/synthesize-voice', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            text: testText.value,
            voice_id: voiceGender.value,
            speed: voiceSpeed.value,
            volume: voiceVolume.value / 100
          })
        })
        
        const result = await response.json()
        
        if (result.success && result.audio_url) {
          // 播放合成的音频
          const audio = new Audio(result.audio_url)
          audio.play().catch(error => {
            console.error('播放音频失败:', error)
            ElMessage.error('播放音频失败: ' + error.message)
          })
        } else {
          ElMessage.error('语音合成失败: ' + (result.message || '未知错误'))
        }
      } catch (error) {
        console.error('语音测试失败:', error)
        ElMessage.error('语音测试失败: ' + error.message)
      }
    }
    
    // 加载设置
    const loadSettings = () => {
      const savedUiSettings = localStorage.getItem('uiSettings')
      const hasUiSettings = !!savedUiSettings
      if (savedUiSettings) {
        try {
          const uiSettings = JSON.parse(savedUiSettings)
          if (typeof uiSettings.fontSize === 'string' && uiSettings.fontSize.length > 0) {
            fontSize.value = uiSettings.fontSize
          }
          if (typeof uiSettings.enableAnimations === 'boolean') {
            animationsEnabled.value = uiSettings.enableAnimations
            injectedEnableAnimations.value = uiSettings.enableAnimations
          }
        } catch (error) {
          console.error('加载界面设置失败:', error)
        }
      } else {
        const savedFontSize = localStorage.getItem('fontSize')
        if (savedFontSize) {
          fontSize.value = savedFontSize
        }
        const savedAnimationEnabled = localStorage.getItem('animationEnabled')
        if (savedAnimationEnabled !== null) {
          animationsEnabled.value = savedAnimationEnabled === 'true'
          injectedEnableAnimations.value = animationsEnabled.value
        }
      }

      const savedSettings = localStorage.getItem('appSettings')
      if (savedSettings) {
        try {
          const settings = JSON.parse(savedSettings)
          const storedAppModeRaw = localStorage.getItem('app_mode')
          if ((!storedAppModeRaw || storedAppModeRaw.length === 0) && typeof settings.mode === 'string' && settings.mode.length > 0) {
            mode.value = settings.mode
          }
          voiceSensitivity.value = settings.voiceSensitivity || 5
          soundEnabled.value = settings.soundEnabled !== undefined ? settings.soundEnabled : true
          voiceVolume.value = settings.voiceVolume !== undefined ? settings.voiceVolume : 80
          voiceSpeed.value = settings.voiceSpeed !== undefined ? settings.voiceSpeed : 1.0
          voiceGender.value = settings.voiceGender || 'female'
          if (!hasUiSettings && !localStorage.getItem('fontSize') && typeof settings.fontSize === 'string' && settings.fontSize.length > 0) {
            fontSize.value = settings.fontSize
          }
          if (!hasUiSettings && localStorage.getItem('animationEnabled') === null && typeof settings.animationsEnabled === 'boolean') {
            animationsEnabled.value = settings.animationsEnabled
            injectedEnableAnimations.value = settings.animationsEnabled
          }
          speechEngine.value = settings.speechEngine || 'whisper'
          whisperBeamSize.value = settings.whisperBeamSize !== undefined ? settings.whisperBeamSize : (Number(localStorage.getItem('whisperBeamSize')) || 1)
          whisperDevice.value = (settings.whisperDevice || localStorage.getItem('whisperDevice') || 'auto') === 'cuda'
            ? 'gpu'
            : (settings.whisperDevice || localStorage.getItem('whisperDevice') || 'auto')
          autoPlayResponse.value = settings.autoPlayResponse !== undefined ? settings.autoPlayResponse : true
        } catch (error) {
          console.error('加载设置失败:', error)
        }
      } else {
        whisperDevice.value = (localStorage.getItem('whisperDevice') || 'auto') === 'cuda'
          ? 'gpu'
          : (localStorage.getItem('whisperDevice') || 'auto')
      }

      const storedAppMode = localStorage.getItem('app_mode')
      if (storedAppMode && storedAppMode.length > 0) {
        mode.value = storedAppMode
      }
      setAppMode(mode.value)
      injectedAppMode.value = mode.value
      injectedEnableAnimations.value = animationsEnabled.value

      applyFontSizeClass(fontSize.value)
      applyAnimationsSetting(animationsEnabled.value)
    }
    
    onMounted(() => {
      loadSettings()
      syncThemeDraft(injectedThemeRgb.value)
      whisperStatusWatchReady = true
      refreshWhisperRuntimeStatus()
    })

    watch(
      injectedThemeRgb,
      (next) => {
        if (!next) return
        syncThemeDraft(next)
      },
      { deep: true }
    )

    watch(
      () => speechEngine.value,
      (next) => {
        if (!whisperStatusWatchReady) return
        if (next === 'whisper') {
          refreshWhisperRuntimeStatus()
        }
      }
    )

    watch(
      () => whisperDevice.value,
      () => {
        if (!whisperStatusWatchReady) return
        if (speechEngine.value === 'whisper') {
          refreshWhisperRuntimeStatus()
        }
      }
    )
    
    return {
      router,
      mode,
      voiceSensitivity,
      soundEnabled,
      voiceVolume,
      voiceSpeed,
      voiceGender,
      testText,
      fontSize,
      animationsEnabled,
      speechEngine,
      whisperBeamSize,
      whisperDevice,
      whisperRuntimePanelClass,
      whisperRuntimeDeviceLabel,
      whisperCudaAvailabilityLabel,
      whisperEngineLabel,
      whisperModelName,
      whisperRuntimeHint,
      autoPlayResponse,
      appVersion,
      goBack,
      handleModeChange,
      saveSettings,
      resetSettings,
      testVoice,
      pageTitleStyle,
      cardStyle,
      themeDraft,
      themeHex,
      themePresets,
      updateThemeFromRgb,
      updateThemeFromHex,
      applyThemePreset,
      resetTheme
    }
  }
}
</script>

<style scoped>
.settings-container {
  width: 100%;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
  color: #e0e0e0;
  position: relative;
  overflow: hidden;
}

/* 机器人风格背景装饰 */
.robot-bg-decoration {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

.floating-particles {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image: 
    radial-gradient(circle at 10% 20%, rgba(0, 168, 255, 0.1) 2px, transparent 2px),
    radial-gradient(circle at 30% 40%, rgba(0, 168, 255, 0.1) 1px, transparent 1px),
    radial-gradient(circle at 70% 80%, rgba(0, 168, 255, 0.1) 1px, transparent 1px),
    radial-gradient(circle at 90% 30%, rgba(0, 168, 255, 0.1) 2px, transparent 2px);
  background-size: 100px 100px;
  animation: floatParticles 20s linear infinite;
}

@keyframes floatParticles {
  0% {
    background-position: 0 0;
  }
  100% {
    background-position: 100px 100px;
  }
}

.scan-lines {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: repeating-linear-gradient(
    0deg,
    rgba(0, 0, 0, 0.15),
    rgba(0, 0, 0, 0.15) 1px,
    transparent 1px,
    transparent 3px
  );
  animation: scan 8s linear infinite;
}

@keyframes scan {
  0% {
    background-position: 0 0;
  }
  100% {
    background-position: 0 100px;
  }
}

.hologram-effect {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: radial-gradient(ellipse at center, rgba(0, 168, 255, 0.1) 0%, transparent 70%);
  animation: hologramPulse 4s ease-in-out infinite alternate;
}

@keyframes hologramPulse {
  0% {
    opacity: 0.3;
  }
  100% {
    opacity: 0.7;
  }
}

.settings-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 30px;
  background: rgba(30, 30, 46, 0.8);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid rgba(0, 168, 255, 0.3);
  position: relative;
  z-index: 1;
}

.back-button {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: #00a8ff;
  transition: all 0.3s ease;
}

.back-button:hover {
  transform: translateX(-5px);
}

.page-title {
  font-size: 24px;
  margin: 0;
  background: linear-gradient(45deg, #00a8ff, #4ecdc4);
  background-clip: text;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  text-shadow: 0 0 10px rgba(0, 168, 255, 0.5);
}

.settings-actions {
  display: flex;
  gap: 15px;
}

.settings-content {
  flex: 1;
  padding: 30px;
  max-width: 800px;
  margin: 0 auto;
  width: 100%;
  position: relative;
  z-index: 1;
}

.settings-card {
  background: rgba(30, 30, 46, 0.7);
  backdrop-filter: blur(10px);
  border-radius: 12px;
  padding: 25px;
  margin-bottom: 25px;
  box-shadow: 0 8px 32px rgba(0, 168, 255, 0.2);
  border: 1px solid rgba(0, 168, 255, 0.3);
  transition: all 0.3s ease;
}

.settings-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 12px 40px rgba(0, 168, 255, 0.3);
}

.card-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.card-icon {
  font-size: 24px;
  color: #00a8ff;
  background: rgba(0, 168, 255, 0.1);
  padding: 8px;
  border-radius: 8px;
}

.settings-card h2 {
  margin: 0;
  font-size: 20px;
  color: #00a8ff;
  text-shadow: 0 0 5px rgba(0, 168, 255, 0.5);
}

.mode-switch-container {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
}

.mode-option {
  flex: 1;
  min-width: 200px;
  padding: 20px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s ease;
  text-align: center;
  background: rgba(255, 255, 255, 0.05);
}

.mode-option:hover {
  transform: translateY(-3px);
  box-shadow: 0 5px 15px rgba(0, 168, 255, 0.3);
  border-color: rgba(0, 168, 255, 0.5);
}

.mode-option.active {
  border-color: #00a8ff;
  background: rgba(0, 168, 255, 0.1);
  box-shadow: 0 0 15px rgba(0, 168, 255, 0.3);
}

.mode-option h3 {
  margin: 0 0 10px 0;
  color: #00a8ff;
}

.mode-option p {
  margin: 0;
  color: #b0b0b0;
  font-size: 14px;
}

.form-item {
  margin-bottom: 25px;
}

.form-item label {
  display: block;
  margin-bottom: 12px;
  font-weight: 500;
  color: #e0e0e0;
  font-size: 16px;
}

.theme-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.theme-color-picker {
  width: 44px;
  height: 36px;
  padding: 0;
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.06);
}

.theme-hex-input {
  flex: 1;
  min-width: 160px;
}

.theme-preview {
  width: 44px;
  height: 36px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  box-shadow: 0 0 16px rgba(0, 168, 255, 0.18);
}

.theme-sliders {
  display: grid;
  gap: 14px;
}

.theme-slider {
  display: grid;
  grid-template-columns: 20px 1fr;
  gap: 12px;
  align-items: center;
}

.theme-slider-label {
  font-weight: 600;
  color: #bfe9ff;
}

.theme-presets {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.theme-preset {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.04);
  color: #e0e0e0;
  cursor: pointer;
  transition: all 0.25s ease;
}

.theme-preset:hover {
  transform: translateY(-2px);
  border-color: rgba(0, 168, 255, 0.55);
  box-shadow: 0 10px 24px rgba(0, 168, 255, 0.18);
}

.theme-preset-swatch {
  width: 14px;
  height: 14px;
  border-radius: 6px;
  border: 1px solid rgba(255, 255, 255, 0.15);
}

.theme-preset-name {
  font-size: 13px;
  white-space: nowrap;
}

.theme-actions {
  display: flex;
  justify-content: flex-end;
}

.whisper-runtime-panel {
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.05);
  display: grid;
  gap: 8px;
}

.whisper-runtime-panel.is-loading {
  border-color: rgba(0, 168, 255, 0.35);
  box-shadow: inset 0 0 0 1px rgba(0, 168, 255, 0.08);
}

.whisper-runtime-panel.is-gpu {
  border-color: rgba(0, 214, 143, 0.45);
  background: rgba(0, 214, 143, 0.08);
}

.whisper-runtime-panel.is-cpu {
  border-color: rgba(255, 255, 255, 0.14);
}

.whisper-runtime-panel.is-warning,
.whisper-runtime-panel.is-offline {
  border-color: rgba(255, 184, 77, 0.45);
  background: rgba(255, 184, 77, 0.08);
}

.whisper-runtime-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.whisper-runtime-label {
  font-size: 13px;
  color: #b0b0b0;
}

.whisper-runtime-value {
  font-size: 14px;
  font-weight: 700;
  color: #ffffff;
}

.whisper-runtime-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  font-size: 12px;
  color: #bfe9ff;
}

.whisper-runtime-hint {
  margin-top: 0;
}

/* 语音测试容器 */
.voice-test-container {
  display: flex;
  gap: 15px;
  align-items: center;
  flex-wrap: wrap;
}

.test-input {
  flex: 1;
  min-width: 200px;
}

.test-button {
  white-space: nowrap;
}

.about-content {
  text-align: center;
  padding: 20px;
}

.app-name {
  font-size: 24px;
  font-weight: bold;
  margin-bottom: 15px;
  color: #00a8ff;
  text-shadow: 0 0 10px rgba(0, 168, 255, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
}

.robot-icon {
  font-size: 28px;
}

.app-version {
  color: #b0b0b0;
  margin-bottom: 10px;
}

.app-description {
  color: #b0b0b0;
  font-size: 14px;
  line-height: 1.6;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .settings-header {
    flex-direction: column;
    gap: 15px;
    text-align: center;
  }
  
  .mode-switch-container {
    flex-direction: column;
  }
  
  .settings-content {
    padding: 20px 15px;
  }
  
  .settings-card {
    padding: 20px;
  }
  
  .voice-test-container {
    flex-direction: column;
  }
  
  .test-input {
    width: 100%;
  }
}
</style>
