const { app, BrowserWindow, dialog, ipcMain, globalShortcut, Tray, Menu, nativeImage, shell, clipboard, session, crashReporter } = require('electron')
const fs = require('node:fs')
const path = require('node:path')
const { spawn } = require('node:child_process')
const { randomBytes, randomUUID, createHash } = require('node:crypto')
const { fileURLToPath } = require('node:url')
const { recallxDataDirectory } = require('./app-data.cjs')
const { canOpenIndexedFile } = require('./file-policy.cjs')
const { DEFAULT_QUICK_RECALL_SHORTCUT, isValidShortcut, registerQuickRecallShortcut } = require('./shortcut-policy.cjs')

if (process.argv.includes('--smoke-test') && process.env.RECALLX_SMOKE_PROFILE) {
  app.setPath('userData', path.resolve(process.env.RECALLX_SMOKE_PROFILE))
}

const requestedApiPort = Number(process.env.RECALLX_API_PORT)
let apiPort = Number.isInteger(requestedApiPort) && requestedApiPort >= 1024 && requestedApiPort <= 65535 ? requestedApiPort : 8765
let apiUrl = `http://127.0.0.1:${apiPort}`
const dataDirectory = recallxDataDirectory()
const logsDirectory = path.join(dataDirectory, 'logs')
const crashDirectory = path.join(dataDirectory, 'crashes')
const mainLogPath = path.join(logsDirectory, 'main.log')
const apiLogPath = path.join(logsDirectory, 'api.log')
const apiTokenPath = path.join(dataDirectory, 'local-api.token')
const preferencesPath = path.join(dataDirectory, 'preferences.json')
let apiToken = ''
let apiProcess = null
let mainWindow = null
let quickSearchWindow = null
let tray = null
let isQuitting = false
let quickSearchShortcut = DEFAULT_QUICK_RECALL_SHORTCUT
const selectedFolders = new Map()
const activeAnswerRequests = new Map()

function appendDiagnostic(filePath, message) {
  try {
    fs.mkdirSync(logsDirectory, { recursive: true })
    if (fs.existsSync(filePath) && fs.statSync(filePath).size > 2 * 1024 * 1024) {
      const previousPath = `${filePath}.1`
      try { fs.rmSync(previousPath, { force: true }) } catch {}
      try { fs.renameSync(filePath, previousPath) } catch {}
    }
    fs.appendFileSync(filePath, `${new Date().toISOString()} ${message}\n`, { encoding: 'utf8', mode: 0o600 })
  } catch {}
}

function logStartup(level, message) {
  appendDiagnostic(mainLogPath, `[${level}] ${String(message).replace(/[\r\n]+/g, ' ').slice(0, 1200)}`)
}

if (app.isPackaged || process.argv.includes('--smoke-test')) {
  try {
    fs.mkdirSync(crashDirectory, { recursive: true })
    app.setPath('crashDumps', crashDirectory)
    crashReporter.start({ uploadToServer: false, productName: 'RecallX' })
    logStartup('info', 'Local crash reporting enabled; uploads disabled.')
  } catch (error) {
    logStartup('warn', `Could not initialize local crash reporting: ${error instanceof Error ? error.message : 'unknown error'}`)
  }
}

process.on('uncaughtExceptionMonitor', error => logStartup('fatal', `Uncaught main-process exception: ${error.stack || error.message}`))

function apiHeaders(extra = {}) {
  if (!apiToken) {
    try { apiToken = fs.readFileSync(apiTokenPath, 'utf8').trim() } catch {}
  }
  if (!apiToken) throw new Error('RecallX could not read its local service token. Restart the app to reconnect securely.')
  return { ...extra, Authorization: `Bearer ${apiToken}` }
}

function writeSmokeLog(message) {
  logStartup('smoke', message)
  if (!process.argv.includes('--smoke-test') || !process.env.RECALLX_SMOKE_LOG) return
  try { fs.appendFileSync(process.env.RECALLX_SMOKE_LOG, `${message}\n`, 'utf8') } catch {}
}

writeSmokeLog('MAIN LOADED')

function removeApiToken(token) {
  try {
    if (fs.readFileSync(apiTokenPath, 'utf8') === token) fs.unlinkSync(apiTokenPath)
  } catch {}
}

function readPreferences() {
  try {
    const value = JSON.parse(fs.readFileSync(preferencesPath, 'utf8'))
    return {
      quickSearchShortcut: typeof value.quickSearchShortcut === 'string' ? value.quickSearchShortcut : 'CommandOrControl+Shift+Space',
      launchAtLogin: Boolean(value.launchAtLogin),
    }
  } catch { return { quickSearchShortcut: DEFAULT_QUICK_RECALL_SHORTCUT, launchAtLogin: false } }
}

function writePreferences(value) {
  fs.mkdirSync(dataDirectory, { recursive: true })
  const temporaryPath = `${preferencesPath}.tmp`
  fs.writeFileSync(temporaryPath, JSON.stringify(value, null, 2), { encoding: 'utf8', mode: 0o600 })
  fs.renameSync(temporaryPath, preferencesPath)
}

async function startBundledApi() {
  const token = randomBytes(32).toString('hex')
  fs.mkdirSync(path.dirname(apiTokenPath), { recursive: true })
  fs.writeFileSync(apiTokenPath, token, { encoding: 'utf8', mode: 0o600 })
  apiToken = token
  const executableName = process.platform === 'win32' ? 'recallx-api.exe' : 'recallx-api'
  const executable = path.join(process.resourcesPath, 'recallx-api', executableName)
  if (!fs.existsSync(executable)) {
    removeApiToken(token)
    logStartup('error', 'Bundled local API executable was not found in packaged resources.')
    throw new Error('The bundled RecallX local service is missing. Reinstall the app and try again.')
  }
  appendDiagnostic(apiLogPath, `[${new Date().toISOString()}] Starting bundled API on 127.0.0.1:${apiPort}`)
  let processError = null
  let lastReadinessFailure = 'no health response received'
  apiProcess = spawn(executable, [], {
    cwd: path.dirname(executable),
    env: { ...process.env, RECALLX_API_PORT: String(apiPort), RECALLX_API_TOKEN: token, RECALLX_DATA_DIR: dataDirectory },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  })
  apiProcess.stdout.on('data', chunk => appendDiagnostic(apiLogPath, chunk.toString('utf8').trimEnd()))
  apiProcess.stderr.on('data', chunk => appendDiagnostic(apiLogPath, chunk.toString('utf8').trimEnd()))
  apiProcess.once('error', error => { processError = error; logStartup('error', `Bundled API process error: ${error.message}`) })
  apiProcess.once('exit', (code, signal) => {
    appendDiagnostic(apiLogPath, `[${new Date().toISOString()}] Bundled API exited code=${code} signal=${signal || 'none'}`)
    removeApiToken(token)
  })

  for (let attempt = 0; attempt < 80; attempt += 1) {
    if (processError) throw new Error(`RecallX could not start its local service: ${processError.message}`)
    if (apiProcess.exitCode !== null) throw new Error('RecallX’s local service stopped before it was ready. Restart the app and try again.')
    try {
      const response = await fetch(`${apiUrl}/api/health`, { headers: apiHeaders() })
      if (response.ok) return
      lastReadinessFailure = `health endpoint returned HTTP ${response.status}`
    } catch (error) {
      lastReadinessFailure = error instanceof Error ? `${error.name}: ${error.message}` : 'connection attempt failed'
    }
    await new Promise(resolve => setTimeout(resolve, 250))
  }
  apiProcess.kill()
  removeApiToken(token)
  logStartup('error', `Bundled API readiness timed out at 127.0.0.1:${apiPort}: ${lastReadinessFailure}`)
  throw new Error(`RecallX’s local service did not start in time (${lastReadinessFailure}). Restart the app and try again.`)
}

