// Exercise the actual phone-page JavaScript against a real local Python server.
// Sensor/browser APIs are simulated; this is not a real phone or browser test.
'use strict';
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const {spawn} = require('child_process');
const port = 18765;
const base = `http://127.0.0.1:${port}`;
const python = process.env.PYTHON || (process.platform === 'win32' ? 'py' : 'python3');
const child = spawn(python,['easywheel.py','--port',String(port),'--no-browser'],{stdio:['ignore','pipe','pipe']});
let stderr='';child.stderr.on('data',b=>stderr+=b);
function delay(n){return new Promise(r=>setTimeout(r,n))}
async function ready(){for(let i=0;i<60;i++){try{let r=await fetch(base+'/api/state');if(r.ok)return}catch(_){}await delay(50)}throw new Error('Server did not start: '+stderr)}
function createDom(){
  const nodes={};
  function getElementById(id){
    if(!nodes[id]){
      const handlers={};
      nodes[id]={id,style:{},textContent:'',classList:{toggle(){},remove(){},add(){}},addEventListener(k,fn){handlers[k]=fn},setPointerCapture(){},fire(k,event={preventDefault(){},pointerId:1}){if(handlers[k])handlers[k](event)}};
    }
    return nodes[id];
  }
  return {nodes,getElementById,querySelectorAll(){return [getElementById('gas'),getElementById('brake')]},addEventListener(){},hidden:false};
}
async function run(){
  await ready();
  const session=await (await fetch(base+'/api/session')).json();
  const post=async(path,data)=>fetch(base+path,{method:'POST',headers:{'Content-Type':'application/json','X-EasyWheel-Token':session.token},body:JSON.stringify(data)});
  assert((await post('/api/mode',{mode:'phone'})).ok);
  let now=1000, timer, phonePosts=0;const events={};const document=createDom();
  const motion=function(){};
  const window={isSecureContext:true,DeviceMotionEvent:motion,addEventListener(name,fn){events[name]=fn}};
  const context={window,document,navigator:{},DeviceMotionEvent:motion,performance:{now:()=>now},setInterval(fn){timer=fn},fetch:(path,opts)=>{if(path==='/api/phone')phonePosts++;return fetch(base+path,opts)},console,Math,Number};
  vm.createContext(context);vm.runInContext(fs.readFileSync('web/phone.js','utf8'),context);
  await document.getElementById('start').onclick();
  assert.match(document.getElementById('start').textContent,/STARTED/);
  events.devicemotion({accelerationIncludingGravity:{x:0,y:9.81}});now+=60;await timer();
  let s=await (await fetch(base+'/api/state')).json();assert.equal(s.live,true);assert.equal(s.angle,0);
  events.devicemotion({accelerationIncludingGravity:{x:4.905,y:9.81*Math.sqrt(3)/2}});now+=60;await timer();
  await delay(80);s=await (await fetch(base+'/api/state')).json();assert(Math.abs(s.angle-30)<.2,JSON.stringify(s));assert(s.steer>0);
  document.getElementById('gas').fire('pointerdown');now+=60;await timer();s=await (await fetch(base+'/api/state')).json();assert.equal(s.gas,1);
  document.getElementById('gas').fire('pointerup');document.getElementById('brake').fire('pointerdown');now+=60;await timer();s=await (await fetch(base+'/api/state')).json();assert.equal(s.gas,0);assert.equal(s.brake,1);
  document.getElementById('brake').fire('pointercancel');now+=60;await timer();s=await (await fetch(base+'/api/state')).json();assert.equal(s.brake,0);
  const sentAtStop=phonePosts;for(let i=0;i<3;i++){now+=10;await timer()}assert.equal(phonePosts,sentAtStop,'Stale sensor values must not refresh the server');
  now+=700;await timer();assert.match(document.getElementById('message').textContent,/signal stopped/i);
  await delay(1250);s=await (await fetch(base+'/api/state')).json();assert.equal(s.live,false);assert.equal(s.steer,0);
  console.log('Phone integration passed: mode, 0°/30° motion, gas, brake, release, and sensor timeout.');
}
run().catch(err=>{console.error(err);process.exitCode=1}).finally(()=>{child.kill();});
