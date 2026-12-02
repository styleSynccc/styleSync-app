const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const puppeteer = require(process.env.APPDATA + '/npm/node_modules/puppeteer');
const work = __dirname;
const output = path.join(work,'..','StyleSync-Feature-Ad.mp4');
const preview = process.argv.includes('--preview');
const verify = process.argv.includes('--verify');
async function run() {
 const browser = await puppeteer.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,pipe:true,userDataDir:path.join(work,'profile'),args:['--no-sandbox','--disable-gpu','--allow-file-access-from-files']});
 try {
 const page=await browser.newPage();
 page.setDefaultTimeout(180000);
 await page.goto(pathToFileURL(path.join(work,'ad.html')).href);
 await page.evaluate(()=>ready);
 if(preview){
 const encoded=await page.evaluate(()=>{
 const sheet=document.createElement('canvas');sheet.width=1600;sheet.height=900;const ctx=sheet.getContext('2d');
 [0,8,17,26,33,41,48,58,65,74,81,87].forEach((t,i)=>{draw(t);ctx.drawImage(canvas,i%4*400,Math.floor(i/4)*300,400,225);ctx.fillStyle='#eee';ctx.fillRect(i%4*400,Math.floor(i/4)*300+225,400,75);ctx.fillStyle='#222';ctx.font='22px Arial';ctx.fillText(t+'s',i%4*400+15,Math.floor(i/4)*300+266)});
 return sheet.toDataURL('image/jpeg',.93).split(',')[1]});
 fs.writeFileSync(path.join(work,'review.jpg'),Buffer.from(encoded,'base64'));return;
 }
 if(verify){
 const report=await page.evaluate(async()=>{
 const v=document.createElement('video');v.src='../StyleSync-Feature-Ad.mp4';await new Promise((ok,no)=>{v.onloadeddata=ok;v.onerror=no});
 let errors=[];const small=document.createElement('canvas');small.width=240;small.height=135;const ctx=small.getContext('2d',{willReadFrequently:true});
 for(const t of [5.6,0,17,26,32,42,48,57,65,74,81,88]){
 if(v.currentTime!==t){const seek=new Promise((ok,no)=>{v.onseeked=ok;v.onerror=no});v.currentTime=t;await seek}
 ctx.drawImage(v,0,0,240,135);const actual=ctx.getImageData(0,0,240,135).data;
 draw(t);ctx.drawImage(canvas,0,0,240,135);const expected=ctx.getImageData(0,0,240,135).data;let difference=0;
 for(let n=0;n<actual.length;n+=4)difference+=Math.abs(actual[n]-expected[n])+Math.abs(actual[n+1]-expected[n+1])+Math.abs(actual[n+2]-expected[n+2]);
 errors.push(Number((difference/(240*135*3)).toFixed(2)));
 }
 return {duration:v.duration,width:v.videoWidth,height:v.videoHeight,errors}
 });
 console.log(report);if(report.duration!==90||report.width!==1920||report.height!==1080||Math.max(...report.errors)>8)throw Error('Decoded export differs from scene plan');return;
 }
 const parts=[],sizes=[],keys=[];let config;
 await page.exposeFunction('emitPackets',(packets,description)=>{
 for(const packet of packets){let bytes=Buffer.from(packet.data,'base64');parts.push(bytes);sizes.push(bytes.length);if(packet.key)keys.push(sizes.length)}
 if(description)config=Buffer.from(description,'base64');
 if(sizes.length%450===0)console.log('Encoded '+sizes.length+' of 2700 frames');
 });
 await page.evaluate(async()=>{
 let pending=[],description,err;
 const base64=bytes=>{let text='';for(let i=0;i<bytes.length;i+=16384)text+=String.fromCharCode(...bytes.subarray(i,i+16384));return btoa(text)};
 const encoder=new VideoEncoder({output(packet,meta){let bytes=new Uint8Array(packet.byteLength);packet.copyTo(bytes);pending.push({key:packet.type==='key',data:base64(bytes)});if(meta?.decoderConfig?.description)description=base64(new Uint8Array(meta.decoderConfig.description))},error(e){err=e}});
 encoder.configure({codec:'avc1.420028',width:1920,height:1080,bitrate:3500000,framerate:30,latencyMode:'realtime',avc:{format:'avc'}});
 for(let frame=0;frame<2700;frame++){draw(frame/30);let image=new VideoFrame(canvas,{timestamp:Math.round(frame*1e6/30),duration:33333});encoder.encode(image,{keyFrame:frame%90===0});image.close();
 if(frame%90===89){await encoder.flush();if(err)throw err;await emitPackets(pending,description);pending=[];description=null}}
 encoder.close();
 });
 if(sizes.length!==2700||!config)throw Error('Incomplete video encode');
 // Reuse the MP4 container writer from the first film with a single video track.
 const prior=fs.readFileSync(path.join(work,'../work/render.cjs'),'utf8');
 let muxSource=prior.slice(prior.indexOf('const B=Buffer;'),prior.indexOf('(async()=>{'));
 muxSource=muxSource.replace(",track(audio,2,'soun',adesc,ftyp.length+8+vdata.length)",'').replaceAll("path.join(out,'brag.mp4')",'target');
 const writeVideo = new Function('fs','target',muxSource+'; return mux;')(fs,output);
 const syncSamples=new Set(keys);
 console.log(writeVideo(parts.map((data,i)=>({data,key:syncSamples.has(i+1)})),[],config,null));
 } finally {await browser.close()}
}
run().catch(error=>{console.error(error);process.exitCode=1});

