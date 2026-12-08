import React, { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, ArrowUpRight, BookOpen, BrainCircuit, Check, ChevronRight,
  CircleHelp, Clock3, Command, Download, ExternalLink, FileCode2, FileImage, FileSearch,
  FileStack, FolderKanban, Github, HardDrive, Image, LockKeyhole, Menu, Network,
  Play, Search, Shield, Sparkles, Trash2, X,
} from 'lucide-react'
import { AuroraCanvas, MemoryCoreScene, MemoryPlayground } from './immersive'
import { ParticleWordmark } from './ParticleWordmark'
import { CinematicIntro } from './CinematicIntro'
import { RecoCompanion } from './RecoCompanion'
import './styles.css'

document.documentElement.dataset.theme='dark'

const repo = 'https://github.com/Dhruvi0708/RecallX'
const pageLinks = [
  ['Home', '/#experience'], ['Features', '/features'], ['How it works', '/#story'], ['Playground', '/#playground'], ['Demo', '/demo'], ['Docs', '/docs'],
]

type Release = {
  available: boolean
  version?: string
  name?: string
  publishedAt?: string
  prerelease?: boolean
  notesUrl?: string
  windows?: { name: string; size: number; url: string; sha256: string | null } | null
  linux?: { appImage?: string | null; deb?: string | null }
  macOS?: { intel?: string | null; appleSilicon?: string | null }
  message?: string
}

const tracks = [
  ['Quick Recall', 'Available', 'System-wide shortcut, floating file search, keyboard navigation, and quick file actions.'],
  ['Memory Search', 'In progress', 'Search by meaning and natural-language date, size, and file-type clues.'],
  ['Screenshot Intelligence', 'In progress', 'Local OCR, screenshot categories, topic hints, and visual similarity.'],
  ['Personal Knowledge Graph', 'In progress', 'Explore related files and the terms connecting them.'],
  ['Automatic Project Discovery', 'In progress', 'Folder-based project suggestions with a local summary of related files.'],
  ['Memory Time Machine', 'In progress', 'Review observed file activity, grouped work sessions, and a file timeline.'],
  ['Ask Your Files', 'In progress', 'Ask an optional local Ollama model for grounded answers with source references.'],
  ['Document Version Intelligence', 'In progress', 'Review exact and likely near-duplicates, then compare extracted text.'],
  ['Digital Declutter', 'In progress', 'Find large, forgotten, and duplicate files with safe cleanup actions.'],
  ['Memory Rediscovery', 'In progress', 'Rediscover forgotten files, on-this-day memories, and related recent work.'],
  ['Privacy Control Center', 'Available', 'Review your local library, indexing activity, models, backups, exclusions and diagnostics.'],
]

const searchSamples = [
  { name: 'Blue AI presentation.pptx', type: 'Presentation', folder: 'Projects / Aurora', text: 'A blue presentation about responsible AI and local-first knowledge tools.' },
  { name: 'Quarterly research notes.md', type: 'Markdown', folder: 'Research / 2026', text: 'Notes on local-first search, personal knowledge, and the ideas to revisit.' },
  { name: 'Project Aurora brief.pdf', type: 'PDF', folder: 'Projects / Aurora', text: 'Product direction, milestones, and a proposal for a private desktop workspace.' },
  { name: 'Whiteboard capture.png', type: 'Screenshot', folder: 'Screenshots / Ideas', text: 'Handwritten notes about connected documents and the next prototype.' },
]

function RecallMark({ small = false }: { small?: boolean }) {
  return <img className={small ? 'brand-mark small' : 'brand-mark'} src="/brand/recallx-mark.svg" alt="" />
}

function Brand() {
  return <a className="brand-lockup" href="/" aria-label="RecallX home"><RecallMark /><span>Recall<span className="brand-x">X</span></span></a>
}

