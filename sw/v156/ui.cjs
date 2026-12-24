// Optional local visual QA. Node + Playwright, Microsoft Edge.
const fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert/strict'),{chromium}=require('playwright')
async function inspect(){
 const browser=await chromium.launch({headless:true,executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await browser.newPage({viewport:{width:1480,height:1040}}),trip=[],files=new Set(),pics=new Set()
  p.on('pageerror',e=>trip.push(e.message))
  await p.goto(url.pathToFileURL(path.resolve(process.argv[2],'index.html')).href)
  p.setDefaultTimeout(5000)
  const click=(k,n)=>p.locator('[data-'+k+'="'+n+'"]').click()
  assert.equal(await p.locator('[data-job]').count(),7)
  for(let j=0;j<7;j++){
   await click('job',j)
   for(let i=0;i<3;i++){
    await click('rev',i)
    const [image,links,data,columns]=await p.evaluate(async()=>{const pic=document.querySelector('img');await pic.decode();return [pic.src,Array.from(document.links,a=>a.href),document.body.textContent.split('const d=')[0],document.querySelectorAll('table tr').length]})
    assert(image.endsWith((i===2?'_B_wrong':i?'_B':'_A')+'.png'))
    assert(!data.includes('undefined')&&columns>7)
    for(const f of links){const u=url.fileURLToPath(f);assert(fs.existsSync(u),u);files.add(u)}
    pics.add(image)
   }
  }
  assert.equal(pics.size,21);assert.deepEqual(trip,[])
  await click('job',0);await click('rev',1)
  await p.evaluate(async()=>{window.scrollTo(0,0);await document.querySelector('img').decode()})
  if(process.argv[3])await p.screenshot({path:path.resolve(process.argv[3])})
  await p.setViewportSize({width:390,height:844})
  for(let j=0;j<7;j++){await click('job',j);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))}
  console.log('gallery',pics.size,'previews',files.size,'local links')
 }finally{await browser.close()}
}
inspect().catch(e=>{console.error(e);process.exitCode=1})
