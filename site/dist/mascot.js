// Shared model for the live canvas and the downloadable glTF asset. Y up, +Z forward.
const axeMascot = (() => {
  const {sin, cos, PI, abs, pow, max, min} = Math
  const parts = []
  const ink=0x122439, teal=0x135165, lapel=0x1b8190, cream=0xfff5d9
  const gold=0xffb526, red=0xf64a24, ruby=0xae241c, silver=0xc0d6e6, light=0x84fff1
  const power=(v,e)=>abs(v)<1e-8?0:Math.sign(v)*pow(abs(v),e)
  let joint='Body'
  // Sweep a rounded section from pole to pole. Shape functions work in unit coordinates.
  function form(name,color,center,size,e=1,angle=0,shape=null,segments=12){
    const positions=[],indices=[]
    const rows=segments/2
    for(let j=0;j<=rows;j++){
      const lat=PI*(j/rows-.5), r=power(cos(lat),e), v=power(sin(lat),e)
      for(let i=0;i<segments;i++){
        const a=2*PI*i/segments
        const unit=[r*power(cos(a),e),v,r*power(sin(a),e)]
        const [x,y,z]=(shape?shape(...unit):unit).map((n,k)=>n*size[k])
        positions.push(center[0]+x*cos(angle)-y*sin(angle),center[1]+x*sin(angle)+y*cos(angle),center[2]+z)
        if(j===rows)continue
        const p=j*segments+i,q=j*segments+(i+1)%segments
        if(j>0)indices.push(p,p+segments,q)
        if(j<rows-1)indices.push(q,p+segments,q+segments)
      }
    }
    const normals=new Float32Array(positions.length)
    for(let i=0;i<indices.length;i+=3){
      const a=indices[i]*3,b=indices[i+1]*3,c=indices[i+2]*3
      const diff=(p,k)=>positions[p+k]-positions[a+k]
      for(let k=0;k<3;k++){
        const u=(k+1)%3,v=(k+2)%3
        const n=diff(b,u)*diff(c,v)-diff(b,v)*diff(c,u)
        for(const p of [a,b,c])normals[p+k]+=n
      }
    }
    for(let j=0;j<normals.length;j+=3){
      const length=Math.hypot(normals[j],normals[j+1],normals[j+2])
      for(let k=0;k<3;k++)normals[j+k]/=length
    }
    parts.push({name,joint,color,positions:new Float32Array(positions),indices:new Uint16Array(indices),normals})
  }
  // Short double-breasted jacket, flared trousers and patent boots.
  for(const s of [-1,1]){
    form('Trouser',ink,[21*s,38,0],[17,23,17],.67,s*.13)
    form('Sole',0x0b192b,[25*s,6,7],[20,6,26],.5)
    form('Boot',0x25394e,[25*s,16,7],[20,14,26],.7)
    form('Boot tab',gold,[25*s,21,32],[9,2,2],.6)
  }
  form('Neck',ink,[0,125,0],[19,23,18],.6)
  form('Band',gold,[0,123,0],[20,4,19],.4)
  form('Jacket',teal,[0,78,0],[40,36,25],.5,0,(x,y,z)=>[x*(1-.07*y),y,z])
  form('Shirt',cream,[0,95,24],[19,19,3],.42,0,(x,y,z)=>[x*(.56+.47*y),y,z])
  for(const s of [-1,1]){
    form('Lapel',lapel,[s*17,90,25],[8,24,3],.32,-s*.56,(x,y,z)=>[x*(.64+.38*y),y,z])
    form('Collar',cream,[s*11,106,27],[9,11,4],.4,s*.64)
    form('Bow wing',gold,[s*10,98,33],[8,8,5],.55,0,(x,y,z)=>[x,y*(.83+.27*x*s),z])
    for(const y of [56,70])form('Brass button',gold,[s*11,y,25],[3.4,3.4,2])
  }
  form('Knot',0xff8421,[0,98,36],[6,6,5],.66)
  form('Sleeve',teal,[47,79,0],[14,25,15],.7,.42)
  form('Cuff',cream,[55,59,2],[14,5,15],.55,.38)
  form('Mitten',ink,[57,48,6],[15,14,16],.75)
  form('Thumb',lapel,[48,50,17],[6,8,6])
  form('Upper sleeve',teal,[-49,90,1],[25,15,15],.7,.4)
  joint='Wave'
  form('Sleeve',teal,[-70,96,12],[15,20,16],.65,.37)
  form('Cuff',cream,[-76,112,19],[15,6,15],.55,.37)
  form('Palm',ink,[-80,127,24],[16,16,13],.68,.3)
  for(let i=0;i<3;i++)form('Finger',ink,[-95+11*i,141+(i===1?5:1),25],[6,12,7],.8,.48-.24*i)
  form('Thumb',ink,[-63,129,30],[7,11,8],.9,-.63)
  form('Glove patch',lapel,[-81,126,36],[9,8,2])
  joint='Head'
  // An asymmetric fan and a short square poll give the character its axe silhouette.
  function fan(name,color,end,half,depth){
    form(name,color,[0,190,0],[1,1,1],.26,0,(x,y,z)=>{
      const u=(x+1)/2
      return [18+u*(end-18-20*y*y),y*(30+u*u*(half-30)+20*u*u*y*y)-11*u*u,z*depth*(1-.60*u)]
    },40)
  }
  fan('Silver rim',silver,137,96,30)
  fan('Dark trim',ink,114,84,43)
  fan('Enamel flare',red,106,77,54)
  form('Poll',ink,[-85,195,0],[24,40,39],.32,0,null,24)
  form('End cap',red,[-102,195,0],[12,43,39],.36,0,null,24)
  form('Shell',red,[-12,191,0],[80,58,51],.35,0,null,40)
  form('Crown',ink,[-15,249,0],[24,10,24],.42)
  form('Crown stripe',gold,[-15,258,0],[21,5,21],.4)
  form('Bezel',ruby,[-14,185,45],[66,43,10],.49,0,null,32)
  form('Visor',ink,[-14,186,51],[62,39,9],.5,0,null,32)
  for(const s of [-1,1]){
    form('Eye',light,[-14+s*29,190,60],[7.5,15,3],.8,-s*.16,null,20)
    form('Blush',0xff8876,[-14+s*43,174,58],[7,3,2])
    form('Rivet',gold,[-12+s*54,235,46],[4,4,3])
  }
  form('Smile',light,[-14,170,60],[11,2.6,2.5],.75,0,(x,y,z)=>[x,y+1.9*x*x,z],20)
  for(let i=0;i<2;i++)form('Flash',gold,[78+11*i,200,33-i*4],[3,13,2],.45,-.3)
  const pivots={Body:[0,0,0],Head:[0,151,0],Wave:[-65,83,6]}

  // Shade the small mesh into a depth buffer so it can sit between canvas layers.
  let layer, image, depth
  function draw(c,x,y,size,time,yaw,active,resolution){
    if(layer?.width!==resolution){
      layer=c.canvas.ownerDocument?c.canvas.ownerDocument.createElement('canvas'):new c.canvas.constructor(resolution,resolution)
      layer.width=layer.height=resolution
      image=layer.getContext('2d').createImageData(resolution,resolution)
      depth=new Float32Array(resolution*resolution)
    }
    depth.fill(-Infinity)
    const pixels=image.data
    pixels.fill(0)
    const scale=resolution/310
    for(const part of parts){
      const {positions:P,normals:N,indices:I,color,joint}=part
      const [px,py,pz]=pivots[joint]
      const head=joint==='Head'
      const spin=yaw+(head ? .14*sin(time*1.35)-.14 : -.08)
      const wave=.24*sin(time*(active?6:3))+.51
      const roll=head ? .056*sin(time*1.9)-.017 : joint==='Wave' ? wave : 0
      const ca=cos(spin),sa=sin(spin),cr=cos(roll),sr=sin(roll),ct=cos(.135),st=sin(.135)
      const blink=part.name==='Eye'?max(.08,min(1,abs(time%4.4-3.9)*9)):1
      const verts=part.frame??=new Float32Array(P.length*2)
      const rgb=[color>>16,(color>>8)&255,color&255]
      for(let i=0;i<P.length;i+=3){
        const dx=P[i]-px,dy=(blink===1?P[i+1]:190+(P[i+1]-190)*blink)-py
        const X=dx*cr-dy*sr+px,Y=dy*cr+dx*sr+py,Z=P[i+2]-pz
        const front=Z*ca-X*sa+pz
        const j=2*i
        verts[j]=resolution/2+(X*ca+Z*sa)*scale
        verts[j+1]=(287-Y*ct+front*st)*scale
        verts[j+2]=front*ct+Y*st
        const u=N[i]*cr-N[i+1]*sr,v=N[i+1]*cr+N[i]*sr
        const nx=u*ca+N[i+2]*sa,nz=N[i+2]*ca-u*sa
        const diffuse=max(0,-.46*nx+.73*v+.51*nz)
        const glint=max(0,-.31*nx+.42*v+.85*nz)
        const spec=glint>.75?glint**26:0
        const rim=max(0,.79*nx+.55*v-.25*nz)**5
        const shade=color===light?1.1:(.64+.46*diffuse+.09*v)*(joint==='Body'&&Y>86 ? .87 : 1)
        for(let k=0;k<3;k++)verts[j+3+k]=rgb[k]*shade+spec*(color===silver?134:64)+rim*84+4*k
      }
      for(let i=0;i<I.length;i+=3){
        const a=I[i]*6,b=I[i+1]*6,d=I[i+2]*6
        const x0=verts[a],y0=verts[a+1],bx=verts[b]-x0,by=verts[b+1]-y0,dx=verts[d]-x0,dy=verts[d+1]-y0
        const det=bx*dy-by*dx
        if(det>=0)continue
        const left=max(0,Math.ceil(x0+min(0,bx,dx))),right=min(resolution-1,x0+max(0,bx,dx))
        const bottom=min(resolution-1,y0+max(0,by,dy))
        for(let v=max(0,Math.ceil(y0+min(0,by,dy)));v<=bottom;v++){
          for(let u=left;u<=right;u++){
            const f=((u-x0)*dy-(v-y0)*dx)/det,g=((v-y0)*bx-(u-x0)*by)/det,h=1-f-g
            if(min(f,g,h)<-1e-6)continue
            const index=v*resolution+u,z=h*verts[a+2]+f*verts[b+2]+g*verts[d+2]
            if(z<=depth[index])continue
            depth[index]=z
            for(let k=0;k<3;k++)pixels[index*4+k]=h*verts[a+3+k]+f*verts[b+3+k]+g*verts[d+3+k]
            pixels[index*4+3]=255
          }
        }
      }
    }
    layer.getContext('2d').putImageData(image,0,0)
    c.drawImage(layer,x-size/2,y-287*size/310,size,size)
  }
  return {draw,parts,pivots}
})()
if(typeof module!=='undefined')module.exports=axeMascot
