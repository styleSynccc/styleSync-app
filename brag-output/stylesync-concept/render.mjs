import {createRequire} from 'node:module';
import {existsSync, mkdirSync, promises as fs} from 'node:fs';
import {dirname, join} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
import {once} from 'node:events';

const root=dirname(fileURLToPath(import.meta.url));
const require=createRequire(import.meta.url);
const playwright=process.env.STYLESYNC_PLAYWRIGHT||'playwright-core';
const {chromium}=require(playwright);
const options=new Set(process.argv.slice(2));
const frames=5400;
const fps=60;
const output=join(root,'StyleSync-Concept-Film.mp4');
mkdirSync(join(root,'work'),{recursive:true});
const preview=options.has('--preview');
const test=options.has('--test');
const fallback=options.has('--ffmpeg-libraries');
const ffmpeg=process.env.STYLESYNC_FFMPEG||'ffmpeg';
const python=process.env.STYLESYNC_PYTHON||'python';
const chrome=process.env.STYLESYNC_CHROMIUM||undefined;
const reference=[
 [3.15,'StyleSync reveal'],[9.30,'The hook'],[20.2,'Meet your twin'],[44.8,'Virtual Try-On'],
 [54.9,'AI Inspo Mirror'],[76.8,'Outfit Creator'],[88,'Final hero'],
];
const edges=[
 [5.55,'Logo to headline'],[11.45,'Phone entrance'],[22.6,'View to selection'],[24.98,'Pick a top'],
 [36.75,'Garment upload'],[42.45,'Result reveal'],[47.36,'Gradient wipe'],[57.55,'Select inspiration'],
 [60.4,'Inspo result'],[67.95,'Save confirmation'],[70.3,'Gallery entry'],[82.9,'Hero transition'],
];
const browser=await chromium.launch({executablePath:chrome,headless:true,args:['--no-sandbox','--disable-gpu','--allow-file-access-from-files','--disable-dev-shm-usage']});
let child,childEnded;
function runEncoder(){
 const finish=test?join(root,'work','codec-test.mp4'):output;
 const count=test?120:frames;
 const args=['-hide_banner','-loglevel','warning','-y','-f','image2pipe','-framerate','60','-vcodec','mjpeg','-i','pipe:0','-frames:v',String(count),'-an','-c:v','libx264','-crf','16','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',finish];
 const cmd=fallback?python:ffmpeg;
 const params=fallback?[join(root,'encode.py'),ffmpeg,finish,String(count)]:args;
 console.log(cmd+' '+params.map(x=>JSON.stringify(x)).join(' '));
 child=spawn(cmd,params,{cwd:root,stdio:['pipe','inherit','inherit']});
 child.stdin.on('error',()=>{});
 childEnded=once(child,'exit');
}
async function openPage(){
 const page=await browser.newPage({viewport:{width:1920,height:1080},deviceScaleFactor:1});
 await page.goto(pathToFileURL(join(root,'stylesync.html')).href);
 await page.evaluate(()=>window.assetsReady);
 return page;
}
async function capture(page,t,type){
 await page.evaluate(t=>window.renderFrame(t),t);
 return page.screenshot(type==='jpeg'?{type,quality:96,timeout:30000}:{type});
}
async function saveReview(page,entries,name){
 const images=[];
 for(const [t,label] of entries){
  const image=await capture(page,t,'png');
  images.push({t,label,data:image.toString('base64')});
 }
 const sheet=await browser.newPage({viewport:{width:1600,height:Math.ceil(entries.length/3)*346+110},deviceScaleFactor:1});
 await sheet.setContent('<html><body style="margin:32px;background:#eff1f4;color:#191c24;font:22px Arial"><h1 style="font-size:37px;margin:0 0 20px">StyleSync / '+name+'</h1><main style="display:grid;grid-template-columns:repeat(3,1fr);gap:23px"></main></body></html>');
 await sheet.evaluate(async shots=>{
  const main=document.querySelector('main');
  for(const shot of shots){
   const figure=document.createElement('figure');figure.style.margin='0';
   const image=document.createElement('img');image.style.cssText='width:100%;aspect-ratio:16/9;display:block;border:1px solid #d4d8e2';
   image.src='data:image/png;base64,'+shot.data;await image.decode();
   const label=document.createElement('figcaption');label.style.cssText='font-weight:600;padding:13px 0';
   label.textContent=shot.t.toFixed(2)+'s  /  '+shot.label;
   figure.append(image,label);main.append(figure);
  }
 },images);
 await sheet.screenshot({path:join(root,name+'.jpg'),type:'jpeg',quality:94,fullPage:true});
 await sheet.close();
}
try{
 const page=await openPage();
 if(preview){
  await saveReview(page,reference,'Contact-Sheet');
  await saveReview(page,edges,'work/Transition-Review');
  const snapshot=()=>page.evaluate(()=>document.querySelector('#studio').outerHTML);
  await page.evaluate(()=>window.renderFrame(88)); const a=await snapshot();
  await page.evaluate(()=>{window.renderFrame(24.98);window.renderFrame(89.98)}); const b=await snapshot();
  if(a!==b)throw Error('Out-of-order seek changed the final scene state');
  console.log('Scene and transition sheets ready. Final scene state is identical after an out-of-order seek.');
 }else{
  const workers=[page,...await Promise.all(Array.from({length:test?0:2},()=>openPage()))];
  runEncoder();
  const count=test?120:frames;
  for(let i=0;i<count;i+=workers.length){
   const batch=await Promise.all(workers.slice(0,Math.min(workers.length,count-i)).map((p,j)=>capture(p,(test?43:0)+(i+j)/fps,'jpeg')));
   for(const frame of batch){
    if(fallback){const bytes=Buffer.alloc(4);bytes.writeUInt32LE(frame.length);child.stdin.write(bytes)}
    if(!child.stdin.write(frame))await Promise.race([once(child.stdin,'drain'),childEnded.then(([code])=>{throw Error('Encoder exited '+code)})]);
   }
   if((i+batch.length)%300===0)console.log('Captured '+(i+batch.length)+' / '+count+' frames');
  }
  child.stdin.end();
  const [code]=await childEnded;
  if(code!==0||!existsSync(test?join(root,'work','codec-test.mp4'):output))throw Error('Encoder failed with code '+code);
 }
}finally{
 child?.stdin.destroy();
 await browser.close();
}