function Header({ path, recoEnabled, onRecoToggle }: { path: string; recoEnabled:boolean; onRecoToggle:(enabled:boolean)=>void }) {
  const [open, setOpen] = useState(false)
  const [effects, setEffects] = useState(() => localStorage.getItem('recallx-site-effects') !== 'off')
  useEffect(() => { document.documentElement.dataset.theme='dark' },[])
  useEffect(() => { document.documentElement.dataset.effects=effects?'on':'off'; localStorage.setItem('recallx-site-effects',effects?'on':'off') },[effects])
  return <header className="site-header"><div className="shell nav-shell"><Brand />
    <nav className="desktop-nav" aria-label="Main navigation">{pageLinks.map(([label, href]) => <a className={path === href ? 'current' : ''} href={href} key={href}>{label}</a>)}</nav>
    <div className="nav-actions"><a className="nav-github" href={repo} target="_blank" rel="noreferrer"><Github size={16} /> GitHub <ArrowUpRight size={13} /></a><button className={`reco-toggle ${recoEnabled?'is-on':''}`} aria-label={`${recoEnabled?'Disable':'Enable'} Reco companion`} aria-pressed={recoEnabled} title={`${recoEnabled?'Disable':'Enable'} Reco companion`} onClick={()=>onRecoToggle(!recoEnabled)}>Reco <i/></button><button className="theme-toggle effects-toggle" aria-label={`${effects?'Disable':'Enable'} visual effects`} aria-pressed={effects} title={`${effects?'Disable':'Enable'} visual effects`} onClick={()=>{const next=!effects;setEffects(next);window.dispatchEvent(new CustomEvent('recallx-effects',{detail:next}))}}><Sparkles size={15}/></button><a className="button button-small button-primary" href="/download">Download <ArrowRight size={14} /></a>
      <button className="mobile-menu-button" aria-label={open ? 'Close navigation menu' : 'Open navigation menu'} aria-expanded={open} onClick={() => setOpen(value => !value)}>{open ? <X size={19} /> : <Menu size={19} />}</button>
    </div>
  </div>{open && <nav className="mobile-nav" aria-label="Mobile navigation">{pageLinks.map(([label, href]) => <a href={href} key={href} onClick={() => setOpen(false)}>{label}<ChevronRight size={16} /></a>)}<button className="mobile-reco-toggle" aria-pressed={recoEnabled} onClick={()=>onRecoToggle(!recoEnabled)}>Reco companion <span>{recoEnabled?'On':'Off'}</span></button><a href="/download" onClick={() => setOpen(false)}>Download RecallX<Download size={16} /></a></nav>}</header>
}

function Footer() {
  return <footer className="site-footer"><div className="shell footer-signature"><Eyebrow>MEMORY SYSTEM · ONLINE</Eyebrow><ParticleWordmark className="particle-wordmark footer-particle-wordmark"/><p>Somewhere in your computer, something important is waiting to be remembered.</p></div><div className="shell footer-top"><div><Brand /><p>Open-source personal memory, processed on your computer.</p></div><div className="footer-links"><a href="/privacy">Privacy</a><a href="/docs">Documentation</a><a href="/contribute">Contribute</a><a href={repo} target="_blank" rel="noreferrer">GitHub <ArrowUpRight size={13} /></a></div></div><div className="shell footer-bottom"><span>RecallX · GNU AGPL v3.0</span><span>Your files stay where you put them.</span><button className="replay-intro" onClick={()=>{localStorage.removeItem('recallx-intro-seen');window.location.assign('/')}}>Replay intro</button></div></footer>
}

function Eyebrow({ children }: { children: React.ReactNode }) { return <p className="eyebrow"><span className="eyebrow-dot" />{children}</p> }
function SectionTitle({ eyebrow, title, text }: { eyebrow?: string; title: string; text?: string }) { return <div className="section-title">{eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}<h2>{title}</h2>{text && <p>{text}</p>}</div> }

function FeatureMicro({ index }: { index:number }) {
  const designs=[
    <div className="micro-search"><Search size={13}/><span>blue presentation</span><kbd>⌘ K</kbd></div>,
    <div className="micro-meaning"><span>project notes</span><i/><b>≈</b><i/><span>old idea</span></div>,
    <div className="micro-scan"><FileImage size={23}/><i/><i/><i/></div>,
    <div className="micro-graph"><i/><i/><i/><i/><b/><b/></div>,
    <div className="micro-cluster"><FolderKanban size={22}/><span/><span/><span/></div>,
    <div className="micro-time"><i/><i/><i/><b>2026</b></div>,
    <div className="micro-answer"><span>Where was that idea?</span><b>[1] Notes.md</b></div>,
    <div className="micro-versions"><FileStack size={18}/><b>↔</b><FileStack size={18}/></div>,
    <div className="micro-storage"><span/><span/><span/><b>smart cleanup</b></div>,
    <div className="micro-rediscover"><Sparkles size={21}/><i/><i/><i/></div>,
  ]
  return <div className={`feature-micro feature-micro-${index%designs.length}`} aria-hidden="true">{designs[index%designs.length]}</div>
}

function RecallSearchMoment() {
  const [query,setQuery]=useState('blue presentation')
  const matches=searchSamples.filter(item=>!query||`${item.name} ${item.type} ${item.text}`.toLowerCase().split(/\s+/).some(word=>word.length>3&&query.toLowerCase().includes(word)))
  return <div className="story-search-moment"><label><Search size={13}/><input aria-label="Try a sample memory search" value={query} onChange={e=>setQuery(e.target.value)}/><kbd>↵</kbd></label><div><FileSearch size={14}/><span><b>{matches[0]?.name||'No matching sample memories'}</b><small>{matches[0]?.folder||'Try “research”, “screenshot” or “private”'}</small></span></div><small className="story-sim-label">SAMPLE-ONLY INTERACTION</small></div>
}

