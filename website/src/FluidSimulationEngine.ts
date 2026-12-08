type Target = { texture: WebGLTexture; framebuffer: WebGLFramebuffer }
type Pair = { read: Target; write: Target }
type Program = { value: WebGLProgram; uniforms: Map<string, WebGLUniformLocation | null> }

const vertex = `#version 300 es
in vec2 position; out vec2 vUv;
void main(){vUv=position*.5+.5;gl_Position=vec4(position,0.,1.);}`

const advectVelocity = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D field;uniform vec2 texel;uniform vec2 pointer;uniform vec2 pointerVelocity;uniform vec2 clickPoint;uniform float pointerActive;uniform float clickAge;uniform float dt;uniform float time;uniform float aspect;
void main(){vec2 v=texture(field,vUv).xy;vec2 back=clamp(vUv-v*dt,texel*.5,vec2(1.)-texel*.5);v=texture(field,back).xy;vec2 q=(vUv-pointer)*vec2(aspect,1.);float brush=exp(-dot(q,q)/.0064)*pointerActive;v+=pointerVelocity*brush*dt*.72;v+=vec2(-q.y,q.x)*brush*dt*.42;vec2 idle=(vec2(cos(vUv.y*8.+time*.22),sin(vUv.x*7.-time*.18)))*.018;v+=idle*dt;float age=max(clickAge,0.);vec2 rippleDelta=(vUv-clickPoint)*vec2(aspect,1.);float radius=length(rippleDelta);float ring=exp(-pow((radius-age*.34)/.012,2.))*exp(-age*2.4)*step(0.,clickAge);v+=normalize(rippleDelta+vec2(1e-5))*ring*.65;v*=exp(-.8*dt);float speed=length(v);if(speed>1.8)v*=1.8/speed;color=vec4(v,0.,1.);}`

const vorticity = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D field;uniform vec2 texel;uniform float dt;uniform float strength;
float curlAt(vec2 p){float l=texture(field,p-vec2(texel.x,0.)).y;float r=texture(field,p+vec2(texel.x,0.)).y;float b=texture(field,p-vec2(0.,texel.y)).x;float t=texture(field,p+vec2(0.,texel.y)).x;return .5*(r-l-t+b);}
void main(){float curl=curlAt(vUv);vec2 g=vec2(abs(curlAt(vUv+vec2(texel.x,0.)))-abs(curlAt(vUv-vec2(texel.x,0.))),abs(curlAt(vUv+vec2(0.,texel.y)))-abs(curlAt(vUv-vec2(0.,texel.y))));vec2 n=normalize(g+vec2(1e-5));vec2 force=vec2(n.y,-n.x)*curl*strength;vec2 v=texture(field,vUv).xy+force*dt;color=vec4(v,0.,1.);}`

const divergence = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D velocity;uniform vec2 texel;
void main(){vec2 l=texture(velocity,vUv-vec2(texel.x,0.)).xy;vec2 r=texture(velocity,vUv+vec2(texel.x,0.)).xy;vec2 b=texture(velocity,vUv-vec2(0.,texel.y)).xy;vec2 t=texture(velocity,vUv+vec2(0.,texel.y)).xy;float d=.5*((r.x-l.x)+(t.y-b.y));color=vec4(d,0.,0.,1.);}`

const pressureSolve = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D pressure;uniform sampler2D divergenceField;uniform vec2 texel;
void main(){float l=texture(pressure,vUv-vec2(texel.x,0.)).x;float r=texture(pressure,vUv+vec2(texel.x,0.)).x;float b=texture(pressure,vUv-vec2(0.,texel.y)).x;float t=texture(pressure,vUv+vec2(0.,texel.y)).x;float d=texture(divergenceField,vUv).x;color=vec4((l+r+b+t-d)*.25,0.,0.,1.);}`

const project = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D velocity;uniform sampler2D pressure;uniform vec2 texel;uniform float dt;
void main(){float l=texture(pressure,vUv-vec2(texel.x,0.)).x;float r=texture(pressure,vUv+vec2(texel.x,0.)).x;float b=texture(pressure,vUv-vec2(0.,texel.y)).x;float t=texture(pressure,vUv+vec2(0.,texel.y)).x;vec2 v=texture(velocity,vUv).xy-vec2(r-l,t-b)*.5*dt;color=vec4(v,0.,1.);}`

const advectDye = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D dye;uniform sampler2D velocity;uniform vec2 texel;uniform vec2 pointer;uniform vec2 previousPointer;uniform vec2 pointerVelocity;uniform float pointerActive;uniform float dt;uniform float time;
float segmentDistance(vec2 p,vec2 a,vec2 b){vec2 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/max(dot(ba,ba),1e-6),0.,1.);return length(pa-ba*h);}
void main(){vec2 v=texture(velocity,vUv).xy;vec4 ink=texture(dye,clamp(vUv-v*dt,texel*.5,vec2(1.)-texel*.5))*exp(-.3*dt);vec2 aspect=vec2(1.65,1.);float speed=length(pointerVelocity);float dist=segmentDistance((vUv-pointer)*aspect,(previousPointer-pointer)*aspect,vec2(0.));float brush=exp(-dist*dist/.0036)*pointerActive;float amount=brush*min(.8,.22+speed*.11);vec3 violet=vec3(.42,.13,.96),cyan=vec3(.05,.77,1.),blue=vec3(.15,.34,1.);vec3 pigment=mix(violet,cyan,.5+.5*sin(time*.23+pointer.x*5.));pigment=mix(pigment,blue,smoothstep(.7,2.2,speed)*.45);ink.rgb=clamp(ink.rgb+pigment*amount,0.,1.);ink.a=clamp(ink.a+amount*.8,0.,.82);color=ink;}`

