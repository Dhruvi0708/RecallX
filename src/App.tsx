import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import { searchQuickRecall } from './quick-recall-search.mjs'
import { findNaturalSearchCategory } from './natural-search-category.mjs'
import {
  AlertCircle, ArrowRight, ArrowDown, ArrowUp, BrainCircuit, Bookmark, CalendarDays, Check, ChevronRight, Clock3, Copy, CornerDownLeft, Grid2X2, List,
  Download, Eye, FileArchive, FileCode2, FileImage, FileSpreadsheet, FileText, Folder, FolderCheck, FolderOpen, HardDrive,
  History, LockKeyhole, Moon, Plus, Search, Settings2, ShieldAlert, ShieldCheck, Sparkles, Sun, ThumbsDown, ThumbsUp, Trash2, X, Command,
} from 'lucide-react'

type Page = 'home' | 'folders' | 'search' | 'timeline' | 'collections' | 'discover' | 'privacy'

function SampleLibrary({ onClose }: { onClose: () => void }) {
  const [query, setQuery] = useState('')
  const samples = [
    { name: 'Project Aurora — meeting notes.md', type: 'Code', date: 'Yesterday', text: 'We agreed to prototype the dark dashboard, keep onboarding simple, and review the search flow on Friday.' },
    { name: 'Travel budget Q3.csv', type: 'Spreadsheet', date: 'Last week', text: 'Flights 640 USD, hotel 920 USD, conference 350 USD, meals 210 USD. Keep the receipt for the train.' },
    { name: 'Research — visual memory.pdf', type: 'Document', date: '2 weeks ago', text: 'The preferred screenshot used a deep blue background with a narrow violet accent and large readable labels.' },
    { name: 'Dashboard reference.png', type: 'Image', date: 'Last month', text: 'OCR found: RecallX, Search your memories, Keep everything on this device.' },
  ]
  const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean)
  const results = samples.filter(sample => !words.length || words.some(word => `${sample.name} ${sample.text}`.toLocaleLowerCase().includes(word)))
  return <div className="preview-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}><section className="sample-library-dialog" role="dialog" aria-modal="true" aria-labelledby="sample-library-title"><header className="preview-header"><div><p className="section-kicker">INTERACTIVE DEMO · SAMPLE CONTENT</p><h2 id="sample-library-title">Try a sample library</h2><p>This guided sandbox uses fictional files. It does not add anything to your real library.</p></div><button onClick={onClose} aria-label="Close sample library"><X size={19} /></button></header><label className="sample-library-search"><Search size={17} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Try “Friday”, “blue background”, or “budget”…" autoFocus /></label><div className="sample-library-results">{results.map(sample => <article key={sample.name}><FileTypeIcon category={sample.type} /><div><strong>{sample.name}</strong><small>{sample.type} · {sample.date} · sample</small><p>{sample.text}</p></div></article>)}{!results.length && <div className="search-empty"><Search size={18} /><strong>No sample matches</strong><span>Try one of the highlighted clues from the sample files.</span></div>}</div><footer className="sample-library-footer"><span>Example searches</span>{['Friday', 'blue background', 'receipt', 'dashboard'].map(term => <button key={term} className="collection-open" onClick={() => setQuery(term)}>{term}</button>)}</footer></section></div>
}
type FolderItem = RecallXFolder & { scan?: RecallXScan; watching?: boolean }

const fileGroups = [
  { title: 'Documents', formats: 'PDF, DOC/DOCX, TXT, RTF', icon: FileText, tint: 'sand' },
  { title: 'Images', formats: 'PNG, JPG/JPEG, WEBP', icon: FileImage, tint: 'rose' },
  { title: 'Spreadsheets', formats: 'XLS/XLSX, CSV', icon: FileSpreadsheet, tint: 'sage' },
  { title: 'Presentations & code', formats: 'PPT/PPTX, JS, TS, PY, MD', icon: FileCode2, tint: 'lilac' },
  { title: 'Archives & ebooks', formats: 'ZIP, EPUB · safe text indexing', icon: FileArchive, tint: 'sand' },
]

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
}

function parseNaturalSearch(input: string): { query: string; filters: RecallXSearchFilters; intent: string[]; memoryQuery: boolean } {
  let query = input
  const filters: RecallXSearchFilters = {}
  const intent: string[] = []
  const memoryLead = query.match(/^\s*(?:i remember|i think i saw|i saw something like|something about|i can'?t remember the exact words,? but|i can'?t recall exactly,? but|the thing about)\b\s*/i)
  const memoryQuery = Boolean(memoryLead)
  if (memoryLead) {
    query = query.replace(memoryLead[0], '')
    intent.push('Searching from an approximate memory')
  }
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const addDays = (value: Date, days: number) => { const next = new Date(value); next.setDate(next.getDate() + days); return next }
  const iso = (value: Date) => `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
  const dayEnd = (start: Date) => addDays(start, 1)
  const weekdayNames = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
  const weekday = query.match(/\blast\s+(sunday|monday|tuesday|wednesday|thursday|friday|saturday)\b/i)
  if (weekday) {
    const target = weekdayNames.indexOf(weekday[1].toLowerCase())
    const back = (today.getDay() - target + 7) % 7 || 7
    const start = addDays(today, -back)
    filters.modifiedAfter = iso(start)
    filters.modifiedBefore = iso(start)
    intent.push(`Modified last ${weekday[1]}`)
    query = query.replace(weekday[0], ' ')
  } else {
    const ranges: Array<{ pattern: RegExp; label: string; get: () => [Date, Date] }> = [
      { pattern: /\b(?:today)\b/i, label: 'Modified today', get: () => [today, dayEnd(today)] },
      { pattern: /\byesterday\b/i, label: 'Modified yesterday', get: () => { const d = addDays(today, -1); return [d, dayEnd(d)] } },
      { pattern: /\b(?:last|past)\s+7\s+days\b|\bpast\s+week\b/i, label: 'Modified in the past week', get: () => [addDays(today, -6), dayEnd(today)] },
      { pattern: /\b(?:last|past)\s+(\d{1,3})\s+days?\b/i, label: 'Modified in the requested date range', get: () => { const count = Number(query.match(/\b(?:last|past)\s+(\d{1,3})\s+days?\b/i)?.[1] || 1); return [addDays(today, -Math.max(0, Math.min(365, count) - 1)), dayEnd(today)] } },
      { pattern: /\b(?:from\s+)?(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+months?\s+ago\b/i, label: 'Modified in a past month', get: () => { const value = query.match(/\b(?:from\s+)?(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+months?\s+ago\b/i)?.[1].toLowerCase() || '1'; const count = Math.min(24, Number(value) || ['one','two','three','four','five','six','seven','eight','nine','ten'].indexOf(value) + 1); const start = new Date(today.getFullYear(), today.getMonth() - count, 1); return [start, new Date(start.getFullYear(), start.getMonth() + 1, 1)] } },
      { pattern: /\blast\s+year\b/i, label: 'Modified last year', get: () => [new Date(today.getFullYear() - 1, 0, 1), new Date(today.getFullYear(), 0, 1)] },
      { pattern: /\bthis\s+year\b/i, label: 'Modified this year', get: () => [new Date(today.getFullYear(), 0, 1), new Date(today.getFullYear() + 1, 0, 1)] },
      { pattern: /\blast\s+week\b/i, label: 'Modified last week', get: () => { const monday = addDays(today, -((today.getDay() + 6) % 7)); const start = addDays(monday, -7); return [start, monday] } },
      { pattern: /\bthis\s+week\b/i, label: 'Modified this week', get: () => { const start = addDays(today, -((today.getDay() + 6) % 7)); return [start, addDays(start, 7)] } },
      { pattern: /\blast\s+month\b/i, label: 'Modified last month', get: () => { const start = new Date(today.getFullYear(), today.getMonth() - 1, 1); return [start, new Date(today.getFullYear(), today.getMonth(), 1)] } },
      { pattern: /\bthis\s+month\b/i, label: 'Modified this month', get: () => { const start = new Date(today.getFullYear(), today.getMonth(), 1); return [start, new Date(today.getFullYear(), today.getMonth() + 1, 1)] } },
    ]
    for (const range of ranges) {
      const match = query.match(range.pattern)
      if (match) {
        const [start, end] = range.get()
        filters.modifiedAfter = iso(start)
        filters.modifiedBefore = iso(addDays(end, -1))
        intent.push(range.label)
        query = query.replace(match[0], ' ')
        break
      }
    }
  }

  const sizeUnit = (value: string, unit: string) => Math.round(Number(value) * ({ b: 1, kb: 1024, mb: 1024 ** 2, gb: 1024 ** 3 }[unit.toLowerCase()] || 1))
  const sizeRange = query.match(/\bbetween\s+(\d+(?:\.\d+)?)\s*(b|kb|mb|gb)\s+and\s+(\d+(?:\.\d+)?)\s*(b|kb|mb|gb)\b/i)
  if (sizeRange) {
    filters.minSizeBytes = sizeUnit(sizeRange[1], sizeRange[2]); filters.maxSizeBytes = sizeUnit(sizeRange[3], sizeRange[4])
    intent.push(`Size ${sizeRange[1]}–${sizeRange[3]} ${sizeRange[2].toUpperCase()}`); query = query.replace(sizeRange[0], ' ')
  } else {
    const minSize = query.match(/\b(?:larger|bigger|greater)\s+than\s+(\d+(?:\.\d+)?)\s*(b|kb|mb|gb)\b|\b(?:over|above|at\s+least)\s+(\d+(?:\.\d+)?)\s*(b|kb|mb|gb)\b/i)
    const maxSize = query.match(/\b(?:smaller|less)\s+than\s+(\d+(?:\.\d+)?)\s*(b|kb|mb|gb)\b|\b(?:under|below|up\s+to)\s+(\d+(?:\.\d+)?)\s*(b|kb|mb|gb)\b/i)
    if (minSize) {
      const value = minSize[1] || minSize[3], unit = minSize[2] || minSize[4]
      filters.minSizeBytes = sizeUnit(value, unit); intent.push(`At least ${value} ${unit.toUpperCase()}`); query = query.replace(minSize[0], ' ')
    }
    if (maxSize) {
      const value = maxSize[1] || maxSize[3], unit = maxSize[2] || maxSize[4]
      filters.maxSizeBytes = sizeUnit(value, unit); intent.push(`Up to ${value} ${unit.toUpperCase()}`); query = query.replace(maxSize[0], ' ')
    }
  }

  const category = findNaturalSearchCategory(query)
  if (category) {
    filters.category = category.category
    intent.push(`Type: ${filters.category}`); query = query.replace(category.phrase, ' ')
  }
  const color = query.match(/\b(red|orange|yellow|green|teal|blue|purple|pink|black|white|gray|grey)\s+(?:colou?red\s+)?(?:screenshots?|images?|pictures?|photos?)\b|\b(?:screenshots?|images?|pictures?|photos?)\s+(?:in|with|that are)\s+(red|orange|yellow|green|teal|blue|purple|pink|black|white|gray|grey)\b/i)
  if (color) {
    const rememberedColor = (color[1] || color[2]).toLocaleLowerCase().replace('grey', 'gray') as NonNullable<RecallXSearchFilters['dominantColor']>
    filters.dominantColor = rememberedColor
    filters.category = 'Image'
    intent.push(`Image color: ${rememberedColor}`)
    query = query.replace(color[0], ' ')
  }
  const imageClue = query.match(/\b(screenshot|screenshots|image|images|picture|pictures|photo|photos)\b/i)
  if (imageClue && !filters.category) {
    filters.category = 'Image'
    intent.push('Looking in images and screenshots')
    query = query.replace(imageClue[0], ' ')
  }
  const extension = query.match(/\bextension\s*:\s*\.?([a-z0-9]{1,12})\b|\.([a-z0-9]{2,8})\b|\b(pdf|docx|pptx|xlsx|csv|md|txt|py|ts|tsx|js)\s+files?\b/i)
  if (extension) {
    filters.extension = (extension[1] || extension[2] || extension[3]).toUpperCase()
    intent.push(`Extension: .${filters.extension.toLowerCase()}`); query = query.replace(extension[0], ' ')
  }
  return { query: query.replace(/\s+/g, ' ').trim(), filters, intent, memoryQuery }
}

function Brand() {
  return <div className="brand-lockup"><span className="brand-glyph"><i /><i /><i /><i /></span><span>Recall<span className="brand-x">X</span></span></div>
}

function MemoryIllustration() {
  return <div className="memory-illustration" aria-hidden="true">
    <div className="illustration-glow" />
    <div className="memory-ring ring-back" /><div className="memory-ring ring-front" />
    <div className="memory-stone"><div className="stone-core"><BrandMark /></div><span className="stone-light" /></div>
    <div className="floating-folder folder-back"><Folder size={20} /><span>Notes</span></div>
    <div className="floating-folder folder-front"><FileImage size={19} /><span>Memories</span></div>
    <div className="floating-folder folder-low"><FileCode2 size={18} /><span>Projects</span></div>
    <span className="sparkle sparkle-a">✦</span><span className="sparkle sparkle-b">✳</span>
  </div>
}

function BrandMark() {
  return <span className="brand-mark"><i /><i /><i /><i /></span>
}

function ThemeButton({ dark, onToggle }: { dark: boolean; onToggle: () => void }) {
  return <button className="theme-button" onClick={onToggle} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'} title={dark ? 'Switch to light mode' : 'Switch to dark mode'}>
    {dark ? <Sun size={17} /> : <Moon size={17} />}<span>{dark ? 'Light mode' : 'Dark mode'}</span>
  </button>
}

function OnboardingFlow({ onChooseFolder, onFirstSearch, onIndexingPreferences, scan, shortcut }: { onChooseFolder: () => Promise<void>; onFirstSearch: () => void; onIndexingPreferences: () => void; scan: RecallXScan | null; shortcut: string }) {
  const [step, setStep] = useState(0)
  const [complete, setComplete] = useState(() => localStorage.getItem('recallx-onboarding-v1') === 'complete')
  if (complete) return null
  const finish = () => { localStorage.setItem('recallx-onboarding-v1', 'complete'); setComplete(true) }
  const titles = ['Welcome to RecallX', 'A memory built from your folders', 'Private by design', 'Choose what to search', 'AI is optional', 'Indexing stays visible', 'Recall from anywhere', 'You’re ready to begin']
  const copy = [
    'Your computer’s second brain. Everything you’ve saved and everything you’ve forgotten, one search away.',
    'Choose folders, let RecallX index supported files, then search names, extracted text, screenshots and ideas.',
    'Files stay in their original folders. Extraction and OCR run locally, and the index stays under your user account.',
    'Start with a folder you trust, such as Documents or a project folder. You can add or exclude folders any time.',
    'Keyword search works without an AI model. Meaning search and Ask Your Files can be set up later from Search and Privacy Center.',
    'Watch scan progress here. RecallX can continue indexing in the background, and you can stop a scan whenever you like. Balanced and Quiet processing options are in Privacy Center.',
    'Open Quick Recall with your configured shortcut. Use arrow keys to move through matches and Enter to open a file.',
    'Your library is local and under your control. You can review, back up or remove indexed data from Privacy Center.',
  ]
  const chooseFolder = async () => { await onChooseFolder(); setStep(4) }
  return <div className="onboarding-backdrop" role="presentation"><section className="onboarding-dialog" role="dialog" aria-modal="true" aria-labelledby="onboarding-title">
    <header className="onboarding-header"><Brand /><button type="button" className="onboarding-skip" onClick={finish}>Skip setup</button></header>
    <div className="onboarding-progress" aria-label={`Step ${step + 1} of 8`}>{titles.map((title,index)=><span key={title} className={index<=step?'complete':''}/>)}</div>
    <div className="onboarding-content"><div className="onboarding-art" aria-hidden="true"><span className="onboarding-orbit onboarding-orbit-a"/><span className="onboarding-orbit onboarding-orbit-b"/><span className="onboarding-core"><BrandMark /></span><i className="onboarding-node node-one"/><i className="onboarding-node node-two"/><i className="onboarding-node node-three"/></div>
      <p className="section-kicker">GETTING STARTED · {String(step+1).padStart(2,'0')} / 08</p><h1 id="onboarding-title">{titles[step]}</h1><p className="onboarding-copy">{copy[step]}</p>
      {step===2 && <div className="onboarding-points"><span><Check size={15}/> No cloud account required</span><span><Check size={15}/> No document text sent to RecallX servers</span><span><Check size={15}/> You can delete the index without deleting originals</span></div>}
      {step===3 && <button className="primary-button onboarding-choose" onClick={()=>void chooseFolder()}><Folder size={16}/>Choose a folder to index<ArrowRight size={15}/></button>}
      {step===4 && <div className="onboarding-callout"><Sparkles size={16}/><span>Semantic search downloads a model only when you enable it. Ollama is optional and runs locally.</span></div>}
      {step===5 && <div className="onboarding-callout"><HardDrive size={16}/><span>{scan ? scan.status==='scanning' || scan.status==='queued' ? `Indexing ${scan.folder_name}: ${scan.files_seen.toLocaleString()} files checked so far.` : scan.status==='complete' ? `${scan.supported_count.toLocaleString()} supported files indexed from ${scan.folder_name}.` : `Latest scan status: ${scan.status}. You can rescan from My folders.` : 'No scan is active. Choose a folder now or continue and add one later.'}</span></div>}
      {step===6 && <div className="onboarding-shortcut"><Command size={17}/><kbd>{shortcut.replace(/CommandOrControl/g,'Ctrl')}</kbd><span>Change this in Preferences</span></div>}
      <div className="onboarding-actions">{step>0 && <button type="button" className="clear-filters" onClick={()=>setStep(value=>value-1)}>Back</button>}{step<7 ? <button type="button" className="primary-button compact" onClick={()=>setStep(value=>value+1)}>{step===3?'I’ll add folders later':'Continue'}<ArrowRight size={15}/></button> : <><button type="button" className="clear-filters" onClick={()=>{finish();onIndexingPreferences()}}>Indexing preferences</button><button type="button" className="clear-filters" onClick={()=>{finish();onFirstSearch()}}>Try your first search<Search size={15}/></button><button type="button" className="primary-button compact" onClick={finish}>Open RecallX<ArrowRight size={15}/></button></>}</div>
    </div><footer className="onboarding-footer"><LockKeyhole size={13}/> Your library stays on this device</footer>
  </section></div>
}

function LegacyOfficeManager({ status, offlineMode, onRefresh, onToggleEnabled }: { status: RecallXTikaStatus | undefined; offlineMode: boolean; onRefresh: () => void; onToggleEnabled: (enabled: boolean) => Promise<unknown> }) {
  const [job, setJob] = useState<RecallXTikaInstallJob | null>(null)
  const [error, setError] = useState('')
  const [updatingEnabled, setUpdatingEnabled] = useState(false)
  const active = !!job && ['queued', 'downloading', 'cancelling'].includes(job.status)
  useEffect(() => {
    if (!active || !job || !window.recallx) return
    let mounted = true
    let timer = 0
    const poll = async () => {
      try {
        const next = await window.recallx!.getTikaJob(job.job_id)
        if (!mounted) return
        setJob(next)
        if (['complete', 'failed', 'cancelled'].includes(next.status)) {
          if (next.status === 'complete') onRefresh()
        } else timer = window.setTimeout(poll, 800)
      } catch (reason) {
        if (mounted) setError(reason instanceof Error ? reason.message : 'Tika installation status is unavailable.')
      }
    }
    void poll()
    return () => { mounted = false; window.clearTimeout(timer) }
  }, [active, job?.job_id, job?.status])
  const install = async () => {
    setError('')
    try {
      const started = await window.recallx?.installTika()
      if (started) setJob({ job_id: started.job_id, status: 'queued', downloaded_bytes: 0, total_bytes: status?.archive_size_bytes || 0, phase: 'Preparing optional download' })
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Tika could not be installed.') }
  }
  const remove = async () => {
    setError('')
    try { if (await window.recallx?.removeTika()) onRefresh() }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Tika could not be removed.') }
  }
  const cancel = async () => {
    if (!job) return
    try { setJob(await window.recallx!.cancelTikaInstall(job.job_id)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Tika download could not be cancelled.') }
  }
  const toggleEnabled = async () => {
    setError(''); setUpdatingEnabled(true)
    try { await onToggleEnabled(!status?.enabled); onRefresh() }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The parser preference could not be changed.') }
    finally { setUpdatingEnabled(false) }
  }
  return <section className="privacy-section"><header><div><p className="section-kicker">EXPERIMENTAL LOCAL PARSER</p><h2>Legacy Office search</h2><p>Apache Tika can extract text from older .doc, .ppt, and .xls files. It is not included by default: installation and extraction each require separate explicit actions.</p></div></header><p className="security-inline-notice" role="note"><ShieldAlert size={15} /> Security: when enabled, Java runs with your Windows account’s filesystem and network access. RecallX applies resource limits but does not sandbox Tika. Use only for trusted documents.</p><div className="privacy-model-row"><div><strong>{status?.installed ? `Apache Tika ${status.version} · ${status.license}` : `Apache Tika ${status?.version || '4.3.0'} · ${status?.license || 'Apache-2.0'}`}</strong><small>{status?.java.message || 'Checking Java runtime…'} {status?.java.version ? `(${status.java.version})` : ''}</small><small>{status?.message || 'Checking optional component status…'}</small></div>{status?.installed ? <button className="danger-button" onClick={() => void remove()}>Remove Tika</button> : <button className="collection-open" onClick={() => void install()} disabled={offlineMode || !status?.java.available || active}>{offlineMode ? 'Offline mode is on' : 'Install optional parser'}</button>}</div>{status?.installed && <div className="privacy-model-row"><div><strong>Experimental text extraction</strong><small>{status.enabled ? 'Enabled for future scans. Existing indexed text is searchable until you disable this option.' : 'Disabled by default. File names and metadata remain searchable.'}</small></div><button className={status.enabled ? 'danger-button' : 'collection-open'} onClick={() => void toggleEnabled()} disabled={updatingEnabled || !status.java.available}>{updatingEnabled ? 'Saving…' : status.enabled ? 'Disable and clear extracted text' : 'Enable for trusted files'}</button></div>}{job && <div className="ollama-download-status" role="status"><div><strong>{job.status === 'failed' ? 'Installation failed' : job.status === 'complete' ? 'Tika installed · extraction remains disabled' : job.status === 'cancelled' ? 'Installation cancelled' : job.phase}</strong><span>{job.error || `${Math.round(job.downloaded_bytes / Math.max(job.total_bytes, 1) * 100)}% · ${formatBytes(job.downloaded_bytes)} of ${formatBytes(job.total_bytes)}`}</span></div><div className="progress-track"><span className="progress-fill" style={{ width: `${Math.min(100, job.downloaded_bytes / Math.max(job.total_bytes, 1) * 100)}%` }} /></div>{active && <button className="quiet-button" onClick={() => void cancel()}>Cancel download</button>}</div>}{error && <p className="error-text" role="alert">{error}</p>}<p className="privacy-model-note">Java 17+ must already be installed. RecallX does not install Java. Downloads are disabled in offline mode. Archive: {formatBytes(status?.archive_size_bytes || 0)}. SHA-512: <code>{status?.archive_sha512 || 'unavailable'}</code></p></section>
}

function OllamaModelManager({ models, report, ollamaPull, onPull, onRemove, onSelect }: { models: RecallXPrivacyModels | null; report: RecallXPrivacyReport | null; ollamaPull: RecallXOllamaPull | null; onPull: () => void; onRemove: (modelName: string) => void; onSelect: (modelName: string) => void }) {
  const activeInstalled = Boolean(models?.ollama_models.some(model => model.name === models.answer_model))
  return <section className="privacy-section"><header><div><p className="section-kicker">LOCAL ANSWER MODEL</p><h2>Ollama model manager</h2><p>RecallX connects to Ollama on this computer. It never installs Ollama or chooses a cloud model.</p></div></header>
    {models?.ollama_running ? <>
      <div className="privacy-model-row"><div><strong>{activeInstalled ? 'Choose the model for Ask Your Files' : `Recommended starter: ${models.answer_model}`}</strong><small>{activeInstalled ? 'Only models already installed in Ollama can be selected.' : 'Download is optional and starts only after explicit confirmation.'}</small></div>
        {models.ollama_models.length > 0 ? <label className="ollama-model-select"><span>Active answer model</span><select aria-label="Select local answer model" value={activeInstalled ? models.answer_model : ''} onChange={event => { if (event.target.value) onSelect(event.target.value) }}><option value="" disabled>Select an installed model</option>{models.ollama_models.map(model => <option key={model.name} value={model.name}>{model.name} · {formatBytes(model.size)}</option>)}</select></label> : <button className="collection-open" onClick={onPull} disabled={report?.offline_mode || ollamaPull?.status === 'downloading'}>Download starter model</button>}
      </div>
      <p className="section-description">Models use Ollama’s storage and may need several gigabytes of disk space and substantial available memory. Check each model’s requirements before downloading. Downloads are never automatic.</p>
      {ollamaPull && <div className="ollama-download-status" role="status"><div><strong>{ollamaPull.status === 'failed' ? 'Download failed' : ollamaPull.status === 'complete' ? 'Model ready' : ollamaPull.phase}</strong><span>{ollamaPull.error || `${ollamaPull.progress}%${ollamaPull.total ? ` · ${formatBytes(ollamaPull.completed)} of ${formatBytes(ollamaPull.total)}` : ''}`}</span></div><div className="progress-track"><span className="progress-fill" style={{ width: `${ollamaPull.progress}%` }} /></div></div>}
      {models.ollama_models.filter(model => model.name !== models.answer_model).map(model => <div className="privacy-model-row privacy-ollama-model" key={model.name}><div><strong>{model.name}</strong><small>{formatBytes(model.size)} · managed by Ollama</small></div><button className="danger-button" onClick={() => onRemove(model.name)}>Remove</button></div>)}
    </> : <><p className="section-description">{models?.ollama_installed ? 'Ollama is installed, but its local service is not responding. Start it from the Start menu.' : 'Ollama is not installed. Install it only if you want private local answers.'}</p><ol className="ollama-setup-steps"><li>{models?.ollama_installed ? <>Open Ollama from the Windows Start menu.</> : <><a href="https://ollama.com/download/windows" target="_blank" rel="noreferrer">Download and install Ollama for Windows</a>; RecallX will not install it for you.</>}</li><li>Start Ollama, then return here and choose <strong>Refresh status</strong>.</li><li>When Ollama is running, review the model and storage estimate, then explicitly choose <strong>Download starter model</strong>.</li></ol><button className="collection-open" onClick={onPull} disabled={!models?.ollama_running || report?.offline_mode || ollamaPull?.status === 'downloading'}>Download starter model</button></>}
  </section>
}

function PrivacyCenter({ report, models, plugins, ollamaPull, visualJob, transcriptionJob, loading, error, onRefresh, onMore, onForgetFile, onRemoveFolder, onClearHistory, onReset, onBackup, onRestore, onActivitySettings, onRuntimeSettings, onDiagnostics, onInstallPlugin, onRemovePlugin, onRunPluginAction, onPullOllama, onRemoveOllama, onSelectOllamaModel, onClearModel, onVideoInterval, onStartVisual, onCancelVisual, onRemoveVisual, onStartTranscription, onCancelTranscription, onRemoveTranscription, onToggleTika }: { report: RecallXPrivacyReport | null; models: RecallXPrivacyModels | null; plugins: RecallXPlugin[]; ollamaPull: RecallXOllamaPull | null; visualJob: RecallXModelJob | null; transcriptionJob: RecallXModelJob | null; loading: boolean; error: string; onRefresh: () => void; onMore: () => void; onForgetFile: (id: number, name: string) => void; onRemoveFolder: (id: string, name: string) => void; onClearHistory: () => void; onReset: () => void; onBackup: () => void; onRestore: () => void; onActivitySettings: (enabled: boolean, retentionDays: number) => void; onRuntimeSettings: (offlineMode: boolean, processingMode: 'balanced' | 'quiet') => void; onDiagnostics: () => void; onInstallPlugin: () => void; onRemovePlugin: (plugin: RecallXPlugin) => void; onRunPluginAction: (plugin: RecallXPlugin, action: RecallXPlugin['actions'][number]) => void; onPullOllama: () => void; onRemoveOllama: (modelName: string) => void; onSelectOllamaModel: (modelName: string) => void; onClearModel: () => void; onVideoInterval: (seconds: number) => void; onStartVisual: () => void; onCancelVisual: () => void; onRemoveVisual: () => void; onStartTranscription: () => void; onCancelTranscription: () => void; onRemoveTranscription: () => void; onToggleTika: (enabled: boolean) => Promise<unknown> }) {
  const [rediscoveryPaused, setRediscoveryPaused] = useState(() => localStorage.getItem('recallx-recommendations-paused') === 'true')
  function updateRediscoveryPreference(paused: boolean) { setRediscoveryPaused(paused); localStorage.setItem('recallx-recommendations-paused', String(paused)) }
  return <><section className="intro-block"><div><p className="page-eyebrow">YOUR DATA, YOUR CONTROL</p><h1>Privacy center</h1><p className="intro-copy">See what RecallX keeps on this computer and remove indexed data whenever you want.</p></div><button className="collection-open" onClick={onRefresh}>Refresh report</button></section>
    {error && <div className="notice error-notice"><AlertCircle size={17} /><span>{error}</span></div>}
    {loading && !report ? <div className="search-empty"><span className="progress-track"><span className="progress-fill" /></span><strong>Reading your local index…</strong></div> : report && <>
      <section className="privacy-stats summary-grid"><div className="summary-card"><span>Files indexed</span><strong>{report.file_count.toLocaleString()}</strong></div><div className="summary-card"><span>Extracted text</span><strong>{report.text_characters.toLocaleString()} chars</strong></div><div className="summary-card"><span>Saved searches</span><strong>{report.saved_searches.toLocaleString()}</strong></div><div className="summary-card"><span>Activity events</span><strong>{report.activity_events.toLocaleString()}</strong></div></section>
      <section className="privacy-section"><header><div><p className="section-kicker">STORED ON THIS DEVICE</p><h2>Indexed folders</h2><p>RecallX stores paths, file details, extracted text, OCR, and search data in its local SQLite index.</p></div></header>{report.folders.length ? report.folders.map(folder => <article className="privacy-folder" key={folder.folder_id}><div><strong>{folder.name}</strong><code>{folder.path}</code><small>{folder.file_count.toLocaleString()} files · {formatBytes(folder.size_bytes)} · {folder.text_characters.toLocaleString()} text characters</small></div><button className="collection-delete" title={`Remove ${folder.name} indexed data`} aria-label={`Remove ${folder.name} indexed data`} onClick={() => onRemoveFolder(folder.folder_id, folder.name)}><Trash2 size={16} /></button></article>) : <p className="section-description">No folders are indexed.</p>}</section>
      <section className="privacy-section"><header><div><p className="section-kicker">FILE INVENTORY · {report.file_count.toLocaleString()} TOTAL</p><h2>What’s searchable</h2><p>Showing each indexed filename, location, format, original size, and extracted text length. Original documents are not copied here.</p></div></header><div className="privacy-file-list">{report.files.map(file => <article key={file.file_id}><span className="privacy-file-main"><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}</small></span><span className="privacy-file-meta">{file.extension} · {formatBytes(file.size_bytes)} · {file.text_characters.toLocaleString()} chars</span><button className="collection-delete" title={`Forget ${file.name} in RecallX`} aria-label={`Forget ${file.name} in RecallX`} onClick={() => onForgetFile(file.file_id, file.name)}><Trash2 size={15} /></button></article>)}</div>{report.offset + report.files.length < report.file_count && <button className="timeline-load-more" onClick={onMore} disabled={loading}>{loading ? 'Loading…' : `Show next ${Math.min(100, report.file_count - report.offset - report.files.length)} files`}</button>}</section>
      <section className="privacy-section privacy-actions-section"><header><div><p className="section-kicker">HISTORY AND RESET</p><h2>Clear local data</h2><p>These actions keep original files untouched. RecallX asks you to confirm before removing indexed folders or resetting the local library.</p></div></header><div className="privacy-action-row"><div><strong>Clear search and activity history</strong><small>Also clears the private Ask Your Files conversation saved in this app.</small></div><button className="collection-open" onClick={onClearHistory}>Clear history</button></div><div className="privacy-action-row danger-row"><div><strong>Reset all RecallX data</strong><small>Remove the index, pinned notes, collections, and local activity. Add folders again to rebuild.</small></div><button className="danger-button" onClick={onReset}>Reset local library</button></div></section>
      <section className="privacy-section"><header><div><p className="section-kicker">BACKUP AND RECOVERY</p><h2>Back up or restore your library</h2><p>Backups contain your local index, extracted text, OCR, notes, saved collections, preferences, and installed search-plugin manifests. Store the backup somewhere private.</p></div></header><div className="privacy-backup-actions"><button className="collection-open" onClick={onBackup}>Create a backup</button><button className="collection-open" onClick={onRestore}>Restore from backup</button></div></section>
      <section className="privacy-section"><header><div><p className="section-kicker">ACTIVITY MEMORY</p><h2>Control activity tracking</h2><p>RecallX only observes changes inside folders you selected. Turn off tracking to stop recording and clear existing activity events.</p></div></header><div className="privacy-activity-controls"><label><input type="checkbox" checked={report.activity_tracking} onChange={event => onActivitySettings(event.target.checked, report.activity_retention_days)} /><span>Record future file changes</span></label><label><span>Keep observed activity</span><select value={report.activity_retention_days} onChange={event => onActivitySettings(report.activity_tracking, Number(event.target.value))}><option value={7}>7 days</option><option value={30}>30 days</option><option value={90}>90 days</option><option value={365}>1 year</option><option value={3650}>10 years</option></select></label></div></section>
      <section className="privacy-section"><header><div><p className="section-kicker">DEVICE AND PERFORMANCE</p><h2>Offline and processing controls</h2><p>Offline mode blocks model downloads and keeps AI features limited to models already installed on this computer. File indexing and keyword search continue to work.</p></div></header><div className="privacy-activity-controls"><label><input type="checkbox" checked={report.offline_mode} onChange={event => onRuntimeSettings(event.target.checked, report.processing_mode)} /><span>Keep AI model access offline</span></label><label><span>Processing mode</span><select value={report.processing_mode} onChange={event => onRuntimeSettings(report.offline_mode, event.target.value as 'balanced' | 'quiet')}><option value="balanced">Balanced · up to 4 CPU threads</option><option value="quiet">Quiet · 1 CPU thread, lighter OCR</option></select></label></div></section>
      <section className="privacy-section"><header><div><p className="section-kicker">SUPPORT</p><h2>Privacy-safe diagnostics</h2><p>Export app health counts and version details for troubleshooting. The file excludes folder paths, filenames, queries, notes, and indexed content.</p></div></header><button className="collection-open" onClick={onDiagnostics}>Export diagnostics JSON</button></section>
      <section className="privacy-section"><header><div><p className="section-kicker">DEVELOPER ECOSYSTEM</p><h2>Local search plugins</h2><p>Install declarative plugin manifests with search shortcuts. Plugins cannot run code, access files directly, or use the network.</p></div><button className="collection-open" onClick={onInstallPlugin}>Install a plugin</button></header>{plugins.length ? <div className="privacy-plugin-list">{plugins.map(plugin => <article key={plugin.id}><div><strong>{plugin.name} <small>v{plugin.version}</small></strong><code>{plugin.id}</code><p>{plugin.description}</p><small>Permission: read-only local search · {plugin.actions.length} actions</small><div className="privacy-plugin-actions">{plugin.actions.map(action => <button className="collection-open" key={action.id} onClick={() => onRunPluginAction(plugin, action)}>{action.label}</button>)}</div></div><button className="collection-delete" title={`Remove ${plugin.name}`} aria-label={`Remove ${plugin.name}`} onClick={() => onRemovePlugin(plugin)}><Trash2 size={16} /></button></article>)}</div> : <p className="section-description">No plugins installed. Choose a trusted JSON manifest to add local search actions.</p>}</section>
      <section className="privacy-section"><header><div><p className="section-kicker">LOCAL AI MODEL</p><h2>Meaning-search model</h2><p>The embedding model stays in this local cache. Removing it also clears the saved vector index; RecallX downloads it again if you rebuild meaning search.</p></div></header><div className="privacy-model-row"><div><strong>{models?.downloaded ? `${models.model_name} · ${formatBytes(models.cache_bytes)}` : `${models?.model_name || 'BAAI/bge-small-en-v1.5'} · not downloaded`}</strong><small>{models?.cache_path || 'Model cache information is unavailable.'} · {models?.semantic_status || 'checking'}</small></div><button className="danger-button" onClick={onClearModel} disabled={!models?.downloaded || models.semantic_status === 'indexing'}>Remove local model</button></div><p className="privacy-model-note">Ollama answer models can be managed in the next section.</p></section>
      <section className="privacy-section"><header><div><p className="section-kicker">OPTIONAL LOCAL AI</p><h2>Search images and video scenes by meaning</h2><p>CLIP searches image contents and sampled video frames. Models download only after confirmation and stay on this computer. Frame sampling is capped per video to limit CPU, memory, and storage use.</p></div></header><div className="privacy-model-row"><div><strong>{models?.visual_model.downloaded ? `${formatBytes(models.visual_model.cache_bytes)} stored · ${models.visual_model.indexed_files}/${models.visual_model.total_files} images · ${models.visual_model.video_indexed_files}/${models.visual_model.video_total_files} videos indexed` : `About ${formatBytes(models?.visual_model.approx_download_bytes || 606000000)} download · ${models?.visual_model.cache_path || 'local app data'}`}</strong><small>{models?.visual_model.image_model || 'CLIP ViT-B/32'} · MIT license · no image uploads</small></div><button className={models?.visual_model.downloaded ? 'danger-button' : 'collection-open'} onClick={models?.visual_model.downloaded ? onRemoveVisual : onStartVisual} disabled={['queued','downloading','indexing','cancelling'].includes(visualJob?.status || '')}>{models?.visual_model.downloaded ? 'Remove models' : 'Enable image and scene search'}</button></div><label className="video-sampling-control"><span>Sample a frame every</span><select aria-label="Video frame sampling interval" value={models?.visual_model.video_interval_seconds || 10} onChange={event => onVideoInterval(Number(event.target.value))}><option value={5}>5 seconds · more detailed</option><option value={10}>10 seconds · balanced</option><option value={15}>15 seconds</option><option value={20}>20 seconds</option><option value={30}>30 seconds</option><option value={60}>1 minute</option><option value={120}>2 minutes · lighter</option></select></label>{visualJob && <div className="ollama-download-status" role="status"><div><strong>{visualJob.status === 'failed' ? 'Image indexing failed' : visualJob.status === 'complete' ? 'Image and scene search ready' : visualJob.phase}</strong><span>{visualJob.error || `${visualJob.indexed_files.toLocaleString()} of ${visualJob.total_files.toLocaleString()} images and videos · ${visualJob.failed_files} skipped · ${formatBytes(visualJob.downloaded_bytes)} downloaded`}</span></div><div className="progress-track"><span className="progress-fill" style={{ width: `${visualJob.total_files ? Math.min(100, visualJob.indexed_files / visualJob.total_files * 100) : 0}%` }} /></div>{['queued','downloading','indexing','cancelling'].includes(visualJob.status) && <button className="quiet-button" onClick={onCancelVisual}>Cancel</button>}</div>}</section>
      <section className="privacy-section"><header><div><p className="section-kicker">OPTIONAL LOCAL AI</p><h2>Transcribe audio and video</h2><p>Build searchable transcripts with multilingual Whisper on your CPU. Transcripts are appended to local search text and removed with this model.</p></div></header><div className="privacy-model-row"><div><strong>{models?.transcription_model.downloaded ? `${formatBytes(models.transcription_model.cache_bytes)} stored · ${models.transcription_model.indexed_files}/${models.transcription_model.total_files} media files transcribed` : `About ${formatBytes(models?.transcription_model.approx_download_bytes || 78200000)} model download · local app data`}</strong><small>{models?.transcription_model.model_name || 'faster-whisper tiny'} · MIT license · {models?.transcription_model.runtime_available ? 'CPU runtime installed' : 'Optional runtime missing from this build'}</small></div><button className={models?.transcription_model.downloaded ? 'danger-button' : 'collection-open'} onClick={models?.transcription_model.downloaded ? onRemoveTranscription : onStartTranscription} disabled={!models?.transcription_model.runtime_available || ['queued','downloading','indexing','cancelling'].includes(transcriptionJob?.status || '')}>{models?.transcription_model.downloaded ? 'Remove transcripts' : 'Enable transcription'}</button></div>{transcriptionJob && <div className="ollama-download-status" role="status"><div><strong>{transcriptionJob.status === 'failed' ? 'Transcription failed' : transcriptionJob.status === 'complete' ? 'Transcripts ready' : transcriptionJob.phase}</strong><span>{transcriptionJob.error || `${transcriptionJob.indexed_files.toLocaleString()} of ${transcriptionJob.total_files.toLocaleString()} media files · ${transcriptionJob.failed_files} skipped · ${formatBytes(transcriptionJob.downloaded_bytes)} downloaded`}</span></div><div className="progress-track"><span className="progress-fill" style={{ width: `${transcriptionJob.total_files ? Math.min(100, transcriptionJob.indexed_files / transcriptionJob.total_files * 100) : 0}%` }} /></div>{['queued','downloading','indexing','cancelling'].includes(transcriptionJob.status) && <button className="quiet-button" onClick={onCancelTranscription}>Cancel</button>}</div>}</section>
      <LegacyOfficeManager status={models?.legacy_office} offlineMode={report.offline_mode} onRefresh={onRefresh} onToggleEnabled={onToggleTika} />
      <OllamaModelManager models={models} report={report} ollamaPull={ollamaPull} onPull={onPullOllama} onRemove={onRemoveOllama} onSelect={onSelectOllamaModel} />
      <section className="privacy-section"><header><div><p className="section-kicker">MEMORY REDISCOVERY</p><h2>Recommendation privacy</h2><p>Recommendations use your indexed text, file dates, saved projects, pins, and observed activity only on this device. They do not require an AI model.</p></div></header><label className="rediscovery-privacy-toggle"><input type="checkbox" checked={!rediscoveryPaused} onChange={event => updateRediscoveryPreference(!event.target.checked)} /><span>Show local memory recommendations</span></label><p className="section-description">{rediscoveryPaused ? 'Recommendations are paused. Your pins, notes, and activity history are unchanged.' : 'You can pause recommendations at any time. Dismissed cards remain hidden on this device.'}</p></section>      <section className="privacy-note"><LockKeyhole size={17} /><div><strong>Privacy limits</strong><p>Files and index stay under your OS user profile and account permissions. The index is not encrypted separately. Offline mode prevents RecallX model downloads; it does not disconnect your computer from the internet. The local meaning model downloads only when you enable semantic indexing; Ask Your Files uses Ollama if installed. Nothing is sent to RecallX servers and telemetry is not enabled.</p></div></section>
      <p className="privacy-db-location">Database: <code>{report.database_path}</code> · {formatBytes(report.database_bytes)}</p>
    </>}</>
}

function StatusPill({ online }: { online: boolean }) {
  return <div className={`service-status ${online ? 'online' : 'offline'}`}><span className="status-dot" />{online ? 'Local scanner ready' : 'Scanner not connected'}</div>
}

function ScanCard({ scan, onCancel }: { scan: RecallXScan; onCancel: () => void }) {
  const running = ['queued', 'scanning', 'cancelling'].includes(scan.status)
  const finished = scan.status === 'complete'
  const statusLabel = scan.status === 'scanning' ? 'In progress' : scan.status === 'queued' ? 'Starting' : scan.status === 'cancelling' ? 'Stopping' : scan.status === 'complete' ? 'Complete' : scan.status === 'cancelled' ? 'Stopped' : 'Needs attention'
  return <section className={`scan-card ${finished ? 'scan-done' : ''}`} aria-live="polite">
    <div className="scan-icon">{finished ? <Check size={19} /> : scan.status === 'error' ? <AlertCircle size={19} /> : <FolderCheck size={19} />}</div>
    <div className="scan-copy"><div className="scan-title-row"><h3>{finished ? 'Folder scan complete' : scan.status === 'error' ? 'Scan needs attention' : 'Scanning your folder'}</h3><span className={`scan-status-text ${scan.status}`}>{statusLabel}</span></div>
      <p>{scan.error || (finished ? `${scan.supported_count.toLocaleString()} supported files are ready to explore.` : `Looking through ${scan.folder_name} and its subfolders. Your files stay where they are.`)}</p>
      {running && <div className="progress-track"><span className="progress-fill" /></div>}
      {running && <span className="scan-count">{scan.files_seen.toLocaleString()} files checked so far</span>}
      {scan.status === 'cancelled' && <span className="scan-count">Scan stopped. You can start it again any time.</span>}
    </div>
    {running && <button className="quiet-button" onClick={onCancel}>Stop scan</button>}
  </section>
}

function ScanResults({ scan, query, onQuery }: { scan: RecallXScan; query: string; onQuery: (value: string) => void }) {
  const visibleFiles = useMemo(() => scan.files.filter(file => `${file.name} ${file.relative_path}`.toLowerCase().includes(query.toLowerCase())), [scan.files, query])
  return <section className="files-section">
    <div className="section-title-row"><div><p className="section-kicker">YOUR FOLDER</p><h2>Files found</h2><p className="section-description">A quick overview of names, formats, sizes, and modified dates.</p></div><span className="file-count-pill">{scan.supported_count.toLocaleString()} supported</span></div>
    <div className="summary-grid">
      <div className="summary-card"><span>Supported files</span><strong>{scan.supported_count.toLocaleString()}</strong></div>
      <div className="summary-card"><span>Space used</span><strong>{formatBytes(scan.total_bytes)}</strong></div>
      <div className="summary-card"><span>Other formats</span><strong>{scan.unsupported_count.toLocaleString()}</strong></div>
    </div>
    {Object.keys(scan.file_types).length > 0 && <div className="type-chips">{Object.entries(scan.file_types).map(([type, count]) => <span key={type}>{type}<b>{count}</b></span>)}</div>}
    <label className="file-filter"><Search size={16} /><input value={query} onChange={event => onQuery(event.target.value)} aria-label="Filter scanned file names" placeholder="Filter by file name or folder" /></label>
    <div className="file-list">{visibleFiles.slice(0, 30).map(file => <article className="file-row" key={file.relative_path}><FileTypeIcon category={file.category} /><span className="file-name"><strong>{file.name}</strong><small>{file.relative_path}</small></span><span className="file-extension">{file.extension}</span><span className="file-size">{formatBytes(file.size_bytes)}</span><span className="file-date">{formatDate(file.modified_at)}</span></article>)}
      {visibleFiles.length === 0 && <div className="empty-files">No file names match “{query}”.</div>}
      {visibleFiles.length > 30 && <p className="list-note">Showing 30 of {visibleFiles.length.toLocaleString()} file previews.</p>}
    </div>
    {(scan.errors_count > 0 || scan.unsupported_count > 0) && <p className="scan-footnote">{scan.unsupported_count > 0 ? `${scan.unsupported_count.toLocaleString()} other file types were skipped.` : ''} {scan.errors_count > 0 ? `${scan.errors_count} items could not be read.` : ''}</p>}
  </section>
}

function AnswerPanel({ answer, loading, query, history, onOpenSource }: { answer: RecallXAnswer | null; loading: boolean; query: string; history: Array<{ role: 'user' | 'assistant'; content: string }>; onOpenSource: (source: RecallXAnswerSource) => void }) {
  const [notesSaved, setNotesSaved] = useState(false)
  const [answerNotes, setAnswerNotes] = useState<Array<{ id: string; created_at: string; markdown: string }>>(() => { try { const value: unknown = JSON.parse(localStorage.getItem('recallx-answer-notes') || '[]'); return Array.isArray(value) ? value.filter(note => note && typeof note.markdown === 'string').slice(0, 50).map((note, index) => ({ id: typeof note.id === 'string' ? note.id : `legacy-${index}-${note.created_at}`, created_at: typeof note.created_at === 'string' ? note.created_at : new Date().toISOString(), markdown: note.markdown })) : [] } catch { return [] } })
  if (!loading && !answer && answerNotes.length === 0) return null
  const extractedActions = answer?.answer.split('\n').map(line => line.trim()).filter(line => /^(?:[-*•]\s|\d+[.)]\s|\[[ xX]\]\s)/.test(line)).map(line => line.replace(/^(?:[-*•]\s|\d+[.)]\s|\[[ xX]\]\s)/, '')) || []
  function exportConversation() {
    if (!answer) return
    const transcript = [...history, { role: 'user' as const, content: query }, { role: 'assistant' as const, content: answer.answer }]
      .map(turn => `## ${turn.role === 'user' ? 'You' : 'RecallX'}\n\n${turn.content}`)
      .join('\n\n')
    const sources = answer.sources.map(source => `[${source.citation}] ${source.name} — ${source.folder_name} / ${source.relative_path}${source.source_references?.length ? ` (${source.source_references.join(', ')})` : ''}`).join('\n')
    const blob = new Blob([`# RecallX conversation\n\n${transcript}\n\n## Sources\n\n${sources || 'No source passages were found.'}\n`], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `recallx-conversation-${new Date().toISOString().slice(0, 10)}.md`
    anchor.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  function saveExtractedNotes() {
    if (!answer) return
    const actionItems = answer.answer.split('\n').map(line => line.trim()).filter(line => /^(?:[-*•]\s|\d+[.)]\s|\[[ xX]\]\s)/.test(line)).map(line => line.replace(/^(?:[-*•]\s|\d+[.)]\s|\[[ xX]\]\s)/, ''))
    const note = `# RecallX notes · ${new Date().toLocaleString()}\n\n## Question\n${query}\n\n## Answer\n${answer.answer}\n${actionItems.length ? `\n## Extracted actions\n${actionItems.map(item => `- [ ] ${item}`).join('\n')}\n` : ''}`
    const next = [{ id: `note-${Date.now()}`, created_at: new Date().toISOString(), markdown: note }, ...answerNotes].slice(0, 50)
    setAnswerNotes(next)
    try { localStorage.setItem('recallx-answer-notes', JSON.stringify(next)) } catch {}
    setNotesSaved(true)
  }
  function updateAnswerNote(id: string, markdown: string) {
    const next = answerNotes.map(note => note.id === id ? { ...note, markdown } : note)
    setAnswerNotes(next)
    try { localStorage.setItem('recallx-answer-notes', JSON.stringify(next)) } catch {}
  }
  function deleteAnswerNote(id: string) {
    const next = answerNotes.filter(note => note.id !== id)
    setAnswerNotes(next)
    try { localStorage.setItem('recallx-answer-notes', JSON.stringify(next)) } catch {}
  }
  return <section className="answer-panel" aria-live="polite">
    <div className="answer-heading"><span className="answer-sparkle"><Sparkles size={18} /></span><div><p className="section-kicker">PRIVATE AI ANSWER</p><h2>{loading ? 'Looking through your files…' : answer ? 'Here’s what I found' : 'Saved answer notes'}</h2></div>{!loading && answer && <button className="collection-open" onClick={exportConversation}><Download size={14} /> Export conversation</button>}<span className="answer-local-pill"><LockKeyhole size={13} /> LOCAL MODEL</span></div>
    {history.length > 0 && <details className="answer-conversation"><summary>Recent follow-up context · {Math.ceil(history.length / 2)} earlier exchange{history.length > 2 ? 's' : ''}</summary><div>{history.map((turn, index) => <p className={`conversation-${turn.role}`} key={`${index}-${turn.content.slice(0, 18)}`}><strong>{turn.role === 'user' ? 'You' : 'RecallX'}:</strong> {turn.content}</p>)}</div></details>}
    {loading ? <><div className="answer-loading"><span className="progress-track"><span className="progress-fill" /></span><span>{answer?.answer ? 'Writing a grounded answer…' : `Reading the best passages for “${query}”`}</span></div>{answer?.answer && <p className="answer-text answer-streaming">{answer.answer}<span className="answer-stream-cursor" aria-hidden="true" /></p>}</> : answer && <>
      <p className="answer-text">{answer.answer}</p>
      <details className="answer-extract-preview"><summary>Extract action items {extractedActions.length ? `· ${extractedActions.length} found` : ''}</summary>{extractedActions.length ? <ul>{extractedActions.map((item, index) => <li key={`${index}-${item}`}>{item}</li>)}</ul> : <p>No explicit checklist items were in this answer. Save the answer as a note to keep its summary and source list.</p>}</details>
      <div className="favorite-actions"><button className="collection-open" onClick={saveExtractedNotes}><Bookmark size={14} /> {notesSaved ? 'Answer notes saved on this device' : 'Save answer notes on this device'}</button></div>
      {answer.sources.length > 0 && <div className="answer-sources"><h3>Sources from your library</h3><div className="answer-source-list">{answer.sources.map(source => <article className="answer-source" key={source.citation}><span className="citation-number">[{source.citation}]</span><div><button className="answer-source-open" onClick={() => onOpenSource(source)}>{source.name}<ArrowRight size={13} /></button><small>{source.folder_name} · {source.relative_path}</small>{source.source_references?.map(reference => <button className="answer-source-reference answer-source-jump" key={reference} onClick={() => onOpenSource(source)}>{reference} · preview passage</button>)}<blockquote>{renderMatchedSnippet(source.snippet)}</blockquote></div></article>)}</div></div>}
      <p className="answer-footnote">Generated on this device with {answer.model_name}. Your passages were not sent to a cloud AI service.</p>
    </>}
    {!loading && answerNotes.length > 0 && <details className="answer-saved-notes"><summary>Saved notes · {answerNotes.length}</summary>{answerNotes.map(note => <article key={note.id}><small>Saved {formatDate(note.created_at)}</small><textarea aria-label="Edit saved answer note" value={note.markdown} maxLength={20000} onChange={event => updateAnswerNote(note.id, event.target.value)} /><div className="favorite-actions"><button className="collection-open" onClick={() => { const blob = new Blob([note.markdown], { type: 'text/markdown;charset=utf-8' }); const url = URL.createObjectURL(blob); const anchor = document.createElement('a'); anchor.href = url; anchor.download = `recallx-note-${note.created_at.slice(0, 10)}.md`; anchor.click(); URL.revokeObjectURL(url) }}><Download size={14} /> Export note</button><button className="clear-filters" onClick={() => deleteAnswerNote(note.id)}>Delete note</button></div></article>)}</details>}
  </section>
}

