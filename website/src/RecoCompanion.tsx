import { useEffect, useRef, useState } from 'react'
import { Sparkles } from 'lucide-react'

type Mood='idle'|'curious'|'happy'|'thinking'|'searching'|'sleeping'|'waking'|'celebrating'

/** Small, optional CSS 3D companion that looks toward the cursor without chasing controls. */
export function RecoCompanion({enabled}:{enabled:boolean}){
  const host=useRef<HTMLDivElement>(null),[mood,setMood]=useState<Mood>('idle'),[message,setMessage]=useState(''),clickTimer=useRef(0)
  const moodState=useRef<Mood>(mood),messageState=useRef(message);moodState.current=mood;messageState.current=message
  useEffect(()=>{
    if(!enabled)return
    const element=host.current;if(!element)return
    let frame=0,sleepTimer=0,messageTimer=0,active=true
    const target={x:0,y:0},position={x:0,y:0}
    const wake=()=>{if(moodState.current==='sleeping'){setMood('waking');window.clearTimeout(messageTimer);messageTimer=window.setTimeout(()=>setMood('curious'),420)}window.clearTimeout(sleepTimer);sleepTimer=window.setTimeout(()=>{setMood('sleeping');setMessage('')},18000)}
    const move=(event:PointerEvent)=>{target.x=Math.max(-10,Math.min(10,(event.clientX/innerWidth-.5)*20));target.y=Math.max(-8,Math.min(8,(event.clientY/innerHeight-.5)*16));element.style.setProperty('--look-x',`${Math.max(-4,Math.min(4,target.x*.38))}px`);element.style.setProperty('--look-y',`${Math.max(-3,Math.min(3,target.y*.38))}px`);if(event.target instanceof Element&&event.target.closest('a,button'))setMood('curious');else if(moodState.current==='curious'&&!messageState.current)setMood('idle');wake()}
    const animate=()=>{if(!active)return;position.x+=(target.x-position.x)*.055;position.y+=(target.y-position.y)*.055;element.style.setProperty('--reco-x',`${position.x}px`);element.style.setProperty('--reco-y',`${position.y}px`);frame=requestAnimationFrame(animate)}
    const demo=(event:Event)=>{const detail=(event as CustomEvent<{kind?:string;query?:string}>).detail||{};if(detail.kind==='search'){setMood('thinking');window.clearTimeout(messageTimer);messageTimer=window.setTimeout(()=>{setMood('searching');setMessage(detail.query?`Searching sample memories for “${detail.query}”.`:'Searching the sample library…')},320);window.clearTimeout(sleepTimer);sleepTimer=window.setTimeout(()=>{setMood('celebrating');setMessage('Memory restored!');messageTimer=window.setTimeout(()=>{setMessage('');setMood('idle')},2100)},1800)}else if(detail.kind==='select')setMood('curious')}
    sleepTimer=window.setTimeout(()=>{setMood('sleeping')},18000);frame=requestAnimationFrame(animate);addEventListener('pointermove',move,{passive:true});addEventListener('recallx-demo-search',demo)
    return()=>{active=false;cancelAnimationFrame(frame);clearTimeout(sleepTimer);clearTimeout(messageTimer);removeEventListener('pointermove',move);removeEventListener('recallx-demo-search',demo)}
  },[enabled])
  if(!enabled)return null
  return <div className={`reco-companion mood-${mood}`} ref={host}>
    {message&&<span className="reco-message" role="status">{message}</span>}
    <button className="reco-body" aria-label="Reco, your RecallX memory companion. Click to say hello." onClick={()=>{setMood('celebrating');setMessage('Memory restored!');window.clearTimeout(clickTimer.current);clickTimer.current=window.setTimeout(()=>{setMessage('');setMood('idle')},2600)}}>
      <span className="reco-antenna"><i/></span><span className="reco-face"><i/><i/><b/></span><span className="reco-shell-glint"/><span className="reco-star"><Sparkles size={10}/></span>
    </button>
  </div>
}
