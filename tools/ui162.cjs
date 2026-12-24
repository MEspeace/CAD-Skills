const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert')
;(async()=>{
 const root=path.resolve(process.argv[2])
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[]
  p.on('pageerror',e=>errors.push(e.message));p.on('requestfailed',r=>errors.push(r.url()))
  await p.goto(url.pathToFileURL(root+'/index.html').href)
  await p.evaluate(()=>img.decode())
  await p.screenshot({path:root+'/preview.png',fullPage:true})
  await p.locator('#resolved button').first().click();await p.evaluate(()=>img.decode())
  await p.screenshot({path:root+'/resolved.png',fullPage:true})
  const report=await p.evaluate(async()=>{
    let sheets=0,points=0,links=0,prior=0,files=new Set
    async function verify(){
       await img.decode()
       if(img.naturalWidth<1400 || document.body.innerText.match(/\b(NaN|undefined)\b/))throw Error(item.key)
       for(const link of document.querySelectorAll('a'))files.add(link.href)
    }
    for(const c of db.cases){
     for(const t of c.pages){
       select(c.key,t.page);sheets++
       await verify()
       for(const a of t.centres){
         locate(a.tag);points++
         for(let j=0;j<2;j++){
           q('coords').children[j].click();await verify()
           if(shown!==a.locations[j].owner||!q('svg').children.length)throw Error('broken '+c.key+' '+a.tag)
           if(shown!=='B'){
             const owner=c.pages.find(b=>b.page===shown)
             const d=owner.locations.find(r=>r.axis===a.locations[j].axis&&Math.abs(r.key[2]-currentXYZ(j))<.00001)
             if(d.screen_axis!==j || owner.axis!==t.axis)throw Error('view mismatch')
           }
           q('back').click();if(shown!==t.page)throw Error('back')
           links++
         }
       }
     }
     for(const r of c.summary.previous){
       jump(c,r);await verify();prior++
       if(shown!==r.owner||!q('svg').querySelector('polyline'))throw Error('prior')
     }
    }
    return {sheets,points,links,prior,files:[...files]}
  })
  assert(report.sheets===27&&report.points===77&&report.links===154&&report.prior===21)
  for(const link of report.files)assert(fs.existsSync(url.fileURLToPath(link)),link)
  await p.setViewportSize({width:390,height:844})
  await p.evaluate(async()=>{select('NAT31');await img.decode()})
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await p.screenshot({path:root+'/mobile.png',fullPage:true})
  assert.deepStrictEqual(errors,[])
  console.log('OK', report.sheets,'sheets',report.points,'stations',report.links,'coordinates',report.prior,'prior',report.files.length,'files')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