function HomePage({ release }: { release: Release | null }) {
  useEffect(()=>{const scenes=[...document.querySelectorAll('.story-scene')];if(!('IntersectionObserver'in window)){scenes.forEach(scene=>scene.classList.add('is-active'));return}const observer=new IntersectionObserver(entries=>entries.forEach(entry=>entry.target.classList.toggle('is-active',entry.isIntersecting)),{threshold:.42});scenes.forEach(scene=>observer.observe(scene));return()=>observer.disconnect()},[])
  return <>
    <main>
      <section className="shell hero-section" id="experience"><div className="hero-copy"><div className="hero-particle-stage"><ParticleWordmark className="particle-wordmark hero-particle-wordmark" label="RecallX"/></div><h1 className="hero-tagline">YOUR FILES,<br/><span>NEVER LOST.</span></h1><p className="hero-lead">Find the file you remember, even when you’ve forgotten its name.</p><p className="hero-detail">Private by design. Your chosen folders and search index stay on this computer.</p><div className="hero-actions">
        <a className="button button-primary" href="/features">EXPLORE RECALLX<ArrowRight size={15} /></a>
        <a className="button button-secondary" href="/#playground">SEE HOW IT WORKS<Play size={14} /></a>
      </div>
      {release?.available ? <p className="release-note">LATEST RELEASE · <strong>{release.version}</strong>{release.prerelease ? ' · PRE-RELEASE' : ''}</p> : <p className="release-note">A private memory for the files you already have.</p>}
      </div><div className="hero-visual"><MemoryCoreScene /></div></section>
      <section className="trust-strip"><div className="shell trust-items"><span><LockKeyhole size={15} /> Local-first by design</span><span><HardDrive size={15} /> No mandatory cloud account</span><span><Github size={15} /> AGPL-3.0 open source</span></div></section>
      <section className="story-section" id="story"><div className="shell"><SectionTitle eyebrow="A JOURNEY THROUGH YOUR DIGITAL MEMORY" title="From scattered files to a world that makes sense." text="Your folders hold more context than their names can show. RecallX helps you reconnect the pieces—on your computer."/><div className="story-steps"><article className="story-scene scene-chaos"><div className="story-art" aria-hidden="true"><span>PDF</span><span>IMG</span><span>TXT</span><span>CODE</span><span>▧</span><span>NOTES</span><i/></div><div><span className="story-index">01 / THE SCATTER</span><h3>“I know I saved it somewhere.”</h3><p>Ideas, screenshots and documents drift across folders and time.</p></div></article><article className="story-scene scene-gather"><div className="story-art" aria-hidden="true"><span>PDF</span><span>IMG</span><span>TXT</span><span>CODE</span><span>▧</span><span>NOTES</span><i/></div><div><span className="story-index">02 / THE RECALL</span><h3>Bring your digital world together.</h3><p>Local indexing connects filenames, extracted text and meaningful clues.</p></div></article><article className="story-scene scene-intelligent"><div className="story-art"><RecallSearchMoment/></div><div><span className="story-index">03 / INTELLIGENT RECALL</span><h3>Search like you remember.</h3><p>Describe a clue in your own words and explore a sample result.</p></div></article><article className="story-scene scene-connect"><div className="story-art" aria-hidden="true"><span>PDF</span><span>IMG</span><span>TXT</span><span>CODE</span><span>▧</span><span>NOTES</span><i/></div><div><span className="story-index">04 / THE CONNECTIONS</span><h3>Your files are more connected than you think.</h3><p>Related projects and topics form a navigable map around your library.</p></div></article><article className="story-scene scene-private"><div className="story-art protected-art" aria-hidden="true"><div><Shield size={30}/><span>ON THIS DEVICE</span></div><i/><b/><b/></div><div><span className="story-index">05 / YOUR PRIVATE UNIVERSE</span><h3>Your memories belong to you.</h3><p>Indexing and search run locally. Choose the folders, keep control of the library.</p></div></article></div></div></section>
      <section className="shell section-block"><SectionTitle eyebrow="YOUR FILES, CONNECTED" title="The things you remember. And the things you almost do." text="Search, explore and revisit a personal library created from the folders you choose."/><div className="feature-grid">{tracks.map(([title, status, text], i) => { const Icon = [Command, Search, Image, Network, FolderKanban, Clock3, BrainCircuit, FileStack, Trash2, Sparkles, LockKeyhole][i]; return <article className={`feature-card tilt-card feature-card-${i}`} key={title}><FeatureMicro index={i}/><div className="feature-top"><span className="feature-icon"><Icon size={19} /></span><span className={`status-tag ${status === 'Available' ? 'status-available' : ''}`}>{status}</span></div><h3>{title}</h3><p>{text}</p></article> })}</div><a className="text-link" href="/features">Explore all capabilities <ArrowRight size={15} /></a></section>
      <MemoryPlayground />
      <section className="privacy-band"><div className="shell privacy-grid"><div><Eyebrow>YOUR DATA NEVER BECOMES OUR PRODUCT</Eyebrow><h2>Search your files.<br /><span>Keep them yours.</span></h2><p>RecallX scans only folders you select. Text extraction, OCR, search and meaning indexes run locally. Optional models download to your device when you enable them.</p><a className="text-link" href="/privacy">Read how privacy works <ArrowRight size={15} /></a></div><div className="privacy-diagram"><div className="diagram-device"><HardDrive size={19} /><strong>Your computer</strong><span>Folders you select</span><span>Local RecallX index</span><span>Optional local models</span></div><div className="diagram-flow"><i/><i/><i/></div><div className="diagram-cloud"><Shield size={20}/><strong>No document cloud</strong><span>RecallX has no document server</span></div></div></div></section>
      <section className="shell section-block how-block"><SectionTitle eyebrow="A PRIVATE MEMORY IN FOUR STEPS" title="Set it up once. Find things naturally."/><div className="how-grid">{[['01','Install RecallX','A desktop app runs on your computer.'],['02','Choose folders','You decide what RecallX can index.'],['03','Let it build your library','Text and OCR indexing stay local.'],['04','Search and rediscover','Find files by words, dates, types or meaning.']].map(([n,title,text])=><article className="how-step" key={n}><span>{n}</span><div><h3>{title}</h3><p>{text}</p></div></article>)}</div></section>
      <section className="shell final-cta"><div><Eyebrow>MAKE YOUR FILES FINDABLE AGAIN</Eyebrow><h2>Your computer’s second brain.</h2><p>Open source, local-first, and designed around your own library.</p></div><a className="button button-primary" href="/download">Check available downloads <ArrowRight size={16}/></a></section>
    </main>
  </>
}

