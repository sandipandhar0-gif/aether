const CACHE='aether-shell-v122';
const SHELL=['/','/static/style.css?v=47','/static/composer-premium.css?v=3','/static/welcome.css?v=1','/static/chrome-refinement.css?v=1','/static/android-layout.css?v=3','/static/app-mode.js?v=1','/static/format.js?v=2','/static/wake.js?v=1','/static/app.js?v=43','/static/talk.js?v=1','/static/jarvis.js?v=3','/static/orb.js?v=2','/static/orb.css?v=1','/static/manifest.webmanifest','/static/aether-icon.svg'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url);
  if(event.request.method!=='GET'||url.origin!==location.origin||url.pathname.startsWith('/api/')||url.pathname==='/healthz')return;
  if(event.request.mode==='navigate'){
    // Open the saved page if the server takes over 4 seconds (it may be asleep).
    const network=fetch(event.request).then(response=>{
      if(response.ok&&url.pathname==='/'&&response.headers.get('x-frame-options')){
        const copy=response.clone();caches.open(CACHE).then(cache=>cache.put('/',copy));
      }
      return response;
    });
    const saved=()=>caches.match('/').then(page=>page||network);
    const slow=new Promise(done=>setTimeout(done,4000)).then(saved);
    event.waitUntil(network.catch(()=>{}));
    event.respondWith(Promise.race([network.then(r=>r.ok?r:saved(),saved),slow]));
    return;
  }
  event.respondWith(fetch(event.request).then(response=>{
    if(response.ok&&SHELL.some(path=>new URL(path,location.origin).pathname===url.pathname)){
      const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));
    }
    return response;
  }).catch(()=>caches.match(event.request).then(response=>response||caches.match('/'))));
});
