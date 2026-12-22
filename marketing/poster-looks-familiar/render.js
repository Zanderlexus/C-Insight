// node render.js -> mask.png, then make_lettering.py, then c-insight-poster.png (DIN A3, 300 dpi)
const {chromium}=require('playwright');const {execFileSync}=require('child_process');
(async()=>{const b=await chromium.launch();
const shot=async(f,out,w,h,s)=>{const p=await b.newPage({viewport:{width:w,height:h},deviceScaleFactor:s});
 await p.goto('file://'+__dirname+'/'+f);await p.evaluate(()=>document.fonts.ready);await p.screenshot({path:__dirname+'/'+out});await p.close()};
await shot('mask.html','mask.png',920,367,3);
execFileSync('python3',['make_lettering.py'],{cwd:__dirname,stdio:'inherit'});
await shot('poster.html','c-insight-poster.png',1200,1697,3508/1200);await b.close()})();
