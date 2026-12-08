import { useEffect, useRef } from 'react'

type Particle={x:number;y:number;tx:number;ty:number;vx:number;vy:number;phase:number;hue:number}

/** Text-shaped particles with spring return, cursor repulsion, attraction and click bursts. */
export function ParticleWordmark({className='particle-wordmark',label='RECALLX'}:{className?:string;label?:string}){
  const canvasRef=useRef<HTMLCanvasElement>(null)
  useEffect(()=>{
    const canvas=canvasRef.current;if(!canvas)return
    const context=canvas.getContext('2d');if(!context)return
    const motion=matchMedia('(prefers-reduced-motion: reduce)')
    let points:Particle[]=[],width=1,height=1,frame=0,visible=true,hovered=false,reduced=motion.matches,time=0,burst=0
    const cursor={x:-1000,y:-1000,vx:0,vy:0,down:false,lastX:-1000,lastY:-1000}
    const setup=()=>{
      const rect=canvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio||1,1.5);width=Math.max(1,rect.width);height=Math.max(1,rect.height);canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);context.setTransform(dpr,0,0,dpr,0,0)
      const stamp=document.createElement('canvas'),stampContext=stamp.getContext('2d',{willReadFrequently:true});if(!stampContext)return
      stamp.width=Math.ceil(width);stamp.height=Math.ceil(height);const fontSize=Math.min(width*.17,height*.76,132);stampContext.font=`900 ${fontSize}px Arial, sans-serif`;stampContext.textAlign='center';stampContext.textBaseline='middle';stampContext.fillStyle='#fff';stampContext.fillText(label,width/2,height/2,width*.94)
      const pixels=stampContext.getImageData(0,0,stamp.width,stamp.height).data,step=width<650?4:3.2,next:Particle[]=[]
      for(let y=2;y<height;y+=step)for(let x=2;x<width;x+=step)if(pixels[(Math.floor(y)*stamp.width+Math.floor(x))*4+3]>100)next.push({x:x+(Math.random()-.5)*8,y:y+(Math.random()-.5)*8,tx:x,ty:y,vx:(Math.random()-.5)*.5,vy:(Math.random()-.5)*.5,phase:Math.random()*Math.PI*2,hue:Math.random()})
      const cap=width<650?850:1750;points=next.length>cap?next.filter((_,i)=>i%Math.ceil(next.length/cap)===0):next
      if(!frame)frame=requestAnimationFrame(draw)
    }
    const draw=(now:number)=>{
      frame=0;if(!visible)return;time=now*.001;context.globalCompositeOperation='destination-out';context.fillStyle='rgba(5,5,9,.28)';context.fillRect(0,0,width,height);context.globalCompositeOperation='lighter'
      for(const p of points){let ax=(p.tx-p.x)*.032,ay=(p.ty-p.y)*.032;if(!reduced){ax+=Math.cos(time*.7+p.phase)*.012;ay+=Math.sin(time*.8+p.phase)*.01}
        const dx=p.x-cursor.x,dy=p.y-cursor.y,d=Math.hypot(dx,dy),radius=cursor.down?210:150
        if(hovered&&d<radius){const falloff=(1-d/radius)**2;if(cursor.down){ax+=(-dx/(d||1))*falloff*.36;ay+=(-dy/(d||1))*falloff*.36}else{const kick=Math.min(1.8,Math.hypot(cursor.vx,cursor.vy)*.075);ax+=(dx/(d||1))*falloff*(.75+kick)+cursor.vx*.0015*falloff+(dy/(d||1))*falloff*.18;ay+=(dy/(d||1))*falloff*(.75+kick)+cursor.vy*.0015*falloff-(dx/(d||1))*falloff*.18}}
        if(burst&&now<burst+520){const f=1-(now-burst)/520,dist=Math.hypot(p.tx-width/2,p.ty-height/2);if(dist<Math.min(width,height)*.54){ax+=(p.x-width/2)/(dist||1)*f*.22;ay+=(p.y-height/2)/(dist||1)*f*.22}}
        p.vx=(p.vx+ax)*.86;p.vy=(p.vy+ay)*.86;p.x+=p.vx;p.y+=p.vy
        const proximity=hovered?Math.max(0,1-d/radius):0,hue=(202+p.hue*52+proximity*92+Math.sin(time*.6+p.phase)*4)%360,alpha=.48+proximity*.52;context.fillStyle=`hsla(${hue},92%,${70+proximity*16}%,${alpha})`;context.beginPath();context.arc(p.x,p.y,proximity>0?1.5:1.12,0,Math.PI*2);context.fill()
      }
      context.globalCompositeOperation='source-over';if(visible)frame=requestAnimationFrame(draw)
    }
    const pointer=(event:PointerEvent)=>{const rect=canvas.getBoundingClientRect(),nowX=event.clientX-rect.left,nowY=event.clientY-rect.top;cursor.vx=nowX-cursor.lastX;cursor.vy=nowY-cursor.lastY;cursor.x=nowX;cursor.y=nowY;cursor.lastX=nowX;cursor.lastY=nowY;hovered=true;if(!frame)frame=requestAnimationFrame(draw)}
    const leave=()=>{hovered=false;cursor.down=false;cursor.x=-1000;cursor.y=-1000}
    const triggerBurst=()=>{burst=performance.now();if(!frame)frame=requestAnimationFrame(draw)}
    const down=(event:PointerEvent)=>{pointer(event);cursor.down=true;triggerBurst();if(canvas.setPointerCapture)canvas.setPointerCapture(event.pointerId)}
    const up=()=>{cursor.down=false}
    const onBurst=()=>triggerBurst()
    const onMotion=()=>{reduced=motion.matches}
    const observer=new IntersectionObserver(entries=>{visible=entries[0]?.isIntersecting??true;if(visible&&!frame)frame=requestAnimationFrame(draw);if(!visible&&frame){cancelAnimationFrame(frame);frame=0}});observer.observe(canvas)
    const resize=new ResizeObserver(setup);resize.observe(canvas);setup();canvas.addEventListener('pointermove',pointer,{passive:true});canvas.addEventListener('pointerleave',leave);canvas.addEventListener('pointerdown',down);canvas.addEventListener('pointerup',up);motion.addEventListener?.('change',onMotion)
    window.addEventListener('recallx-particle-burst',onBurst)
    return()=>{cancelAnimationFrame(frame);observer.disconnect();resize.disconnect();canvas.removeEventListener('pointermove',pointer);canvas.removeEventListener('pointerleave',leave);canvas.removeEventListener('pointerdown',down);canvas.removeEventListener('pointerup',up);motion.removeEventListener?.('change',onMotion);window.removeEventListener('recallx-particle-burst',onBurst)}
  },[label])
  return <><canvas ref={canvasRef} className={className} aria-hidden="true"/><span className="sr-only">{label} interactive particle wordmark</span></>
}
