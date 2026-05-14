import { computed, ref, shallowRef } from 'vue'
import { checkBackendConnection, getEffectiveUserId, knowledgeBaseApi } from '@/utils/api'

const CACHE_KEY = 'local_knowledge'
const ALL_CATEGORY = '全部'

const safeJsonParse = (value, fallback) => {
  if (typeof value !== 'string' || !value.trim()) return fallback
  try {
    return JSON.parse(value)
  } catch {
    return fallback
  }
}

const nowIso = () => new Date().toISOString()

const normalizeEntry = (entry) => {
  if (!entry || typeof entry !== 'object') return null
  const id = typeof entry.id === 'string' ? entry.id : entry.id != null ? String(entry.id) : ''
  const title = typeof entry.title === 'string' ? entry.title : ''
  const content = typeof entry.content === 'string' ? entry.content : ''
  const category = typeof entry.category === 'string' ? entry.category : ''
  const tags = Array.isArray(entry.tags) ? entry.tags.filter((item) => typeof item === 'string') : []
  const createdAt = entry.createdAt || entry.created_at || ''
  const updatedAt = entry.updatedAt || entry.updated_at || ''
  return {
    ...entry,
    id,
    title,
    content,
    category,
    tags,
    createdAt,
    updatedAt,
  }
}

const computeMeta = (entry) => {
  const updatedAtMs = Date.parse(entry.updatedAt) || 0
  const createdAtMs = Date.parse(entry.createdAt) || 0
  const searchText = `${entry.title}\n${entry.content}\n${entry.category}\n${entry.tags.join(' ')}`.toLowerCase()
  return { updatedAtMs, createdAtMs, searchText }
}

const readCacheEntries = () => {
  const cached = safeJsonParse(localStorage.getItem(CACHE_KEY), [])
  if (!Array.isArray(cached)) return []
  return cached.map(normalizeEntry).filter(Boolean)
}

const writeCacheEntries = (entries) => {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(entries))
  } catch {
  }
}

