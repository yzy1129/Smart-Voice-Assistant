import path from 'node:path'
import { randomUUID } from 'node:crypto'
import fsp from 'node:fs/promises'

const ROOT_PATH = path.resolve(process.cwd(), '..', 'knowledge.json')
const USER_ID = process.env.KNOWLEDGE_USER_ID || 'admin'
const ENTRY_COUNT = Math.max(1, Number(process.env.KNOWLEDGE_ENTRY_COUNT || 200))

const categories = ['常用', '办公', '产品', '售后', '培训']
const titles = [
  '欢迎语模板',
  '项目启动说明',
  '常见问题处理',
  '网络故障排查',
  '账号开通流程',
  '日报填写规范',
  '语音设备校准',
  '售后回访话术',
]
const tagPool = ['问候', '流程', '客服', '设备', '排查', '办公', '知识库']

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
  const createdAt = new Date(Date.now() - index * 60_000).toISOString()
  const title = `${titles[index % titles.length]} ${index + 1}`
  const category = categories[index % categories.length]
  const tags = [tagPool[index % tagPool.length], category]
  return {
    id: randomUUID(),
    title,
    content: `这是为离线知识库生成的示例条目 ${index + 1}。分类：${category}。你可以直接编辑 knowledge.json 或在前端知识库页面修改它。`,
    category,
    tags,
    createdAt,
    updatedAt: createdAt,
  }
}

const main = async () => {
  const payload = await loadKnowledge()
  payload.users[USER_ID] = Array.from({ length: ENTRY_COUNT }, (_, index) => buildEntry(index))
  await fsp.writeFile(ROOT_PATH, `${JSON.stringify(payload, null, 2)}\n`, 'utf8')
  console.log(
    JSON.stringify(
      {
        filePath: ROOT_PATH,
        userId: USER_ID,
        totalEntries: payload.users[USER_ID].length,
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
