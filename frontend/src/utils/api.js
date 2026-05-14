import axios from 'axios'

const normalizeApiPath = (path) => {
  if (typeof path !== 'string') {
    throw new Error('Invalid API path')
  }
  if (!path.startsWith('/')) {
    throw new Error('API path must start with "/"')
  }
  if (path.includes('://')) {
    throw new Error('API path must be relative')
  }
  if (path.includes('\\')) {
    throw new Error('API path must not contain backslashes')
  }
  if (path.startsWith('/api/')) {
    return path.slice(4)
  }
  return path
}

const assertAllowedApiPath = (path) => {
  if (typeof path !== 'string' || !path.startsWith('/')) {
    throw new Error('Invalid API path')
  }
  if (path.includes('..') || path.includes('//')) {
    throw new Error('Invalid API path')
  }
  const allowedPrefixes = ['/health', '/chat/', '/knowledge', '/auth', '/user', '/synthesize-voice', '/bot', '/admin', '/conversations', '/asr']
  if (!allowedPrefixes.some((prefix) => path === prefix || path.startsWith(prefix))) {
    throw new Error(`API path not allowed: ${path}`)
  }
}

const API_TIMEOUT_MS = Number(localStorage.getItem('api_timeout_ms')) || 60000
const VOICE_API_TIMEOUT_MS = Number(localStorage.getItem('voice_api_timeout_ms')) || Math.max(API_TIMEOUT_MS, 180000)
const HEALTH_TIMEOUT_MS = 3000
const DEFAULT_RETRIES = 2
const AUTH_TOKEN_KEY = 'auth_token'
const AUTH_CSRF_KEY = 'auth_csrf_token'
const AUTH_USER_KEY = 'auth_user'
const POST_LOGIN_REDIRECT_KEY = 'post_login_redirect'
const DEV_DIRECT_API_ORIGIN = (() => {
  if (!import.meta.env.DEV) return ''
  const configuredOrigin = String(import.meta.env.VITE_API_DIRECT_ORIGIN || '').trim()
  const fallbackOrigin = 'http://127.0.0.1:5100'
  return (configuredOrigin || fallbackOrigin).replace(/\/+$/, '')
})()

const getVoiceRequestConfig = () => {
  const config = {
    timeout: VOICE_API_TIMEOUT_MS,
  }
  if (DEV_DIRECT_API_ORIGIN) {
    config.baseURL = `${DEV_DIRECT_API_ORIGIN}/api`
  }
  return config
}

const readAppMode = () => {
  if (typeof window === 'undefined') return 'online'
  try {
    return localStorage.getItem('app_mode') || 'online'
  } catch {
    return 'online'
  }
}

const getSessionStorage = () => {
  if (typeof window === 'undefined') return null
  try {
    return window.sessionStorage
  } catch {
    return null
  }
}

export const setPostLoginRedirect = (fullPath) => {
  if (typeof fullPath !== 'string' || !fullPath) return false
  const storage = getSessionStorage()
  if (!storage) return false
  try {
    storage.setItem(POST_LOGIN_REDIRECT_KEY, fullPath)
    return true
  } catch {
    return false
  }
}

export const peekPostLoginRedirect = () => {
  const storage = getSessionStorage()
  if (!storage) return ''
  try {
    return storage.getItem(POST_LOGIN_REDIRECT_KEY) || ''
  } catch {
    return ''
  }
}

export const consumePostLoginRedirect = () => {
  const storage = getSessionStorage()
  if (!storage) return ''
  try {
    const value = storage.getItem(POST_LOGIN_REDIRECT_KEY) || ''
    storage.removeItem(POST_LOGIN_REDIRECT_KEY)
    return value
  } catch {
    return ''
  }
}

const readAuthUser = () => {
  const raw = localStorage.getItem(AUTH_USER_KEY)
  if (!raw) return null
  try {
    return JSON.parse(raw)
  } catch {
    return null
  }
}

const getStoredAuth = () => {
  const token = localStorage.getItem(AUTH_TOKEN_KEY) || ''
  const csrfToken = localStorage.getItem(AUTH_CSRF_KEY) || ''
  const user = readAuthUser()
  return { token, csrfToken, user }
}

