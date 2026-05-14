const DEFAULT_SAMPLE_RATE = 16000
const DEFAULT_CHANNELS = 1
const DEFAULT_BUFFER_SIZE = 4096
const DEFAULT_SILENCE_TRIM_THRESHOLD = 0.004
const DEFAULT_SILENCE_PADDING_MS = 180
const DEFAULT_TARGET_PEAK = 0.72
const DEFAULT_TARGET_RMS = 0.16
const DEFAULT_MAX_GAIN = 10

const getAudioContextCtor = () => window.AudioContext || window.webkitAudioContext

const clampSample = (value) => {
  if (!Number.isFinite(value)) return 0
  if (value > 1) return 1
  if (value < -1) return -1
  return value
}

const toFixedNumber = (value, digits = 4) => {
  if (!Number.isFinite(value)) return null
  return Number(value.toFixed(digits))
}

const resolveFileExtension = (mimeType, fallback = 'wav') => {
  const normalized = String(mimeType || '').toLowerCase()
  if (normalized.includes('wav')) return 'wav'
  if (normalized.includes('webm')) return 'webm'
  if (normalized.includes('ogg')) return 'ogg'
  if (normalized.includes('mpeg') || normalized.includes('mp3')) return 'mp3'
  if (normalized.includes('mp4') || normalized.includes('m4a')) return 'm4a'
  if (normalized.includes('aac')) return 'aac'
  if (normalized.includes('flac')) return 'flac'
  if (normalized.includes('opus')) return 'opus'
  return fallback
}

const stopStreamTracks = (stream) => {
  stream?.getTracks?.().forEach((track) => {
    try {
      track.stop()
    } catch {}
  })
}

const disconnectNode = (node) => {
  try {
    node?.disconnect?.()
  } catch {}
}

const mergeFloat32Chunks = (chunks) => {
  const totalLength = (chunks || []).reduce((sum, chunk) => sum + (chunk?.length || 0), 0)
  const merged = new Float32Array(totalLength)
  let offset = 0
  for (const chunk of chunks || []) {
    if (!chunk?.length) continue
    merged.set(chunk, offset)
    offset += chunk.length
  }
  return merged
}

const removeDcOffset = (samples) => {
  if (!(samples instanceof Float32Array) || !samples.length) {
    return new Float32Array(0)
  }

  let sum = 0
  for (let i = 0; i < samples.length; i += 1) {
    sum += samples[i]
  }
  const mean = sum / samples.length
  if (!Number.isFinite(mean) || Math.abs(mean) < 1e-4) {
    return samples
  }

  const centered = new Float32Array(samples.length)
  for (let i = 0; i < samples.length; i += 1) {
    centered[i] = clampSample(samples[i] - mean)
  }
  return centered
}

const normalizeSpeechSamples = (
  samples,
  {
    targetPeak = DEFAULT_TARGET_PEAK,
    targetRms = DEFAULT_TARGET_RMS,
    maxGain = DEFAULT_MAX_GAIN,
  } = {},
) => {
  if (!(samples instanceof Float32Array) || !samples.length) {
    return {
      samples: new Float32Array(0),
      gainApplied: null,
      gainDb: null,
    }
  }

  let sumSquares = 0
  let peak = 0
  for (let i = 0; i < samples.length; i += 1) {
    const absolute = Math.abs(samples[i])
    if (absolute > peak) peak = absolute
    sumSquares += samples[i] * samples[i]
  }

  const rms = Math.sqrt(sumSquares / samples.length)
  if (!Number.isFinite(peak) || !Number.isFinite(rms) || peak < 1e-4 || rms < 1e-5) {
    return {
      samples,
      gainApplied: 1,
      gainDb: 0,
    }
  }

  const peakGain = targetPeak / peak
  const rmsGain = targetRms / rms
  let gain = Math.min(peakGain, rmsGain, maxGain)
  if (!Number.isFinite(gain)) gain = 1
  gain = Math.max(1, gain)

  if (Math.abs(gain - 1) < 0.05) {
    return {
      samples,
      gainApplied: 1,
      gainDb: 0,
    }
  }

  const normalized = new Float32Array(samples.length)
  for (let i = 0; i < samples.length; i += 1) {
    normalized[i] = clampSample(samples[i] * gain)
  }

  return {
    samples: normalized,
    gainApplied: toFixedNumber(gain, 3),
    gainDb: toFixedNumber(20 * Math.log10(gain), 2),
  }
}

