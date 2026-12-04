const { app, BrowserWindow, dialog, ipcMain, session } = require('electron')
const { spawn, execFileSync } = require('child_process')
const fs = require('fs')
const http = require('http')
const net = require('net')
const os = require('os')
const path = require('path')

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.json': 'application/json',
}

let uiServer = null
let agentProc = null
let mainWin = null

function isPortOpen(port) {
  return new Promise((resolve) => {
    const sock = net.createConnection({ host: '127.0.0.1', port })
    sock.setTimeout(300)
    sock.once('connect', () => {
      sock.destroy()
      resolve(true)
    })
    sock.once('error', () => resolve(false))
    sock.once('timeout', () => {
      sock.destroy()
      resolve(false)
    })
  })
}

async function isSiftAgent(port) {
  try {
    const res = await fetch(`http://127.0.0.1:${port}/health`)
    if (!res.ok) return false
    const data = await res.json()
    return data && data.service === 'sift-agent'
  } catch {
    return false
  }
}

async function pickAgentPort() {
  for (const port of [8765, 8766]) {
    if (await isSiftAgent(port)) return { port, alreadyRunning: true }
    if (!(await isPortOpen(port))) return { port, alreadyRunning: false }
  }
  throw new Error('Both ports 8765 and 8766 are occupied by another service.')
}

function getWebDistDir() {
  return app.isPackaged
    ? path.join(process.resourcesPath, 'web', 'dist')
    : path.resolve(__dirname, '..', 'web', 'dist')
}

function startAgentProcess(port) {
  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, 'agent', 'sift-agent.exe')
    return spawn(exe, ['--host', '127.0.0.1', '--port', String(port)], {
      windowsHide: true,
      stdio: 'ignore',
    })
  }
  const py = path.resolve(__dirname, '..', 'agent', '.venv', 'Scripts', 'python.exe')
  const entry = path.resolve(__dirname, '..', 'agent', 'agent_entry.py')
  return spawn(py, [entry, '--host', '127.0.0.1', '--port', String(port)], {
    cwd: path.resolve(__dirname, '..', 'agent'),
    windowsHide: true,
    stdio: 'ignore',
  })
}

async function waitForAgent(port) {
  for (let i = 0; i < 80; i += 1) {
    if (await isSiftAgent(port)) return
    await new Promise((r) => setTimeout(r, 150))
  }
  throw new Error(`Sift agent failed to start on 127.0.0.1:${port}`)
}

async function startStaticUiServer(distDir, ports = [5173, 5174]) {
  for (const port of ports) {
    if (await isPortOpen(port)) continue
    const srv = http.createServer((req, res) => {
      const reqPath = (req.url || '/').split('?')[0]
      const rel = reqPath === '/' ? 'index.html' : reqPath.replace(/^\/+/, '')
      const safePath = path.normalize(path.join(distDir, rel))
      if (!safePath.startsWith(distDir) || !fs.existsSync(safePath) || fs.statSync(safePath).isDirectory()) {
        const fallback = path.join(distDir, 'index.html')
        res.writeHead(200, { 'Content-Type': MIME['.html'] })
        fs.createReadStream(fallback).pipe(res)
        return
      }
      const ext = path.extname(safePath).toLowerCase()
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' })
      fs.createReadStream(safePath).pipe(res)
    })
    await new Promise((resolve, reject) => {
      srv.once('error', reject)
      srv.listen(port, '127.0.0.1', resolve)
    })
    return { server: srv, port }
  }
  throw new Error(`All UI ports (${ports.join(', ')}) are occupied by another service.`)
}

function readSiftToken() {
  const siftHome = process.env.SIFT_HOME || path.join(os.homedir(), '.sift')
  const tokenPath = path.join(siftHome, 'token')
  return fs.existsSync(tokenPath) ? fs.readFileSync(tokenPath, 'utf-8').trim() : ''
}

function stopChildAgent() {
  if (!agentProc || agentProc.killed) return
  try {
    if (process.platform === 'win32') {
      execFileSync('taskkill', ['/pid', String(agentProc.pid), '/T', '/F'], { stdio: 'ignore' })
    } else {
      agentProc.kill()
    }
  } catch {
    // Process already exited
  }
  agentProc = null
}

ipcMain.handle('sift:pick-folder', async () => {
  if (!mainWin) return ''
  const result = await dialog.showOpenDialog(mainWin, { properties: ['openDirectory'] })
  return result.canceled || !result.filePaths.length ? '' : result.filePaths[0]
})

app.whenReady().then(async () => {
  try {
    session.defaultSession.setPermissionRequestHandler((webContents, permission, callback) => {
      const origin = webContents.getURL()
      const allowed = permission === 'media' && /^http:\/\/(127\.0\.0\.1|localhost):(5173|5174)\b/.test(origin)
      callback(allowed)
    })

    const distDir = getWebDistDir()
    if (!fs.existsSync(path.join(distDir, 'index.html'))) {
      throw new Error(`Missing built frontend at ${distDir}. Run 'npm run build' in web/ first.`)
    }

    const ui = await startStaticUiServer(distDir)
    uiServer = ui.server

    const { port: agentPort, alreadyRunning } = await pickAgentPort()
    if (!alreadyRunning) {
      agentProc = startAgentProcess(agentPort)
      await waitForAgent(agentPort)
    }

    const token = readSiftToken()
    mainWin = new BrowserWindow({
      width: 1240,
      height: 820,
      minWidth: 960,
      minHeight: 640,
      title: 'Sift',
      icon: path.join(__dirname, 'icon.png'),
      autoHideMenuBar: true,
      webPreferences: {
        preload: path.join(__dirname, 'preload.js'),
        contextIsolation: true,
        nodeIntegration: false,
      },
    })

    mainWin.webContents.on('did-finish-load', () => {
      if (!token) return
      mainWin.webContents.executeJavaScript(
        `if (sessionStorage.getItem('sift_token') !== ${JSON.stringify(token)} || ` +
          `sessionStorage.getItem('sift_port') !== ${JSON.stringify(String(agentPort))}) {` +
          `sessionStorage.setItem('sift_token', ${JSON.stringify(token)});` +
          `sessionStorage.setItem('sift_port', ${JSON.stringify(String(agentPort))});` +
          `location.reload(); }`
      )
    })

    await mainWin.loadURL(`http://127.0.0.1:${ui.port}`)
  } catch (err) {
    dialog.showErrorBox('Sift Startup Error', err.message || String(err))
    stopChildAgent()
    app.quit()
  }
})

app.on('before-quit', () => {
  stopChildAgent()
  if (uiServer) uiServer.close()
})

app.on('window-all-closed', () => {
  stopChildAgent()
  if (uiServer) uiServer.close()
  app.quit()
})