function FeaturesPage() {
  const entries = [
    ...tracks,
    ['Automatic indexing', 'Available', 'Keep selected folders up to date with incremental file watching, retry and recovery.'],
    ['Universal preview', 'Available', 'Preview extracted document text, code, PDFs, images, and supported audio/video.'],
    ['Privacy Center', 'Available', 'Inspect the local index, manage activity, backups, models, exclusions and diagnostics.'],
  ]
  return <main className="shell page-main"><PageIntro eyebrow="FEATURES" title="A private memory for the files you already have." text="Here’s what RecallX does today—and what is still being built."/><div className="feature-grid feature-grid-page">{entries.map(([title,status,text], i) => <article className="feature-card tilt-card" key={`${title}-${i}`}><FeatureMicro index={i}/><span className={`status-tag ${status === 'Available' ? 'status-available' : ''}`}>{status}</span><h3>{title}</h3><p>{text}</p></article>)}</div><p className="honesty-note"><LockKeyhole size={16}/> “In progress” means the underlying feature has working parts, with items from the public roadmap still unfinished.</p></main>
}

function DownloadPage({ release, retry }: { release: Release | null; retry: () => void }) {
  const [platform, setPlatform] = useState<'Windows'|'Linux'|'macOS'>(() => /Mac|iPhone|iPad/.test(navigator.userAgent) ? 'macOS' : /Linux/.test(navigator.userAgent) ? 'Linux' : 'Windows')
  const date = release?.publishedAt ? new Date(release.publishedAt).toLocaleDateString(undefined,{year:'numeric',month:'long',day:'numeric'}) : null
  return <main className="shell page-main"><PageIntro eyebrow="DOWNLOAD" title="Get RecallX for your computer." text="Desktop installers are listed only after they are built and attached to a GitHub Release."/>
    <div className="download-layout"><section className="download-main"><div className="download-status"><div className="download-icon"><Download size={20}/></div><div><span className="section-label">LATEST DESKTOP RELEASE</span><h2>{release?.available ? release.name || release.version : 'No stable release published yet'}</h2><p>{release?.available ? `${release.version}${release.prerelease ? ' · Pre-release' : ''}${date ? ` · Published ${date}` : ''}` : release?.message || 'Release data is not available right now. You can check GitHub Releases directly.'}</p></div><button className="icon-button" onClick={retry} aria-label="Refresh release information"><ArrowUpRight size={17}/></button></div>
      <div className="platform-tabs" role="group" aria-label="Select operating system">{(['Windows','Linux','macOS'] as const).map(name=><button aria-pressed={platform===name} className={platform===name?'selected':''} onClick={()=>setPlatform(name)} key={name}>{name}</button>)}</div>
      <PlatformRelease platform={platform} release={release}/>
      <a className="text-link" href={`${repo}/releases`} target="_blank" rel="noreferrer">Browse all GitHub Releases <ArrowUpRight size={14}/></a>
    </section><aside className="requirements-card"><Eyebrow>BEFORE INSTALLING</Eyebrow><h3>What’s verified</h3><ul><li><Check size={15}/> Windows x64 packaging target</li><li><Check size={15}/> App bundles its local Python service</li><li><Check size={15}/> Installer creates Start Menu and optional desktop shortcuts</li><li><Check size={15}/> Source files stay out of the installer download links</li></ul><div className="unsigned-note"><Shield size={16}/><p>Windows installer signing is not configured. Windows may show an unsigned-app warning.</p></div><p className="small-note">Minimum OS and memory requirements have not yet been published. Linux and macOS downloads will appear here only after a matching installer is released.</p></aside></div>
    <section className="install-steps"><SectionTitle eyebrow="INSTALLATION" title="From download to first search."/><div className="how-grid">{[['01','Download','Choose an installer attached to the release.'],['02','Install','Follow the operating system’s installer prompts.'],['03','Select folders','RecallX indexes only the folders you choose.'],['04','Search locally','Open Quick Recall with Ctrl + Shift + Space.']].map(([n,title,text])=><article className="how-step" key={n}><span>{n}</span><div><h3>{title}</h3><p>{text}</p></div></article>)}</div></section>
  </main>
}