const downsampleBuffer = (input, sourceSampleRate, targetSampleRate) => {
  if (!(input instanceof Float32Array)) return new Float32Array(0)
  if (!Number.isFinite(sourceSampleRate) || sourceSampleRate <= 0) return input
  if (!Number.isFinite(targetSampleRate) || targetSampleRate <= 0 || targetSampleRate >= sourceSampleRate) {
    return input
  }
  const ratio = sourceSampleRate / targetSampleRate
  const targetLength = Math.max(1, Math.round(input.length / ratio))
  const output = new Float32Array(targetLength)
  let outputIndex = 0
  let inputIndex = 0

  while (outputIndex < targetLength) {
    const nextInputIndex = Math.min(input.length, Math.round((outputIndex + 1) * ratio))
    let accum = 0
    let count = 0
    for (let i = inputIndex; i < nextInputIndex; i++) {
      accum += input[i]
      count += 1
    }
    output[outputIndex] = count > 0 ? accum / count : input[Math.min(inputIndex, input.length - 1)] || 0
    outputIndex += 1
    inputIndex = nextInputIndex
  }

  return output
}

const trimSilence = (
  samples,
  sampleRate,
  threshold = DEFAULT_SILENCE_TRIM_THRESHOLD,
  paddingMs = DEFAULT_SILENCE_PADDING_MS,
) => {
  if (!(samples instanceof Float32Array) || !samples.length) {
    return { samples: new Float32Array(0), trimmed: false, trimmedMs: 0 }
  }

  let start = 0
  while (start < samples.length && Math.abs(samples[start]) < threshold) {
    start += 1
  }

  if (start >= samples.length) {
    return { samples, trimmed: false, trimmedMs: 0 }
  }

  let end = samples.length - 1
  while (end > start && Math.abs(samples[end]) < threshold) {
    end -= 1
  }

  const paddingSamples = Math.max(0, Math.round((Number(sampleRate) || DEFAULT_SAMPLE_RATE) * paddingMs / 1000))
  const nextStart = Math.max(0, start - paddingSamples)
  const nextEnd = Math.min(samples.length, end + paddingSamples + 1)

  if (nextStart === 0 && nextEnd === samples.length) {
    return { samples, trimmed: false, trimmedMs: 0 }
  }

  const trimmedSamples = samples.length - (nextEnd - nextStart)
  const trimmedMs = sampleRate > 0 ? Math.round(trimmedSamples / sampleRate * 1000) : 0
  return {
    samples: samples.slice(nextStart, nextEnd),
    trimmed: trimmedSamples > 0,
    trimmedMs,
  }
}

const computeDiagnostics = (samples, sampleRate) => {
  if (!(samples instanceof Float32Array) || !samples.length) {
    return {
      available: false,
      durationMs: 0,
      peak: null,
      rms: null,
      meanDb: null,
      maxDb: null,
      speechRatio: null,
      clipped: false,
    }
  }

  let sumSquares = 0
  let peak = 0
  let clipped = false
  for (let i = 0; i < samples.length; i += 1) {
    const value = clampSample(samples[i])
    const absolute = Math.abs(value)
    if (absolute > peak) peak = absolute
    if (absolute >= 0.995) clipped = true
    sumSquares += value * value
  }

  const rms = Math.sqrt(sumSquares / samples.length)
  const meanDb = 20 * Math.log10(Math.max(rms, 1e-6))
  const maxDb = 20 * Math.log10(Math.max(peak, 1e-6))
  const frameSize = Math.max(1, Math.round((Number(sampleRate) || DEFAULT_SAMPLE_RATE) * 0.03))
  let voicedFrames = 0
  let totalFrames = 0
  for (let i = 0; i < samples.length; i += frameSize) {
    const frame = samples.subarray(i, Math.min(samples.length, i + frameSize))
    if (!frame.length) continue
    let frameSquares = 0
    for (let j = 0; j < frame.length; j += 1) {
      frameSquares += frame[j] * frame[j]
    }
    const frameRms = Math.sqrt(frameSquares / frame.length)
    if (frameRms >= 0.015) voicedFrames += 1
    totalFrames += 1
  }

  return {
    available: true,
    durationMs: Math.round(samples.length / (Number(sampleRate) || DEFAULT_SAMPLE_RATE) * 1000),
    peak: toFixedNumber(peak),
    rms: toFixedNumber(rms),
    meanDb: toFixedNumber(meanDb, 2),
    maxDb: toFixedNumber(maxDb, 2),
    speechRatio: totalFrames > 0 ? toFixedNumber(voicedFrames / totalFrames) : null,
    clipped,
  }
}

