// Offline QA with the local Edge executable.
const {chromium}=require('playwright'),assert=require('assert/strict'),fs=require('fs'),path=require('path'),url=require('url')
async function main(){
 const dir=path.resolve(process.argv[2]),b=await chromium.launch({headless:true,executablePath:process.env.EDGE_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
  const p=await b.newPage({viewport:{width:1460,height:1240},deviceScaleFactor:.86})
  p.setDefaultTimeout(5000)
  const failures=[],links=new Set(),seen=new Set(),tests=new Set()
  p.on('pageerror',x=>failures.push(x.message))
  await p.goto(url.pathToFileURL(path.join(dir,'index.html')).href)
  async function frame(){
   const [img,files]=await p.evaluate(async()=>{
    const pic=new Image();pic.src=document.querySelector('#fig image').getAttribute('href');await pic.decode()
    if(pic.naturalWidth<1500)throw Error('preview missing')
    return [pic.src,Array.from(document.links,d=>d.href)]
   })
   for(const f of files)if(f.startsWith('file:')){assert(fs.existsSync(url.fileURLToPath(f)),f);links.add(f)}
   return img
  }
  await frame()
  await p.evaluate(()=>Promise.all(Array.from(document.images,im=>im.decode())))
  if(process.argv[3])await p.screenshot({path:process.argv[3]})
  if(process.argv[4])await p.locator('#qa').screenshot({path:process.argv[4]})
  const click=(name,j)=>p.locator('#'+name+' button').nth(j).click()
  for(let i=0;i<7;i++)for(let j=0;j<2;j++){
    await click('region',i);await click('kind',j)
    const n=await p.locator('#pages button').count()
    for(let k=0;k<n;k++){await click('pages',k);seen.add(await frame())}
    const m=await p.locator('#faultTabs button').count()
    for(let k=0;k<m;k++){
      await click('faultTabs',k)
      const urls=await p.evaluate(async()=>{
       if(document.querySelector('#panels').style.display==='none')return []
       const imgs=Array.from(document.images);await Promise.all(imgs.map(a=>a.decode()));return imgs.map(i=>i.src)
      })
      urls.forEach(q=>tests.add(q))
      assert.equal(await p.locator('#result').textContent(),'已拦截')
    }
  }
  assert.equal(seen.size,51);assert.equal(tests.size,128);assert.deepEqual(failures,[])
  const vb=()=>p.locator('#fig').getAttribute('viewBox')
  await p.locator('#fig').click();assert.notEqual(await vb(),'0 0 420 297')
  await p.keyboard.press('Escape');assert.equal(await vb(),'0 0 420 297')
  await p.setViewportSize({width:390,height:850})
  for(let i=0;i<7;i++){await click('region',i);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth))}
  console.log({sheets:seen.size,crops:tests.size,links:links.size})
 }finally{await b.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