function PlatformRelease({ platform, release }: { platform: 'Windows'|'Linux'|'macOS'; release: Release | null }) {
  const items: Array<{label:string; url:string|null; size?:number}> = platform==='Windows' ? [{label:'Windows x64 · .exe',url:release?.windows?.url||null,size:release?.windows?.size}] : platform==='Linux' ? [{label:'Linux x64 · AppImage',url:release?.linux?.appImage||null},{label:'Linux x64 · Debian package',url:release?.linux?.deb||null}] : [{label:'macOS · Apple Silicon',url:release?.macOS?.appleSilicon||null},{label:'macOS · Intel',url:release?.macOS?.intel||null}]
  return <div className="platform-release">{items.map(item=><div className="installer-row" key={item.label}><div><strong>{item.label}</strong><small>{item.size ? `${(item.size/1024/1024).toFixed(0)} MB installer` : item.url ? 'Release asset available' : 'Coming soon — no verified release asset'}</small></div>{item.url ? <a className="button button-primary" href={item.url}>Download <Download size={15}/></a> : <button className="button button-disabled" disabled>{release?.available ? 'Coming soon' : 'Not released'}</button>}</div>)}
    {platform==='Windows' && release?.windows?.sha256 && <div className="checksum"><span>SHA-256</span><code>{release.windows.sha256}</code></div>}
    {platform==='Windows' && !release?.windows?.sha256 && release?.windows?.url && <p className="small-note">A SHA-256 checksum is published with the release assets when available.</p>}
    {release?.available && <a className="release-notes-link" href={release.notesUrl} target="_blank" rel="noreferrer">Release notes <ExternalLink size={13}/></a>}
  </div>
}

function DemoPage() {
  const [tab, setTab] = useState('Search')
  const [query, setQuery] = useState('private desktop search')
  const tabs = ['Search','Screenshots','Knowledge graph','Timeline','Projects','Ask RecallX']
  const visible = useMemo(()=>searchSamples.filter(item=>!query.trim()||`${item.name} ${item.type} ${item.folder} ${item.text}`.toLowerCase().includes(query.toLowerCase().split(' ').filter(Boolean).at(-1)||'')),[query])
  return <main className="shell page-main"><PageIntro eyebrow="INTERACTIVE DEMO" title="Take a safe look around." text="Explore an interactive preview using sample files. It does not connect to your folders or read anything from your computer."/><section className="demo-window"><div className="demo-banner"><Sparkles size={15}/> SIMULATED DEMO · SAMPLE FILES ONLY · NO FILE ACCESS</div><nav className="demo-tabs" aria-label="Demo feature" role="tablist">{tabs.map(item=><button role="tab" aria-selected={tab===item} className={tab===item?'active':''} onClick={()=>setTab(item)} key={item}>{item}</button>)}</nav><div className="demo-panel" role="tabpanel"><div className="demo-panel-heading"><div><span className="section-label">SAMPLE LIBRARY</span><h2>{tab}</h2></div><span className="demo-pill">Demonstration data</span></div>{tab==='Search' ? <><label className="demo-search"><Search size={17}/><input value={query} onChange={e=>setQuery(e.target.value)} aria-label="Search sample files"/><kbd>↵</kbd></label><div className="demo-result-list">{visible.length?visible.map(item=><article className="demo-result" key={item.name}><FileSearch size={17}/><div><strong>{item.name}</strong><small>{item.folder} · {item.type}</small><p>{item.text}</p></div></article>):<p className="demo-empty">No sample records match. Try “notes”, “project”, or “screenshot”.</p>}</div></> : <DemoTabContent tab={tab}/>}</div><p className="demo-disclaimer">These examples are fictional and only demonstrate interaction patterns. Search results and AI responses are not generated from visitor files.</p></section></main>
}

