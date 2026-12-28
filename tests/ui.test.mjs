import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import os from 'node:os';
import {execFileSync} from 'node:child_process';
const page=fs.readFileSync(new URL('../RunStow.html',import.meta.url),'utf8');
const data=page.match(/<script id="example"[^>]*>([\s\S]*?)<\/script>/)[1];
const script=page.match(/<script>\s*([\s\S]+?)<\/script>/)[1];
function boot(engine) {
 const nodes={},downloads=[];
 class Tag {
  constructor(){this.style={};this.dataset={};this.children=[];this.value='';this.classList={toggle(){}}}
  setAttribute(k,v){this[k]=v}
  replaceChildren(...items){this.children=items;this.textContent=items.filter(x=>typeof x==='string').join('')}
  append(...items){this.children.push(...items)}
  showModal(){this.open=true}
  close(){this.open=false}
  click(){if(this.download)downloads.push({file:this.download,blob:this.href});this.onclick?.()}
  remove(){}
  scrollIntoView(){}
 }
 const getElementById=k=>(nodes[k]??=new Tag());
 const document={body:new Tag(),getElementById,createElement:()=>new Tag(),createElementNS:()=>new Tag(),documentElement:{}};
 getElementById('example').textContent=data;
 const window={addEventListener(){},scrollTo(){},webkit:engine&&{messageHandlers:{runstow:engine}}};
 const URL={createObjectURL:blob=>blob,revokeObjectURL(){}};
 const context=vm.createContext({document,window,Blob,URL,setTimeout:fn=>fn(),navigator:{language:'zh-CN'},console});
 vm.runInContext(script,context);
 return {n:nodes,downloads,run:code=>vm.runInContext(code,context)}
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
 assert.ok(n.modal.children.some(child=>child.textContent?.includes('runstow.py" demo')));
 assert.ok(n.modal.children.some(child=>child.href?.endsWith('/runstow.py')));
 assert.ok(n.modal.children.some(child=>child.textContent?.includes('run-42-inventory.json')));
 n.sheet.close();
 n.lang.click();
 assert.equal(run('en'),true);
 n.pack.click();
 const actions=n.modal.children.at(-1).children;
 assert.deepEqual(actions.map(b=>b.textContent),['Close','How to scan','Open inventory']);
 actions[1].click();
 assert.equal(n.modal.children[0].textContent,'Use my project');
 const native=boot({postMessage:async()=>JSON.parse(data)});
 assert.equal(native.n.repo.hidden,true)
});

test('downloaded script → inventory → viewer export → verified restore',async t=>{
 const home=fs.mkdtempSync(path.join(os.tmpdir(),'runstow-onboarding-'));
 t.after(()=>fs.rmSync(home,{recursive:true,force:true}));
 const root=path.join(home,'my project'),folder=path.join(home,'Downloads');
 const cli=path.join(folder,'runstow.py');
 const options={cwd:root,encoding:'utf8',env:{...process.env,HOME:home,GIT_CONFIG_NOSYSTEM:'1',GIT_CONFIG_GLOBAL:'/dev/null'}};
 const call=(...args)=>execFileSync('python3',['-IB',cli,...args],options);
 fs.mkdirSync(folder);
 fs.copyFileSync(new URL('../runstow.py',import.meta.url),cli);
 fs.mkdirSync(path.join(root,'runs'),{recursive:true});
 execFileSync('git',['init','-q','--template='],options);
 fs.writeFileSync(path.join(root,'.gitignore'),'runs/\n');
 execFileSync('git',['add','.gitignore'],options);
 const files=['runs/best.ckpt','runs/metrics.json','runs/本地 状态'];
 for(const f of files)fs.writeFileSync(path.join(root,f),'sample '+f);
 const inventory=path.join(home,'run-42-inventory.json');
 call('scan','.','--out',inventory);
 const raw=fs.readFileSync(inventory,'utf8');
 const {n,downloads}=boot();
 n.import.onchange({target:{files:[{size:Buffer.byteLength(raw),text:async()=>raw}]}});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(n.badge.hidden,true);
 assert.match(n.selected.textContent,/2/);
 n.select.checked=true;
 n.select.onchange({target:n.select});
 n.pack.click();
 n.modal.children.at(-1).children.at(-1).click();
 assert.equal(downloads.length,1);
 assert.equal(downloads[0].file,'runstow-plan.json');
 const plan=path.join(folder,downloads[0].file);
 fs.writeFileSync(plan,await downloads[0].blob.text());
 const help=n.modal.children.map(c=>c.textContent).join('\n');
 assert.ok(help.includes('--plan "$HOME/Downloads/runstow-plan.json"'));
 assert.ok(help.includes('verify "$HOME/run-42-visual"'));
 assert.ok(help.includes('check . --against "$HOME/run-42-visual"'));
 assert.ok(help.includes('restore "$HOME/run-42-visual"'));
 const snapshot=path.join(home,'run-42-visual'),restored=path.join(home,'recovered-42');
 call('pack','.',snapshot,'--plan',plan);
 assert.equal(JSON.parse(call('verify',snapshot)).files.length,files.length);
 assert.deepEqual(JSON.parse(call('check','.','--against',snapshot)).pending,[]);
 call('restore',snapshot,restored);
 for(const f of files)assert.deepEqual(fs.readFileSync(path.join(restored,f)),fs.readFileSync(path.join(root,f)));
});