function assertTrustedSender(event) {
  const senderUrl = event.senderFrame?.url || ''
  let trusted = false
  try {
    const parsed = new URL(senderUrl)
    trusted = process.argv.includes('--dev-server')
      ? parsed.origin === 'http://127.0.0.1:5173'
      : parsed.protocol === 'file:' && path.resolve(fileURLToPath(parsed)) === path.resolve(__dirname, '..', 'dist', 'index.html')
  } catch {}
  if (!trusted) throw new Error('RecallX refused a request from an untrusted page.')
}

function allowTrustedExternal(url) {
  try {
    const parsed = new URL(url)
    if (parsed.protocol === 'https:' && parsed.hostname === 'ollama.com') void shell.openExternal(parsed.href)
  } catch {}
  return { action: 'deny' }
}

function installContentSecurityPolicy() {
  const devConnectSources = process.argv.includes('--dev-server') ? ' http://127.0.0.1:5173 ws://127.0.0.1:5173' : ''
  session.defaultSession.setPermissionRequestHandler((_webContents, _permission, callback) => callback(false))
  session.defaultSession.setPermissionCheckHandler(() => false)
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    callback({ responseHeaders: {
      ...details.responseHeaders,
      'Content-Security-Policy': [`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self' http://127.0.0.1:${apiPort}${devConnectSources}; object-src 'none'; base-uri 'self'; frame-ancestors 'none'`],
      'X-Content-Type-Options': ['nosniff'],
      'Referrer-Policy': ['no-referrer'],
    } })
  })
}

function chooseLoopbackPort() {
  return new Promise((resolve, reject) => {
    const server = require('node:net').createServer()
    server.once('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      if (!address || typeof address === 'string') {
        server.close()
        reject(new Error('Windows did not return an available loopback port for RecallX.'))
        return
      }
      server.close(error => error ? reject(error) : resolve(address.port))
    })
  })
}

async function callLocalApi(route, init) {
  let response
  try {
    response = await fetch(`${apiUrl}${route}`, { ...init, headers: apiHeaders(init?.headers) })
  } catch {
    throw new Error('RecallX’s local service is unavailable. Start the API and try again.')
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'The local service could not complete that request.')
  return data
}

function appendSearchFilters(params, filters = {}) {
  if (!filters || typeof filters !== 'object') return
  if (typeof filters.folderId === 'string' && /^[\da-f]{32}$/i.test(filters.folderId)) params.set('folder_id', filters.folderId)
  if (['Document', 'Code', 'Spreadsheet', 'Image', 'Archive', 'Presentation'].includes(filters.category)) params.set('category', filters.category)
  if (['relevance', 'recent', 'name'].includes(filters.sort)) params.set('sort', filters.sort)
  if (/^\d{4}-\d{2}-\d{2}$/.test(filters.modifiedAfter || '')) params.set('modified_after', filters.modifiedAfter)
  if (/^\d{4}-\d{2}-\d{2}$/.test(filters.modifiedBefore || '')) params.set('modified_before', filters.modifiedBefore)
  for (const key of ['minSizeBytes', 'maxSizeBytes']) {
    if (Number.isSafeInteger(filters[key]) && filters[key] >= 0) params.set(key === 'minSizeBytes' ? 'min_size' : 'max_size', String(filters[key]))
  }
  if (typeof filters.extension === 'string' && /^[a-z0-9]{1,12}$/i.test(filters.extension.replace(/^\./, ''))) params.set('extension', filters.extension.replace(/^\./, ''))
  if (['red', 'orange', 'yellow', 'green', 'teal', 'blue', 'purple', 'pink', 'black', 'white', 'gray'].includes(filters.dominantColor)) params.set('dominant_color', filters.dominantColor)
  if (Array.isArray(filters.fileIds) && filters.fileIds.length <= 100) {
    for (const fileId of filters.fileIds) if (Number.isInteger(fileId) && fileId > 0) params.append('file_ids', String(fileId))
  }
}

ipcMain.handle('recallx:check-api', async event => {
  assertTrustedSender(event)
  try { await callLocalApi('/api/health'); return true } catch { return false }
})

ipcMain.handle('recallx:app-version', event => {
  assertTrustedSender(event)
  return app.getVersion()
})

ipcMain.handle('recallx:list-folders', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/folders')
})

ipcMain.handle('recallx:privacy-report', async (event, offset = 0) => {
  assertTrustedSender(event)
  const safeOffset = Number.isInteger(offset) ? Math.max(0, Math.min(offset, 10000000)) : 0
  return callLocalApi(`/api/privacy/report?limit=100&offset=${safeOffset}`)
})

ipcMain.handle('recallx:privacy-activity', async (event, settings) => {
  assertTrustedSender(event)
  const body = { enabled: Boolean(settings?.enabled), retention_days: [7, 30, 90, 365, 3650].includes(settings?.retentionDays) ? settings.retentionDays : 90 }
  return callLocalApi('/api/privacy/activity', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
})

ipcMain.handle('recallx:privacy-runtime', async (event, settings) => {
  assertTrustedSender(event)
  const body = { offline_mode: Boolean(settings?.offlineMode), processing_mode: settings?.processingMode === 'quiet' ? 'quiet' : 'balanced' }
  return callLocalApi('/api/privacy/runtime', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
})

ipcMain.handle('recallx:export-diagnostics', async event => {
  assertTrustedSender(event)
  const result = await dialog.showSaveDialog(mainWindow, { title: 'Export privacy-safe diagnostics', defaultPath: path.join(app.getPath('documents'), `RecallX-diagnostics-${new Date().toISOString().slice(0, 10)}.json`), filters: [{ name: 'JSON diagnostics', extensions: ['json'] }] })
  if (result.canceled || !result.filePath) return false
  const report = await callLocalApi('/api/system/diagnostics')
  fs.writeFileSync(result.filePath, `${JSON.stringify(report, null, 2)}\n`, { encoding: 'utf8', mode: 0o600 })
  return true
})

ipcMain.handle('recallx:plugins-list', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/plugins')
})

ipcMain.handle('recallx:plugins-install', async event => {
  assertTrustedSender(event)
  const selected = await dialog.showOpenDialog(mainWindow, { title: 'Choose a RecallX search plugin manifest', properties: ['openFile'], filters: [{ name: 'Plugin manifest', extensions: ['json'] }] })
  if (selected.canceled || !selected.filePaths[0]) return null
  const stat = fs.statSync(selected.filePaths[0])
  if (stat.size > 64 * 1024) throw new Error('Plugin manifest files must be smaller than 64 KB.')
  let manifest
  try { manifest = JSON.parse(fs.readFileSync(selected.filePaths[0], 'utf8')) } catch { throw new Error('The selected plugin manifest is not valid JSON.') }
  const answer = await dialog.showMessageBox(mainWindow, { type: 'question', buttons: ['Install search plugin', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Install a local search plugin?', message: 'This declarative plugin can run the local searches listed in its manifest.', detail: 'RecallX does not run plugin code. Plugins cannot access files directly or connect to the network.' })
  if (answer.response !== 0) return null
  return callLocalApi('/api/plugins', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ manifest }) })
})

ipcMain.handle('recallx:plugins-remove', async (event, pluginId, pluginName) => {
  assertTrustedSender(event)
  if (typeof pluginId !== 'string' || !/^[a-z][a-z0-9]*(?:\.[a-z0-9-]+){1,5}$/.test(pluginId)) throw new Error('Invalid search plugin id.')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove plugin', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove search plugin?', message: `Remove ${String(pluginName || pluginId).slice(0, 80)}?`, detail: 'This removes the plugin definition. It does not change files or your index.' })
  if (answer.response !== 0) return false
  await callLocalApi(`/api/plugins/${encodeURIComponent(pluginId)}`, { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:plugins-run-search', async (event, pluginId, actionId) => {
  assertTrustedSender(event)
  if (typeof pluginId !== 'string' || typeof actionId !== 'string' || pluginId.length > 100 || !/^[a-z][a-z0-9-]{0,31}$/.test(actionId)) throw new Error('Invalid local search action.')
  return callLocalApi(`/api/plugins/${encodeURIComponent(pluginId)}/actions/${encodeURIComponent(actionId)}/run`, { method: 'POST' })
})

ipcMain.handle('recallx:privacy-models', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/privacy/models')
})

