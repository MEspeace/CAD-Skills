const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert')
;(async()=>{
 const root=path.resolve(process.argv[2])
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[]
  p.on('pageerror',e=>errors.push(e.message));p.on('requestfailed',r=>errors.push(r.url()))
  await p.goto(url.pathToFileURL(root+'/index.html').href)
  await p.evaluate(()=>img.decode());await p.screenshot({path:root+'/preview.png',fullPage:true})
  await p.evaluate(async()=>{loadCase('NAT31');await img.decode()})
  await p.screenshot({path:root+'/NAT31.png',fullPage:true})
  const report=await p.evaluate(async()=>{
    let sheets=0,files=new Set
    for(const c of db.cases){
      loadCase(c.id)
      if(Object.values(c.counts).reduce((a,b)=>a+b,0)!==c.faces)throw Error('balance '+c.id)
      for(let i=0;i<c.pages.length;i++){
        q('tabs').children[i].click();await img.decode()
        if(img.naturalWidth<1800 || document.body.innerText.match(/\b(NaN|undefined)\b/))throw Error(page.id)
        for(const link of document.querySelectorAll('a'))files.add(link.href)
        if(!page.large){q('right').click();if(scale<2||box.scrollLeft<=0)throw Error('zoom');q('fit').click()}
        sheets++
      }
    }
    return {sheets,files:[...files]}
  })
  assert(report.sheets===48)
  for(const link of report.files)assert(fs.existsSync(url.fileURLToPath(link)),link)
  await p.setViewportSize({width:390,height:844})
  await p.evaluate(async()=>{loadCase('NUM82');await img.decode()})
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await p.screenshot({path:root+'/mobile.png',fullPage:true})
  assert.deepStrictEqual(errors,[])
  console.log('OK',report.sheets,'sheets',report.files.length,'links')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
