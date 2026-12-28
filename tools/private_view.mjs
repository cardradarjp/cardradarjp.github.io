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
function grant(req,env){
  const g=JSON.parse(env.PRIVATE_VIEW);
  check(g.owner && req.headers.get('oai-authenticated-user-id')===g.owner);
  const u=new URL(g.url), q=u.searchParams, ttl=Number(q.get('X-Amz-Expires'));
  check(u.origin==='https://'+u.hostname && /^[a-f0-9]{32}\.r2\.cloudflarestorage\.com$/.test(u.hostname));
  check(!u.username&&!u.password&&!u.hash&&/^\/[a-z0-9-]+\/cardradar\/verified-lookup\/private-preview\/[a-f0-9]{32}\/overlay\.zip$/.test(u.pathname));
  check(q.get('X-Amz-SignedHeaders')==='host' && q.has('X-Amz-Signature') && ttl>0 && ttl<=3600);
  const t=Date.parse(q.get('X-Amz-Date').replace(/^(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)Z$/,'$1-$2-$3T$4:$5:$6Z'));
  check(Number.isSafeInteger(g.acquired)&&g.acquired<=Date.now()&&t<=Date.now());
  g.end=Math.min(g.acquired+30*86400000,t+ttl*1000);
  check(Date.now()<g.end && g.images.length===12);
  return g
}
async function read(g,entry,limit){
  const [start,n,hash]=entry;
  check(Number.isSafeInteger(start)&&start>0&&Number.isSafeInteger(n)&&n>0&&n<=limit&&start+n<=110*1024**2);
  const range=start+'-'+(start+n-1);
  const r=await fetch(g.url,{redirect:'error',cache:'no-store',headers:{Range:'bytes='+range}});
  check(r.status===206&&r.headers.get('Content-Range')==='bytes '+range+'/'+g.size&&Number(r.headers.get('Content-Length'))===n&&!r.headers.has('Content-Encoding'));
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
    return '/private-photo/'+index+'.jpg'
  })
}
export default {async fetch(req,env){
  try{
    const u=new URL(req.url);
    check(req.method==='GET' && !['cross-site','same-site'].includes(req.headers.get('Sec-Fetch-Site')));
    let k=u.pathname.slice(1)||'index.html';
    if(!k.split('/').pop().includes('.')) k+='.html';
    const img=k.match(/^private-photo\/(\d{1,2})\.jpg$/);
    // Expiry must not disable the original owner-only site. Never serve a
    // protected response or asset on an authentication/configuration failure.
    const config=JSON.parse(env.PRIVATE_VIEW);
    check(config.owner && req.headers.get('oai-authenticated-user-id')===config.owner);
    let g;
    try { g=grant(req,env) } catch {
      check(!img && !k.startsWith('private-photo/'));
      return await asset(k)
    }
    if(img){
      const raw=await read(g,g.images[Number(img[1])],8*1024**2);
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
      const ms=g.end-Date.now();
      check(ms>0&&page.includes('</head>'));
      const guard='<script>(()=>{const clear=()=>{document.documentElement.replaceChildren();window.stop()};addEventListener("pagehide",clear);addEventListener("pageshow",e=>{if(e.persisted)location.reload()});const end=Date.now()+'+ms+';setTimeout(clear,'+ms+');document.addEventListener("visibilitychange",async()=>{if(Date.now()>=end)return clear();if(!document.hidden){try{const r=await fetch("/private-live",{cache:"no-store",redirect:"error"});if(!r.ok)clear()}catch{clear()}}})})()</script>';
      return reply(page.replace('</head>',guard+'</head>'),'text/html; charset=utf-8')
    }
    return await asset(k)
  }catch{return new Response(null,{status:404,headers})}
}}
