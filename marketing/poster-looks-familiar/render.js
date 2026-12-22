// node render.js  ->  c-insight-poster.png, DIN A3 at 300 dpi (3508 px wide)
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1200,height:1697},deviceScaleFactor:3508/1200});
await p.goto('file://'+__dirname+'/poster.html');await p.evaluate(()=>document.fonts.ready);
await p.screenshot({path:__dirname+'/c-insight-poster.png'});await b.close()})();
