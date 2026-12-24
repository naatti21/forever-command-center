"use strict";
const version="fcc-anywhere-0.27.0-4cf9d951b954989f";
const paths=["/","/connected","/connected.js","/drive.js","/connected.css","/simulation.js","/talent-plan.js","/talent-page.js","/talent-trees.json","/gear-model.js","/gear-catalog.json","/spec-guides.json","/research-page.js","/unified.js","/item-hover.js","/anywhere.js","/briefing-model.js","/legacy-model.js","/alts-model.js","/briefing.js",
    "/legacy-planner","/legacy-planner.css","/legacy-planner.js","/flb-export.js","/manifest.webmanifest","/fcc-192.png","/fcc-512.png","/research/manifest.json","/research/research-pack.json",
    "/research/mission-007/candidate.json","/research/builds.json","/research/legacy-dungeons.json","/research/legacy-tree.json","/research/legacy-route.json","/item-icons.jpg","/item-icons.json","/legacy-icons.jpg","/legacy-icons.json","/gear-names.json"];
let allowed=new Set(paths);
self.addEventListener("install",event=>event.waitUntil((async()=>{
    const cache=await caches.open(version);
    const manifest=await fetch("/research/manifest.json",{cache:"no-store"});
    if(!manifest.ok) throw new Error("Research manifest unavailable");
    const payload=await manifest.json();
    allowed=new Set([...paths,...Object.keys(payload.files).map(x=>"/research/"+x)]);
    await cache.addAll([...allowed]);
    // Keep serving the previous complete shell if pre-caching this release fails.
    await self.skipWaiting();
})()));
self.addEventListener("activate",event=>event.waitUntil((async()=>{
    for(const name of await caches.keys()) if(name.startsWith("fcc-anywhere-")&&name!==version) await caches.delete(name);
    await self.clients.claim();
})()));
self.addEventListener("fetch",event=>{
    const url=new URL(event.request.url);
    if(event.request.method!=="GET"||url.origin!==self.location.origin||url.search||url.pathname.startsWith("/api/")) return;
    if(!allowed.has(url.pathname)&&!url.pathname.startsWith("/research/")) return;
    event.respondWith((async()=>{
        const cache=await caches.open(version);
        return await cache.match(url.pathname)??fetch(event.request);
    })());
});
