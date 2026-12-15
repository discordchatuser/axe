const $ = id => document.getElementById(id)
const canvas = document.querySelector('canvas')
const motionPref = matchMedia('(prefers-reduced-motion: reduce)')
const small = matchMedia('(max-width: 700px)')
const stages = ['Brief','Plan','Build','Review','Finish']
const steps = [
  [0,'Agree on the outcome','Tell your agent “$axe:axe-new Build a greeting.” Explain what should happen for an empty name. Your agent shows you the scope for approval.'],
  [1,'Make the work checkable','After you agree on the scope, ask $axe:axe-plan for a plan. The agent proposes a greeting function, a test for Ada and a check for both inputs together.'],
  [2,'Build the smallest change','Send “$axe:axe-build 1”. The agent writes the greeting and checks that Ada gets “Hello, Ada!”. The passing check opens a review.'],
  [3,'Catch a missing case','A fresh reviewer tries an empty name and gets “Hello, !”. The task stays open. AXE saves the finding so another session can pick it up.'],
  [2,'Fix and recheck','The agent adds a fallback name and tests both cases. It asks for a new review of the repaired code.'],
  [3,'Review the repair','The reviewer confirms “Hello, Ada!” and “Hello, friend!”. Three unsuccessful review rounds would pause work for your decision.'],
  [4,'Verify the whole phase','The agent checks both greetings together and requests a separate integration review. After you approve, open a new chat and send $axe:axe-status to see what passed.']
]
let step=0, playing=false, moving=!motionPref.matches, timer
let pick, down
let yaw=0, target=0, elapsed=.9, last=0, frame, visible=true
function render(now){
  frame=0
  const dt=Math.min((now-last)/1000,.1)
  if(moving)elapsed+=dt
  last=now
  yaw+= (target-yaw)*(moving?.13:1)
  pick=drawWorld(canvas,elapsed,steps[step][0],yaw+(moving?.028*Math.sin(elapsed*.65):0),small.matches,step===3)
  if(visible && moving)frame=requestAnimationFrame(tick)
}
function tick(now){
  if(now-last<32)frame=requestAnimationFrame(tick)
  else render(now)
}
function redraw(){
  cancelAnimationFrame(frame)
  if(visible)frame=requestAnimationFrame(render)
}
function size(){
  const scale=Math.min(devicePixelRatio,2,2200/canvas.clientWidth)
  canvas.width=Math.round(canvas.clientWidth*scale)
  canvas.height=Math.round(canvas.clientHeight*scale)
  redraw()
}
new ResizeObserver(size).observe(canvas)
new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;redraw()}).observe(canvas)
canvas.onpointerdown=e=>{down=[e.offsetX,e.offsetY]}
canvas.onpointerup=e=>{
  if(!down || !pick || Math.hypot(e.offsetX-down[0],e.offsetY-down[1])>10)return
  const i=pick(e.offsetX/canvas.clientWidth,e.offsetY/canvas.clientHeight)
  if(i>=0)$('stops').children[i].click()
}
canvas.onpointermove=e=>{
  if(pick)canvas.style.cursor=pick(e.offsetX/canvas.clientWidth,e.offsetY/canvas.clientHeight)>=0?'pointer':'grab'
  if(e.pointerType==='touch'&&!e.buttons)return
  target=.29*(e.offsetX/canvas.clientWidth-.5)
  if(!moving)redraw()
}
canvas.onpointerleave=()=>{target=0;redraw()}
function syncMotion(){
  $('motion').textContent=moving?'Ⅱ':'▶'
  $('motion').title=moving?'Pause animation':'Resume animation'
  $('motion').setAttribute('aria-label',$('motion').title)
  redraw()
}
$('motion').onclick=()=>{moving=!moving;if(!moving)show(step);syncMotion()}
motionPref.onchange=()=>{moving=!motionPref.matches;show(step);syncMotion()}
stages.forEach((s,i)=>{
  const b=document.createElement('button')
  b.textContent=s
  b.style.setProperty('--chip',['#ffb242','#4bbefa','#60e1ae','#ab8bf9','#ff82a0'][i])
  b.onclick=()=>show([0,1,2,3,6][i])
  $('stops').append(b)
})
// Keep every caption in the grid so switching steps never changes row heights.
const captions=steps.map(([,title,body])=>{
  const heading=document.createElement('h2')
  const detail=document.createElement('p')
  heading.textContent=title
  detail.textContent=body
  $('captions').append(heading,detail)
  return [heading,detail]
})
function show(n,auto=false){
  clearTimeout(timer)
  step=(n+steps.length)%steps.length
  playing=auto && step<steps.length-1
  const [island]=steps[step]
  Array.from($('stops').children).forEach((b,i)=>b.setAttribute('aria-pressed',island===i))
  $('count').textContent='Step '+(step+1)+' of '+steps.length
  captions.forEach((pair,i)=>pair.forEach(el=>el.setAttribute('aria-hidden',i!==step)))
  $('tour').textContent=playing?'Pause walkthrough':step===6?'Replay walkthrough':step?'Continue walkthrough':'Play all steps'
  $('play').innerHTML='<span class="playicon"></span>'+(playing?'Pause walkthrough':'Play walkthrough')
  if(playing)timer=setTimeout(()=>show(step+1,true),6500)
  redraw()
}
$('play').onclick=()=>{
  show(playing?step:0,!playing)
  $('workflow').scrollIntoView({block:'center'})
}
$('prev').onclick=()=>show(step-1)
$('next').onclick=()=>show(step+1)
$('tour').onclick=()=>show(step===6?0:step,!playing)
show(0)
syncMotion()