ipcMain.handle('recallx:tika-install', async event => {
  assertTrustedSender(event)
  const state = await callLocalApi('/api/privacy/models')
  const component = state.legacy_office
  if (component?.installed) return null
  if (!component?.java?.available) throw new Error(component?.java?.message || 'A Java 17 or newer runtime is required. RecallX does not install Java.')
  const answer = await dialog.showMessageBox(mainWindow, {
    type: 'question', buttons: ['Download Apache Tika', 'Cancel'], defaultId: 1, cancelId: 1,
    title: 'Install optional legacy Office parser?',
    message: `Download the optional Apache Tika ${component.version} package (${(component.archive_size_bytes / (1024 * 1024)).toFixed(1)} MiB)?`,
    detail: `This Apache-2.0 component is stored in RecallX app data. RecallX verifies its pinned SHA-512 before installation. Java 17+ is required and is not bundled. Installing does not enable extraction. When explicitly enabled later, parsing runs with your Windows account's filesystem and network access; use only with trusted files.`,
  })
  if (answer.response !== 0) return null
  return callLocalApi('/api/privacy/legacy-office/install', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ confirmed: true }) })
})

ipcMain.handle('recallx:tika-enable', async (event, enabled) => {
  assertTrustedSender(event)
  if (typeof enabled !== 'boolean') throw new Error('Invalid legacy Office parser setting.')
  if (enabled) {
    const answer = await dialog.showMessageBox(mainWindow, {
      type: 'warning', buttons: ['Enable for trusted files', 'Cancel'], defaultId: 1, cancelId: 1,
      title: 'Enable experimental legacy Office extraction?',
      message: 'Apache Tika is not isolated from your Windows account.',
      detail: 'Java receives the selected .doc, .ppt or .xls file and runs with your account’s filesystem and network permissions. RecallX applies time and memory limits but cannot sandbox this process. Enable only if you accept this risk and will index trusted legacy Office files. Disabling later removes their extracted text from RecallX search but keeps names, metadata and original files.',
    })
    if (answer.response !== 0) return null
  }
  return callLocalApi('/api/privacy/legacy-office', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ enabled, confirmed: enabled }),
  })
})

ipcMain.handle('recallx:tika-job', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid Apache Tika installation job.')
  return callLocalApi(`/api/privacy/legacy-office/install/${jobId}`)
})

ipcMain.handle('recallx:tika-cancel', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid Apache Tika installation job.')
  return callLocalApi(`/api/privacy/legacy-office/install/${jobId}`, { method: 'DELETE' })
})

ipcMain.handle('recallx:tika-remove', async event => {
  assertTrustedSender(event)
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove Tika', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove optional Apache Tika?', message: 'Delete the optional Tika parser package?', detail: 'Legacy .doc, .ppt and .xls content will stop appearing in search. File names and metadata remain indexed; source documents are untouched.' })
  if (answer.response !== 0) return false
  return callLocalApi('/api/privacy/legacy-office', { method: 'DELETE' })
})

ipcMain.handle('recallx:privacy-clear-model', async event => {
  assertTrustedSender(event)
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove model', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove the local meaning model?', message: 'Delete RecallX’s downloaded embedding model and its meaning-search index?', detail: 'The model can be downloaded again when you enable meaning search. Ollama models are managed separately in the Ollama app.' })
  if (answer.response !== 0) return false
  await callLocalApi('/api/privacy/models', { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:visual-index-start', async event => {
  assertTrustedSender(event)
  const state = await callLocalApi('/api/privacy/models')
  if (!state.visual_model.downloaded) {
    const answer = await dialog.showMessageBox(mainWindow, { type: 'question', buttons: ['Download and index', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Enable local image search?', message: 'Download about 606 MB of CLIP image and text models?', detail: 'The models are MIT-licensed, downloaded only after this confirmation, and stored in RecallX app data. Images are processed on this computer; nothing is uploaded.' })
    if (answer.response !== 0) return null
  }
  return callLocalApi('/api/visual/index', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ confirmed: !state.visual_model.downloaded }) })
})

ipcMain.handle('recallx:video-sampling-set', async (event, intervalSeconds) => {
  assertTrustedSender(event)
  if (![5, 10, 15, 20, 30, 60, 120].includes(intervalSeconds)) throw new Error('Choose a supported frame sampling interval.')
  return callLocalApi('/api/visual/video-settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ interval_seconds: intervalSeconds }) })
})

ipcMain.handle('recallx:visual-index-job', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid visual search job.')
  return callLocalApi(`/api/visual/index/${jobId}`)
})

ipcMain.handle('recallx:visual-index-cancel', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid visual search job.')
  return callLocalApi(`/api/visual/index/${jobId}`, { method: 'DELETE' })
})

ipcMain.handle('recallx:visual-model-remove', async event => {
  assertTrustedSender(event)
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove local models', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove local image search models?', message: 'Delete the CLIP model files and visual embeddings?', detail: 'This frees their local storage. Existing indexed files remain unchanged and image search can be enabled again later.' })
  if (answer.response !== 0) return false
  await callLocalApi('/api/privacy/visual-model', { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:transcription-index-start', async event => {
  assertTrustedSender(event)
  const state = await callLocalApi('/api/privacy/models')
  if (!state.transcription_model.runtime_available) throw new Error('Local transcription is not included in this RecallX build. Install the optional transcription component, then restart the app.')
  if (!state.transcription_model.downloaded) {
    const answer = await dialog.showMessageBox(mainWindow, { type: 'question', buttons: ['Download and transcribe', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Enable local audio transcription?', message: 'Download about 78 MB of multilingual Whisper weights?', detail: 'Audio and video stay on this computer. Model files are stored in RecallX app data and are never uploaded. Transcripts become searchable and can be removed from Privacy Center.' })
    if (answer.response !== 0) return null
  }
  return callLocalApi('/api/transcription/index', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ confirmed: !state.transcription_model.downloaded }) })
})

ipcMain.handle('recallx:transcription-index-job', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid transcription job.')
  return callLocalApi(`/api/transcription/index/${jobId}`)
})

ipcMain.handle('recallx:transcription-index-cancel', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid transcription job.')
  return callLocalApi(`/api/transcription/index/${jobId}`, { method: 'DELETE' })
})

ipcMain.handle('recallx:transcription-model-remove', async event => {
  assertTrustedSender(event)
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove transcription data', 'Cancel'], defaultId: 1, cancelId: 0, title: 'Remove local transcription?', message: 'Delete the model and all stored transcript text?', detail: 'This also removes transcript text from file search, restoring the text extracted before transcription.' })
  if (answer.response !== 0) return false
  await callLocalApi('/api/privacy/transcription-model', { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:privacy-ollama-pull', async event => {
  assertTrustedSender(event)
  const status = await callLocalApi('/api/answers/status')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'question', buttons: ['Download local model', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Download Ollama model?', message: `Download ${status.model_name} through Ollama?`, detail: 'The model is stored by Ollama on this computer. The download uses your internet connection and may require several gigabytes of disk space. RecallX will not install Ollama.' })
  if (answer.response !== 0) return false
  return callLocalApi('/api/privacy/ollama/pull', { method: 'POST' })
})

ipcMain.handle('recallx:privacy-ollama-select-model', async (event, modelName) => {
  assertTrustedSender(event)
  if (typeof modelName !== 'string' || modelName.length > 100) throw new Error('Choose a valid installed model.')
  return callLocalApi('/api/privacy/ollama/model', { method: 'PUT', headers: apiHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ model_name: modelName }) })
})

ipcMain.handle('recallx:privacy-ollama-pull-status', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid Ollama download job.')
  return callLocalApi(`/api/privacy/ollama/pull/${jobId}`)
})

