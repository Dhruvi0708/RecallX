import { useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import * as THREE from 'three'

const TAU=Math.PI*2
const particleBase=Array.from({length:180},(_,i)=>{const y=1-(i/(179))*2;const radius=Math.sqrt(1-y*y);const a=Math.PI*(3-Math.sqrt(5))*i;return new THREE.Vector3(Math.cos(a)*radius*1.38,y*1.38,Math.sin(a)*radius*1.38)})
const connections=new THREE.BufferGeometry().setFromPoints(particleBase.flatMap((p,i)=>i%3===0?[p,particleBase[(i+11)%particleBase.length]]:[]))

function InteractiveParticles(){
  const mesh=useRef<THREE.InstancedMesh>(null);const {pointer}=useThree();const dummy=useMemo(()=>new THREE.Object3D(),[])
  useFrame((state)=>{if(!mesh.current)return;const t=state.clock.elapsedTime;const mx=pointer.x*1.7,my=pointer.y*1.4
    particleBase.forEach((p,i)=>{const pulse=1+Math.sin(t*1.4+i*.8)*.055;const dx=p.x-mx,dy=p.y-my,d=Math.sqrt(dx*dx+dy*dy);const repel=Math.max(0,1-d/.85)*.24;const attract=Math.max(0,Math.min(1,(d-.55)/1.3))*.055;const force=repel-attract;dummy.position.set(p.x+(d?dx/d*force:0),p.y+(d?dy/d*force:0)+Math.sin(t+i)*.012,p.z);dummy.scale.setScalar((i%11===0?.034:.014)*pulse);dummy.updateMatrix();mesh.current!.setMatrixAt(i,dummy.matrix)})
    mesh.current.instanceMatrix.needsUpdate=true
  })
  return <instancedMesh ref={mesh} args={[undefined,undefined,particleBase.length]}><sphereGeometry args={[1,6,6]}/><meshBasicMaterial color="#a9a0ff" transparent opacity={.8}/></instancedMesh>
}

function FloatingDocuments(){
  const group=useRef<THREE.Group>(null);const documentRefs=useRef<Array<THREE.Group|null>>([]);const dragging=useRef<number|null>(null);const nodes=useMemo(()=>Array.from({length:9},(_,i)=>({a:i/9*TAU,r:2.02+(i%3)*.13,y:Math.sin(i*7.1)*.88,scale:.12+(i%3)*.035,color:['#b49aff','#70d9f5','#e2b9ff'][i%3]})),[])
  useFrame((s,dt)=>{if(group.current){group.current.rotation.y+=dt*.11;group.current.rotation.x=Math.sin(s.clock.elapsedTime*.2)*.04}})
  return <group ref={group}>{nodes.map((n,i)=><group ref={el=>{documentRefs.current[i]=el}} key={i} position={[Math.cos(n.a)*n.r,n.y,Math.sin(n.a)*n.r]} onPointerDown={e=>{e.stopPropagation();dragging.current=i;(e.nativeEvent.target as Element|null)?.setPointerCapture?.(e.pointerId)}} onPointerMove={e=>{if(dragging.current!==i||!group.current||!documentRefs.current[i])return;e.stopPropagation();const local=group.current.worldToLocal(e.point.clone());documentRefs.current[i]!.position.set(local.x,local.y,local.z)}} onPointerUp={e=>{if(dragging.current===i){dragging.current=null;(e.nativeEvent.target as Element|null)?.releasePointerCapture?.(e.pointerId)}}}>
    <mesh rotation={[.2+i*.2,.5,.15]} scale={[n.scale*1.15,n.scale*1.45,n.scale*.14]} onPointerOver={e=>{e.stopPropagation();const material=(e.object as THREE.Mesh).material as THREE.MeshPhysicalMaterial;material.emissiveIntensity=.8}} onPointerOut={e=>{const material=(e.object as THREE.Mesh).material as THREE.MeshPhysicalMaterial;material.emissiveIntensity=.24}}><boxGeometry args={[1,1,1]}/><meshPhysicalMaterial color={n.color} emissive={n.color} emissiveIntensity={.24} metalness={.42} roughness={.28} clearcoat={.9}/></mesh>
    <mesh position={[0,0,n.scale*.14]}><sphereGeometry args={[n.scale*.08,8,8]}/><meshBasicMaterial color="#eff6ff"/></mesh>
  </group>)}</group>
}

function MemoryGeometry(){
  const group=useRef<THREE.Group>(null);const core=useRef<THREE.Mesh>(null);const ribbons=useRef<THREE.Group>(null);const {pointer}=useThree()
  const geometry=useMemo(()=>new THREE.IcosahedronGeometry(1,4),[]);const original=useMemo(()=>Float32Array.from(geometry.attributes.position.array),[geometry])
  const airflow=useMemo(()=>[0,1,2].map(index=>{const points=Array.from({length:9},(_,i)=>{const a=i/8*TAU;const radius=2.7+index*.13+Math.sin(a*2+index)*.18;return new THREE.Vector3(Math.cos(a)*radius,Math.sin(a*2+index)*.24,Math.sin(a)*radius)});return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points),96,.008,5,false)}),[])
  useFrame((state,dt)=>{if(!group.current||!core.current)return;const t=state.clock.elapsedTime;group.current.rotation.y+=dt*.12;group.current.rotation.x=THREE.MathUtils.damp(group.current.rotation.x,pointer.y*.18,.7,dt);group.current.rotation.z=THREE.MathUtils.damp(group.current.rotation.z,-pointer.x*.2,.7,dt);const pulse=1+Math.sin(t*.8)*.018;core.current.scale.setScalar(pulse);const positions=geometry.attributes.position;for(let i=0;i<positions.count;i++){const x=original[i*3],y=original[i*3+1],z=original[i*3+2];const wobble=1+Math.sin(t*1.3+x*7+y*5+z*6)*.017;positions.setXYZ(i,x*wobble,y*wobble,z*wobble)}positions.needsUpdate=true;geometry.computeVertexNormals();if(ribbons.current){ribbons.current.rotation.y-=dt*.045;ribbons.current.rotation.x=Math.sin(t*.13)*.035}})
  return <group ref={group}>
    <mesh ref={core} geometry={geometry}>
      <meshPhysicalMaterial color="#9670ff" emissive="#311274" emissiveIntensity={.7} metalness={.48} roughness={.16} clearcoat={1} clearcoatRoughness={.08} iridescence={.92} iridescenceIOR={1.4} iridescenceThicknessRange={[120,620]} transmission={.28} thickness={.8} ior={1.24} transparent opacity={.82}/>
    </mesh>
    <mesh scale={1.28}><icosahedronGeometry args={[1,2]}/><meshBasicMaterial color="#56d8ff" wireframe transparent opacity={.14}/></mesh>
    <lineSegments geometry={connections}><lineBasicMaterial color="#a9c9ff" transparent opacity={.36}/></lineSegments>
    <InteractiveParticles/><FloatingDocuments/>
    <group ref={ribbons}>{airflow.map((curve,i)=><mesh key={i} geometry={curve}><meshBasicMaterial color={i===1?'#38d8f2':'#a17cff'} transparent opacity={.23} /></mesh>)}</group>
    <mesh rotation={[.7,.2,0]}><torusGeometry args={[2.27,.006,4,160]}/><meshBasicMaterial color="#7deaff" transparent opacity={.36}/></mesh>
    <mesh rotation={[-.42,.4,.7]}><torusGeometry args={[2.44,.004,4,160]}/><meshBasicMaterial color="#a17cff" transparent opacity={.32}/></mesh>
    <pointLight position={[2,2,3]} color="#82eaff" intensity={2.1} distance={7}/><pointLight position={[-2,-1,-2]} color="#9c4dff" intensity={2.4} distance={7}/>
  </group>
}