const emitAuthChanged = () => {
  if (typeof window === 'undefined') return
  try {
    window.dispatchEvent(new CustomEvent('authChanged', { detail: getStoredAuth() }))
  } catch {
  }
}

const persistAuth = (payload) => {
  const token = payload && (payload.token || payload.access_token || '')
  const csrfToken = payload && (payload.csrf_token || payload.csrfToken || '')
  const user = payload && payload.user ? payload.user : null
  if (token) {
    localStorage.setItem(AUTH_TOKEN_KEY, token)
  } else {
    localStorage.removeItem(AUTH_TOKEN_KEY)
  }
  if (csrfToken) {
    localStorage.setItem(AUTH_CSRF_KEY, csrfToken)
  } else {
    localStorage.removeItem(AUTH_CSRF_KEY)
  }
  if (user) {
    try {
      localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user))
    } catch {
    }
  } else {
    localStorage.removeItem(AUTH_USER_KEY)
  }
  emitAuthChanged()
}

const clearAuthState = () => {
  localStorage.removeItem(AUTH_TOKEN_KEY)
  localStorage.removeItem(AUTH_CSRF_KEY)
  localStorage.removeItem(AUTH_USER_KEY)
  emitAuthChanged()
}

const buildAuthHeaders = (requireCsrf = true) => {
  const { token, csrfToken } = getStoredAuth()
  const headers = {}
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }
  if (requireCsrf && csrfToken) {
    headers['X-CSRF-Token'] = csrfToken
  }
  return headers
}

const apiClient = axios.create({
  baseURL: '/api',
  timeout: API_TIMEOUT_MS, // 1分钟超时，给语音处理留出足够时间
})

// 添加响应拦截器处理401错误
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      const normalizedPath = error.config.url.startsWith('/') ? error.config.url : '/' + error.config.url
      const isUserEndpoint = normalizedPath.startsWith('/user/')
      const isMigrationEndpoint = normalizedPath.startsWith('/user/migrate-history')
      const isRefreshEndpoint = normalizedPath.startsWith('/auth/refresh')
      if ((isUserEndpoint && !isMigrationEndpoint) || isRefreshEndpoint) {
        console.warn('登录会话已过期，正在清除认证状态...')
        clearAuthState()
        window.dispatchEvent(new CustomEvent('authSessionExpired'))
      }
    }
    return Promise.reject(error)
  }
)

const requestWithRetry = async (method, path, { data, params, config } = {}, retries = DEFAULT_RETRIES) => {
  const normalizedPath = normalizeApiPath(path)
  assertAllowedApiPath(normalizedPath)
  let lastError = null
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      return await apiClient.request({
        method,
        url: normalizedPath,
        data,
        params,
        ...(config || {}),
      })
    } catch (error) {
      lastError = error
      const status = error?.response?.status
      const shouldRetry = !error.response || status === 408 || status === 429 || status === 502 || status === 503 || status === 504
      if (!shouldRetry || attempt === retries) {
        throw error
      }
      await new Promise((r) => setTimeout(r, 250 * (attempt + 1)))
    }
  }
  throw lastError
}

// 检查后端连接是否可用
export const checkBackendConnection = async () => {
  try {
    const response = await apiClient.get('/health', { timeout: HEALTH_TIMEOUT_MS })
    return response.status === 200
  } catch (error) {
    console.log('后端连接不可用:', error)
    return false
  }
};

// 获取或生成唯一用户ID
export const getUserId = () => {
  let userId = localStorage.getItem('user_id');
  // 修正正则表达式，使其更宽容
  const isValid = userId && userId.length >= 2 && /^[a-zA-Z0-9][a-zA-Z0-9_\-\.]+$/.test(userId);
  if (!isValid) {
    userId = 'user_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('user_id', userId);
  }
  return userId;
};

export const getEffectiveUserId = () => {
  const { user } = getStoredAuth()
  const accountId = user && typeof user.id === 'string' ? user.id : ''
  // 同样修正正则表达式
  if (accountId && accountId.length >= 2 && /^[a-zA-Z0-9][a-zA-Z0-9_\-\.]+$/.test(accountId)) {
    localStorage.setItem('user_id', accountId)
    return accountId
  }
  return getUserId()
}

