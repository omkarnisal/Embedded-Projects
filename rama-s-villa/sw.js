// Network-first: app always loads the latest web version; cache is offline fallback only.
const CACHE='ramas-villa-v1';
self.addEventListener('install',e=>{self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(clients.claim())});
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  e.respondWith(fetch(e.request).then(r=>{
    const c=r.clone();caches.open(CACHE).then(k=>k.put(e.request,c));return r;
  }).catch(()=>caches.match(e.request)));
});