function DemoTabContent({tab}:{tab:string}) {
  if(tab==='Screenshots') return <div className="demo-gallery"><article><div className="sample-thumb thumb-purple"><FileCode2 size={26}/></div><strong>Editor notes capture.png</strong><small>Code · OCR sample</small></article><article><div className="sample-thumb thumb-blue"><Image size={26}/></div><strong>Research board.png</strong><small>Notes · Similarity sample</small></article><article><div className="sample-thumb thumb-cyan"><FileImage size={26}/></div><strong>Receipt example.png</strong><small>Receipt · OCR sample</small></article></div>
  if(tab==='Knowledge graph') return <div className="sample-graph"><div className="graph-node gn-a">Research notes</div><div className="graph-node gn-b">Project brief</div><div className="graph-node gn-c">Screenshot</div><div className="graph-node gn-d">Local search</div><svg aria-hidden="true"><line x1="25%" y1="32%" x2="57%" y2="43%"/><line x1="57%" y1="43%" x2="74%" y2="70%"/><line x1="25%" y1="32%" x2="39%" y2="75%"/><line x1="39%" y1="75%" x2="74%" y2="70%"/></svg><span className="sample-graph-caption">Sample topics connect the example documents.</span></div>
  if(tab==='Timeline') return <div className="sample-timeline">{[['TODAY','Updated research notes','Observed modification · sample event'],['YESTERDAY','Added a screenshot','Observed creation · sample event'],['LAST WEEK','Opened project brief','Example library item']].map(([date,title,text])=><article key={title}><span/ ><div><small>{date}</small><strong>{title}</strong><p>{text}</p></div></article>)}</div>
  if(tab==='Projects') return <div className="sample-project"><span className="feature-icon"><FolderKanban size={20}/></span><div><span className="status-tag">SAMPLE WORKSPACE</span><h3>Project Aurora</h3><p>Example grouping based on a selected folder’s documents and shared terms.</p><div className="project-files"><span>Project Aurora brief.pdf</span><span>Quarterly research notes.md</span><span>Whiteboard capture.png</span></div></div></div>
  return <div className="sample-answer"><div className="answer-heading"><BrainCircuit size={18}/><span>Simulated local answer</span></div><p>Based on the sample research notes, the idea is a private desktop workspace that finds files using local search and indexed text.</p><article><b>[1]</b><span><strong>Quarterly research notes.md</strong><small>Sample source · Research / 2026</small></span></article><p className="small-note">Real RecallX answers require Ollama and cite passages from your indexed files.</p></div>
}

function RoadmapPage() {
  const roadmap = [
    ['Core indexing and search','Available','Folder indexing, watchers, Quick Recall, keyword/semantic/hybrid search, filters and collections.'],
    ['Previews and AI','In progress','Text/media previews and local answers work; advanced Office, streaming and richer AI tools remain.'],
    ['Discovery and memory','In progress','Screenshot OCR, graph, project suggestions, activity, duplicates and rediscovery have working foundations.'],
    ['Privacy and security','In progress','Privacy center, backups, offline setting and secure Electron boundaries; database encryption remains.'],
    ['Cross-platform releases','In progress','Build workflows exist; installers need clean-machine verification, signing and more architecture coverage.'],
    ['Open-source launch','In progress','Docs and release workflows are prepared; screenshots, public releases and launch steps remain.'],
  ]
  return <main className="shell page-main"><PageIntro eyebrow="PUBLIC ROADMAP" title="Built in the open. Shipped with care." text="A practical view of what works, what is being improved, and what has not shipped yet."/><div className="roadmap-list">{roadmap.map(([title,status,text],i)=><article key={title}><span className="roadmap-number">0{i+1}</span><div><span className={`status-tag ${status==='Available'?'status-available':''}`}>{status}</span><h2>{title}</h2><p>{text}</p></div><ArrowRight size={16}/></article>)}</div><a className="button button-secondary" href={`${repo}/blob/main/ROADMAP.md`} target="_blank" rel="noreferrer">Read the full 22-track roadmap <ArrowUpRight size={14}/></a></main>
}