function renderMatchedSnippet(snippet: string) {
  return snippet.split(/(\[\[.*?\]\])/g).map((part, index) => part.startsWith('[[') && part.endsWith(']]') ? <mark key={index}>{part.slice(2, -2)}</mark> : part)
}

function renderTextDiff(current: string, other: string, side: 'left' | 'right') {
  const otherLines = new Set(other.split(/\r?\n/).map(line => line.trim()).filter(Boolean))
  return current.split(/\r?\n/).map((line, index) => {
    const changed = Boolean(line.trim()) && !otherLines.has(line.trim())
    return <span className={changed ? (side === 'left' ? 'diff-removed' : 'diff-added') : ''} key={`${index}-${line}`}>{changed ? `${side === 'left' ? '−' : '+'} ` : '  '}{line || ' '}\n</span>
  })
}

function CommandPalette({ commands, onClose }: { commands: Array<{ label: string; hint: string; icon: React.ReactNode; run: () => void }>; onClose: () => void }) {
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  const filtered = commands.filter(command => `${command.label} ${command.hint}`.toLocaleLowerCase().includes(query.toLocaleLowerCase().trim()))
  useEffect(() => { input.current?.focus() }, [])
  function choose(index: number) {
    const command = filtered[index]
    if (!command) return
    onClose()
    command.run()
  }
  return <div className="command-palette-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}><section className="command-palette" role="dialog" aria-modal="true" aria-label="Command palette"><label className="command-palette-input"><Command size={18} /><input ref={input} value={query} onChange={event => { setQuery(event.target.value); setActive(0) }} onKeyDown={event => { if (event.key === 'Escape') onClose(); else if (event.key === 'ArrowDown') { event.preventDefault(); setActive(value => Math.min(value + 1, filtered.length - 1)) } else if (event.key === 'ArrowUp') { event.preventDefault(); setActive(value => Math.max(0, value - 1)) } else if (event.key === 'Enter') { event.preventDefault(); choose(active) } }} placeholder="Search commands…" aria-label="Search commands" /><kbd>ESC</kbd></label><div className="command-palette-list" role="listbox" aria-label="Commands">{filtered.length ? filtered.map((item, index) => <button key={item.label} role="option" aria-selected={index === active} className={index === active ? 'command-palette-item active' : 'command-palette-item'} onMouseEnter={() => setActive(index)} onClick={() => choose(index)}><span className="command-palette-icon">{item.icon}</span><span><strong>{item.label}</strong><small>{item.hint}</small></span><ArrowRight size={15} /></button>) : <p className="command-palette-empty">No matching commands. Try “search” or “settings”.</p>}</div><footer><span>Navigate <kbd>↑</kbd> <kbd>↓</kbd></span><span>Open <kbd>↵</kbd></span><span>Close <kbd>esc</kbd></span></footer></section></div>
}

function SearchResults({ results, loading, query, hasSearched, onPreview, onFeedback, previewingFileId, selectedFileIds, onToggleSelection, onSelectAll, onSearchWithinSelected, isLimited, onClearFileLimit, favoriteIds, onToggleFavorite, viewMode, onViewMode }: { results: RecallXSearchResult[]; query: string; hasSearched: boolean; loading: boolean; onPreview: (result: RecallXSearchResult) => void; onFeedback: (fileId: number, rating: -1 | 1) => void; previewingFileId: number; selectedFileIds: number[]; onToggleSelection: (fileId: number) => void; onSelectAll: (fileIds: number[]) => void; onSearchWithinSelected: () => void; isLimited: boolean; onClearFileLimit: () => void; favoriteIds: number[]; onToggleFavorite: (fileId: number) => void; viewMode: 'list' | 'grid'; onViewMode: (mode: 'list' | 'grid') => void }) {
  if (loading) return <div className="search-empty"><span className="progress-track"><span className="progress-fill" /></span><strong>Searching your local index…</strong></div>
  if (!hasSearched) return <div className="search-empty"><Search size={22} /><strong>Search what you remember</strong><span>RecallX searches file names, folders, and text extracted on this device.</span></div>
  if (!results.length) return <div className="search-empty"><Search size={22} /><strong>No files match these filters</strong><span>Try another phrase or broaden your folder and file type filters.</span></div>
  const allVisibleSelected = results.every(result => selectedFileIds.includes(result.file_id))
  return <section className="files-section search-results-section">
    <div className="section-title-row"><div><p className="section-kicker">YOUR LOCAL LIBRARY</p><h2>Search results</h2><p className="section-description">{results[0]?.fuzzy_match ? <>No exact match for <strong className="query-highlight">“{query}”</strong>. Closest indexed terms: <strong className="query-highlight">{results[0].query_suggestion}</strong>.</> : query.trim() ? <>Showing {results.length} {results.length === 1 ? 'match' : 'matches'} for <strong className="query-highlight">“{query}”</strong>.</> : <>Showing {results.length} files matching your filters.</>}</p></div><div className="search-results-actions"><div className="result-view-toggle" role="group" aria-label="Search result layout"><button type="button" aria-label="List view" title="List view" aria-pressed={viewMode === 'list'} className={viewMode === 'list' ? 'active' : ''} onClick={() => onViewMode('list')}><List size={15} /></button><button type="button" aria-label="Grid view" title="Grid view" aria-pressed={viewMode === 'grid'} className={viewMode === 'grid' ? 'active' : ''} onClick={() => onViewMode('grid')}><Grid2X2 size={15} /></button></div><label className="select-results-label"><input type="checkbox" checked={allVisibleSelected} onChange={() => onSelectAll(allVisibleSelected ? selectedFileIds.filter(id => !results.some(result => result.file_id === id)) : [...new Set([...selectedFileIds, ...results.map(result => result.file_id)])].slice(-100))} /> Select visible</label>{selectedFileIds.length > 0 && <button className="collection-open" onClick={onSearchWithinSelected}>Search within selected ({selectedFileIds.length})</button>}{isLimited && <button className="clear-filters" onClick={onClearFileLimit}>Search all files</button>}{selectedFileIds.length > 0 && results.some(result => selectedFileIds.includes(result.file_id)) && <button className="clear-filters" onClick={() => onSelectAll([])}>Clear selection</button>}</div></div>
    <div className={`search-result-list ${viewMode === 'grid' ? 'grid-view' : ''}`}>{results.map(result => <article className="search-result" key={result.file_id}>
      <input className="search-result-select" type="checkbox" checked={selectedFileIds.includes(result.file_id)} onChange={() => onToggleSelection(result.file_id)} aria-label={`Select ${result.name} for search`} />
      <FileTypeIcon category={result.category} fileId={result.file_id} withThumbnail={viewMode === 'grid'} />
      <div className="search-result-copy"><div className="search-result-title"><strong>{result.name}</strong><span>{result.extension}</span>{result.match_type && <span className="match-badge">{result.match_type === 'visual' ? 'Visual match' : result.match_type === 'both' ? 'Keyword + meaning' : result.match_type === 'meaning' ? 'Meaning match' : 'Keyword match'}</span>}{result.fuzzy_match && <span className="match-badge">Closest spelling</span>}{result.ocr_lines.length > 0 && <span className="ocr-badge">OCR · {result.ocr_lines.length} lines{result.ocr_lines.some(line => line.page_number) ? ` · p. ${[...new Set(result.ocr_lines.map(line => line.page_number).filter(Boolean))].join(', ')}` : ''}</span>}</div><p>{result.folder_name} · {result.relative_path}</p>{result.source_references?.length ? <div className="source-reference-list"><Bookmark size={12} />{result.source_references.join(' · ')}</div> : null}<blockquote>{renderMatchedSnippet(result.snippet)}</blockquote><details className="match-explanation"><summary>Why this matched</summary><ul>{(result.match_reasons?.length ? result.match_reasons : [result.match_type === 'meaning' ? 'Related to your query by meaning' : 'Matched your search terms']).map(reason => <li key={reason}>{reason}</li>)}</ul></details><div className="search-feedback" aria-label="Rate this result"><span>Was this useful?</span><button type="button" aria-label="Mark result helpful" aria-pressed={result.feedback_rating === 1} onClick={() => onFeedback(result.file_id, 1)}><ThumbsUp size={13} /></button><button type="button" aria-label="Mark result not helpful" aria-pressed={result.feedback_rating === -1} onClick={() => onFeedback(result.file_id, -1)}><ThumbsDown size={13} /></button></div></div>
      <button className="preview-button" onClick={() => onPreview(result)} disabled={previewingFileId === result.file_id}><Eye size={15} /><span>{previewingFileId === result.file_id ? 'Opening…' : 'Preview'}</span></button>
      <button className={`favorite-toggle ${favoriteIds.includes(result.file_id) ? 'is-favorite' : ''}`} title={favoriteIds.includes(result.file_id) ? 'Unpin memory' : 'Pin memory'} aria-label={favoriteIds.includes(result.file_id) ? `Unpin ${result.name}` : `Pin ${result.name}`} aria-pressed={favoriteIds.includes(result.file_id)} onClick={() => onToggleFavorite(result.file_id)}><Bookmark size={16} /></button>
      <span className="file-date">{formatDate(result.modified_at)}</span>
    </article>)}</div>
  </section>
}

