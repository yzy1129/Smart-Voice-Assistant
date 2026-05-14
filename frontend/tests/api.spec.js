import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const requestMock = vi.fn()
const getMock = vi.fn()

vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => ({
      request: requestMock,
      get: getMock,
      interceptors: {
        response: {
          use: vi.fn(),
        },
      },
    })),
  },
}))

describe('chat api helpers', () => {
  beforeEach(() => {
    vi.resetModules()
    requestMock.mockReset()
    getMock.mockReset()
    localStorage.clear()
    localStorage.setItem('user_id', 'user_test')
    delete globalThis.fetch
  })

  afterEach(() => {
    delete globalThis.fetch
  })

  it('injects chat_mode into textChat requests', async () => {
    localStorage.setItem('app_mode', 'offline')
    requestMock.mockResolvedValue({ data: { success: true, assistant_reply: 'ok' } })

    const api = await import('../src/utils/api.js')
    await api.textChat({ user_input: 'hello' })

    expect(requestMock).toHaveBeenCalledTimes(1)
    expect(requestMock.mock.calls[0][0]).toEqual(
      expect.objectContaining({
        method: 'post',
        url: '/chat/text',
        data: expect.objectContaining({
          user_id: 'user_test',
          user_input: 'hello',
          chat_mode: 'offline',
        }),
      }),
    )
  })

  it('injects chat_mode into voiceChat form data', async () => {
    localStorage.setItem('app_mode', 'offline')
    requestMock.mockResolvedValue({ data: { success: true } })

    const api = await import('../src/utils/api.js')
    const formData = new FormData()
    await api.voiceChat(formData)

    const payload = requestMock.mock.calls[0][0].data
    expect(payload.get('user_id')).toBe('user_test')
    expect(payload.get('chat_mode')).toBe('offline')
  })

  it('injects chat_mode into streamTextChat fetch body', async () => {
    localStorage.setItem('app_mode', 'offline')
    const encoder = new TextEncoder()
    const chunks = [
      'data: {"type":"meta","conversation_id":"conv-1"}\n\n',
      'data: {"type":"done","assistant_reply":"ok","conversation_id":"conv-1"}\n\n',
    ]
    let index = 0

    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      body: {
        getReader() {
          return {
            read: vi.fn().mockImplementation(async () => {
              if (index < chunks.length) {
                return { done: false, value: encoder.encode(chunks[index++]) }
              }
              return { done: true, value: undefined }
            }),
          }
        },
      },
    })

    const api = await import('../src/utils/api.js')
    const result = await api.streamTextChat({ user_input: 'stream me', user_input_type: 'voice' })

    expect(globalThis.fetch).toHaveBeenCalledTimes(1)
    const [, options] = globalThis.fetch.mock.calls[0]
    const body = JSON.parse(options.body)
    expect(body.chat_mode).toBe('offline')
    expect(body.user_id).toBe('user_test')
    expect(body.user_input_type).toBe('voice')
    expect(result.assistant_reply).toBe('ok')
  })
})
