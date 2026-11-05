'use strict';
const $ = id => document.getElementById(id);
let token = '', state = {mode:'keyboard', steer:0, live:false}, keys = {}, polling = false;
async function api(path, payload) {
  const opts = payload === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json','X-EasyWheel-Token':token}, body:JSON.stringify(payload)};
  const response = await fetch(path, {...opts, cache:'no-store'});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed');
  return data;
}
let toastTimer;
function toast(message) { $('toast').textContent=message; $('toast').classList.add('show'); clearTimeout(toastTimer); toastTimer=setTimeout(()=>$('toast').classList.remove('show'),4500); }
function keyboardSteer(){return (keys.ArrowRight || keys.d ? 1:0) - (keys.ArrowLeft || keys.a ? 1:0)}
let localSteer=0, settingsBusy=false, cameraReload=0;
function renderState(s){
  state=s;
  document.querySelectorAll('.mode').forEach(el=>el.classList.toggle('active',el.dataset.mode===s.mode));
  $('signal-name').textContent = s.mode.toUpperCase();
  $('signal-status').textContent = s.mode==='keyboard'?'READY':(s.live?'TRACKING':'WAITING');
  const amount=s.mode==='keyboard'?localSteer:s.steer;
  $('wheel-icon').style.transform=`rotate(${amount*95}deg)`;
  $('angle').textContent=(s.mode==='keyboard'?Math.round(localSteer*50):Math.round(s.angle))+'°';
  $('meter-cursor').style.left=(50+amount*49)+'%';
  $('meter-fill').style.left=(amount<0?50+amount*49:50)+'%';
  $('meter-fill').style.width=Math.abs(amount*49)+'%';
  $('input-info').innerHTML=s.mode==='keyboard'?'Use <b>← →</b> or <b>A / D</b> to steer the demo.':s.mode==='phone'?'Attach your phone upright to the wheel. Keep the phone page open and sensors active.':'Point the webcam at both colored markers. Keep them visible as you turn.';
  $('phone-panel').hidden=s.mode!=='phone'; $('camera-panel').hidden=s.mode!=='camera';
  $('calibrate').disabled=s.mode==='keyboard';
  $('camera-msg').textContent=s.camera_message;
  if(s.mode==='camera' && Date.now()-cameraReload>300){$('camera-frame').src='/api/frame?t='+Date.now();cameraReload=Date.now()}
  $('output-state').textContent=s.output?'GAME OUTPUT ACTIVE':'GAME OUTPUT OFF';
  $('output-message').textContent=s.output_message;
  $('output-dot').classList.toggle('on',s.output);
  $('output-toggle').innerHTML=s.output?'STOP GAME OUTPUT <span>■</span>':'ENABLE GAME OUTPUT <span>↗</span>';
  $('output-toggle').classList.toggle('stop',s.output);
  if (!settingsBusy && document.activeElement!==$('range')){$('range').value=s.degrees; $('range-value').textContent=s.degrees+'°';$('reverse').checked=s.reverse}
}
async function poll(){ if(polling)return; polling=true;try{renderState(await api('/api/state'))}catch(e){$('signal-status').textContent='OFFLINE';$('output-state').textContent='APP DISCONNECTED'}finally{polling=false} }
document.querySelectorAll('.mode').forEach(el=>el.addEventListener('click',async()=>{try{await api('/api/mode',{mode:el.dataset.mode}); await poll()}catch(e){toast(e.message)}}));
$('calibrate').onclick=async()=>{try{await api('/api/calibrate',{});toast('Centered. Turn your wheel to test.')}catch(e){toast(e.message)}};
async function settings(){settingsBusy=true; try{await api('/api/settings',{degrees:Number($('range').value), reverse:$('reverse').checked})}catch(e){toast(e.message)} finally{settingsBusy=false}}
$('range').oninput=()=>{$('range-value').textContent=$('range').value+'°'}; $('range').onchange=settings;$('reverse').onchange=settings;
$('output-toggle').onclick=async()=>{try{if(!state.output&&!confirm('Enable the virtual Xbox controller? It will send input to any game while enabled. Keep the phone/camera live. Press F8 to stop.'))return;await api('/api/output',{enabled:!state.output});await poll()}catch(e){toast(e.message)}};
window.addEventListener('keydown',e=>{const k=e.key.length===1?e.key.toLowerCase():e.key;if(['ArrowLeft','ArrowRight','a','d'].includes(k)&&!['INPUT','TEXTAREA'].includes(document.activeElement.tagName)){keys[k]=true;if(k.startsWith('Arrow'))e.preventDefault()}});
window.addEventListener('keyup',e=>{keys[e.key.length===1?e.key.toLowerCase():e.key]=false});window.addEventListener('blur',()=>{keys={}});