ipcMain.handle('recallx:privacy-ollama-remove', async (event, modelName) => {
  assertTrustedSender(event)
  if (typeof modelName !== 'string' || !/^[A-Za-z0-9._:-]{1,100}$/.test(modelName)) throw new Error('Invalid Ollama model name.')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove model', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove Ollama model?', message: `Remove ${modelName} from Ollama?`, detail: 'This model can be downloaded again later. Other Ollama models stay installed.' })
  if (answer.response !== 0) return false
  await callLocalApi(`/api/privacy/ollama/models/${encodeURIComponent(modelName)}`, { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:privacy-delete-folder', async (event, folderId, folderName) => {
  assertTrustedSender(event)
  if (typeof folderId !== 'string' || !/^[\da-f]{32}$/i.test(folderId)) throw new Error('Invalid indexed folder.')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove indexed data', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove this folder from RecallX?', message: 'Delete this folder and its indexed file data from RecallX?', detail: `${String(folderName || 'Selected folder').slice(0, 120)}\nOriginal files on disk will stay untouched.` })
  if (answer.response !== 0) return false
  await callLocalApi(`/api/privacy/folders/${folderId}`, { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:privacy-delete-file', async (event, fileId, fileName) => {
  assertTrustedSender(event)
  if (!Number.isInteger(fileId) || fileId < 1) throw new Error('Invalid indexed file.')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove indexed data', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Forget this file?', message: 'Delete this file’s indexed text, OCR, tags, and search data from RecallX?', detail: `${String(fileName || 'Selected file').slice(0, 160)}\nThe original file will stay where it is.` })
  if (answer.response !== 0) return false
  await callLocalApi(`/api/files/${fileId}`, { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:privacy-clear-history', async event => {
  assertTrustedSender(event)
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Clear history', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Clear local activity?', message: 'Clear saved searches and observed file activity?', detail: 'This does not delete indexed files or originals.' })
  if (answer.response !== 0) return false
  await callLocalApi('/api/privacy/history', { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:privacy-reset', async event => {
  assertTrustedSender(event)
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Cancel', 'Reset RecallX data'], defaultId: 0, cancelId: 0, title: 'Reset all RecallX data?', message: 'Delete the complete local index, saved collections, notes, and activity history?', detail: 'Original files will not be changed. You will need to add and scan folders again.' })
  if (answer.response !== 1) return false
  await callLocalApi('/api/privacy/reset', { method: 'POST' })
  return true
})

ipcMain.handle('recallx:privacy-backup', async event => {
  assertTrustedSender(event)
  const result = await dialog.showSaveDialog(mainWindow, { title: 'Back up your RecallX library', defaultPath: path.join(app.getPath('documents'), `RecallX-backup-${new Date().toISOString().slice(0, 10)}.sqlite3`), filters: [{ name: 'RecallX database backup', extensions: ['sqlite3', 'db'] }] })
  if (result.canceled || !result.filePath) return false
  await callLocalApi('/api/privacy/backup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: result.filePath }) })
  return true
})

ipcMain.handle('recallx:privacy-restore', async event => {
  assertTrustedSender(event)
  const selected = await dialog.showOpenDialog(mainWindow, { title: 'Choose a RecallX backup', properties: ['openFile'], filters: [{ name: 'RecallX database backup', extensions: ['sqlite3', 'db'] }] })
  if (selected.canceled || !selected.filePaths[0]) return false
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Cancel', 'Restore backup'], defaultId: 0, cancelId: 0, title: 'Replace this RecallX library?', message: 'Restore the selected backup and replace the current local RecallX index?', detail: 'The current RecallX database will be overwritten. Original files on disk are not changed.' })
  if (answer.response !== 1) return false
  await callLocalApi('/api/privacy/restore', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: selected.filePaths[0] }) })
  return true
})

ipcMain.handle('recallx:indexing-status', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/indexing/status')
})

ipcMain.handle('recallx:get-preferences', async event => {
  assertTrustedSender(event)
  const preferences = readPreferences()
  return { ...preferences, launchAtLogin: app.getLoginItemSettings().openAtLogin }
})

ipcMain.handle('recallx:save-preferences', async (event, input) => {
  assertTrustedSender(event)
  const previous = readPreferences()
  const shortcut = typeof input?.quickSearchShortcut === 'string' ? input.quickSearchShortcut.trim() : previous.quickSearchShortcut
  if (!isValidShortcut(shortcut)) throw new Error('Use a shortcut with one to three different modifiers, such as Control+Shift+Space.')
  const launchAtLogin = Boolean(input?.launchAtLogin)
  const registration = registerQuickRecallShortcut(globalShortcut, shortcut, showQuickSearch, quickSearchShortcut)
  if (!registration.registered) throw new Error('That keyboard shortcut is already in use by another app. Your current shortcut is still active.')
  quickSearchShortcut = registration.shortcut
  app.setLoginItemSettings({ openAtLogin: launchAtLogin, openAsHidden: true })
  writePreferences({ quickSearchShortcut: shortcut, launchAtLogin })
  if (tray) { tray.destroy(); createTray() }
  return { quickSearchShortcut: shortcut, launchAtLogin }
})

ipcMain.handle('recallx:get-timeline', async (event, filters = {}) => {
  assertTrustedSender(event)
  const params = new URLSearchParams()
  if (['week', 'month', 'all'].includes(filters.period)) params.set('period', filters.period)
  if (typeof filters.folderId === 'string' && /^[\da-f]{32}$/i.test(filters.folderId)) params.set('folder_id', filters.folderId)
  if (['Document', 'Code', 'Spreadsheet', 'Image', 'Archive', 'Presentation'].includes(filters.category)) params.set('category', filters.category)
  if (Number.isInteger(filters.offset) && filters.offset >= 0) params.set('offset', String(filters.offset))
  return callLocalApi(`/api/timeline?${params.toString()}`)
})

ipcMain.handle('recallx:discover', async (event, section) => {
  assertTrustedSender(event)
  const routes = { screenshots: 'screenshots', graph: 'graph', projects: 'projects', activity: 'activity', versions: 'versions', declutter: 'declutter', rediscovery: 'rediscovery', favorites: 'favorites' }
  if (typeof section !== 'string' || !Object.hasOwn(routes, section)) throw new Error('Choose a valid discovery view.')
  return callLocalApi(`/api/discover/${routes[section]}`)
})

ipcMain.handle('recallx:projects-curated-list', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/projects/curated')
})

ipcMain.handle('recallx:projects-curated-save', async (event, projects) => {
  assertTrustedSender(event)
  if (!Array.isArray(projects) || projects.length > 200) throw new Error('Choose up to 200 saved workspaces.')
  return callLocalApi('/api/projects/curated', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ projects }) })
})

ipcMain.handle('recallx:import-select', async (event, kind) => {
  assertTrustedSender(event)
  if (!['bookmarks', 'email'].includes(kind)) throw new Error('Choose bookmarks or email imports.')
  const filters = kind === 'bookmarks'
    ? [{ name: 'Browser bookmark export', extensions: ['html', 'htm'] }]
    : [{ name: 'Email messages and mailboxes', extensions: ['eml', 'mbox'] }]
  const selected = await dialog.showOpenDialog(mainWindow, { title: kind === 'bookmarks' ? 'Choose a bookmark export' : 'Choose an email source', properties: ['openFile'], filters })
  return selected.canceled ? null : selected.filePaths[0]
})

