const {chromium}=require('playwright'),path=require('path'),fs=require('fs'),url=require('url'),assert=require('assert/strict')
async function run(){
 const root=path.resolve(process.argv[2])
 const browser=await chromium.launch({headless:true,executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const tab=await browser.newPage({viewport:{width:1390,height:950}})
  const images=new Set(),links=new Set(),errors=[]
  tab.on('pageerror',e=>errors.push(e.message))
  await tab.goto(url.pathToFileURL(path.join(root,'index.html')).href)
  assert.equal(await tab.locator('option').count(),7)
  for(let i=0;i<7;i++){
   await tab.selectOption('#profile',String(i))
   for(let k=0;k<await tab.locator('#states button').count();k++){
    await tab.locator('#states button').nth(k).click()
    const [img,files]=await tab.evaluate(async()=>{
      let a=new Image();a.src=document.querySelector('svg image').getAttribute('href');await a.decode();return [a.src,Array.from(document.links,a=>a.href)]
    })
    images.add(img);for(const f of files){assert(fs.existsSync(url.fileURLToPath(f)),f);links.add(f)}
    if(i===0&&k===0&&process.argv[3])await tab.screenshot({path:process.argv[3]})
    for(const focus of ['full','cut','center','plain','iso']){
     await tab.click('#'+focus)
     assert.equal((await tab.locator('#page').getAttribute('viewBox')).split(' ').filter(x=>Number.isFinite(+x)).length,4)
    }
    await tab.keyboard.press('Escape')
    assert.equal(await tab.locator('#page').getAttribute('viewBox'),'0 0 420 297')
   }
  }
  await tab.setViewportSize({width:390,height:810})
  assert(await tab.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  assert.equal(images.size,11);assert.deepEqual(errors,[]);console.log(images.size,'native previews',links.size,'unique links')
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
