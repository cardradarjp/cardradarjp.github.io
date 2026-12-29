// Dedicated Cloudflare account Worker. No public routes to list or mutate objects.
// R2_READ is a bucket-specific Object Read only credential, never the ingest key.
const enc = new TextEncoder();
const hex = bytes => Array.from(new Uint8Array(bytes), x=>x.toString(16).padStart(2,'0')).join('');
function check(ok){if(!ok)throw Error('closed')}
async function mac(secret,message){
  const key=await crypto.subtle.importKey('raw',secret,{name:'HMAC',hash:'SHA-256'},false,['sign']);
  return crypto.subtle.sign('HMAC',key,enc.encode(message))
}
async function r2(config,gen,range){
  const {account,bucket,id,secret}=JSON.parse(config);
  check(/^[0-9a-f]{32}$/.test(account)&&/^[a-z0-9-]{3,63}$/.test(bucket));
  check(/^[a-zA-Z0-9]{16,128}$/.test(id)&&typeof secret==='string'&&secret.length>=32);
  const host=account+'.r2.cloudflarestorage.com';
  const path='/'+bucket+'/cardradar/verified-lookup/private-preview/'+gen+'/overlay.zip';
  const time=new Date().toISOString().replace(/[-:]|\.\d{3}/g,''), day=time.slice(0,8);
  const scope=day+'/auto/s3/aws4_request', payload='UNSIGNED-PAYLOAD';
  const names='host;range;x-amz-content-sha256;x-amz-date';
  const canonical=['GET',path,'','host:'+host,'range:'+range,'x-amz-content-sha256:'+payload,'x-amz-date:'+time,'',names,payload].join('\n');
  const digest=hex(await crypto.subtle.digest('SHA-256',enc.encode(canonical)));
  let key=enc.encode('AWS4'+secret);
  for(const part of scope.split('/'))key=await mac(key,part);
  const sig=hex(await mac(key,['AWS4-HMAC-SHA256',time,scope,digest].join('\n')));
  return fetch('https://'+host+path,{redirect:'error',cache:'no-store',headers:{
    Range:range,'x-amz-content-sha256':payload,'x-amz-date':time,
    Authorization:'AWS4-HMAC-SHA256 Credential='+id+'/'+scope+', SignedHeaders='+names+', Signature='+sig
  }})
}
const headers={'Cache-Control':'private, no-store','CDN-Cache-Control':'no-store','Content-Type':'application/octet-stream'};
export default {async fetch(req,env){
  try{
    const u=new URL(req.url), stamp=req.headers.get('X-Time'), auth=req.headers.get('Authorization')||'';
    check(u.protocol==='https:'&&req.method==='GET'&&!u.search&&/^\/(index|area|detail[0-2]|image(?:[0-9]|1[01]))$/.test(u.pathname));
    check(/^[0-9]{13}$/.test(stamp)&&Math.abs(Date.now()-Number(stamp))<30000);
    const parts=/^Bearer ([0-9a-f]{128})\.([A-Za-z0-9+/=]{1,4096})$/.exec(auth);
    check(parts);
    const [,signature,index]=parts;
    const gen=req.headers.get('X-Generation')||'';
    const verifier=await crypto.subtle.importKey('spki',Uint8Array.from(atob(env.VIEW_PUBLIC_KEY),c=>c.charCodeAt(0)),
      {name:'ECDSA',namedCurve:'P-256'},false,['verify']);
    check(await crypto.subtle.verify({name:'ECDSA',hash:'SHA-256'},verifier,Uint8Array.from(signature.match(/../g),h=>parseInt(h,16)),
      enc.encode([u.origin,u.pathname,stamp,gen,index].join('\n'))));
    const raw=atob(index);
    check(hex(await crypto.subtle.digest('SHA-256',enc.encode(raw)))===env.VIEW_INDEX_SHA256);
    const g=JSON.parse(raw);
    const end=g.acquired+30*86400000;
    check(Number.isSafeInteger(g.acquired)&&g.acquired<=Date.now()&&Date.now()<end);
    check(/^[a-f0-9]{32}$/.test(g.generation)&&g.images.length===12&&g.details.length===3);
    check(Number.isSafeInteger(g.size)&&g.size>0&&g.size<=110*1024**2);
    if(u.pathname==='/index'){
      check(!gen);
      return new Response(null,{status:204,headers})
    }
    check(g.generation===gen);
    const slots=[g.area,...g.details,...g.images];
    const i=['/area',...g.details.map((_,j)=>'/detail'+j),...g.images.map((_,j)=>'/image'+j)].indexOf(u.pathname);
    const [a,n]=slots[i];
    check(Number.isSafeInteger(a)&&a>0&&Number.isSafeInteger(n)&&n>0&&n<=(i>=4?8:1)*1024**2&&a+n<=g.size);
    const range=a+'-'+(a+n-1);
    const r=await r2(env.R2_READ,gen,'bytes='+range);
    check(Date.now()<end&&r.status===206&&!r.headers.has('Content-Encoding')&&Number(r.headers.get('Content-Length'))===n);
    check(r.headers.get('Content-Range')==='bytes '+range+'/'+g.size);
    return new Response(r.body,{status:206,headers:{...headers,'Content-Range':'bytes '+range+'/'+g.size,'Content-Length':String(n)}})
  }catch{return new Response(null,{status:404,headers})}
}}