// Tiny top-down driving demo: the real input loop runs in Python, even with a game in focus.
const canvas=$('game'),ctx=canvas.getContext('2d');
let running=true, elapsed=0, score=0, carX=0, obstacles=[], spawn=0, hit=0, last=performance.now();
const rnd=(a,b)=>a+Math.random()*(b-a);
function roundRect(x,y,w,h,r,fill){ctx.fillStyle=fill;ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fill()}
function car(x,y,color,scale=1,player=false){ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);ctx.fillStyle='#101710';roundRect(-22,-37,44,74,10,color);roundRect(-17,-24,34,20,5,player?'#182725':'#26302a');roundRect(-17,8,34,16,4,player?'#182725':'#26302a');roundRect(-26,-25,5,17,2,'#080d0a');roundRect(21,-25,5,17,2,'#080d0a');roundRect(-26,10,5,17,2,'#080d0a');roundRect(21,10,5,17,2,'#080d0a');roundRect(-15,-36,9,4,1,'#f7fff0');roundRect(6,-36,9,4,1,'#f7fff0');roundRect(-15,33,9,4,1,'#ff5d48');roundRect(6,33,9,4,1,'#ff5d48');if(player){roundRect(-2,-8,4,13,2,'#92ac46')}ctx.restore()}
function draw(dt){const w=canvas.width,h=canvas.height; if(running)elapsed+=dt;ctx.fillStyle='#334632';ctx.fillRect(0,0,w,h);
  // Roadside bands and moving scenery
  ctx.fillStyle='#60764d';ctx.fillRect(w*.18,0,w*.64,h);ctx.fillStyle='#252c26';ctx.fillRect(w*.21,0,w*.58,h);
  ctx.fillStyle='#d5e6c2';ctx.fillRect(w*.21,0,5,h);ctx.fillRect(w*.79-5,0,5,h);
  ctx.fillStyle='#798577';for(let lane=1;lane<3;lane++){let x=w*.21+w*.58*lane/3;for(let y=-100+(elapsed*140)%100;y<h;y+=100)ctx.fillRect(x-2,y,4,48)}
  for(let y=-90+(elapsed*115)%110;y<h;y+=110){ctx.fillStyle='#b4d272';ctx.fillRect(w*.12,y,12,28);ctx.fillRect(w*.87,y+44,12,28);ctx.fillStyle='#6f8e59';ctx.fillRect(w*.055,y+40,22,9);ctx.fillRect(w*.925,y+15,20,9)}
  const steer=state.mode==='keyboard'?localSteer:(state.live?state.steer:0);
  if(running){score+=dt*11; carX=clamp(carX+steer*dt*250,-w*.25,w*.25);spawn-=dt;if(spawn<=0){spawn=rnd(.95,1.7);obstacles.push({x:([-1,0,1][Math.floor(Math.random()*3)])*w*.18,y:-75,speed:rnd(130,190),color:['#d4d2c4','#ee8568','#829bb2'][Math.floor(Math.random()*3)],hit:false})}for(const o of obstacles){o.y+=o.speed*dt;if(!o.hit&&Math.abs(o.y-(h-79))<48&&Math.abs(o.x-carX)<42){o.hit=true;hit=1;score=Math.max(0,score-30)}} obstacles=obstacles.filter(o=>o.y<h+90);hit=Math.max(0,hit-dt*1.5)}
  for(const o of obstacles)car(w/2+o.x,o.y,o.color,.84);car(w/2+carX,h-79,hit?'#ff875e':'#d9ff5a',1,true);
  if(hit){ctx.fillStyle=`rgba(255,74,40,${hit*.15})`;ctx.fillRect(0,0,w,h)}
  $('score').innerHTML=String(Math.floor(score)).padStart(4,'0')+' <i>M</i>'; $('game-message').textContent=hit?'CONTACT! KEEP GOING':running?'READY WHEN YOU ARE':'PAUSED';
}
function clamp(x,a,b){return Math.max(a,Math.min(b,x))}
function frame(now){const dt=Math.min(.05,(now-last)/1000);last=now;localSteer+=(keyboardSteer()-localSteer)*Math.min(1,dt*10);draw(dt);requestAnimationFrame(frame)}
$('pause').onclick=()=>{running=!running;$('pause').textContent=running?'Ⅱ   PAUSE':'▶   RESUME'};
$('reset').onclick=()=>{score=0;carX=0;obstacles=[];spawn=0;hit=0;running=true;$('pause').textContent='Ⅱ   PAUSE'};
(async()=>{try{token=(await api('/api/session')).token;await poll();setInterval(poll,100)}catch(e){toast('Start Easy Wheel from Start.bat to connect.')}requestAnimationFrame(frame)})();