function DocsPage() {
  const docs = [['Start developing','Install Node.js and Python, install dependencies, then run RecallX in Electron.','README.md'],['Architecture','Read the local API, SQLite storage and Electron trust-boundary notes.','ARCHITECTURE.md'],['Privacy and security','Understand data locations, limits and vulnerability reporting.','SECURITY.md'],['Contributing','Build, verify and propose changes to the open-source project.','CONTRIBUTING.md'],['Release guide','Build installers, create tags and verify artifacts before publishing.','RELEASE_GUIDE.md'],['Deployment','Configure the official website on Vercel and confirm routes and releases.','DEPLOYMENT.md']]
  return <main className="shell page-main"><PageIntro eyebrow="DOCUMENTATION" title="Build it. Understand it. Improve it." text="Project documentation lives with the source so that the instructions stay reviewable."/><div className="docs-grid">{docs.map(([title,text,file])=><a className="doc-link-card" href={`${repo}/blob/main/${file}`} key={file}><BookOpen size={18}/><h2>{title}</h2><p>{text}</p><span>Open {file}<ArrowUpRight size={13}/></span></a>)}</div><section className="code-panel"><div><span className="section-label">LOCAL DEVELOPMENT</span><h2>Start RecallX from source</h2></div><pre><code>npm install{ '\n' }cd backend &amp;&amp; python -m venv .venv{ '\n' }npm run electron:dev</code></pre><p>Folder selection and indexing require the Electron app. Browser preview mode alone does not access your local index.</p></section></main>
}

function ChangelogPage() {
  return <main className="shell page-main"><PageIntro eyebrow="CHANGELOG" title="What has changed." text="RecallX is evolving in public. Check the repository for the complete history and tagged releases."/><div className="changelog-entry"><span className="status-tag">UNRELEASED WORK</span><h2>Current development</h2><ul><li>Local indexing and Quick Recall improvements.</li><li>Privacy controls, backups, search plugins and diagnostics.</li><li>Product website, browser demo and release workflows are being prepared.</li></ul><a className="text-link" href={`${repo}/blob/main/CHANGELOG.md`} target="_blank" rel="noreferrer">Open the source changelog <ArrowUpRight size={14}/></a></div><a className="button button-secondary" href={`${repo}/releases`} target="_blank" rel="noreferrer">Browse published releases <ArrowUpRight size={14}/></a></main>
}

function PrivacyPage() {
  return <main className="shell page-main"><PageIntro eyebrow="PRIVACY" title="Your files stay under your control." text="RecallX is designed to search selected local folders without sending document contents to a RecallX cloud service."/><div className="privacy-points">{[['Original files stay in place','RecallX reads supported files from the folders you select. It does not move or alter them.'],['Extraction and OCR run locally','Searchable text, OCR data and the database are stored under your operating-system user profile.'],['Meaning search downloads a model','If enabled, semantic-search weights are downloaded to your device. Search vectors stay local.'],['Answers can use Ollama','Ask Your Files uses a local Ollama model. RecallX does not send passages to a hosted AI service.'],['Offline mode has a defined scope','It blocks RecallX model downloads; it is not a network firewall for the whole computer.'],['The index is not encrypted separately','Current protection relies on your operating-system account permissions. Encryption is not implemented yet.']].map(([title,text])=><article key={title}><span className="privacy-point-icon"><LockKeyhole size={17}/></span><div><h2>{title}</h2><p>{text}</p></div></article>)}</div><p className="honesty-note">No document cloud account or paid API is required. Network access is needed for initial model downloads and for checking published release information on this website.</p></main>
}

function ContributePage() {
  return <main className="shell page-main"><PageIntro eyebrow="CONTRIBUTE" title="Help make personal memory software better." text="RecallX is open source. Start with the code, the roadmap or a focused issue."/><div className="contribute-grid"><a className="doc-link-card" href={`${repo}/issues`} target="_blank" rel="noreferrer"><CircleHelp size={19}/><h2>Open issues</h2><p>Report a reproducible problem or discuss a feature proposal.</p><span>View GitHub issues <ArrowUpRight size={13}/></span></a><a className="doc-link-card" href={`${repo}/blob/main/CONTRIBUTING.md`} target="_blank" rel="noreferrer"><BookOpen size={19}/><h2>Contribution guide</h2><p>Set up the project, run checks and propose changes.</p><span>Read the guide <ArrowUpRight size={13}/></span></a><a className="doc-link-card" href={`${repo}/blob/main/LICENSE`} target="_blank" rel="noreferrer"><Github size={19}/><h2>Open-source license</h2><p>RecallX is distributed under GNU AGPL version 3.</p><span>Review the license <ArrowUpRight size={13}/></span></a></div></main>
}

function PageIntro({ eyebrow, title, text }: { eyebrow:string; title:string; text:string }) { return <div className="page-intro"><Eyebrow>{eyebrow}</Eyebrow><h1>{title}</h1><p>{text}</p></div> }