const encodeWav = (samples, sampleRate, channels = DEFAULT_CHANNELS) => {
  const bytesPerSample = 2
  const blockAlign = channels * bytesPerSample
  const buffer = new ArrayBuffer(44 + samples.length * bytesPerSample)
  const view = new DataView(buffer)

  let offset = 0
  const writeString = (value) => {
    for (let i = 0; i < value.length; i += 1) {
      view.setUint8(offset + i, value.charCodeAt(i))
    }
    offset += value.length
  }

  writeString('RIFF')
  view.setUint32(offset, 36 + samples.length * bytesPerSample, true)
  offset += 4
  writeString('WAVE')
  writeString('fmt ')
  view.setUint32(offset, 16, true)
  offset += 4
  view.setUint16(offset, 1, true)
  offset += 2
  view.setUint16(offset, channels, true)
  offset += 2
  view.setUint32(offset, sampleRate, true)
  offset += 4
  view.setUint32(offset, sampleRate * blockAlign, true)
  offset += 4
  view.setUint16(offset, blockAlign, true)
  offset += 2
  view.setUint16(offset, bytesPerSample * 8, true)
  offset += 2
  writeString('data')
  view.setUint32(offset, samples.length * bytesPerSample, true)
  offset += 4

  for (let i = 0; i < samples.length; i += 1) {
    const sample = clampSample(samples[i])
    view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true)
    offset += 2
  }

  return buffer
}

const createPcmRecorder = async (stream, options = {}) => {
  const AudioContextCtor = getAudioContextCtor()
  if (!AudioContextCtor) {
    throw new Error('当前浏览器不支持高质量 PCM 录音')
  }

  const audioContext = new AudioContextCtor()
  if (audioContext.state === 'suspended') {
    await audioContext.resume()
  }

  if (typeof audioContext.createScriptProcessor !== 'function') {
    try {
      await audioContext.close()
    } catch {}
    throw new Error('当前浏览器不支持 PCM 录音处理节点')
  }

  const source = audioContext.createMediaStreamSource(stream)
  const highpass = audioContext.createBiquadFilter()
  highpass.type = 'highpass'
  highpass.frequency.value = 70

  const lowpass = audioContext.createBiquadFilter()
  lowpass.type = 'lowpass'
  lowpass.frequency.value = 7600

  const compressor = audioContext.createDynamicsCompressor()
  compressor.threshold.value = -24
  compressor.knee.value = 30
  compressor.ratio.value = 12
  compressor.attack.value = 0.003
  compressor.release.value = 0.25

  const processor = audioContext.createScriptProcessor(
    Number(options.bufferSize) || DEFAULT_BUFFER_SIZE,
    DEFAULT_CHANNELS,
    DEFAULT_CHANNELS,
  )
  const sink = audioContext.createGain()
  sink.gain.value = 0

  const chunks = []
  processor.onaudioprocess = (event) => {
    const channelData = event.inputBuffer.getChannelData(0)
    if (!channelData?.length) return
    const copy = new Float32Array(channelData.length)
    copy.set(channelData)
    chunks.push(copy)
  }

  source.connect(highpass)
  highpass.connect(lowpass)
  lowpass.connect(compressor)
  compressor.connect(processor)
  processor.connect(sink)
  sink.connect(audioContext.destination)

  return {
    recorderType: 'pcm',
    stream,
    audioContext,
    source,
    highpass,
    lowpass,
    compressor,
    processor,
    sink,
    chunks,
    mimeType: 'audio/wav',
    sampleRate: audioContext.sampleRate,
    targetSampleRate: Number(options.sampleRate) || DEFAULT_SAMPLE_RATE,
    startedAtMs: Date.now(),
  }
}

const createMediaRecorderFallback = (stream) => {
  if (typeof window.MediaRecorder === 'undefined') {
    throw new Error('当前浏览器不支持语音录制')
  }

  const preferredTypes = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/ogg',
    'audio/wav',
  ]
  const mimeType = preferredTypes.find((type) => window.MediaRecorder?.isTypeSupported?.(type))
  const mediaRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)
  const audioChunks = []

  mediaRecorder.addEventListener('dataavailable', (event) => {
    if (event.data.size > 0) {
      audioChunks.push(event.data)
    }
  })
  mediaRecorder.start(250)

  return {
    recorderType: 'media-recorder',
    mediaRecorder,
    stream,
    audioChunks,
    mimeType: mimeType || mediaRecorder.mimeType || 'audio/webm',
    startedAtMs: Date.now(),
  }
}

