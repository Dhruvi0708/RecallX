import React, { useEffect, useRef, useState } from 'react'
import { FileCode2, FileImage, FileText, FolderKanban, Film, Presentation, Search, Sparkles } from 'lucide-react'

const MemoryCoreCanvas=React.lazy(()=>import('./MemoryCore3D'))

/** Lightweight procedural WebGL aurora. It pauses outside the viewport and when the tab is hidden. */
export function AuroraCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = canvasRef.current
    const gl = canvas?.getContext('webgl', { alpha: true, antialias: false, depth: false, powerPreference: 'low-power' })
    if (!canvas || !gl) { canvas?.classList.add('aurora-fallback'); return }
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches
    const vertex = `attribute vec2 p; void main(){gl_Position=vec4(p,0.,1.);}`
    const fragment = `precision mediump float; uniform vec2 r; uniform vec2 m; uniform float t; uniform vec2 c; uniform float ct; uniform vec3 trail[8];
      float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
      float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);}
      void main(){vec2 uv=gl_FragCoord.xy/r;vec2 q=(uv-.5)*vec2(r.x/r.y,1.);float tm=t*.1;
        float n=noise(q*2.4+vec2(tm,-tm*.7))+noise(q*4.2-vec2(tm*.6,tm))*.35;
        float flow=sin(q.x*2.5+q.y*3.0+n*4.0+tm)*.5+.5;
        float d=length((uv-m)*vec2(r.x/r.y,1.)); float touch=exp(-d*7.)*.18; float trailGlow=0.;
        for(int i=0;i<8;i++){vec3 pt=trail[i];float age=max(0.,t-pt.z);float td=length((uv-pt.xy)*vec2(r.x/r.y,1.));trailGlow+=exp(-age*1.8-td*26.)*.065;}
        float wave=exp(-abs(length((uv-c)*vec2(r.x/r.y,1.))-max(0.,(t-ct)*.65))*.055)*step(ct,t)*.22;
        vec3 col=mix(vec3(.13,.08,.32),vec3(.02,.65,.72),smoothstep(.54,.96,flow+n*.18));
        col=mix(col,vec3(.48,.19,.91),smoothstep(.22,.78,noise(q*1.6+tm))*.62);
        float vig=smoothstep(1.2,.15,length(q));float alpha=(.12+n*.12+touch+wave+trailGlow)*vig;
        gl_FragColor=vec4(col,alpha);}`
    const shader = (kind: number, source: string) => { const s = gl.createShader(kind)!; gl.shaderSource(s, source); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error('shader'); return s }
    let program: WebGLProgram
    try { program = gl.createProgram()!; gl.attachShader(program, shader(gl.VERTEX_SHADER, vertex)); gl.attachShader(program, shader(gl.FRAGMENT_SHADER, fragment)); gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error('program') }
    catch { canvas.classList.add('aurora-fallback'); return }
    gl.useProgram(program)
    const buffer = gl.createBuffer()!; gl.bindBuffer(gl.ARRAY_BUFFER, buffer); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1,3,-1,-1,3]), gl.STATIC_DRAW)
    const position = gl.getAttribLocation(program, 'p'); gl.enableVertexAttribArray(position); gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0)
    const uniforms = { r: gl.getUniformLocation(program, 'r'), m: gl.getUniformLocation(program, 'm'), t: gl.getUniformLocation(program, 't'), c: gl.getUniformLocation(program, 'c'), ct: gl.getUniformLocation(program, 'ct') }
    let width = 1, height = 1, visible = true, enabled = localStorage.getItem('recallx-site-effects') !== 'off', frame = 0, last = 0, mouse: [number,number] = [-2,-2], click: [number,number] = [-2,-2], clickedAt = -10, start = performance.now(), lastPoint:[number,number]=[-2,-2]
    const trailPoints=Array.from({length:8},()=>new Float32Array([-2,-2,-100]))
    let draw:(now:number)=>void=()=>{}
    const requestStaticFrame=()=>{if(reduced&&!frame&&enabled&&visible&&!document.hidden)frame=requestAnimationFrame(draw)}
    const resize = () => { const scale = Math.min(devicePixelRatio || 1, innerWidth < 700 ? .65 : (navigator.hardwareConcurrency || 8) < 6 ? .8 : 1.1); width = Math.max(1, Math.floor(innerWidth * scale)); height = Math.max(1, Math.floor(innerHeight * scale)); canvas.width = width; canvas.height = height; gl.viewport(0,0,width,height); gl.uniform2f(uniforms.r,width,height);requestStaticFrame() }
    const move = (e: PointerEvent) => { if(e.pointerType==='touch')return; mouse = [e.clientX/innerWidth, 1-e.clientY/innerHeight];const dx=mouse[0]-lastPoint[0],dy=mouse[1]-lastPoint[1];if(dx*dx+dy*dy>.00012){trailPoints.unshift(new Float32Array([mouse[0],mouse[1],(performance.now()-start)/1000]));trailPoints.pop();lastPoint=[...mouse]}requestStaticFrame() }
    const down = (e: PointerEvent) => { click = [e.clientX/innerWidth,1-e.clientY/innerHeight]; clickedAt=(performance.now()-start)/1000;requestStaticFrame() }
    draw = (now: number) => { frame=0;if (!enabled || !visible || document.hidden) return;if(!reduced&&now-last<((navigator.hardwareConcurrency||8)<6?60:33)){frame=requestAnimationFrame(draw);return}last=now
      const time = reduced ? 0 : (now-start)/1000; gl.uniform1f(uniforms.t,time); gl.uniform2f(uniforms.m,...mouse); gl.uniform2f(uniforms.c,...click); gl.uniform1f(uniforms.ct,clickedAt); gl.uniform3fv(gl.getUniformLocation(program,'trail[0]'),Float32Array.from(trailPoints.flatMap(p=>Array.from(p)))); gl.drawArrays(gl.TRIANGLES,0,3);if(!reduced)frame=requestAnimationFrame(draw) }
    const sync=()=>{const run=enabled&&visible&&!document.hidden;if(run&&!frame)frame=requestAnimationFrame(draw);else if(!run&&frame){cancelAnimationFrame(frame);frame=0}}
    const onEffects=(e:Event)=>{enabled=Boolean((e as CustomEvent<boolean>).detail);sync()}
    const onVisibility=()=>sync()
    const observer = new IntersectionObserver(entries => { visible=entries[0]?.isIntersecting ?? true;sync() }); observer.observe(document.querySelector('.hero-section')||document.querySelector('.demo-window')||canvas)
    resize(); addEventListener('resize',resize); addEventListener('pointermove',move,{passive:true}); addEventListener('pointerdown',down,{passive:true}); addEventListener('recallx-effects',onEffects); document.addEventListener('visibilitychange',onVisibility);sync()
    return () => { cancelAnimationFrame(frame); observer.disconnect(); removeEventListener('resize',resize); removeEventListener('pointermove',move); removeEventListener('pointerdown',down); removeEventListener('recallx-effects',onEffects); document.removeEventListener('visibilitychange',onVisibility); gl.deleteBuffer(buffer); gl.deleteProgram(program) }
  }, [])
  return <canvas ref={canvasRef} className="aurora-canvas" aria-hidden="true" />
}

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
  {name:'Aurora product brief.pdf',tag:'Project Aurora',type:'PDF'},
  {name:'Blue UI exploration.png',tag:'Visual ideas',type:'Screenshot'},
  {name:'Local search notes.md',tag:'Project Aurora',type:'Notes'},
  {name:'Recall prototype.tsx',tag:'Project Aurora',type:'Code'},
  {name:'Weekend reading list.txt',tag:'Personal',type:'Notes'},
]
export function MemoryPlayground() {
  const [query,setQuery]=useState(''); const [selected,setSelected]=useState(playgroundItems[0].name); const [project,setProject]=useState('All memories'); const [positions,setPositions]=useState<Record<string,{x:number;y:number}>>({})
  const visible=playgroundItems.filter(f=>(project==='All memories'||f.tag===project)&&`${f.name} ${f.tag} ${f.type}`.toLowerCase().includes(query.toLowerCase()))
  const active=playgroundItems.find(f=>f.name===selected)
  return <section className="shell playground-section" id="playground"><div className="playground-heading"><div><p className="eyebrow"><span className="eyebrow-dot"/> INTERACTIVE SAMPLE SPACE</p><h2>Enter the Memory Playground.</h2><p>Try a search, explore a project cluster, and follow the connections. These fictional examples never touch your files.</p></div><span className="sample-stamp">SAMPLE DATA · NO FILE ACCESS</span></div>
    <div className="playground-window"><div className="playground-toolbar"><span className="toolbar-lights"><i/><i/><i/></span><span>RecallX · Memory Playground</span><span className="live-chip"><i/>Interactive sample</span></div><div className="playground-body"><aside className="playground-sidebar"><span className="sidebar-caption">MEMORY SPACES</span>{['All memories','Project Aurora','Visual ideas','Personal'].map(name=><button className={project===name?'active':''} key={name} onClick={()=>{setProject(name);setSelected('')}}><FolderKanban size={14}/>{name}</button>)}</aside><div className="playground-main"><label className="playground-search"><Search size={17}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Try ‘blue presentation’ or ‘Aurora’" aria-label="Search sample memories"/><kbd>↵</kbd></label><div className="playground-canvas" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();const name=e.dataTransfer.getData('text/plain');const rect=e.currentTarget.getBoundingClientRect();if(name)setPositions(prev=>({...prev,[name]:{x:Math.max(2,Math.min(84,(e.clientX-rect.left)/rect.width*100)),y:Math.max(4,Math.min(75,(e.clientY-rect.top)/rect.height*100))}}))}}><svg viewBox="0 0 700 340" aria-hidden="true"><path d="M150 110 344 172 553 92M344 172 177 265M344 172 557 266M150 110 177 265"/></svg>{visible.map((item,i)=>{const point=positions[item.name];return <button draggable onDragStart={e=>e.dataTransfer.setData('text/plain',item.name)} onClick={()=>setSelected(item.name)} style={point?{left:`${point.x}%`,top:`${point.y}%`,right:'auto',bottom:'auto'}:undefined} className={`playground-node node-${i} ${selected===item.name?'selected':''}`} key={item.name}><span className="node-icon">{item.type==='Code'?<FileCode2 size={15}/>:item.type==='Screenshot'?<FileImage size={15}/>:<FileText size={15}/>}</span><span><strong>{item.name}</strong><small>{item.tag}</small></span></button>})}<span className="canvas-caption">Drag a memory · select to reveal its context</span></div><div className="playground-detail"><span className="detail-icon"><FileText size={17}/></span><div><small>SELECTED SAMPLE MEMORY</small><strong>{active?.name||'Choose a matching memory'}</strong><p>{active?`${active.type} · Connected to ${active.tag}`:'Search above or choose a project space to explore.'}</p></div>{active&&<span className="related-chip"><Sparkles size={12}/> 3 related ideas</span>}</div></div></div><p className="playground-disclaimer">Simulated interaction with bundled fictional records. Nothing is uploaded or read from this device.</p></div>
  </section>
}
