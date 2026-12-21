(() => {
  'use strict';
  const area=location.pathname==='/osaka-nihonbashi.html';
  const detail=/^\/stores\/dragonstar-[a-z\d-]+\.html$/.test(location.pathname);
  if(!area&&!detail)return;
  const buybackList=document.querySelector('.store-timeline-list');
  const newTimeline=document.querySelectorAll('.timeline-post[data-cardradar-pilot]');
  if(area){
    document.querySelectorAll('#timelineList .timeline-post[data-brand="dragonstar"]:not([data-cardradar-pilot])').forEach(n=>n.remove());
    for(const g of document.querySelectorAll('.store-group[data-brand="dragonstar"]')){
      const originals=g.querySelectorAll('.store-post-card:not([data-cr-source]):not([data-manual-post="true"])');
      originals.forEach(n=>n.remove());
      const fresh=Array.from(g.querySelectorAll('.store-post-card[data-cr-source]'));
      if(!fresh.length){
        if(!g.querySelector('.store-post-card[data-manual-post="true"]'))g.remove();
        continue;
      }
      const count=list=>new Set(list.map(c=>c.dataset.crSource)).size;
      const shown=count(fresh.filter(c=>c.dataset.rangeDefault==='1'));
      const total=count(fresh);
      const date=fresh[0].querySelector('time')?.textContent
        || g.dataset.defaultMetaHtml?.match(/最新日：[0-9/]{5}/)?.[0]?.slice(4) || '';
      const types=Array.from(new Set(fresh.flatMap(c=>(c.dataset.types||'').split(' ').filter(Boolean))));
      const labels={x_post_single:'シングル',x_post_fixed:'定額',x_post_psa:'PSA',x_post_box:'BOX',x_post_other:'その他'};
      const label=types.map(k=>labels[k]||'').filter(Boolean).join(' / ');
      g.dataset.defaultMeta=[date?'最新日：'+date:'', '表示：'+shown+'件',label].filter(Boolean).join(' / ');
      g.dataset.expandedMeta=['掲載：'+total+'件',label].filter(Boolean).join(' / ');
      delete g.dataset.defaultMetaHtml; delete g.dataset.expandedMetaHtml;
      const more=g.querySelector('.store-expand-button');
      if(more&&total<=shown)more.remove();
      else if(more)more.dataset.moreLabel='さらに表示（+'+(total-shown)+'件）';
    }
    const tlHead=document.querySelector('#timelineView .section-head p');
    if(tlHead&&newTimeline.length)tlHead.textContent='1投稿1カードで表示';
    if(typeof updateStoreRangeVisibility==='function')updateStoreRangeVisibility();
    if(typeof applyFilters==='function')applyFilters();
  } else if (buybackList) {
    buybackList.querySelectorAll('.store-timeline-post:not([data-cardradar-pilot])').forEach(n=>n.remove());
    if(!newTimeline.length) {
      const desc=buybackList.parentElement.querySelector('.section-note');
      if(desc)desc.textContent='現在掲載中の買取投稿はありません。';
    }
  }

  const style=document.createElement('style');
  style.textContent=
    '.cr-below-post[hidden],.cr-source-more[hidden]{display:none!important}'+
    '.cr-below-post{position:relative;margin:.2rem 7px .5rem;padding:.4rem .55rem;text-align:left;overflow-wrap:anywhere;line-height:1.4}'+
    '.cr-below-post .local-text{white-space:pre-wrap;margin:0;color:inherit;line-height:1.45}'+
    '.cr-below-post:not(.cr-source-open) .local-text{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}'+
    '.cr-below-post .local-text a{text-decoration:underline;color:inherit}'+
    '.cr-source-more{margin-top:3px;background:none;border:none;color:inherit;text-decoration:underline;padding:6px 0;min-height:34px;cursor:pointer;font:inherit;font-size:.84rem}';
  document.head.append(style);

  // Keep the photo-first card intact; consolidate the existing attribution and timestamp.
  const headerStyle=document.createElement('style');
  headerStyle.textContent=
    '.cr-compact-head>.cr-pilot-attribution{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px;width:100%;box-sizing:border-box;padding:0;color:inherit}'+
    '.cr-compact-head .cr-pilot-profile{min-width:0;display:flex;align-items:center;gap:6px;text-decoration:none}'+
    '.cr-compact-head .cr-pilot-profile img{width:23px;height:23px;flex:none}'+
    '.cr-compact-head .cr-pilot-name{display:block;min-width:0;line-height:1.22;overflow-wrap:anywhere}'+
    '.cr-compact-head .cr-pilot-name strong{font-size:.81rem}'+
    '.cr-compact-head .cr-pilot-name small{font-size:.69rem;display:block;opacity:.82}'+
    '.cr-compact-head .cr-pilot-time{display:flex;align-items:center;gap:5px;white-space:nowrap;padding:6px 0 6px 4px;font-size:.73rem;text-decoration:none}'+
    '.cr-compact-head .cr-pilot-time img{width:14px;height:14px;flex:none}';
  document.head.append(headerStyle);
  const dateFormat=new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const allSourceCards=Array.from(document.querySelectorAll('.post-body-card[data-cr-source]'));
  const dates=new Map(allSourceCards.map(card=>[card.dataset.crSource,card.querySelector('time')?.getAttribute('datetime')]));
  function compactHeader(head,id){
    const row=head?.querySelector(':scope > .cr-pilot-attribution');
    const profile=row?.querySelector('a:first-child'),x=row?.querySelector('a:last-child');
    const label=profile?.querySelector('span');
    const iso=dates.get(id);
    if(!iso||!profile||!x||profile===x||!label||!x.querySelector('img'))return;
    const stamp=new Date(iso);if(Number.isNaN(stamp.valueOf()))return;
    const when=document.createElement('time');
    when.dateTime=iso;when.textContent=dateFormat.format(stamp);
    profile.classList.add('cr-pilot-profile');
    label.classList.add('cr-pilot-name');
    x.classList.add('cr-pilot-time');
    x.setAttribute('aria-label',when.textContent+'の元投稿をXで開く');
    x.prepend(when);
    head.classList.add('cr-compact-head');
    head.replaceChildren(row);
  }
  for(const post of newTimeline)compactHeader(post.querySelector('.timeline-head'),post.dataset.cardradarPilot);
  if(area)for(const card of document.querySelectorAll('.store-group[data-brand=dragonstar] .store-post-card[data-cr-source]'))
    compactHeader(card.querySelector('.store-post-meta'),card.dataset.crSource);
  for(const rail of document.querySelectorAll('[data-post-photo-rail]')){
    const sourceCards=Array.from(rail.querySelectorAll(':scope > .post-body-card'));
    if(!sourceCards.length)continue;
    const grouped=rail.classList.contains('store-post-carousel');
    const source=new Map();
    for(const card of sourceCards){
      const t=card.querySelector('.local-text'); if(!t)continue;
      source.set(card.dataset.crSource,t);
    }
    sourceCards.forEach(c=>c.remove());
    const old=rail.nextElementSibling;
    if(old?.classList.contains('post-source-shortcut'))old.remove();
    const box=document.createElement('section');
    box.className='cr-below-post';
    box.setAttribute('aria-label','投稿本文');
    box.hidden=true;
    const more=document.createElement('button');
    more.className='cr-source-more';
    more.type='button'; more.textContent='さらに表示'; more.hidden=true;
    more.setAttribute('aria-expanded','false');
    rail.after(box);
    let current,frame=0;
    const shown=()=>Array.from(rail.children).filter(x=>x.getClientRects().length&&x.dataset.crSource);
    function setOpen(open){
      box.classList.toggle('cr-source-open',open);
      more.setAttribute('aria-expanded',String(open));
      more.textContent=open?'折りたたむ':'さらに表示';
    }
    function sync(){
      frame=0;
      if(!rail.clientWidth)return;
      let id=source.keys().next().value;
      if(grouped){
        const start=rail.getBoundingClientRect().left;
        const first=shown().reduce((best,el)=>{
          const d=Math.abs(el.getBoundingClientRect().left-start);
          return !best||d<best.d?{el,d}:best;
        },null);
        id=first?.el.dataset.crSource;
      }
      const text=source.get(id);
      if(!text){box.hidden=true;return;}
      box.hidden=false;
      if(current!==id){
        current=id;
        setOpen(false);
        box.replaceChildren(text,more);
        more.setAttribute('aria-controls',text.id);
      }
      if(!box.classList.contains('cr-source-open'))more.hidden=text.scrollHeight<=text.clientHeight+1;
    }
    function schedule(){if(!frame)frame=requestAnimationFrame(sync);}
    more.addEventListener('click',()=>{setOpen(!box.classList.contains('cr-source-open'));schedule();});
    if(grouped)rail.addEventListener('scroll',schedule,{passive:true});
    if('ResizeObserver' in window)new ResizeObserver(schedule).observe(rail);
    if(grouped)new MutationObserver(schedule).observe(rail,{subtree:true,attributes:true,attributeFilter:['class','hidden']});
    for(const name of ['timelineViewButton','storeViewButton'])document.getElementById(name)?.addEventListener('click',schedule);
    sync();
  }
})();
// Offer more views through one selector; crops use the original image directly.
(() => {
  'use strict';
  const area=location.pathname==='/osaka-nihonbashi.html';
  if(!area&&!/^\/stores\/dragonstar-[a-z\d-]+\.html$/.test(location.pathname))return;
  const definitions=[
    ['side2','左右に2分割',2,1],
    ['stack2','上下に2分割',1,2],
    ['side3','左右に3分割',3,1],
    ['stack3','上下に3分割',1,3],
    ['quad','2列×2段（4分割）',2,2],
    ['six','3列×2段（6分割）',3,2],
    ['eight','4列×2段（8分割）',4,2]
  ];
  const byMode=new Map(definitions.map(x=>[x[0],x]));
  const states=new WeakMap();
  function getTiles(cols,rows){
    return Array.from({length:cols*rows},(_,n)=>{
      const x=n%cols,y=Math.floor(n/cols);
      return {x:cols===1?50:x/(cols-1)*100, y:rows===1?50:y/(rows-1)*100};
    });
  }
  function apply(target,img,mode){
    const before=states.get(target);
    if(mode==='auto'||!img){
      before?.rail?.remove();states.delete(target);
      target.classList.remove('cr-grid-original','cr-grid-active');return;
    }
    if(mode==='original'){
      before?.rail?.remove();states.delete(target);
      target.classList.remove('cr-grid-active');target.classList.add('cr-grid-original');return;
    }
    const kind=byMode.get(mode);
    const width=img.naturalWidth||Number(img.getAttribute('width'));
    const height=img.naturalHeight||Number(img.getAttribute('height'));
    if(!kind||!(width>0)||!(height>0))return;
    const [,_name,cols,rows]=kind;
    let uri=img.currentSrc||img.src;
    if(typeof getHighResImageUrl==='function')uri=getHighResImageUrl(uri)||uri;
    let u;
    try{u=new URL(uri,location.href);}catch{return;}
    if(u.protocol!=='https:'||u.hostname!=='pbs.twimg.com'||!u.pathname.startsWith('/media/'))return;
    if(before?.mode===mode&&before?.src===u.href)return;
    const rail=document.createElement('div');
    rail.className='cr-grid-tiles';
    rail.tabIndex=0;
    rail.setAttribute('role','group');
    rail.setAttribute('aria-label',_name+'。横に送ると次の部分が見られます');
    const ratio=width*rows/(height*cols);
    const pts=getTiles(cols,rows);
    for(const [idx,pos] of pts.entries()){
      const part=document.createElement('div');
      part.className='cr-grid-part';
      part.style.setProperty('--cr-tile-ratio',String(ratio));
      const crop=document.createElement('div');
      crop.className='cr-grid-crop';
      crop.style.backgroundImage='url('+JSON.stringify(u.href)+')';
      crop.style.backgroundSize=(cols*100)+'% '+(rows*100)+'%';
      crop.style.backgroundPosition=pos.x+'% '+pos.y+'%';
      crop.setAttribute('role','img');
      const alt='分割 '+(idx+1)+' / '+pts.length;
      crop.setAttribute('aria-label',alt);
      const count=document.createElement('span');count.className='cr-grid-num';count.textContent=alt;
      part.append(crop,count);
      rail.append(part);
    }
    rail.addEventListener('click',e=>e.stopPropagation());
    before?.rail?.remove();
    target.classList.remove('cr-grid-original');
    target.classList.add('cr-grid-active');
    img.after(rail);
    states.set(target,{src:u.href,mode,rail});
  }
  const style=document.createElement('style');
  style.textContent=`
    .cr-grid-field{display:flex;align-items:center;justify-content:center;gap:.5rem;margin:.4rem auto .5rem;font-size:.86rem}
    .cr-grid-field select{font:inherit;min-height:36px;max-width:70%;color:#edf4fb;background:#1d252d;border:1px solid #627283;border-radius:7px;padding:3px 8px;color-scheme:dark}
    .modal-image-wrap.cr-grid-controls>.landscape-mode-switch,.modal-image-wrap.cr-grid-controls>.landscape-hint{display:none!important}
    .cr-grid-original>.modal-image{display:block!important;width:auto!important;max-width:100%!important;height:auto!important;max-height:68vh!important;margin-inline:auto}
    .cr-grid-active{display:block!important;overflow:hidden!important;width:100%!important;min-width:0!important;max-width:100%!important;box-sizing:border-box;--cr-grid-h:min(54vh,500px)}
    .cr-grid-active>img,.cr-grid-active>.landscape-split,.cr-grid-active>.landscape-mode-switch,.cr-grid-active>.landscape-hint,.cr-grid-active>.scroll-progress{display:none!important}
    #storeView .store-group[data-brand="dragonstar"] .store-table-slice-card[data-store-table-slice-for]{display:none!important}
    #storeView .store-post-image[data-cr-split-owner] > .landscape-split,
    #storeView .store-post-image[data-cr-split-owner] > .landscape-mode-switch,
    #timelineModalImageWrap:is(.cr-grid-active,.cr-grid-original) > .landscape-split,
    #modalImageWrap:is(.cr-grid-active,.cr-grid-original) > .landscape-split{display:none!important}
    .cr-grid-tiles{display:grid;grid-auto-flow:column;grid-auto-columns:100%;align-items:stretch;gap:8px;width:100%;max-width:100%;min-width:0;height:var(--cr-grid-h);padding:4px 5px 8px;box-sizing:border-box;overflow-x:auto;overflow-y:hidden;overscroll-behavior-x:contain;scroll-snap-type:x mandatory;scroll-padding-inline:5px;-webkit-overflow-scrolling:touch}
    .cr-grid-part{display:flex;flex-direction:column;align-items:center;justify-content:center;min-width:0;max-width:100%;overflow:hidden;scroll-snap-align:start;scroll-snap-stop:always;text-align:center}
    .cr-grid-crop{aspect-ratio:var(--cr-tile-ratio);width:min(100%,calc((var(--cr-grid-h) - 32px) * var(--cr-tile-ratio)));max-height:calc(var(--cr-grid-h) - 32px);flex:none;background-repeat:no-repeat;background-color:#111923}
    .cr-grid-num{display:block;margin-top:2px;font-size:.74rem;line-height:1.2;color:inherit}
    #storeView .store-post-image.cr-grid-active{--cr-grid-h:min(50vh,400px);width:100%!important;min-width:0!important;max-width:100%!important;max-height:none!important;height:auto!important}
  `;
  document.head.append(style);

  // Single shared menu in the image viewer, not controls on each timeline photo.
  const modal=document.getElementById(area?'timelineModalImageWrap':'modalImageWrap');
  const modalImage=modal?.querySelector(':scope > .modal-image');
  if(modalImage&&!modal.classList.contains('cr-grid-controls')){
    modal.classList.add('cr-grid-controls');
    const label=document.createElement('label');label.className='cr-grid-field';label.textContent='分割';
    const select=document.createElement('select');
    select.setAttribute('aria-label','画像の分割');
    select.add(new Option('自動','auto'));select.add(new Option('元画像','original'));
    for(const [mode,name] of definitions)select.add(new Option(name,mode));
    label.append(select);modal.before(label);
    const render=()=>apply(modal,modalImage,select.value);
    select.addEventListener('change',render);
    modalImage.addEventListener('load',render);
    new MutationObserver(()=>{if(modalImage.complete)render();}).observe(modalImage,{attributes:true,attributeFilter:['src']});
  }

  // Prevent older split code from leaving a second strip or extra cards.
  const owners=new Set();
  const cleanLegacy=target=>{
    target.dataset.storeTableMode='original';
    target.classList.remove('is-landscape','landscape-mode-original','landscape-mode-half','landscape-mode-quarter','landscape-mode-table');
    for(const elem of target.querySelectorAll(':scope > .landscape-split, :scope > .landscape-mode-switch'))elem.remove();
  };
  const cleanupGroup=group=>{
    group.querySelectorAll('.store-table-slice-card[data-store-table-slice-for]').forEach(n=>n.remove());
    group.querySelectorAll('.store-post-image[data-cr-split-owner]').forEach(cleanLegacy);
  };
  // Add missing choices to the existing Dragon Star store dropdowns.
  if(area)for(const pick of document.querySelectorAll('.store-group[data-brand="dragonstar"] .store-split-picker select')){
    const item=pick.closest('.store-image-item');
    const target=item?.querySelector('.store-post-image');
    const img=target?.querySelector(':scope > img');
    if(!img||pick.dataset.crGridReady==='1')continue;
    pick.dataset.crGridReady='1';
    pick.removeAttribute('onchange');
    target.dataset.crSplitOwner='1';
    const group=pick.closest('.store-group[data-brand="dragonstar"]');
    if(group)owners.add(group);
    cleanLegacy(target);
    const labels={row3:'side3',grid2x2:'quad',grid3x2:'six'};
    for(const option of pick.options){if(labels[option.value])option.textContent=byMode.get(labels[option.value])[1];}
    for(const mode of ['side2','stack2','stack3','eight'])pick.add(new Option(byMode.get(mode)[1],'cr-'+mode));
    const selected=pick.value;
    const order=['original','cr-side2','cr-stack2','row3','cr-stack3','grid2x2','grid3x2','cr-eight'];
    for(const key of order){const option=Array.from(pick.options).find(o=>o.value===key);if(option)pick.add(option);}
    pick.value=selected;
    // Route the old and new split modes through the same contained rail.
    const storeMode=()=>pick.value==='original'?'auto':(labels[pick.value]||pick.value.replace(/^cr-/,''));
    pick.addEventListener('change',event=>{
      event.stopImmediatePropagation();event.stopPropagation();
      cleanLegacy(target);
      apply(target,img,storeMode());
    },true);
    img.addEventListener('load',()=>{cleanLegacy(target);if(pick.value!=='original')apply(target,img,storeMode());});
  }
  for(const group of owners){
    cleanupGroup(group);
    const watch=new MutationObserver(changes=>{
      for(const change of changes){
        if(Array.from(change.addedNodes).some(n=>n.nodeType===1&&(n.matches('.store-table-slice-card,.landscape-split,.landscape-mode-switch')||n.querySelector('.store-table-slice-card,.landscape-split,.landscape-mode-switch')))){
          cleanupGroup(group);
          break;
        }
      }
    });
    watch.observe(group.querySelector('.store-post-carousel')||group,{childList:true,subtree:true});
  }
})();
