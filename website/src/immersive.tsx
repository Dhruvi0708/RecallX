import React, { useEffect, useRef, useState } from 'react'
import { ChevronRight, FileCode2, FileImage, FileText, FolderKanban, Film, Presentation, Search, Sparkles } from 'lucide-react'
import { FluidSimulationEngine } from './FluidSimulationEngine'

const MemoryCoreCanvas=React.lazy(()=>import('./MemoryCore3D'))

/** GPU fluid field. Pointer impulses drive velocity, vortices, dye and click ripples. */
export function FluidAuroraBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    let engine:FluidSimulationEngine|null=null,frame=0,lastFrame=0,start=performance.now(),enabled=localStorage.getItem('recallx-site-effects')!=='off',visible=true,reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
    let target={x:-2,y:-2},position={x:-2,y:-2},velocity={x:0,y:0},last={x:-2,y:-2,at:0},pointerActiveUntil=0
    let click:[number,number]=[-2,-2],clickedAt=-100
    const media=matchMedia('(prefers-reduced-motion: reduce)')
    const initialize=()=>{try{engine?.dispose();engine=new FluidSimulationEngine(canvas,document.documentElement.dataset.theme==='light');canvas.classList.remove('aurora-fallback')}catch{engine=null;canvas.classList.add('aurora-fallback')}}
    if(enabled)initialize()
    const mobile=innerWidth<700||(navigator.hardwareConcurrency||8)<6
    const draw=(now:number)=>{frame=0;if(!enabled||!visible||document.hidden||!engine)return;if(mobile&&now-lastFrame<32){frame=requestAnimationFrame(draw);return}const step=Math.min(.04,Math.max(.001,(now-(lastFrame||now-16))/1000));lastFrame=now;const blend=1-Math.exp(-step*15);if(target.x>=0){position.x+=(target.x-position.x)*blend;position.y+=(target.y-position.y)*blend}velocity.x*=Math.exp(-step*3.2);velocity.y*=Math.exp(-step*3.2);engine.render(step,(now-start)/1000,{x:position.x,y:position.y,vx:velocity.x,vy:velocity.y,active:now<pointerActiveUntil},click,(now-start)/1000-clickedAt);if(!reduced)frame=requestAnimationFrame(draw)}
    const sync=()=>{const shouldRun=enabled&&visible&&!document.hidden&&!reduced;if(shouldRun&&!frame)frame=requestAnimationFrame(draw);else if(!shouldRun&&frame){cancelAnimationFrame(frame);frame=0}}
    const move=(event:PointerEvent)=>{if(event.pointerType==='touch')return;const now=performance.now(),next={x:event.clientX/innerWidth,y:1-event.clientY/innerHeight};if(last.at){const elapsed=Math.max(.008,(now-last.at)/1000),dx=next.x-last.x,dy=next.y-last.y;velocity.x=velocity.x*.25+Math.max(-2.8,Math.min(2.8,dx/elapsed))*.75;velocity.y=velocity.y*.25+Math.max(-2.8,Math.min(2.8,dy/elapsed))*.75}target=next;last={...next,at:now};pointerActiveUntil=now+120;if(reduced)draw(now);else sync()}
    const down=(event:PointerEvent)=>{if(event.pointerType==='touch')return;const now=performance.now();click=[event.clientX/innerWidth,1-event.clientY/innerHeight];clickedAt=(now-start)/1000;target={x:click[0],y:click[1]};position={...target};pointerActiveUntil=now+260;velocity.x=0;velocity.y=0;if(reduced)draw(now);else sync()}
    const leave=()=>{last.at=0;pointerActiveUntil=0}
    const resize=()=>{try{engine?.resize()}catch{engine?.dispose();engine=null;canvas.classList.add('aurora-fallback')}sync()}
    const effects=(event:Event)=>{enabled=Boolean((event as CustomEvent<boolean>).detail);if(!enabled){cancelAnimationFrame(frame);frame=0;engine?.dispose();engine=null;canvas.width=1;canvas.height=1}else{initialize();sync()}}
    const theme=()=>{engine?.setTheme(document.documentElement.dataset.theme==='light')}
    const motion=()=>{reduced=media.matches;lastFrame=0;sync()}
    const observe=new IntersectionObserver(entries=>{visible=entries[0]?.isIntersecting??true;sync()});observe.observe(canvas)
    addEventListener('resize',resize,{passive:true});addEventListener('pointermove',move,{passive:true});addEventListener('pointerdown',down,{passive:true});addEventListener('pointerleave',leave,{passive:true});addEventListener('recallx-effects',effects);addEventListener('recallx-theme',theme);document.addEventListener('visibilitychange',sync);media.addEventListener?.('change',motion);sync()
    return()=>{cancelAnimationFrame(frame);observe.disconnect();removeEventListener('resize',resize);removeEventListener('pointermove',move);removeEventListener('pointerdown',down);removeEventListener('pointerleave',leave);removeEventListener('recallx-effects',effects);removeEventListener('recallx-theme',theme);document.removeEventListener('visibilitychange',sync);media.removeEventListener?.('change',motion);engine?.dispose()}
  }, [])
  return <canvas ref={canvasRef} className="aurora-canvas" aria-hidden="true" />
}