const withUserIdBody = (data) => {
  const userId = getEffectiveUserId()
  if (!data || typeof data !== 'object') {
    return { user_id: userId }
  }
  if ('user_id' in data && data.user_id) {
    return data
  }
  return { ...data, user_id: userId }
}

const withUserIdParams = (params) => {
  const userId = getEffectiveUserId()
  return { ...(params || {}), user_id: userId }
}

const KNOWLEDGE_CACHE_KEY = 'local_knowledge'

const safeJsonParse = (value, fallback) => {
  if (typeof value !== 'string' || !value.trim()) return fallback
  try {
    return JSON.parse(value)
  } catch {
    return fallback
  }
}

const readKnowledgeCacheEntries = () => {
  const raw = safeJsonParse(localStorage.getItem(KNOWLEDGE_CACHE_KEY), [])
  return Array.isArray(raw) ? raw : []
}

const writeKnowledgeCacheEntries = (entries) => {
  try {
    localStorage.setItem(KNOWLEDGE_CACHE_KEY, JSON.stringify(Array.isArray(entries) ? entries : []))
  } catch {
  }
}

const normalizeChatMode = (value) => {
  const mode = typeof value === 'string' ? value.trim().toLowerCase() : ''
  if (mode === 'offline' || mode === 'online') return mode
  return readAppMode()
}

const withChatModeBody = (data) => {
  const payload = withUserIdBody(data)
  return {
    ...payload,
    chat_mode: normalizeChatMode(payload.chat_mode),
  }
}

const withChatModeFormData = (formData, mode) => {
  if (!formData || typeof formData.has !== 'function') {
    return formData
  }
  if (!formData.has('user_id')) {
    formData.append('user_id', getEffectiveUserId())
  }
  if (!formData.has('chat_mode')) {
    formData.append('chat_mode', normalizeChatMode(mode))
  }
  return formData
}

const buildKnowledgeSearchKeywords = (query) => {
  const trimmed = typeof query === 'string' ? query.trim() : ''
  if (!trimmed) return []
  const keywords = []
  if (/[\u4e00-\u9fff]/.test(trimmed)) {
    keywords.push(trimmed)
    if (trimmed.length >= 2) {
      for (let i = 0; i <= trimmed.length - 2; i += 1) {
        const piece = trimmed.slice(i, i + 2)
        if (piece !== trimmed) keywords.push(piece)
      }
    }
    if (trimmed.length >= 3) {
      for (let i = 0; i <= trimmed.length - 3; i += 1) {
        const piece = trimmed.slice(i, i + 3)
        if (piece !== trimmed) keywords.push(piece)
      }
    }
  } else {
    keywords.push(...trimmed.split(/\s+/).filter(Boolean))
  }
  const seen = new Set()
  return keywords.filter((keyword) => {
    const normalized = keyword.toLowerCase()
    if (!normalized || seen.has(normalized)) return false
    seen.add(normalized)
    return true
  })
}