ipcMain.handle('recallx:import-preview', async (event, source) => {
  assertTrustedSender(event)
  if (!source || !['bookmarks', 'email'].includes(source.kind) || typeof source.path !== 'string' || source.path.length > 4096) throw new Error('Choose a valid import source.')
  return callLocalApi('/api/imports/preview', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(source) })
})

ipcMain.handle('recallx:import-confirm', async (event, previewId) => {
  assertTrustedSender(event)
  if (typeof previewId !== 'string' || !/^[\da-f]{32}$/i.test(previewId)) throw new Error('The import preview has expired.')
  return callLocalApi('/api/imports/confirm', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ preview_id: previewId }) })
})

ipcMain.handle('recallx:imports-list', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/imports')
})

ipcMain.handle('recallx:import-remove', async (event, importId, sourceName) => {
  assertTrustedSender(event)
  if (typeof importId !== 'string' || !/^[\da-f]{32}$/i.test(importId)) throw new Error('Invalid managed import id.')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Remove import', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Remove imported collection?', message: `Remove ${String(sourceName || 'this import').slice(0, 120)} from RecallX?`, detail: 'This deletes only RecallX’s generated copy and index entries. The original source stays untouched.' })
  if (answer.response !== 0) return false
  await callLocalApi(`/api/imports/${encodeURIComponent(importId)}`, { method: 'DELETE' })
  return true
})

ipcMain.handle('recallx:list-collections', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/collections')
})

ipcMain.handle('recallx:create-collection', async (event, collection) => {
  assertTrustedSender(event)
  if (!collection || typeof collection.name !== 'string' || typeof collection.query !== 'string') throw new Error('A collection name and search phrase are required.')
  const body = {
    name: collection.name.trim().slice(0, 60),
    query: collection.query.trim().slice(0, 300),
    sort: ['relevance', 'recent', 'name'].includes(collection.sort) ? collection.sort : 'relevance',
  }
  const savedFilters = {}
  if (collection.filters && typeof collection.filters === 'object') {
    if (/^\d{4}-\d{2}-\d{2}$/.test(collection.filters.modifiedAfter || '')) savedFilters.modifiedAfter = collection.filters.modifiedAfter
    if (/^\d{4}-\d{2}-\d{2}$/.test(collection.filters.modifiedBefore || '')) savedFilters.modifiedBefore = collection.filters.modifiedBefore
    for (const key of ['minSizeBytes', 'maxSizeBytes']) if (Number.isSafeInteger(collection.filters[key]) && collection.filters[key] >= 0) savedFilters[key] = collection.filters[key]
    if (typeof collection.filters.extension === 'string' && /^[a-z0-9]{1,12}$/i.test(collection.filters.extension.replace(/^\./, ''))) savedFilters.extension = collection.filters.extension.replace(/^\./, '')
  }
  body.filters = savedFilters
  if (typeof collection.folderId === 'string' && /^[\da-f]{32}$/i.test(collection.folderId)) body.folder_id = collection.folderId
  if (['Document', 'Code', 'Spreadsheet', 'Image', 'Archive', 'Presentation'].includes(collection.category)) body.category = collection.category
  return callLocalApi('/api/collections', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
})

ipcMain.handle('recallx:delete-collection', async (event, collectionId) => {
  assertTrustedSender(event)
  if (typeof collectionId !== 'string' || !/^[\da-f]{32}$/i.test(collectionId)) throw new Error('Invalid collection.')
  return callLocalApi(`/api/collections/${collectionId}`, { method: 'DELETE' })
})

ipcMain.handle('recallx:search-files', async (event, query, filters = {}) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || query.length > 300) throw new Error('Search must be 300 characters or fewer.')
  const params = new URLSearchParams({ q: query })
  appendSearchFilters(params, filters)
  return callLocalApi(`/api/search?${params.toString()}`)
})

ipcMain.handle('recallx:search-feedback', async (event, query, fileId, rating) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || !query.trim() || query.length > 300 || !Number.isInteger(fileId) || fileId < 1 || ![-1, 1].includes(rating)) throw new Error('Invalid search feedback.')
  return callLocalApi('/api/search/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query: query.trim(), file_id: fileId, rating }) })
})

ipcMain.handle('recallx:search-suggestions', async (event, query) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || query.length > 300) throw new Error('Search must be 300 characters or fewer.')
  return callLocalApi(`/api/search/suggestions?q=${encodeURIComponent(query)}`)
})

ipcMain.handle('recallx:search-history', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/search/history')
})

ipcMain.handle('recallx:record-search-history', async (event, query) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || query.length > 300) throw new Error('Search must be 300 characters or fewer.')
  return callLocalApi('/api/search/history', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query }) })
})

ipcMain.handle('recallx:delete-search-history', async (event, historyId) => {
  assertTrustedSender(event)
  if (!Number.isInteger(historyId) || historyId < 1) throw new Error('Invalid search history item.')
  return callLocalApi(`/api/search/history/${historyId}`, { method: 'DELETE' })
})

ipcMain.handle('recallx:clear-search-history', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/search/history', { method: 'DELETE' })
})

async function indexedFileLocation(event, fileId) {
  assertTrustedSender(event)
  if (!Number.isInteger(fileId) || fileId < 1) throw new Error('Invalid file action.')
  return callLocalApi(`/api/files/${fileId}/location`)
}

function hashLocalFile(filePath) {
  return new Promise((resolve, reject) => {
    const hash = createHash('sha256')
    const input = fs.createReadStream(filePath)
    input.on('data', chunk => hash.update(chunk))
    input.on('error', reject)
    input.on('end', () => resolve(hash.digest('hex')))
  })
}

ipcMain.handle('recallx:open-file', async (event, fileId) => {
  const { path: filePath, extension } = await indexedFileLocation(event, fileId)
  if (!canOpenIndexedFile(extension)) throw new Error('RecallX blocks opening executable or unsupported file types. Reveal the file in its folder if you need to inspect it.')
  const error = await shell.openPath(filePath)
  if (error) throw new Error(error)
  quickSearchWindow?.hide()
  return true
})

ipcMain.handle('recallx:reveal-file', async (event, fileId) => {
  const { path: filePath } = await indexedFileLocation(event, fileId)
  shell.showItemInFolder(filePath)
  quickSearchWindow?.hide()
  return true
})

ipcMain.handle('recallx:copy-file-path', async (event, fileId) => {
  const { path: filePath } = await indexedFileLocation(event, fileId)
  clipboard.writeText(filePath)
  return true
})

ipcMain.handle('recallx:copy-file-text', async (event, fileId) => {
  assertTrustedSender(event)
  if (!Number.isInteger(fileId) || fileId < 1) throw new Error('Invalid file action.')
  const { text } = await callLocalApi(`/api/files/${fileId}/text`)
  clipboard.writeText(typeof text === 'string' ? text : '')
  return true
})

ipcMain.handle('recallx:file-thumbnail', async (event, fileId) => {
  const { path: filePath } = await indexedFileLocation(event, fileId)
  const thumbnail = await nativeImage.createThumbnailFromPath(filePath, { width: 360, height: 240 })
  return thumbnail.isEmpty() ? null : thumbnail.toDataURL()
})

