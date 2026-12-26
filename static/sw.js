const CACHE='aether-shell-v46';
const SHELL=['/','/static/style.css?v=46','/static/composer-premium.css?v=3','/static/welcome.css?v=1','/static/chrome-refinement.css?v=1','/static/android-layout.css?v=2','/static/app-mode.js?v=1','/static/format.js?v=1','/static/app.js?v=33','/static/talk.js?v=1','/static/manifest.webmanifest','/static/aether-icon.svg'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url);
  if(event.request.method!=='GET'||url.origin!==location.origin||url.pathname.startsWith('/api/'))return;
  event.respondWith(fetch(event.request).then(response=>{
    if(response.ok&&SHELL.some(path=>new URL(path,location.origin).pathname===url.pathname)){
      const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));
    }
    return response;
  }).catch(()=>caches.match(event.request).then(response=>response||caches.match('/'))));
});
