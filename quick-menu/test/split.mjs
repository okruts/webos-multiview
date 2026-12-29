// Several sources side by side: the row and the pages in the quick menu, and that hiding LG's banner never closes one of them.
import {HERE, ok, browser, tv, load, done} from './setup.mjs'; import fs from 'fs'; import os from 'os'; import path from 'path'; import {spawnSync} from 'child_process';
const pane=(x,y,w,h,hz)=>[x,y,w,h,hz], b=await browser(), SPLIT={run:'/x/split.py',state:'/tmp/webos-multiview/state.json',sources:['hdmi1','hdmi2'],order:['50','62','38','1+2','2+1','2x2','1'],many:true,
  pages:{'Page':'http://192.168.0.2/'},apps:{'YouTube':'youtube.leanback.v4','Netflix':'netflix'},pip:{places:['tl','tr','bl','br','c'],sizes:{s:[960,540],m:[1280,720],l:[1600,900]}},layouts:{
  '50':{name:'50 | 50',mirror:null,panes:[pane(0,0,1920,2160,120),pane(1920,0,1920,2160,120)]}, '62':{name:'62 | 38',mirror:'38',panes:[pane(0,0,2400,2160,60),pane(2400,0,1440,2160,120)]},
  '38':{name:'38 | 62',mirror:'62',panes:[pane(0,0,1440,2160,120),pane(1440,0,2400,2160,60)]}, '1+2':{name:'Three',mirror:'2+1',panes:[pane(0,0,1920,2160,120),pane(1920,0,1920,1080,120),pane(1920,1080,1920,1080,120)]},
  '2+1':{name:'Three',mirror:'1+2',panes:[pane(1920,0,1920,2160,120),pane(0,0,1920,1080,120),pane(0,1080,1920,1080,120)]},
  '2x2':{name:'Four',mirror:null,panes:[[0,0],[1920,0],[0,1080],[1920,1080]].map(a=>[...a,1920,1080,120])}, '1':{name:'One',mirror:null,panes:[pane(0,0,3840,2160,60)]}}};