ipcMain.handle('recallx:file-annotation', async (event, fileId, annotation) => {
  assertTrustedSender(event)
  if (!Number.isInteger(fileId) || fileId < 1 || !annotation || typeof annotation !== 'object') throw new Error('Invalid file annotation.')
  const body = { pinned: Boolean(annotation.pinned), tags: Array.isArray(annotation.tags) ? annotation.tags.filter(tag => typeof tag === 'string').slice(0, 12).map(tag => tag.slice(0, 24)) : [], note: typeof annotation.note === 'string' ? annotation.note.slice(0, 1000) : '' }
  return callLocalApi(`/api/files/${fileId}/annotation`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
})

ipcMain.handle('recallx:move-to-trash', async (event, fileId) => {
  const identity = await indexedFileLocation(event, fileId)
  const { path: filePath } = identity
  if (!identity.content_hash || !/^[a-f\d]{64}$/i.test(identity.content_hash)) throw new Error('RecallX cannot verify this file against its indexed content. Rescan the folder before cleanup.')
  const sensitivePath = /(?:^|[\\/])(?:\.ssh|\.aws|\.gnupg|credentials?|private[_ -]?keys?|recovery|wallet|passwords?|secrets?)(?:[\\/]|$)|(?:password|private[_ -]?key|recovery[_ -]?phrase|tax[_ -]?(?:return|document)|bank[_ -]?statement)/i
  if (sensitivePath.test(filePath)) throw new Error('RecallX protects this file because its name or folder may contain sensitive data.')
  let before
  try { before = fs.statSync(filePath) } catch { throw new Error('This file is no longer accessible. Refresh the library before trying again.') }
  if (!before.isFile()) throw new Error('Only regular files can be moved to the Recycle Bin.')
  if (before.size !== Number(identity.size_bytes) || await hashLocalFile(filePath) !== identity.content_hash) throw new Error('This file changed since RecallX indexed it. Rescan the folder and review it again.')
  const answer = await dialog.showMessageBox(mainWindow, { type: 'warning', buttons: ['Move to Recycle Bin', 'Cancel'], defaultId: 1, cancelId: 1, title: 'Move file to Recycle Bin?', message: 'Move this file to the Windows Recycle Bin?', detail: filePath })
  if (answer.response !== 0) return false
  const latest = await indexedFileLocation(event, fileId)
  if (path.resolve(latest.path) !== path.resolve(filePath) || latest.content_hash !== identity.content_hash || Number(latest.size_bytes) !== Number(identity.size_bytes)) throw new Error('This file’s indexed identity changed after review. Refresh the library and review it again.')
  let current
  try { current = fs.statSync(filePath) } catch { throw new Error('This file became unavailable before it could be recycled.') }
  if (!current.isFile() || current.size !== before.size || current.mtimeMs !== before.mtimeMs) throw new Error('This file changed after the review. Refresh the library and review it again.')
  const sizeBytes = current.size
  if (await hashLocalFile(filePath) !== latest.content_hash) throw new Error('This file changed after the review. Refresh the library and review it again.')
  await shell.trashItem(filePath)
  let cleanupWarning
  try { await callLocalApi(`/api/files/${fileId}`, { method: 'DELETE' }) }
  catch (error) { cleanupWarning = 'The file was moved to the Recycle Bin, but RecallX could not remove its index row. Refresh the library before taking another cleanup action.'; logStartup('warn', `Recycle Bin succeeded but file index cleanup failed: ${error instanceof Error ? error.message : 'unknown error'}`) }
  return { name: path.basename(filePath), original_path: filePath, size_bytes: sizeBytes, trashed_at: new Date().toISOString(), cleanup_warning: cleanupWarning }
})

ipcMain.handle('recallx:open-recycle-bin', async event => {
  assertTrustedSender(event)
  if (process.platform !== 'win32') return false
  const child = spawn('explorer.exe', ['shell:RecycleBinFolder'], { detached: true, stdio: 'ignore', windowsHide: true })
  child.unref()
  return true
})

ipcMain.handle('recallx:semantic-search', async (event, query, filters = {}) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || query.length > 300) throw new Error('Search must be 300 characters or fewer.')
  const params = new URLSearchParams({ q: query })
  appendSearchFilters(params, filters)
  return callLocalApi(`/api/semantic/search?${params.toString()}`)
})

ipcMain.handle('recallx:hybrid-search', async (event, query, filters = {}) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || query.length > 300) throw new Error('Search must be 300 characters or fewer.')
  const params = new URLSearchParams({ q: query })
  appendSearchFilters(params, filters)
  return callLocalApi(`/api/hybrid/search?${params.toString()}`)
})

ipcMain.handle('recallx:answer-status', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/answers/status')
})

ipcMain.handle('recallx:answer-question', async (event, query, filters = {}, history = []) => {
  assertTrustedSender(event)
  if (typeof query !== 'string' || query.trim().length < 1 || query.length > 300) throw new Error('Ask a question up to 300 characters long.')
  const body = { query: query.trim() }
  const senderId = event.sender.id
  const controller = new AbortController()
  activeAnswerRequests.get(senderId)?.abort()
  activeAnswerRequests.set(senderId, controller)
  const clearRequest = () => { if (activeAnswerRequests.get(senderId) === controller) activeAnswerRequests.delete(senderId) }
  if (Array.isArray(history)) body.history = history.filter(turn => turn && ['user', 'assistant'].includes(turn.role) && typeof turn.content === 'string').slice(-8).map(turn => ({ role: turn.role, content: turn.content.slice(0, 2000) }))
  if (filters && typeof filters === 'object') {
    if (typeof filters.folderId === 'string' && /^[\da-f]{32}$/i.test(filters.folderId)) body.folder_id = filters.folderId
    if (['Document', 'Code', 'Spreadsheet', 'Image', 'Archive', 'Presentation'].includes(filters.category)) body.category = filters.category
    if (/^\d{4}-\d{2}-\d{2}$/.test(filters.modifiedAfter || '')) body.modified_after = filters.modifiedAfter
    if (/^\d{4}-\d{2}-\d{2}$/.test(filters.modifiedBefore || '')) body.modified_before = filters.modifiedBefore
    if (Number.isSafeInteger(filters.minSizeBytes) && filters.minSizeBytes >= 0) body.min_size = filters.minSizeBytes
    if (Number.isSafeInteger(filters.maxSizeBytes) && filters.maxSizeBytes >= 0) body.max_size = filters.maxSizeBytes
    if (typeof filters.extension === 'string' && /^[a-z0-9]{1,12}$/i.test(filters.extension.replace(/^\./, ''))) body.extension = filters.extension.replace(/^\./, '')
    if (Array.isArray(filters.fileIds) && filters.fileIds.length <= 100) body.file_ids = filters.fileIds.filter(fileId => Number.isInteger(fileId) && fileId > 0)
    if (typeof filters.projectId === 'string' && /^[\w.:-]{1,120}$/u.test(filters.projectId)) body.project_id = filters.projectId
  }
  let response
  try {
    response = await fetch(`${apiUrl}/api/answers/stream`, { method: 'POST', headers: apiHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body), signal: controller.signal })
  } catch (error) { clearRequest(); if (controller.signal.aborted) return { answer: '', sources: [], model_name: 'qwen2.5:1.5b-instruct' }; throw new Error('RecallX’s local service is unavailable. Start the API and try again.') }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    clearRequest()
    throw new Error(data.detail || 'The local service could not answer that question.')
  }
  const decoder = new TextDecoder()
  let buffer = ''
  let sources = []
  let modelName = 'qwen2.5:1.5b-instruct'
  let answer = ''
  try { for await (const chunk of response.body) {
    buffer += decoder.decode(chunk, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''
    for (const line of lines) {
      if (!line.trim()) continue
      const item = JSON.parse(line)
      if (item.type === 'sources') {
        sources = Array.isArray(item.sources) ? item.sources : []
        modelName = typeof item.model_name === 'string' ? item.model_name : modelName
        event.sender.send('recallx:answer-stream', { type: 'sources', sources, model_name: modelName })
      } else if (item.type === 'delta' && typeof item.text === 'string') {
        answer += item.text
        event.sender.send('recallx:answer-stream', { type: 'delta', text: item.text })
      } else if (item.type === 'done' && typeof item.answer === 'string') {
        answer = item.answer
      } else if (item.type === 'error') {
        event.sender.send('recallx:answer-stream', { type: 'error', detail: item.detail })
        throw new Error(item.detail || 'The local model could not answer this question.')
      }
    }
  } } catch (error) { clearRequest(); if (controller.signal.aborted) return { answer: '', sources: [], model_name: modelName }; throw error }
  if (buffer.trim()) {
    const item = JSON.parse(buffer)
    if (item.type === 'done' && typeof item.answer === 'string') answer = item.answer
    if (item.type === 'error') throw new Error(item.detail || 'The local model could not answer this question.')
  }
  clearRequest()
  return { answer, sources, model_name: modelName }
})

