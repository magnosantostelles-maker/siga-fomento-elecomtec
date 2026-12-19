const CACHE='siga-fomento-shell-v1';
const SHELL=['/static/manifest.webmanifest','/static/icon-192.png','/static/icon-512.png','/static/helena-assistente.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL)));self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)))));self.clients.claim()});
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(e.request.method!=='GET'||u.origin!==location.origin)return;
 if(u.pathname.startsWith('/api/')||u.pathname==='/export.csv')return;
 if(e.request.mode==='navigate'){e.respondWith(fetch(e.request).catch(()=>new Response('SIGA FOMENTO está temporariamente offline. Conecte-se à internet para continuar.',{status:503,headers:{'Content-Type':'text/plain; charset=utf-8'}})));return;}
 if(u.pathname.startsWith('/static/'))e.respondWith(caches.match(e.request).then(cached=>cached||fetch(e.request)));
});
