// Orthographic camera. Coordinates use x right, y up, z toward the viewer.
function drawWorld(canvas, time, step, yaw, mobile, fail) {
  const c = canvas.getContext('2d')
  const W = mobile ? 890 : 1520, H = mobile ? 630 : 504
  const PI = Math.PI, sin = Math.sin, cos = Math.cos
  let seed = 20
  const random = () => (seed = seed*16807 % 2147483647)/2147483647
  c.setTransform(canvas.width/W,0,0,canvas.height/H,0,0)
  c.clearRect(0,0,W,H)
  c.lineCap = c.lineJoin = 'round'
  const tilt = .34 + .012*sin(time*.7)
  const rot = (x,z,a) => [x*cos(a)+z*sin(a),z*cos(a)-x*sin(a)]
  const project = ([x,y,z]) => {
    const [u,v] = rot(x,z,yaw)
    return [W/2+u, (mobile?375:337)-y*cos(tilt)+v*sin(tilt)]
  }
  function fill(paint){c.fillStyle=paint;c.fill()}
  function gradient(x,y,r,...colors){
    const g=c.createRadialGradient(x,y,0,x,y,r)
    colors.forEach((color,i)=>g.addColorStop(i/(colors.length-1),color))
    return g
  }
  function line(y,h,...colors){
    const g=c.createLinearGradient(0,y,0,y+h)
    colors.forEach((color,i)=>g.addColorStop(i/(colors.length-1),color))
    return g
  }
  function oval(x,y,a,b,paint,angle=0){
    c.beginPath(); c.ellipse(x,y,a,b,angle,0,PI*2);fill(paint)
  }
  function ball(p,r,colors,stretch=1){
    const [x,y]=project(p)
    c.save();c.translate(x,y);c.scale(1,stretch)
    oval(0,0,r,r,gradient(-.36*r,-.48*r,r*1.56,...colors))
    c.restore()
  }
  function stroke(points,width,color){
    c.beginPath()
    for(const p of points)c.lineTo(...project(p))
    c.lineWidth=width;c.strokeStyle=color;c.stroke()
  }
  // Project a local XY plane to draw rounded extruded panels.
  function panel(origin,w,h,d,r,a,side,front,detail){
    const [x,y,z]=origin
    const point=(u,v,t)=>{let [X,Z]=rot(u,t,a);return project([x+X,y-v,z+Z])}
    const [px,py]=point(0,0,0), [xu,yu]=point(1,0,0), [,yv]=point(0,1,0)
    c.save()
    c.transform(xu-px,yu-py,0,yv-py,px,py)
    const back=point(0,0,-d)
    const dx=(back[0]-px)/(xu-px),dy=(back[1]-py-dx*(yu-py))/(yv-py)
    const shade=line(-h/2+dy,h-dy,...side)
    for(let i=Math.ceil(Math.hypot(dx,dy));i>0;i--){
      const t=i/Math.ceil(Math.hypot(dx,dy))
      c.beginPath();c.roundRect(dx*t-w/2,dy*t-h/2,w,h,r);fill(shade)
    }
    c.beginPath();c.roundRect(-w/2,-h/2,w,h,r)
    fill(line(-h/2,h,...front))
    c.strokeStyle='#ffffff77';c.lineWidth=1.5;c.stroke()
    if(detail)detail()
    c.restore()
  }
  function rect(x,y,w,h,r,col){c.beginPath();c.roundRect(x,y,w,h,r);fill(col)}
  const leaf=['#ecfc84','#88cf4a','#379353','#247368']
  const pine=['#93efd1','#35bc96','#12777b','#145468']
  const white=['#fffef2','#f7faf6','#bfdae1','#89aabb']
  const orange=['#fff091','#ffb442','#fb6b24','#b53b26']
  const blue=['#d1fbff','#63d6ff','#2388dc','#304d9c']
  const pink=['#ffe9f6','#ff99bd','#ee5475','#b63668']
  const violet=['#fff2ff','#c1b2ff','#8661e1','#5136ac']
  const points=mobile?[[-322,0,-294],[-210,0,175],[0,0,-65],[210,0,175],[322,0,-294]]:
    [[-551,0,23],[-305,0,147],[0,0,-20],[305,0,147],[551,0,23]]
  const radius=mobile?[101,109,147,109,101]:[121,117,172,117,121]
  // Layered rolling hills and small drifting clouds.
  for(let i=0;i<4;i++){
    const x=(i%2?1:-1)*(W*.45-85*(i>>1))+15*sin(time*.25+i), y=68+i%2*18+(i>>1)*78
    c.save();c.translate(x+W/2,y);c.scale(i<2?1:.58,i<2?1:.58)
    for(const [u,v,r] of [[-55,8,25],[28,-5,34],[54,8,20],[-17,-10,42]])
      oval(u,v,r*1.24,r,gradient(u-8,v-r*.6,r*1.65,'#ffffff','#f6fdff','#ceeaf7'))
    c.restore()
  }
  for(let k=0;k<3;k++)for(let i=-1;i<=1;i+=2){
    let x=W/2+i*(W*.54-k*15-100*yaw)
    const y=H-54+k*43
    oval(x,y,W*.38,186+k*5,line(y-186,166,['#a9def0','#82d5ca','#5bb7a4'][k],'#e1f7ee'),i*-.22)
  }
  function tree(x,y,z,s,palette){
    stroke([[x,y,z],[x,y+96*s,z]],14*s,'#845036')
    stroke([[x-3*s,y,z],[x-3*s,y+96*s,z]],6*s,'#bc7744')
    const dx=4*sin(time*1.2+x)
    for(const [u,v,w,r] of [[3,117,0,41],[-24,87,0,31],[25,85,1,32],[0,87,16,37]]){
      ball([x+u*s+dx,y+v*s,z+w*s],s*r,palette,1.22)
    }
  }
  for(const side of [-1,1]){
    const x=side*W*.49
    tree(x,0,-180,1.25,pine);tree(x-side*68,0,-118,1.05,leaf)
    for(let i=0;i<11;i++)ball([x-side*random()*230,10,-90+random()*80],31+random()*40,i%3?pine:leaf)
  }
  function cable(a,b,lit){
    const pts=[]
    for(let i=0;i<=72;i++){
      let t=i/72
      pts.push([a[0]+t*(b[0]-a[0]),-16-40*sin(t*PI),a[2]+t*(b[2]-a[2])+65*sin(t*PI)])
    }
    for(const [offset,w,col] of [[5,21,'#305e7970'],[0,19,'#32678c'],[0,15,lit?'#13b68f':'#91b7c6'],[4,7,lit?'#b5ffbf':'#f5ffff']])
      stroke(pts.map(([x,y,z])=>[x,y+offset,z]),w,col)
    if(lit) ball(pts[Math.floor((time*.58%1)*72)],9,white)
  }
  for(let i=1;i<5;i++)cable(points[i-1],points[i],i<=step)
  const centers=[]
  function island(index){
    let [x,y,z]=points[index], r=radius[index]
    const [u,v]=project([x,y,z])
    const ry=r*sin(tilt)
    centers[index]=[u,v-r*.35,r]
    oval(u,v+82,r*1.07,ry*1.03,gradient(u,v+82,r*1.07,'#166c8366','#166c8300'))
    for(let j=62;j>=0;j-=2){
      const size=r*(1-.22*(j/62)**3)
      const col=j>49?'#75524a':j>28?'#a16c4c':'#528941'
      oval(u,v+j,size,ry,gradient(u-size*.35,v+j-ry*.8,size*1.36,j>28?'#efb879':'#b4ed4c',col))
    }
    for(let i=0;i<30;i++){
      const a=i*2*PI/30
      const [X,Z]=rot((r-10)*cos(a),(r-10)*sin(a),-yaw)
      ball([x+X,-6,z+Z],14+random()*6,leaf)
    }
    oval(u,v,r,ry,line(v-ry,2*ry,'#ceef7a','#92d446','#72bd44'))
    if(index===step){
      c.beginPath();c.ellipse(u,v,r+4,ry+3,0,0,2*PI)
      c.strokeStyle='#fffab0';c.lineWidth=4;c.shadowColor='#fff581';c.shadowBlur=16;c.stroke();c.shadowBlur=0
    }
    for(let i=0;i<16;i++){
      const a=random()*PI+PI
      ball([x+cos(a)*r*.8,6,z+sin(a)*r*.72],9+random()*16,i%3?leaf:pine)
    }
    if(!mobile||index===2)tree(x+(index<2?-1:1)*r*.71,1,z-42,index===2?.96:.62,index%2?leaf:pine)
    oval(u,v,r*.61,ry*.65,'#20473245')
    oval(u,v-3,r*.45,ry*.46,'#20473235')
    const lift=Math.sin(time*1.7+index)*4+(index===step?12:2)
    const a=-x*.0007+.055*sin(time+index)
    const t=index===2?1:(mobile?.82:1)
    function box(X,Y,Z,w,h,d,r,side,front,detail){
      const [dx,dz]=rot(X*t,Z*t,a)
      panel([x+dx,lift+Y*t,z+dz],w*t,h*t,d*t,r*t,a,side,front,()=>{
        c.scale(t,t);detail?.()
      })
    }
    if(index===0){
      box(0,85,19,118,146,24,15,orange,['#ffcc55','#ef882d'],()=>{
        rect(-49,-62,98,124,9,'#fffef3')
        rect(-23,-79,46,25,7,line(-78,25,'#d6edf1','#7598a6'))
        for(let i=0;i<4;i++){
          rect(-35,-33+i*23,11,11,3,i===3?'#d0dfe3':'#3cbf9d')
          rect(-14,-31+i*23,i===3?27:49,7,4,'#91a7b7')
        }
      })
    }else if(index===1){
      for(let i=0;i<3;i++){
        const col=[blue,violet,orange][i]
        box((i-1)*9,24+i*42,42-i*4,121,37,84,11,col,[col[1],col[2]],()=>{
          rect(-44,-3,44,7,4,'#ffffffb0');oval(44,0,5,5,'#fff8df')
        })
      }
    }else if(index===2){
      centers[index]=[u,v-111,145]
      for(const foot of [-1,1])oval(u+foot*26,v+4,29,11,'#19362d58')
      const size=mobile?308:330
      const resolution=Math.min(416,Math.max(220,Math.round(size*canvas.width/W*1.2)))
      axeMascot.draw(c,u,v+2-2*sin(time*2),size,time,yaw*1.6,index===step,resolution)
    }else if(index===3){
      const center=[x-12*t,lift+108*t,z]
      const end=[x+64*t,lift+18*t,z+14]
      stroke([center,end],30*t,'#4c4099');stroke([center,end],22*t,'#9270e2')
      const [X,Y]=project(center)
      for(let i=12;i>=0;i--)oval(X-i*.65,Y-i*.42,65*t,65*t,i===0?line(Y-65,130,'#e3caff','#9069eb'):'#6554bf')
      oval(X,Y,51*t,51*t,gradient(X-24,Y-30,89,'#eeffff','#a1e8ff','#63a9ed'))
      c.beginPath();c.arc(X,Y,40*t,PI*1.07,PI*1.4);c.lineWidth=7;c.strokeStyle='white';c.stroke()
      c.beginPath()
      if(fail){c.moveTo(X-14,Y-14);c.lineTo(X+14,Y+14);c.moveTo(X-14,Y+14);c.lineTo(X+14,Y-14)}
      else {c.moveTo(X-21,Y);c.lineTo(X-6,Y+15);c.lineTo(X+21,Y-14)}
      c.lineWidth=10;c.strokeStyle=fail?'#e05764':'#119e80';c.stroke()
    }else{
      const h=lift+15+sin(time*2.5)*6
      for(const side of [-1,1])ball([x+side*37*t,h+47*t,z],21*t,pink,1.78)
      ball([x,h+18*t,z],15*t,orange,1.21+.2*sin(time*11))
      ball([x,h+88*t,z],45*t,white,1.67)
      const [X,Y]=project([x,h+88*t,z])
      c.save();c.translate(X,Y);c.scale(t,t)
      c.beginPath();c.moveTo(-39,-36);c.quadraticCurveTo(-24,-75,0,-85);c.quadraticCurveTo(23,-75,39,-36);c.quadraticCurveTo(0,-18,-39,-36)
      fill(gradient(-18,-62,62,...pink))
      oval(0,6,24,24,gradient(-10,-12,45,...blue))
      oval(0,6,18,18,gradient(-8,-6,29,'#75e4f6','#2465a1','#182e61'))
      oval(-6,0,5,5,'#ddfdff');c.restore()
    }
    for(let j=0;j<17;j++){
      let angle=(j+.5)*PI/17
      let [X,Z]=rot(cos(angle)*r*.87,sin(angle)*r*.87,-yaw)
      if(j<4||j>12)ball([x+X,5,z+Z],random()*14+7,j%2?pine:leaf)
      if(j%3===0||j===8){
        const top=[x+X,12+random()*19,z+Z]
        stroke([[x+X,0,z+Z],top],3,'#408144')
        ball(top,6+random()*3,[white,orange,pink][j%5%3])
      }
    }
  }
  for(const i of [0,4,2,1,3])island(i)
  for(let j=0;j<32;j++){
    const x=random()*W,y=random()*H*.83,r=1.2+2*(1+sin(time*2+j))
    oval(x,y,r,r,gradient(x,y,r,'#fffedf','#fffdb700'))
  }
  return (x,y)=>centers.findIndex(([cx,cy,r])=>Math.hypot(x*W-cx,(y*H-cy)*.8)<r)
}