function ScreenshotPreview({ result, imageUrl, query, onClose, similarResults, similarLoading, similarSearched, similarError, onFindSimilar, onOpenSimilar }: { result: RecallXSearchResult; imageUrl: string; query: string; onClose: () => void; similarResults: RecallXSearchResult[]; similarLoading: boolean; similarSearched: boolean; similarError: string; onFindSimilar: () => void; onOpenSimilar: (result: RecallXSearchResult) => void }) {
  const [zoom, setZoom] = useState(1)
  const words = query.toLocaleLowerCase().match(/[\p{L}\p{N}]+/gu) || []
  const confidentLines = result.ocr_lines.filter(line => line.confidence >= 0.5 && (!words.length || words.some(word => line.text.toLocaleLowerCase().includes(word))))
  return <div className="preview-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}>
    <section className="preview-dialog" role="dialog" aria-modal="true" aria-labelledby="preview-title">
      <header className="preview-header"><div><p className="section-kicker">SCREENSHOT MEMORY</p><h2 id="preview-title">{result.name}</h2><p>{result.folder_name} · {result.relative_path}</p></div><button onClick={onClose} aria-label="Close image preview"><X size={19} /></button></header>
      <div className="preview-stage"><div className="media-preview-toolbar"><button onClick={() => setZoom(value => Math.max(.5, value - .25))} aria-label="Zoom out">−</button><span>{Math.round(zoom * 100)}%</span><button onClick={() => setZoom(value => Math.min(3, value + .25))} aria-label="Zoom in">+</button></div><div className="preview-image-wrap" style={{ transform: `scale(${zoom})`, transformOrigin: 'center' }}><img src={imageUrl} alt={`Preview of ${result.name}`} />{confidentLines.map((line, index) => <span key={`${line.text}-${index}`} className="ocr-highlight-box" style={{ left: `${line.box[0] * 100}%`, top: `${line.box[1] * 100}%`, width: `${line.box[2] * 100}%`, height: `${line.box[3] * 100}%` }} title={`${line.text} · ${Math.round(line.confidence * 100)}% confidence`} />)}</div></div>
      {result.ocr_lines.length > 0 && <section className="ocr-preview-transcript" aria-label="Recognized text"><strong>Recognized text</strong><small>Select any text below and copy it.</small><div>{result.ocr_lines.map((line, index) => <span key={`${index}-${line.text}`}>{line.text} </span>)}</div></section>}
      <section className="visual-similar-panel"><div className="visual-similar-heading"><div><p className="section-kicker">VISUAL MEMORY</p><h3>Images that look like this</h3></div><button className="collection-open" onClick={onFindSimilar} disabled={similarLoading}><FileImage size={14} />{similarLoading ? 'Comparing…' : similarSearched ? 'Search again' : 'Find similar'}</button></div>{similarError && <p className="visual-search-error">{similarError}</p>}{similarResults.length > 0 ? <div className="visual-match-list">{similarResults.map(match => <button className="visual-match-card" key={match.file_id} onClick={() => onOpenSimilar(match)}><FileImage size={16} /><span><strong>{match.name}</strong><small>{match.folder_name} · {match.relative_path}</small></span><b>{Math.round((match.score || 0) * 100)}% similar</b></button>)}</div> : similarSearched && !similarLoading && !similarError ? <p className="visual-search-empty">No close matches. Re-scan image folders to add them to visual search.</p> : <p className="visual-search-hint">RecallX compares broad image layout and contrast locally. Your images stay on this device.</p>}</section>
      <footer className="preview-footer"><span><strong>{result.ocr_lines.length}</strong> recognized text {result.ocr_lines.length === 1 ? 'line' : 'lines'}{confidentLines.length > 0 && words.length > 0 ? ' · matching regions highlighted' : ''}</span><span>{result.ocr_lines.length ? `${Math.round(result.ocr_lines.reduce((sum, line) => sum + line.confidence, 0) / result.ocr_lines.length * 100)}% average confidence` : 'No text found in this image'}</span></footer>
    </section>
  </div>
}