export const AuroraCanvas=FluidAuroraBackground
const fileObjects = [
  { name: 'Research notes', kind: 'Markdown', Icon: FileText, clue: 'A handful of ideas to connect' },
  { name: 'Aurora brief', kind: 'PDF', Icon: FileImage, clue: 'Project direction and milestones' },
  { name: 'Capture 042', kind: 'Screenshot', Icon: FileImage, clue: 'Whiteboard notes from a prototype' },
  { name: 'search.ts', kind: 'Code', Icon: FileCode2, clue: 'Local hybrid retrieval experiment' },
  { name: 'Demo reel', kind: 'Video', Icon: Film, clue: 'A short product walkthrough' },
  { name: 'Pitch deck', kind: 'Presentation', Icon: Presentation, clue: 'A presentation about private AI' },
]

export function MemoryCoreScene() {
  const [hint, setHint] = useState<string | null>(null)
  const [constellation, setConstellation] = useState(false)
  const [lite,setLite]=useState(()=>innerWidth<680||(navigator.hardwareConcurrency||8)<4)
  const count = useRef(0)
  useEffect(()=>{const adapt=()=>setLite(innerWidth<680||(navigator.hardwareConcurrency||8)<4);addEventListener('resize',adapt,{passive:true});return()=>removeEventListener('resize',adapt)},[])
  const move = (e: React.PointerEvent<HTMLDivElement>) => { const b=e.currentTarget.getBoundingClientRect(); e.currentTarget.style.setProperty('--rx',`${((e.clientY-b.top)/b.height-.5)*-12}deg`); e.currentTarget.style.setProperty('--ry',`${((e.clientX-b.left)/b.width-.5)*14}deg`) }
  return <div className={`memory-core-scene ${constellation?'is-constellation':''}`} onPointerMove={move} onPointerLeave={e=>{e.currentTarget.style.setProperty('--rx','0deg');e.currentTarget.style.setProperty('--ry','0deg')}} aria-label="Interactive visualization of connected digital memories">
    <div className="core-halo halo-a"/><div className="core-halo halo-b"/><div className="core-orbit orbit-flat orbit-flat-a"/><div className="core-orbit orbit-flat orbit-flat-b"/>
    {lite?<div className="three-core-canvas"><div className="three-static-fallback"><span>R<span>X</span></span></div></div>:<React.Suspense fallback={<div className="three-core-canvas"><div className="three-static-fallback"><span>R<span>X</span></span></div></div>}><MemoryCoreCanvas/></React.Suspense>}
    <button className="memory-core-trigger" aria-label="Memory Core. Activate three times to reveal a hidden constellation." onClick={()=>{count.current++; if(count.current>=3){setConstellation(v=>!v);count.current=0;setTimeout(()=>setConstellation(false),4200)}}}/>
    <svg className="core-connections" viewBox="0 0 600 470" aria-hidden="true"><path d="M96 106 300 235 500 95M300 235 111 360M300 235 492 365M96 106 111 360M500 95 492 365"/><circle cx="300" cy="235" r="5"/><circle cx="96" cy="106" r="3"/><circle cx="500" cy="95" r="3"/><circle cx="111" cy="360" r="3"/><circle cx="492" cy="365" r="3"/></svg>
    {fileObjects.map(({name,kind,Icon},i)=><button key={name} className={`orbit-file orbit-file-${i}`} onMouseEnter={()=>setHint(name)} onMouseLeave={()=>setHint(null)} onFocus={()=>setHint(name)} onBlur={()=>setHint(null)} onClick={()=>setHint(name)} aria-label={`${kind}: ${name}`}><Icon size={16}/><span>{name}</span></button>)}
    {hint&&<div className="core-tooltip" role="status"><Sparkles size={13}/>{fileObjects.find(f=>f.name===hint)?.clue}</div>}
    {constellation&&<div className="constellation-toast" role="status">A constellation of memories ✦</div>}
    <span className="scene-caption">A universe that starts with your files.</span>
  </div>
}