ipcMain.handle('recallx:answer-cancel', async event => {
  assertTrustedSender(event)
  activeAnswerRequests.get(event.sender.id)?.abort()
  return true
})

ipcMain.handle('recallx:semantic-status', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/semantic/status')
})

ipcMain.handle('recallx:start-semantic-index', async event => {
  assertTrustedSender(event)
  return callLocalApi('/api/semantic/index', { method: 'POST' })
})

ipcMain.handle('recallx:semantic-index-job', async (event, jobId) => {
  assertTrustedSender(event)
  if (typeof jobId !== 'string' || !/^[\da-f]{32}$/i.test(jobId)) throw new Error('Invalid semantic indexing job.')
  return callLocalApi(`/api/semantic/index/${jobId}`)
})

ipcMain.handle('recallx:file-preview', async (event, fileId) => {
  assertTrustedSender(event)
  if (!Number.isInteger(fileId) || fileId < 1) throw new Error('Invalid image preview request.')
  let response
  try { response = await fetch(`${apiUrl}/api/files/${fileId}/preview`, { headers: apiHeaders() }) }
  catch { throw new Error('RecallX could not reach the local image preview.') }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(data.detail || 'This image preview is unavailable.')
  }
  const type = response.headers.get('content-type') || 'application/octet-stream'
  if (type.includes('application/json')) return { kind: 'document', ...(await response.json()) }
  if (!/^(image\/(png|jpeg|webp)|audio\/(mpeg|wav|mp4|ogg|flac)|video\/(mp4|webm|quicktime|x-matroska))$/.test(type)) throw new Error('RecallX received an unsupported preview type.')
  const bytes = Buffer.from(await response.arrayBuffer())
  const maxBytes = type.startsWith('image/') ? 16 * 1024 * 1024 : 128 * 1024 * 1024
  if (bytes.length > maxBytes) throw new Error('This media file is too large to preview in RecallX.')
  const kind = type.startsWith('image/') ? 'image' : type.startsWith('video/') ? 'video' : 'audio'
  let transcript
  if (kind === 'audio' || kind === 'video') {
    try {
      const transcriptResponse = await fetch(`${apiUrl}/api/files/${fileId}/transcript`, { headers: apiHeaders() })
      if (transcriptResponse.ok) transcript = await transcriptResponse.json()
    } catch {}
  }
  return { kind, dataUrl: `data:${type};base64,${bytes.toString('base64')}`, mimeType: type, ...(transcript ? { transcript } : {}) }
})

ipcMain.handle('recallx:find-similar-images', async (event, fileId, folderId) => {
  assertTrustedSender(event)
  if (!Number.isInteger(fileId) || fileId < 1) throw new Error('Invalid visual search request.')
  const params = new URLSearchParams()
  if (typeof folderId === 'string' && /^[\da-f]{32}$/i.test(folderId)) params.set('folder_id', folderId)
  return callLocalApi(`/api/visual/similar/${fileId}?${params.toString()}`)
})

ipcMain.handle('recallx:select-folder', async event => {
  assertTrustedSender(event)
  const result = await dialog.showOpenDialog({ properties: ['openDirectory'] })
  if (result.canceled || !result.filePaths[0]) return null
  const folderPath = result.filePaths[0]
  const folderId = randomUUID()
  selectedFolders.set(folderId, folderPath)
  return { folderId, name: path.basename(folderPath) || path.parse(folderPath).root.replace(/[\\/]+$/, '') || 'Drive' }
})

ipcMain.handle('recallx:add-dropped-folder', async (event, folderPath) => {
  assertTrustedSender(event)
  if (typeof folderPath !== 'string' || folderPath.length > 4096 || !path.isAbsolute(folderPath)) throw new Error('Drop a folder from your computer to add it.')
  const resolvedPath = await fs.promises.realpath(folderPath)
  const info = await fs.promises.stat(resolvedPath)
  if (!info.isDirectory()) throw new Error('RecallX can add folders. Choose a folder rather than an individual file.')
  return callLocalApi('/api/scans', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ folder_path: resolvedPath }),
  })
})

ipcMain.handle('recallx:start-scan', async (event, folderId) => {
  assertTrustedSender(event)
  const folderPath = selectedFolders.get(folderId)
  if (!folderPath) throw new Error('Choose the folder again to start a new scan.')
  return callLocalApi('/api/scans', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ folder_path: folderPath }),
  })
})

ipcMain.handle('recallx:get-scan', async (event, scanId) => {
  assertTrustedSender(event)
  if (typeof scanId !== 'string' || !/^[\da-f]{32}$/i.test(scanId)) throw new Error('Invalid scan request.')
  return callLocalApi(`/api/scans/${scanId}`)
})

ipcMain.handle('recallx:cancel-scan', async (event, scanId) => {
  assertTrustedSender(event)
  if (typeof scanId !== 'string' || !/^[\da-f]{32}$/i.test(scanId)) throw new Error('Invalid scan request.')
  return callLocalApi(`/api/scans/${scanId}`, { method: 'DELETE' })
})

function createWindow({ show = true } = {}) {
  const window = new BrowserWindow({
    width: 1440,
    height: 960,
    minWidth: 800,
    minHeight: 650,
    backgroundColor: '#f4f3ef',
    show,
    title: 'RecallX',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  })
  mainWindow = window
  window.webContents.on('did-finish-load', () => logStartup('info', `Renderer loaded (${app.isPackaged ? 'packaged' : 'development'}).`))
  window.webContents.on('did-fail-load', (_event, code, description, _validatedUrl, isMainFrame) => {
    logStartup('error', `Renderer load failed: code=${code}; mainFrame=${Boolean(isMainFrame)}; ${description}`)
  })
  window.webContents.on('render-process-gone', (_event, details) => {
    logStartup('fatal', `Renderer process ended: reason=${details.reason}; exitCode=${details.exitCode}`)
  })
  window.on('close', event => {
    if (!isQuitting) {
      event.preventDefault()
      window.hide()
    }
  })

  window.webContents.setWindowOpenHandler(({ url }) => allowTrustedExternal(url))
  window.webContents.on('will-navigate', (event, destination) => {
    const trustedDestination = process.argv.includes('--dev-server')
      ? (() => { try { return new URL(destination).origin === 'http://127.0.0.1:5173' } catch { return false } })()
      : (() => { try { const url = new URL(destination); return url.protocol === 'file:' && path.resolve(fileURLToPath(url)) === path.resolve(__dirname, '..', 'dist', 'index.html') } catch { return false } })()
    if (trustedDestination) return
    event.preventDefault()
  })

  const navigation = process.argv.includes('--dev-server')
    ? window.loadURL(process.env.VITE_DEV_SERVER_URL || 'http://127.0.0.1:5173')
    : window.loadFile(path.join(__dirname, '..', 'dist', 'index.html'))
  void navigation.catch(error => {
    logStartup('error', `Renderer navigation rejected: ${error instanceof Error ? error.message : 'unknown error'}`)
    if (process.argv.includes('--smoke-test')) app.exit(1)
  })
  return window
}