const searchKnowledgeCache = (query) => {
  const trimmed = typeof query === 'string' ? query.trim() : ''
  if (!trimmed) return []
  const entries = readKnowledgeCacheEntries()
  const keywords = buildKnowledgeSearchKeywords(trimmed)
  const queryLower = trimmed.toLowerCase()

  return entries
    .map((item) => {
      const title = String(item?.title || '').toLowerCase()
      const content = String(item?.content || '').toLowerCase()
      const category = String(item?.category || '').toLowerCase()
      const tagsText = Array.isArray(item?.tags) ? item.tags.join(' ').toLowerCase() : ''
      const fullText = [title, content, category, tagsText].filter(Boolean).join(' ')
      let score = 0
      let titleMatches = 0
      let contentMatches = 0

      for (const keyword of keywords) {
        const lowered = keyword.toLowerCase()
        const isFullQuery = lowered === queryLower
        const isTwoChar = lowered.length === 2 && lowered !== queryLower
        const isThreeChar = lowered.length === 3 && lowered !== queryLower

        if (title.includes(lowered)) {
          titleMatches += 1
          if (isFullQuery) score += 150
          else if (isTwoChar) score += 100
          else if (isThreeChar) score += 80
          else score += 60
        } else if (content.includes(lowered) || category.includes(lowered) || tagsText.includes(lowered)) {
          contentMatches += 1
          if (isFullQuery) score += 50
          else if (isTwoChar) score += 40
          else if (isThreeChar) score += 30
          else score += 20
        }
      }

      if (titleMatches > 0) score += titleMatches * 30
      if (contentMatches > 0) score += contentMatches * 10
      if (fullText.includes(queryLower)) score += 70

      return { item, score }
    })
    .filter(({ score }) => score >= 60)
    .sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score
      const updatedA = String(a.item?.updatedAt || a.item?.updated_at || '')
      const updatedB = String(b.item?.updatedAt || b.item?.updated_at || '')
      if (updatedA !== updatedB) return updatedB.localeCompare(updatedA)
      return String(a.item?.id || '').localeCompare(String(b.item?.id || ''))
    })
    .map(({ item }) => item)
}

// 应用模式管理
export const setAppMode = (mode) => {
  localStorage.setItem('app_mode', mode);
  // 直接更新在线状态变量，实现实时双向切换
  return true;
};

export const getAppMode = () => {
  return localStorage.getItem('app_mode') || 'online';
};

// 在线状态管理
let appOnlineStatus = true;

export const getIsOnline = () => {
  return appOnlineStatus;
};

export const updateOnlineStatus = async () => {
  const wasOnline = appOnlineStatus;
  const isOnlineNow = await checkBackendConnection();
  appOnlineStatus = isOnlineNow;
  
  return { wasOnline, isOnlineNow };
};

export const getAsrStatus = async (device) => {
  try {
    const params = {}
    if (typeof device === 'string' && device.trim()) {
      params.device = device.trim()
    }
    const response = await requestWithRetry('get', '/asr/status', { params }, 0)
    return response.data || { success: false, message: 'ASR status unavailable' }
  } catch (error) {
    return {
      success: false,
      message: error.response?.data?.message || error.message || 'ASR status unavailable',
    }
  }
}

// 知识库API
export const knowledgeBaseApi = {
  async getKnowledgeList() {
    try {
      const response = await requestWithRetry('get', '/knowledge', { params: withUserIdParams() }, 1)
      const entries = response.data?.entries || []
      writeKnowledgeCacheEntries(entries)
      return { data: entries, cached: false }
    } catch (error) {
      return { data: readKnowledgeCacheEntries(), cached: true, error }
    }
  },

  async getKnowledge(id) {
    const response = await requestWithRetry('get', `/knowledge/${encodeURIComponent(id)}`, { params: withUserIdParams() }, 1)
    return response.data
  },
  
  async addKnowledge(knowledgeData, config) {
    const response = await requestWithRetry('post', '/knowledge', { data: withUserIdBody(knowledgeData), config }, 1)
    return response.data
  },
  
  async updateKnowledge(id, knowledgeData, config) {
    const response = await requestWithRetry('put', `/knowledge/${id}`, { data: withUserIdBody(knowledgeData), config }, 1)
    return response.data
  },
  
  async deleteKnowledge(id, config) {
    const response = await requestWithRetry('delete', `/knowledge/${id}`, { params: withUserIdParams(), config }, 1)
    return response.data
  },
  
  async searchKnowledge(query) {
    if (!query || !query.trim()) return []
    try {
      const response = await requestWithRetry('get', '/knowledge/search', { params: withUserIdParams({ keyword: query.trim() }) }, 1)
      return response.data?.results || []
    } catch {
      return searchKnowledgeCache(query)
    }
  }
}

// 语音聊天API调用
export const voiceChat = async (formData) => {
  try {
    withChatModeFormData(formData)
    if (false) {
      return {
        success: false,
        message: '离线模式下无法使用语音输入，请切换到在线模式',
      }
    }
    if (formData && typeof formData.has === 'function' && !formData.has('user_id')) {
      formData.append('user_id', getEffectiveUserId())
    }
    const response = await requestWithRetry(
      'post',
      '/chat/voice',
      {
        data: formData,
        config: getVoiceRequestConfig(),
      },
      2,
    );
    return response.data;
  } catch (error) {
    console.error('语音聊天API调用失败:', error);
    return {
      success: false,
      message: error.response?.data?.message || '服务器错误',
      error: error.response?.data?.error || null,
    };
  }
};

