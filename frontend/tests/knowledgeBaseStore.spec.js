import { beforeEach, describe, expect, it, vi } from 'vitest'

const checkBackendConnection = vi.fn()
const getEffectiveUserId = vi.fn(() => 'user_test')
const knowledgeBaseApi = {
  getKnowledgeList: vi.fn(),
  addKnowledge: vi.fn(),
  updateKnowledge: vi.fn(),
  deleteKnowledge: vi.fn(),
}

vi.mock('@/utils/api', () => ({
  checkBackendConnection,
  getEffectiveUserId,
  knowledgeBaseApi,
}))

describe('useKnowledgeBaseStore', () => {
  beforeEach(() => {
    vi.resetModules()
    localStorage.clear()
    checkBackendConnection.mockReset()
    getEffectiveUserId.mockReset().mockReturnValue('user_test')
    knowledgeBaseApi.getKnowledgeList.mockReset()
    knowledgeBaseApi.addKnowledge.mockReset()
    knowledgeBaseApi.updateKnowledge.mockReset()
    knowledgeBaseApi.deleteKnowledge.mockReset()
  })

  it('loads cached knowledge when backend is unavailable', async () => {
    localStorage.setItem(
      'local_knowledge',
      JSON.stringify([
        {
          id: 'cached-1',
          title: '缓存知识',
          content: '来自浏览器缓存',
          category: '常用',
          tags: ['缓存'],
          createdAt: '2026-04-14T10:00:00+08:00',
          updatedAt: '2026-04-14T10:00:00+08:00',
        },
      ]),
    )
    checkBackendConnection.mockResolvedValue(false)

    const { useKnowledgeBaseStore } = await import('@/features/knowledgeBase/useKnowledgeBaseStore')
    const store = useKnowledgeBaseStore()
    await store.start()

    expect(store.entries.value).toHaveLength(1)
    expect(store.entries.value[0].id).toBe('cached-1')
    expect(store.syncStatus.value.online).toBe(false)
    expect(store.syncStatus.value.pendingCount).toBe(0)
    expect(store.syncStatus.value.conflictCount).toBe(0)

    store.stop()
  })

  it('refreshes knowledge from backend when reachable', async () => {
    checkBackendConnection.mockResolvedValue(true)
    knowledgeBaseApi.getKnowledgeList.mockResolvedValue({
      data: [
        {
          id: 'remote-1',
          title: '远端知识',
          content: '来自 knowledge.json',
          category: '常用',
          tags: ['远端'],
          createdAt: '2026-04-14T11:00:00+08:00',
          updatedAt: '2026-04-14T11:00:00+08:00',
        },
      ],
      cached: false,
    })

    const { useKnowledgeBaseStore } = await import('@/features/knowledgeBase/useKnowledgeBaseStore')
    const store = useKnowledgeBaseStore()
    await store.start()

    expect(store.entries.value).toHaveLength(1)
    expect(store.entries.value[0].id).toBe('remote-1')
    expect(store.syncStatus.value.online).toBe(true)
    expect(JSON.parse(localStorage.getItem('local_knowledge'))[0].id).toBe('remote-1')

    store.stop()
  })
})
