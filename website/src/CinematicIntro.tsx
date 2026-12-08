import { useEffect, useState } from 'react'
import { ArrowRight, FastForward } from 'lucide-react'
import { ParticleWordmark } from './ParticleWordmark'

const messages=['Initialising memory system…','Reconnecting forgotten fragments…','Your digital memory is awakening.']

/** One-time, skippable opening; it never traps keyboard, touch, or reduced-motion users. */
export function CinematicIntro(){
  const [visible,setVisible]=useState(()=>!localStorage.getItem('recallx-intro-seen'))
  const [stage,setStage]=useState(0)
  const [leaving,setLeaving]=useState(false)
  useEffect(()=>{if(!visible)return;const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;const ids:number[]=[];if(reduced)setStage(messages.length);else messages.forEach((_,i)=>ids.push(window.setTimeout(()=>setStage(i+1),650+i*730)));return()=>ids.forEach(clearTimeout)},[visible])
  const enter=()=>{localStorage.setItem('recallx-intro-seen','true');window.dispatchEvent(new Event('recallx-particle-burst'));setLeaving(true);window.setTimeout(()=>setVisible(false),720)}
  if(!visible)return null
  return <aside className={`cinematic-intro ${leaving?'is-leaving':''}`} aria-label="RecallX introduction">
    <div className="intro-atmosphere" aria-hidden="true"/><div className="intro-copy">
      <div className="intro-status"><i/> RECALLX · MEMORY SYSTEM</div>
      <div className={`intro-word ${stage>=2?'is-assembled':''}`}><ParticleWordmark className="particle-wordmark intro-particles"/></div>
      <div className="intro-sequence" aria-live="polite">{messages.slice(0,stage).map((message,index)=><p key={message} className={index===stage-1?'current':''}><span>0{index+1}</span>{message}</p>)}</div>
      <p className="intro-tagline">Nothing is truly lost. Just waiting to be remembered.</p>
      <button className="intro-enter" onClick={enter}>Enter the Memory Universe <ArrowRight size={16}/></button>
    </div>
    <button className="intro-skip" onClick={enter}><FastForward size={13}/> Skip intro</button>
  </aside>
}