// 文本聊天API调用
export const textChat = async (data) => {
  try {
    if (false) {
      return {
        success: false,
        message: '离线模式下无法调用云端对话，请切换到在线模式',
      }
    }
    const response = await requestWithRetry('post', '/chat/text', { data: withChatModeBody(data) }, 1);
    return response.data;
  } catch (error) {
    console.error('文本聊天API调用失败:', error);
    return {
      success: false,
      message: error.response?.data?.message || '服务器错误',
    };
  }
};

// 对话管理API
const parseSsePayload = (rawEvent) => {
  const lines = typeof rawEvent === 'string' ? rawEvent.split(/\r?\n/) : []
  const dataLines = []
  for (const line of lines) {
    if (line.startsWith('data:')) {
      dataLines.push(line.slice(5).trimStart())
    }
  }
  if (!dataLines.length) return null
  return dataLines.join('\n')
}

export const streamTextChat = async (data, handlers = {}) => {
  const { onMeta, onDelta, onDone, onError, signal } = handlers || {}

  try {
    if (false) {
      return {
        success: false,
        message: '绂荤嚎妯″紡涓嬫棤娉曡皟鐢ㄤ簯绔璇濓紝璇峰垏鎹㈠埌鍦ㄧ嚎妯″紡',
      }
    }

    const response = await fetch('/api/chat/text/stream', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...buildAuthHeaders(false),
      },
      body: JSON.stringify(withChatModeBody(data)),
      signal,
    })

    if (!response.ok) {
      let message = `HTTP ${response.status}`
      try {
        const errorPayload = await response.json()
        message = errorPayload?.message || errorPayload?.error?.message || message
      } catch {
        const fallbackText = await response.text()
        if (fallbackText) message = fallbackText
      }
      if (typeof onError === 'function') onError(message)
      return { success: false, message }
    }

    if (!response.body) {
      const message = '浏览器不支持流式响应'
      if (typeof onError === 'function') onError(message)
      return { success: false, message }
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    let assistantReply = ''
    let conversationId = data?.conversation_id || null

    const consumeEvent = (rawEvent) => {
      const payloadText = parseSsePayload(rawEvent)
      if (!payloadText) return null

      let payload = null
      try {
        payload = JSON.parse(payloadText)
      } catch (error) {
        throw new Error(`Invalid stream payload: ${error.message}`)
      }

      if (payload?.conversation_id) {
        conversationId = payload.conversation_id
      }

      if (payload?.type === 'meta') {
        if (typeof onMeta === 'function') onMeta(payload)
        return null
      }

      if (payload?.type === 'delta') {
        const delta = typeof payload.delta === 'string' ? payload.delta : ''
        if (delta) {
          assistantReply += delta
          if (typeof onDelta === 'function') onDelta(delta, payload)
        }
        return null
      }

      if (payload?.type === 'done') {
        assistantReply = typeof payload.assistant_reply === 'string' ? payload.assistant_reply : assistantReply
        const donePayload = {
          success: true,
          assistant_reply: assistantReply,
          conversation_id: conversationId,
        }
        if (typeof onDone === 'function') onDone(donePayload, payload)
        return donePayload
      }

      if (payload?.type === 'error') {
        const message = payload.message || '鏈嶅姟鍣ㄩ敊璇?'
        if (typeof onError === 'function') onError(message, payload)
        return { success: false, message, conversation_id: conversationId }
      }

      return null
    }

    while (true) {
      const { done, value } = await reader.read()
      buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
      buffer = buffer.replace(/\r\n/g, '\n')

      let separatorIndex = buffer.indexOf('\n\n')
      while (separatorIndex !== -1) {
        const rawEvent = buffer.slice(0, separatorIndex)
        buffer = buffer.slice(separatorIndex + 2)
        const result = consumeEvent(rawEvent)
        if (result) {
          return result
        }
        separatorIndex = buffer.indexOf('\n\n')
      }

      if (done) break
    }

    if (buffer.trim()) {
      const result = consumeEvent(buffer)
      if (result) return result
    }

    if (assistantReply) {
      const fallbackDone = {
        success: true,
        assistant_reply: assistantReply,
        conversation_id: conversationId,
      }
      if (typeof onDone === 'function') onDone(fallbackDone, fallbackDone)
      return fallbackDone
    }

    const message = '链敹鍒版湁鏁堢殑娴佸紡鍥炲'
    if (typeof onError === 'function') onError(message)
    return { success: false, message }
  } catch (error) {
    console.error('娴佸紡鏂囨湰鑱婂ぉAPI璋冪敤澶辫触:', error)
    const message = error?.message || '鏈嶅姟鍣ㄩ敊璇?'
    if (typeof onError === 'function') onError(message, error)
    return { success: false, message }
  }
}