export const useKnowledgeBaseStore = () => {
  const entries = ref([])
  const isLoading = ref(false)
  const isMutating = ref(false)
  const lastError = ref('')
  const lastSyncAt = ref('')
  const connection = ref({ mode: 'backend', online: false })
  const pendingOps = ref([])
  const conflicts = ref([])

  const searchQuery = ref('')
  const selectedCategory = ref(ALL_CATEGORY)
  const currentPage = ref(1)
  const pageSize = ref(10)

  const byId = shallowRef(new Map())
  const metaById = shallowRef(new Map())
  const sortedIds = ref([])

  let backendEs = null
  let pollTimer = null
  let reconnectTimer = null
  let reconnectAttempt = 0
  let listenersBound = false

  const rebuildIndex = (nextEntries) => {
    const nextById = new Map()
    const nextMeta = new Map()
    for (const rawEntry of nextEntries) {
      const entry = normalizeEntry(rawEntry)
      if (!entry || !entry.id) continue
      nextById.set(entry.id, entry)
      nextMeta.set(entry.id, computeMeta(entry))
    }
    const ids = Array.from(nextById.keys()).sort((left, right) => {
      const leftMeta = nextMeta.get(left)?.updatedAtMs || 0
      const rightMeta = nextMeta.get(right)?.updatedAtMs || 0
      return rightMeta - leftMeta
    })
    byId.value = nextById
    metaById.value = nextMeta
    sortedIds.value = ids
  }

  const setEntries = (nextEntries, { writeCache = true } = {}) => {
    const normalized = Array.isArray(nextEntries) ? nextEntries.map(normalizeEntry).filter(Boolean) : []
    entries.value = normalized
    rebuildIndex(normalized)
    if (writeCache) writeCacheEntries(normalized)
  }

  const markSynced = () => {
    lastSyncAt.value = nowIso()
    lastError.value = ''
  }

  const updateConnection = async () => {
    const online = await checkBackendConnection()
    connection.value = { mode: 'backend', online }
    return online
  }

  const refreshFromBackend = async ({ quiet = false } = {}) => {
    const online = await updateConnection()
    if (!online) {
      setEntries(readCacheEntries(), { writeCache: false })
      if (!quiet) {
        lastError.value = '后端不可用，当前显示本地缓存。'
      }
      return { data: entries.value, cached: true }
    }

    const response = await knowledgeBaseApi.getKnowledgeList()
    const list = Array.isArray(response?.data) ? response.data : []
    setEntries(list, { writeCache: !response?.cached })
    if (response?.cached) {
      if (!quiet) {
        lastError.value = response?.error?.message || '知识库刷新失败，当前显示本地缓存。'
      }
    } else {
      markSynced()
    }
    return { data: list, cached: Boolean(response?.cached) }
  }

  const refreshFromLocalService = async () => refreshFromBackend()

  const ensureBackendWritable = async () => {
    const online = await updateConnection()
    if (!online) {
      throw new Error('后端不可用，无法写入 knowledge.json。')
    }
  }

  const addEntry = async (data) => {
    isMutating.value = true
    lastError.value = ''
    try {
      await ensureBackendWritable()
      await knowledgeBaseApi.addKnowledge({
        title: data?.title || '',
        content: data?.content || '',
        category: data?.category || '',
        tags: Array.isArray(data?.tags) ? data.tags : [],
      })
      await refreshFromBackend({ quiet: true })
      markSynced()
    } catch (error) {
      lastError.value = error?.message || '添加知识失败。'
      throw error
    } finally {
      isMutating.value = false
    }
  }

  const updateEntry = async (id, fields) => {
    isMutating.value = true
    lastError.value = ''
    try {
      await ensureBackendWritable()
      await knowledgeBaseApi.updateKnowledge(id, {
        title: fields?.title,
        content: fields?.content,
        category: fields?.category,
        tags: Array.isArray(fields?.tags) ? fields.tags : fields?.tags,
      })
      await refreshFromBackend({ quiet: true })
      markSynced()
    } catch (error) {
      lastError.value = error?.message || '更新知识失败。'
      throw error
    } finally {
      isMutating.value = false
    }
  }

  const deleteEntry = async (id) => {
    isMutating.value = true
    lastError.value = ''
    try {
      await ensureBackendWritable()
      await knowledgeBaseApi.deleteKnowledge(id)
      const nextEntries = entries.value.filter((entry) => entry.id !== id)
      setEntries(nextEntries)
      markSynced()
    } catch (error) {
      lastError.value = error?.message || '删除知识失败。'
      throw error
    } finally {
      isMutating.value = false
    }
  }

  const flushPendingOps = async () => ({ pendingCount: 0 })

  const resolveConflict = async () => ({ resolved: false })

  const totalKnowledge = computed(() => entries.value.length)

  const knowledgeCategories = computed(() => {
    const categories = new Set()
    for (const entry of entries.value) {
      if (entry.category) categories.add(entry.category)
    }
    return Array.from(categories).sort((left, right) => left.localeCompare(right, 'zh-CN'))
  })

  const recentKnowledge = computed(() => {
    const weekAgo = Date.now() - 7 * 24 * 60 * 60 * 1000
    let count = 0
    for (const id of sortedIds.value) {
      const meta = metaById.value.get(id)
      if (meta?.createdAtMs > weekAgo) count += 1
    }
    return count
  })

  const queryTokens = computed(() => {
    const normalized = searchQuery.value.trim().toLowerCase()
    return normalized ? normalized.split(/\s+/).filter(Boolean) : []
  })

  const filteredIds = computed(() => {
    const tokens = queryTokens.value
    const category = selectedCategory.value
    return sortedIds.value.filter((id) => {
      const entry = byId.value.get(id)
      if (!entry) return false
      if (category && category !== ALL_CATEGORY && entry.category !== category) return false
      if (!tokens.length) return true
      const searchText = metaById.value.get(id)?.searchText || ''
      return tokens.every((token) => searchText.includes(token))
    })
  })

  const filteredTotal = computed(() => filteredIds.value.length)

  const paginatedKnowledge = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    const end = start + pageSize.value
    return filteredIds.value.slice(start, end).map((id) => byId.value.get(id)).filter(Boolean)
  })

  const syncStatus = computed(() => ({
    mode: connection.value.mode,
    online: connection.value.online,
    isLoading: isLoading.value,
    isSyncing: isMutating.value,
    lastError: lastError.value,
    lastSyncAt: lastSyncAt.value,
    pendingCount: 0,
    conflictCount: 0,
  }))

  const applyRemoteSnapshot = (payload) => {
    const list = Array.isArray(payload?.entries) ? payload.entries : []
    setEntries(list)
    connection.value = { mode: 'backend', online: true }
    reconnectAttempt = 0
    markSynced()
  }

  const stopBackendStream = () => {
    if (!backendEs) return
    backendEs.close()
    backendEs = null
  }

  const scheduleReconnect = () => {
    if (reconnectTimer) return
    const delay = Math.min(30000, 1000 * 2 ** reconnectAttempt)
    reconnectAttempt += 1
    reconnectTimer = window.setTimeout(() => {
      reconnectTimer = null
      startBackendStream()
    }, delay)
  }

  const startBackendStream = () => {
    if (backendEs || typeof EventSource === 'undefined') return
    const userId = getEffectiveUserId()
    const url = `/api/knowledge/stream?user_id=${encodeURIComponent(userId)}`
    const es = new EventSource(url)

    es.addEventListener('snapshot', (event) => {
      try {
        applyRemoteSnapshot(JSON.parse(event.data))
      } catch {
      }
    })

    es.addEventListener('knowledge_updated', (event) => {
      try {
        applyRemoteSnapshot(JSON.parse(event.data))
      } catch {
      }
    })

    es.addEventListener('error', () => {
      connection.value = { mode: 'backend', online: false }
      stopBackendStream()
      scheduleReconnect()
    })

    backendEs = es
  }

  const startPolling = () => {
    if (pollTimer) return
    pollTimer = window.setInterval(async () => {
      if (document.visibilityState !== 'visible') return
      if (isLoading.value || isMutating.value) return
      await refreshFromBackend({ quiet: true }).catch(() => undefined)
    }, 10000)
  }

  const stopPolling = () => {
    if (!pollTimer) return
    window.clearInterval(pollTimer)
    pollTimer = null
  }

  const handleVisibility = async () => {
    if (document.visibilityState !== 'visible') return
    await refreshFromBackend({ quiet: true }).catch(() => undefined)
  }

  const handleOnline = async () => {
    await refreshFromBackend({ quiet: true }).catch(() => undefined)
    startBackendStream()
  }

  const bindListeners = () => {
    if (listenersBound) return
    document.addEventListener('visibilitychange', handleVisibility)
    window.addEventListener('online', handleOnline)
    listenersBound = true
  }

  const unbindListeners = () => {
    if (!listenersBound) return
    document.removeEventListener('visibilitychange', handleVisibility)
    window.removeEventListener('online', handleOnline)
    listenersBound = false
  }

  const start = async () => {
    isLoading.value = true
    lastError.value = ''
    setEntries(readCacheEntries(), { writeCache: false })
    bindListeners()
    try {
      await refreshFromBackend({ quiet: true })
      startBackendStream()
      startPolling()
    } catch (error) {
      lastError.value = error?.message || '知识库初始化失败。'
    } finally {
      isLoading.value = false
    }
  }

  const stop = () => {
    stopPolling()
    stopBackendStream()
    if (reconnectTimer) {
      window.clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    unbindListeners()
  }

  return {
    entries,
    isLoading,
    isMutating,
    lastError,
    lastSyncAt,
    connection,
    pendingOps,
    conflicts,
    searchQuery,
    selectedCategory,
    currentPage,
    pageSize,
    totalKnowledge,
    recentKnowledge,
    knowledgeCategories,
    filteredTotal,
    paginatedKnowledge,
    syncStatus,
    start,
    stop,
    refreshFromBackend,
    refreshFromLocalService,
    flushPendingOps,
    addEntry,
    updateEntry,
    deleteEntry,
    resolveConflict,
  }
}
