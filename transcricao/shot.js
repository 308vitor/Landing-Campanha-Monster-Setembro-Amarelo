const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const [dir,n]=process.argv.slice(2);const b=await chromium.launch();const p=await b.newPage({viewport:{width:1100,height:1500}});
for(let k=1;k<=+n;k++){await p.setContent('<body style="margin:0;background:#fff">'+fs.readFileSync(`${dir}/page${k}.svg`,'utf8')+'</body>');
await p.locator('svg').first().screenshot({path:`${dir}/page${k}.png`});}await b.close();})();
