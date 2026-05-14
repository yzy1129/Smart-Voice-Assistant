import { vi } from 'vitest'

if (!globalThis.localStorage) {
  const store = new Map()
  globalThis.localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
    clear: () => store.clear(),
  }
}

if (!globalThis.EventSource) {
  globalThis.EventSource = class EventSourceMock {
    constructor() {
      this.listeners = new Map()
    }
    addEventListener(type, cb) {
      const list = this.listeners.get(type) || []
      list.push(cb)
      this.listeners.set(type, list)
    }
    removeEventListener(type, cb) {
      const list = this.listeners.get(type) || []
      this.listeners.set(
        type,
        list.filter((x) => x !== cb),
      )
    }
    close() {}
    emit(type, data) {
      const list = this.listeners.get(type) || []
      for (const cb of list) cb({ data: JSON.stringify(data) })
    }
  }
}

vi.stubGlobal('matchMedia', vi.fn().mockImplementation(() => ({ matches: false, addEventListener() {}, removeEventListener() {} })))

