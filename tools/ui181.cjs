const {chromium}=require("playwright"),fs=require("fs"),path=require("path"),url=require("url"),assert=require("assert");
(async()=>{
 const root=path.resolve(process.argv[2]),src=fs.readFileSync(path.join(__dirname,"review181.html"),"utf8"),data=JSON.parse(fs.readFileSync(path.join(root,"index.json"),"utf8"));
 fs.writeFileSync(path.join(root,'index.html'),src.replace('/*DATA*/',()=>JSON.stringify(data).replaceAll('</','<\\/')));
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:940}}),errors=[];
  page.on("pageerror",e=>errors.push(e.message));page.on("requestfailed",r=>errors.push(r.url()));
  await page.goto(url.pathToFileURL(path.join(root,'index.html')).href);
  await page.locator('#pic').evaluate(p=>p.decode());
  await page.screenshot({path:path.join(root,'preview.png'),fullPage:true});
  const result=await page.evaluate(async()=>{
    const links=new Set();let prints=0
    for(let mode of [0,1,2]){
      const n=mode===0?data.cases.length:mode===1?data.sw.length:1
      for(let i=0;i<n;i++)for(let j=0;j<(mode===0?4:1);j++){
       show(mode,i,j)
       if(mode!==2){await el('pic').decode();prints++;if(el('pic').naturalWidth<1800)throw Error('blank')}
       if(document.body.innerText.includes('undefined'))throw Error('undefined')
       document.querySelectorAll('a').forEach(a=>{if(a.protocol==='file:')links.add(a.href)})
      }
    }
    show(0,4,1);await el('pic').decode();return {links:Array.from(links),prints}
  })
  for(let link of result.links)assert(fs.existsSync(url.fileURLToPath(link)),link)
  await page.screenshot({path:path.join(root,'fault.png'),fullPage:true})
  await page.setViewportSize({width:390,height:825})
  for(let m=0;m<3;m++)assert(await page.evaluate(m=>{show(m,0);return document.documentElement.scrollWidth<=window.innerWidth+1},m),'small '+m)
  assert.deepStrictEqual(errors,[]);console.log({prints:result.prints,links:result.links.length,errors})
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})