function UniversalPreview({ result, preview, query, onClose, onCopy }: { result: RecallXSearchResult; preview: RecallXFilePreview; query: string; onClose: () => void; onCopy: () => void }) {
  const pages = preview.pages?.length ? preview.pages : []
  const sourceReference = result.source_references?.[0] || ''
  const sourcePage = sourceReference.match(/(?:Page|Slide|Sheet) (\d+)/i)?.[1]
  const sourceFrame = sourceReference.match(/Frame at ([0-9:]+)/i)?.[1]
  const initialFrame = sourceFrame ? Math.max(0, pages.findIndex(value => value.startsWith(`[Frame at ${sourceFrame}]`))) : -1
  const [page, setPage] = useState(Math.max(0, Math.min(pages.length - 1, initialFrame >= 0 ? initialFrame : Number(sourcePage || 1) - 1)))
  const [zoom, setZoom] = useState(1)
  const textStageRef = useRef<HTMLDivElement>(null)
  const videoRef = useRef<HTMLVideoElement>(null)
  const audioRef = useRef<HTMLAudioElement>(null)
  const transcriptSegments = preview.transcript?.segments || []
  const seekTranscript = (seconds: number) => {
    const player = preview.kind === 'video' ? videoRef.current : audioRef.current
    if (player) { player.currentTime = Math.max(0, seconds); void player.play().catch(() => {}) }
  }
  const timestampLabel = (seconds: number) => {
    const safe = Math.max(0, Math.floor(seconds))
    return `${String(Math.floor(safe / 60)).padStart(2, '0')}:${String(safe % 60).padStart(2, '0')}`
  }
  const text = pages.length ? pages[page] || '' : preview.text || ''
  const queryTerms = (query.match(/[\p{L}\p{N}]{3,}/gu) || []).slice(0, 8)
  const lines = text.split('\n')
  const isCode = result.category === 'Code' || ['PY', 'JS', 'TS', 'JSX', 'TSX', 'JSON', 'XML', 'HTML', 'CSS', 'C', 'CPP', 'JAVA'].includes(result.extension)
  const markdown = result.extension === 'MD'
  const tabular = result.category === 'Spreadsheet' && ['CSV', 'XLSX'].includes(result.extension)
  const tableRows = tabular ? lines.filter(line => !/^\[Sheet \d+\]$/.test(line)).slice(0, 500).map(line => line.split('\t')) : []
  const tableColumns = Math.min(32, Math.max(0, ...tableRows.map(row => row.length)))
  const sectionName = result.extension === 'PPTX' ? 'Slide' : result.extension === 'XLSX' ? 'Sheet' : ['MP4', 'WEBM', 'MOV', 'MKV', 'AVI'].includes(result.extension) ? 'Frame' : 'Page'
  const title = preview.kind === 'document' ? 'DOCUMENT PREVIEW' : preview.kind === 'image' ? 'IMAGE PREVIEW' : preview.kind === 'video' ? 'VIDEO PREVIEW' : 'AUDIO PREVIEW'
  useEffect(() => {
    if (!queryTerms.length || preview.kind !== 'document') return
    const frame = window.requestAnimationFrame(() => textStageRef.current?.querySelector('mark')?.scrollIntoView({ block: 'center', behavior: 'smooth' }))
    return () => window.cancelAnimationFrame(frame)
  }, [page, query, preview.kind])
  useEffect(() => {
    const stamp = pages[page]?.match(/^\[Frame at (\d+):(\d+)\]/)
    if (preview.kind === 'video' && stamp && videoRef.current) videoRef.current.currentTime = Number(stamp[1]) * 60 + Number(stamp[2])
  }, [page, preview.kind, preview.dataUrl, pages])
  const highlighted = (value: string) => {
    if (!queryTerms.length) return value
    const pattern = new RegExp(`(${queryTerms.map(term => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'ig')
    return value.split(pattern).map((part, index) => queryTerms.some(term => part.toLocaleLowerCase() === term.toLocaleLowerCase()) ? <mark key={index}>{part}</mark> : part)
  }
  const renderText = () => {
    if (isCode) return <pre className="universal-code">{lines.map((line, index) => { const tokens = line.split(/("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|\/\/.*|\/\*.*?\*\/|#.*|\b(?:async|await|break|case|catch|class|const|continue|def|else|elif|export|extends|false|finally|for|from|function|if|import|in|interface|let|new|not|null|or|pass|private|public|return|static|switch|this|throw|true|try|type|var|void|while|yield)\b|\b\d+(?:\.\d+)?\b)/g).filter(Boolean); return <span className="code-line" key={index}><i>{index + 1}</i><code>{tokens.map((token, tokenIndex) => { const kind = /^(?:"|'|`)/.test(token) ? 'string' : /^(?:\/\/|\/\*|#)/.test(token) ? 'comment' : /^\d/.test(token) ? 'number' : /^(?:async|await|break|case|catch|class|const|continue|def|else|elif|export|extends|false|finally|for|from|function|if|import|in|interface|let|new|not|null|or|pass|private|public|return|static|switch|this|throw|true|try|type|var|void|while|yield)$/.test(token) ? 'keyword' : ''; return kind ? <span className={`code-token ${kind}`} key={tokenIndex}>{highlighted(token)}</span> : <span key={tokenIndex}>{highlighted(token)}</span> })}</code></span> })}</pre>
    if (tabular) return tableRows.length ? <div className="preview-table-wrap"><table className="preview-data-table"><thead><tr>{Array.from({ length: tableColumns }, (_, index) => <th key={index}>{tableRows[0]?.[index] || `Column ${index + 1}`}</th>)}</tr></thead><tbody>{tableRows.slice(1).map((row, rowIndex) => <tr key={rowIndex}>{Array.from({ length: tableColumns }, (_, index) => <td key={index}>{highlighted(row[index] || '')}</td>)}</tr>)}</tbody></table>{lines.length > 500 && <p className="list-note">Showing the first 500 rows for preview speed.</p>}</div> : <div className="search-empty"><FileSpreadsheet size={22} /><strong>No table data to preview</strong><span>Re-scan this spreadsheet folder to refresh its structured preview.</span></div>
    if (markdown) return <div className="universal-markdown">{lines.map((line, index) => {
      const heading = line.match(/^(#{1,4})\s+(.+)$/)
      if (heading) { const Tag = `h${heading[1].length + 1}` as 'h2' | 'h3' | 'h4' | 'h5'; return <Tag key={index}>{highlighted(heading[2])}</Tag> }
      if (/^\s*[-*+]\s+/.test(line)) return <p className="markdown-list-item" key={index}>• {highlighted(line.replace(/^\s*[-*+]\s+/, ''))}</p>
      if (!line.trim()) return <div className="markdown-space" key={index} />
      return <p key={index}>{highlighted(line)}</p>
    })}</div>
    return <pre className="universal-text">{lines.map((line, index) => <span className="document-line" key={index}>{highlighted(line)}{'\n'}</span>)}</pre>
  }
  return <div className="preview-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}>
    <section className="preview-dialog universal-preview-dialog" role="dialog" aria-modal="true" aria-labelledby="universal-preview-title">
      <header className="preview-header"><div><p className="section-kicker">{title}</p><h2 id="universal-preview-title">{result.name}</h2><p>{result.folder_name} · {result.relative_path}</p></div><button onClick={onClose} aria-label="Close preview"><X size={19} /></button></header>
      {preview.kind === 'image' && preview.dataUrl ? <div className="preview-stage universal-media-stage"><div className="media-preview-toolbar"><button onClick={() => setZoom(value => Math.max(.5, value - .25))} aria-label="Zoom out">−</button><span>{Math.round(zoom * 100)}%</span><button onClick={() => setZoom(value => Math.min(3, value + .25))} aria-label="Zoom in">+</button></div><img className="universal-image" src={preview.dataUrl} alt={`Preview of ${result.name}`} style={{ transform: `scale(${zoom})` }} /></div>
        : preview.kind === 'video' && preview.dataUrl ? <><div className="preview-stage universal-media-stage"><video ref={videoRef} className="universal-video" src={preview.dataUrl} controls playsInline onLoadedMetadata={event => { if (sourceFrame) { const [minutes, seconds] = sourceFrame.split(String.fromCharCode(58)).map(Number); event.currentTarget.currentTime = minutes * 60 + seconds } }} /></div>{pages.length > 0 && <section className="video-transcript"><h3>On-screen text · {pages.length} sampled frames</h3><p>RecallX checks one frame every 10 seconds. Select a timestamp to jump the video there.</p>{pages.map((frameText, index) => { const stamp = frameText.match(/^\[Frame at ([0-9:]+)\]/)?.[1] || `Frame ${index + 1}`; return <button className={index === page ? 'active' : ''} key={`${stamp}-${index}`} onClick={() => setPage(index)}><time>{stamp}</time><span>{frameText.replace(/^\[Frame at [0-9:]+\]\n?/, '')}</span></button> })}</section>}{transcriptSegments.length > 0 && <section className="video-transcript audio-transcript"><h3>Spoken words{preview.transcript?.language ? ` · ${preview.transcript.language.toUpperCase()}` : ''}</h3><p>Select a line to seek the video to that moment.</p>{transcriptSegments.map((segment, index) => <button key={`${segment.start}-${index}`} onClick={() => seekTranscript(segment.start)}><time>{timestampLabel(segment.start)}</time><span>{segment.text}</span></button>)}</section>}</>
        : preview.kind === 'audio' && preview.dataUrl ? <><div className="preview-stage universal-media-stage"><div className="audio-preview-card"><div className="audio-preview-icon"><FileText size={24} /></div><strong>{result.name}</strong><audio ref={audioRef} src={preview.dataUrl} controls /></div></div>{transcriptSegments.length > 0 && <section className="video-transcript audio-transcript"><h3>Transcript{preview.transcript?.language ? ` · ${preview.transcript.language.toUpperCase()}` : ''}</h3><p>Select a line to seek the audio to that moment.</p>{transcriptSegments.map((segment, index) => <button key={`${segment.start}-${index}`} onClick={() => seekTranscript(segment.start)}><time>{timestampLabel(segment.start)}</time><span>{segment.text}</span></button>)}</section>}</>
        : <>
          {pages.length > 1 && <nav className="preview-page-nav" aria-label={`${sectionName} navigation`}><button onClick={() => setPage(value => Math.max(0, value - 1))} disabled={page === 0}>Previous {sectionName.toLowerCase()}</button><span>{sectionName} {page + 1} of {pages.length}</span><button onClick={() => setPage(value => Math.min(pages.length - 1, value + 1))} disabled={page === pages.length - 1}>Next {sectionName.toLowerCase()}</button></nav>}
          <div className="preview-stage universal-text-stage" ref={textStageRef} key={page}>{text ? renderText() : <div className="search-empty"><FileText size={22} /><strong>Preview text isn’t available</strong><span>RecallX couldn’t extract readable text from this file. You can still open the original file.</span></div>}</div>
        </>}
      <footer className="preview-footer universal-preview-footer"><span>{preview.truncated ? 'Preview shortened for performance.' : pages.length ? `${pages.length} ${result.extension === 'PPTX' ? 'slides' : result.extension === 'XLSX' ? 'sheets' : ['MP4', 'WEBM', 'MOV', 'MKV', 'AVI'].includes(result.extension) ? 'sampled frames' : 'PDF pages'} · matching terms highlighted` : `${result.extension} · matching terms highlighted`}</span><button className="collection-open" onClick={onCopy}><Copy size={14} /> Copy extracted text</button></footer>
    </section>
  </div>
}

function FileTypeIcon({ category, fileId, withThumbnail = false }: { category: string; fileId?: number; withThumbnail?: boolean }) {
  const [thumbnail, setThumbnail] = useState<string | null>(null)
  const [thumbnailFailed, setThumbnailFailed] = useState(false)
  useEffect(() => {
    if (!withThumbnail || !fileId || !window.recallx) { setThumbnail(null); return }
    let alive = true
    void window.recallx.getFileThumbnail(fileId).then(value => { if (alive) setThumbnail(value) }).catch(() => { if (alive) setThumbnailFailed(true) })
    return () => { alive = false }
  }, [fileId, withThumbnail])
  const Icon = category === 'Image' ? FileImage : category === 'Spreadsheet' ? FileSpreadsheet : category === 'Code' ? FileCode2 : category === 'Archive' ? FileArchive : FileText
  return <span className={`file-type-icon type-${category.toLowerCase()} ${thumbnail ? 'has-thumbnail' : ''}`} title={thumbnailFailed ? 'Thumbnail preview unavailable' : undefined}>{thumbnail ? <img src={thumbnail} alt="" loading="lazy" /> : <Icon size={17} />}</span>
}

type DiscoverTab = 'screenshots' | 'graph' | 'projects' | 'activity' | 'versions' | 'declutter' | 'rediscovery' | 'favorites'
type DiscoveryResult = { payload: unknown; loading: boolean; error: string }

function DeclutterCandidateReview({ files, onOpenFile, onTrash }: { files: RecallXExploreFile[]; onOpenFile: (fileId: number) => void; onTrash: (fileId: number) => Promise<RecallXCleanupRecord | false> }) {
  const [category, setCategory] = useState('all')
  const [sort, setSort] = useState<'largest' | 'oldest' | 'name'>('largest')
  const [selected, setSelected] = useState<number[]>([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const categories = [...new Set(files.map(file => file.category).filter(Boolean))].sort()
  const candidates = files.filter(file => category === 'all' || file.category === category).slice().sort((left, right) => {
    if (sort === 'name') return left.name.localeCompare(right.name)
    if (sort === 'oldest') return Date.parse(left.modified_at) - Date.parse(right.modified_at)
    return (right.size_bytes || 0) - (left.size_bytes || 0)
  })
  async function reviewSelected() {
    setBusy(true); setMessage('')
    let moved = 0; let cancelled = false; let failed = 0
    const remaining = [...selected]
    for (const fileId of selected) {
      try {
        const result = await onTrash(fileId)
        if (!result) { cancelled = true; break }
        moved += 1
        remaining.splice(remaining.indexOf(fileId), 1)
      } catch { failed += 1 }
    }
    setSelected(remaining)
    setMessage(`${moved} file${moved === 1 ? '' : 's'} moved to Recycle Bin${failed ? ` · ${failed} could not be moved` : ''}${cancelled ? ' · remaining selections were left untouched' : ''}.`)
    setBusy(false)
  }
  return <section className="version-groups"><header className="cleanup-history-heading"><div><h3>Large or forgotten files</h3><p>Choose candidates, then review each native confirmation separately. RecallX only uses the Recycle Bin.</p></div><div className="graph-controls"><label><span>Category</span><select aria-label="Filter cleanup candidates by category" value={category} onChange={event => setCategory(event.target.value)}><option value="all">All categories</option>{categories.map(item => <option key={item} value={item}>{item}</option>)}</select></label><label><span>Sort</span><select aria-label="Sort cleanup candidates" value={sort} onChange={event => setSort(event.target.value as typeof sort)}><option value="largest">Largest first</option><option value="oldest">Oldest first</option><option value="name">Name</option></select></label></div></header>
    {selected.length > 0 && <div className="favorite-actions"><span>{selected.length} selected · estimate {formatBytes(candidates.filter(file => selected.includes(file.file_id)).reduce((total, file) => total + (file.size_bytes || 0), 0))}</span><button className="collection-open" disabled={busy} onClick={() => void reviewSelected()}>{busy ? 'Reviewing…' : 'Review selected files'}</button><button className="clear-filters" onClick={() => setSelected([])}>Clear selection</button></div>}
    {message && <p className="section-description" role="status">{message}</p>}
    {candidates.length ? candidates.slice(0, 100).map(file => <article className="version-group" key={file.file_id}><div className="declutter-file"><label className="declutter-select"><input type="checkbox" aria-label={`Select ${file.name} for cleanup review`} checked={selected.includes(file.file_id)} onChange={event => setSelected(current => event.target.checked ? [...new Set([...current, file.file_id])] : current.filter(id => id !== file.file_id))} /></label><button onClick={() => onOpenFile(file.file_id)}><FileText size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path} · {file.category} · {formatDate(file.modified_at)}</small></span></button><span>{formatBytes(file.size_bytes || 0)}</span><button className="collection-delete" title="Move to Windows Recycle Bin" aria-label={`Move ${file.name} to Recycle Bin`} onClick={() => void onTrash(file.file_id)}><Trash2 size={16} /></button></div></article>) : <div className="search-empty"><Check size={22} /><strong>No cleanup candidates right now</strong><span>RecallX will surface large files and older items from Downloads here.</span></div>}</section>
}

function ManagedImportPanel() {
  const [imports, setImports] = useState<RecallXManagedImport[]>([])
  const [preview, setPreview] = useState<RecallXImportPreview | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  async function refresh() { try { setImports(await window.recallx?.listImports() || []) } catch (reason) { setError(reason instanceof Error ? reason.message : 'Import history could not be loaded.') } }
  useEffect(() => { void refresh(); const timer = window.setInterval(() => void refresh(), 1800); return () => window.clearInterval(timer) }, [])
  async function choose(kind: 'bookmarks' | 'email') {
    setError(''); setNotice(''); setBusy(true)
    try { const path = await window.recallx?.selectImportSource(kind); if (path) setPreview(await window.recallx!.previewImport({ kind, path })) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The source could not be previewed safely.') }
    finally { setBusy(false) }
  }
  async function confirm() {
    if (!preview) return
    setError(''); setBusy(true)
    try { const result = await window.recallx?.confirmImport(preview.preview_id); setNotice(result?.duplicate ? 'This exact source has already been imported.' : `Import started. ${result?.skipped_duplicates || 0} duplicate records were skipped.`); setPreview(null); await refresh() }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The import could not be started.') }
    finally { setBusy(false) }
  }
  async function remove(item: RecallXManagedImport) { try { if (await window.recallx?.removeImport(item.id, item.source_name)) { setNotice('Imported collection removed from RecallX.'); await refresh() } } catch (reason) { setError(reason instanceof Error ? reason.message : 'The collection could not be removed.') } }
  async function cancel(item: RecallXManagedImport) { try { if (item.scan_id) await window.recallx?.cancelScan(item.scan_id); await refresh() } catch (reason) { setError(reason instanceof Error ? reason.message : 'Indexing could not be cancelled.') } }
  return <section className="managed-import-panel"><header><div><p className="section-kicker">YOUR PERSONAL ARCHIVE</p><h3>Import bookmarks and email</h3><p>Choose an exported bookmarks file, EML message, or MBOX mailbox. RecallX never reads browser profiles or opens bookmark links.</p></div></header><div className="managed-import-actions"><button className="collection-open" disabled={busy} onClick={() => void choose('bookmarks')}>Choose bookmark export</button><button className="collection-open" disabled={busy} onClick={() => void choose('email')}>Choose EML or MBOX</button>{busy && <span role="status">Preparing secure preview…</span>}</div>{error && <p className="managed-import-error" role="alert">{error}</p>}{notice && <p className="managed-import-notice" role="status">{notice}</p>}{preview && <div className="managed-import-preview"><div><strong>Preview: {preview.source_name}</strong><small>{preview.record_count.toLocaleString()} records · {(preview.source_size / 1024 / 1024).toFixed(2)} MB · {preview.duplicate_records} duplicates{preview.duplicate_source ? ' · this exact source was already imported' : ''}</small></div><div className="managed-import-records">{preview.records.slice(0, 12).map((record, index) => <article key={`${index}-${record.url || record.subject || record.title}`}><strong>{record.title || record.subject || '(No subject)'}</strong><small>{record.kind === 'bookmark' ? `${record.folder || 'Bookmarks'} · ${record.url}` : `${record.sender || 'Unknown sender'} · ${record.date || ''}`}</small>{record.kind === 'email' && <p>{(record.content || '').slice(0, 240)}</p>}</article>)}{preview.record_count > preview.records.length && <small>Showing first {preview.records.length} records. All records are included when confirmed.</small>}</div><div className="favorite-actions"><button className="collection-open" disabled={busy || preview.duplicate_source} onClick={() => void confirm()}>{busy ? 'Importing…' : 'Confirm import'}</button><button className="clear-filters" disabled={busy} onClick={() => setPreview(null)}>Cancel preview</button></div></div>}<div className="managed-import-history"><strong>Import history</strong>{imports.length ? imports.map(item => <article key={item.id}><div><strong>{item.source_name}</strong><small>{item.kind === 'bookmarks' ? 'Bookmarks' : 'Email'} · {item.indexed}/{item.record_count} indexed · {item.status}{item.error ? ` · ${item.error}` : ''}</small>{item.status === 'scanning' || item.status === 'queued' || item.status === 'cancelling' ? <progress max="100" value={item.progress} aria-label={`Indexing ${item.source_name}`} /> : null}</div><div>{['queued', 'scanning', 'cancelling'].includes(item.status) && <button className="clear-filters" onClick={() => void cancel(item)}>Cancel indexing</button>}<button className="collection-delete" aria-label={`Remove imported collection ${item.source_name}`} onClick={() => void remove(item)}>Remove</button></div></article>) : <p>No imports yet.</p>}</div></section>
}

function DiscoverWorkspace({ tab, payload, loading, error, annotations, onTab, onRefresh, onOpenFile, onReopenSession, onSearchScreenshots, onTrash, onOpenRecycleBin, onAnnotate }: { tab: DiscoverTab; payload: unknown; loading: boolean; error: string; annotations: RecallXAnnotation[]; onTab: (tab: DiscoverTab) => void; onRefresh: () => void; onOpenFile: (fileId: number) => void; onReopenSession: (fileIds: number[]) => void; onSearchScreenshots: () => void; onTrash: (fileId: number) => Promise<RecallXCleanupRecord | false>; onOpenRecycleBin: () => void; onAnnotate: (fileId: number, annotation: Pick<RecallXAnnotation, 'pinned' | 'tags' | 'note'>) => void }) {
  const [compareData, setCompareData] = useState<{ files: RecallXExploreFile[]; texts: [string, string] } | null>(null)
  const [compareLoading, setCompareLoading] = useState(false)
  const [graphFolderFilter, setGraphFolderFilter] = useState('')
  const [graphTopicFilter, setGraphTopicFilter] = useState('')
  const [graphZoom, setGraphZoom] = useState(1)
  const [graphPeriod, setGraphPeriod] = useState<'all' | '30' | '365'>('all')
  const [graphPan, setGraphPan] = useState({ x: 0, y: 0 })
  const graphDrag = useRef<{ pointerId: number; x: number; y: number; panX: number; panY: number } | null>(null)
  const [screenshotFilter, setScreenshotFilter] = useState<'all' | 'saved'>('all')
  const [savedProjects, setSavedProjects] = useState<RecallXSavedProject[]>(() => { try { const value: unknown = JSON.parse(localStorage.getItem('recallx-saved-projects') || '[]'); return Array.isArray(value) ? value.filter(item => item && typeof item.id === 'string' && typeof item.name === 'string' && Array.isArray(item.members)) : [] } catch { return [] } })
  function persistSavedProjects(next: typeof savedProjects) {
    setSavedProjects(next)
    localStorage.setItem('recallx-saved-projects', JSON.stringify(next))
    void window.recallx?.saveCuratedProjects(next).then(saved => {
      if (localStorage.getItem('recallx-saved-projects') !== JSON.stringify(next)) return
      setSavedProjects(saved)
      localStorage.setItem('recallx-saved-projects', JSON.stringify(saved))
    }).catch(() => undefined)
  }
  useEffect(() => {
    let active = true
    void window.recallx?.getCuratedProjects().then(remote => {
      if (!active || !Array.isArray(remote)) return
      const migrated = localStorage.getItem('recallx-saved-projects-synced') !== 'true'
      const local: RecallXSavedProject[] = JSON.parse(localStorage.getItem('recallx-saved-projects') || '[]')
      if (migrated && remote.length === 0 && local.length) void window.recallx?.saveCuratedProjects(local).then(saved => { if (active) { setSavedProjects(saved); localStorage.setItem('recallx-saved-projects', JSON.stringify(saved)) } }).catch(() => undefined)
      else { setSavedProjects(remote); localStorage.setItem('recallx-saved-projects', JSON.stringify(remote)) }
      localStorage.setItem('recallx-saved-projects-synced', 'true')
    }).catch(() => undefined)
    return () => { active = false }
  }, [])
  useEffect(() => {
    if (tab !== 'projects' || !window.recallx) return
    let active = true
    const refreshCurated = () => { void window.recallx?.getCuratedProjects().then(saved => {
      if (!active) return
      setSavedProjects(saved)
      localStorage.setItem('recallx-saved-projects', JSON.stringify(saved))
    }).catch(() => undefined) }
    const timer = window.setInterval(refreshCurated, 15000)
    return () => { active = false; window.clearInterval(timer) }
  }, [tab])
  function mergeSavedProject(sourceId: string) {
    const source = savedProjects.find(item => item.id === sourceId)
    const target = savedProjects.find(item => item.id !== sourceId)
    if (!source || !target) return
    persistSavedProjects(savedProjects.map(item => item.id === target.id ? { ...item, members: [...new Set([...item.members, ...source.members])], excluded: (item.excluded || []).filter(id => !source.members.includes(id)) } : item).filter(item => item.id !== sourceId))
  }
  function exportProjectSummary(project: RecallXProject, name: string, files: RecallXProject['files']) {
    const markdown = [`# ${name}`, '', `Updated: ${new Date(project.updated_at).toLocaleString()}`, '', project.summary, '', `Topics: ${project.topics.join(', ') || 'None'}`, '', '## Files', ...files.map(file => `- ${file.name} — ${file.relative_path}`)].join('\n')
    const url = URL.createObjectURL(new Blob([markdown], { type: 'text/markdown' }))
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = `${name.replace(/[^a-z0-9-_ ]/gi, '').trim() || 'recallx-project'}.md`; anchor.click(); URL.revokeObjectURL(url)
  }
  const [activityPeriod, setActivityPeriod] = useState<'all' | 'day' | 'week' | 'month'>('all')
  const [activitySearch, setActivitySearch] = useState('')
  const [cleanupHistory, setCleanupHistory] = useState<RecallXCleanupRecord[]>(() => { try { const value: unknown = JSON.parse(localStorage.getItem('recallx-cleanup-history') || '[]'); return Array.isArray(value) ? value.filter(item => item && typeof item.name === 'string' && typeof item.original_path === 'string' && typeof item.size_bytes === 'number' && typeof item.trashed_at === 'string').slice(0, 100) : [] } catch { return [] } })
  const [savedVersionGroups, setSavedVersionGroups] = useState<Array<{ id: string; name: string; files: RecallXExploreFile[] }>>(() => { try { const value: unknown = JSON.parse(localStorage.getItem('recallx-version-groups') || '[]'); return Array.isArray(value) ? value.filter(item => item && typeof item.id === 'string' && typeof item.name === 'string' && Array.isArray(item.files)) : [] } catch { return [] } })
  const [recommendationsPaused, setRecommendationsPaused] = useState(() => localStorage.getItem('recallx-recommendations-paused') === 'true')
  const [dismissedMemories, setDismissedMemories] = useState<string[]>(() => {
    try { const saved: unknown = JSON.parse(localStorage.getItem('recallx-dismissed-memories') || '[]'); return Array.isArray(saved) ? saved.filter((item): item is string => typeof item === 'string') : [] } catch { return [] }
  })
  function dismissMemory(id: string) {
    setDismissedMemories(current => { const next = [...new Set([...current, id])]; localStorage.setItem('recallx-dismissed-memories', JSON.stringify(next)); return next })
  }
  async function compareFiles(files: RecallXExploreFile[]) {
    if (!window.recallx || files.length < 2) return
    setCompareLoading(true)
    try {
      const previews = await Promise.all(files.slice(0, 2).map(file => window.recallx!.getFilePreview(file.file_id)))
      setCompareData({ files: files.slice(0, 2), texts: [previews[0].text || '', previews[1].text || ''] })
    } catch (reason) { setCompareData({ files: files.slice(0, 2), texts: [reason instanceof Error ? reason.message : 'The first document could not be read.', 'The second document could not be read.'] }) }
    finally { setCompareLoading(false) }
  }
  function saveVersionGroup(files: RecallXExploreFile[]) {
    const name = window.prompt('Name this version group', files.map(file => file.name.replace(/\.[^.]+$/, '')).join(' · ').slice(0, 70))
    if (name === null || !name.trim() || files.length < 2) return
    const next = [{ id: `${Date.now()}`, name: name.trim().slice(0, 80), files: files.slice(0, 30) }, ...savedVersionGroups].slice(0, 100)
    setSavedVersionGroups(next)
    localStorage.setItem('recallx-version-groups', JSON.stringify(next))
  }
  function removeVersionGroup(id: string) {
    const next = savedVersionGroups.filter(group => group.id !== id)
    setSavedVersionGroups(next)
    localStorage.setItem('recallx-version-groups', JSON.stringify(next))
  }
  function renameVersionGroup(id: string) {
    const group = savedVersionGroups.find(item => item.id === id)
    if (!group) return
    const name = window.prompt('Rename version group', group.name)
    if (name === null || !name.trim()) return
    const next = savedVersionGroups.map(item => item.id === id ? { ...item, name: name.trim().slice(0, 80) } : item)
    setSavedVersionGroups(next)
    localStorage.setItem('recallx-version-groups', JSON.stringify(next))
  }
  function removeVersionGroupFile(groupId: string, fileId: number) {
    const next = savedVersionGroups.map(group => group.id === groupId ? { ...group, files: group.files.filter(file => file.file_id !== fileId) } : group)
    setSavedVersionGroups(next)
    localStorage.setItem('recallx-version-groups', JSON.stringify(next))
  }
  async function trashWithHistory(fileId: number): Promise<RecallXCleanupRecord | false> {
    const record = await onTrash(fileId)
    if (!record) return false
    const next = [record, ...cleanupHistory].slice(0, 100)
    setCleanupHistory(next)
    localStorage.setItem('recallx-cleanup-history', JSON.stringify(next))
    return record
  }
  function markCleanupRestored(record: RecallXCleanupRecord) {
    const next = cleanupHistory.filter(item => item.trashed_at !== record.trashed_at || item.original_path !== record.original_path)
    setCleanupHistory(next)
    localStorage.setItem('recallx-cleanup-history', JSON.stringify(next))
  }
  const titles: Record<DiscoverTab, string> = { screenshots: 'Screenshot Intelligence', graph: 'Knowledge Graph', projects: 'Project Discovery', activity: 'Memory Time Machine', versions: 'Document Versions', declutter: 'Digital Declutter', rediscovery: 'Memory Rediscovery', favorites: 'Pinned memories' }
  const tabs: Array<{ id: DiscoverTab; label: string }> = [{ id: 'screenshots', label: 'Screenshots' }, { id: 'graph', label: 'Knowledge graph' }, { id: 'projects', label: 'Projects' }, { id: 'activity', label: 'Time machine' }, { id: 'versions', label: 'Versions' }, { id: 'declutter', label: 'Declutter' }, { id: 'rediscovery', label: 'Rediscover' }, { id: 'favorites', label: 'Pinned' }]
  const renderContent = () => {
    if (loading) return <div className="search-empty"><span className="progress-track"><span className="progress-fill" /></span><strong>Connecting memories…</strong></div>
    if (error) return <div className="search-empty"><AlertCircle size={22} /><strong>Could not load this view</strong><span>{error}</span><button className="collection-open" onClick={onRefresh}>Try again</button></div>
    if (tab === 'screenshots') {
      const data = payload as { items?: Array<RecallXExploreFile & { kind: string; topics: string[] }>; categories?: Record<string, number> }
      const allItems = data?.items || []
      const items = allItems.filter(item => { const saved = annotations.find(annotation => annotation.file_id === item.file_id)?.pinned; return screenshotFilter === 'all' || saved })
      const categories = data?.categories || {}
      return <><div className="discover-category-row"><span>{items.length} of {allItems.length} indexed images</span><select aria-label="Screenshot collection" value={screenshotFilter} onChange={event => setScreenshotFilter(event.target.value as 'all' | 'saved')}><option value="all">All screenshots</option><option value="saved">Saved collection</option></select>{Object.entries(categories).map(([name, count]) => <span className="discover-topic" key={name}>{name} · {count}</span>)}<button className="collection-open" onClick={onSearchScreenshots}>Search screenshot text</button></div>{items.length ? <div className="discover-card-grid">{items.map(item => { const saved = annotations.find(annotation => annotation.file_id === item.file_id); return <article className="discover-card" key={item.file_id}><button className="discover-card-open" onClick={() => onOpenFile(item.file_id)}><FileImage size={18} /><strong>{item.name}</strong></button><span className="discover-kind">{item.kind}</span><small>{item.folder_name} · {item.relative_path}</small><div className="discover-topics">{item.topics.map(topic => <span key={topic}>{topic}</span>)}</div><div className="favorite-actions"><button className="collection-open" onClick={() => onAnnotate(item.file_id, { pinned: !saved?.pinned, tags: saved?.tags || [], note: saved?.note || '' })}>{saved?.pinned ? 'Remove from saved' : 'Save screenshot'}</button><button className="collection-open" onClick={() => { const value = window.prompt('Screenshot tags separated by commas', saved?.tags.join(', ') || ''); if (value !== null) onAnnotate(item.file_id, { pinned: saved?.pinned || false, tags: value.split(',').map(tag => tag.trim()).filter(Boolean), note: saved?.note || '' }) }}>Edit tags</button></div>{(item.urls?.length || item.code_snippets?.length || item.table_detected) ? <details className="screenshot-extracts"><summary>Detected in screenshot{item.urls?.length ? ` · ${item.urls.length} link${item.urls.length === 1 ? '' : 's'}` : ''}{item.code_snippets?.length ? ` · ${item.code_snippets.length} code lines` : ''}{item.table_detected ? ' · table-like layout' : ''}</summary>{item.urls?.map(url => <code key={url}>{url}</code>)}{item.code_snippets?.map((line, index) => <pre key={`${index}-${line}`}>{line}</pre>)}</details> : null}</article> })}</div> : <div className="search-empty"><FileImage size={22} /><strong>{screenshotFilter === 'saved' ? 'No saved screenshots yet' : 'No screenshots indexed yet'}</strong><span>{screenshotFilter === 'saved' ? 'Save screenshots here to build a personal visual collection.' : 'Scan a folder containing screenshots or images to build visual memories.'}</span></div>}</>
    }
    if (tab === 'graph') {
      const data = payload as RecallXGraphData
      const allNodes = data?.nodes || []
      if (!allNodes.length) return <div className="search-empty"><strong>Your graph will grow with your library</strong><span>Index files with searchable text to discover links between ideas.</span></div>
      const folders = [...new Map(allNodes.map(node => [node.folder_id || node.folder_name, node.folder_name])).entries()]
      const topicQuery = graphTopicFilter.trim().toLocaleLowerCase()
      const graphCutoff = graphPeriod === 'all' ? 0 : Date.now() - Number(graphPeriod) * 86400000
      const nodes = allNodes.filter(node => (!graphFolderFilter || (node.folder_id || node.folder_name) === graphFolderFilter) && (!topicQuery || [...(node.topics || []), ...(node.entities || [])].some(label => label.toLocaleLowerCase().includes(topicQuery))) && (!graphCutoff || Date.parse(node.modified_at) >= graphCutoff))
      const visibleIds = new Set(nodes.map(node => node.file_id))
      const edges = (data.edges || []).filter(edge => visibleIds.has(edge.source) && visibleIds.has(edge.target))
      if (!nodes.length) return <><div className="graph-controls"><select aria-label="Filter graph by folder" value={graphFolderFilter} onChange={event => setGraphFolderFilter(event.target.value)}><option value="">All folders</option>{folders.map(([id, name]) => <option value={id} key={id}>{name}</option>)}</select><input aria-label="Filter graph by entity or topic" value={graphTopicFilter} onChange={event => setGraphTopicFilter(event.target.value)} placeholder="Filter by entity or topic" /><button className="clear-filters" onClick={() => { setGraphFolderFilter(''); setGraphTopicFilter('') }}>Clear filters</button></div><div className="search-empty"><strong>No graph files match these filters</strong><span>Try another folder or entity.</span></div></>
      const coords = new Map<number, { x: number; y: number }>()
      nodes.forEach((node, index) => { const angle = index * 2.39996; const radius = 28 + 232 * Math.sqrt((index + 1) / nodes.length); coords.set(node.file_id, { x: 420 + Math.cos(angle) * radius, y: 260 + Math.sin(angle) * radius * .78 }) })
      const graphEdges = edges.map((edge, index) => { const source = coords.get(edge.source); const target = coords.get(edge.target); return source && target ? <line key={`${edge.source}-${edge.target}-${index}`} x1={source.x} y1={source.y} x2={target.x} y2={target.y} stroke="var(--leaf-ink)" strokeOpacity={Math.max(.08, edge.strength * .5)} strokeWidth={Math.max(.7, edge.strength * 3)}><title>Connected through {edge.reasons.join(', ')}</title></line> : null })
      const exportGraph = () => { const blob = new Blob([JSON.stringify({ nodes, edges, exported_at: new Date().toISOString() }, null, 2)], { type: 'application/json' }); const url = URL.createObjectURL(blob); const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'recallx-knowledge-graph.json'; anchor.click(); URL.revokeObjectURL(url) }
      return <><div className="graph-controls"><select aria-label="Filter graph by folder" value={graphFolderFilter} onChange={event => setGraphFolderFilter(event.target.value)}><option value="">All folders</option>{folders.map(([id, name]) => <option value={id} key={id}>{name}</option>)}</select><select aria-label="Filter graph by date" value={graphPeriod} onChange={event => setGraphPeriod(event.target.value as typeof graphPeriod)}><option value="all">Any date</option><option value="30">Modified in 30 days</option><option value="365">Modified in 1 year</option></select><input aria-label="Filter graph by entity or topic" value={graphTopicFilter} onChange={event => setGraphTopicFilter(event.target.value)} placeholder="Filter by entity or topic" /><div className="graph-zoom-controls"><button className="collection-open" aria-label="Zoom out" onClick={() => setGraphZoom(value => Math.max(.7, +(value - .15).toFixed(2)))}>−</button><span>{Math.round(graphZoom * 100)}%</span><button className="collection-open" aria-label="Zoom in" onClick={() => setGraphZoom(value => Math.min(1.8, +(value + .15).toFixed(2)))}>+</button><button className="clear-filters" onClick={() => { setGraphZoom(1); setGraphPan({ x: 0, y: 0 }) }}>Reset view</button></div><button className="collection-open" onClick={exportGraph}>Export graph</button></div><div className="graph-caption"><span>{nodes.length} files · {edges.length} connections</span><span>Drag to pan · Edges cite shared names and topics.</span></div><div className="knowledge-graph-canvas"><svg viewBox="0 0 840 520" role="img" aria-label="Interactive map of related documents" onPointerDown={event => { if (event.target instanceof SVGElement && event.target.tagName === 'svg') { graphDrag.current = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, panX: graphPan.x, panY: graphPan.y }; event.currentTarget.setPointerCapture(event.pointerId) } }} onPointerMove={event => { const drag = graphDrag.current; if (drag?.pointerId === event.pointerId) { const bounds = event.currentTarget.getBoundingClientRect(); setGraphPan({ x: drag.panX + (event.clientX - drag.x) * 840 / bounds.width, y: drag.panY + (event.clientY - drag.y) * 520 / bounds.height }) } }} onPointerUp={event => { if (graphDrag.current?.pointerId === event.pointerId) graphDrag.current = null }} onPointerCancel={() => { graphDrag.current = null }}><g transform={`translate(${420 + graphPan.x} ${260 + graphPan.y}) scale(${graphZoom}) translate(-420 -260)`}>{graphEdges}{nodes.map(node => { const point = coords.get(node.file_id)!; const color = node.category === 'Image' ? '#bd806a' : node.category === 'Code' ? '#8a72a7' : node.category === 'Spreadsheet' ? '#63866d' : '#889d5e'; return <g key={node.file_id} className="graph-node" role="button" tabIndex={0} onClick={() => onOpenFile(node.file_id)} onKeyDown={event => { if (event.key === 'Enter') onOpenFile(node.file_id) }}><circle cx={point.x} cy={point.y} r="8" fill={color} /><text x={point.x + 12} y={point.y + 4}>{node.name.length > 24 ? `${node.name.slice(0, 22)}…` : node.name}</text><title>{node.name} · {node.topics.join(', ')}</title></g> })}</g></svg></div><div className="discover-topics graph-topic-list">{[...new Set(nodes.flatMap(node => node.topics))].slice(0, 12).map(topic => <span key={topic}>{topic}</span>)}</div></>
    }
    if (tab === 'projects') {
      const discoveredProjects = (payload as RecallXProject[]) || []; const knownProjectIds = new Set(discoveredProjects.map(project => project.id)); const allFiles = discoveredProjects.flatMap(project => project.files); const projects: RecallXProject[] = [...discoveredProjects, ...savedProjects.filter(item => !knownProjectIds.has(item.id)).map(item => ({ id: item.id, name: item.name, folder_name: 'Saved workspace', updated_at: new Date().toISOString(), summary: 'A personal workspace of selected files.', topics: [], file_count: item.members.length, files: allFiles.filter(file => item.members.includes(file.file_id)), activity: [] }))].sort((a, b) => Number(savedProjects.some(item => item.id === b.id && item.pinned)) - Number(savedProjects.some(item => item.id === a.id && item.pinned)))
      return projects?.length ? <div className="project-discovery-grid">{projects.map(project => { const saved = savedProjects.find(item => item.id === project.id); const autoIds = project.files.map(file => file.file_id).filter(id => !saved?.excluded?.includes(id)); const memberIds = saved ? [...new Set([...autoIds, ...saved.members])] : autoIds; const visibleFiles = project.files.filter(file => memberIds.includes(file.file_id)); return <article className="project-discovery-card" key={project.id}><div className="project-discovery-heading"><span className="project-discovery-icon"><FolderOpen size={18} /></span><div><h2>{saved?.name || project.name}</h2><small>{project.folder_name} · {visibleFiles.length} workspace files</small></div><span className="project-updated">{formatDate(project.updated_at)}</span></div><p className="project-summary">{project.summary}</p>{saved?.missing_members?.length ? <p className="project-summary">{saved.missing_members.length} saved file reference(s) are currently missing; they will reconnect if the same content is indexed again.</p> : null}<div className="discover-topics">{project.topics.map(topic => <span key={topic}>{topic}</span>)}</div><div className="favorite-actions"><button className="collection-open" onClick={() => { const name = window.prompt('Name this saved workspace', saved?.name || project.name); if (name === null) return; const next = saved ? savedProjects.map(item => item.id === project.id ? { ...item, name: name.trim().slice(0, 80) || project.name } : item) : [...savedProjects, { id: project.id, name: name.trim().slice(0, 80) || project.name, members: project.files.map(file => file.file_id), excluded: [] }]; persistSavedProjects(next) }}>{saved ? 'Edit workspace' : 'Save workspace'}</button>{saved && <button className="collection-open" onClick={() => persistSavedProjects(savedProjects.filter(item => item.id !== project.id))}>Unsave</button>}{saved && <button className="collection-open" onClick={() => persistSavedProjects(savedProjects.map(item => item.id === project.id ? { ...item, pinned: !item.pinned } : item))}>{saved.pinned ? 'Unpin' : 'Pin'}</button>}{saved && saved.members.length > 1 && <button className="collection-open" onClick={() => { const moved = saved.members.slice(Math.ceil(saved.members.length / 2)); const splitId = `${project.id}-split-${Date.now()}`; persistSavedProjects(savedProjects.map(item => item.id === project.id ? { ...item, members: item.members.filter(id => !moved.includes(id)) } : item).concat({ id: splitId, name: `${saved.name} · Part 2`, members: moved, pinned: false })) }}>Split members</button>}{saved && savedProjects.length > 1 && <button className="collection-open" onClick={() => { const candidate = savedProjects.find(item => item.id !== project.id); if (candidate && window.confirm(`Merge ${saved.name} into ${candidate.name}?`)) mergeSavedProject(project.id) }}>Merge into another</button>}<button className="collection-open" onClick={() => exportProjectSummary(project, saved?.name || project.name, visibleFiles)}>Export summary</button></div><div className="project-member-list">{project.files.slice(0, 8).map(file => { const included = memberIds.includes(file.file_id); return <div className="project-member-row" key={file.file_id}><button onClick={() => onOpenFile(file.file_id)}><FileTypeIcon category={file.category} /><span><strong>{file.name}</strong><small>{file.relative_path}</small></span></button>{saved && <button className="clear-filters" onClick={() => { const next = savedProjects.map(item => item.id === project.id ? { ...item, members: included ? item.members.filter(id => id !== file.file_id) : [...new Set([...item.members, file.file_id])], excluded: included ? [...new Set([...(item.excluded || []), file.file_id])] : (item.excluded || []).filter(id => id !== file.file_id) } : item); persistSavedProjects(next) }}>{included ? 'Remove' : 'Add'}</button>}</div> })}</div>{project.activity?.length ? <section className="project-activity"><h3>Recent observed activity</h3>{project.activity.slice(0, 5).map((event, index) => <div className="project-activity-row" key={`${event.observed_at}-${index}`}><Clock3 size={13} /><span>{event.event_type === 'moved' && event.related_path ? `${event.related_path} → ${event.relative_path}` : `${event.event_type}: ${event.relative_path}`}</span><small>{formatDate(event.observed_at)}</small></div>)}</section> : null}</article> })}</div> : <div className="search-empty"><FolderOpen size={22} /><strong>No project clusters yet</strong><span>Add related files to a shared folder or subfolder. RecallX will suggest a workspace when it finds a cluster.</span></div>
    }
    if (tab === 'activity') {
      const data = payload as RecallXActivityData
      if (!data?.events?.length) return <div className="search-empty"><Clock3 size={22} /><strong>History starts with observed changes</strong><span>As files are added, edited, renamed, or deleted in watched folders, RecallX will group that activity into sessions.</span></div>
      const counts = new Map<string, number>()
      for (const event of data.events) { const day = event.observed_at.slice(0, 10); counts.set(day, (counts.get(day) || 0) + 1) }
      const today = new Date(); today.setUTCHours(0, 0, 0, 0)
      const heatmapDays = Array.from({ length: 182 }, (_, index) => { const day = new Date(today); day.setUTCDate(day.getUTCDate() - (181 - index)); const date = day.toISOString().slice(0, 10); const count = counts.get(date) || 0; return { date, count, level: count === 0 ? 0 : count < 3 ? 1 : count < 8 ? 2 : count < 16 ? 3 : 4 } })
      const sessionQuery = activitySearch.trim().toLocaleLowerCase()
      const searchedSessions = data.sessions.filter(session => !sessionQuery || `${session.folder_name} ${session.files.join(' ')}`.toLocaleLowerCase().includes(sessionQuery))
      const sessions = activityPeriod === 'all' ? searchedSessions : (() => {
        const groups = new Map<string, typeof searchedSessions[number]>()
        for (const session of searchedSessions) {
          const date = new Date(session.started_at)
          const bucketDate = new Date(date)
          if (activityPeriod === 'day') bucketDate.setHours(0, 0, 0, 0)
          if (activityPeriod === 'week') { bucketDate.setHours(0, 0, 0, 0); bucketDate.setDate(bucketDate.getDate() - ((bucketDate.getDay() + 6) % 7)) }
          if (activityPeriod === 'month') bucketDate.setDate(1)
          const bucket = `${session.folder_name}:${activityPeriod === 'day' ? bucketDate.toLocaleDateString() : activityPeriod === 'week' ? bucketDate.toLocaleDateString() : `${bucketDate.getFullYear()}-${bucketDate.getMonth() + 1}`}`
          const existing = groups.get(bucket)
          if (existing) { existing.started_at = new Date(existing.started_at) < date ? existing.started_at : session.started_at; existing.ended_at = new Date(existing.ended_at) > new Date(session.ended_at) ? existing.ended_at : session.ended_at; existing.event_count += session.event_count; existing.files = [...new Set([...existing.files, ...session.files])].slice(0, 40); existing.file_ids = [...new Set([...existing.file_ids, ...session.file_ids])].slice(0, 40); for (const [kind, count] of Object.entries(session.event_types || {})) existing.event_types![kind] = (existing.event_types![kind] || 0) + count }
          else groups.set(bucket, { ...session, files: [...session.files], file_ids: [...session.file_ids], event_types: { ...(session.event_types || {}) } })
        }
        return [...groups.values()].sort((a, b) => b.started_at.localeCompare(a.started_at))
      })()
      return <><div className="graph-caption"><span>{sessions.length} {activityPeriod === 'all' ? 'observed work sessions' : `${activityPeriod} activity groups`}</span><span>History is local and capped at {data.retention_limit.toLocaleString()} events. Recording begins when files change.</span></div><section className="activity-heatmap-panel" aria-label="Six month observed file activity"><div><strong>Activity over the last 26 weeks</strong><small>Only changes RecallX observed are shown.</small></div><div className="activity-heatmap">{heatmapDays.map(day => <span key={day.date} data-level={day.level} title={`${day.date}: ${day.count} observed ${day.count === 1 ? 'change' : 'changes'}`} aria-label={`${day.date}: ${day.count} observed changes`} />)}</div><footer><span>Less</span><i data-level="0" /><i data-level="1" /><i data-level="2" /><i data-level="3" /><i data-level="4" /><span>More</span></footer></section><div className="graph-controls"><label><span>Session view</span><select aria-label="Group activity sessions" value={activityPeriod} onChange={event => setActivityPeriod(event.target.value as typeof activityPeriod)}><option value="all">Individual sessions</option><option value="day">Group by day</option><option value="week">Group by week</option><option value="month">Group by month</option></select></label></div><label className="activity-session-search"><Search size={15} /><input aria-label="Search observed work sessions" value={activitySearch} onChange={event => setActivitySearch(event.target.value)} placeholder="Search past sessions by folder or file name" />{activitySearch && <button className="clear-filters" onClick={() => setActivitySearch('')}>Clear</button>}</label><div className="activity-session-list">{sessions.length ? sessions.map((session, index) => { const changes = session.event_types || {}; const summary = [`${changes.created || 0} created`, `${changes.modified || 0} changed`, `${changes.deleted || 0} deleted`, `${changes.moved || 0} moved`].join(' · '); return <section className="activity-session" key={`${session.started_at}-${index}`}><header><div><strong>{session.folder_name}</strong><small>{activityPeriod === 'all' ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(session.started_at)) : `${new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(session.started_at))} – ${new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(session.ended_at))}`}</small></div><span>{session.event_count} changes</span></header><p className="session-summary">{summary} · {session.files.length} unique files</p><div className="activity-event-list">{session.files.map(path => <div key={path}><Clock3 size={14} /><span>{path}</span></div>)}</div>{session.file_ids.length > 0 && <div className="favorite-actions"><button className="collection-open" onClick={() => onOpenFile(session.file_ids[0])}>Open a file<ArrowRight size={13} /></button><button className="collection-open" onClick={() => onReopenSession(session.file_ids)}>Reopen {session.file_ids.length} session files</button></div>}</section> }) : <div className="search-empty"><strong>No sessions match that search</strong><span>Try a folder or file name from your local history.</span></div>}</div></>
    }
    if (tab === 'declutter') {
      const data = payload as RecallXDeclutterData
      const candidates = [...(data?.large_files || []), ...(data?.forgotten_downloads || [])].filter((file, index, items) => items.findIndex(item => item.file_id === file.file_id) === index)
      const maxFolder = Math.max(1, ...(data?.by_folder || []).map(row => row.size_bytes))
      return <><div className="summary-grid"><div className="summary-card"><span>Indexed library</span><strong>{formatBytes(data?.total_bytes || 0)}</strong></div><div className="summary-card"><span>Files reviewed</span><strong>{(data?.file_count || 0).toLocaleString()}</strong></div><div className="summary-card"><span>Duplicate groups</span><strong>{data?.exact_duplicates?.length || 0}</strong></div><div className="summary-card"><span>Potentially reclaimable · exact copies only</span><strong>{formatBytes(data?.estimated_recoverable_bytes || 0)}</strong></div></div><div className="graph-caption"><span>Space by folder</span><span>Cleanup sends files to the Windows Recycle Bin after confirmation. Estimates count exact duplicate copies only.</span></div><div className="declutter-bars">{(data?.by_folder || []).slice(0, 8).map(row => <div key={row.name}><span>{row.name}</span><div><i style={{ width: `${Math.max(2, row.size_bytes / maxFolder * 100)}%` }} /></div><b>{formatBytes(row.size_bytes)}</b></div>)}</div><div className="graph-caption"><span>Space by category</span><span>{(data?.by_type || []).slice(0, 8).map(row => `${row.name}: ${formatBytes(row.size_bytes)}`).join(" · ") || "No indexed storage yet"}</span></div><DeclutterCandidateReview files={candidates} onOpenFile={onOpenFile} onTrash={trashWithHistory} /><section className="version-groups"><h3>Redundant document suggestions</h3>{data?.redundant_documents?.length ? data.redundant_documents.slice(0, 20).map((group, index) => <article className="version-group" key={`redundant-${index}`}><h3>Similar text · {Math.round(group.similarity * 100)}%</h3>{group.files.map(file => <button key={file.file_id} onClick={() => onOpenFile(file.file_id)}><FileText size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path} · {formatDate(file.modified_at)}</small></span></button>)}</article>) : <p className="section-description">No strongly similar document pairs found among the indexed files.</p>}</section><section className="version-groups"><h3>Exact duplicate groups</h3>{data?.exact_duplicates?.length ? data.exact_duplicates.slice(0, 20).map(group => <div className="version-group" key={group.content_hash}><h3>{group.copies} identical copies · {formatBytes(group.files[0]?.size_bytes || 0)} each</h3><p className="section-description">Review each exact copy. RecallX keeps the first listed copy and sends selected extra copies to the Recycle Bin only after confirmation.</p>{group.files.map((file, copyIndex) => <div className="declutter-duplicate-row" key={file.file_id}><button onClick={() => onOpenFile(file.file_id)}><Copy size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}{copyIndex === 0 ? ' · kept copy' : ''}</small></span></button>{copyIndex > 0 && <button className="collection-open" onClick={() => void trashWithHistory(file.file_id)}>Move extra copy to Recycle Bin</button>}</div>)}</div>) : <p className="section-description">No identical copies were found in the indexed library.</p>}</section><section className="version-groups"><header className="cleanup-history-heading"><div><h3>Cleanup history</h3><p>Files moved from RecallX stay in the Windows Recycle Bin until you empty it.</p></div><button className="collection-open" onClick={onOpenRecycleBin}><Trash2 size={14} /> Open Recycle Bin</button></header>{cleanupHistory.length ? cleanupHistory.map(record => <article className="cleanup-history-row" key={`${record.trashed_at}-${record.original_path}`}><div><strong>{record.name}</strong><small>{record.original_path} · {formatBytes(record.size_bytes)} · {formatDate(record.trashed_at)}</small></div><button className="clear-filters" onClick={() => markCleanupRestored(record)}>I restored this file</button></article>) : <p className="section-description">No cleanup actions recorded yet.</p>}</section></>
    }
    if (tab === 'rediscovery') {
      const data = payload as RecallXRediscoveryData
      const visible = (id: string) => !dismissedMemories.includes(id)
      const saved = (fileId: number) => annotations.find(item => item.file_id === fileId)
      return <><div className="rediscovery-controls"><span>Recommendations stay on this device. Save useful memories or dismiss ones you’ve seen.</span><button className="clear-filters" onClick={() => { const paused = !recommendationsPaused; setRecommendationsPaused(paused); localStorage.setItem('recallx-recommendations-paused', String(paused)) }}>{recommendationsPaused ? 'Turn recommendations on' : 'Pause recommendations'}</button></div>{recommendationsPaused ? <div className="search-empty"><Sparkles size={21} /><strong>Recommendations are paused</strong><span>Your files and saved pins are unchanged.</span></div> : <><section className="version-groups"><h3>On this day</h3>{data?.on_this_day?.filter(file => visible(`day:${file.file_id}`)).length ? data.on_this_day.filter(file => visible(`day:${file.file_id}`)).map(file => <article className="rediscovery-row-card" key={file.file_id}><button className="rediscovery-row" onClick={() => onOpenFile(file.file_id)}><CalendarDays size={16} /><span><strong>{file.name}</strong><small>{file.years_ago} {file.years_ago === 1 ? 'year' : 'years'} ago · {file.folder_name}</small><small>{file.explanation}</small></span></button><div><button className="collection-open" onClick={() => onAnnotate(file.file_id, { pinned: true, tags: saved(file.file_id)?.tags || [], note: saved(file.file_id)?.note || '' })}>{saved(file.file_id)?.pinned ? 'Saved' : 'Save memory'}</button><button className="collection-delete" aria-label={`Dismiss ${file.name}`} title="Dismiss recommendation" onClick={() => dismissMemory(`day:${file.file_id}`)}><X size={15} /></button></div></article>) : <p className="section-description">No files from this calendar day yet. Memories appear as your library grows.</p>}</section><section className="version-groups"><h3>Old ideas connected to recent work</h3>{data?.connections?.filter(item => visible(`connection:${item.older.file_id}:${item.recent.file_id}`)).length ? data.connections.filter(item => visible(`connection:${item.older.file_id}:${item.recent.file_id}`)).slice(0, 20).map((item, index) => <article className="rediscovery-connection" key={`${item.older.file_id}-${item.recent.file_id}-${index}`}><button onClick={() => onOpenFile(item.older.file_id)}><History size={15} /><span><strong>{item.older.name}</strong><small>Earlier memory · {item.older.folder_name}</small><small>{item.explanation}</small></span></button><ArrowRight size={16} /><button onClick={() => onOpenFile(item.recent.file_id)}><Sparkles size={15} /><span><strong>{item.recent.name}</strong><small>Recent connection · {item.recent.folder_name}</small><small>{item.explanation}</small></span></button><button className="collection-delete" aria-label="Dismiss connection" title="Dismiss recommendation" onClick={() => dismissMemory(`connection:${item.older.file_id}:${item.recent.file_id}`)}><X size={15} /></button>{item.topics.length > 0 && <div className="discover-topics">{item.topics.map(topic => <span key={topic}>{topic}</span>)}</div>}</article>) : <p className="section-description">As you add and update documents, RecallX will connect old notes with related recent work.</p>}</section><section className="version-groups"><h3>Forgotten files</h3>{data?.forgotten?.filter(file => visible(`forgotten:${file.file_id}`)).length ? data.forgotten.filter(file => visible(`forgotten:${file.file_id}`)).slice(0, 30).map(file => <article className="rediscovery-row-card" key={file.file_id}><button className="rediscovery-row" onClick={() => onOpenFile(file.file_id)}><FileText size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {formatDate(file.modified_at)}</small><small>{file.explanation}</small></span></button><div><button className="collection-open" onClick={() => onAnnotate(file.file_id, { pinned: true, tags: saved(file.file_id)?.tags || [], note: saved(file.file_id)?.note || '' })}>{saved(file.file_id)?.pinned ? 'Saved' : 'Save memory'}</button><button className="collection-delete" aria-label={`Dismiss ${file.name}`} title="Dismiss recommendation" onClick={() => dismissMemory(`forgotten:${file.file_id}`)}><X size={15} /></button></div></article>) : <p className="section-description">No older indexed documents with readable text to rediscover yet.</p>}</section></>}</>
    }
    if (tab === 'favorites') {
      const favorites = payload as RecallXAnnotation[]
      return favorites?.length ? <div className="discover-card-grid">{favorites.map(file => <article className="discover-card" key={file.file_id}><button className="discover-card-open" onClick={() => onOpenFile(file.file_id)}><Bookmark size={17} /><strong>{file.name}</strong></button><small>{file.folder_name} · {file.relative_path}</small>{file.note && <p className="favorite-note">{file.note}</p>}<div className="discover-topics">{file.tags.map(tag => <span key={tag}>{tag}</span>)}</div><div className="favorite-actions"><button className="collection-open" onClick={() => { const value = window.prompt('Tags separated by commas', file.tags.join(', ')); if (value !== null) onAnnotate(file.file_id, { pinned: true, tags: value.split(',').map(tag => tag.trim()).filter(Boolean), note: file.note }) }}>Edit tags</button><button className="collection-open" onClick={() => { const value = window.prompt('A private note about this file', file.note); if (value !== null) onAnnotate(file.file_id, { pinned: true, tags: file.tags, note: value }) }}>Edit note</button><button className="collection-delete" onClick={() => onAnnotate(file.file_id, { pinned: false, tags: file.tags, note: file.note })} aria-label={`Unpin ${file.name}`} title="Unpin"><X size={15} /></button></div></article>)}</div> : <div className="search-empty"><Bookmark size={22} /><strong>No pinned files yet</strong><span>Pin a result from search to keep important memories in this space.</span></div>
    }
    const data = payload as RecallXVersionData
    const indexedVersionIds = new Set(data?.indexed_file_ids || [])
    const exact = data?.exact_duplicates || []
    const near = data?.near_duplicates || []
    const similarImages = data?.similar_images || []
    return exact.length || near.length || similarImages.length || savedVersionGroups.length ? <div className="version-groups">{savedVersionGroups.length > 0 && <section className="version-group"><h3>Saved version groups · stored on this device</h3>{savedVersionGroups.map(group => <div className="saved-version-group" key={group.id}><header><strong>{group.name}</strong><button className="collection-open" onClick={() => renameVersionGroup(group.id)}>Rename</button><button className="collection-delete" title="Remove saved group" aria-label={`Remove ${group.name}`} onClick={() => removeVersionGroup(group.id)}><X size={14} /></button></header>{group.files.map(file => <div className="saved-version-row" key={file.file_id}><button disabled={!indexedVersionIds.has(file.file_id)} onClick={() => onOpenFile(file.file_id)}><History size={15} /><span><strong>{file.name}</strong><small>{file.relative_path} · {formatDate(file.modified_at)}{indexedVersionIds.has(file.file_id) ? "" : " · No longer indexed"}</small></span></button><button className="collection-delete" title="Remove file from group" aria-label={`Remove ${file.name} from ${group.name}`} onClick={() => removeVersionGroupFile(group.id, file.file_id)}><X size={13} /></button></div>)}</div>)}</section>}<div className="graph-caption"><span>{exact.length} exact duplicate groups · {near.length} likely text versions · {similarImages.length} similar screenshot pairs</span><span>Suggestions only. Similarity is local and RecallX never deletes or changes originals.</span></div>{exact.map(group => <section className="version-group" key={group.content_hash}><h3>Exact duplicate · {group.copies} copies · {formatBytes(group.files[0]?.size_bytes || 0)}</h3>{group.files.map(file => <button key={file.file_id} onClick={() => onOpenFile(file.file_id)}><Copy size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path} · {formatDate(file.modified_at)}</small></span></button>)}<button className="collection-open" onClick={() => saveVersionGroup(group.files)}>Save version group</button></section>)}{near.map((group, index) => { const newestFileId = group.files.reduce((newest, file) => Date.parse(file.modified_at) > Date.parse(newest.modified_at) ? file : newest, group.files[0])?.file_id; return <section className="version-group" key={`near-${index}`}><h3>Similar content · {Math.round(group.similarity * 100)}% overlap</h3>{group.files.map(file => <button key={file.file_id} onClick={() => onOpenFile(file.file_id)}><FileText size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}{file.file_id === newestFileId ? ' · Most recently modified' : ''} · {formatDate(file.modified_at)}</small></span></button>)}<div className="favorite-actions"><button className="version-compare-action" onClick={() => void compareFiles(group.files)} disabled={compareLoading}>{compareLoading ? 'Loading documents…' : 'Compare extracted text'}</button><button className="collection-open" onClick={() => saveVersionGroup(group.files)}>Save version group</button></div></section> })}{similarImages.map((group, index) => <section className="version-group" key={`image-${index}`}><h3>Similar screenshot · {Math.round(group.similarity * 100)}% visual match</h3>{group.files.map(file => <button key={file.file_id} onClick={() => onOpenFile(file.file_id)}><FileImage size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path} · {formatDate(file.modified_at)}</small></span></button>)}<button className="collection-open" onClick={() => saveVersionGroup(group.files)}>Save version group</button></section>)}</div> : <div className="search-empty"><Copy size={22} /><strong>No duplicates or version candidates found</strong><span>As files are indexed, RecallX checks smaller files for exact matches and compares extracted text for likely near-duplicates.</span></div>
  }
  return <><section className="intro-block"><div><p className="page-eyebrow">YOUR FILES, CONNECTED</p><h1>Discover your memories</h1><p className="intro-copy">Explore screenshots, project clusters, file connections, activity, and versions.</p></div><button className="collection-open" onClick={onRefresh}>Refresh view</button></section><nav className="discover-tabs" aria-label="Discovery features">{tabs.map(item => <button key={item.id} className={tab === item.id ? 'active' : ''} onClick={() => onTab(item.id)}>{item.label}</button>)}</nav><section className="discover-panel"><div className="section-title-row"><div><p className="section-kicker">LOCAL DISCOVERY</p><h2>{titles[tab]}</h2></div></div>{tab === 'projects' && <ManagedImportPanel />}{renderContent()}{tab === 'versions' && (((payload as RecallXVersionData | null)?.version_timeline || []).length > 0) && <section className="version-groups"><h3>Observed version timeline</h3><p className="section-description">RecallX shows changes it observed while watching your folders. It does not retain old document contents.</p>{(payload as RecallXVersionData).version_timeline!.slice(0, 40).map(group => <article className="version-group" key={`${group.folder_id}:${group.relative_path}`}><h3>{group.relative_path}</h3><p className="section-description">{group.folder_name}</p>{group.events.map((event, index) => <div className="version-timeline-event" key={`${event.observed_at}-${index}`}><History size={14} /><span>{event.event_type}</span><time>{formatDate(event.observed_at)}</time>{event.file_id && <button className="clear-filters" onClick={() => onOpenFile(event.file_id!)}>Open current file</button>}</div>)}</article>)}</section>}{tab === 'declutter' && <section className="version-groups sensitive-file-audit"><h3>Files that may contain sensitive data</h3><p className="section-description">RecallX flags names and paths that look sensitive. Review these yourself; they are never cleanup recommendations.</p>{((payload as RecallXDeclutterData | null)?.sensitive_files || []).length ? (payload as RecallXDeclutterData).sensitive_files!.map(file => <button key={file.file_id} onClick={() => onOpenFile(file.file_id)}><LockKeyhole size={15} /><span><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}</small></span></button>) : <p className="section-description">No likely sensitive paths were detected among indexed files.</p>}</section>}{tab === 'rediscovery' && !recommendationsPaused && <section className="version-groups weekly-recommendations"><h3>Weekly memory picks</h3><p className="section-description">RecallX ranks recent files using activity and topics from the memories you’ve saved.</p>{((payload as RecallXRediscoveryData | null)?.weekly || []).filter(file => !dismissedMemories.includes(`weekly:${file.file_id}`)).map(file => <article className="rediscovery-row-card" key={file.file_id}><button className="rediscovery-row" onClick={() => onOpenFile(file.file_id)}><Sparkles size={16} /><span><strong>{file.name}</strong><small>{file.folder_name} · {formatDate(file.modified_at)}</small><small>{file.explanation}</small></span></button><div><button className="collection-open" onClick={() => { const saved = annotations.find(item => item.file_id === file.file_id); onAnnotate(file.file_id, { pinned: true, tags: saved?.tags || [], note: saved?.note || '' }) }}>{annotations.find(item => item.file_id === file.file_id)?.pinned ? 'Saved' : 'Save memory'}</button><button className="collection-delete" aria-label={`Dismiss ${file.name}`} title="Dismiss recommendation" onClick={() => dismissMemory(`weekly:${file.file_id}`)}><X size={15} /></button></div></article>)}</section>}{tab === "versions" && ((payload as RecallXVersionData | null)?.move_links || []).length > 0 && <section className="version-groups"><h3>Observed file moves</h3><p className="section-description">These links come from watcher-observed moves, not filename similarity.</p>{(payload as RecallXVersionData).move_links!.map((link, index) => <article className="version-group" key={`${link.folder_id}:${link.observed_at}:${index}`}><div className="cleanup-history-row"><div><strong>{link.source_path} → {link.destination_path}</strong><small>{link.folder_name} · {formatDate(link.observed_at)} · {link.relationship}</small></div>{link.file_id !== null && <button className="collection-open" onClick={() => onOpenFile(link.file_id!)}>Open current file</button>}</div></article>)}</section>}</section>{compareData && <div className="preview-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) setCompareData(null) }}><section className="version-compare-dialog" role="dialog" aria-modal="true" aria-label="Compare document text"><header className="preview-header"><div><p className="section-kicker">DOCUMENT COMPARISON</p><h2>Compare extracted text</h2><p>Green lines were found only in the right file. Red lines were found only in the left file.</p></div><button onClick={() => setCompareData(null)} aria-label="Close comparison"><X size={19} /></button></header><div className="version-compare-columns">{compareData.files.map((file, index) => <section key={file.file_id}><h3>{file.name}</h3><pre>{renderTextDiff(compareData.texts[index as 0 | 1], compareData.texts[(1 - index) as 0 | 1], index === 0 ? 'left' : 'right')}</pre></section>)}</div></section></div>}</>
}

