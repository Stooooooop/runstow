import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const page=fs.readFileSync(new URL('../RunStow.html',import.meta.url),'utf8');
const data=page.match(/<script id="example"[^>]*>([\s\S]*?)<\/script>/)[1];
const script=page.match(/<script>\s*([\s\S]+?)<\/script>/)[1];
function boot(engine) {
 const nodes={};
 class Tag {
  constructor(){this.style={};this.dataset={};this.children=[];this.value='';this.classList={toggle(){}}}
  setAttribute(k,v){this[k]=v}
  replaceChildren(...items){this.children=items;this.textContent=items.filter(x=>typeof x==='string').join('')}
  append(...items){this.children.push(...items)}
  showModal(){this.open=true}
  close(){this.open=false}
  click(){this.onclick?.()}
  scrollIntoView(){}
 }
 const getElementById=k=>(nodes[k]??=new Tag());
 const document={getElementById,createElement:()=>new Tag(),createElementNS:()=>new Tag(),documentElement:{}};
 getElementById('example').textContent=data;
 const window={addEventListener(){},scrollTo(){},webkit:engine&&{messageHandlers:{runstow:engine}}};
 const context=vm.createContext({document,window,navigator:{language:'zh-CN'},console});
 vm.runInContext(script,context);
 return {n:nodes,run:code=>vm.runInContext(code,context)}
}
test('offline demo, filters, clear and reset',()=>{
 const {n,run}=boot();
 assert.equal(run('plan().files.length'),6);
 assert.equal(n.files.children.length,9);
 n.tabs.children.at(-1).click();
 assert.equal(n.files.children.length,2);
 assert.equal(n.select.disabled,true);
 assert.equal(run('plan().files.length'),6);
 n.clear.click();assert.equal(n.pack.disabled,true);
 n.defaults.click();assert.equal(n.pack.disabled,false);
 n.lang.click();assert.match(n.selected.textContent,/6 selected/);
 n.pack.click();assert.equal(n.sheet.open,true)
});
test('search selects just visible rows, other pages keep their state',()=>{
 const {n,run}=boot();
 n.query.value='traces';n.query.oninput();assert.equal(n.files.children.length,1);
 n.select.checked=true;n.select.onchange({target:n.select});assert.equal(run('plan().files.length'),7);
 n.query.value='ckpt';n.query.oninput();n.select.checked=false;n.select.onchange({target:n.select});
 assert.equal(run('plan().files.some(f=>f.path.endsWith(".ckpt"))'),false);
 assert.equal(run('plan().files.some(f=>f.path.endsWith(".bin"))'),true);
});
test('invalid inventory rejected before replacing good state',()=>{
 const {run}=boot();
 assert.throws(()=>run('show({...sample,rows:[sample.rows[0],sample.rows[0]]},false)'));
 assert.equal(run('selected.size'),6);
 assert.throws(()=>run('show({...sample,trees:[null]},false)'));
 assert.equal(run('selected.size'),6);
});
test('bridge rechecks caches and plan preserves review scope',async()=>{
 const results=[];
 const engine={postMessage:async msg=>{
  results.push(msg);
  const x=JSON.parse(data);
  if(msg.includeCache){x.includeCache=true;x.counts.cache.n=0;x.rows.push({...x.rows[0],kind:'other',path:'build/probe.bin',reason:'cache'})}
  return x
 }};
 const {n,run}=boot(engine);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(results[0].action,'demo');
 n.cache.click();await new Promise(resolve=>setImmediate(resolve));
 assert.equal(results[1].includeCache,true);assert.equal(run('plan().includeCache'),true);
 assert.equal(run('selected.size'),6);assert.equal(n.files.children.length,1);assert.equal(run('visible[0].reason'),'cache');n.tabs.children[0].click();assert.equal(n.files.children.length,10)
});
test('offline page contains no fetches or dynamic HTML insertion',()=>{
 assert.doesNotMatch(script,/\.innerHTML|insertAdjacentHTML|\bfetch\s*\(|XMLHttpRequest|\.eval\(/);
 assert.match(page,/default-src 'none'/);
 assert.doesNotMatch(page,/\/Users\/|\/private\/var\/|\/tmp\/runstow-/)
});
test('web help shows local CLI steps and no install UI in native mode',()=>{
 const {n,run}=boot();
 assert.equal(n.repo.hidden,false);
 n.help.click();
 assert.equal(n.sheet.open,true);
 assert.equal(n.modal.children.some(child=>child.textContent?.includes('runstow.py demo')),true);
 n.lang.click();
 assert.equal(run('en'),true);
 const native=boot({postMessage:async()=>JSON.parse(data)});
 assert.equal(native.n.repo.hidden,true)
});
