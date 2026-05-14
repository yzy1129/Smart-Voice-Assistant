import path from 'node:path'
import { randomUUID } from 'node:crypto'
import fsp from 'node:fs/promises'

const ROOT_PATH = path.resolve(process.cwd(), '..', 'knowledge.json')
const USER_ID = process.env.KNOWLEDGE_TEST_USER_ID || 'load-test-user'
const ENTRY_COUNT = Math.max(1, Number(process.env.KNOWLEDGE_LOAD_COUNT || 500))

const normalizePayload = (payload) => {
  if (!payload || typeof payload !== 'object') {
    return { schemaVersion: 1, users: {} }
  }
  const users = payload.users && typeof payload.users === 'object' ? payload.users : {}
  return {
    schemaVersion: Number.isInteger(payload.schemaVersion) && payload.schemaVersion > 0 ? payload.schemaVersion : 1,
    users,
  }
}

const loadKnowledge = async () => {
  try {
    const text = await fsp.readFile(ROOT_PATH, 'utf8')
    return normalizePayload(JSON.parse(text))
  } catch {
    return { schemaVersion: 1, users: {} }
  }
}

const buildEntry = (index) => {
  const timestamp = new Date(Date.now() - index * 1000).toISOString()
  return {
    id: randomUUID(),
    title: `并发写入测试 ${index + 1}`,
    content: `用于压力测试 knowledge.json 的离线知识条目 ${index + 1}。`,
    category: '压测',
    tags: ['压测', 'load-test'],
    createdAt: timestamp,
    updatedAt: timestamp,
  }
}

const main = async () => {
  const payload = await loadKnowledge()
  payload.users[USER_ID] = Array.from({ length: ENTRY_COUNT }, (_, index) => buildEntry(index))
  await fsp.writeFile(ROOT_PATH, `${JSON.stringify(payload, null, 2)}\n`, 'utf8')
  const stat = await fsp.stat(ROOT_PATH)
  console.log(
    JSON.stringify(
      {
        filePath: ROOT_PATH,
        userId: USER_ID,
        totalEntries: payload.users[USER_ID].length,
        fileSizeBytes: stat.size,
      },
      null,
      2,
    ),
  )
}

main().catch((error) => {
  console.error(error)
  process.exit(1)
})
