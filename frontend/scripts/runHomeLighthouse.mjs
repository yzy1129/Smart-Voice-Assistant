import fs from 'node:fs/promises'
import path from 'node:path'
import { spawn } from 'node:child_process'
import puppeteer from 'puppeteer-core'

const targetUrl = process.env.HOME_URL || 'http://localhost:5175/'
const outDir = process.env.HOME_LIGHTHOUSE_DIR || path.resolve('docs', 'homepage', 'lighthouse')
const profileDir = process.env.HOME_LIGHTHOUSE_PROFILE || path.resolve('.lighthouse-profile')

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

const seedAuthProfile = async () => {
  await ensureDir(profileDir)
  const executablePath = await findChromeExecutable()
  if (!executablePath) {
    throw new Error('Chrome executable not found. Set CHROME_PATH to your browser executable path.')
  }
  const browser = await puppeteer.launch({
    headless: 'new',
    executablePath,
    userDataDir: profileDir,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  })
  try {
    const page = await browser.newPage()
    await page.evaluateOnNewDocument(() => {
      try {
        localStorage.setItem('auth_token', 'demo_token')
        localStorage.setItem('auth_user', JSON.stringify({ id: 'demo', name: 'demo' }))
      } catch {
      }
    })
    await page.goto(targetUrl, { waitUntil: 'networkidle0' })
    await page.close()
  } finally {
    await browser.close()
  }
}

const run = (args, { cwd } = {}) =>
  new Promise((resolve, reject) => {
    const child = spawn(process.platform === 'win32' ? 'npx.cmd' : 'npx', args, {
      cwd,
      stdio: 'inherit',
      env: process.env,
    })
    child.on('exit', (code) => {
      if (code === 0) resolve()
      else reject(new Error(`Command failed: npx ${args.join(' ')}`))
    })
  })

const main = async () => {
  await ensureDir(outDir)
  await seedAuthProfile()

  const shared = [
    targetUrl,
    '--disable-storage-reset',
    '--output=html',
    '--output=json',
    `--output-path=${path.join(outDir, 'home_desktop')}`,
    `--chrome-flags=--headless=new --no-sandbox --disable-setuid-sandbox --user-data-dir=${profileDir}`,
    '--quiet',
  ]

  await run(['lighthouse', ...shared, '--preset=desktop'], { cwd: process.cwd() })

  const mobileOut = [
    targetUrl,
    '--disable-storage-reset',
    '--output=html',
    '--output=json',
    `--output-path=${path.join(outDir, 'home_mobile')}`,
    `--chrome-flags=--headless=new --no-sandbox --disable-setuid-sandbox --user-data-dir=${profileDir}`,
    '--quiet',
    '--preset=mobile',
  ]
  await run(['lighthouse', ...mobileOut], { cwd: process.cwd() })
}

main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
