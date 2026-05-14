import fs from 'node:fs/promises'
import path from 'node:path'
import puppeteer from 'puppeteer-core'

const targetUrl = process.env.HOME_URL || 'http://localhost:5175/'
const outDir = process.env.HOME_SCREENSHOT_DIR || path.resolve('docs', 'homepage', 'screenshots')

const viewports = [
  { name: '1200', width: 1200, height: 800 },
  { name: '992', width: 992, height: 800 },
  { name: '768', width: 768, height: 860 },
  { name: '576', width: 576, height: 900 },
]

const ensureDir = async (dir) => {
  await fs.mkdir(dir, { recursive: true })
}

const findChromeExecutable = async () => {
  const candidates = [
    process.env.CHROME_PATH,
    'C:\\\\Program Files\\\\Google\\\\Chrome\\\\Application\\\\chrome.exe',
    'C:\\\\Program Files (x86)\\\\Google\\\\Chrome\\\\Application\\\\chrome.exe',
    'C:\\\\Program Files\\\\Microsoft\\\\Edge\\\\Application\\\\msedge.exe',
    'C:\\\\Program Files (x86)\\\\Microsoft\\\\Edge\\\\Application\\\\msedge.exe',
  ].filter(Boolean)

  for (const candidate of candidates) {
    try {
      await fs.access(candidate)
      return candidate
    } catch {
    }
  }
  return ''
}

const main = async () => {
  await ensureDir(outDir)

  const executablePath = await findChromeExecutable()
  if (!executablePath) {
    throw new Error('Chrome executable not found. Set CHROME_PATH to your browser executable path.')
  }

  const browser = await puppeteer.launch({
    headless: 'new',
    executablePath,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  })

  try {
    for (const vp of viewports) {
      const page = await browser.newPage()
      await page.setViewport({ width: vp.width, height: vp.height, deviceScaleFactor: 2 })
      await page.evaluateOnNewDocument(() => {
        try {
          localStorage.setItem('auth_token', 'demo_token')
          localStorage.setItem('auth_user', JSON.stringify({ id: 'demo', name: 'demo' }))
        } catch {
        }
      })
      await page.goto(targetUrl, { waitUntil: 'networkidle0' })
      await page.waitForTimeout(500)

      const filePath = path.join(outDir, `home_${vp.name}.png`)
      await page.screenshot({ path: filePath, fullPage: true })
      await page.close()
    }
  } finally {
    await browser.close()
  }
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