const display = `#version 300 es
precision highp float;in vec2 vUv;out vec4 color;uniform sampler2D dye;uniform float time;uniform float lightMode;
void main(){vec4 ink=texture(dye,vUv);float glow=pow(ink.a,.72);vec3 hue=mix(vec3(.52,.29,1.),vec3(.12,.78,1.),.5+.5*sin(time*.2+vUv.x*3.));vec3 rgb=mix(hue,vec3(.32,.48,1.),smoothstep(.25,.8,ink.r)*.42);float alpha=clamp(glow*.76,0.,.64);if(lightMode>.5){rgb=mix(rgb,vec3(.34,.21,.71),.2);alpha*=.3;}color=vec4(rgb,alpha);}`

export class FluidSimulationEngine {
  private gl: WebGL2RenderingContext
  private programs = new Map<string, Program>()
  private velocity!: Pair
  private pressure!: Pair
  private dye!: Pair
  private divergence!: Target
  private width=1
  private height=1
  private lightMode=false
  private buffer: WebGLBuffer
  private readonly canvas: HTMLCanvasElement

  constructor(canvas: HTMLCanvasElement, lightMode=false) {
    this.canvas=canvas
    const gl=canvas.getContext('webgl2',{alpha:true,antialias:false,depth:false,stencil:false,powerPreference:'low-power'})
    if(!gl)throw new Error('WebGL 2 is unavailable')
    this.gl=gl;this.lightMode=lightMode
    const extension=gl.getExtension('EXT_color_buffer_float')
    if(!extension)throw new Error('Float render targets are unavailable')
    this.buffer=gl.createBuffer()!
    gl.bindBuffer(gl.ARRAY_BUFFER,this.buffer)
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW)
    this.programs.set('velocity',this.makeProgram(advectVelocity))
    this.programs.set('vorticity',this.makeProgram(vorticity))
    this.programs.set('divergence',this.makeProgram(divergence))
    this.programs.set('pressure',this.makeProgram(pressureSolve))
    this.programs.set('project',this.makeProgram(project))
    this.programs.set('dye',this.makeProgram(advectDye))
    this.programs.set('display',this.makeProgram(display))
    this.velocity=this.makePair();this.pressure=this.makePair();this.dye=this.makePair()
    this.resize()
  }

  private makeProgram(fragment:string):Program {
    const gl=this.gl
    const compile=(kind:number,source:string)=>{const shader=gl.createShader(kind)!;gl.shaderSource(shader,source);gl.compileShader(shader);if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)){const msg=gl.getShaderInfoLog(shader);gl.deleteShader(shader);throw new Error(msg||'Shader compile failed')}return shader}
    const value=gl.createProgram()!;gl.attachShader(value,compile(gl.VERTEX_SHADER,vertex));gl.attachShader(value,compile(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(value)
    if(!gl.getProgramParameter(value,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(value)||'Shader link failed')
    const uniforms=new Map<string,WebGLUniformLocation|null>();const count=gl.getProgramParameter(value,gl.ACTIVE_UNIFORMS) as number
    for(let i=0;i<count;i++){const info=gl.getActiveUniform(value,i);if(info)uniforms.set(info.name.replace(/\[0\]$/,''),gl.getUniformLocation(value,info.name))}
    return {value,uniforms}
  }

  private makeTarget():Target {
    const gl=this.gl,texture=gl.createTexture()!,framebuffer=gl.createFramebuffer()!
    gl.bindTexture(gl.TEXTURE_2D,texture);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA16F,this.width,this.height,0,gl.RGBA,gl.HALF_FLOAT,null)
    gl.bindFramebuffer(gl.FRAMEBUFFER,framebuffer);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,texture,0)
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw new Error('Float framebuffer is incomplete')
    return {texture,framebuffer}
  }

  private makePair():Pair{return {read:this.makeTarget(),write:this.makeTarget()}}
  private swap(pair:Pair){[pair.read,pair.write]=[pair.write,pair.read]}
  private clear(target:Target){const gl=this.gl;gl.bindFramebuffer(gl.FRAMEBUFFER,target.framebuffer);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)}

  resize(){
    const gl=this.gl,scale=Math.min(devicePixelRatio||1,innerWidth<700?.48:(navigator.hardwareConcurrency||8)<6?.52:.66)
    this.width=Math.max(96,Math.floor(innerWidth*scale));this.height=Math.max(96,Math.floor(innerHeight*scale))
    this.canvas.width=this.width;this.canvas.height=this.height;gl.viewport(0,0,this.width,this.height)
    const old=[this.velocity?.read,this.velocity?.write,this.pressure?.read,this.pressure?.write,this.dye?.read,this.dye?.write,this.divergence].filter(Boolean) as Target[]
    old.forEach(target=>{gl.deleteTexture(target.texture);gl.deleteFramebuffer(target.framebuffer)})
    this.velocity=this.makePair();this.pressure=this.makePair();this.dye=this.makePair();this.divergence=this.makeTarget()
    ;[this.velocity.read,this.velocity.write,this.pressure.read,this.pressure.write,this.dye.read,this.dye.write,this.divergence].forEach(t=>this.clear(t))
  }

  setTheme(lightMode:boolean){this.lightMode=lightMode}

  private pass(name:string,target:Target|null,inputs:Array<[string,WebGLTexture]>,set:(p:Program)=>void){
    const gl=this.gl,p=this.programs.get(name)!;gl.bindFramebuffer(gl.FRAMEBUFFER,target?.framebuffer||null);gl.viewport(0,0,target?this.width:this.canvas.width,target?this.height:this.canvas.height);gl.useProgram(p.value)
    const pos=gl.getAttribLocation(p.value,'position');gl.bindBuffer(gl.ARRAY_BUFFER,this.buffer);gl.enableVertexAttribArray(pos);gl.vertexAttribPointer(pos,2,gl.FLOAT,false,0,0)
    inputs.forEach(([uniform,texture],index)=>{gl.activeTexture(gl.TEXTURE0+index);gl.bindTexture(gl.TEXTURE_2D,texture);gl.uniform1i(p.uniforms.get(uniform)!,index)})
    set(p);gl.drawArrays(gl.TRIANGLES,0,3)
  }

  render(dt:number,time:number,pointer:{x:number;y:number;vx:number;vy:number;active:boolean},click:[number,number],clickAge:number){
    const gl=this.gl,step=Math.min(.033,Math.max(.001,dt)),texel=[1/this.width,1/this.height] as [number,number]
    const common=(p:Program)=>{gl.uniform2f(p.uniforms.get('texel')!,...texel);gl.uniform1f(p.uniforms.get('dt')!,step)}
    this.pass('velocity',this.velocity.write,[['field',this.velocity.read.texture]],p=>{common(p);gl.uniform2f(p.uniforms.get('pointer')!,pointer.x,pointer.y);gl.uniform2f(p.uniforms.get('pointerVelocity')!,pointer.vx,pointer.vy);gl.uniform2f(p.uniforms.get('clickPoint')!,click[0],click[1]);gl.uniform1f(p.uniforms.get('pointerActive')!,pointer.active?1:0);gl.uniform1f(p.uniforms.get('clickAge')!,clickAge);gl.uniform1f(p.uniforms.get('time')!,time);gl.uniform1f(p.uniforms.get('aspect')!,this.width/this.height)})
    this.swap(this.velocity)
    this.pass('vorticity',this.velocity.write,[['field',this.velocity.read.texture]],p=>{common(p);gl.uniform1f(p.uniforms.get('strength')!,.18)})
    this.swap(this.velocity)
    this.pass('divergence',this.divergence,[['velocity',this.velocity.read.texture]],p=>gl.uniform2f(p.uniforms.get('texel')!,...texel))
    for(let i=0;i<10;i++){this.pass('pressure',this.pressure.write,[['pressure',this.pressure.read.texture],['divergenceField',this.divergence.texture]],p=>gl.uniform2f(p.uniforms.get('texel')!,...texel));this.swap(this.pressure)}
    this.pass('project',this.velocity.write,[['velocity',this.velocity.read.texture],['pressure',this.pressure.read.texture]],p=>common(p));this.swap(this.velocity)
    this.pass('dye',this.dye.write,[['dye',this.dye.read.texture],['velocity',this.velocity.read.texture]],p=>{common(p);gl.uniform2f(p.uniforms.get('pointer')!,pointer.x,pointer.y);gl.uniform2f(p.uniforms.get('previousPointer')!,pointer.x-pointer.vx*step,pointer.y-pointer.vy*step);gl.uniform2f(p.uniforms.get('pointerVelocity')!,pointer.vx,pointer.vy);gl.uniform1f(p.uniforms.get('pointerActive')!,pointer.active?1:0);gl.uniform1f(p.uniforms.get('time')!,time)})
    this.swap(this.dye)
    this.pass('display',null,[['dye',this.dye.read.texture]],p=>{gl.uniform1f(p.uniforms.get('time')!,time);gl.uniform1f(p.uniforms.get('lightMode')!,this.lightMode?1:0)})
  }

  dispose(){const gl=this.gl;this.programs.forEach(p=>gl.deleteProgram(p.value));this.programs.clear();[this.velocity?.read,this.velocity?.write,this.pressure?.read,this.pressure?.write,this.dye?.read,this.dye?.write,this.divergence].filter(Boolean).forEach(t=>{gl.deleteTexture(t!.texture);gl.deleteFramebuffer(t!.framebuffer)});gl.deleteBuffer(this.buffer)}
}
