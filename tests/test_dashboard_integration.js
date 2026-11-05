// Actual dashboard JS and Python API with a simulated DOM; not a real browser.
'use strict';
const assert=require('assert'),fs=require('fs'),vm=require('vm');
const {spawn}=require('child_process');
const port=18766,base=`http://127.0.0.1:${port}`;
const py=process.env.PYTHON||(process.platform==='win32'?'py':'python3');
const child=spawn(py,['easywheel.py','--port',String(port),'--no-browser'],{stdio:['ignore','pipe','pipe']});
function delay(ms){return new Promise(r=>setTimeout(r,ms))}
async function ready(){for(let i=0;i<60;i++){try{if((await fetch(base+'/api/state')).ok)return}catch(_){}await delay(50)}throw Error('Server did not start')}
function makeDoc(){
  let nodes={},modes=[];
  const ctx=new Proxy({},{get:(o,k)=>o[k]||(()=>{})});
  function getElementById(id){if(!nodes[id]){const handlers={};nodes[id]={id,tagName:'DIV',dataset:{},style:{},textContent:'',innerHTML:'',value:'50',checked:false,hidden:false,disabled:false,width:960,height:480,classList:{add(){},remove(){},toggle(){}},addEventListener(name,fn){handlers[name]=fn},onclick:null,getContext(){return ctx},fire(name,event={}){return handlers[name]?.(event)}}}return nodes[id]}
  modes=['keyboard','phone','camera'].map(id=>{const n=getElementById('mode-'+id);n.dataset.mode=id;return n});
  const doc={nodes,modes,getElementById,querySelectorAll(){return modes},activeElement:{tagName:'BODY'}};return doc;
}
async function run(){
 await ready();const document=makeDoc(),winEvents={};let raf,now=1000;
 const context={document,window:{addEventListener(name,fn){winEvents[name]=fn}},console,performance:{now:()=>now},requestAnimationFrame(fn){raf=fn},setInterval(){},setTimeout(){return 1},clearTimeout(){},confirm:()=>true,fetch:(path,opts)=>fetch(base+path,opts),Math,Date};
 vm.createContext(context);vm.runInContext(fs.readFileSync('web/app.js','utf8'),context);
 await delay(120);assert.equal(document.nodes['signal-name'].textContent,'KEYBOARD');
 await document.modes[1].fire('click');await delay(100);assert.equal((await (await fetch(base+'/api/state')).json()).mode,'phone');
 const tok=(await (await fetch(base+'/api/session')).json()).token;
 const send=async(path,data)=>fetch(base+path,{method:'POST',headers:{'Content-Type':'application/json','X-EasyWheel-Token':tok},body:JSON.stringify(data)});
 await send('/api/phone',{angle:0,gas:0,brake:0});await send('/api/phone',{angle:30,gas:0,brake:0});await delay(80);
 await vm.runInContext('poll()',context);assert.equal(document.nodes['signal-status'].textContent,'TRACKING');assert.equal(document.nodes.angle.textContent,'30°');
 document.nodes.range.value='80';await document.nodes.range.onchange();assert.equal((await (await fetch(base+'/api/state')).json()).degrees,80);
 document.nodes.reverse.checked=true;await document.nodes.reverse.onchange();assert.equal((await (await fetch(base+'/api/state')).json()).reverse,true);
 await document.nodes.calibrate.onclick();assert.equal((await (await fetch(base+'/api/state')).json()).angle,0);
 document.nodes.pause.onclick();assert.equal(vm.runInContext('running',context),false);const elapsed=vm.runInContext('elapsed',context);now+=50;raf(now);assert.equal(vm.runInContext('elapsed',context),elapsed);assert.equal(document.nodes['game-message'].textContent,'PAUSED');
 document.nodes.reset.onclick();assert.equal(vm.runInContext('running',context),true);assert.equal(vm.runInContext('score',context),0);
 console.log('Dashboard integration passed: startup, mode, tracking display, settings, calibration, pause, and reset.');
}
run().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>child.kill());
