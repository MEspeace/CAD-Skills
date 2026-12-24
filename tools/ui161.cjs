const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert')
;(async()=>{
 const root=path.resolve(process.argv[2])
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await browser.newPage({viewport:{width:1440,height:994}}),errors=[]
  p.on('pageerror',e=>errors.push(e.message));p.on('requestfailed',r=>errors.push(r.url()))
  await p.goto(url.pathToFileURL(root+'/index.html').href)
  await p.evaluate(()=>img.decode())
  await p.screenshot({path:root+'/preview.png',fullPage:true})
  await p.locator('#choices button').nth(3).click();await p.evaluate(()=>img.decode())
  await p.locator('.drow').filter({hasText:'指定功能'}).click()
  await p.screenshot({path:root+'/functional.png',fullPage:true})
  const report=await p.evaluate(async()=>{
    let sheets=0,marks=0,hrefs=new Set
    for(const sample of list)for(let i=0;i<sample.pages.length;i++){
      choose(sample.id,i);await img.decode()
      if(img.naturalWidth<1800 || document.body.innerText.match(/\b(NaN|undefined)\b/))throw Error(item.id)
      for(const link of document.querySelectorAll('a'))hrefs.add(link.href)
      for(const row of document.querySelectorAll('.drow')){
        row.click()
        if(q('overlay').children.length!==3 || z<=1)throw Error(item.id)
        marks++
      }
      sheets++
    }
    return {sheets,marks,hrefs:[...hrefs]}
  })
  assert(report.sheets===37 && report.marks===82)
  for(const link of report.hrefs)assert(fs.existsSync(url.fileURLToPath(link)),link)
  await p.setViewportSize({width:390,height:844})
  await p.evaluate(async()=>{choose('NVU320',1);await img.decode()})
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await p.screenshot({path:root+'/mobile.png',fullPage:true})
  assert.deepStrictEqual(errors,[])
  console.log('OK', report.sheets,'sheets', report.marks,'dimensions',report.hrefs.length,'links')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
