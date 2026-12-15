// Export the very same mesh and joint pivots used by the interactive guide.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const {parts,pivots} = require('./site/dist/mascot.js')
const nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], blocks=[]
let length=0
function store(data, type, bounds=false){
  assert(data.every(Number.isFinite))
  const arity={SCALAR:1,VEC3:3,VEC4:4}[type]
  const accessor={bufferView:bufferViews.length,componentType:data instanceof Uint16Array?5123:5126,
                  count:data.length/arity,type}
  if(bounds){
    const columns=Array.from({length:arity},(_,i)=>data.filter((v,k)=>k%arity===i))
    accessor.min=columns.map(c=>Math.min(...c))
    accessor.max=columns.map(c=>Math.max(...c))
  }
  bufferViews.push({buffer:0,byteOffset:length,byteLength:data.byteLength})
  blocks.push(Buffer.from(data.buffer,data.byteOffset,data.byteLength))
  length+=data.byteLength
  if(length%4){blocks.push(Buffer.alloc(4-length%4));length+=4-length%4}
  return accessors.push(accessor)-1
}

const palette=new Map()
function material(color){
  if(!palette.has(color)){
    const rgb=[16,8,0].map(shift=>(((color>>shift)&255)/255)**2.2)
    const metal=color===0xc0d6e6 || color===0xffb526
    const pbrMetallicRoughness={baseColorFactor:[...rgb,1],metallicFactor:metal?.55:0,roughnessFactor:metal?.27:.43}
    const mat={name:'#'+color.toString(16).padStart(6,'0'),pbrMetallicRoughness}
    if(color===0x84fff1)mat.emissiveFactor=rgb.map(c=>c*.68)
    palette.set(color,materials.push(mat)-1)
  }
  return palette.get(color)
}

const joints=Object.keys(pivots)
for(const name of joints){
  const pivot=pivots[name]
  const primitives=[]
  for(const p of parts.filter(p=>p.joint===name)){
    const pos=p.positions.map((v,i)=>(v-pivot[i%3])/270)
    assert(p.indices.every(i=>i<pos.length/3))
    for(let i=0;i<p.normals.length;i+=3){
      assert(Math.abs(Math.hypot(p.normals[i],p.normals[i+1],p.normals[i+2])-1)<1e-5,p.name)
    }
    const attributes={POSITION:store(pos,'VEC3',true),NORMAL:store(p.normals,'VEC3')}
    primitives.push({attributes,indices:store(p.indices,'SCALAR'),material:material(p.color)})
  }
  nodes.push({name,translation:pivot.map(v=>v/270),mesh:meshes.length})
  meshes.push({name,primitives})
}
nodes[0].children=[1,2]
const animation={name:'Hello',channels:[],samplers:[]}
const seconds=Float32Array.from({length:97},(_,i)=>i/24)
const input=store(seconds,'SCALAR',true)
for(const name of ['Head','Wave']){
  const rotations=Array.from(seconds,t=>{
    const a=t*Math.PI/2
    const z=name==='Wave'?.25+.12*Math.sin(4*a):-.01+.028*Math.sin(a*2)
    const y=name==='Head'?.07*Math.sin(a)-.07:0
    return [Math.sin(y)*Math.sin(z),Math.sin(y)*Math.cos(z),Math.cos(y)*Math.sin(z),Math.cos(y)*Math.cos(z)]
  })
  nodes[joints.indexOf(name)].rotation=rotations[0]
  animation.channels.push({sampler:animation.samplers.length,target:{node:joints.indexOf(name),path:'rotation'}})
  animation.samplers.push({input,output:store(new Float32Array(rotations.flat()),'VEC4')})
}
const gltf={asset:{version:'2.0',generator:'AXE'},scene:0,scenes:[{nodes:[0]}],nodes,meshes,
            materials,animations:[animation],buffers:[{byteLength:length}],bufferViews,accessors}
const json=Buffer.from(JSON.stringify(gltf))
const pad=Buffer.alloc((4-json.length%4)%4,32)
const header=Buffer.alloc(20), bin=Buffer.alloc(8)
header.write('glTF')
header.writeUInt32LE(2,4)
header.writeUInt32LE(28+json.length+pad.length+length,8)
header.writeUInt32LE(json.length+pad.length,12)
header.write('JSON',16)
bin.writeUInt32LE(length)
bin.write('BIN',4)
const file=Buffer.concat([header,json,pad,bin,...blocks])
assert.equal(file.length,header.readUInt32LE(8))
fs.writeFileSync(__dirname+'/AXE-mascot.glb',file)
