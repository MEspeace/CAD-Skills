// Local and offline inspection of the saved views and every linked file.
const {chromium}=require("playwright"),path=require('path'),url=require('url'),fs=require('fs'),assert=require('assert/strict')
async function test(){
 const root=path.resolve(process.argv[2])
 const b=await chromium.launch({headless:true,executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await b.newPage({viewport:{width:1500,height:1040},deviceScaleFactor:.88})
  const errors=[],images=new Set(),links=new Set()
  p.on('pageerror',e=>errors.push(e.message))
  await p.goto(url.pathToFileURL(path.join(root,'index.html')).href)
  if(process.argv[3])await p.screenshot({path:process.argv[3]})
  for(let i=0;i<await p.locator('option').count();i++){
   await p.selectOption('#choose',''+i)
   for(const name of ['part','detail','section','size','full']){
    await p.locator('#'+name).click()
    const vb=await p.locator('#img').getAttribute('viewBox')
    assert.equal(vb==='0 0 420 297',name==='full')
    assert.equal(vb.split(' ').filter(s=>Number.isFinite(+s)).length,4)
   }
   for(let k=0;k<4;k++){
    await p.locator('[data-r="'+k+'"]').click()
    const [img,files]=await p.evaluate(async()=>{
     const a=new Image();a.src=document.querySelector('#img image').getAttribute('href');await a.decode()
     if(a.naturalWidth<900)throw Error('Invalid preview')
     return [a.src,Array.from(document.links,a=>a.href)]
    })
    assert(!images.has(img));images.add(img)
    for(const f of files)if(f.startsWith('file:')){assert(fs.existsSync(url.fileURLToPath(f)),f);links.add(f)}
   }
  }
  await p.locator('#img').click();const zoom=await p.locator('#img').getAttribute('viewBox')
  assert.notEqual(zoom,'0 0 420 297');await p.locator('[data-r="1"]').click();assert.equal(zoom,await p.locator('#img').getAttribute('viewBox'))
  await p.keyboard.press('Escape');assert.equal(await p.locator('#img').getAttribute('viewBox'),'0 0 420 297')
  await p.setViewportSize({width:390,height:844})
  for(let i=0;i<await p.locator('option').count();i++){await p.selectOption('#choose',''+i);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))}
  assert.deepEqual(errors,[]);console.log(images.size,'previews',links.size,'unique files')
 }finally{await b.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
