// Glasshouse Home's side of a split screen: what it shows and what it passes on, with a pretend split service.
import {ok, done} from './setup.mjs'; import fs from 'fs'; import os from 'os'; import path from 'path';
{ const {createRequire}=await import('module'), net=await import('net'), D=fs.mkdtempSync(path.join(os.tmpdir(),'home-')); process.env.WEBOS_MULTIVIEW_RUN=D; const home=createRequire(import.meta.url)(process.env.OURS+'/glasshouse/split.js'), got=[];
  const say=s=>fs.writeFileSync(D+'/state.json',JSON.stringify(s)), open=id=>new Promise(r=>{ if(!home.open(id,a=>r(a.ok))) r('not ours'); }), panes=[{source:'hdmi1',name:'mac'},{source:'hdmi2',name:'PC'},{source:'hdmi3',name:'air',pip:true}];
  ok('Home: no split, no tile',home.tile()===null&&await open('hdmi1')==='not ours'&&await open('split')===false); say({state:'behind',panes}); ok('Home: nor when its service is gone',home.tile()===null);
  const server=net.createServer(c=>c.on('data',d=>got.push(JSON.parse(d).join(' ')))); await new Promise(r=>server.listen(D+'/socket',r)); const t=home.tile(); ok('Home: a tile that says what is in it',t&&t.id==='split'&&t.address==='mac, PC, air',t);
  ok('Home: back to it',await open('split')===true&&got.join()==='resume',got); await open('hdmi2'); await open('hdmi3:4'); ok('Home: one of its computers alone',got.join()==='resume,full 2,full pip',got);
  ok('Home: anything else is Home\'s own business',await open('hdmi4')==='not ours'&&await open('tv')==='not ours'); say({state:'full',panes}); ok('Home: over, no tile',home.tile()===null&&await open('hdmi1')==='not ours'); server.close(); fs.rmSync(D,{recursive:true}); }
done('HOME');
