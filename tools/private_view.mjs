// Sites Worker. The build embeds only the clean, pre-existing static baseline.
const base = /*V17*/{};
const area = 'assets/cardradar-photo-osaka-nihonbashi.js';
const stores = ['kuro','gotcha','amtaf'].map(s=>'stores/'+s+'.html');
const headers = {
  'Cache-Control':'private, no-store, max-age=0',
  'CDN-Cache-Control':'no-store', 'Referrer-Policy':'no-referrer',
  'Cross-Origin-Resource-Policy':'same-origin','X-Content-Type-Options':'nosniff',
  'Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://pbs.twimg.com; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
};
function check(ok){ if(!ok) throw Error('closed') }
function reply(body,type){return new Response(body,{headers:{...headers,'Content-Type':type}})}
function bytes(s){return Uint8Array.from(atob(s),c=>c.charCodeAt(0))}
async function asset(k){
  check(Object.hasOwn(base,k));
  const [type,data]=base[k];
  return reply(new Response(bytes(data)).body.pipeThrough(new DecompressionStream('gzip')),type)
}
const enc=new TextEncoder();
const hex=bytes=>Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
async function relay(config,path,generation=''){
  check(/^https:\/\/[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev$/.test(config.origin));
  const index=btoa(config.index);
  check(index.length<=4096);
  const stamp=String(Date.now());
  const key=await crypto.subtle.importKey('pkcs8',bytes(config.signingKey),{name:'ECDSA',namedCurve:'P-256'},false,['sign']);
  const sig=await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},key,enc.encode([config.origin,path,stamp,generation,index].join('\n')));
  if(config.report)config.report('NETWORK');
  return fetch(config.origin+path,{redirect:'error',cache:'no-store',headers:{
    Authorization:'Bearer '+hex(sig)+'.'+index,'X-Time':stamp,'X-Generation':generation
  }})
}
async function grant(config){
  const r=await relay(config,'/index');
  if(config.report)config.report(r.status===204?'INDEX':'AUTH_HTTP_'+r.status);
  check(r.status===204);
  const g=JSON.parse(config.index);
  check(Number.isSafeInteger(g.acquired)&&g.acquired<=Date.now()&&/^[a-f0-9]{32}$/.test(g.generation));
  g.end=g.acquired+30*86400000;
  check(Date.now()<g.end && g.images.length===12 && g.details.length===3);
  g.config=config;
  return g
}
async function read(g,entry,limit){
  const [start,n,hash]=entry;
  check(Number.isSafeInteger(start)&&start>0&&Number.isSafeInteger(n)&&n>0&&n<=limit&&start+n<=110*1024**2);
  const range=start+'-'+(start+n-1);
  const path=entry===g.area?'/area':g.images.includes(entry)?'/image'+g.images.indexOf(entry):'/detail'+g.details.indexOf(entry);
  const r=await relay(g.config,path,g.generation);
  if(g.config.report)g.config.report(r.status===206?'RANGE':'READ_HTTP_'+r.status);
  check(r.status===206&&r.headers.get('Content-Range')==='bytes '+range+'/'+g.size&&Number(r.headers.get('Content-Length'))===n&&!r.headers.has('Content-Encoding'));
  if(g.config.report)g.config.report('CONTENT');
  const raw=await r.arrayBuffer();
  check(raw.byteLength===n&&Date.now()<g.end);
  const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',raw));
  const expected=bytes(hash);
  check(expected.length===32 && digest.every((v,i)=>v===expected[i]));
  return raw
}
function parse(src){
  const head='const data=', start=src.indexOf(head)+head.length, end=src.indexOf(';\nconst detail=',start);
  check(start>=head.length&&end>start);
  return [src.slice(0,start),JSON.parse(src.slice(start,end)),src.slice(end)]
}
function combine(src,overlay){
  const [before,a,after]=parse(src), [,b,tail]=parse(overlay);
  const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  check(same(a.media,b.media)&&same(a.timeline.slice(1),b.timeline.slice(3))&&same(a.stores.slice(0,2),b.stores.slice(0,2)));
  const extra=b.stores.slice(2);
  check(extra.length===3 && same(extra.map(s=>'stores/'+s.slug+'.html').sort(),[...stores].sort()));
  a.timeline.unshift(...b.timeline.slice(0,3));a.stores.push(...extra);
  const times=tail.match(/postTimes\.set\("\d+",Date\.parse\("[0-9T.:+Z-]+"\)\);/g);
  check(times?.length===3);
  const anchor='Object.assign(keys,data.media);';
  check(after.includes(anchor));
  return before+JSON.stringify(a)+after.replace(anchor,anchor+times.join(''))
}
function photos(src,g){
  return src.replace(/\/assets\/selected_([a-f0-9]{64})\.jpg/g,(path,hex)=>{
    const index=g.images.findIndex(e=>Array.from(bytes(e[2]),b=>b.toString(16).padStart(2,'0')).join('')===hex);
    if(index<0){check(Object.hasOwn(base,path.slice(1)));return path}
    return '/private-photo/'+index+'.jpg?v='+encodeURIComponent(g.images[index][2].slice(0,16))
  })
}
function region(page){
  // Use the ordinary owner page even if the relay falls back to static data.
  const status=`<script>
  document.addEventListener('DOMContentLoaded',()=>{
    const label=document.createElement('div');
    label.setAttribute('role','status');
    label.style.cssText='text-align:center;background:#eef5ff;color:#183455;font:13px/2 sans-serif';
    document.body.prepend(label);
    const show=s=>label.textContent='接続確認 · '+s;
    show('確認中');
    setTimeout(async()=>{
      const count=()=>new Set(Array.from(document.querySelectorAll('#timelineList img[src^="/private-photo/"]'),i=>i.src)).size;
      if(count()===12){show('新着画像 12件');return}
      const ctrl=new AbortController();
      const timer=setTimeout(()=>ctrl.abort(),12000);
      try{
        const r=await fetch('/private-check.html',{cache:'no-store',redirect:'error',signal:ctrl.signal});
        if(!r.ok){show('CHECK_HTTP_'+r.status);return}
        const code=await r.text();
        show(/^(EXPIRED|MERGED_12 PHOTO_1_OK|(INDEX|AREA|PHOTO)_(LOCAL|NETWORK|INDEX|MERGE|RANGE|CONTENT|(AUTH|READ)_HTTP_[0-9]{3}))$/.test(code)?code+' · 表示 '+count():'CHECK_RESPONSE')
      }catch{show('CHECK_NETWORK')}finally{clearTimeout(timer)}
    },3500)
  },{once:true})
  </script>`;
  return reply(page.replace('</head>',status+'</head>'),'text/html; charset=utf-8')
}
export default {async fetch(req,env){
  try{
    const u=new URL(req.url);
    check(req.method==='GET');
    let k=u.pathname.slice(1)||'index.html';
    if(!k.split('/').pop().includes('.')) k+='.html';
    const regionPage=k==='osaka-nihonbashi.html';
    if(['cross-site','same-site'].includes(req.headers.get('Sec-Fetch-Site'))){
      check((regionPage||k==='private-check.html'||k==='index.html') &&
        req.headers.get('Sec-Fetch-Mode')==='navigate' && req.headers.get('Sec-Fetch-Dest')==='document');
    }
    const img=k.match(/^private-photo\/(\d{1,2})\.jpg$/);
    // Expiry must not disable the original owner-only site. Never serve a
    // protected response or asset on an authentication/configuration failure.
    const config=JSON.parse(env.PRIVATE_VIEW);
    const user=req.headers.get('oai-authenticated-user-id');
    check(user);
    const owner=hex(await crypto.subtle.digest('SHA-256',enc.encode(user)));
    if(config.pair===true){
      if(k==='pair.html')return reply(owner,'text/plain');
      check(k!=='private-live.html' && !k.startsWith('private-photo/'));
      return await asset(k)
    }
    check(config.owner===owner);
    if(k==='private-check.html'){
      // Owner-only, fixed labels. Never return response text or request metadata.
      let stage='LOCAL', part='INDEX';
      config.report=value=>{stage=value};
      try{
        const index=JSON.parse(config.index);
        if(Date.now()>=index.acquired+30*86400000)return reply('EXPIRED','text/plain');
        const g=await grant(config);
        part='AREA';
        const raw=await read(g,g.area,1024**2);
        stage='MERGE';
        const src=await (await asset(area)).text();
        const js=photos(combine(src,new TextDecoder('utf-8',{fatal:true}).decode(raw)),g);
        check(new Set([...js.matchAll(/\/private-photo\/(\d+)\.jpg/g)].map(m=>m[1])).size===12);
        part='PHOTO';
        const image=await read(g,g.images[0],8*1024**2);
        check(new DataView(image).getUint16(0)===0xffd8);
        return reply('MERGED_12 PHOTO_1_OK','text/plain')
      }catch{return reply(part+'_'+stage,'text/plain')}
    }
    if(!img && k!==area && k!=='private-live.html' && !stores.includes(k) &&
       !['osaka-nihonbashi.html','index.html'].includes(k))return await asset(k);
    let g;
    try { g=await grant(config) } catch {
      check(!img && !k.startsWith('private-photo/'));
      if(regionPage)return region(await (await asset(k)).text());
      return await asset(k)
    }
    if(img){
      const entry=g.images[Number(img[1])];
      check(u.searchParams.get('v')===entry[2].slice(0,16));
      const raw=await read(g,entry,8*1024**2);
      check(new DataView(raw).getUint16(0)===0xffd8);
      return reply(raw,'image/jpeg')
    }
    const decode=b=>new TextDecoder('utf-8',{fatal:true}).decode(b);
    if(k==='private-live.html') return reply('active','text/plain');
    if(k===area){
      const source=await (await asset(k)).text();
      const overlay=decode(await read(g,g.area,1024**2));
      return reply(photos(combine(source,overlay),g),'application/javascript; charset=utf-8')
    }
    if(k.endsWith('.html')){
      const idx=stores.indexOf(k);
      let page=idx<0?await (await asset(k)).text():photos(decode(await read(g,g.details[idx],512*1024)),g);
      const ms=Math.min(3600000,g.end-Date.now());
      check(ms>0&&page.includes('</head>'));
      const guard='<script>(()=>{const clear=()=>{document.documentElement.replaceChildren();window.stop()};addEventListener("pagehide",clear);addEventListener("pageshow",e=>{if(e.persisted)location.reload()});const end=Date.now()+'+ms+';setTimeout(()=>location.reload(),'+ms+');document.addEventListener("visibilitychange",async()=>{if(Date.now()>=end)return clear();if(!document.hidden){try{const r=await fetch("/private-live",{cache:"no-store",redirect:"error"});if(!r.ok)clear()}catch{clear()}}})})()</script>';
      page=page.replace('</head>',guard+'</head>');
      return regionPage?region(page):reply(page,'text/html; charset=utf-8')
    }
    return await asset(k)
  }catch{return new Response(null,{status:404,headers})}
}}