// Start recording with a PCM -> WAV path first, and fall back to MediaRecorder.
export const startRecording = async (options = {}) => {
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('您的浏览器不支持语音录制功能')
    }

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: DEFAULT_CHANNELS,
        sampleRate: 48000,
        sampleSize: 16,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    })

    try {
      return await createPcmRecorder(stream, options)
    } catch (pcmError) {
      console.warn('PCM 录音初始化失败，回退到容器录音:', pcmError)
      return createMediaRecorderFallback(stream)
    }
  } catch (error) {
    console.error('开始录制失败:', error)
    throw error
  }
}

const finalizePcmRecording = async (recordingData) => {
  const {
    stream,
    audioContext,
    source,
    highpass,
    lowpass,
    compressor,
    processor,
    sink,
    chunks,
    sampleRate,
    targetSampleRate,
    startedAtMs,
  } = recordingData

  processor.onaudioprocess = null
  disconnectNode(source)
  disconnectNode(highpass)
  disconnectNode(lowpass)
  disconnectNode(compressor)
  disconnectNode(processor)
  disconnectNode(sink)
  stopStreamTracks(stream)
  try {
    await audioContext?.close?.()
  } catch {}

  const merged = mergeFloat32Chunks(chunks)
  const downsampled = downsampleBuffer(merged, sampleRate, targetSampleRate)
  const centered = removeDcOffset(downsampled)
  const preDiagnostics = computeDiagnostics(centered, targetSampleRate)
  const trimThreshold = typeof preDiagnostics.meanDb === 'number' && preDiagnostics.meanDb <= -38
    ? 0.0025
    : typeof preDiagnostics.meanDb === 'number' && preDiagnostics.meanDb <= -30
      ? 0.0035
      : DEFAULT_SILENCE_TRIM_THRESHOLD
  const trimmed = trimSilence(centered, targetSampleRate, trimThreshold, DEFAULT_SILENCE_PADDING_MS)
  const trimmedSamples = trimmed.samples?.length ? trimmed.samples : centered
  const normalized = normalizeSpeechSamples(trimmedSamples)
  const finalSamples = normalized.samples?.length ? normalized.samples : trimmedSamples
  const diagnostics = {
    ...computeDiagnostics(finalSamples, targetSampleRate),
    trimmed: trimmed.trimmed,
    trimmedMs: trimmed.trimmedMs,
    gainApplied: normalized.gainApplied,
    gainDb: normalized.gainDb,
    trimThreshold: toFixedNumber(trimThreshold, 4),
    preMeanDb: preDiagnostics.meanDb,
  }
  const wavBuffer = encodeWav(finalSamples, targetSampleRate)
  const blob = new Blob([wavBuffer], { type: 'audio/wav' })
  const durationMs = diagnostics.durationMs || Math.max(0, Date.now() - startedAtMs)

  return {
    blob,
    mimeType: 'audio/wav',
    type: 'audio/wav',
    fileExtension: 'wav',
    durationMs,
    diagnostics,
    recorderType: 'pcm',
    sampleRate: targetSampleRate,
    channels: DEFAULT_CHANNELS,
  }
}

const finalizeMediaRecorderRecording = async (recordingData) => {
  const { mediaRecorder, stream, audioChunks, mimeType, startedAtMs } = recordingData

  return new Promise((resolve, reject) => {
    mediaRecorder.addEventListener('stop', async () => {
      try {
        const finalMimeType = mimeType || mediaRecorder.mimeType || audioChunks?.[0]?.type || 'audio/webm'
        const blob = new Blob(audioChunks, { type: finalMimeType })
        stopStreamTracks(stream)
        const durationMs = Math.max(0, Date.now() - startedAtMs)

        resolve({
          blob,
          mimeType: finalMimeType,
          type: finalMimeType,
          fileExtension: resolveFileExtension(finalMimeType, 'webm'),
          durationMs,
          diagnostics: {
            available: false,
            durationMs,
          },
          recorderType: 'media-recorder',
        })
      } catch (error) {
        reject(error)
      }
    })

    mediaRecorder.addEventListener('error', (event) => {
      reject(new Error(`录制停止时出错: ${event.error?.message || '未知错误'}`))
    })

    mediaRecorder.stop()
  })
}