const lessons=[
  ['Meet AXE','Open a new chat in your empty project and check that the plugin is ready.',
`$axe:axe Show me how to start a new project. Wait for my idea.`,
'AXE offers to start a project or make a quick fix. It waits for you to describe the work.'],
  ['Start a project','Give AXE a small goal and two examples of the expected result.',
`$axe:axe-new Build a Python greeting. greet("Ada") should return "Hello, Ada!" and greet("") should return "Hello, friend!". Ask before closing the phase.`,
'The agent shows you the scope, both expected greetings and the review settings. Ask for changes if anything is missing.'],
  ['Plan','If the scope looks right, approve it and ask for a plan in the same reply.',
`$axe:axe-plan I approve this scope. Plan one phase with a task for the greeting and an integration check for both examples.`,
'Expect one Easy task, since only the greeting function changes. Check Ada first, then both greetings together.'],
  ['Build and review','Start the first phase. If your agent gives you a review message, paste it into a fresh chat on the same provider and bring the reply back.',
`$axe:axe-build 1. Build and test the greeting. Have the reviewer check the empty name too. Fix any findings and show me the integration result.`,
'If the first version returns “Hello, !”, the agent fixes the fallback, reruns the checks and requests another review. A correct first version goes straight to integration.'],
  ['Approve','Check for both expected greetings and a separate integration review. Only approve once the agent asks and you agree with the result.',
`I approve phase 1.`,
'The agent confirms that the phase passed. The project keeps the decisions, checks and review history.'],
  ['Resume','Open a fresh chat in the same project. Ask where things stand without retelling the story.',
`$axe:axe-status What passed, and is anything still open?`,
'Look for a short recap of the verified change and its checks. Open .axe/TASKS.md to read the history. Asking for status leaves the project unchanged.']
]
const installs={
  codex:['codex plugin marketplace add discordchatuser/axe\ncodex plugin add axe@axe'],
  claude:['/plugin marketplace add discordchatuser/axe','/plugin install axe@axe'],
  gemini:['gemini extensions install https://github.com/discordchatuser/axe']
}
let agent='codex',lesson=0
function selectAgent(id){
  agent=id
  for(const name of Object.keys(installs))$(name).setAttribute('aria-pressed',name===id)
  $('setup').replaceChildren()
  installs[id].forEach((command,i)=>{
    const box=document.createElement('div')
    box.className='prompt'
    const bar=document.createElement('div')
    bar.className='bar'
    bar.textContent=id==='claude'?'Claude Code chat · Message '+(i+1)+' of 2':'Terminal'
    const button=document.createElement('button')
    button.textContent=id==='claude'?'Copy message':'Copy command'+(id==='codex'?'s':'')
    const code=document.createElement('code')
    code.textContent=command
    code.tabIndex=0
    button.onclick=()=>copyText(code,button)
    bar.append(button)
    box.append(bar,code)
    $('setup').append(box)
  })
  teach(lesson)
}
lessons.forEach(([name],i)=>{
  const row=document.createElement('li')
  const b=document.createElement('button')
  b.innerHTML='<span>0'+(i+1)+'</span>'+name
  b.onclick=()=>teach(i)
  row.append(b)
  $('lessons').append(row)
})
function teach(i){
  lesson=i
  const [name,body,prompt,expected]=lessons[i]
  document.querySelectorAll('li button').forEach((b,j)=>b.setAttribute('aria-current',j===i?'step':'false'))
  $('lesson-title').textContent=(i+1)+'. '+name
  $('instruction').textContent=body
  const start={codex:prompt,claude:prompt.replace(/^\$/, '/'),gemini:prompt.replace(/^\$axe:(axe[\w-]*) /,'Use the $1 skill. ')}
  $('prompt').textContent=start[agent]
  $('expected').textContent=expected
  $('copy').textContent='Copy prompt'
  $('back').disabled=!i
  $('forward').textContent=i===lessons.length-1?'Start again':'Next step'
}
async function copyText(source,button){
  const message=source.textContent
  try{
    await navigator.clipboard.writeText(message)
    if(message===source.textContent)button.textContent='Copied'
  }catch{
    if(message!==source.textContent)return
    getSelection().selectAllChildren(source)
    button.textContent='Selected · copy manually'
  }
}
$('copy').onclick=()=>copyText($('prompt'),$('copy'))
function navigate(delta){
  teach((lesson+delta)%lessons.length)
  $('lesson-title').scrollIntoView({block:'start'})
}
$('forward').onclick=()=>navigate(1)
$('back').onclick=()=>navigate(-1)
for(const id of Object.keys(installs))$(id).onclick=()=>selectAgent(id)
selectAgent('codex')