function showMainWindow() {
  if (!mainWindow || mainWindow.isDestroyed()) createWindow()
  mainWindow.show()
  mainWindow.focus()
}

function showQuickSearch() {
  if (!quickSearchWindow || quickSearchWindow.isDestroyed()) {
    quickSearchWindow = new BrowserWindow({
      width: 780,
      height: 620,
      minWidth: 580,
      minHeight: 420,
      frame: false,
      transparent: true,
      backgroundColor: '#00000000',
      hasShadow: true,
      resizable: true,
      maximizable: false,
      minimizable: false,
      skipTaskbar: true,
      alwaysOnTop: true,
      title: 'RecallX Quick Recall',
      webPreferences: {
        preload: path.join(__dirname, 'preload.cjs'),
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true,
      },
    })
    quickSearchWindow.webContents.setWindowOpenHandler(({ url }) => allowTrustedExternal(url))
    quickSearchWindow.webContents.on('will-navigate', (event, destination) => {
      const trustedDestination = process.argv.includes('--dev-server')
        ? (() => { try { return new URL(destination).origin === 'http://127.0.0.1:5173' } catch { return false } })()
        : (() => { try { const url = new URL(destination); return url.protocol === 'file:' && path.resolve(fileURLToPath(url)) === path.resolve(__dirname, '..', 'dist', 'index.html') } catch { return false } })()
      if (trustedDestination) return
      event.preventDefault()
    })
    if (process.argv.includes('--dev-server')) {
      quickSearchWindow.loadURL(`${process.env.VITE_DEV_SERVER_URL || 'http://127.0.0.1:5173'}?quick-search=1`)
    } else {
      quickSearchWindow.loadFile(path.join(__dirname, '..', 'dist', 'index.html'), { query: { 'quick-search': '1' } })
    }
    quickSearchWindow.on('blur', () => {
      if (quickSearchWindow && !quickSearchWindow.isDestroyed()) quickSearchWindow.hide()
    })
    quickSearchWindow.on('closed', () => { quickSearchWindow = null })
  }
  quickSearchWindow.show()
  quickSearchWindow.focus()
  const notify = () => {
    if (quickSearchWindow && !quickSearchWindow.isDestroyed()) quickSearchWindow.webContents.send('recallx:quick-search-opened')
  }
  if (quickSearchWindow.webContents.isLoading()) quickSearchWindow.webContents.once('did-finish-load', notify)
  else notify()
}

function createTray() {
  const iconPath = app.isPackaged
    ? path.join(process.resourcesPath, 'recallx-icon.png')
    : path.join(__dirname, '..', 'assets', 'recallx-icon.png')
  const icon = nativeImage.createFromPath(iconPath)
  tray = new Tray(icon.isEmpty() ? nativeImage.createEmpty() : icon.resize({ width: 16, height: 16 }))
  tray.setToolTip('RecallX — private file search')
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: 'Quick Recall', accelerator: quickSearchShortcut, click: showQuickSearch },
    { label: 'Open RecallX', click: showMainWindow },
    { type: 'separator' },
    { label: 'Quit RecallX', click: () => { isQuitting = true; app.quit() } },
  ]))
  tray.on('click', showMainWindow)
  tray.on('double-click', showMainWindow)
}

app.whenReady().then(async () => {
  try {
    if (app.isPackaged && !Number.isInteger(requestedApiPort)) {
      apiPort = await chooseLoopbackPort()
      apiUrl = `http://127.0.0.1:${apiPort}`
    }
    logStartup('info', `Application startup began; packaged=${app.isPackaged}; platform=${process.platform}; arch=${process.arch}; apiPort=${apiPort}`)
    installContentSecurityPolicy()
    const preferences = readPreferences()
    quickSearchShortcut = preferences.quickSearchShortcut
    app.setLoginItemSettings({ openAtLogin: preferences.launchAtLogin, openAsHidden: true })
    if (app.isPackaged) {
      await startBundledApi()
      if (process.argv.includes('--smoke-test')) {
        const diagnostics = await callLocalApi('/api/system/diagnostics')
        if (diagnostics.app !== 'RecallX') throw new Error('The bundled API returned an invalid diagnostic response.')
        writeSmokeLog(`API OK ${diagnostics.api_version}`)
        console.log(`RecallX packaged startup passed (${diagnostics.api_version}).`)
        const smokeWindow = createWindow({ show: false })
        smokeWindow.webContents.once('did-finish-load', async () => {
          try {
            const version = await smokeWindow.webContents.executeJavaScript(`(async () => {
              const waitFor = async (find, label) => {
                const deadline = Date.now() + 8000
                while (Date.now() < deadline) {
                  const result = find()
                  if (result) return result
                  await new Promise(resolve => setTimeout(resolve, 50))
                }
                throw new Error('Missing ' + label)
              }
              const button = (scope, label) =>
                [...document.querySelectorAll(scope + ' button')].find(item => item.textContent.trim() === label)
              const skip = await waitFor(() => document.querySelector('.onboarding-skip'), 'onboarding')
              skip.click()
              const preferences = await waitFor(() => button('.topbar', 'Preferences'), 'Preferences')
              preferences.focus()
              preferences.click()
              const version = await window.recallx.getAppVersion()
              await waitFor(() => document.querySelector('dialog[open] .preferences-about')?.textContent.includes('v' + version), 'About version')
              document.querySelector('dialog[open] [aria-label="Close preferences"]').click()
              await waitFor(() => document.activeElement === preferences, 'restored Preferences focus')
              document.querySelector('[aria-label="Discover memories"]').click()
              const versions = await waitFor(() => button('.discover-tabs', 'Versions'), 'Versions tab')
              versions.click()
              await waitFor(() => document.querySelector('.discover-panel h2')?.textContent === 'Document Versions', 'Versions view')
              return version
            })()`)
            if (version !== app.getVersion()) throw new Error('The About version differs from the packaged product version.')
            writeSmokeLog(`UI OK ${version} (onboarding, About, focus, Versions)`)
            app.quit()
          } catch (error) {
            writeSmokeLog(`FAIL renderer workflow: ${error.message}`)
            app.exit(1)
          }
        })
        smokeWindow.webContents.once('did-fail-load', (_event, code, description) => {
          writeSmokeLog(`FAIL UI ${code}: ${description}`)
          console.error(`RecallX packaged UI failed to load (${code}): ${description}`)
          app.exit(1)
        })
        return
      }
    }
    createWindow()
    createTray()
    const registration = registerQuickRecallShortcut(globalShortcut, quickSearchShortcut, showQuickSearch, null, true)
    quickSearchShortcut = registration.shortcut
    if (!registration.registered) console.warn('RecallX Quick Recall shortcut could not be registered; use the system tray menu to open it.')
    if (registration.fallback) writePreferences({ ...preferences, quickSearchShortcut })
  } catch (error) {
    const message = error instanceof Error ? error.message : 'The local service could not start.'
    if (process.argv.includes('--smoke-test')) {
      writeSmokeLog(`FAIL ${message}`)
      console.error(message)
      if (apiProcess && apiProcess.exitCode === null) apiProcess.kill()
      if (apiToken) removeApiToken(apiToken)
      app.exit(1)
    }
    else { dialog.showErrorBox('RecallX could not start', message); app.quit() }
    return
  }
  app.on('activate', showMainWindow)
})

app.on('before-quit', () => {
  isQuitting = true
  globalShortcut.unregisterAll()
  if (apiProcess && apiProcess.exitCode === null) apiProcess.kill()
  if (apiToken) removeApiToken(apiToken)
})

app.on('window-all-closed', () => {
  // RecallX stays available in the system tray until the user explicitly quits.
})
