/* Lets Meatware open with no connection. Keep this next to index.html. */
const C='meatware-1';
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.add('./')));self.skipWaiting()});
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);
 if(e.request.method!=='GET'||u.pathname.includes('/api/'))return;
 e.respondWith(fetch(e.request).then(r=>{if(r.ok&&e.request.mode==='navigate'){const k=r.clone();caches.open(C).then(c=>c.put('./',k))}return r})
  .catch(()=>caches.match(e.request.mode==='navigate'?'./':e.request).then(r=>r||Response.error())))});