export default function MemoryCore3D(){
  const host=useRef<HTMLDivElement>(null);const [visible,setVisible]=useState(true);const [pageActive,setPageActive]=useState(true);const [enabled,setEnabled]=useState(localStorage.getItem('recallx-site-effects')!=='off');const [reduced,setReduced]=useState(false);const [dpr,setDpr]=useState(1)
  useEffect(()=>{
    const target=host.current;if(!target)return;const query=matchMedia('(prefers-reduced-motion: reduce)');const updateReduced=()=>setReduced(query.matches);updateReduced();query.addEventListener?.('change',updateReduced)
    const observer=new IntersectionObserver(entries=>setVisible(Boolean(entries[0]?.isIntersecting)));observer.observe(target)
    const page=()=>setPageActive(!document.hidden);document.addEventListener('visibilitychange',page)
    const effectChange=(e:Event)=>setEnabled(Boolean((e as CustomEvent<boolean>).detail));window.addEventListener('recallx-effects',effectChange)
    const adaptive=()=>setDpr(Math.min(devicePixelRatio||1,innerWidth<700?.75:(navigator.hardwareConcurrency||8)<6?.85:1.1));adaptive();addEventListener('resize',adaptive)
    return()=>{observer.disconnect();document.removeEventListener('visibilitychange',page);window.removeEventListener('recallx-effects',effectChange);removeEventListener('resize',adaptive);query.removeEventListener?.('change',updateReduced)}
  },[])
  const running=visible&&pageActive&&enabled
  return <div className="three-core-canvas" ref={host} aria-hidden="true"><Canvas dpr={dpr} frameloop={running&&!reduced?'always':'demand'} camera={{position:[0,0,7.4],fov:38}} gl={{alpha:true,antialias:false,powerPreference:'low-power',stencil:false,depth:true}} fallback={<div className="three-static-fallback"/>} onCreated={({gl})=>gl.setClearColor('#000000',0)}>
    <fog attach="fog" args={['#080914',6,12]}/><ambientLight intensity={.75}/><MemoryGeometry/>
  </Canvas></div>
}