const at=(s,i,x,y,w,h,more)=>Object.assign({source:s,name:s,at:[x,y,w,h],up:true,sound:false,pip:false},more), FOUR={state:'split',layout:'2x2',sources:['hdmi2','hdmi1','hdmi3','hdmi4'],pip:null,panes:[at('hdmi2',0,0,0,1920,1080,{sound:true}),at('hdmi1',1,1920,0,1920,1080),at('hdmi3',2,0,1080,1920,1080),at('hdmi4',3,1920,1080,1920,1080,{up:false})]};
const FRONT={state:'split',layout:'50',sources:['hdmi1','hdmi2'],pip:{source:'youtube.leanback.v4',place:'br',size:'m'},panes:[at('hdmi1',0,0,0,1920,2160,{sound:true}),at('hdmi2',1,1920,0,1920,2160),at('youtube.leanback.v4',2,2500,1380,1280,720,{pip:true})]};
const row=p=>p.evaluate(()=>{const e=[...document.querySelectorAll('#main .row')].find(e=>e.row.spec.act==='split');return !e||e.hidden?null:e.querySelector('.value').textContent.replace(/\u2009/g,' ')});
const asked=p=>p.evaluate(()=>DEMO.calls.filter(c=>/hbchannel.*exec/.test(c[0])&&/split\.py/.test(c[1].command)).map(c=>/split\.py' (.*?) <\/dev/.exec(c[1].command)[1].replace(/'/g,'')).join(' ; '));
const shapes=p=>p.evaluate(()=>[...document.querySelectorAll('.split-shape')].map(e=>e.id_+(e.classList.contains('on')?'*':'')+(e.classList.contains('focus')?'<':'')).join(' '));
const list=p=>p.evaluate(()=>[...document.querySelectorAll('#quick .option')].map(e=>e.firstChild.textContent+(e.querySelector('.value')?'='+e.querySelector('.value').textContent:'')+(e.classList.contains('focus')?'<':'')).join());
const map=p=>p.evaluate(()=>[...document.querySelectorAll('#quick .split-pane')].map(e=>e.firstChild.textContent+(e.querySelector('.split-heard')?'!':'')+(e.classList.contains('focus')?'<':'')+(e.classList.contains('next')?'?':'')).join());
const title=p=>p.evaluate(()=>(document.querySelector('#quick .view .head')||{}).textContent), isOpen=p=>p.evaluate(()=>Menu.isOpen());
const press=p=>p.evaluate(()=>[...document.querySelectorAll('#main .row')].find(e=>e.row.spec.act==='split').row.press()), keys=async(p,...k)=>{for(const x of k)await p.keyboard.press(x); await p.waitForTimeout(80)};
const again=async(p,state)=>{await p.evaluate(s=>{DEMO.split=s;Menu.close()},state); await p.waitForTimeout(500); await p.evaluate(()=>Menu.open()); await p.waitForTimeout(900)};
{ const p=await tv(b); await load(p,400); ok('without webos-multiview there is no such row',await row(p)===null); await p.close(); }
const open=async(set,state)=>{const p=await tv(b); await p.addInitScript(([s,set])=>{window.MENU_SPLIT=s;localStorage.quickMenu=JSON.stringify(Object.assign({language:'en'},set))},[SPLIT,set||{}]); await load(p,900); if(state)await again(p,state); return p};
{ const p=await open(), names=await p.evaluate(()=>[...document.querySelectorAll('.input .name')].map(e=>e.textContent)), [A,B,C,D]=names; ok('off',await row(p)==='Off',await row(p));
  await press(p); ok('the layouts, big pane left',await shapes(p)==='50< 62 1+2 2x2 1',await shapes(p));
  await keys(p,'ArrowRight','ArrowRight','Enter'); ok('the first pane is asked for',await title(p)==='1 of 3: choose'&&(await map(p)).startsWith('?,'),[await title(p),await map(p)]);
  ok('what was used last is selected',await list(p)===`${A}<,${B},${C}=asleep,${D}=asleep,YouTube,Netflix,Page`,await list(p));
  await keys(p,'Enter'); ok('then the second, without what is taken',await title(p)==='2 of 3: choose'&&await list(p)===`${B}<,${C}=asleep,${D}=asleep,YouTube,Netflix,Page`,[await title(p),await list(p)]);
  await keys(p,'ArrowLeft'); ok('left goes one step back',await title(p)==='1 of 3: choose',await title(p)); await keys(p,'Enter','ArrowDown','ArrowDown','ArrowDown','Enter');
  ok('one app with a video, not two',await list(p)===`${B}<,${C}=asleep,${D}=asleep,Page`,await list(p)); await keys(p,'Enter');
  ok('last a picture in picture; no input or app any more: that would be a third video',await title(p)==='Picture in picture'&&await list(p)==='None<,Page',[await title(p),await list(p)]);
  await keys(p,'Enter'); await p.waitForTimeout(300); ok('it starts, and the menu goes away',await asked(p)==='start 1+2 hdmi1 youtube.leanback.v4 hdmi2 pip='&&!await isOpen(p),await asked(p));
  await again(p,{state:'full'}); await press(p); ok('the same again is one press',(await list(p)).startsWith(`Last time=${A}, YouTube, ${B}<`),await list(p));
  await keys(p,'Enter'); await p.waitForTimeout(200); ok('and starts the same',(await asked(p)).split(' ; ')[1]===(await asked(p)).split(' ; ')[0],await asked(p)); await p.close(); }
{ const p=await open(); await press(p); await keys(p,'ArrowDown','ArrowDown'); ok('down leads to the big pane\'s side',/Big pane=Left</.test(await list(p)),await list(p));
  await keys(p,'ArrowRight'); ok('on the right',await shapes(p)==='50 38 2+1 2x2 1'&&/Big pane=Right</.test(await list(p)),[await shapes(p),await list(p)]);
  await keys(p,'ArrowUp'); const f=await shapes(p); ok('and up again',/</.test(f),f); await p.close(); }
{ const p=await open({},FOUR), names=await p.evaluate(()=>[...document.querySelectorAll('.input .name')].map(e=>e.textContent)), [A,B,C,D]=names;   // four on screen
  ok('while a split is on the menu opens on its map, at the pane that is heard',await map(p)===`${B}!<,${A},${C},${D}`,await map(p)); ok('the row says which',await row(p)==='Four',await row(p));
  await keys(p,'ArrowDown'); ok('down to the pane below',(await map(p)).includes(C+'<'),await map(p)); await keys(p,'ArrowRight','Enter'); await p.waitForTimeout(150);
  ok('OK brings the sound there, and the menu stays',await asked(p)==='sound 4'&&await isOpen(p)&&await map(p)===`${B},${A},${C},${D}!<`,[await asked(p),await map(p)]);
  await keys(p,'ArrowDown'); ok('the rows are about that pane',(await list(p)).startsWith(`Shows=${D}<,Show it alone=${D},Picture in picture=None,Swap places,Another layout,End split screen`),await list(p));
  await keys(p,'Enter'); ok('another source for it',(await list(p)).includes(D+'=asleep<')&&/YouTube/.test(await list(p)),await list(p)); await keys(p,'ArrowUp','ArrowUp','ArrowUp','Enter'); await p.waitForTimeout(300);
  ok('one from another pane changes places',(await asked(p)).endsWith('start 2x2 hdmi2 hdmi4 hdmi3 hdmi1 pip='),await asked(p));
  await again(p,FOUR); await keys(p,'ArrowUp'); ok('up from the top: the last row',/End split screen</.test(await list(p)),await list(p)); await keys(p,'Enter'); await p.waitForTimeout(300); ok('and the end',(await asked(p)).endsWith(' ; stop')&&!await isOpen(p),await asked(p));
  await again(p,{state:'behind',layout:'2x2',sources:FOUR.sources,pip:null,panes:FOUR.panes}); ok('behind Home: the usual menu, and it says so',await row(p)==='waiting'&&!await p.evaluate(()=>!!document.querySelector('.split-map')),await row(p));
  await press(p); ok('the way back is on top',(await list(p)).startsWith(`Back to split screen=${B}, ${A}, ${C}, ${D}<`),await list(p)); await keys(p,'Enter'); await p.waitForTimeout(300); ok('one press leads back',(await asked(p)).endsWith(' ; resume')&&!await isOpen(p),await asked(p));
  await again(p,{state:'full'}); ok('left with the remote: the usual menu',!await p.evaluate(()=>!!document.querySelector('.split-map'))&&await row(p)==='Off',await row(p)); await p.close(); }
{ const p=await open({},FRONT); ok('the picture in picture is on the map',/YouTube$/.test(await map(p)),await map(p));
  await keys(p,'ArrowRight','ArrowDown'); ok('and can be reached',/YouTube<$/.test(await map(p)),await map(p)); await keys(p,'Enter'); await p.waitForTimeout(100); ok('and heard',await asked(p)==='sound pip',await asked(p));
  await keys(p,'ArrowDown','ArrowDown','ArrowDown','ArrowRight'); await p.waitForTimeout(100); ok('moved with left and right, at once',(await asked(p)).endsWith('pip bl m')&&await p.evaluate(()=>document.querySelector('.split-where').dataset.at)==='bl',[await asked(p),await list(p)]);
  await keys(p,'ArrowDown','ArrowLeft'); await p.waitForTimeout(100); ok('made smaller',(await asked(p)).endsWith('pip bl s'),await asked(p));
  await keys(p,'ArrowDown','Enter','ArrowUp','ArrowUp','ArrowUp','ArrowUp','ArrowUp','ArrowUp','ArrowUp','ArrowUp'); const l=await list(p); ok('taken away or changed',l.startsWith('None'),l); await p.close(); }
