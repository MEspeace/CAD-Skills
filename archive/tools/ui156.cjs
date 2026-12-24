// Validate the offline comparison, every drawing mode, links and mobile layout.
const {chromium}=require('playwright'), fs=require('fs'), path=require('path'),url=require('url'),assert=require('assert/strict')
async function run(){
 const dir=path.resolve(process.argv[2])
 const b=await chromium.launch({headless:true,executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await b.newPage({viewport:{width:1460,height:1180},deviceScaleFactor:0.92})
  const errors=[],previews=new Set(),links=new Set()
  p.on('pageerror',e=>errors.push(e.message))
  await p.goto(url.pathToFileURL(path.join(dir,'index.html')).href)
  await p.evaluate(async()=>Promise.all(Array.from(document.images,x=>x.decode())))
  if(process.argv[3])await p.screenshot({path:process.argv[3]})
  if(process.argv[4])await p.locator('main>section').screenshot({path:process.argv[4]})
  const count=await p.locator('option').count()
  assert.equal(count,15)
  for(let i=0;i<count;i++){
    await p.selectOption('select',''+i)
    const pages=await p.locator('[data-page]').count()
    for(let j=1;j<=pages;j++){
     await p.locator('[data-page="'+j+'"]').click()
     const [src,files]=await p.evaluate(async()=>{
      const img=new Image();img.src=document.querySelector('#fig image').getAttribute('href');await img.decode()
      if(img.naturalWidth<1000)throw Error('small')
      return [img.src,Array.from(document.links,x=>x.href)]
     })
     assert(!previews.has(src));previews.add(src)
     for(const f of files)if(f.startsWith('file:')){assert(fs.existsSync(url.fileURLToPath(f)),f);links.add(f)}
    }
  }
  assert.equal(previews.size,34)
  const vb=()=>p.locator('#fig').getAttribute('viewBox')
  await p.locator('#fig').click();assert.notEqual(await vb(),'0 0 420 297')
  await p.keyboard.press('Escape');assert.equal(await vb(),'0 0 420 297')
  await p.setViewportSize({width:390,height:844})
  for(let i=0;i<count;i++){await p.selectOption('select',''+i);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))}
  assert.deepEqual(errors,[])
  console.log({count,previews:previews.size,links:links.size})
 }finally{await b.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
