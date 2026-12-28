'use strict';
const $=id=>document.getElementById(id);
const bridge=window.webkit?.messageHandlers?.runstow;
const sample=JSON.parse($('example').textContent);
let en=!navigator.language.toLowerCase().startsWith('zh');
if (window.location?.search === '?lang=en') en=true;
if (window.location?.search === '?lang=zh') en=false;
const t=(zh,english)=>en?english:zh;
const categories=['weight','data','result','draft','other','cache','manual'];
const recommended=r=>categories.slice(0,4).includes(r.kind);
const allowed=r=>!['manual','cache'].includes(r.kind);
const typeNames=()=>[t('模型权重','Model'),t('数据','Data'),t('评测与输出','Output'),t('草稿与代码','Draft'),t('其他文件','Other'),t('可能是缓存','Cache'),t('人工检查','Review')];
function reason(name){
 const labels={link:['符号链接','Symlink'],mount:['其他卷','Other volume'],sensitive:['可能含凭据','Sensitive name'],writing:['写入中','Partial file'],database:['数据库需单独导出','Export database'],special:['特殊文件','Special file'],nested:['子仓库','Nested repo'],name:['特殊路径','Unusual path'],deep:['目录过深','Too deep'],conflict:['合并冲突','Conflict'],missing:['未保存','Uncovered'],changed:['有变化','Changed']};
 return t(...(labels[name]||['人工检查','Review']));
}
const icons={
 branch:'M6 3v12M18 9c0 6-4 6-8 6M6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6 M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6',
 weight:'m12 2 9 5v10l-9 5-9-5V7l9-5zM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5',
 data:'M4 6c0-5 16-5 16 0s-16 5-16 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0',
 result:'M4 19V5M4 19h17m-14-6 4-4 4 3 5-7',
 draft:'M14 3H5v18h14V8l-5-5zM14 3v5h5M9 12h6m-6 4h5',
 other:'M3 6h7l2 3h9v11H3z',
 manual:'M12 9v4m0 4h.01M12 3 2 21h20L12 3z',
 search:'M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0zm-2 5 6 6',
 open:'M3 18V5h7l2 3h8v3M3 19l3-8h16l-3 8z',
 refresh:'M20 11a8 8 0 1 0-2 6m2-12v6h-6',
 verify:'M12 2 4 5v6c0 5 4 9 8 11 4-2 8-6 8-11V5zM8 11l3 3 5-5',
 check:'m5 12 4 4L19 6',
 next:'M4 12h16m-6-6 6 6-6 6',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3',
 down:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4'
};
function icon(k,size=16){
 const s=document.createElementNS('http://www.w3.org/2000/svg','svg');
 for(const [key,v] of Object.entries({width:size,height:size,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':1.75,'stroke-linecap':'round','stroke-linejoin':'round','aria-hidden':true}))s.setAttribute(key,String(v));
 const path=document.createElementNS(s.namespaceURI,'path');path.setAttribute('d',icons[k]);s.append(path);return s;
}
function el(name,text,cls){
 const tag=document.createElement(name);if(cls)tag.className=cls;if(text!=null)tag.textContent=text;return tag;
}
function label(id,text,k){$(id).replaceChildren(...(k?[icon(k),text]:[text]))}
function button(title,fn,css='plain'){
 const b=el('button',title,css);b.onclick=fn;return b;
}
function opt(value,title){const o=el('option',title);o.value=value;return o}
function fmt(n){return n.toLocaleString(en?'en-US':'zh-CN')}
function bytes(n){
 const units=['B','KiB','MiB','GiB','TiB','PiB'];let i=0;
 while(n>=1024&&i<units.length-1){n/=1024;i++}
 return (i>0&&n<100?+n.toFixed(n<10?2:1):Math.round(n))+' '+units[i]
}
let report,selected,example=true,tab='all',page=0,visible=[],only=[],perPage=24,order='kind',busy=false;
function notify(text=''){$('notice').textContent=text;$('notice').hidden=!text;if(text)window.scrollTo(0,0)}
function validate(x){
 if(!x||!Array.isArray(x.trees)||!x.trees.every(v=>v&&typeof v.path==='string'&&typeof v.branch==='string')||x.format!=='runstow-scan-1'||!Array.isArray(x.rows)||x.rows.length>80000||!x.counts||!x.trees?.every||!['tag','inventory','name','root','branch','head'].every(k=>typeof x[k]==='string'))return false;
 const seen=new Set();
 for(const r of x.rows){
  if(!r||typeof r.reason!=='string'||!categories.includes(r.kind)||r.kind==='cache'||typeof r.path!=='string'||!r.path||!Number.isSafeInteger(r.size)||r.size<0||seen.has(r.path)||!['ignored','untracked','skip'].includes(r.source)||typeof r.token!=='string')return false;
  if(allowed(r)&&!/^[a-f0-9]{64}$/.test(r.token))return false;
  seen.add(r.path)
 }
 return categories.every(k=>Number.isSafeInteger(x.counts[k]?.n)&&x.counts[k].n>=0&&Number.isSafeInteger(x.counts[k]?.size)&&x.counts[k].size>=0);
}
function show(x,isExample){
 if(!validate(x))throw Error(t('需要 RunStow scan 生成的 JSON 清单。','Choose a JSON inventory created by RunStow scan.'));
 report=x;example=isExample;selected=new Set(x.rows.filter(recommended).map(r=>r.path));
 tab='all';page=0;order='kind';$('query').value='';notify();render()
}
function render(){
 $('repo').hidden=!!bridge;
 document.documentElement.lang=en?'en':'zh-CN';
 label('mode',bridge?t('本地工作树备份','Local snapshots'):t('离线清单查看器','Offline viewer'));
 label('open',bridge?t('打开工作树','Open worktree'):t('导入清单','Open inventory'),'open');
 label('lang',en?'中文':'EN');label('help',bridge?t('使用说明','Help'):t('用自己的项目','Use my project'));
 label('verify',t('核验与恢复','Verify & restore'),'verify');$('verify').hidden=!bridge;
 label('demo',t('示例','Example'));
 label('name',report.name);$('name').title=report.root;
 label('branch',report.branch+(report.head?'  ·  '+report.head.slice(0,7):''),'branch');
 $('branch').title=report.root;
 label('badge',t('示例工作树','Example'));$('badge').hidden=!example;
 $('treeOps').hidden=!bridge;
 $('trees').hidden=report.trees.length<2;
 $('trees').replaceChildren(...report.trees.map((v,i)=>{
  const o=opt(i,(v.locked?'▣ ':'')+v.path.split('/').pop()+' · '+v.branch);
  o.selected=v.current;o.title=v.path;return o
 }));
 $('trees').setAttribute('aria-label',t('切换工作树','Change worktree'));
 label('cache',report.includeCache?t('收起缓存','Hide caches'):t('检查缓存','Inspect cache'));
 $('cache').hidden=!report.includeCache&&!report.counts.cache.n;
 label('refresh',t('重新扫描','Refresh'),'refresh');
 const c=report.counts;const count=report.rows.filter(recommended).length;
 const ignored=report.rows.filter(r=>r.source==='ignored').length;
 const untracked=report.rows.filter(r=>r.source==='untracked').length;
 $('counter').replaceChildren(el('b',fmt(count)),t('项成果建议备份',count===1?'file suggested for backup':'files suggested for backup'));
 label('caption',t('文件类型只作初筛。移除工作树前，请确认本地成果已有副本。','Before removing this worktree, check the suggestions and keep a copy.'));
 const sets=[[count,'#bcf4a7',t('建议备份','Suggested')],[c.other.n,'#98c9ef',t('其他','Other')],[c.manual.n,'#ffd38a',t('人工检查','Review')]];
 $('bar').replaceChildren();$('legend').replaceChildren();
 for(const [n,color,name] of sets){
  if(n){const b=el('div');b.style.background=color;b.style.flex=String(n);$('bar').append(b)}
  const l=el('span',null,'leg'),i=el('i');i.style.background=color;l.append(i,name+' '+fmt(n));$('legend').append(l)
 }
 $('summary').replaceChildren();
 const cacheDetails=report.rows.filter(r=>r.reason==='cache');
 const metrics=[
 [t('Git 已忽略','Git ignored'),fmt(ignored),t('清单内文件','listed files')],
 [t('需人工检查','Manual review'),fmt(c.manual.n),t('不自动复制','excluded paths')],
 report.includeCache?[t('缓存明细','Cache details'),fmt(cacheDetails.length),t('已列入其他','listed in Other')]:[t('疑似缓存','Likely cache'),bytes(c.cache.size),t(fmt(c.cache.n)+' 项已跳过',fmt(c.cache.n)+' skipped')]];
 for(const [i,m] of metrics.entries()){
  const col=el('div',null,'metric'+(i===1&&c.manual.n?' alert':''));
  col.append(el('small',m[0]),el('strong',m[1]),el('span',m[2]));$('summary').append(col)
 }
 $('sort').replaceChildren(opt('kind',t('按类型','By type')),opt('size',t('按大小','By size')),opt('path',t('按路径','By path')));$('sort').value=order;
 $('sort').setAttribute('aria-label',t('排序','Sort'));
 $('query').placeholder=t('搜索文件或路径','Filter paths');$('magnify').replaceChildren(icon('search'));
 $('query').setAttribute('aria-label',$('query').placeholder);
 label('filehead',t('文件与位置','File and location'));label('kindhead',t('内容','Category'));
 label('githead',t('Git 状态','Git status'));label('sizehead',t('大小','Size'));
 label('defaults',t('按建议选择','Reset selection'));label('clear',t('清空选择','Clear'));
 $('select').setAttribute('aria-label',t('选择本页可备份项','Select eligible files on this page'));
 $('checkmark').replaceChildren(icon('check',20));
 label('safety',report.includeCache?t('已展开疑似缓存，默认不勾选。已跟踪的改动和提交请另行保存。','Likely caches are listed and unchecked by default. Save tracked work separately.'):t('只检查 Git 索引外的本地文件。缓存仅计数，已跟踪的改动和提交请另行保存。','Only files outside the Git index. Caches are counted separately. Save tracked changes and commits separately.'),'lock');
 $('pack').replaceChildren(bridge?t('备份并核验','Back up & verify'):t('预览备份计划','Review plan'),icon('next',17));
 $('tabs').replaceChildren();
 const tabs=[['all',t('全部','All'),report.rows.length],['pick',t('建议备份','Suggested'),count],['ignored',t('已忽略','Ignored'),ignored],
 ['untracked',t('未跟踪','Untracked'),untracked],['manual',t('人工检查','Review'),c.manual.n]];
 if(report.includeCache)tabs.push(['cache',t('疑似缓存','Cache'),cacheDetails.length]);
 for(const [id,text,n] of tabs){
  const b=button(text,()=>{tab=id;page=0;list()});b.dataset.key=id;b.append(el('span',fmt(n)));$('tabs').append(b)
 }
 list();
}
function list(){
 const q=$('query').value.trim().toLowerCase();
 for(const b of $('tabs').children){b.classList.toggle('active',b.dataset.key===tab);b.setAttribute('aria-pressed',String(b.dataset.key===tab))}
 visible=report.rows.filter(r=>(tab==='all'||tab==='pick'&&recommended(r)||tab===r.kind||tab===r.source||tab==='cache'&&r.reason==='cache')&&(!q||r.path.toLowerCase().includes(q)));
 if(order==='size')visible.sort((a,b)=>b.size-a.size);
 if(order==='path')visible.sort((a,b)=>a.path.localeCompare(b.path));
 const pages=Math.max(1,Math.ceil(visible.length/perPage));page=Math.max(0,Math.min(page,pages-1));
 $('prev').disabled=page===0;$('next').disabled=page>=pages-1;
 label('pages',fmt(page+1)+' / '+fmt(pages));
 const slice=visible.slice(page*perPage,(page+1)*perPage);
 only=slice.filter(allowed);
 $('files').replaceChildren();
 for(const row of slice){
  const tr=el('tr'),cell=el('td',null,'tick');
  if(allowed(row)){
   const cb=el('input');cb.type='checkbox';cb.checked=selected.has(row.path);cb.setAttribute('aria-label',row.path);
   cb.onchange=()=>{if(cb.checked)selected.add(row.path);else selected.delete(row.path);update()};cell.append(cb)
  }else{cell.append(icon('lock',14));cell.title=reason(row.reason)}
  const name=el('td'),box=el('div',null,'namecell'),i=el('span',null,'tile '+row.kind);
  i.append(icon(row.kind,18));
  const fn=el('div',null,'fname'),pos=row.path.lastIndexOf('/');
  fn.append(el('b',row.path.slice(pos+1)),el('small',pos<0?'./':row.path.slice(0,pos+1)));fn.title=row.path;
  box.append(i,fn);name.append(box);
  const kind=el('td'),g=el('td');
  kind.append(el('span',row.reason==='cache'?t('其他 · 疑似缓存','Other · Cache'):allowed(row)?typeNames()[categories.indexOf(row.kind)]:reason(row.reason),'tag '+row.kind));
  const label=el('span',null,'git '+row.source);label.append(el('i'),row.source==='ignored'?t('已忽略','Ignored'):row.source==='untracked'?t('未跟踪','Untracked'):t('未扫描','Skipped'));
  g.append(label);tr.append(cell,name,kind,g,el('td',row.source==='skip'?'—':bytes(row.size),'num'));$('files').append(tr)
 }
 if(!slice.length){
  const tr=el('tr'),cell=el('td',q||tab!=='all'?t('没有匹配的文件','No matching files'):t('未发现清单范围内的文件。已跟踪的文件、子仓库和缓存不在备份范围。','No files in scope. Tracked files, nested repositories and caches are outside this backup.'),'empty');
  cell.colSpan=5;tr.append(cell);$('files').append(tr)
 }
 label('totals',t('共 '+fmt(visible.length)+' 项',fmt(visible.length)+' items'));
 update()
}
function update(){
 const n=only.filter(r=>selected.has(r.path)).length;
 $('select').disabled=!only.length;
 $('select').checked=n>0&&n===only.length;$('select').indeterminate=n>0&&n<only.length;
 $('pack').disabled=$('clear').disabled=!selected.size;
 const size=report.rows.reduce((a,b)=>a+(selected.has(b.path)?b.size:0),0);
 label('selected',t('已选 '+fmt(selected.size)+' 项',fmt(selected.size)+' selected')+'  ·  '+bytes(size));
 const rest=report.rows.length-selected.size;
 label('unselected',t('清单中另有 '+fmt(rest)+' 项不备份。原文件保持不变。',fmt(rest)+' other listed items excluded. Originals stay in place.'))
}
function dialog(title,body,items=[],actions=[]){
 const d=$('sheet'),m=$('modal');m.replaceChildren(el('h2',title));
 for(const piece of body){if(piece)m.append(typeof piece==='string'?el('p',piece):piece)}
 if(items.length){
  const ul=el('ul');for(const s of items.slice(0,240))ul.append(el('li',s));
  if(items.length>240)ul.append(el('li',t('仅展示前 240 项。','Only the first 240 items are shown.')));
  m.append(ul);
 }
 const btns=el('div',null,'btns');btns.append(button(t('关闭','Close'),()=>d.close(),'thin'));
 for(const [i,[title,fn]] of actions.entries()){
  btns.append(button(title,()=>{d.close();fn()},i===actions.length-1?'solid':'plain'))
 }
 m.append(btns);if(!d.open)d.showModal()
}
const packCommands='python3 -IB "$HOME/Downloads/runstow.py" pack . "$HOME/run-42-visual" --plan "$HOME/Downloads/runstow-plan.json"\npython3 -IB "$HOME/Downloads/runstow.py" verify "$HOME/run-42-visual"\npython3 -IB "$HOME/Downloads/runstow.py" check . --against "$HOME/run-42-visual"';
function packSteps(){
 return [
  t('导出计划只保存了文件路径和版本信息。确认下载完成，若浏览器改了文件名或保存位置，请替换命令中的计划路径。','A plan saves paths and version information only. Check that the download finished. Adjust the plan path if the browser renamed or moved it.'),
  t('暂停写入，在生成清单的项目根目录执行。备份为明文，请在仓库外使用新的私有目录。','Pause writers. Run these commands in the same project root. Use a fresh, private folder outside Git for the unencrypted copy.'),
  el('pre',packCommands),
  t('核对 pending 中的遗漏项。退出码 3 表示仍有待检查的文件。清理前请试恢复并检查已跟踪的改动和跳过的目录。','Review pending items. Exit code 3 signals outstanding files. Test a restore and check tracked changes and skipped directories before cleanup.'),
  el('pre','python3 -IB "$HOME/Downloads/runstow.py" restore "$HOME/run-42-visual" "$HOME/recovered-42"')
 ];
}
function webHelp(){
 const link=el('a',t('下载 runstow.py ↗','Download runstow.py ↗'));
 link.href='https://github.com/Stooooooop/runstow/releases/download/v1.0.0/runstow.py';
 link.target='_blank';link.rel='noopener noreferrer';
 dialog(t('用自己的项目','Use my project'),[
  t('1. 在 macOS 或 Linux 上将脚本保存到下载目录。需要 Git 和 Python 3.9+。网页只读取你导入的清单。','1. Save the script in Downloads on macOS or Linux. You need Git and Python 3.9+. The viewer only reads inventories you open.'),
  link,
  t('可选试跑。演示会恢复 6 个示例文件，留下 3 项待检查，不会备份你的项目。','Optional demo. Expect 6 files restored and 3 left for review. This leaves your project alone.'),
  el('pre','python3 -IB "$HOME/Downloads/runstow.py" demo'),
  t('2. 暂停写入，在自己的项目根目录打开终端，核对目录后生成清单。请把清单放在仓库外并妥善保管。','2. Pause writers. Open Terminal in your project root, confirm the path, then create an inventory. Keep it private and outside Git.'),
  el('pre','git rev-parse --show-toplevel\npython3 -IB "$HOME/Downloads/runstow.py" scan . --out "$HOME/run-42-inventory.json"'),
  t('3. 点击「导入清单」，选择主目录里的 run-42-inventory.json。核对所有勾选项，包括「其他」。点击「预览备份计划」→「导出计划」。','3. Choose Open inventory and select run-42-inventory.json in your home folder. Check all selections, including Other. Choose Review plan → Export plan.'),
  t('4. 导出后按提示在终端完成备份。网页不复制文件。疑似凭据、数据库、链接及子仓库请另行保存。','4. Follow the instructions after export to copy the files in Terminal. The browser does not make backups. Handle credentials, databases, links and nested repositories separately.')
 ],[],[[t('导入清单','Open inventory'),()=>$('import').click()]])
}
function useHelp(){
 if(!bridge)return webHelp();
 const a=t('先暂停仍在写文件的训练或智能体。只选择你信任的 Git 工作树。它与主仓库共用提交历史，但有自己的本地文件。','Pause writers first. Only open a trusted Git worktree. It shares commit history with the main checkout but has its own local files.');
 const b=t('检查模型、数据、草稿及未知类型。模型和数据按文件名推测，内容可能包含隐私。疑似凭据、数据库、链接、子仓库均需另行处理。缓存按目录与扩展名跳过。','Review models, data, drafts and unknown types. Filenames guide suggestions and cannot detect private content. Handle credentials, databases, links and nested repos separately. Cache paths are skipped.');
 const c=t('备份未加密。核验只确认清单和副本内容一致。请另存已跟踪改动、提交、数据库与私密文件。应用不会移除工作树，也不能找回已经删除的文件。','Copies are unencrypted. Verification checks bytes against the manifest. Save tracked changes, commits, databases and secrets separately. RunStow never removes worktrees or recovers files already lost.');
 const d=t('选择仓库外的位置，可使用移动硬盘。再次打开「核验与恢复」，选择含 manifest.json 的目录，即可恢复至新文件夹。','Choose a location outside repositories, including an external drive. Open Verify & restore and select the folder containing manifest.json to recover into a new folder.');
 dialog(t('清理工作树前','Before cleanup'),[a,d,b,c]);
}
function plan(){
 return {format:'runstow-plan-1',tag:report.tag,inventory:report.inventory,includeCache:report.includeCache===true,files:report.rows.filter(r=>allowed(r)&&selected.has(r.path)).map(r=>({path:r.path,token:r.token}))}
}
function download(spec){
 const a=el('a');a.download='runstow-plan.json';const url=URL.createObjectURL(new Blob([JSON.stringify(spec,null,2)],{type:'application/json'}));a.href=url;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),5000)
}
function review(){
 const spec=plan();
 const caption=t('包含所有筛选页中已勾选的文件。未勾选的文件不会复制。','Includes checked items across all filters and pages. Unchecked files are excluded.');
 const text=bridge?t('备份是明文副本，请确认文件不含敏感信息，并暂停写入。应用会逐一回读文件并核对 SHA-256。','Copies are unencrypted. Check for private content and pause writers. Each copy will be read back and checked using SHA-256.'):
 example?t('当前为演示数据。实际使用时，请先导入本地扫描清单。','This is a simulated inventory. Open a local scan to export a usable plan.'):
 t('导出计划后，请按提示回到终端执行备份。浏览器只会下载计划文件。','Export the plan, then follow the instructions in Terminal. The browser downloads the plan only.');
 const acts=bridge?[[t('选择备份位置','Choose destination'),()=>native('pack',{plan:spec})]]:
 example?[[t('如何生成清单','How to scan'),webHelp],[t('导入清单','Open inventory'),()=>$('import').click()]]:
 [[t('导出计划','Export plan'),()=>{download(spec);dialog(t('回到终端完成备份','Next step · Back up in Terminal'),packSteps())}]];
 dialog($('selected').textContent,[caption,text],spec.files.map(x=>x.path),acts)
}
function receipt(r,created){
 dialog(created?t('备份完成，副本核验通过','Snapshot created and verified'):t('副本核验通过','Snapshot verified'),[
   r.name+'  ·  '+r.branch+'  ·  '+r.files.length+t(' 个文件',' files')+'  ·  '+bytes(r.size),
   el('pre',r.snapshot+'\nSHA-256 · '+r.digest),
   t('核验只覆盖以下文件。当次未选或需人工处理 '+r.unselected+' 项，另跳过疑似缓存 '+r.cacheCount+' 项。','Only these files were verified. '+r.unselected+' other items and '+r.cacheCount+' likely cache entries were skipped.')
  ],r.files.map(x=>x.path+' · '+bytes(x.size)),
  [[t('在访达中显示','Show in Finder'),()=>native('show')],[t('恢复到新目录','Restore to new folder'),()=>native('restore')]])
}
async function native(action,opts={}){
 if(!bridge||busy)return;
 busy=true;notify();
 label('waitlabel',({pack:t('正在复制并回读核验…','Copying and verifying…'),verify:t('逐项核验备份…','Verifying files…'),restore:t('正在恢复并核对内容…','Restoring and checking…')})[action]||t('正在读取工作树…','Reading worktree…'));
 $('wait').hidden=false;
 try{
  const r=await bridge.postMessage({action,...opts});
  if(r.cancelled)return;
  if(action==='pack'||action==='verify')receipt(r,action==='pack');
  else if(action==='restore'){
   dialog(t('恢复完成，逐项核验通过','Files restored and verified'),[r.count+t(' 个文件',' files')+'  ·  '+bytes(r.size),el('pre',r.restored)],[],[[t('在访达中显示','Show in Finder'),()=>native('show')]])
  }else if(action!=='show'){
   const eg=action==='demo'||example&&(action==='refresh'||action==='tree');
   const previous=action==='refresh'&&opts.keepSelection?selected:null;
   show(r,eg);
   if(previous){selected=new Set(r.rows.filter(x=>allowed(x)&&previous.has(x.path)).map(x=>x.path));if(r.includeCache){order='path';$('sort').value=order;tab='cache'}list()}
   window.scrollTo(0,0)
  }
 }catch(e){
  const m=e.message||String(e),advice=t('操作未完成。请保留原件。','Operation incomplete. Keep the originals.');
  let hint='';
  if(/not a git repository/i.test(m))hint=t('请选择含 .git 的文件夹或其中的子目录。','Select a folder inside a Git repository.');
  else if(/outside every Git/i.test(m))hint=t('请选择 Git 仓库外的目录，例如移动硬盘。','Choose a location outside Git repositories.');
  else if(/changed|different worktree/i.test(m))hint=t('请暂停写入，重新扫描后再试。','Pause writers and scan again.');
  else if(/mismatch|incomplete/i.test(m))hint=t('文件或清单与记录不符，请检查备份。','Check the file contents and the snapshot manifest.');
  else if(/enough free space/i.test(m))hint=t('磁盘空间不足，请更换目标位置。','Choose a larger destination.');
  notify([advice,hint,m].filter(Boolean).join(' '));
 }finally{busy=false;$('wait').hidden=true}
}
async function importFile(f){
 if(!f||bridge)return;
 try{
  if(f.size>96*1024*1024)throw Error(t('清单超过 96 MiB。','Inventory exceeds 96 MiB.'));
  const x=JSON.parse(await f.text());show(x,false);window.scrollTo(0,0)
 }catch(e){notify(t('导入失败，原清单仍保留。','Import failed. Previous inventory kept. ')+(e.message||String(e)))}
}
$('open').onclick=()=>bridge?native('choose'):$('import').click();
$('import').onchange=e=>{importFile(e.target.files[0]);e.target.value=''};
$('demo').onclick=()=>bridge?native('demo'):show(sample,true);
$('verify').onclick=()=>native('verify');
$('refresh').onclick=()=>native('refresh',{includeCache:!!report.includeCache});
$('cache').onclick=()=>native('refresh',{includeCache:!report.includeCache,keepSelection:true});
$('trees').onchange=e=>{const index=+e.target.value;e.target.value=report.trees.findIndex(v=>v.current);native('tree',{index})};
$('lang').onclick=()=>{en=!en;render()};
$('help').onclick=useHelp;
$('query').oninput=()=>{page=0;list()};
$('sort').onchange=e=>{order=e.target.value;page=0;list()};
$('defaults').onclick=()=>{selected=new Set(report.rows.filter(recommended).map(r=>r.path));list()};
$('clear').onclick=()=>{selected.clear();list()};
$('select').onchange=e=>{for(const row of only)if(e.target.checked)selected.add(row.path);else selected.delete(row.path);list()};
$('prev').onclick=()=>{page--;list();$('listhead').scrollIntoView()};
$('next').onclick=()=>{page++;list();$('listhead').scrollIntoView()};
$('pack').onclick=review;
window.addEventListener('dragover',e=>e.preventDefault());
window.addEventListener('drop',e=>{e.preventDefault();if(!bridge)importFile(e.dataTransfer.files[0])});
show(sample,true);
if(bridge)native('demo');