const playgroundItems = [
  {name:'Aurora product brief.pdf',tag:'Project Aurora',type:'PDF',date:'Today · 10:42 AM',preview:'A private memory workspace that reconnects files, ideas and moments across a project. The Aurora direction pairs local search with a calm, visual library.',ocr:'RECALLX · PROJECT AURORA · PRIVATE MEMORY WORKSPACE'},
  {name:'Blue UI exploration.png',tag:'Visual ideas',type:'Screenshot',date:'Yesterday · 4:16 PM',preview:'A visual exploration of layered indigo surfaces, soft cyan light and clear file context.',ocr:'VISUAL DIRECTION / INDIGO / CYAN / LOCAL FIRST'},
  {name:'Local search notes.md',tag:'Project Aurora',type:'Notes',date:'Yesterday · 11:08 AM',preview:'Search should understand the clue a person remembers, then show why each result matches.',ocr:'SEARCH BY A CLUE · SHOW THE CONNECTION'},
  {name:'Recall prototype.tsx',tag:'Project Aurora',type:'Code',date:'Mon · 2:31 PM',preview:'A small local-first search prototype with readable results and visible source context.',ocr:'function recall(query) { return memories.find(query) }'},
  {name:'Weekend reading list.txt',tag:'Personal',type:'Notes',date:'Sun · 9:20 AM',preview:'A short list of reading to return to when there is room to think.',ocr:'READING LIST · IDEAS TO RETURN TO'},
]
type PlaygroundMode='search'|'graph'|'timeline'|'preview'|'ask'|'ocr'
export function MemoryPlayground() {
  const [query,setQuery]=useState(''); const [selected,setSelected]=useState(playgroundItems[0].name); const [project,setProject]=useState('All memories'); const [positions,setPositions]=useState<Record<string,{x:number;y:number}>>({});const [mode,setMode]=useState<PlaygroundMode>('search');const [question,setQuestion]=useState('What connects these files?');const [searched,setSearched]=useState(false)
  const visible=playgroundItems.filter(f=>(project==='All memories'||f.tag===project)&&`${f.name} ${f.tag} ${f.type}`.toLowerCase().includes(query.toLowerCase()))
  const active=playgroundItems.find(f=>f.name===selected)
  const select=(name:string)=>{setSelected(name);const item=playgroundItems.find(file=>file.name===name);if(item)window.dispatchEvent(new CustomEvent('recallx-demo-search',{detail:{kind:'select',name:item.name}}))}
  const modes:Array<[PlaygroundMode,string]>= [['search','Find a file'],['graph','Explore connections'],['timeline','Memory timeline'],['preview','Open a preview'],['ask','Ask sample AI'],['ocr','Try OCR']]
  const answer=question==='What connects these files?'?'The brief, prototype and notes all belong to Project Aurora. The notes explain the search idea implemented by the prototype.' : question==='What was the visual direction?'?'The screenshot explores indigo surfaces, cyan light and a local-first visual language.' :'The project files were updated between Monday and today, with the notes and screenshot added most recently.'
  return <section className="shell playground-section" id="playground"><div className="playground-heading"><div><p className="eyebrow"><span className="eyebrow-dot"/> INTERACTIVE SAMPLE SPACE</p><h2>Enter the Memory Playground.</h2><p>Search and explore a fictional library: move files, follow project links, preview a document, test sample OCR, and ask a sample question.</p></div><span className="sample-stamp">SAMPLE DATA · NO FILE ACCESS</span></div>
    <div className="playground-window"><div className="playground-toolbar"><span className="toolbar-lights"><i/><i/><i/></span><span>RecallX · Memory Playground</span><span className="live-chip"><i/>Interactive sample</span></div><div className="playground-modes" role="group" aria-label="Sample memory tools">{modes.map(([id,label])=><button aria-pressed={mode===id} className={mode===id?'active':''} key={id} onClick={()=>setMode(id)}>{label}</button>)}</div><div className="playground-body"><aside className="playground-sidebar"><span className="sidebar-caption">MEMORY SPACES</span>{['All memories','Project Aurora','Visual ideas','Personal'].map(name=><button className={project===name?'active':''} key={name} onClick={()=>{setProject(name);setSelected('')}}><FolderKanban size={14}/>{name}</button>)}</aside><div className="playground-main">
      {mode==='search'&&<><form className="playground-search" onSubmit={e=>{e.preventDefault();setSearched(true);window.dispatchEvent(new CustomEvent('recallx-demo-search',{detail:{kind:'search',query}}))}}><Search size={17}/><input value={query} onChange={e=>{setQuery(e.target.value);setSearched(false)}} placeholder="Try ‘blue presentation’ or ‘Aurora’" aria-label="Search sample memories"/><button aria-label="Search sample memories"><span>Search</span><kbd>↵</kbd></button></form><div className={`playground-canvas ${searched?'is-searching':''}`} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();const name=e.dataTransfer.getData('text/plain');const rect=e.currentTarget.getBoundingClientRect();if(name)setPositions(prev=>({...prev,[name]:{x:Math.max(2,Math.min(84,(e.clientX-rect.left)/rect.width*100)),y:Math.max(4,Math.min(75,(e.clientY-rect.top)/rect.height*100))}}))}}><svg viewBox="0 0 700 340" aria-hidden="true"><path d="M150 110 344 172 553 92M344 172 177 265M344 172 557 266M150 110 177 265"/></svg>{visible.map((item,i)=>{const point=positions[item.name];return <button draggable onDragStart={e=>e.dataTransfer.setData('text/plain',item.name)} onClick={()=>select(item.name)} style={point?{left:`${point.x}%`,top:`${point.y}%`,right:'auto',bottom:'auto'}:undefined} className={`playground-node node-${i} ${selected===item.name?'selected':''}`} key={item.name}><span className="node-icon">{item.type==='Code'?<FileCode2 size={15}/>:item.type==='Screenshot'?<FileImage size={15}/>:<FileText size={15}/>}</span><span><strong>{item.name}</strong><small>{item.tag}</small></span></button>})}<span className="canvas-caption">Drag a memory · select to reveal its context</span></div>{searched&&<p className="sample-search-feedback" role="status">{visible.length?`${visible.length} sample memories found. Results follow the query and selected memory space.`:'No sample memories match. Try “Aurora”, “notes” or “blue”.'}</p>}<div className="playground-detail"><span className="detail-icon"><FileText size={17}/></span><div><small>SELECTED SAMPLE MEMORY</small><strong>{active?.name||'Choose a matching memory'}</strong><p>{active?`${active.type} · Connected to ${active.tag}`:'Search above or choose a project space to explore.'}</p></div>{active&&<span className="related-chip"><Sparkles size={12}/> 3 related ideas</span>}</div></>}
      {mode==='graph'&&<div className="playground-graph"><svg viewBox="0 0 700 340" aria-hidden="true"><path d="M140 90 340 170 550 82M340 170 180 270M340 170 560 265M140 90 180 270M550 82 560 265"/></svg>{playgroundItems.map((item,i)=><button key={item.name} className={`graph-memory graph-memory-${i} ${selected===item.name?'selected':''}`} onClick={()=>select(item.name)}><span>{item.type==='Screenshot'?<FileImage size={17}/>:item.type==='Code'?<FileCode2 size={17}/>:<FileText size={17}/>}</span><strong>{item.name}</strong><small>{item.tag}</small></button>)}<p>Choose a memory to see its project connections. All nodes are fictional samples.</p></div>}
      {mode==='timeline'&&<div className="playground-timeline"><p className="sample-view-label">A WEEK IN SAMPLE MEMORY</p>{playgroundItems.map(item=><button key={item.name} className={`timeline-memory ${selected===item.name?'selected':''}`} onClick={()=>select(item.name)}><span className="timeline-dot"/><time>{item.date}</time><span className="timeline-file"><strong>{item.name}</strong><small>{item.tag} · {item.type}</small></span><ChevronRight size={15}/></button>)}</div>}
      {mode==='preview'&&<div className="sample-document-preview"><div className="preview-toolbar"><span>PREVIEW · SAMPLE FILE</span><span className="preview-badge">Fictional content</span></div><label className="preview-picker">Open sample document<select value={active?.name||''} onChange={e=>select(e.target.value)}>{playgroundItems.map(item=><option key={item.name} value={item.name}>{item.name}</option>)}</select></label><article className="preview-paper"><span>{active?.type||'Document'} · {active?.tag}</span><h3>{active?.name}</h3><p>{active?.preview}</p><small>Source: bundled fictional sample · no visitor files are accessed.</small></article></div>}
      {mode==='ask'&&<div className="sample-ask"><p className="sample-view-label">ASK YOUR FILES · SIMULATED RESPONSE</p><label>Example question<select value={question} onChange={e=>setQuestion(e.target.value)}><option>What connects these files?</option><option>What was the visual direction?</option><option>When were these memories updated?</option></select></label><div className="ask-bubble"><span><Sparkles size={14}/> Sample answer</span><p>{answer}</p><small>Sources: Local search notes.md · Aurora product brief.pdf · Recall prototype.tsx</small></div><p className="sample-disclosure">This is a scripted sample, not an AI response from your device.</p></div>}
      {mode==='ocr'&&<div className="sample-ocr"><div className="ocr-image" role="img" aria-label="Fictional sample card with text detected by OCR"><span>RECALLX</span><strong>Project Aurora</strong><i>Local-first memory</i><b>Search by a clue.</b><div className="ocr-scan-line"/></div><div className="ocr-result"><span className="sample-view-label">SAMPLE OCR · DETECTED TEXT</span><p>{active?.ocr}</p><button onClick={()=>{select('Blue UI exploration.png');setMode('preview')}}>Open the source preview <ChevronRight size={14}/></button><small>Demonstration text only; no image upload or device access.</small></div></div>}
    </div></div><p className="playground-disclaimer">Simulated interaction with bundled fictional records. Nothing is uploaded or read from this device.</p></div>
  </section>
}
