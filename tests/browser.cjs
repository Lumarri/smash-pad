const { chromium } = require('playwright');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const base = 'http://127.0.0.1:8766';
const token = 'browser-test-key';
const headers = {Authorization:`Bearer ${token}`};
const server = spawn(path.join(root,'.venv','Scripts','python.exe'), ['tests/serve_test.py'], {cwd:root,windowsHide:true,stdio:'pipe'});
let serverOutput = '';
server.stderr.on('data', data => serverOutput += data);
const delay = ms => new Promise(resolve => setTimeout(resolve,ms));
async function state() {return (await fetch(base+'/api/status',{headers})).json();}
async function waitFor(predicate, message) {
  for(let i=0;i<70;i++){if(await predicate())return;await delay(50);}
  throw new Error(message);
}
async function buttons(expected) {
  try { await waitFor(async()=>JSON.stringify((await state()).buttons)===JSON.stringify([...expected].sort()),`Expected buttons ${expected}`); }
  catch(error) {throw new Error(error.message+'; actual: '+JSON.stringify(await state()));}
}
async function pointer(page, selector, type, id, relative={x:.5,y:.5}) {
  const box = await page.locator(selector).boundingBox();
  await page.locator(selector).dispatchEvent(type,{pointerId:id,pointerType:'touch',isPrimary:id===1,clientX:box.x+box.width*relative.x,clientY:box.y+box.height*relative.y,bubbles:true,cancelable:true});
}
(async()=>{
  let browser;
  const errors=[];
  try {
    await waitFor(async()=>{try{return (await fetch(base+'/api/bootstrap')).ok;}catch{return false;}},'Test server did not start: '+serverOutput);
    browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true,args:['--no-first-run']});
    const context=await browser.newContext({viewport:{width:844,height:390},hasTouch:true,isMobile:true,deviceScaleFactor:1,userAgent:'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36'});
    const page=await context.newPage();
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',message=>{if(message.type()==='error') errors.push(message.text());});
    await page.goto(base+'/pad#'+token);
    await page.evaluate(()=>{window.touchLog=[];for(const type of ['pointerdown','pointerup','pointercancel','lostpointercapture']) document.addEventListener(type,e=>window.touchLog.push({type,id:e.pointerId,key:e.target.dataset.key||e.target.id}));});
    await waitFor(async()=>(await state()).connected,'Phone did not connect');
    await page.waitForFunction(()=>document.getElementById('pad-status').textContent==='Listo para jugar');

    // Real Chromium multitouch events: direction + attack + jump, independent fingers.
    const cdp=await context.newCDPSession(page);
    const box=await page.locator('#main-stick').boundingBox();
    const a=await page.locator('[data-key="a"]').boundingBox();
    const x=await page.locator('[data-key="x"]').boundingBox();
    const point=(b,x=.5,y=.5,id)=>({x:b.x+b.width*x,y:b.y+b.height*y,id,radiusX:4,radiusY:4,force:1});
    const touches=[point(box,.95,.5,1),point(a,.5,.5,2),point(x,.5,.5,3)];
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:touches});
    await buttons(['right','a','x']);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[touches[1]]});
    await buttons(['right','x']);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await buttons([]);

    // Diagonal, inner movement band, and C stick using real touch positions.
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point(box,.8,.2,4)]});
    await buttons(['right','up']);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[point(box,.7,.5,4)]});
    await buttons(['right']);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]});
    await buttons([]);
    const c=await page.locator('#c-stick').boundingBox();
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point(c,.5,.05,5)]});
    await buttons(['c_up']);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    await buttons([]);

    // Every action button reaches the backend and releases cleanly.
    for(const key of ['a','b','x','y','l','r','z','start']) {
      const b=await page.locator(`[data-key="${key}"]`).boundingBox();
      await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point(b,.5,.5,6)]});
      await buttons([key]);
      await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      await buttons([]);
    }

    // A second phone gets an explicit busy message.
    const second=await context.newPage();
    await second.goto(base+'/pad#'+token);
    await second.getByRole('heading',{name:'Mando ocupado'}).waitFor();
    await second.close();
    await page.bringToFront();

    // Actual WebSocket network failure then automatic reconnect.
    await context.setOffline(true);
    await waitFor(async()=>!(await state()).fresh,'Disconnected controls did not time out');
    await context.setOffline(false);
    await waitFor(async()=>(await state()).fresh,'Phone did not reconnect');

    fs.mkdirSync(path.join(root,'artifacts'),{recursive:true});
    for(const [width,height] of [[844,390],[740,360],[667,320],[393,852]]) {
      await page.setViewportSize({width,height}); await delay(250);
      const geometry=await page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth,height:innerHeight,
        controls:[...document.querySelectorAll('.control-button,.joystick')].map(el=>{const r=el.getBoundingClientRect();return {key:el.dataset.key||el.id,x:r.x,y:r.y,right:r.right,bottom:r.bottom};})}));
      assert.equal(geometry.overflow,false,`Horizontal overflow at ${width}x${height}`);
      for(const control of geometry.controls) assert(control.x>=0&&control.y>=0&&control.right<=width+.5&&control.bottom<=height+.5,`Clipped control ${JSON.stringify(control)} at ${width}x${height}`);
      await page.screenshot({path:path.join(root,`artifacts/pad-${width}x${height}.png`)});
    }
    await page.close();
    await waitFor(async()=>!(await state()).connected,'Closing the page did not disconnect');
    const desktop=await browser.newContext({viewport:{width:1440,height:1100}});
    const dashboard=await desktop.newPage();
    dashboard.on('pageerror',error=>errors.push(error.message));
    dashboard.on('console',message=>{if(message.type()==='error') errors.push(message.text());});
    await dashboard.goto(base+'/');
    await dashboard.waitForFunction(()=>document.getElementById('qr').naturalWidth>0);
    const bootstrap=await (await fetch(base+'/api/bootstrap')).json();
    await dashboard.locator('#emulator-select').selectOption('dolphin');
    await waitFor(async()=>(await state()).emulator==='dolphin','Emulator did not switch to Dolphin');
    await dashboard.waitForFunction(()=>!document.getElementById('emulator-select').disabled&&document.getElementById('setup-cemu').hidden&&!document.getElementById('setup-dolphin').hidden&&document.getElementById('focus-note').textContent.includes('Dolphin'));
    assert.equal(await dashboard.locator('#emulator-select').inputValue(),'dolphin');
    assert((await dashboard.locator('#setup-dolphin').textContent()).includes('DInput/0/Keyboard Mouse'),'Dolphin keyboard profile instructions missing');
    assert.equal(await dashboard.locator('#profile-path').textContent(),`Carpeta de perfiles: ${bootstrap.emulators.dolphin.profilesPath}`);
    assert((await dashboard.locator('#emulator-game').textContent()).includes('Melee'),'Dolphin game guidance missing');
    await dashboard.locator('#toast').waitFor({state:'hidden'});
    await dashboard.screenshot({path:path.join(root,'artifacts/dashboard-dolphin.png'),fullPage:true});
    await dashboard.locator('#emulator-select').selectOption('cemu');
    await waitFor(async()=>(await state()).emulator==='cemu','Emulator did not switch back to Cemu');
    await dashboard.waitForFunction(()=>!document.getElementById('emulator-select').disabled&&!document.getElementById('setup-cemu').hidden&&document.getElementById('setup-dolphin').hidden&&document.getElementById('focus-note').textContent.includes('Cemu'));
    assert((await dashboard.locator('#setup-cemu').textContent()).includes('Wii U GamePad'),'Cemu controller instructions missing');
    assert.equal(await dashboard.locator('#profile-path').textContent(),`Carpeta de perfiles: ${bootstrap.emulators.cemu.profilesPath}`);
    assert.equal(await dashboard.locator('#emulator-game').textContent(),'Super Smash Bros. for Wii U');
    await dashboard.locator('#toast').waitFor({state:'hidden'});
    await dashboard.getByRole('button',{name:'Probar mando'}).click();
    await waitFor(async()=>(await state()).mode==='test','Mode did not switch');
    await dashboard.getByRole('button',{name:'Jugar',exact:true}).click();
    await dashboard.screenshot({path:path.join(root,'artifacts/dashboard.png'),fullPage:true});
    await dashboard.setViewportSize({width:393,height:852});
    assert.equal(await dashboard.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'Dashboard overflow with emulator selector');
    await dashboard.screenshot({path:path.join(root,'artifacts/dashboard-mobile.png'),fullPage:true});
    assert.deepEqual(errors,[],`Browser errors: ${errors.join('; ')}`);
    console.log('PASS: multitouch, all buttons, digital movement, diagonal, C stick, cancellation, exclusive connection, reconnect, 4 phone sizes, dashboard/QR, Cemu/Dolphin selection and profile guidance.');
  } finally {
    if(browser) await browser.close();
    server.kill();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
