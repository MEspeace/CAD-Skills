// Optional interactive gallery QA. Run using a Node environment with Playwright.
const {chromium}=require('playwright'), fs=require('fs'), path=require('path'), url=require('url'), assert=require('assert/strict')
const dir=path.resolve(process.argv[2])
async function main(){
 const browser=await chromium.launch({headless:true,executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try {
  const p=await browser.newPage({viewport:{width:1500,height:1120}}), errors=[]
  p.on('pageerror', e=>errors.push(e.message))
  await p.goto(url.pathToFileURL(path.join(dir,'index.html')).href)
  p.setDefaultTimeout(6000)
  async function click(key,i){await p.locator('[data-'+key+'="'+i+'"]').click()}
  let imgs=new Set(),files=new Set(),jobs=await p.locator('[data-job]').count()
  assert(jobs>0,JSON.stringify(errors))
  for(let i=0;i<jobs;i++){
   await click('job',i)
   const states=await p.locator('[data-state]').count()
   for(let s=0;s<states;s++){
    await click('state',s)
    const pages=await p.locator('[data-page]').count()
    for(let k=0;k<pages;k++){
     await click('page',k)
     const [img,links,title]=await p.evaluate(async()=>{
      const a=new Image();a.src=document.querySelector('#picture image').getAttribute('href');await a.decode()
      if(a.naturalWidth<500)throw Error('Small image')
      return [a.src,Array.from(document.links,x=>x.href),document.querySelector('#title').textContent]
     })
     assert(title.endsWith(s?'_B':'_A'))
     assert(img.includes('/'+title+'/')&&!imgs.has(img),img)
     imgs.add(img)
     for(const f of links){const file=url.fileURLToPath(f);assert(fs.existsSync(file),file);files.add(file)}
    }
   }
  }
  await click('job',0)
  await p.locator('#picture').click()
  const rect=()=>p.locator('#picture').getAttribute('viewBox'),zoom=await rect()
  assert.notEqual(zoom,'0 0 420 297')
  if(await p.locator('[data-state]').count()>1){await click('state',1);assert.equal(zoom,await rect())}
  await p.keyboard.press('Escape')
  assert.equal(await rect(),'0 0 420 297')
  await p.evaluate(()=>window.scrollTo(0,0))
  await p.waitForTimeout(240)
  if(process.argv[3])await p.screenshot({path:path.resolve(process.argv[3])})
  await p.setViewportSize({width:390,height:844})
  for(let i=0;i<jobs;i++){await click('job',i);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),'overflow '+i)}
  assert.deepEqual(errors,[])
  console.log({jobs,previews:imgs.size,files:files.size})
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