function App() {
  const path = window.location.pathname.replace(/\/+$/,'') || '/'
  const [release,setRelease] = useState<Release|null>(null)
  const [releaseLoaded,setReleaseLoaded] = useState(false)
  const [recoEnabled,setRecoEnabled] = useState(()=>localStorage.getItem('recallx-reco')==='on')
  useEffect(()=>{localStorage.setItem('recallx-reco',recoEnabled?'on':'off')},[recoEnabled])
  const loadRelease = async () => {
    setReleaseLoaded(false)
    try { const response = await fetch('/api/releases/latest'); if (!response.ok) throw new Error('Release lookup unavailable'); setRelease(await response.json() as Release) }
    catch { setRelease({available:false,message:'Release information is temporarily unavailable.'}) }
    finally { setReleaseLoaded(true) }
  }
  useEffect(()=>{ if(path==='/'||path==='/download') void loadRelease() },[path])
  useEffect(()=>{
    const title = path==='/' ? 'RecallX — Your Computer’s Second Brain' : `${({features:'Features',download:'Download',demo:'Interactive demo',docs:'Documentation',roadmap:'Roadmap',changelog:'Changelog',privacy:'Privacy',contribute:'Contribute'} as Record<string,string>)[path.slice(1)]||'Not found'} · RecallX`
    document.title=title
  },[path])
  let content: React.ReactNode
  if(path==='/') content=<HomePage release={release}/>
  else if(path==='/features') content=<FeaturesPage/>
  else if(path==='/download') content=<DownloadPage release={releaseLoaded?release:null} retry={()=>void loadRelease()}/>
  else if(path==='/demo') content=<DemoPage/>
  else if(path==='/docs') content=<DocsPage/>
  else if(path==='/roadmap') content=<RoadmapPage/>
  else if(path==='/changelog') content=<ChangelogPage/>
  else if(path==='/privacy') content=<PrivacyPage/>
  else if(path==='/contribute') content=<ContributePage/>
  else content=<main className="shell page-main"><PageIntro eyebrow="404" title="We couldn’t find that page." text="That RecallX page may have moved. Head back to the product overview."/><a className="button button-primary" href="/">Back to RecallX <ArrowRight size={15}/></a></main>
  useEffect(()=>{
    const root=document.documentElement; const coarse=matchMedia('(pointer: coarse)').matches; const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
    if(coarse||reduced) return
    let activeTilt:HTMLElement|null=null
    const move=(e:PointerEvent)=>{if(e.pointerType==='touch')return;root.style.setProperty('--pointer-x',`${e.clientX}px`);root.style.setProperty('--pointer-y',`${e.clientY}px`);const target=e.target instanceof Element?e.target.closest('a,button,[draggable="true"]'):null;root.classList.toggle('pointer-interactive',Boolean(target));const magnet=target?.closest('.button-primary');if(magnet){const r=magnet.getBoundingClientRect();magnet.setAttribute('style',`--mag-x:${((e.clientX-r.left)/r.width-.5)*6}px;--mag-y:${((e.clientY-r.top)/r.height-.5)*6}px`)}else document.querySelectorAll('.button-primary[style*="--mag-x"]').forEach(el=>el.removeAttribute('style'));const tilt=e.target instanceof Element?e.target.closest<HTMLElement>('.tilt-card'):null;if(activeTilt&&activeTilt!==tilt){activeTilt.style.removeProperty('--tilt-x');activeTilt.style.removeProperty('--tilt-y')}activeTilt=tilt;if(tilt){const r=tilt.getBoundingClientRect();tilt.style.setProperty('--tilt-x',`${((e.clientY-r.top)/r.height-.5)*-5}deg`);tilt.style.setProperty('--tilt-y',`${((e.clientX-r.left)/r.width-.5)*7}deg`);tilt.style.setProperty('--shine-x',`${((e.clientX-r.left)/r.width)*100}%`);tilt.style.setProperty('--shine-y',`${((e.clientY-r.top)/r.height)*100}%`)}}
    const leave=()=>{root.classList.remove('pointer-interactive');document.querySelectorAll('.button-primary[style*="--mag-x"]').forEach(el=>el.removeAttribute('style'))}
    const scroll=()=>root.style.setProperty('--scroll-progress',`${scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)*100}%`)
    addEventListener('pointermove',move,{passive:true});addEventListener('pointerleave',leave);addEventListener('scroll',scroll,{passive:true});scroll()
    return()=>{removeEventListener('pointermove',move);removeEventListener('pointerleave',leave);removeEventListener('scroll',scroll)}
  },[])
  return <div className="site-app">{(path==='/'||path==='/demo')&&<AuroraCanvas/>}<div className="cursor-glow" aria-hidden="true"/><div className="scroll-progress" aria-hidden="true"/><Header path={path} recoEnabled={recoEnabled} onRecoToggle={setRecoEnabled}/>{content}<Footer/><RecoCompanion enabled={recoEnabled}/>{path==='/'&&<CinematicIntro/>}</div>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>)
