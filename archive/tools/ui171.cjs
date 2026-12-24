const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert')
;(async()=>{
  const root=path.resolve(process.argv[2]),dst=path.resolve(process.argv[3])
  const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
  try{
    const p=await browser.newPage({viewport:{width:1460,height:1020}}),errors=[]
    p.on('pageerror',e=>errors.push(e.message));p.on('requestfailed',r=>errors.push(r.url()))
    await p.goto(url.pathToFileURL(root+'/index.html').href)
    await p.evaluate(async()=>{show('CN',1);await $('paper').decode()});await p.screenshot({path:root+'/preview.png',fullPage:true})
    let record=await p.evaluate(async()=>{
      let result={pages:0,negative:0,models:0},links=new Set()
      for(let k of regions)for(let i=0;i<2;i++){
        for(let mode of [0,2,1]){
          show(k,i,mode)
          document.querySelectorAll('a').forEach(a=>{if(a.protocol==='file:')links.add(a.href)})
          if(mode===1){
            for(let j=0;j<200&&!$('mesh').dataset.triangles;j++)await new Promise(ok=>setTimeout(ok,10))
            if(!Number($('mesh').dataset.triangles))throw Error('Model '+k)
            result.models++
          }else{
            await $('paper').decode()
            if($('paper').naturalWidth<1700||$('notice').hidden!==(mode===0))throw Error('Sheet '+k)
            if(mode===2)result.negative++;else result.pages++
          }
        }
      }
      result.links=[...links];return result
    })
    assert.equal(record.pages,14);assert.equal(record.models,14);assert.equal(record.negative,14)
    for(const href of record.links)assert(fs.statSync(url.fileURLToPath(href)).size>5)
    await p.screenshot({path:dst+'/three.png',fullPage:true});await p.setViewportSize({width:420,height:900})
    assert(await p.evaluate(()=>document.body.scrollWidth<=424))
    assert.deepStrictEqual(errors,[])
    record.links=record.links.length;console.log(record);fs.writeFileSync(dst+'/ui.json',JSON.stringify(record))
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