export const conversationApi = {
  async createConversation(title = null) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法创建对话，请切换到在线模式' }
    }
    const payload = title ? { title } : {}
    const response = await requestWithRetry('post', '/conversations', { data: withUserIdBody(payload) }, 1)
    return response.data || {}
  },

  async getConversations({ page = 1, page_size = 20 } = {}) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取对话列表，请切换到在线模式' }
    }
    const response = await requestWithRetry(
      'get',
      '/conversations',
      { params: withUserIdParams({ page, page_size }) },
      1
    )
    return response.data || {}
  },

  async getConversation(conversationId) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取对话详情，请切换到在线模式' }
    }
    if (!conversationId) {
      return { success: false, message: '对话ID不能为空' }
    }
    const response = await requestWithRetry(
      'get',
      `/conversations/${encodeURIComponent(conversationId)}`,
      { params: withUserIdParams() },
      1
    )
    return response.data || {}
  },

  async deleteConversation(conversationId) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法删除对话，请切换到在线模式' }
    }
    if (!conversationId) {
      return { success: false, message: '对话ID不能为空' }
    }
    const response = await requestWithRetry(
      'delete',
      `/conversations/${encodeURIComponent(conversationId)}`,
      { data: withUserIdBody({}) },
      1
    )
    return response.data || {}
  },

  async updateConversation(conversationId, title) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法更新对话，请切换到在线模式' }
    }
    if (!conversationId) {
      return { success: false, message: '对话ID不能为空' }
    }
    if (!title) {
      return { success: false, message: '对话标题不能为空' }
    }
    const response = await requestWithRetry(
      'put',
      `/conversations/${encodeURIComponent(conversationId)}`,
      { data: withUserIdBody({ title }) },
      1
    )
    return response.data || {}
  }
}

export const synthesizeVoice = async ({ text, voice_id, speed, volume } = {}) => {
  try {
    if (readAppMode() !== 'online') {
      return {
        success: false,
        message: '离线模式下无法进行语音合成，请切换到在线模式',
      }
    }
    const payload = {
      text: typeof text === 'string' ? text : '',
      voice_id: typeof voice_id === 'string' ? voice_id : 'female',
      speed: typeof speed === 'number' ? speed : 1.0,
      volume: typeof volume === 'number' ? volume : 1.0,
    }
    const response = await requestWithRetry('post', '/synthesize-voice', { data: payload }, 1)
    return response.data
  } catch (error) {
    console.error('语音合成API调用失败:', error)
    return {
      success: false,
      message: error.response?.data?.message || '服务器错误',
    }
  }
}

export const appendCacheParam = (rawUrl, version) => {
  const url = typeof rawUrl === 'string' ? rawUrl.trim() : ''
  const ver = typeof version === 'string' || typeof version === 'number' ? String(version).trim() : ''
  if (!url) return ''
  if (!ver) return url
  const glue = url.includes('?') ? '&' : '?'
  return `${url}${glue}v=${encodeURIComponent(ver)}`
}

