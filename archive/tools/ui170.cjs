const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert')
;(async()=>{
 const root=path.resolve(process.argv[2]),dst=process.argv[3]
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try {
  const p=await browser.newPage({viewport:{width:1460,height:1000}}),errors=[]
  p.on('pageerror',e=>errors.push(e.message));p.on('requestfailed',r=>errors.push(r.url()))
  await p.goto(url.pathToFileURL(root+'/index.html').href)
  await p.evaluate(()=>document.querySelector('img').decode())
  await p.screenshot({path:root+'/preview.png',fullPage:true})
  const r=await p.evaluate(async()=>{
    let pages=0,models=0,neg=0,links=new Set()
    function audit(){document.querySelectorAll('a').forEach(a=>{if(a.protocol==='file:')links.add(a.href)})}
    for(const k of regions){
      for(const t of [0,1,2]){
        for(let j=0;j<cases[k][t].pages.length;j++){
          choose(k,t,0,j);await $('paper').decode();if($('paper').naturalWidth<800)throw Error('small '+k);pages++;audit()
        }
        if(t===0)for(let m of [2,3]){choose(k,t,m);await $('paper').decode();if($('notice').hidden)throw Error('negative');neg++;audit()}
        delete $('model').dataset.triangles;choose(k,t,1)
        for(let i=0;i<180&&!$('model').dataset.triangles;i++)await new Promise(ok=>setTimeout(ok,10))
        if(!Number($('model').dataset.triangles))throw Error('model '+k);models++
      }
    }
    choose('CN',0,1)
    return {pages,models,neg,links:[...links]}
  })
  assert.equal(r.pages,95);assert.equal(r.models,21);assert.equal(r.neg,14)
  for(const link of r.links)assert(fs.statSync(url.fileURLToPath(link)).size>5)
  await p.waitForTimeout(250);await p.screenshot({path:dst+'/model.png'})
  await p.mouse.move(440,390);await p.mouse.down();await p.mouse.move(600,500,{steps:4});await p.mouse.up()
  await p.evaluate(async()=>{choose('UK',1,0,8);await $('paper').decode()});await p.screenshot({path:dst+'/strip.png'})
  await p.setViewportSize({width:420,height:890})
  assert(await p.evaluate(()=>document.body.scrollWidth<=425))
  assert.deepStrictEqual(errors,[]);r.links=r.links.length
  console.log(r);fs.writeFileSync(dst+'/ui.json',JSON.stringify(r))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