function QuickRecallOverlay() {
  const inputRef = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<RecallXSearchResult[]>([])
  const [selected, setSelected] = useState(0)
  const [loading, setLoading] = useState(false)
  const [semanticReady, setSemanticReady] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [recentSearches, setRecentSearches] = useState<string[]>(() => {
    try { const value: unknown = JSON.parse(localStorage.getItem('recallx-quick-searches') || '[]'); return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string').slice(0, 8) : [] } catch { return [] }
  })
  const [recentFiles, setRecentFiles] = useState<RecallXSearchResult[]>(() => {
    try { const value: unknown = JSON.parse(localStorage.getItem('recallx-quick-files') || '[]'); return Array.isArray(value) ? value.slice(0, 6) as RecallXSearchResult[] : [] } catch { return [] }
  })
  const [quickPreview, setQuickPreview] = useState<{ result: RecallXSearchResult; preview: RecallXFilePreview } | null>(null)

  useEffect(() => {
    document.documentElement.dataset.theme = localStorage.getItem('recallx-theme') !== 'light' ? 'dark' : 'light'
    document.body.classList.add('quick-search-window')
    inputRef.current?.focus()
    const focus = () => { setQuery(''); setResults([]); setSelected(0); setError(''); window.setTimeout(() => inputRef.current?.focus(), 35) }
    const unsubscribe = window.recallx?.onQuickSearchOpened(focus)
    return () => { unsubscribe?.(); document.body.classList.remove('quick-search-window') }
  }, [])

  useEffect(() => {
    let active = true
    if (window.recallx) void window.recallx.getSemanticStatus().then(status => {
      if (active) setSemanticReady(status.status === 'ready')
    }).catch(() => { if (active) setSemanticReady(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    const term = query.trim()
    if (!term || !window.recallx) { setResults([]); setLoading(false); return }
    let current = true
    setLoading(true)
    const timer = window.setTimeout(() => {
      const api = window.recallx!
      void searchQuickRecall(api, term, semanticReady, (matches, stage) => {
        if (!current) return
        setResults(matches.slice(0, 10))
        setSelected(0)
        if (stage === 'keyword') { setError(''); setLoading(false) }
      }).catch(reason => {
        if (current) setError(reason instanceof Error ? reason.message : 'Quick Recall could not search your library.')
      }).finally(() => { if (current) setLoading(false) })
    }, 140)
    return () => { current = false; window.clearTimeout(timer) }
  }, [query, semanticReady])

  function rememberFile(file: RecallXSearchResult) {
    setRecentFiles(previous => {
      const next = [file, ...previous.filter(item => item.file_id !== file.file_id)].slice(0, 6)
      localStorage.setItem('recallx-quick-files', JSON.stringify(next))
      return next
    })
  }

  function rememberQuery() {
    const term = query.trim()
    if (!term) return
    setRecentSearches(previous => {
      const next = [term, ...previous.filter(item => item.toLocaleLowerCase() !== term.toLocaleLowerCase())].slice(0, 8)
      try { localStorage.setItem('recallx-quick-searches', JSON.stringify(next)) } catch {}
      return next
    })
  }

  async function openFile(file: RecallXSearchResult) {
    if (!window.recallx) return
    try { rememberQuery(); rememberFile(file); await window.recallx.openFile(file.file_id) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The file could not be opened.') }
  }

  async function revealFile(file: RecallXSearchResult) {
    if (!window.recallx) return
    try { await window.recallx.revealFile(file.file_id) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The containing folder could not be opened.') }
  }

  async function copyAction(file: RecallXSearchResult, kind: 'path' | 'text') {
    if (!window.recallx) return
    try {
      if (kind === 'path') await window.recallx.copyFilePath(file.file_id)
      else await window.recallx.copyFileText(file.file_id)
      setNotice(kind === 'path' ? 'File path copied' : 'Extracted text copied')
      window.setTimeout(() => setNotice(''), 1800)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not copy that content.') }
  }

  async function previewFile(file: RecallXSearchResult) {
    if (!window.recallx) return
    try { setQuickPreview({ result: file, preview: await window.recallx.getFilePreview(file.file_id) }) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The file preview could not be opened.') }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLElement>) {
    const list = query.trim() ? results : recentFiles
    if (event.key === 'Escape') { event.preventDefault(); if (quickPreview) setQuickPreview(null); else window.close(); return }
    if (event.key === 'ArrowDown' && list.length) { event.preventDefault(); setSelected(index => (index + 1) % list.length); return }
    if (event.key === 'ArrowUp' && list.length) { event.preventDefault(); setSelected(index => (index - 1 + list.length) % list.length); return }
    const current = list[selected]
    if (current && event.key === 'Enter' && event.ctrlKey && event.shiftKey) { event.preventDefault(); void revealFile(current); return }
    if (current && event.key.toLocaleLowerCase() === 'c' && event.ctrlKey && event.shiftKey) { event.preventDefault(); void copyAction(current, 'path'); return }
    if (current && event.key.toLocaleLowerCase() === 'c' && event.ctrlKey && event.altKey) { event.preventDefault(); void copyAction(current, 'text'); return }
    if (event.key === 'Enter' && !current && query.trim()) { event.preventDefault(); rememberQuery(); return }
    if (current && event.key === 'Enter') { event.preventDefault(); void openFile(current) }
  }

  const visibleFiles = query.trim() ? results : recentFiles
  return <main className="quick-recall" onKeyDown={handleKeyDown}>
    <header className="quick-recall-header"><Brand /><span className="quick-private"><LockKeyhole size={13} /> PRIVATE SEARCH</span><button className="quick-close" onClick={() => window.close()} aria-label="Close Quick Recall"><X size={17} /></button></header>
    <label className="quick-search-input"><Search size={21} /><input ref={inputRef} value={query} onChange={event => setQuery(event.target.value)} maxLength={300} placeholder="Search anything you remember…" autoComplete="off" /><kbd>ESC</kbd></label>
    {error && <p className="quick-error" role="status">{error}</p>}
    <section className="quick-results" aria-label={query.trim() ? 'Search results' : 'Recently opened files'}>
      {loading ? <div className="quick-empty"><span className="progress-track"><span className="progress-fill" /></span><span>Looking through your local library…</span></div> : visibleFiles.length ? <>
        <div className="quick-section-label">{query.trim() ? `${results.length} ${results.length === 1 ? 'MATCH' : 'MATCHES'}` : 'RECENTLY OPENED'}</div>
        {visibleFiles.map((file, index) => <article className={`quick-result ${selected === index ? 'active' : ''}`} key={`${file.file_id}-${index}`} onMouseEnter={() => setSelected(index)}>
          <button className="quick-result-open" onClick={() => void openFile(file)}><FileTypeIcon category={file.category} /><span className="quick-result-copy"><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}</small><span className="quick-snippet">{file.snippet}</span></span><span className="quick-result-date">{formatDate(file.modified_at)}</span></button>
          <div className="quick-result-actions"><button title="Quick preview" aria-label={`Preview ${file.name}`} onMouseDown={event => event.preventDefault()} onClick={() => void previewFile(file)}><Eye size={14} /></button><button title="Show in folder · Ctrl+Shift+Enter" aria-label={`Show ${file.name} in folder`} onMouseDown={event => event.preventDefault()} onClick={() => void revealFile(file)}><FolderOpen size={15} /></button><button title="Copy file path · Ctrl+Shift+C" aria-label={`Copy path for ${file.name}`} onMouseDown={event => event.preventDefault()} onClick={() => void copyAction(file, 'path')}><Copy size={14} /></button><button title="Copy extracted text · Ctrl+Alt+C" aria-label={`Copy text from ${file.name}`} onMouseDown={event => event.preventDefault()} onClick={() => void copyAction(file, 'text')}><FileText size={14} /></button></div>
        </article>)}
      </> : query.trim() ? <div className="quick-empty"><Search size={22} /><strong>No matches found</strong><span>Try fewer words or a different detail you remember.</span></div> : <div className="quick-empty"><History size={22} /><strong>Your recent files appear here</strong><span>Search your library, then open a result to add it to Quick Recall.</span></div>}
    </section>
    {!query.trim() && recentSearches.length > 0 && <section className="quick-recent-searches"><span>RECENT SEARCHES</span><div>{recentSearches.slice(0, 5).map(term => <button key={term} onClick={() => { setQuery(term); inputRef.current?.focus() }}><History size={13} />{term}</button>)}</div></section>}
    <footer className="quick-footer"><span><ArrowUp size={13} /><ArrowDown size={13} /> Navigate</span><span><CornerDownLeft size={13} /> Open</span><span><FolderOpen size={13} /> Reveal</span><span><Copy size={13} /> Copy</span><span className="quick-footer-notice">{notice || 'Your files stay on this device'}</span></footer>
    {quickPreview && <UniversalPreview result={quickPreview.result} preview={quickPreview.preview} query={query} onClose={() => setQuickPreview(null)} onCopy={() => void copyAction(quickPreview.result, 'text')} />}
  </main>
}

function App() {
  const quickSearch = new URLSearchParams(window.location.search).has('quick-search')
  return quickSearch ? <QuickRecallOverlay /> : <MainApp />
}

function MainApp() {
  const [page, setPage] = useState<Page>('home')
  const [showSampleLibrary, setShowSampleLibrary] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('recallx-theme') !== 'light')
  const [accentColor, setAccentColor] = useState(() => localStorage.getItem('recallx-accent') || 'violet')
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)
  const [resultView, setResultView] = useState<'list' | 'grid'>(() => localStorage.getItem('recallx-result-view') === 'grid' ? 'grid' : 'list')
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [productVersion, setProductVersion] = useState('')
  const preferencesDialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = preferencesDialog.current
    if (!dialog) return
    if (settingsOpen && !dialog.open) dialog.showModal()
    if (!settingsOpen && dialog.open) dialog.close()
  }, [settingsOpen])
  const [preferences, setPreferences] = useState<RecallXPreferences>({ quickSearchShortcut: 'CommandOrControl+Shift+Space', launchAtLogin: false })
  const [savingPreferences, setSavingPreferences] = useState(false)
  const [preferencesError, setPreferencesError] = useState('')
  const [discoverTab, setDiscoverTab] = useState<DiscoverTab>('declutter')
  const [discoveryResults, setDiscoveryResults] = useState<Partial<Record<DiscoverTab, DiscoveryResult>>>({})
  const discoveryRequests = useRef<Partial<Record<DiscoverTab, number>>>({})
  const discovery = discoveryResults[discoverTab]
  const [annotations, setAnnotations] = useState<RecallXAnnotation[]>([])
  const [privacyReport, setPrivacyReport] = useState<RecallXPrivacyReport | null>(null)
  const [dashboardProjects, setDashboardProjects] = useState<RecallXSavedProject[] | null>(null)
  const [dashboardMemoryPicks, setDashboardMemoryPicks] = useState<NonNullable<RecallXRediscoveryData['weekly']> | null>(null)
  const [dashboardRecommendationsPaused, setDashboardRecommendationsPaused] = useState(() => localStorage.getItem('recallx-recommendations-paused') === 'true')
  const [privacyModels, setPrivacyModels] = useState<RecallXPrivacyModels | null>(null)
  const [plugins, setPlugins] = useState<RecallXPlugin[]>([])
  const [ollamaPull, setOllamaPull] = useState<RecallXOllamaPull | null>(null)
  const [visualJob, setVisualJob] = useState<RecallXModelJob | null>(null)
  const [transcriptionJob, setTranscriptionJob] = useState<RecallXModelJob | null>(null)
  const [privacyLoading, setPrivacyLoading] = useState(false)
  const [privacyError, setPrivacyError] = useState('')
  const [serviceOnline, setServiceOnline] = useState(false)
  const [indexingStatus, setIndexingStatus] = useState<RecallXIndexingStatus | null>(null)
  const [folders, setFolders] = useState<FolderItem[]>([])
  const [activeFolderId, setActiveFolderId] = useState('')
  const [folderDropActive, setFolderDropActive] = useState(false)
  const folderDragDepth = useRef(0)
  const [scanId, setScanId] = useState('')
  const [scan, setScan] = useState<RecallXScan | null>(null)
  const [error, setError] = useState('')
  const [fileQuery, setFileQuery] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchSubmittedQuery, setSearchSubmittedQuery] = useState('')
  const [searchResults, setSearchResults] = useState<RecallXSearchResult[]>([])
  const [searchAlternatives, setSearchAlternatives] = useState<string[]>([])
  const [memoryRecommendedFiles, setMemoryRecommendedFiles] = useState<RecallXExploreFile[]>([])
  const [memoryRecommendedProjects, setMemoryRecommendedProjects] = useState<RecallXProject[]>([])
  const [searchHasRun, setSearchHasRun] = useState(false)
  const [searchIntent, setSearchIntent] = useState<string[]>([])
  const [selectedFileIds, setSelectedFileIds] = useState<number[]>([])
  const [searchSuggestions, setSearchSuggestions] = useState<string[]>([])
  const [searchHistory, setSearchHistory] = useState<RecallXSearchHistoryItem[]>([])
  const [showSearchSuggestions, setShowSearchSuggestions] = useState(false)
  const [activeSearchOption, setActiveSearchOption] = useState(-1)
  const [searchFilters, setSearchFilters] = useState<RecallXSearchFilters>({ sort: 'relevance' })
  const [searchMode, setSearchMode] = useState<'keyword' | 'semantic' | 'hybrid'>('keyword')
  const [semanticStatus, setSemanticStatus] = useState<RecallXSemanticStatus>({ model_name: 'BAAI/bge-small-en-v1.5', status: 'disabled', indexed_files: 0, total_files: 0, passage_count: 0, error: null })
  const [semanticJobId, setSemanticJobId] = useState('')
  const [semanticBusy, setSemanticBusy] = useState(false)
  const [answerStatus, setAnswerStatus] = useState<RecallXAnswerStatus>({ status: 'ollama_missing', model_name: 'qwen2.5:1.5b-instruct', ollama_installed: false, ollama_running: false, model_installed: false })
  const [answer, setAnswer] = useState<RecallXAnswer | null>(null)
  const [answerLoading, setAnswerLoading] = useState(false)
  const answerCancelledRef = useRef(false)
  const [askSessions, setAskSessions] = useState<RecallXChatSession[]>(() => { try { const value: unknown = JSON.parse(localStorage.getItem('recallx-ask-sessions') || '[]'); return Array.isArray(value) ? value.filter((item): item is RecallXChatSession => item && typeof item.id === 'string' && typeof item.title === 'string' && Array.isArray(item.history)).slice(0, 50) : [] } catch { return [] } })
  const [activeAskSessionId, setActiveAskSessionId] = useState(() => localStorage.getItem('recallx-active-ask-session') || '')
  const [askProjects, setAskProjects] = useState<RecallXSavedProject[]>([])
  const [askProjectId, setAskProjectId] = useState('')
  const [askHistory, setAskHistory] = useState<Array<{ role: 'user' | 'assistant'; content: string }>>(() => { try { const value: unknown = JSON.parse(localStorage.getItem('recallx-ask-history') || '[]'); return Array.isArray(value) ? value.filter((turn): turn is { role: 'user' | 'assistant'; content: string } => turn && ['user', 'assistant'].includes(turn.role) && typeof turn.content === 'string').slice(-100) : [] } catch { return [] } })
  const [imagePreview, setImagePreview] = useState<{ result: RecallXSearchResult; url: string } | null>(null)
  const [filePreview, setFilePreview] = useState<{ result: RecallXSearchResult; preview: RecallXFilePreview } | null>(null)
  const [similarResults, setSimilarResults] = useState<RecallXSearchResult[]>([])
  const [similarLoading, setSimilarLoading] = useState(false)
  const [similarSearched, setSimilarSearched] = useState(false)
  const [similarError, setSimilarError] = useState('')
  const [previewingFileId, setPreviewingFileId] = useState(0)
  const [searchLoading, setSearchLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [timelineFilters, setTimelineFilters] = useState<RecallXTimelineFilters>({ period: 'all' })
  const [timelineFiles, setTimelineFiles] = useState<RecallXSearchResult[]>([])
  const [dashboardRecentFiles, setDashboardRecentFiles] = useState<RecallXSearchResult[] | null>(null)
  const [timelineLoading, setTimelineLoading] = useState(false)
  const [timelineHasMore, setTimelineHasMore] = useState(false)
  const [collections, setCollections] = useState<RecallXSmartCollection[]>([])
  const [showCollectionForm, setShowCollectionForm] = useState(false)
  const [collectionName, setCollectionName] = useState('')

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('recallx-theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    const active = askSessions.find(session => session.id === activeAskSessionId) || askSessions[0]
    if (active) {
      setActiveAskSessionId(active.id)
      setAskHistory(active.history.slice(-100))
      setAskProjectId(active.project_id || '')
    } else if (askHistory.length) {
      const id = `chat-${Date.now()}`
      const migrated: RecallXChatSession = { id, title: askHistory.find(turn => turn.role === 'user')?.content.slice(0, 60) || 'Previous conversation', history: askHistory, updated_at: new Date().toISOString() }
      setAskSessions([migrated])
      setActiveAskSessionId(id)
      localStorage.setItem('recallx-ask-sessions', JSON.stringify([migrated]))
      localStorage.setItem('recallx-active-ask-session', id)
    }
  }, [])

  useEffect(() => {
    try {
      localStorage.setItem('recallx-ask-sessions', JSON.stringify(askSessions.slice(0, 50)))
      localStorage.setItem('recallx-active-ask-session', activeAskSessionId)
    } catch {}
  }, [askSessions, activeAskSessionId])

  useEffect(() => {
    if (page !== 'search' || !window.recallx) return
    let active = true
    void window.recallx.getCuratedProjects().then(projects => { if (active) setAskProjects(projects) }).catch(() => undefined)
    return () => { active = false }
  }, [page])

  useEffect(() => {
    const palette: Record<string, [string, string]> = { violet: ['#8b5cf6', '#a982ff'], cyan: ['#0891b2', '#22d3ee'], emerald: ['#059669', '#34d399'], rose: ['#e11d48', '#fb7185'], amber: ['#d97706', '#fbbf24'] }
    const [brand, hover] = palette[accentColor] || palette.violet
    document.documentElement.style.setProperty('--brand', brand)
    document.documentElement.style.setProperty('--brand-hover', hover)
    document.documentElement.style.setProperty('--leaf-ink', hover)
    localStorage.setItem('recallx-accent', accentColor)
  }, [accentColor])

  useEffect(() => {
    const onShortcut = (event: globalThis.KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setCommandPaletteOpen(value => !value)
      } else if (event.key === 'Escape') setCommandPaletteOpen(false)
    }
    window.addEventListener('keydown', onShortcut)
    return () => window.removeEventListener('keydown', onShortcut)
  }, [])

  useEffect(() => { localStorage.setItem('recallx-result-view', resultView) }, [resultView])

  useEffect(() => {
    let alive = true
    if (window.recallx) {
      void window.recallx.checkApi().then(async value => {
        if (!alive) return
        setServiceOnline(value)
        if (!value) return
        try {
          const [saved, semantic, localAnswer, savedCollections, history, savedAnnotations, localReport] = await Promise.all([window.recallx!.listFolders(), window.recallx!.getSemanticStatus(), window.recallx!.getAnswerStatus(), window.recallx!.listCollections(), window.recallx!.getSearchHistory(), window.recallx!.discover('favorites'), window.recallx!.getPrivacyReport(0)])
          if (alive) {
            setFolders(saved.map(folder => ({ folderId: folder.folder_id, name: folder.name, scan: folder.scan, watching: folder.watching })))
            setSemanticStatus(semantic)
            setAnswerStatus(localAnswer)
            setCollections(savedCollections)
            setSearchHistory(history)
            setAnnotations(savedAnnotations as RecallXAnnotation[])
            setPrivacyReport(localReport)
          }
        } catch {
          if (alive) setError('Your local index could not be opened. Check available disk space and restart RecallX.')
        }
      })
    }
    return () => { alive = false }
  }, [])

  useEffect(() => {
    if (!window.recallx) return
    void window.recallx.getPreferences().then(setPreferences).catch(() => {})
    void window.recallx.getAppVersion().then(setProductVersion).catch(() => {})
  }, [])

  useEffect(() => {
    if (page !== 'home' || !window.recallx) return
    let active = true
    const refreshDashboard = () => {
      void Promise.allSettled([
        window.recallx!.getPrivacyReport(0),
        window.recallx!.getAnswerStatus(),
        window.recallx!.getTimeline({ period: 'all', offset: 0 }),
        window.recallx!.getCuratedProjects(),
        window.recallx!.discover('rediscovery'),
      ]).then(([report, status, recent, projects, rediscovery]) => {
        if (!active) return
        if (report.status === 'fulfilled') setPrivacyReport(report.value)
        if (status.status === 'fulfilled') setAnswerStatus(status.value)
        if (recent.status === 'fulfilled') setDashboardRecentFiles(recent.value.slice(0, 5))
        if (projects.status === 'fulfilled') setDashboardProjects(projects.value)
        if (rediscovery.status === 'fulfilled') setDashboardMemoryPicks((rediscovery.value as RecallXRediscoveryData).weekly || [])
        setDashboardRecommendationsPaused(localStorage.getItem('recallx-recommendations-paused') === 'true')
      })
    }
    refreshDashboard()
    const timer = window.setInterval(refreshDashboard, 15000)
    return () => { active = false; window.clearInterval(timer) }
  }, [page])

  useEffect(() => {
    const query = searchQuery.trim()
    if (!showSearchSuggestions || !window.recallx || !/[\p{L}\p{N}_]{2,}$/u.test(query)) {
      setSearchSuggestions([])
      return
    }
    let alive = true
    const timer = window.setTimeout(() => {
      void window.recallx!.getSearchSuggestions(query).then(items => { if (alive) setSearchSuggestions(items) }).catch(() => { if (alive) setSearchSuggestions([]) })
    }, 160)
    return () => { alive = false; window.clearTimeout(timer) }
  }, [searchQuery, showSearchSuggestions])

  useEffect(() => {
    if (page !== 'folders' || !window.recallx) return
    let active = true
    const refresh = () => { void window.recallx!.getIndexingStatus().then(status => { if (active) setIndexingStatus(status) }).catch(() => {}) }
    refresh()
    const timer = window.setInterval(refresh, 4000)
    return () => { active = false; window.clearInterval(timer) }
  }, [page])

  useEffect(() => {
    if (page === 'discover') void loadDiscover(discoverTab)
    if (page === 'privacy') void loadPrivacyReport()
  }, [page, discoverTab])

  useEffect(() => {
    if (!scanId || !window.recallx) return
    let active = true
    let timer = 0
    const poll = async () => {
      try {
        const next = await window.recallx!.getScan(scanId)
        if (!active) return
        setScan(next)
        setFolders(current => current.map(folder => folder.folderId === activeFolderId ? { ...folder, scan: next } : folder))
        if (['complete', 'cancelled', 'error'].includes(next.status)) {
          if (next.status === 'complete') {
            void window.recallx!.getSemanticStatus().then(setSemanticStatus).catch(() => {})
            void window.recallx!.listFolders().then(saved => setFolders(saved.map(folder => ({ folderId: folder.folder_id, name: folder.name, scan: folder.scan, watching: folder.watching })))).catch(() => {})
            void loadPrivacyReport()
          }
          setScanId('')
        } else {
          timer = window.setTimeout(poll, 600)
        }
      } catch (reason) {
        if (active) {
          setError(reason instanceof Error ? reason.message : 'Could not read the scan status.')
          setScanId('')
        }
      }
    }
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [scanId, activeFolderId])

  useEffect(() => {
    if (!semanticJobId || !window.recallx) return
    let active = true
    let timer = 0
    const poll = async () => {
      try {
        const job = await window.recallx!.getSemanticIndexJob(semanticJobId)
        if (!active) return
        setSemanticStatus(current => ({ ...current, status: job.status === 'complete' ? 'ready' : job.status === 'failed' ? 'failed' : 'indexing', indexed_files: job.indexed_files, total_files: job.total_files, passage_count: job.passage_count, error: job.error || null }))
        if (job.status === 'complete' || job.status === 'failed') {
          setSemanticJobId('')
          setSemanticStatus(await window.recallx!.getSemanticStatus())
        } else timer = window.setTimeout(poll, 900)
      } catch (reason) {
        if (active) {
          setError(reason instanceof Error ? reason.message : 'Semantic indexing stopped unexpectedly.')
          setSemanticJobId('')
        }
      }
    }
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [semanticJobId])

  useEffect(() => {
    if (!ollamaPull?.job_id || !['queued', 'downloading'].includes(ollamaPull.status) || !window.recallx) return
    let active = true
    let timer = 0
    const poll = async () => {
      try {
        const status = await window.recallx!.getOllamaPullStatus(ollamaPull.job_id)
        if (!active) return
        setOllamaPull(status)
        if (['complete', 'failed'].includes(status.status)) {
          if (status.status === 'complete') {
            void loadPrivacyReport()
            void refreshAnswerStatus()
          }
        } else timer = window.setTimeout(poll, 1100)
      } catch (reason) {
        if (active) setOllamaPull(current => current ? { ...current, status: 'failed', error: reason instanceof Error ? reason.message : 'Model download status is unavailable.' } : current)
      }
    }
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [ollamaPull?.job_id])

  useEffect(() => {
    if (!visualJob?.job_id || !['queued', 'downloading', 'indexing', 'cancelling'].includes(visualJob.status) || !window.recallx) return
    let active = true
    let timer = 0
    const poll = async () => {
      try {
        const status = await window.recallx!.getVisualIndexJob(visualJob.job_id)
        if (!active) return
        setVisualJob(status)
        if (['complete', 'failed', 'cancelled'].includes(status.status)) void loadPrivacyReport()
        else timer = window.setTimeout(poll, 900)
      } catch (reason) { if (active) setPrivacyError(reason instanceof Error ? reason.message : 'Image indexing status is unavailable.') }
    }
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [visualJob?.job_id, visualJob?.status])

  useEffect(() => {
    if (!transcriptionJob?.job_id || !['queued', 'downloading', 'indexing', 'cancelling'].includes(transcriptionJob.status) || !window.recallx) return
    let active = true
    let timer = 0
    const poll = async () => {
      try {
        const status = await window.recallx!.getTranscriptionIndexJob(transcriptionJob.job_id)
        if (!active) return
        setTranscriptionJob(status)
        if (['complete', 'failed', 'cancelled'].includes(status.status)) void loadPrivacyReport()
        else timer = window.setTimeout(poll, 1100)
      } catch (reason) { if (active) setPrivacyError(reason instanceof Error ? reason.message : 'Transcription status is unavailable.') }
    }
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [transcriptionJob?.job_id, transcriptionJob?.status])

  const selectedFolder = folders.find(folder => folder.folderId === activeFolderId)
  const scanRunning = Boolean(scan && ['queued', 'scanning', 'cancelling'].includes(scan.status))
  const timelineGroups = useMemo(() => {
    const groups = new Map<string, RecallXSearchResult[]>()
    for (const file of timelineFiles) {
      const label = formatDate(file.modified_at)
      groups.set(label, [...(groups.get(label) || []), file])
    }
    return [...groups.entries()]
  }, [timelineFiles])
  const searchPrefix = searchQuery.match(/[\p{L}\p{N}_]+$/u)?.[0] || ''
  const searchOptions = [
    ...searchSuggestions.map(term => ({ kind: 'suggestion' as const, query: searchQuery.slice(0, searchQuery.length - searchPrefix.length) + term, id: `suggestion-${term}` })),
    ...searchHistory.filter(item => !searchSuggestions.some(term => (searchQuery.slice(0, searchQuery.length - searchPrefix.length) + term).toLocaleLowerCase() === item.query.toLocaleLowerCase())).map(item => ({ kind: 'history' as const, query: item.query, id: `history-${item.id}` })),
  ]

  async function loadDiscover(section: DiscoverTab = discoverTab) {
    if (!window.recallx) return
    const request = (discoveryRequests.current[section] ?? 0) + 1
    discoveryRequests.current[section] = request
    setDiscoveryResults(current => ({ ...current, [section]: { payload: null, loading: true, error: '' } }))
    try {
      const payload = await window.recallx.discover(section)
      if (request !== discoveryRequests.current[section]) return
      setDiscoveryResults(current => ({ ...current, [section]: { payload, loading: false, error: '' } }))
    } catch (reason) {
      if (request !== discoveryRequests.current[section]) return
      const error = reason instanceof Error ? reason.message : 'The discovery view could not be loaded.'
      setDiscoveryResults(current => ({ ...current, [section]: { payload: null, loading: false, error } }))
    }
  }

  async function loadPrivacyReport(offset = 0, append = false) {
    if (!window.recallx) return
    setPrivacyLoading(true)
    setPrivacyError('')
    try {
      const [next, models, savedPlugins] = await Promise.all([window.recallx.getPrivacyReport(offset), window.recallx.getPrivacyModels(), window.recallx.listPlugins()])
      setPrivacyReport(current => append && current ? { ...next, files: [...current.files, ...next.files] } : next)
      setPrivacyModels(models)
      setPlugins(savedPlugins)
    } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The local privacy report could not be loaded.') }
    finally { setPrivacyLoading(false) }
  }

  async function forgetIndexedFile(fileId: number, name: string) {
    try { if (await window.recallx?.forgetIndexedFile(fileId, name)) { setAnnotations(items => items.filter(item => item.file_id !== fileId)); await loadPrivacyReport() } }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The file could not be removed from the index.') }
  }

  async function removeIndexedFolder(folderId: string, name: string) {
    const bridge = window.recallx
    if (!bridge) return
    try { if (await bridge.removeIndexedFolder(folderId, name)) { setFolders((await bridge.listFolders()).map(folder => ({ folderId: folder.folder_id, name: folder.name, scan: folder.scan, watching: folder.watching }))); await loadPrivacyReport(); void bridge.getSemanticStatus().then(setSemanticStatus) } }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The indexed folder could not be removed.') }
  }

  async function clearLocalHistory() {
    try { if (await window.recallx?.clearPrivacyHistory()) { setSearchHistory([]); setAskHistory([]); setAskSessions([]); setActiveAskSessionId(''); localStorage.removeItem('recallx-ask-history'); localStorage.removeItem('recallx-ask-sessions'); localStorage.removeItem('recallx-active-ask-session'); localStorage.removeItem('recallx-quick-searches'); await loadPrivacyReport() } }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Local history could not be cleared.') }
  }

  async function resetLocalLibrary() {
    const bridge = window.recallx
    if (!bridge) return
    try { if (await bridge.resetPrivacyData()) { setFolders([]); setAnnotations([]); setCollections([]); setSearchHistory([]); setSearchResults([]); setTimelineFiles([]); setAnswer(null); setAskHistory([]); setAskSessions([]); setActiveAskSessionId(''); setPrivacyReport(null); localStorage.removeItem('recallx-ask-history'); localStorage.removeItem('recallx-ask-sessions'); localStorage.removeItem('recallx-active-ask-session'); localStorage.removeItem('recallx-quick-searches'); localStorage.removeItem('recallx-quick-files'); await loadPrivacyReport(); void bridge.getSemanticStatus().then(setSemanticStatus) } }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The RecallX library could not be reset.') }
  }

  async function backupLocalLibrary() {
    try { await window.recallx?.backupPrivacyData() }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The RecallX backup could not be created.') }
  }

  async function saveActivityPrivacy(enabled: boolean, retentionDays: number) {
    try { const saved = await window.recallx?.saveActivityPrivacy({ enabled, retentionDays }); if (saved) await loadPrivacyReport() }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Activity privacy settings could not be saved.') }
  }

  async function saveRuntimePrivacy(offlineMode: boolean, processingMode: 'balanced' | 'quiet') {
    try { const saved = await window.recallx?.saveRuntimePreferences({ offlineMode, processingMode }); if (saved) await loadPrivacyReport() }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Offline and processing settings could not be saved.') }
  }

  async function exportPrivacyDiagnostics() {
    try { await window.recallx?.exportDiagnostics() }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Diagnostics could not be exported.') }
  }

  async function installLocalPlugin() {
    try { const installed = await window.recallx?.installPlugin(); if (installed) setPlugins(await window.recallx!.listPlugins()) }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The search plugin could not be installed.') }
  }

  async function removeLocalPlugin(plugin: RecallXPlugin) {
    try { if (await window.recallx?.removePlugin(plugin.id, plugin.name)) setPlugins(await window.recallx!.listPlugins()) }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The search plugin could not be removed.') }
  }

  async function runLocalPluginAction(plugin: RecallXPlugin, action: RecallXPlugin['actions'][number]) {
    try {
      const results = await window.recallx?.runPluginSearch(plugin.id, action.id)
      if (!results) return
      setPage('search'); setSearchQuery(action.query); setSearchSubmittedQuery(action.query); setSearchResults(results); setSearchHasRun(true)
      setSearchIntent([`${plugin.name}: ${action.label}`])
    } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The plugin search could not run.') }
  }

  async function pullLocalOllamaModel() {
    try {
      const started = await window.recallx?.pullOllamaModel()
      if (started) setOllamaPull({ job_id: started.job_id, model_name: '', status: 'queued', phase: 'Waiting', progress: 0, total: 0, completed: 0 })
    } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The Ollama model could not be downloaded.') }
  }

  async function selectLocalOllamaModel(modelName: string) {
    try {
      await window.recallx?.selectOllamaAnswerModel(modelName)
      await refreshAnswerStatus()
      await loadPrivacyReport()
    } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The local answer model could not be selected.') }
  }

  async function startVisualIndex() {
    try { const started = await window.recallx?.startVisualIndex(); if (started) setVisualJob({ job_id: started.job_id, status: 'queued', phase: 'Waiting to index images', indexed_files: 0, total_files: 0, failed_files: 0, downloaded_bytes: 0, total_bytes: 0 }) }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Image search could not start.') }
  }
  async function saveVideoInterval(seconds: number) {
    try { const result = await window.recallx?.setVideoSamplingInterval(seconds); if (result?.job_id) setVisualJob({ job_id: result.job_id, status: 'queued', phase: 'Reindexing video scenes', indexed_files: 0, total_files: 0, failed_files: 0, downloaded_bytes: 0, total_bytes: 0 }); await loadPrivacyReport() }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Video sampling interval could not be saved.') }
  }
  async function cancelVisualIndex() { try { if (visualJob && window.recallx) setVisualJob(await window.recallx.cancelVisualIndex(visualJob.job_id)) } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Image indexing could not be cancelled.') } }
  async function removeVisualModel() { try { if (await window.recallx?.removeVisualModel()) { setVisualJob(null); await loadPrivacyReport() } } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The local image models could not be removed.') } }
  async function startTranscriptionIndex() {
    try { const started = await window.recallx?.startTranscriptionIndex(); if (started) setTranscriptionJob({ job_id: started.job_id, status: 'queued', phase: 'Waiting to transcribe media', indexed_files: 0, total_files: 0, failed_files: 0, downloaded_bytes: 0, total_bytes: 0 }) }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Local transcription could not start.') }
  }
  async function cancelTranscriptionIndex() { try { if (transcriptionJob && window.recallx) setTranscriptionJob(await window.recallx.cancelTranscriptionIndex(transcriptionJob.job_id)) } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Transcription could not be cancelled.') } }
  async function removeTranscriptionModel() { try { if (await window.recallx?.removeTranscriptionModel()) { setTranscriptionJob(null); await loadPrivacyReport() } } catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'Local transcripts could not be removed.') } }

  async function removeLocalOllamaModel(modelName: string) {
    try {
      if (await window.recallx?.removeOllamaModel(modelName)) {
        await Promise.all([loadPrivacyReport(), refreshAnswerStatus()])
      }
    }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The Ollama model could not be removed.') }
  }

  async function clearLocalModel() {
    const bridge = window.recallx
    if (!bridge) return
    try { if (await bridge.clearPrivacyModel()) { setSemanticStatus(await bridge.getSemanticStatus()); await loadPrivacyReport() } }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The meaning-search model could not be removed.') }
  }

  async function restoreLocalLibrary() {
    const bridge = window.recallx
    if (!bridge) return
    try { if (await bridge.restorePrivacyData()) { const [saved, localSemantic, savedCollections, savedAnnotations] = await Promise.all([bridge.listFolders(), bridge.getSemanticStatus(), bridge.listCollections(), bridge.discover('favorites')]); setFolders(saved.map(folder => ({ folderId: folder.folder_id, name: folder.name, scan: folder.scan, watching: folder.watching }))); setSemanticStatus(localSemantic); setCollections(savedCollections); setAnnotations(savedAnnotations as RecallXAnnotation[]); await loadPrivacyReport() } }
    catch (reason) { setPrivacyError(reason instanceof Error ? reason.message : 'The RecallX backup could not be restored.') }
  }

  async function openDiscoveredFile(fileId: number) {
    try { await window.recallx?.openFile(fileId) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'That file could not be opened.') }
  }

  async function reopenActivitySession(fileIds: number[]) {
    const ids = [...new Set(fileIds)].slice(0, 40)
    if (!window.recallx || !ids.length || !window.confirm(`Open ${ids.length} indexed files from this activity period?`)) return
    for (const id of ids) {
      try { await window.recallx.openFile(id) } catch { /* Continue so one missing item does not block the rest of the session. */ }
    }
  }

  async function updateAnnotation(fileId: number, annotation: Pick<RecallXAnnotation, 'pinned' | 'tags' | 'note'>) {
    if (!window.recallx) return
    try { const saved = await window.recallx.setFileAnnotation(fileId, annotation); setAnnotations(current => [...current.filter(item => item.file_id !== fileId), saved]); if (page === 'discover') await loadDiscover(discoverTab) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The file note could not be saved.') }
  }

  function toggleFavorite(fileId: number) {
    const previous = annotations.find(item => item.file_id === fileId)
    void updateAnnotation(fileId, { pinned: !previous?.pinned, tags: previous?.tags || [], note: previous?.note || '' })
  }

  async function moveToTrash(fileId: number): Promise<RecallXCleanupRecord | false> {
    if (!window.recallx) return false
    try { const moved = await window.recallx.moveToTrash(fileId); if (moved) { if (moved.cleanup_warning) setError(moved.cleanup_warning); await loadDiscover(discoverTab); if (searchHasRun) await runSearch(searchSubmittedQuery, searchFilters, searchMode) }; return moved }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The file could not be moved to the Recycle Bin.'); return false }
  }

  async function openRecycleBin() {
    try { if (!await window.recallx?.openRecycleBin()) setError('Opening the Recycle Bin is available in the Windows desktop app.') }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The Recycle Bin could not be opened.') }
  }

  function searchScreenshots() {
    setPage('search')
    setSearchQuery('')
    setSearchSubmittedQuery('')
    setSearchIntent([])
    setSearchHasRun(true)
    const filters = { ...searchFilters, category: 'Image' }
    setSearchFilters(filters)
    setSearchLoading(true)
    void window.recallx?.searchFiles('', filters).then(setSearchResults).catch(reason => setError(reason instanceof Error ? reason.message : 'Screenshot search could not be opened.')).finally(() => setSearchLoading(false))
  }

  function handleSearchInputKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape') { setShowSearchSuggestions(false); setActiveSearchOption(-1); return }
    if (event.key === 'ArrowDown' && searchOptions.length) {
      event.preventDefault(); setShowSearchSuggestions(true); setActiveSearchOption(index => (index + 1) % searchOptions.length)
    } else if (event.key === 'ArrowUp' && searchOptions.length) {
      event.preventDefault(); setShowSearchSuggestions(true); setActiveSearchOption(index => index <= 0 ? searchOptions.length - 1 : index - 1)
    } else if (event.key === 'Enter' && showSearchSuggestions && activeSearchOption >= 0 && searchOptions[activeSearchOption]) {
      event.preventDefault(); void executeSearch(searchOptions[activeSearchOption].query)
    }
  }

  async function chooseFolder() {
    setError('')
    if (!window.recallx) {
      setError('Folder selection is available in the RecallX desktop app. Open the app and try again.')
      return
    }
    setBusy(true)
    try {
      const selected = await window.recallx.selectFolder()
      if (!selected) return
      setPage('folders')
      setScanId('')
      setScan(null)
      setFileQuery('')
      if (!await window.recallx.checkApi()) {
        setServiceOnline(false)
        setError('The local scanner is offline. Start it using the API instructions below, then choose the folder again.')
        return
      }
      setServiceOnline(true)
      const started = await window.recallx.startScan(selected.folderId)
      const savedFolder = { folderId: started.folder_id, name: started.folder_name }
      setFolders(current => current.some(folder => folder.folderId === savedFolder.folderId) ? current : [...current, savedFolder])
      setActiveFolderId(savedFolder.folderId)
      setScan({ scan_id: started.scan_id, folder_name: started.folder_name, status: 'scanning', files_seen: 0, supported_count: 0, unsupported_count: 0, total_bytes: 0, errors_count: 0, file_types: {}, files: [], error: null })
      setScanId(started.scan_id)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'RecallX could not start the scan.')
    } finally {
      setBusy(false)
    }
  }

  async function addDroppedFolder(file: File | undefined) {
    folderDragDepth.current = 0
    setFolderDropActive(false)
    if (!file || !window.recallx) return
    setBusy(true)
    setError('')
    try {
      const started = await window.recallx.addDroppedFolder(file)
      const savedFolder = { folderId: started.folder_id, name: started.folder_name }
      setFolders(current => current.some(folder => folder.folderId === savedFolder.folderId) ? current : [...current, savedFolder])
      setActiveFolderId(savedFolder.folderId)
      setPage('folders')
      setScan({ scan_id: started.scan_id, folder_name: started.folder_name, status: 'scanning', files_seen: 0, supported_count: 0, unsupported_count: 0, total_bytes: 0, errors_count: 0, file_types: {}, files: [], error: null })
      setScanId(started.scan_id)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'RecallX could not add that folder.')
    } finally {
      setBusy(false)
    }
  }

  async function executeSearch(searchText: string) {
    const rawQuery = searchText.trim()
    const parsed = parseNaturalSearch(rawQuery)
    const folderClause = folders.flatMap(folder => [`in ${folder.name}`, `from ${folder.name}`, `inside ${folder.name}`].map(phrase => ({ folder, phrase })))
      .sort((left, right) => right.phrase.length - left.phrase.length)
      .find(item => parsed.query.toLocaleLowerCase().endsWith(item.phrase.toLocaleLowerCase()))
    if (folderClause) {
      parsed.query = parsed.query.slice(0, -folderClause.phrase.length).trim()
      parsed.filters.folderId = folderClause.folder.folderId
      parsed.intent.push(`Folder: ${folderClause.folder.name}`)
    }
    const query = parsed.query
    const requestedMode = parsed.memoryQuery && semanticStatus.status === 'ready' ? 'semantic' : searchMode
    if (parsed.memoryQuery && semanticStatus.status !== 'ready') parsed.intent.push('Build meaning search for stronger approximate-memory matches')
    const nextFilters = { ...searchFilters, ...parsed.filters }
    setPage('search')
    setShowSearchSuggestions(false)
    setError('')
    setSearchQuery(rawQuery)
    setSearchSubmittedQuery(query)
    setSearchFilters(nextFilters)
    setSearchIntent(parsed.intent)
    setSearchAlternatives([])
    setMemoryRecommendedFiles([])
    setMemoryRecommendedProjects([])
    setSearchHasRun(true)
    setAnswer(null)
    if (!query && !parsed.intent.length && !nextFilters.fileIds?.length) {
      setSearchResults([])
      return
    }
    if (!window.recallx) {
      setError('Search is available in the RecallX desktop app.')
      return
    }
    void window.recallx.recordSearchHistory(rawQuery).then(setSearchHistory).catch(() => {})
    setSearchLoading(true)
    try {
      if (requestedMode !== searchMode) setSearchMode(requestedMode)
      const results = await runSearch(query, nextFilters, query ? requestedMode : 'keyword')
      setSearchResults(results)
      if (!results.length) {
        const term = rawQuery.match(/[\p{L}\p{N}_]+$/u)?.[0] || ''
        try {
          const suggestions = await window.recallx.getSearchSuggestions(rawQuery)
          setSearchAlternatives([...new Set(suggestions.filter(item => item.toLocaleLowerCase() !== term.toLocaleLowerCase()).map(item => rawQuery.slice(0, rawQuery.length - term.length) + item))].slice(0, 4))
        } catch { setSearchAlternatives([]) }
        void Promise.all([window.recallx.discover('rediscovery'), window.recallx.discover('projects')]).then(([rediscovery, projects]) => {
          const queryTerms = rawQuery.toLocaleLowerCase().match(/[\p{L}\p{N}]{3,}/gu) || []
          const candidates = [...((rediscovery as RecallXRediscoveryData).weekly || []), ...((rediscovery as RecallXRediscoveryData).forgotten || [])]
          const rankedFiles = candidates.map(file => ({ file, score: queryTerms.filter(word => `${file.name} ${file.relative_path} ${file.folder_name}`.toLocaleLowerCase().includes(word)).length })).filter(item => item.score > 0).sort((a, b) => b.score - a.score).slice(0, 3).map(item => item.file)
          const rankedProjects = (projects as RecallXProject[]).map(project => ({ project, score: queryTerms.filter(word => `${project.name} ${project.summary} ${project.topics.join(' ')}`.toLocaleLowerCase().includes(word)).length })).filter(item => item.score > 0).sort((a, b) => b.score - a.score).slice(0, 3).map(item => item.project)
          setMemoryRecommendedFiles(rankedFiles)
          setMemoryRecommendedProjects(rankedProjects)
        }).catch(() => { setMemoryRecommendedFiles([]); setMemoryRecommendedProjects([]) })
      }
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Search could not reach the local index.') }
    finally { setSearchLoading(false) }
  }

  async function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await executeSearch(searchQuery)
  }

  async function deleteSearchHistoryItem(id: number) {
    if (!window.recallx) return
    try {
      await window.recallx.deleteSearchHistory(id)
      setSearchHistory(current => current.filter(item => item.id !== id))
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not remove that recent search.') }
  }

  async function clearSearchHistory() {
    if (!window.recallx) return
    try {
      await window.recallx.clearSearchHistory()
      setSearchHistory([])
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not clear recent searches.') }
  }

  async function updateSearchFilters(next: RecallXSearchFilters) {
    setSearchFilters(next)
    if (!searchHasRun || !window.recallx) return
    if (!searchSubmittedQuery.trim() && !next.folderId && !next.category && !next.modifiedAfter && !next.modifiedBefore && next.minSizeBytes == null && next.maxSizeBytes == null && !next.extension && !next.dominantColor && !next.fileIds?.length) {
      setSearchResults([])
      setSearchHasRun(false)
      return
    }
    setSearchLoading(true)
    setError('')
    try { setSearchResults(await runSearch(searchSubmittedQuery, next, searchSubmittedQuery ? searchMode : 'keyword')) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The filters could not be applied.') }
    finally { setSearchLoading(false) }
  }

  async function runSearch(query: string, filters: RecallXSearchFilters, mode: 'keyword' | 'semantic' | 'hybrid' = searchMode) {
    if (!window.recallx) throw new Error('Search is available in the RecallX desktop app.')
    return !query.trim() ? await window.recallx.searchFiles('', filters)
      : mode === 'semantic' ? await window.recallx.semanticSearch(query, filters)
        : mode === 'hybrid' && semanticStatus.status === 'ready' ? await window.recallx.hybridSearch(query, filters)
          : await window.recallx.searchFiles(query, filters)
  }

  async function loadTimeline(filters = timelineFilters, append = false) {
    if (!window.recallx) return
    setTimelineLoading(true)
    setError('')
    const offset = append ? timelineFiles.length : 0
    try {
      const next = await window.recallx.getTimeline({ ...filters, offset })
      setTimelineFiles(current => append ? [...current, ...next] : next)
      setTimelineHasMore(next.length === 100)
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The knowledge timeline could not be loaded.') }
    finally { setTimelineLoading(false) }
  }

  async function saveSmartCollection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!window.recallx || !searchSubmittedQuery.trim()) return
    try {
      const created = await window.recallx.createCollection({ name: collectionName.trim(), query: searchSubmittedQuery, folderId: searchFilters.folderId, category: searchFilters.category, sort: searchFilters.sort, filters: { modifiedAfter: searchFilters.modifiedAfter, modifiedBefore: searchFilters.modifiedBefore, minSizeBytes: searchFilters.minSizeBytes, maxSizeBytes: searchFilters.maxSizeBytes, extension: searchFilters.extension, dominantColor: searchFilters.dominantColor } })
      setCollections(current => [created, ...current])
      setCollectionName('')
      setShowCollectionForm(false)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'The collection could not be saved.') }
  }

  async function openSmartCollection(collection: RecallXSmartCollection) {
    const filters: RecallXSearchFilters = { ...(collection.filters || {}), folderId: collection.folder_id || undefined, category: collection.category || undefined, sort: collection.sort }
    setSearchFilters(filters)
    setSearchQuery(collection.query)
    setSearchSubmittedQuery(collection.query)
    setSearchHasRun(true)
    setSearchIntent([])
    setAnswer(null)
    setPage('search')
    setSearchLoading(true)
    try { setSearchResults(await runSearch(collection.query, filters)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'This collection could not be opened.') }
    finally { setSearchLoading(false) }
  }

  async function removeSmartCollection(collectionId: string) {
    if (!window.recallx) return
    try {
      await window.recallx.deleteCollection(collectionId)
      setCollections(current => current.filter(collection => collection.id !== collectionId))
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'This collection could not be removed.') }
  }

  function startNewAskSession() {
    const id = `chat-${Date.now()}`
    const session: RecallXChatSession = { id, title: 'New conversation', history: [], updated_at: new Date().toISOString(), project_id: askProjectId || undefined }
    setAskSessions(current => [session, ...current].slice(0, 50))
    setActiveAskSessionId(id)
    setAskHistory([])
    setAnswer(null)
  }

  function switchAskSession(id: string) {
    const session = askSessions.find(item => item.id === id)
    if (!session) return
    setActiveAskSessionId(id)
    setAskHistory(session.history.slice(-100))
    setAskProjectId(session.project_id || '')
    setAnswer(null)
  }

  function deleteAskSession(id: string) {
    const session = askSessions.find(item => item.id === id)
    if (!session || !window.confirm(`Delete the local conversation “${session.title}”?`)) return
    const next = askSessions.filter(item => item.id !== id)
    setAskSessions(next)
    localStorage.setItem('recallx-ask-sessions', JSON.stringify(next))
    if (activeAskSessionId === id) {
      setActiveAskSessionId('')
      setAskHistory([])
      setAnswer(null)
      localStorage.removeItem('recallx-active-ask-session')
      localStorage.removeItem('recallx-ask-history')
    }
  }

  function cancelAskAnswer() {
    answerCancelledRef.current = true
    setAnswer(null)
    void window.recallx?.cancelAnswer()
  }

  async function askLocalModel() {
    const rawQuery = searchQuery.trim() || searchSubmittedQuery.trim()
    const parsed = parseNaturalSearch(rawQuery)
    const query = parsed.query
    const answerFilters = { ...searchFilters, ...parsed.filters, projectId: askProjectId || undefined }
    if (!query) { setError('Add a question or search term to ask your files.'); return }
    if (!query || !window.recallx) return
    setPage('search')
    setError('')
    setSearchQuery(query)
    setSearchSubmittedQuery(query)
    setAnswer(null)
    answerCancelledRef.current = false
    setAnswerLoading(true)
    setSearchLoading(true)
    const stopAnswerStream = window.recallx.onAnswerStream(event => {
      if (event.type === 'sources') setAnswer({ answer: '', sources: event.sources, model_name: event.model_name })
      else if (event.type === 'delta') setAnswer(current => current ? { ...current, answer: current.answer + event.text } : { answer: event.text, sources: [], model_name: 'qwen2.5:1.5b-instruct' })
    })
    try {
      const userTurn = { role: 'user' as const, content: query }
      const [nextAnswer, nextResults] = await Promise.all([window.recallx.answerQuestion(query, answerFilters, askHistory), runSearch(query, answerFilters, searchMode)])
      if (answerCancelledRef.current) return
      setAnswer(nextAnswer)
      setSearchResults(nextResults)
      const nextHistory = [...askHistory, userTurn, { role: 'assistant' as const, content: nextAnswer.answer }].slice(-100)
      const id = activeAskSessionId || `chat-${Date.now()}`
      const existing = askSessions.find(session => session.id === id)
      const session: RecallXChatSession = { id, title: existing?.title && existing.title !== 'New conversation' ? existing.title : userTurn.content.slice(0, 60), history: nextHistory, updated_at: new Date().toISOString(), project_id: askProjectId || undefined }
      const nextSessions = [session, ...askSessions.filter(item => item.id !== id)].slice(0, 50)
      setAskHistory(nextHistory)
      setActiveAskSessionId(id)
      setAskSessions(nextSessions)
      try { localStorage.setItem('recallx-ask-history', JSON.stringify(nextHistory)); localStorage.setItem('recallx-ask-sessions', JSON.stringify(nextSessions)) } catch {}
    }
    catch (reason) { if (!answerCancelledRef.current) setError(reason instanceof Error ? reason.message : 'The local model could not answer this question.') }
    finally { stopAnswerStream(); setAnswerLoading(false); setSearchLoading(false) }
  }

  async function refreshAnswerStatus() {
    if (!window.recallx) return
    try { setAnswerStatus(await window.recallx.getAnswerStatus()) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not check local AI setup.') }
  }

  async function updateSearchMode(mode: 'keyword' | 'semantic' | 'hybrid') {
    setSearchMode(mode)
    if (!searchHasRun || !window.recallx) return
    setSearchLoading(true)
    setError('')
    try { setSearchResults(await runSearch(searchSubmittedQuery, searchFilters, searchSubmittedQuery ? mode : 'keyword')) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Search could not be completed.') }
    finally { setSearchLoading(false) }
  }

  async function startSemanticIndex() {
    if (!window.recallx) return
    setSemanticBusy(true)
    setError('')
    try {
      const job = await window.recallx.startSemanticIndex()
      setSemanticStatus(current => ({ ...current, status: 'indexing', error: null }))
      setSemanticJobId(job.job_id)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'The local meaning index could not be started.') }
    finally { setSemanticBusy(false) }
  }

  async function openFilePreview(result: RecallXSearchResult) {
    if (!window.recallx) return
    setPreviewingFileId(result.file_id)
    try {
      const preview = await window.recallx.getFilePreview(result.file_id)
      if (preview.kind !== 'image') {
        setFilePreview({ result, preview })
        return
      }
      setSimilarResults([])
      setSimilarSearched(false)
      setSimilarError('')
      setImagePreview({ result, url: preview.dataUrl || '' })
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The image preview could not be opened.') }
    finally { setPreviewingFileId(0) }
  }

  async function openAnswerSource(source: RecallXAnswerSource) {
    if (!window.recallx) return
    const existing = searchResults.find(result => result.file_id === source.file_id)
    const extension = source.name.split('.').pop()?.toUpperCase() || ''
    const result: RecallXSearchResult = existing || { file_id: source.file_id, folder_id: '', folder_name: source.folder_name, name: source.name, relative_path: source.relative_path, extension, category: 'Document', size_bytes: 0, modified_at: '', snippet: source.snippet, ocr_lines: [], source_references: source.source_references || [] }
    try { const preview = await window.recallx.getFilePreview(source.file_id); setFilePreview({ result, preview }) }
    catch { await openDiscoveredFile(source.file_id) }
  }

  async function rateSearchResult(fileId: number, rating: -1 | 1) {
    if (!window.recallx || !searchSubmittedQuery.trim()) return
    try {
      await window.recallx.setSearchFeedback(searchSubmittedQuery, fileId, rating)
      setSearchResults(current => current.map(result => result.file_id === fileId ? { ...result, feedback_rating: rating } : result))
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Your search feedback could not be saved.') }
  }

  async function saveAppPreferences(event: FormEvent) {
    event.preventDefault()
    if (!window.recallx) return
    setSavingPreferences(true)
    setPreferencesError('')
    try { setPreferences(await window.recallx.savePreferences(preferences)); setSettingsOpen(false) }
    catch (reason) { setPreferencesError(reason instanceof Error ? reason.message : 'Preferences could not be saved.') }
    finally { setSavingPreferences(false) }
  }

  async function findSimilarImages() {
    if (!window.recallx || !imagePreview) return
    setSimilarLoading(true)
    setSimilarError('')
    setSimilarSearched(true)
    try { setSimilarResults(await window.recallx.findSimilarImages(imagePreview.result.file_id)) }
    catch (reason) { setSimilarError(reason instanceof Error ? reason.message : 'Visual matches could not be found.') }
    finally { setSimilarLoading(false) }
  }

  async function stopScan() {
    if (!scan || !window.recallx) return
    try { setScan(await window.recallx.cancelScan(scan.scan_id)) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'The scan could not be stopped.') }
  }

  async function openFolder(folder: FolderItem) {
    setActiveFolderId(folder.folderId)
    setPage('folders')
    setScan(folder.scan || null)
    setFileQuery('')
    setScanId(folder.scan && ['queued', 'scanning', 'cancelling'].includes(folder.scan.status) ? folder.scan.scan_id : '')
  }

  return <div className="app-shell" onDragEnter={event => { if (event.dataTransfer.types.includes('Files')) { event.preventDefault(); folderDragDepth.current += 1; setFolderDropActive(true) } }} onDragOver={event => { if (event.dataTransfer.types.includes('Files')) event.preventDefault() }} onDragLeave={event => { if (event.dataTransfer.types.includes('Files')) { folderDragDepth.current = Math.max(0, folderDragDepth.current - 1); if (!folderDragDepth.current) setFolderDropActive(false) } }} onDrop={event => { if (event.dataTransfer.files.length) { event.preventDefault(); void addDroppedFolder(event.dataTransfer.files[0]) } }}>
    <aside className="sidebar">
      <div className="sidebar-brand"><Brand /><span className="brand-caption">PRIVATE FILE SEARCH</span></div>
      <div className="workspace-card"><span className="workspace-avatar">V</span><span className="workspace-text"><strong>My workspace</strong><small>Your personal library</small></span><span className="workspace-chevron"><ChevronRight size={15} /></span></div>
      <p className="sidebar-label">MENU</p>
      <nav className="side-nav" aria-label="Main navigation">
        <button className={page === 'home' ? 'nav-link active' : 'nav-link'} title="Getting started" aria-label="Getting started" onClick={() => setPage('home')}><span className="nav-symbol"><Folder size={17} /></span>Getting started</button>
        <button className={page === 'search' ? 'nav-link active' : 'nav-link'} title="Search your files" aria-label="Search your files" onClick={() => setPage('search')}><span className="nav-symbol"><Search size={17} /></span>Search</button>
        <button className={page === 'folders' ? 'nav-link active' : 'nav-link'} title="My folders" aria-label="My folders" onClick={() => setPage('folders')}><span className="nav-symbol"><HardDrive size={17} /></span>My folders<span className="nav-badge">{folders.length}</span></button>
        <button className={page === 'timeline' ? 'nav-link active' : 'nav-link'} title="Knowledge timeline" aria-label="Knowledge timeline" onClick={() => { setPage('timeline'); void loadTimeline() }}><span className="nav-symbol"><Clock3 size={17} /></span>Timeline</button>
        <button className={page === 'discover' ? 'nav-link active' : 'nav-link'} title="Discover memories" aria-label="Discover memories" onClick={() => setPage('discover')}><span className="nav-symbol"><Sparkles size={17} /></span>Discover</button>
        <button className={page === 'privacy' ? 'nav-link active' : 'nav-link'} title="Privacy center" aria-label="Privacy center" onClick={() => setPage('privacy')}><span className="nav-symbol"><ShieldCheck size={17} /></span>Privacy center</button>
        <button className={page === 'collections' ? 'nav-link active' : 'nav-link'} title="Smart collections" aria-label="Smart collections" onClick={() => setPage('collections')}><span className="nav-symbol"><Bookmark size={17} /></span>Collections<span className="nav-badge">{collections.length}</span></button>
      </nav>
      <div className="sidebar-tip"><span className="tip-icon"><LockKeyhole size={16} /></span><strong>Your files stay yours</strong><p>RecallX indexes files on this computer. It never uploads them.</p></div>
      <div className="sidebar-footer"><span className="profile-avatar">V</span><span className="profile-copy"><strong>Personal workspace</strong><small>Local library</small></span><span className="local-indicator" title="Stored on this device" /></div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="breadcrumb"><span>My workspace</span><ChevronRight size={15} /><strong>{{ home: 'Getting started', folders: 'My folders', search: 'Search', timeline: 'Timeline', collections: 'Collections', discover: 'Discover', privacy: 'Privacy center' }[page]}</strong></div><div className="topbar-right"><StatusPill online={serviceOnline} /><button className="palette-trigger" onClick={() => setCommandPaletteOpen(true)}><Command size={14} /><span>Commands</span><kbd>Ctrl K</kbd></button><button className="theme-button" onClick={() => { setPreferencesError(''); setSettingsOpen(true) }}><Settings2 size={17} /><span>Preferences</span></button><ThemeButton dark={dark} onToggle={() => setDark(value => !value)} /></div></header>
      <div className="page-content">
        {page === 'home' ? <>
          <section className="intro-block"><div><p className="page-eyebrow">A CLEARER WAY TO FIND YOUR FILES</p><h1>Welcome to RecallX</h1><p className="intro-copy">Add a folder, then search the words and ideas inside your files.</p></div><span className="phase-chip"><span /> LOCAL DISCOVERY · YOUR LIBRARY</span></section>
          <section className="welcome-hero"><div className="hero-copy"><span className="step-label"><span className="step-dot">1</span> YOUR FIRST STEP</span><h2>Choose a folder<br />to get started.</h2><p>Pick a folder you use often, like Documents, Downloads, or a class project. You can add more later.</p><button className="primary-button" onClick={chooseFolder} disabled={busy || scanRunning || semanticStatus.status === 'indexing'}><Plus size={18} />{busy ? 'Opening folder picker…' : 'Choose a folder'}<ArrowRight size={16} /></button><span className="button-caption"><ShieldCheck size={15} /> Nothing is moved or uploaded.</span></div><MemoryIllustration /><div className="hero-privacy"><LockKeyhole size={15} /><strong>Private by design</strong><span>Searchable text is extracted and stored locally.</span></div></section>
          <section className="dashboard-shortcuts"><div className="section-heading"><div><p className="section-kicker">YOUR RECALLX DASHBOARD</p><h2>Your library at a glance</h2><p className="section-description">Pick up where you left off or revisit a useful corner of your library.</p></div></div><div className="dashboard-grid"><article><span className="dashboard-number">{folders.length}</span><strong>Watched folders</strong><small>Chosen by you · stored locally</small><button onClick={() => setPage('folders')}>Manage folders<ArrowRight size={13} /></button></article><article><span className="dashboard-number">{annotations.filter(item => item.pinned).length}</span><strong>Pinned memories</strong><small>Notes and tags you saved</small><button onClick={() => { setDiscoverTab('favorites'); setPage('discover') }}>Open pinned<ArrowRight size={13} /></button></article><article><span className="dashboard-number"><Sparkles size={22} /></span><strong>Rediscover something</strong><small>Reconnect older files with today’s work</small><button onClick={() => { setDiscoverTab('rediscovery'); setPage('discover') }}>Rediscover<ArrowRight size={13} /></button></article><article><span className="dashboard-number"><HardDrive size={22} /></span><strong>Make room</strong><small>Review large files and duplicates</small><button onClick={() => { setDiscoverTab('declutter'); setPage('discover') }}>Review storage<ArrowRight size={13} /></button></article><article><span className="dashboard-number"><Sparkles size={22} /></span><strong>Try sample library</strong><small>Fictional demo content · never added to your library</small><button onClick={() => setShowSampleLibrary(true)}>Explore sample files<ArrowRight size={13} /></button></article></div></section><section className="dashboard-snapshot" aria-label="Current library status"><article><span>Indexed files</span><strong>{privacyReport ? privacyReport.file_count.toLocaleString() : '—'}</strong><small>{privacyReport ? `${formatBytes(privacyReport.indexed_file_bytes)} indexed locally` : 'Connecting to your local library'}</small></article><article><span>Saved searches</span><strong>{collections.length.toLocaleString()}</strong><small>Searches you chose to keep</small><button onClick={() => setPage('collections')}>Open saved searches<ArrowRight size={13} /></button></article><article><span>Recent searches</span><strong>{searchHistory.length.toLocaleString()}</strong><small>Saved on this device</small><button onClick={() => setPage('search')}>Search your files<ArrowRight size={13} /></button></article><article aria-live="polite"><span>Index status</span><strong>{scanRunning ? 'Working' : folders.length ? 'Ready' : 'Get started'}</strong><small>{scanRunning ? 'Your selected folders are being indexed' : `${folders.length} watched folders`}</small><button onClick={() => setPage(scanRunning ? 'folders' : 'privacy')}>{scanRunning ? 'View progress' : 'Local AI & privacy'}<ArrowRight size={13} /></button></article><article><span>Optional local answers</span><strong>{answerStatus.status === 'ready' ? 'Ready' : answerStatus.ollama_running ? 'Model needed' : 'Not configured'}</strong><small>{answerStatus.status === 'ready' ? `Using ${answerStatus.model_name}` : 'Ollama is optional and local'}</small><button onClick={() => setPage('privacy')}>Manage local AI<ArrowRight size={13} /></button></article></section><section className="dashboard-recent" aria-labelledby="dashboard-recent-title"><div className="section-title-row"><div><p className="section-kicker">FROM YOUR LOCAL INDEX</p><h2 id="dashboard-recent-title">Recently modified files</h2></div><button className="clear-filters" onClick={() => { setTimelineFilters({ period: 'all' }); setPage('timeline'); void loadTimeline({ period: 'all' }) }}>Open timeline<ArrowRight size={13} /></button></div>{dashboardRecentFiles === null ? <p className="section-description">Loading recent files from your local index…</p> : dashboardRecentFiles.length ? <div className="dashboard-recent-list">{dashboardRecentFiles.map(file => <article key={file.file_id}><FileTypeIcon category={file.category} /><button className="dashboard-recent-file" onClick={() => void openDiscoveredFile(file.file_id)}><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}</small></button><time>{formatDate(file.modified_at)}</time></article>)}</div> : <div className="dashboard-recent-empty"><FileText size={18} /><strong>{folders.length ? 'No indexed files yet' : 'Add a folder to start your library'}</strong><span>{folders.length ? 'Your indexed files will appear here, ordered by modification date.' : 'Choose folders to index, or try the clearly labeled fictional sample library.'}</span><button className="collection-open" onClick={() => { if (folders.length) { setTimelineFilters({ period: 'all' }); setPage('timeline'); void loadTimeline({ period: 'all' }) } else setPage('folders') }}>{folders.length ? 'Browse the timeline' : 'Choose folders'}<ArrowRight size={13} /></button></div>}</section>
          <section className="dashboard-data-grid" aria-label="Personal library data">
            <article className="dashboard-data-card"><header><div><p className="section-kicker">LOCAL STORAGE</p><h2>Space by file type</h2></div><button className="clear-filters" onClick={() => { setDiscoverTab('declutter'); setPage('discover') }}>Review<ArrowRight size={13} /></button></header>{privacyReport?.category_breakdown.length ? privacyReport.category_breakdown.slice(0, 6).map(item => <div className="dashboard-storage-row" key={item.category}><span>{item.category}</span><strong>{formatBytes(item.size_bytes)}</strong><small>{item.file_count.toLocaleString()} files</small></div>) : <p className="section-description">{privacyReport ? 'No indexed storage yet.' : 'Loading local storage totals…'}</p>}</article>
            <article className="dashboard-data-card"><header><div><p className="section-kicker">YOUR BOOKMARKS</p><h2>Pinned files</h2></div><button className="clear-filters" onClick={() => { setDiscoverTab('favorites'); setPage('discover') }}>All pins<ArrowRight size={13} /></button></header>{annotations.filter(item => item.pinned).slice(0, 3).map(item => <button className="dashboard-data-link" key={item.file_id} onClick={() => void openDiscoveredFile(item.file_id)}><Bookmark size={14} /><span><strong>{item.name}</strong><small>{item.folder_name}</small></span></button>)}{!annotations.some(item => item.pinned) && <p className="section-description">Pinned files you save will appear here.</p>}</article>
            <article className="dashboard-data-card"><header><div><p className="section-kicker">SAVED WORKSPACES</p><h2>Projects</h2></div><button className="clear-filters" onClick={() => { setDiscoverTab('projects'); setPage('discover') }}>Open projects<ArrowRight size={13} /></button></header>{dashboardProjects === null ? <p className="section-description">Loading saved projects…</p> : dashboardProjects.length ? dashboardProjects.slice(0, 3).map(project => <button className="dashboard-data-link" key={project.id} onClick={() => { setDiscoverTab('projects'); setPage('discover') }}><FolderOpen size={14} /><span><strong>{project.name}</strong><small>{project.members.length} saved file references</small></span></button>) : <p className="section-description">No saved projects yet. Curate one in Discover → Projects.</p>}</article>
            <article className="dashboard-data-card"><header><div><p className="section-kicker">LOCAL RECALL</p><h2>Memory recommendations</h2></div><button className="clear-filters" onClick={() => { setDiscoverTab('rediscovery'); setPage('discover'); void loadDiscover('rediscovery') }}>Explore<ArrowRight size={13} /></button></header>{dashboardRecommendationsPaused ? <p className="section-description">Recommendations are paused in this app profile.</p> : dashboardMemoryPicks === null ? <p className="section-description">Loading evidence-based suggestions…</p> : dashboardMemoryPicks.length ? dashboardMemoryPicks.slice(0, 3).map(item => <button className="dashboard-data-link" key={item.file_id} onClick={() => void openDiscoveredFile(item.file_id)}><Sparkles size={14} /><span><strong>{item.name}</strong><small>{item.explanation}</small></span></button>) : <p className="section-description">No recommendations yet. They appear when RecallX has enough indexed memories.</p>}</article>
            <article className="dashboard-data-card"><header><div><p className="section-kicker">SEARCH HISTORY</p><h2>Recent searches</h2></div><button className="clear-filters" onClick={() => setPage('search')}>Search<ArrowRight size={13} /></button></header>{searchHistory.slice(0, 3).map(item => <button className="dashboard-data-link" key={item.id} onClick={() => { setSearchQuery(item.query); setPage('search'); window.setTimeout(() => document.getElementById('library-search-input')?.focus(), 40) }}><History size={14} /><span><strong>{item.query}</strong><small>{formatDate(item.searched_at)}</small></span></button>)}{!searchHistory.length && <p className="section-description">Your local search history will appear here after your first search.</p>}</article>
          </section>
          {error && <div className="notice error-notice"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError('')} aria-label="Dismiss message"><X size={16} /></button></div>}
          {!serviceOnline && <section className="setup-note"><div className="setup-note-icon"><HardDrive size={18} /></div><div><strong>One small setup step</strong><p>Start the local scanner once before adding a folder. It runs only on this computer.</p><code>cd backend&nbsp; · &nbsp;uvicorn recallx_api.main:app --host 127.0.0.1 --port 8765</code></div></section>}
          <section className="steps-section"><div className="section-heading"><div><p className="section-kicker">SIMPLE BY DESIGN</p><h2>Here’s how RecallX works</h2><p className="section-description">No setup wizard, no cloud account. Just three small steps.</p></div></div><div className="steps-grid">
            <article className="step-card current"><span className="step-number">01</span><div className="step-card-icon icon-folder"><Folder size={20} /></div><h3>Add a folder</h3><p>You choose exactly which folder RecallX can look at.</p><span className="step-state">YOUR CHOICE</span></article>
            <article className="step-card"><span className="step-number">02</span><div className="step-card-icon icon-scan"><Search size={20} /></div><h3>Index your files</h3><p>Text is extracted locally for documents you can search.</p><span className="step-state upcoming">ON THIS DEVICE</span></article>
            <article className="step-card"><span className="step-number">03</span><div className="step-card-icon icon-find"><Clock3 size={20} /></div><h3>Find what you remember</h3><p>Search file names, folders, and indexed document text.</p><span className="step-state upcoming">PRIVATE SEARCH</span></article>
          </div></section>
          <section className="formats-section"><div className="formats-heading"><div><p className="section-kicker">WHAT CAN I ADD?</p><h2>Common file types are welcome</h2></div><p>Unsupported files are simply skipped.</p></div><div className="format-grid">{fileGroups.map(group => { const Icon = group.icon; return <article className="format-card" key={group.title}><span className={`format-icon ${group.tint}`}><Icon size={19} /></span><span><strong>{group.title}</strong><small>{group.formats}</small></span></article> })}</div><p className="format-footnote">ZIP and EPUB archives are read safely in place: text files are indexed without extracting archive contents to disk.</p></section>
        </> : page === 'search' ? <>
          <section className="intro-block search-intro"><div><p className="page-eyebrow">FIND ANYTHING. EVEN WHAT YOU FORGOT.</p><h1>Search your memory</h1><p className="intro-copy">Search names, folders, document text, and words recognized in screenshots.</p></div><span className="phase-chip"><span /> PRIVATE · ON THIS DEVICE</span></section>
          <div className="search-composer" onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setShowSearchSuggestions(false) }}>
            <form className="library-search" onSubmit={submitSearch}><label htmlFor="library-search-input"><Search size={19} /><input id="library-search-input" role="combobox" aria-autocomplete="list" aria-expanded={showSearchSuggestions && searchOptions.length > 0} aria-controls="search-suggestion-list" aria-activedescendant={activeSearchOption >= 0 ? searchOptions[activeSearchOption]?.id : undefined} onFocus={() => setShowSearchSuggestions(true)} onKeyDown={handleSearchInputKeyDown} value={searchQuery} onChange={event => { setSearchQuery(event.target.value); setSearchSuggestions([]); setShowSearchSuggestions(true); setActiveSearchOption(-1); setSearchSubmittedQuery(''); setSearchHasRun(false); setSearchIntent([]); setSearchResults([]); setSearchAlternatives([]); setAnswer(null) }} placeholder="Try “invoices from last month”, “I remember a blue screenshot”, or “PDF files over 5 MB”…" autoComplete="off" /></label><button className="primary-button" type="submit" disabled={searchLoading || answerLoading || !searchQuery.trim()}>{searchLoading ? 'Searching…' : 'Search'}<ArrowRight size={16} /></button><button className="answer-button" type="button" onClick={() => answerLoading ? cancelAskAnswer() : void askLocalModel()} disabled={!answerLoading && (answerStatus.status !== 'ready' || !searchQuery.trim())}>{answerLoading ? <X size={15} /> : <Sparkles size={15} />}{answerLoading ? 'Cancel answer' : 'Ask my files'}</button></form>
            {searchQuery.trim() && <div className="ask-session-controls"><span><LockKeyhole size={13} /> Private chat history · saved on this device</span><select aria-label="Choose a saved project for this conversation" value={askProjectId} onChange={event => setAskProjectId(event.target.value)}><option value="">All indexed files</option>{askProjects.map(project => <option key={project.id} value={project.id}>{project.name} · {project.members.length} files</option>)}</select><select aria-label="Choose an Ask Your Files conversation" value={activeAskSessionId} onChange={event => switchAskSession(event.target.value)}><option value="">New conversation</option>{askSessions.map(session => <option key={session.id} value={session.id}>{session.title}</option>)}</select><button className="collection-open" onClick={startNewAskSession}><Plus size={13} /> New chat</button>{activeAskSessionId && <button className="collection-delete" aria-label="Delete this local conversation" title="Delete this local conversation" onClick={() => deleteAskSession(activeAskSessionId)}><Trash2 size={15} /></button>}</div>}
            {showSearchSuggestions && searchOptions.length > 0 && <div className="search-suggestion-panel" id="search-suggestion-list" role="listbox" aria-label="Search suggestions and recent searches">
              {searchSuggestions.length > 0 && <div className="search-suggestion-group"><span className="search-suggestion-heading">SUGGESTED TERMS</span>{searchSuggestions.map(term => { const optionIndex = searchOptions.findIndex(option => option.id === `suggestion-${term}`); const value = searchQuery.slice(0, searchQuery.length - searchPrefix.length) + term; return <button id={`suggestion-${term}`} role="option" aria-selected={activeSearchOption === optionIndex} className="search-suggestion-option" key={term} onMouseDown={event => event.preventDefault()} onClick={() => void executeSearch(value)}><Search size={14} /><span>{value}</span><small>Search</small></button> })}</div>}
              {searchHistory.length > 0 && <div className="search-suggestion-group"><div className="search-suggestion-history-heading"><span className="search-suggestion-heading">RECENT SEARCHES · STORED ON THIS DEVICE</span><button type="button" onMouseDown={event => event.preventDefault()} onClick={() => void clearSearchHistory()}>Clear</button></div>{searchHistory.map(item => { const optionIndex = searchOptions.findIndex(option => option.id === `history-${item.id}`); return <div className="search-history-option-row" key={item.id}><button id={`history-${item.id}`} role="option" aria-selected={activeSearchOption === optionIndex} className="search-suggestion-option" onMouseDown={event => event.preventDefault()} onClick={() => void executeSearch(item.query)}><History size={14} /><span>{item.query}</span><small>{formatDate(item.searched_at)}</small></button><button type="button" className="search-history-remove" title="Remove this search" aria-label={`Remove ${item.query} from search history`} onMouseDown={event => event.preventDefault()} onClick={() => void deleteSearchHistoryItem(item.id)}><X size={13} /></button></div> })}</div>}
            </div>}
          </div>
          <p className="search-syntax-hint">{searchMode === 'semantic' ? 'Switch to Keywords to use precise search rules.' : 'In keyword search, use'} {searchMode !== 'semantic' && <><kbd>"exact phrase"</kbd>, <kbd>AND</kbd>, <kbd>OR</kbd>, <kbd>NOT</kbd>, or groups like <kbd>(invoice OR receipt) NOT draft</kbd>.</>}</p>
          <section className={`local-ai-card local-ai-${answerStatus.status}`} aria-live="polite"><span className="local-ai-icon"><BrainCircuit size={18} /></span><div className="local-ai-copy"><strong>{answerStatus.status === 'ready' ? 'Private AI answers are ready' : answerStatus.status === 'model_missing' ? 'Download your local answer model' : 'Set up private AI answers'}</strong><p>{answerStatus.status === 'ready' ? `Using ${answerStatus.model_name}. Questions and file passages stay on this computer.` : answerStatus.status === 'model_missing' ? `Ollama is running. Pull the ${answerStatus.model_name} model below to enable answers.` : <>{answerStatus.ollama_installed ? 'Ollama is installed but not running. Start it, then check again.' : 'Install Ollama and a small local model.'} RecallX sends no document text to a cloud AI service.</>}</p>{answerStatus.status !== 'ready' && <code>ollama pull {answerStatus.model_name}</code>}</div>{answerStatus.status === 'ready' ? <span className="local-ai-ready"><Check size={14} /> Ready</span> : <div className="local-ai-actions"><a className="ollama-download-link" href="https://ollama.com/download/windows" target="_blank" rel="noreferrer">Get Ollama</a><button className="semantic-action" type="button" onClick={() => void refreshAnswerStatus()}>Check again</button></div>}</section>
          <div className="search-mode-row"><span className="mode-label">SEARCH MODE</span><div className="search-mode-switch" role="group" aria-label="Search mode"><button type="button" className={searchMode === 'hybrid' ? 'selected' : ''} aria-pressed={searchMode === 'hybrid'} disabled={semanticStatus.status !== 'ready'} title={semanticStatus.status === 'ready' ? 'Combine exact matches with meaning matches' : 'Build the local meaning index first'} onClick={() => void updateSearchMode('hybrid')}><Sparkles size={14} />Hybrid</button><button type="button" className={searchMode === 'keyword' ? 'selected' : ''} aria-pressed={searchMode === 'keyword'} onClick={() => void updateSearchMode('keyword')}>Keywords</button><button type="button" className={searchMode === 'semantic' ? 'selected' : ''} aria-pressed={searchMode === 'semantic'} disabled={semanticStatus.status !== 'ready'} title={semanticStatus.status === 'ready' ? 'Find passages by meaning' : 'Build the local meaning index first'} onClick={() => void updateSearchMode('semantic')}><BrainCircuit size={15} />Meaning</button></div><span className="mode-note">{searchMode === 'hybrid' ? 'Best of both: exact words and related ideas.' : searchMode === 'semantic' ? 'Find related ideas, even when the words differ.' : 'Exact words, phrases, and prefixes.'}</span></div>
          <section className={`semantic-card semantic-${semanticStatus.status}`} aria-live="polite">
            <span className="semantic-icon"><BrainCircuit size={18} /></span><div className="semantic-copy"><strong>{semanticStatus.status === 'ready' ? 'Meaning search is ready' : semanticStatus.status === 'indexing' ? 'Building your local meaning index' : semanticStatus.status === 'failed' ? 'Meaning search needs attention' : semanticStatus.status === 'needs_refresh' ? 'Refresh your meaning index' : 'Search by meaning, privately'}</strong><p>{semanticStatus.status === 'ready' ? `${semanticStatus.indexed_files.toLocaleString()} files · ${semanticStatus.passage_count.toLocaleString()} passages · works offline on this device.` : semanticStatus.status === 'indexing' ? semanticStatus.indexed_files ? `Preparing ${semanticStatus.indexed_files.toLocaleString()} of ${semanticStatus.total_files.toLocaleString()} files.` : 'Preparing the local model. The first download can take a few minutes.' : semanticStatus.status === 'failed' ? semanticStatus.error || 'The model could not be prepared. You can retry when ready.' : semanticStatus.status === 'needs_refresh' ? 'New or changed files were found. Refresh to include them in meaning search.' : semanticStatus.total_files ? 'The model downloads once. Your document contents stay on this device as RecallX builds a meaning index.' : 'Add and scan a folder first. Meaning search uses the text already indexed on this device.'}</p>
              {semanticStatus.status === 'indexing' && <div className="semantic-progress"><span className={semanticStatus.indexed_files ? '' : 'indeterminate'} style={{ width: semanticStatus.indexed_files ? `${Math.min(100, semanticStatus.indexed_files / Math.max(semanticStatus.total_files, 1) * 100)}%` : undefined }} /></div>}
            </div>{semanticStatus.status !== 'indexing' && <button className="semantic-action" type="button" onClick={() => void startSemanticIndex()} disabled={semanticBusy || scanRunning || !semanticStatus.total_files}>{semanticBusy ? 'Starting…' : semanticStatus.status === 'ready' ? 'Refresh index' : semanticStatus.status === 'failed' ? 'Retry' : semanticStatus.status === 'needs_refresh' ? 'Refresh index' : 'Build index'}<ArrowRight size={14} /></button>}
          </section>
          {searchHasRun && <section className="search-filter-panel" aria-label="Search filters">
            <div className="filter-panel-heading"><span className="filter-heading-icon"><Search size={15} /></span><div><strong>Refine your results</strong><small>Choose where to look, when files changed, and which files to include.</small></div><button type="button" className="clear-filters" onClick={() => { setSearchIntent([]); void updateSearchFilters({ sort: 'relevance' }) }}>Clear filters</button></div>
            <div className="search-filter-controls">
              <label><span>Folder</span><select value={searchFilters.folderId || ''} onChange={event => void updateSearchFilters({ ...searchFilters, folderId: event.target.value || undefined })}><option value="">All folders</option>{folders.map(folder => <option value={folder.folderId} key={folder.folderId}>{folder.name}</option>)}</select></label>
              <label><span>File type</span><select value={searchFilters.category || ''} onChange={event => void updateSearchFilters({ ...searchFilters, category: event.target.value || undefined })}><option value="">All file types</option><option value="Document">Documents</option><option value="Code">Code & notes</option><option value="Spreadsheet">Spreadsheets</option><option value="Image">Images</option><option value="Archive">Archives</option></select></label>
              <label><span>Sort by</span><select value={searchFilters.sort || 'relevance'} onChange={event => void updateSearchFilters({ ...searchFilters, sort: event.target.value as RecallXSearchFilters['sort'] })}><option value="relevance">Best match</option><option value="recent">Recently modified</option><option value="name">Name, A to Z</option></select></label>
              <label><span>Modified after</span><input type="date" value={searchFilters.modifiedAfter || ''} onChange={event => void updateSearchFilters({ ...searchFilters, modifiedAfter: event.target.value || undefined })} /></label>
              <label><span>Modified through</span><input type="date" value={searchFilters.modifiedBefore || ''} onChange={event => void updateSearchFilters({ ...searchFilters, modifiedBefore: event.target.value || undefined })} /></label>
              <label><span>Minimum size · MB</span><input type="number" min="0" step="0.1" value={searchFilters.minSizeBytes == null ? '' : (searchFilters.minSizeBytes / 1024 ** 2).toFixed(1)} onChange={event => void updateSearchFilters({ ...searchFilters, minSizeBytes: event.target.value === '' ? undefined : Math.round(Number(event.target.value) * 1024 ** 2) })} /></label>
              <label><span>Maximum size · MB</span><input type="number" min="0" step="0.1" value={searchFilters.maxSizeBytes == null ? '' : (searchFilters.maxSizeBytes / 1024 ** 2).toFixed(1)} onChange={event => void updateSearchFilters({ ...searchFilters, maxSizeBytes: event.target.value === '' ? undefined : Math.round(Number(event.target.value) * 1024 ** 2) })} /></label>
              <label><span>Extension</span><input type="text" maxLength={12} value={searchFilters.extension || ''} onChange={event => void updateSearchFilters({ ...searchFilters, extension: event.target.value.replace(/^\./, '').toUpperCase() || undefined })} placeholder="e.g. PDF" /></label>
              <label><span>Remembered image color</span><select value={searchFilters.dominantColor || ''} onChange={event => void updateSearchFilters({ ...searchFilters, dominantColor: (event.target.value || undefined) as RecallXSearchFilters['dominantColor'], category: event.target.value ? 'Image' : searchFilters.category })}><option value="">Any color</option>{['red', 'orange', 'yellow', 'green', 'teal', 'blue', 'purple', 'pink', 'black', 'white', 'gray'].map(color => <option value={color} key={color}>{color[0].toUpperCase() + color.slice(1)}</option>)}</select></label>
            </div>
            {searchFilters.fileIds?.length ? <div className="selected-file-filter"><span>Searching within {searchFilters.fileIds.length} selected {searchFilters.fileIds.length === 1 ? 'file' : 'files'}.</span><button type="button" onClick={() => void updateSearchFilters({ ...searchFilters, fileIds: undefined })}>Remove file limit</button></div> : null}
          </section>}
          {searchIntent.length > 0 && <div className="search-intent-note"><Sparkles size={14} /><span>Understood as: {searchIntent.join(' · ')}</span></div>}
          {searchSubmittedQuery && !searchFilters.fileIds?.length && <section className="save-collection-row">{showCollectionForm ? <form className="save-collection-form" onSubmit={saveSmartCollection}><label htmlFor="collection-name">Save this search as a collection</label><div><input id="collection-name" autoFocus maxLength={60} value={collectionName} onChange={event => setCollectionName(event.target.value)} placeholder="e.g. Research papers" required /><button className="collection-open" type="submit" disabled={!collectionName.trim()}><Bookmark size={14} /> Save collection</button><button className="collection-delete" type="button" onClick={() => setShowCollectionForm(false)} aria-label="Cancel saving collection"><X size={16} /></button></div></form> : <button className="save-collection-trigger" onClick={() => setShowCollectionForm(true)}><Bookmark size={15} /> Save these filters as a collection</button>}</section>}
          {searchQuery.trim() && answerStatus.status !== 'ready' && <section className="answer-setup-callout"><div><strong>Set up private answers</strong><span>{answerStatus.ollama_installed ? 'Start Ollama, then select an installed local model in Privacy Center.' : 'Install Ollama, then start it and choose a local model in Privacy Center.'} Your files and conversations stay on this device.</span></div><button className="collection-open" onClick={() => setPage('privacy')}>Open local AI setup<ArrowRight size={14} /></button></section>}
          {searchQuery.trim() && <div className="answer-scope-pill"><LockKeyhole size={13} /> Answer scope: {askProjectId ? `saved project ${askProjects.find(project => project.id === askProjectId)?.name || ''}` : searchFilters.fileIds?.length ? `${searchFilters.fileIds.length} selected files` : searchFilters.folderId ? `folder ${folders.find(folder => folder.folderId === searchFilters.folderId)?.name || ''}` : 'all indexed folders'}{searchFilters.category ? ` · ${searchFilters.category}` : ''}</div>}
          <AnswerPanel answer={answer} loading={answerLoading} query={searchSubmittedQuery} history={askHistory.slice(0, -2)} onOpenSource={openAnswerSource} />
          {error && <div className="notice error-notice"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError('')} aria-label="Dismiss message"><X size={16} /></button></div>}
          <SearchResults results={searchResults} loading={searchLoading} query={searchSubmittedQuery} hasSearched={searchHasRun} onPreview={result => void openFilePreview(result)} onFeedback={(fileId, rating) => void rateSearchResult(fileId, rating)} previewingFileId={previewingFileId} selectedFileIds={selectedFileIds} onToggleSelection={fileId => setSelectedFileIds(current => current.includes(fileId) ? current.filter(id => id !== fileId) : [...current, fileId].slice(-100))} onSelectAll={fileIds => setSelectedFileIds(fileIds)} onSearchWithinSelected={() => { if (selectedFileIds.length) void updateSearchFilters({ ...searchFilters, fileIds: selectedFileIds }) }} isLimited={Boolean(searchFilters.fileIds?.length)} onClearFileLimit={() => void updateSearchFilters({ ...searchFilters, fileIds: undefined })} favoriteIds={annotations.filter(item => item.pinned).map(item => item.file_id)} onToggleFavorite={toggleFavorite} viewMode={resultView} onViewMode={setResultView} />
          {searchHasRun && !searchLoading && !searchResults.length && searchAlternatives.length > 0 && <section className="memory-alternative-panel"><strong>Try a nearby term</strong><div>{searchAlternatives.map(alternative => <button className="collection-open" key={alternative} onClick={() => void executeSearch(alternative)}><Search size={13} />{alternative}</button>)}</div></section>}
          {searchHasRun && !searchLoading && !searchResults.length && (memoryRecommendedFiles.length > 0 || memoryRecommendedProjects.length > 0) && <section className="memory-alternative-panel"><strong>Related memories from your library</strong><div>{memoryRecommendedFiles.map(file => <button className="collection-open" key={file.file_id} onClick={() => void openDiscoveredFile(file.file_id)}><FileText size={13} />{file.name}</button>)}{memoryRecommendedProjects.map(project => <button className="collection-open" key={project.id} onClick={() => { setDiscoverTab('projects'); setPage('discover') }}><FolderOpen size={13} />Project: {project.name}</button>)}</div></section>}
          {searchHasRun && !searchLoading && !searchResults.length && searchFilters.dominantColor && <p className="search-color-note">Color search uses local image analysis. Re-scan your image folders to index color details for images already in your library.</p>}
        </> : page === 'discover' ? <DiscoverWorkspace tab={discoverTab} payload={discovery?.payload ?? null} loading={discovery?.loading ?? true} error={discovery?.error ?? ''} annotations={annotations} onTab={setDiscoverTab} onRefresh={() => void loadDiscover()} onOpenFile={fileId => void openDiscoveredFile(fileId)} onReopenSession={fileIds => void reopenActivitySession(fileIds)} onSearchScreenshots={searchScreenshots} onTrash={fileId => moveToTrash(fileId)} onOpenRecycleBin={() => void openRecycleBin()} onAnnotate={(fileId, annotation) => void updateAnnotation(fileId, annotation)} /> : page === 'privacy' ? <PrivacyCenter report={privacyReport} models={privacyModels} plugins={plugins} ollamaPull={ollamaPull} visualJob={visualJob} transcriptionJob={transcriptionJob} loading={privacyLoading} error={privacyError} onRefresh={() => void loadPrivacyReport()} onMore={() => void loadPrivacyReport((privacyReport?.offset || 0) + (privacyReport?.files.length || 0), true)} onForgetFile={(id, name) => void forgetIndexedFile(id, name)} onRemoveFolder={(id, name) => void removeIndexedFolder(id, name)} onClearHistory={() => void clearLocalHistory()} onReset={() => void resetLocalLibrary()} onBackup={() => void backupLocalLibrary()} onRestore={() => void restoreLocalLibrary()} onActivitySettings={(enabled, retention) => void saveActivityPrivacy(enabled, retention)} onRuntimeSettings={(offline, mode) => void saveRuntimePrivacy(offline, mode)} onDiagnostics={() => void exportPrivacyDiagnostics()} onInstallPlugin={() => void installLocalPlugin()} onRemovePlugin={plugin => void removeLocalPlugin(plugin)} onRunPluginAction={(plugin, action) => void runLocalPluginAction(plugin, action)} onPullOllama={() => void pullLocalOllamaModel()} onRemoveOllama={name => void removeLocalOllamaModel(name)} onSelectOllamaModel={name => void selectLocalOllamaModel(name)} onClearModel={() => void clearLocalModel()} onVideoInterval={seconds => void saveVideoInterval(seconds)} onStartVisual={() => void startVisualIndex()} onCancelVisual={() => void cancelVisualIndex()} onRemoveVisual={() => void removeVisualModel()} onStartTranscription={() => void startTranscriptionIndex()} onCancelTranscription={() => void cancelTranscriptionIndex()} onRemoveTranscription={() => void removeTranscriptionModel()} onToggleTika={async enabled => { const saved = await window.recallx?.setTikaEnabled(enabled); if (saved) await loadPrivacyReport() }} /> : page === 'timeline' ? <>
          <section className="intro-block"><div><p className="page-eyebrow">YOUR FILES, IN CONTEXT</p><h1>Knowledge timeline</h1><p className="intro-copy">Browse what you’ve been working on, ordered by the last modified date.</p></div><span className="phase-chip"><span /> PRIVATE · ON THIS DEVICE</span></section>
          <section className="timeline-filter-panel"><div className="timeline-filter-heading"><span className="filter-heading-icon"><CalendarDays size={16} /></span><div><strong>Explore your library over time</strong><small>Choose a time range, folder, or file type.</small></div></div><div className="search-filter-controls"><label><span>Time range</span><select value={timelineFilters.period} onChange={event => { const next = { ...timelineFilters, period: event.target.value as RecallXTimelineFilters['period'] }; setTimelineFilters(next); void loadTimeline(next) }}><option value="week">Past 7 days</option><option value="month">Past 30 days</option><option value="all">All indexed files</option></select></label><label><span>Folder</span><select value={timelineFilters.folderId || ''} onChange={event => { const next = { ...timelineFilters, folderId: event.target.value || undefined }; setTimelineFilters(next); void loadTimeline(next) }}><option value="">All folders</option>{folders.map(folder => <option value={folder.folderId} key={folder.folderId}>{folder.name}</option>)}</select></label><label><span>File type</span><select value={timelineFilters.category || ''} onChange={event => { const next = { ...timelineFilters, category: event.target.value || undefined }; setTimelineFilters(next); void loadTimeline(next) }}><option value="">All types</option><option value="Document">Documents</option><option value="Code">Code & notes</option><option value="Spreadsheet">Spreadsheets</option><option value="Image">Images</option><option value="Archive">Archives</option></select></label></div></section>
          {error && <div className="notice error-notice"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError('')} aria-label="Dismiss message"><X size={16} /></button></div>}
          {timelineLoading && !timelineFiles.length ? <div className="search-empty"><span className="progress-track"><span className="progress-fill" /></span><strong>Loading your timeline…</strong></div> : timelineGroups.length ? <><section className="timeline-groups">{timelineGroups.map(([date, files]) => <div className="timeline-day" key={date}><div className="timeline-date"><span className="timeline-date-dot" /><h2>{date}</h2><span>{files.length} {files.length === 1 ? 'file' : 'files'}</span></div><div className="timeline-file-list">{files.map(file => <article className="timeline-file" key={file.file_id}><FileTypeIcon category={file.category} /><div className="timeline-file-copy"><strong>{file.name}</strong><small>{file.folder_name} · {file.relative_path}</small></div><span className="timeline-file-meta">{file.extension} · {formatBytes(file.size_bytes)}</span><span className="file-date">{new Intl.DateTimeFormat(undefined, { timeStyle: 'short' }).format(new Date(file.modified_at))}</span><button className="preview-button" onClick={() => void openFilePreview(file)} disabled={previewingFileId === file.file_id}><Eye size={15} /><span>Preview</span></button></article>)}</div></div>)}</section>{timelineHasMore && <button className="timeline-load-more" onClick={() => void loadTimeline(timelineFilters, true)} disabled={timelineLoading}>{timelineLoading ? 'Loading…' : 'Load older files'}<ArrowRight size={14} /></button>}</> : <section className="search-empty"><Clock3 size={22} /><strong>No files in this time range</strong><span>Try a wider date range or add and scan another folder.</span></section>}
        </> : page === 'collections' ? <>
          <section className="intro-block"><div><p className="page-eyebrow">YOUR SEARCH SHORTCUTS</p><h1>Smart collections</h1><p className="intro-copy">Keep useful searches close. Collections remember your phrase and filters; they update as your library grows.</p></div><span className="phase-chip"><span /> STORED LOCALLY</span></section>
          {error && <div className="notice error-notice"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError('')} aria-label="Dismiss message"><X size={16} /></button></div>}
          {collections.length ? <section className="collection-grid">{collections.map(collection => <article className="collection-card" key={collection.id}><div className="collection-card-icon"><Bookmark size={18} /></div><div className="collection-card-copy"><h2>{collection.name}</h2><p>“{collection.query}”</p><small>{[collection.folder_name, collection.category, collection.sort === 'recent' ? 'Recently modified' : collection.sort === 'name' ? 'Name A–Z' : 'Best match'].filter(Boolean).join(' · ')}</small></div><div className="collection-card-actions"><button className="collection-open" onClick={() => void openSmartCollection(collection)}>Open search<ArrowRight size={14} /></button><button className="collection-delete" onClick={() => void removeSmartCollection(collection.id)} aria-label={`Delete ${collection.name}`} title="Delete collection"><Trash2 size={16} /></button></div></article>)}</section> : <section className="search-empty"><Bookmark size={22} /><strong>No collections yet</strong><span>Run a search and save it as a collection to create your first shortcut.</span><button className="semantic-action" onClick={() => setPage('search')}>Go to search<ArrowRight size={14} /></button></section>}
        </> : <>
          <section className="intro-block folder-intro"><div><p className="page-eyebrow">YOUR PERSONAL LIBRARY</p><h1>{selectedFolder?.name || 'My folders'}</h1><p className="intro-copy">Review the folders you’ve chosen and the file details RecallX found.</p></div><button className="primary-button compact" onClick={chooseFolder} disabled={busy || scanRunning || semanticStatus.status === 'indexing'}><Plus size={17} /> Add a folder</button></section>
          {error && <div className="notice error-notice"><AlertCircle size={17} /><span>{error}</span><button onClick={() => setError('')} aria-label="Dismiss message"><X size={16} /></button></div>}
          {indexingStatus && <section className="index-health-panel" aria-label="Index health"><div className="index-health-heading"><span className="index-health-dot" /><div><strong>{indexingStatus.active_folders ? 'Automatic indexing is watching your folders' : folders.length ? 'Automatic indexing is waiting for folder access' : 'Automatic indexing is ready when you add a folder'}</strong><small>RecallX checks for file changes in the background on this device.</small></div></div><div className="index-health-stats"><span><b>{indexingStatus.active_folders}</b> watched</span><span><b>{indexingStatus.queued_events}</b> queued</span><span><b>{indexingStatus.failed_events}</b> need attention</span></div></section>}
          {!folders.length ? <section className="empty-library"><div className="empty-library-icon"><Folder size={28} /></div><h2>Your library is ready when you are</h2><p>Choose a folder to see its file names, types, sizes, and dates here.</p><button className="primary-button" onClick={chooseFolder} disabled={busy || scanRunning || semanticStatus.status === 'indexing'}><Plus size={18} /> Choose your first folder<ArrowRight size={16} /></button></section> : <>
            <section className="folder-list-section"><div className="section-heading"><div><p className="section-kicker">FOLDERS YOU CHOSE</p><h2>Your folders</h2></div><span className="file-count-pill">{folders.length} {folders.length === 1 ? 'folder' : 'folders'}</span></div><div className="folder-list">{folders.map(folder => <button className={`folder-row ${folder.folderId === activeFolderId ? 'selected' : ''}`} key={folder.folderId} disabled={scanRunning && folder.folderId !== activeFolderId} onClick={() => void openFolder(folder)}><span className="folder-row-icon"><Folder size={19} /></span><span className="folder-row-copy"><strong>{folder.name}</strong><small>{folder.scan ? `${folder.scan.supported_count.toLocaleString()} supported files` : 'Ready to scan'}</small></span><span className={`folder-row-status ${folder.watching ? 'folder-watching' : ''}`}>{folder.watching ? <><Check size={15} /> Watching</> : folder.scan?.status === 'scanning' ? 'Scanning…' : 'View details'}</span><ChevronRight size={17} /></button>)}</div></section>
            {scan && <ScanCard scan={scan} onCancel={() => void stopScan()} />}
            {scan?.status === 'complete' && <ScanResults scan={scan} query={fileQuery} onQuery={setFileQuery} />}
          {scan && ['queued', 'scanning', 'cancelling'].includes(scan.status) && <section className="scan-explainer"><LockKeyhole size={16} /><span>RecallX extracts document text on this computer and never uploads your files.</span></section>}
          </>}
        </>}
        <footer className="page-footer"><span>RecallX keeps your digital memory close and private.</span><span>Local-first · Open source</span></footer>
      </div>
    </main>
    {imagePreview && <ScreenshotPreview result={imagePreview.result} imageUrl={imagePreview.url} query={searchSubmittedQuery} onClose={() => setImagePreview(null)} similarResults={similarResults} similarLoading={similarLoading} similarSearched={similarSearched} similarError={similarError} onFindSimilar={() => void findSimilarImages()} onOpenSimilar={result => void openFilePreview(result)} />}
    {filePreview && <UniversalPreview result={filePreview.result} preview={filePreview.preview} query={searchSubmittedQuery} onClose={() => setFilePreview(null)} onCopy={() => void window.recallx?.copyFileText(filePreview.result.file_id)} />}
    {commandPaletteOpen && <CommandPalette onClose={() => setCommandPaletteOpen(false)} commands={[
      { label: 'Search your files', hint: 'Open local keyword and meaning search', icon: <Search size={16} />, run: () => { setPage('search'); window.setTimeout(() => document.getElementById('library-search-input')?.focus(), 40) } },
      { label: 'Add a folder', hint: 'Choose a folder to index on this device', icon: <Plus size={16} />, run: () => void chooseFolder() },
      { label: 'Open my folders', hint: 'View indexing progress and folder health', icon: <HardDrive size={16} />, run: () => setPage('folders') },
      { label: 'Open timeline', hint: 'Browse files by their modified date', icon: <Clock3 size={16} />, run: () => { setPage('timeline'); void loadTimeline() } },
      { label: 'Discover memories', hint: 'Explore projects, graph, versions, and rediscovery', icon: <Sparkles size={16} />, run: () => setPage('discover') },
      { label: 'Open collections', hint: 'Re-run a saved search', icon: <Bookmark size={16} />, run: () => setPage('collections') },
      { label: 'Privacy center', hint: 'Review local data and privacy controls', icon: <ShieldCheck size={16} />, run: () => setPage('privacy') },
      { label: 'Preferences', hint: 'Set the Quick Recall shortcut and startup behavior', icon: <Settings2 size={16} />, run: () => { setPreferencesError(''); setSettingsOpen(true) } },
      { label: dark ? 'Switch to light appearance' : 'Switch to dark appearance', hint: 'Change RecallX colors', icon: dark ? <Sun size={16} /> : <Moon size={16} />, run: () => setDark(value => !value) },
    ]} />}
    <dialog ref={preferencesDialog} className="preferences-dialog" aria-labelledby="preferences-title" onCancel={event => { event.preventDefault(); setSettingsOpen(false) }} onClick={event => { if (event.target === event.currentTarget) setSettingsOpen(false) }}><form onSubmit={event => void saveAppPreferences(event)}><header className="preview-header"><div><p className="section-kicker">MAKE RECALLX YOURS</p><h2 id="preferences-title">RecallX preferences</h2><p>Set your colors, global shortcut, and launch behavior.</p></div><button type="button" onClick={() => setSettingsOpen(false)} aria-label="Close preferences"><X size={19} /></button></header><div className="preferences-fields"><label className="preferences-shortcut"><span>Accent color</span><select value={accentColor} onChange={event => setAccentColor(event.target.value)}><option value="violet">Violet</option><option value="cyan">Cyan</option><option value="emerald">Emerald</option><option value="rose">Rose</option><option value="amber">Amber</option></select><small>Applied immediately and saved on this device.</small></label><label className="preferences-shortcut"><span>Global keyboard shortcut</span><input value={preferences.quickSearchShortcut} onChange={event => setPreferences(value => ({ ...value, quickSearchShortcut: event.target.value }))} maxLength={64} placeholder="CommandOrControl+Shift+Space" /><small>Use one to three modifiers, for example Control+Shift+Space.</small></label><label className="preferences-login"><input type="checkbox" checked={preferences.launchAtLogin} onChange={event => setPreferences(value => ({ ...value, launchAtLogin: event.target.checked }))} /><span><strong>Launch RecallX when I sign in</strong><small>RecallX stays in the system tray so Quick Recall is ready.</small></span></label>{preferencesError && <p className="preferences-error" role="alert">{preferencesError}</p>}</div><div className="preferences-about"><strong>About RecallX</strong><span>Product version {productVersion ? `v${productVersion}` : '…'}</span><small>This is also the Windows installer version.</small></div><footer className="preferences-actions"><button className="clear-filters" type="button" onClick={() => setSettingsOpen(false)}>Cancel</button><button className="primary-button compact" type="submit" disabled={savingPreferences}>{savingPreferences ? 'Saving…' : 'Save preferences'}</button></footer></form></dialog>
    {folderDropActive && <div className="folder-drop-overlay" role="status"><div><FolderOpen size={30} /><strong>Drop a folder to add it</strong><span>RecallX will index it on this device.</span></div></div>}
    {showSampleLibrary && <SampleLibrary onClose={() => setShowSampleLibrary(false)} />}
    <OnboardingFlow onChooseFolder={chooseFolder} onFirstSearch={() => { setPage('search'); window.setTimeout(() => document.getElementById('library-search-input')?.focus(), 40) }} onIndexingPreferences={() => { setPage('privacy'); void loadPrivacyReport() }} scan={scan} shortcut={preferences.quickSearchShortcut} />
  </div>
}

export default App