export const getBotAvatarMeta = async () => {
  if (readAppMode() !== 'online') {
    return { success: false, message: '离线模式下无法获取机器人头像，请切换到在线模式' }
  }
  const response = await requestWithRetry('get', '/bot/avatar/meta', {}, 1)
  return response.data || {}
}

export const getBotProfile = async () => {
  if (readAppMode() !== 'online') {
    return { success: false, message: '离线模式下无法获取机器人资料，请切换到在线模式' }
  }
  const response = await requestWithRetry('get', '/bot/profile', {}, 1)
  return response.data || {}
}

export const botAdminApi = {
  async getProfile() {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取机器人资料，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry('get', '/admin/bot/profile', { config: { headers } }, 1)
    return response.data || {}
  },
  async listChangeLogs({ limit = 20, offset = 0 } = {}) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取变更记录，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry(
      'get',
      '/admin/bot/change-logs',
      { params: { limit, offset }, config: { headers } },
      1
    )
    return response.data || {}
  },
  async updateProfile({ name, file, baseUpdatedAt, onProgress } = {}) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法更新机器人资料，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(true)
    const formData = new FormData()
    if (typeof name === 'string') {
      formData.append('name', name)
    }
    if (baseUpdatedAt) {
      formData.append('base_updated_at', String(baseUpdatedAt))
    }
    if (file) {
      formData.append('file', file, file.name || 'bot-avatar.jpg')
    }
    const response = await requestWithRetry(
      'put',
      '/admin/bot/profile',
      {
        data: formData,
        config: {
          headers,
          onUploadProgress: typeof onProgress === 'function' ? onProgress : undefined,
        },
      },
      1
    )
    return response.data || {}
  },
}

export const userAdminApi = {
  async listUsers({ limit = 50, offset = 0 } = {}) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取用户列表，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry(
      'get',
      '/admin/users',
      { params: { limit, offset, _t: Date.now() }, config: { headers } },
      1
    )
    return response.data || {}
  },
  async getUser(id) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取用户信息，请切换到在线模式' }
    }
    if (!id) {
      return { success: false, message: '用户ID不能为空' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry(
      'get',
      `/admin/users/${encodeURIComponent(id)}`,
      { config: { headers } },
      1
    )
    return response.data || {}
  },
  async updateUser(id, fields) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法更新用户信息，请切换到在线模式' }
    }
    if (!id) {
      return { success: false, message: '用户ID不能为空' }
    }
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry(
      'put',
      `/admin/users/${encodeURIComponent(id)}`,
      { data: fields || {}, config: { headers } },
      1
    )
    return response.data || {}
  },
  async updateUserStatus(id, disabled) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法更新用户状态，请切换到在线模式' }
    }
    if (!id) {
      return { success: false, message: '用户ID不能为空' }
    }
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry(
      'post',
      `/admin/users/${encodeURIComponent(id)}/status`,
      { data: { disabled }, config: { headers } },
      1
    )
    return response.data || {}
  },
  deleteUser(userId) {
    return requestWithRetry('delete', `/admin/users/${encodeURIComponent(userId)}`, { config: { headers: buildAuthHeaders(true) } }, 1)
  },
}

export const getAuthState = () => {
  return getStoredAuth()
}

export const subscribeAuthState = (listener, { immediate = true } = {}) => {
  if (typeof listener !== 'function') return () => {}

  const handleAuthChanged = (event) => {
    const detail = event && event.detail ? event.detail : getStoredAuth()
    listener(detail)
  }

  const handleStorage = (event) => {
    if (!event) return
    const key = event.key || ''
    if (key !== AUTH_TOKEN_KEY && key !== AUTH_CSRF_KEY && key !== AUTH_USER_KEY) return
    listener(getStoredAuth())
  }

  if (typeof window !== 'undefined') {
    window.addEventListener('authChanged', handleAuthChanged)
    window.addEventListener('storage', handleStorage)
  }

  if (immediate) {
    listener(getStoredAuth())
  }

  return () => {
    if (typeof window !== 'undefined') {
      window.removeEventListener('authChanged', handleAuthChanged)
      window.removeEventListener('storage', handleStorage)
    }
  }
}

export const clearAuth = () => {
  clearAuthState()
  return true
}