export const stopRecording = async (recordingData) => {
  try {
    if (!recordingData) {
      throw new Error('录音上下文不存在')
    }
    if (recordingData.recorderType === 'pcm') {
      return await finalizePcmRecording(recordingData)
    }
    return await finalizeMediaRecorderRecording(recordingData)
  } catch (error) {
    console.error('停止录制失败:', error)
    throw error
  }
}

const toCapture = (audioCaptureOrBlob) => {
  if (audioCaptureOrBlob?.blob instanceof Blob) {
    return audioCaptureOrBlob
  }
  if (audioCaptureOrBlob instanceof Blob) {
    return {
      blob: audioCaptureOrBlob,
      mimeType: audioCaptureOrBlob.type || 'audio/webm',
      type: audioCaptureOrBlob.type || 'audio/webm',
      fileExtension: resolveFileExtension(audioCaptureOrBlob.type, 'webm'),
      diagnostics: null,
      recorderType: 'unknown',
    }
  }
  return null
}

export const audioToFormData = (audioCaptureOrBlob, filename = 'recording.wav') => {
  const capture = toCapture(audioCaptureOrBlob)
  if (!capture?.blob) {
    throw new Error('无效的音频数据')
  }

  const extension = capture.fileExtension || resolveFileExtension(capture.mimeType || capture.type, 'wav')
  const normalizedFilename = filename.replace(/\.\w+$/, `.${extension}`)
  const diagnostics = capture.diagnostics || {}
  const formData = new FormData()
  formData.append('audio_file', capture.blob, normalizedFilename)

  const metadata = {
    client_audio_format: capture.mimeType || capture.type || '',
    client_audio_duration_ms: capture.durationMs,
    client_audio_sample_rate: capture.sampleRate,
    client_audio_channels: capture.channels,
    client_audio_recorder_type: capture.recorderType,
    client_audio_peak: diagnostics.peak,
    client_audio_rms: diagnostics.rms,
    client_audio_mean_db: diagnostics.meanDb,
    client_audio_max_db: diagnostics.maxDb,
    client_audio_speech_ratio: diagnostics.speechRatio,
    client_audio_trimmed_ms: diagnostics.trimmedMs,
    client_audio_trimmed: diagnostics.trimmed,
    client_audio_clipped: diagnostics.clipped,
    client_audio_gain_applied: diagnostics.gainApplied,
    client_audio_gain_db: diagnostics.gainDb,
  }

  Object.entries(metadata).forEach(([key, value]) => {
    if (value === null || value === undefined || value === '') return
    if (typeof value === 'boolean') {
      formData.append(key, value ? '1' : '0')
      return
    }
    formData.append(key, String(value))
  })

  return formData
}

export const playAudio = async (audioUrl) => {
  try {
    const audio = new Audio(audioUrl)
    await audio.play()
    return audio
  } catch (error) {
    console.error('播放音频失败:', error)
    throw error
  }
}

export const generateAudioFilename = (prefix = 'recording') => {
  const timestamp = Date.now()
  const random = Math.random().toString(36).slice(2, 11)
  return `${prefix}_${timestamp}_${random}.wav`
}

export const getAudioDuration = async (audioCaptureOrBlob) => {
  try {
    const capture = toCapture(audioCaptureOrBlob)
    const blob = capture?.blob
    if (!blob) {
      throw new Error('无效的音频数据')
    }
    const audioUrl = URL.createObjectURL(blob)
    const audio = new Audio(audioUrl)

    return await new Promise((resolve, reject) => {
      audio.addEventListener('loadedmetadata', () => {
        URL.revokeObjectURL(audioUrl)
        resolve(audio.duration)
      })

      audio.addEventListener('error', () => {
        URL.revokeObjectURL(audioUrl)
        reject(new Error('无法获取音频时长'))
      })
    })
  } catch (error) {
    console.error('获取音频时长失败:', error)
    throw error
  }
}

export const compressAudio = async (audioCaptureOrBlob) => {
  return audioCaptureOrBlob
}

export const checkMicrophonePermission = async () => {
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return { hasPermission: false, supported: false }
    }

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    stopStreamTracks(stream)

    return { hasPermission: true, supported: true }
  } catch (error) {
    console.error('检查麦克风权限失败:', error)
    return {
      hasPermission: false,
      supported: true,
      error: error.message,
    }
  }
}

export default {
  startRecording,
  stopRecording,
  audioToFormData,
  playAudio,
  generateAudioFilename,
  getAudioDuration,
  compressAudio,
  checkMicrophonePermission,
}
