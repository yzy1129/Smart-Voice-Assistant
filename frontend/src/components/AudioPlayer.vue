<template>
  <div class="audio-player">
    <button @click="togglePlay" class="play-button">
      {{ isPlaying ? '暂停' : '播放' }}
    </button>
    <div class="progress-container">
      <div class="progress-bar" :style="{ width: progressPercentage }"></div>
    </div>
    <span class="time-display">{{ formatTime(currentTime) }} / {{ formatTime(duration) }}</span>
    
    <!-- 加载状态 -->
    <div v-if="isLoading" class="loading-indicator">加载中...</div>
    
    <!-- 错误状态 -->
    <div v-if="isError" class="error-message">
      播放错误
      <button v-if="!props.isLocal" @click="retryPlay" class="retry-button">重试</button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'

// Props
const props = defineProps({
  src: {
    type: String,
    required: true
  },
  isLocal: {
    type: Boolean,
    default: false
  }
})

// Refs
const audioRef = ref(null)
const isPlaying = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const isLoading = ref(false)
const isError = ref(false)

// 计算进度百分比
const progressPercentage = computed(() => {
  if (duration.value === 0) return '0%'
  return `${(currentTime.value / duration.value) * 100}%`
})

// 格式化时间
const formatTime = (seconds) => {
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins}:${secs.toString().padStart(2, '0')}`
}

// 处理音频错误
const handleAudioError = (event) => {
  isLoading.value = false
  isError.value = true
  isPlaying.value = false
  
  let errorMessage = `${props.isLocal ? '本地' : '在线'}音频播放错误`
  let showRetry = true
  
  // 获取音频错误代码和详细信息
  const audioError = audioRef.value?.error
  
  // 详细的错误处理
  if (audioError) {
    switch(audioError.code) {
      case 1: // MEDIA_ERR_ABORTED
        errorMessage = '音频播放被中止'
        showRetry = false
        break
      case 2: // MEDIA_ERR_NETWORK
        errorMessage = '网络错误导致音频加载失败'
        break
      case 3: // MEDIA_ERR_DECODE
        errorMessage = '音频解码错误 - 可能是不支持的格式'
        ElMessage.warning('音频解码失败，文件可能已损坏或格式不受支持')
        break
      case 4: // MEDIA_ERR_SRC_NOT_SUPPORTED
        errorMessage = '音频格式不支持'
        if (!props.isLocal) {
          ElMessage.warning('不支持的音频格式，尝试使用其他格式或下载后播放')
        }
        break
      default:
        errorMessage = `音频播放错误 (错误代码: ${audioError.code})`
        ElMessage.warning(errorMessage)
        break
    }
  } else if (event && typeof event.message === 'string') {
    const errorMsg = event.message
    if (errorMsg.includes('timeout')) {
      errorMessage = '音频加载超时，请检查网络连接'
    } else if (errorMsg.includes('404')) {
      errorMessage = '音频文件未找到'
      showRetry = false
    }
  } else {
    // 没有具体错误代码时的处理
    errorMessage = '音频播放错误，请稍后重试'
    ElMessage.warning(errorMessage)
  }
  
  console.error(errorMessage, event)
  
  // 对于在线音频的其他错误类型，提供重试选项
  if (!props.isLocal && showRetry) {
    setTimeout(() => {
      if (isError.value) {
        ElMessage.info('点击播放按钮可重新尝试加载音频')
      }
    }, 1000)
  }
}

// 处理时间更新
const handleTimeUpdate = () => {
  if (audioRef.value) {
    currentTime.value = audioRef.value.currentTime
  }
}

// 处理元数据加载完成
const handleLoadedMetadata = () => {
  if (audioRef.value) {
    duration.value = audioRef.value.duration
    isLoading.value = false
  }
}

// 处理播放结束
const handleEnded = () => {
  isPlaying.value = false
  currentTime.value = 0
}

// 切换播放状态
const togglePlay = () => {
  if (!audioRef.value) return
  
  if (isError.value) {
    retryPlay()
    return
  }
  
  if (isPlaying.value) {
    audioRef.value.pause()
  } else {
    audioRef.value.play().catch(error => {
      handleAudioError(error)
    })
  }
}

// 重试播放
const retryPlay = () => {
  if (!audioRef.value) return
  
  isError.value = false
  isLoading.value = true
  
  // 重置音频并重新加载
  audioRef.value.currentTime = 0
  audioRef.value.src = props.src
  
  audioRef.value.load()
  audioRef.value.play().catch(error => {
    handleAudioError(error)
  })
}

// 下载音频
const downloadAudio = () => {
  const link = document.createElement('a')
  link.href = props.src
  link.download = 'audio_file'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

// 跟踪重试触发状态
const isLocalRetryTriggered = ref(false)

// 监听错误状态变化
watch(isError, (newVal) => {
  if (!newVal) {
    isLocalRetryTriggered.value = false
  }
})

// 创建音频实例
onMounted(() => {
  audioRef.value = new Audio()
  
  // 添加事件监听器
  audioRef.value.addEventListener('timeupdate', handleTimeUpdate)
  audioRef.value.addEventListener('loadedmetadata', handleLoadedMetadata)
  audioRef.value.addEventListener('ended', handleEnded)
  audioRef.value.addEventListener('error', handleAudioError)
  
  audioRef.value.addEventListener('waiting', () => {
    // 离线模式下不显示加载状态，因为本地音频加载通常很快
    if (!props.isLocal) {
      isLoading.value = true
    }
  })
  
  audioRef.value.addEventListener('playing', () => {
    isLoading.value = false
    isError.value = false
  })
  
  // 设置src并处理可能的格式问题
  setAudioSource(props.src)
})

// 安全设置音频源，处理可能的格式问题
const setAudioSource = async (source) => {
  if (!source) {
    handleAudioError(new Error('无效的音频源'))
    return
  }
  
  // 设置crossOrigin属性以允许跨域访问
  audioRef.value.crossOrigin = 'anonymous'
  
  // 检查是否为数据URL或完整URL
  const isDataUrl = source.startsWith('data:audio/')
  const isHttpUrl = source.startsWith('http://') || source.startsWith('https://')
  
  // 增强的格式支持：添加多个可能的格式扩展名
  let finalSource = source
  
  // 处理HTTP URL，添加时间戳避免缓存
  if (!isDataUrl) {
    const timestamp = new Date().getTime();
    const separator = source.includes('?') ? '&' : '?';
    finalSource = `${source}${separator}t=${timestamp}`;
    
    // 确保URL以有效的音频扩展名结尾
    const audioExtensions = ['.mp3', '.wav', '.m4a', '.ogg'];
    const hasValidExtension = audioExtensions.some(ext => 
      source.toLowerCase().includes(ext)
    );
    
    // 如果没有有效的扩展名且是相对路径，尝试添加.mp3扩展名
    if (!hasValidExtension && !source.startsWith('http') && !source.includes('.')) {
      finalSource = `${source}.mp3${separator}t=${timestamp}`;
    }
  }
  
  // 尝试多种音频格式处理方案
  try {
    // 对于本地或网络音频，尝试使用blob URL作为兼容性解决方案
    if (!isDataUrl && (isHttpUrl || source.startsWith('/'))) {
      try {
        // 先尝试直接设置（简单情况）
        audioRef.value.src = finalSource
        audioRef.value.load()
      } catch (directError) {
        console.warn('直接加载音频失败，尝试使用Blob转换:', directError)
        // 尝试获取音频并转换为blob
        const response = await fetch(finalSource)
        if (!response.ok) throw new Error('音频获取失败')
        const blob = await response.blob()
        const blobUrl = URL.createObjectURL(blob)
        
        // 保存blobUrl以便后续清理
        if (audioRef.value._blobUrl) {
          URL.revokeObjectURL(audioRef.value._blobUrl)
        }
        audioRef.value._blobUrl = blobUrl
        
        // 使用blob URL设置音频源
        audioRef.value.src = blobUrl
        audioRef.value.load()
      }
    } else if (isDataUrl) {
      // 对于数据URL，确保格式正确
      if (!finalSource.includes(';base64,')) {
        console.warn('音频数据URL格式可能不正确，尝试修复...')
        // 尝试添加缺失的base64标记
        const mimeTypeMatch = finalSource.match(/data:(audio\/[^;]+);/)
        if (mimeTypeMatch) {
          const mimeType = mimeTypeMatch[1]
          const dataPart = finalSource.split(',')[1]
          if (dataPart) {
            finalSource = `data:${mimeType};base64,${dataPart}`
          }
        }
      }
      
      // 为数据URL创建blob对象，增加浏览器兼容性
      const byteString = atob(finalSource.split(',')[1])
      const mimeString = finalSource.split(',')[0].split(':')[1].split(';')[0]
      const ab = new ArrayBuffer(byteString.length)
      const ia = new Uint8Array(ab)
      
      for (let i = 0; i < byteString.length; i++) {
        ia[i] = byteString.charCodeAt(i)
      }
      
      const blob = new Blob([ab], { type: mimeString })
      const blobUrl = URL.createObjectURL(blob)
      
      // 保存blobUrl以便后续清理
      if (audioRef.value._blobUrl) {
        URL.revokeObjectURL(audioRef.value._blobUrl)
      }
      audioRef.value._blobUrl = blobUrl
      
      audioRef.value.src = blobUrl
      audioRef.value.load()
    } else {
      // 其他情况，直接设置
      audioRef.value.src = finalSource
      audioRef.value.load()
    }
  } catch (error) {
    console.error('设置音频源失败:', error)
    handleAudioError(error)
  }
}

// 监听src属性变化
watch(() => props.src, (newSrc) => {
  isError.value = false
  setAudioSource(newSrc)
})

// 组件卸载时清理
onBeforeUnmount(() => {
  if (audioRef.value) {
    audioRef.value.pause()
    // 清理blob URL，防止内存泄漏
    if (audioRef.value._blobUrl) {
      URL.revokeObjectURL(audioRef.value._blobUrl)
    }
    audioRef.value.removeEventListener('timeupdate', handleTimeUpdate)
    audioRef.value.removeEventListener('loadedmetadata', handleLoadedMetadata)
    audioRef.value.removeEventListener('ended', handleEnded)
    audioRef.value.removeEventListener('error', handleAudioError)
    audioRef.value = null
  }
})
</script>

<style scoped>
.audio-player {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  background: #f5f5f5;
  border-radius: 4px;
}

.play-button {
  padding: 5px 10px;
  cursor: pointer;
}

.progress-container {
  flex: 1;
  height: 4px;
  background: #ddd;
  border-radius: 2px;
  overflow: hidden;
}

.progress-bar {
  height: 100%;
  background: #409eff;
  transition: width 0.1s;
}

.time-display {
  font-size: 12px;
  color: #666;
  min-width: 80px;
  text-align: right;
}

.loading-indicator,
.error-message {
  margin-left: 10px;
  font-size: 12px;
  color: #909399;
}

.error-message {
  color: #f56c6c;
}

.retry-button {
  margin-left: 5px;
  padding: 2px 8px;
  font-size: 12px;
  cursor: pointer;
}
</style>