for(const [name,mode,vrr] of [['picture','standard','off'],['game','game','off'],['game with VRR','game','freesync']]){   // the fullest it gets: everything added, and the line about the TV
  const p=await open({pins:['sound.soundOutput','picture.eyeComfortMode','other.gameOptimization'],tvInfo:'on'}); await p.evaluate(([m,v])=>{DEMO.settings.picture.pictureMode.v=m;DEMO.vrr=v;Menu.close()},[mode,vrr]); await p.waitForTimeout(2200); await p.evaluate(()=>Menu.open()); await p.waitForTimeout(2600);
  const r=await p.evaluate(()=>{const m=document.querySelector('#main'),a=[...m.children].filter(e=>e.offsetHeight).map(e=>e.getBoundingClientRect());return {fits:m.scrollHeight<=m.clientHeight&&a.every((x,i)=>!i||x.top>=a[i-1].bottom-9),view:m.className,rows:[...m.querySelectorAll('.row')].filter(e=>!e.hidden).length,h:[m.scrollHeight,m.clientHeight]}}); ok('everything fits: '+name,r.fits,r); await p.close(); }
await b.close();
// The script itself, with a pretend luna-send: HDMI 1 and 2 were both started before the banner was hidden.
const T=fs.mkdtempSync(path.join(os.tmpdir(),'split-')); fs.mkdirSync(T+'/tweaks'); fs.mkdirSync(T+'/state'); fs.mkdirSync(T+'/bin'); 
// It ends other copies of itself, looking for its name in everything that runs: not on this computer.
fs.writeFileSync(T+'/tweaks/banner.sh',fs.readFileSync(HERE+'/tweaks/banner.sh','utf8').replace(/^others\(\) .*$/m,'others() { :; }')); fs.writeFileSync(T+'/state/applied','99999999999');
fs.writeFileSync(T+'/bin/sleep','#!/bin/sh\nkill $PPID\n',{mode:0o755});   // one look is enough
const run=(front,processing)=>{ fs.rmSync(T+'/closed',{force:true}); fs.writeFileSync(T+'/bin/luna-send',`#!${process.execPath}
const a=process.argv.join(' '),front=${JSON.stringify(front)},say=x=>console.log(JSON.stringify(x,null,1));
if(/running/.test(a))say({returnValue:true,running:[1,2].map(n=>({id:'com.webos.app.hdmi'+n,processid:'${process.pid}'}))}); else if(/closeByAppId/.test(a))require('fs').appendFileSync('${T}/closed',/hdmi\\d/.exec(a)[0]+' ');
else if(/multiview/.test(a))${processing?`say({returnValue:true,status:{processing:'${processing}'}})`:`say({returnValue:false,errorText:'Service does not exist'})`}; else say(/extraInfo/.test(a)?{returnValue:true,foregroundAppInfo:front.map(appId=>({appId}))}:{returnValue:true,appId:front[0]||''});`,{mode:0o755});
  spawnSync('sh',[T+'/tweaks/banner.sh','refresh'],{env:{...process.env,PATH:T+'/bin:'+process.env.PATH}}); return fs.existsSync(T+'/closed')?fs.readFileSync(T+'/closed','utf8').trim():''; };
const H=n=>'com.webos.app.hdmi'+n; let r;
ok('banner: an input that is not on screen is closed once',(r=run([H(1)],'not_multiview'))==='hdmi2',r); ok('banner: also on a TV without Multi View',(r=run([H(1)]))==='hdmi2',r);
ok('banner: neither of two side by side',(r=run([H(1),H(2)],'launch_done'))==='',r); ok('banner: nor while they are being set up',(r=run([H(1)],'launching'))==='',r); ok('banner: nor when the TV does not say what is on screen',(r=run([],'not_multiview'))==='',r);
fs.rmSync(T,{recursive:true}); done('SPLIT');