const migrateHistoryIfNeeded = async () => {
  const { user } = getStoredAuth()
  const accountId = user && typeof user.id === 'string' ? user.id : ''
  const anonId = localStorage.getItem('user_id') || ''
  if (!accountId || !anonId || accountId === anonId) {
    return null
  }
  try {
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry(
      'post',
      '/user/migrate-history',
      { data: { source_user_id: anonId }, config: { headers } },
      1
    )
    const data = response.data || {}
    if (data.success) {
      localStorage.setItem('user_id', accountId)
    }
    return data
  } catch {
    return null
  }
}

export const authApi = {
  async register(payload) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法注册，请切换到在线模式' }
    }
    const response = await requestWithRetry('post', '/auth/register', { data: payload }, 1)
    const data = response.data || {}
    if (data.success) {
      persistAuth(data)
      const migrated = await migrateHistoryIfNeeded()
      if (migrated && migrated.success) {
        if (migrated.statistics) {
          data.statistics = migrated.statistics
        }
        if (Array.isArray(migrated.recent_history)) {
          data.recent_history = migrated.recent_history
        }
      }
    }
    return data
  },
  async login(payload) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法登录，请切换到在线模式' }
    }
    const response = await requestWithRetry('post', '/auth/login', { data: payload }, 1)
    const data = response.data || {}
    if (data.success) {
      persistAuth(data)
      const migrated = await migrateHistoryIfNeeded()
      if (migrated && migrated.success) {
        if (migrated.statistics) {
          data.statistics = migrated.statistics
        }
        if (Array.isArray(migrated.recent_history)) {
          data.recent_history = migrated.recent_history
        }
      }
    }
    return data
  },
  async refresh() {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法刷新会话，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry('post', '/auth/refresh', { config: { headers } }, 1)
    const data = response.data || {}
    if (data.success) {
      persistAuth(data)
    }
    return data
  },
  async getProfile() {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取个人资料，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry('get', '/user/profile', { config: { headers } }, 1)
    const data = response.data || {}
    if (data.success && data.user) {
      const current = getStoredAuth()
      persistAuth({
        token: data.token || current.token,
        csrf_token: data.csrf_token || current.csrfToken,
        user: data.user
      })
    }
    return data
  },
  async updateProfile(fields) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法更新资料，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry('put', '/user/profile', { data: fields, config: { headers } }, 1)
    const data = response.data || {}
    if (data.success && data.user) {
      const current = getStoredAuth()
      persistAuth({
        token: current.token,
        csrf_token: current.csrfToken,
        user: data.user
      })
    }
    return data
  },
  async changePassword(payload) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法修改密码，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry('post', '/user/password', { data: payload, config: { headers } }, 1)
    const data = response.data || {}
    return data
  },
  async exportBackup() {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法导出数据，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry('get', '/user/backup', { config: { headers } }, 1)
    const data = response.data || {}
    return data
  },
  async uploadAvatar(file, filename) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法上传头像，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(true)
    const formData = new FormData()
    formData.append('file', file, filename || file.name || 'avatar.jpg')
    const response = await requestWithRetry(
      'post',
      '/user/avatar',
      {
        data: formData,
        config: {
          headers
        }
      },
      1
    )
    const data = response.data || {}
    if (data.success && data.user) {
      const current = getStoredAuth()
      persistAuth({
        token: current.token,
        csrf_token: current.csrfToken,
        user: data.user
      })
    }
    return data
  },
  async getTheme() {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法获取主题设置，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(false)
    const response = await requestWithRetry('get', '/user/theme', { config: { headers } }, 1)
    return response.data || {}
  },
  async updateTheme(payload) {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法更新主题设置，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry('put', '/user/theme', { data: payload, config: { headers } }, 1)
    return response.data || {}
  },
  async resetTheme() {
    if (readAppMode() !== 'online') {
      return { success: false, message: '离线模式下无法重置主题设置，请切换到在线模式' }
    }
    const headers = buildAuthHeaders(true)
    const response = await requestWithRetry('delete', '/user/theme', { config: { headers } }, 1)
    return response.data || {}
  },
  logout() {
    clearAuthState()
  }
}
