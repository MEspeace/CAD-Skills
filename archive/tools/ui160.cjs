const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),url=require('url'),assert=require('assert')
;(async()=>{
 const root=path.resolve(process.argv[2])
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'})
 try{
 const page=await browser.newPage({viewport:{width:1344,height:955}}),errors=[]
 page.on('pageerror',e=>errors.push(e.message));page.on('requestfailed',r=>errors.push(r.url()))
 await page.goto(url.pathToFileURL(root+'/index.html').href)
 await page.evaluate(()=>img.decode())
 await page.screenshot({path:root+'/preview.png'})
 await page.click('#reg');await page.click('#stage');await page.screenshot({path:root+'/stations.png'});await page.click('#close');await page.click('#map'); await page.evaluate(()=>img.decode()); await page.click('#map');await page.evaluate(()=>img.decode())
 await page.locator('#spots button').nth(1).click()
 assert(await page.evaluate(()=>zoom>1))
 await page.click('#fit');assert(await page.evaluate(()=>box.scrollHeight<=box.clientHeight+2))
 await page.click('#width')
 const stats=await page.evaluate(async()=>{
 let imgs=0,tables=0,windows=0,registersSeen=0,all=new Set
 for(const o of Array.from(q('case').options)){
    q('case').value=o.value;q('case').onchange()
    await img.decode()
    for(const b of Array.from(q('spots').children)){b.click();if(zoom<=1)throw Error('zoom');windows++}
    if(!q('reg').hidden){q('reg').click();for(const id of ['face','pending','feat']){q(id).click(); if(q('list').querySelectorAll('tr').length<2)throw Error('Empty '+item.id)}
    if(q('list').querySelectorAll('tr').length!==registers[item.id].features.length+1)throw Error('feature refs')
    q('unit').value='in';q('unit').onchange();q('stage').click()
    if(q('list').textContent.includes('NaN'))throw Error('station units')
    let count=q('list').querySelectorAll('button').length
    if(!count)throw Error('No stage link')
    q('list').querySelector('button').click();await img.decode()
    if(pages[index].group!=='S')throw Error('Wrong link')
    q('reg').click();q('trim').click(); if(item.id==='NAT31'&&q('list').querySelectorAll('tr').length!==4)throw Error('Missing trim alert')
    q('close').click();registersSeen++}
    for(const b of Array.from(q('pages').children)){
     b.click();await img.decode();if(img.naturalWidth<800)throw Error(img.src);imgs++
     for(const a of document.links)if(!a.hidden)all.add(a.href)
     if(b.textContent.includes('undefined'))throw Error(b.textContent);if(!q('grid').hidden){q('grid').click();if(!q('tables').querySelector('td'))throw Error(img.src);tables++;q('grid').click()}
    }
 }
 return [imgs,tables,[...all],windows,registersSeen]
 })
 console.log(stats[0],stats[1],stats[2].length,errors.slice(0,2))
 console.log(stats[3],stats[4]);assert(stats[3]===42 && stats[4]===7 && stats[0]===177);assert(!errors.length)
 for(const f of stats[2])assert(fs.existsSync(url.fileURLToPath(f)),f)
 await page.setViewportSize({width:390,height:830});await page.selectOption('#case','NFC163');await page.evaluate(()=>img.decode())
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
