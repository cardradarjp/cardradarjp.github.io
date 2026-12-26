(() => {
  'use strict';
  const area=['/osaka-nihonbashi.html', '/osaka-nihonbashi'].includes(location.pathname);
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
    '.cr-post-info[hidden],.cr-source-more[hidden]{display:none!important}'+
    '.cr-post-info{position:relative;margin:.2rem 7px .5rem;padding:.4rem .55rem;text-align:left;overflow-wrap:anywhere;line-height:1.4}'+
    '.cr-post-info .local-text{white-space:pre-wrap;margin:0;color:inherit;line-height:1.45}'+
    '.cr-post-info:not(.cr-source-open) .local-text{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}'+
    '.cr-post-info .local-text a{text-decoration:underline;color:inherit}'+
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
  headerStyle.textContent+='.cr-store-source-head{margin-bottom:.3rem}';
  document.head.append(headerStyle);
  const dates=new Map(Array.from(document.querySelectorAll('.post-body-card[data-cr-source]'),
    card=>[card.dataset.crSource,card.querySelector('time')?.getAttribute('datetime')]));
  const clocks=new Map();
  const jst=new Intl.DateTimeFormat('ja-JP',{timeZone:'Asia/Tokyo',year:'numeric',month:'2-digit',
    day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  function postedLabel(ms,now){
    if(!Number.isFinite(ms))return '日時不明';
    const minutes=Math.floor((now-ms)/60000);
    if(minutes>=0&&minutes<60)return minutes ? minutes+'分前' : 'たった今';
    if(minutes>=60&&minutes<1440)return Math.floor(minutes/60)+'時間前';
    const stamp=jst.format(ms);
    return stamp.slice(0,4)===jst.format(now).slice(0,4)?stamp.slice(5):stamp;
  }
  function refreshTimes(){
    const now=Date.now();
    for(const [node,ms] of clocks){
      const label=postedLabel(ms,now);
      if(node.textContent!==label)node.textContent=label;
    }
  }
  function openPost(event){
    if(event.target.closest('a,button,select,.cr-post-counter')||
       event.defaultPrevented||!window.getSelection()?.isCollapsed)return;
    const section=event.currentTarget;
    if(section.matches('.cr-post-info')&&event.target.closest('.cr-compact-head'))return;
    const post=section.closest('.timeline-post')||section;
    post.querySelector('.cr-pilot-time')?.click();
  }
  // Preserve the stored markup and links, including any display URLs.
  function linkText(text){
    const walker=document.createTreeWalker(text,NodeFilter.SHOW_TEXT);
    const nodes=[];
    while(walker.nextNode())if(!walker.currentNode.parentElement.closest('a'))nodes.push(walker.currentNode);
    for(const node of nodes){
      const value=node.data;
      const parts=[];
      let offset=0;
      for(const m of value.matchAll(/https?:\/\/[^\s<>"「」]+|[＠@][A-Za-z0-9_]{1,15}(?![A-Za-z0-9_])|[#＃][\p{L}\p{M}\p{N}_]+/gu)){
        const token=m[0];
        const mention=/^[@＠]/.test(token);
        if(mention&&m.index&&/[\w.]/.test(value[m.index-1]))continue;
        const a=document.createElement('a');
        a.textContent=token;
        a.href=token.startsWith('http')?token:mention?
          'https://x.com/'+token.slice(1):'https://x.com/search?q='+encodeURIComponent('#'+token.slice(1));
        parts.push(value.slice(offset,m.index),a);
        offset=m.index+token.length;
      }
      if(offset)node.replaceWith(...parts,value.slice(offset));
    }
  }
  function compactHeader(head,id){
    const row=head?.querySelector(':scope > .cr-pilot-attribution');
    const profile=row?.querySelector('a:first-child'),x=row?.querySelector('a:last-child');
    const label=profile?.querySelector('span');
    const iso=dates.get(id);
    if(!profile||!x||profile===x||!label)return;
    const ms=Date.parse(iso);
    const when=document.createElement('time');
    if(Number.isFinite(ms)){
      when.dateTime=iso;
      if(area)postTimes.set(id,ms);
    }
    clocks.set(when,ms);
    profile.classList.add('cr-pilot-profile');
    label.classList.add('cr-pilot-name');
    x.classList.add('cr-pilot-time');
    x.textContent='Xで見る ↗';
    x.setAttribute('aria-label','元投稿をXで見る（別タブ）');
    x.target='_blank';
    x.rel='noopener noreferrer';
    if(area){
      const logo=new Image(22,22);
      logo.src='/assets/x-logo-white.png';
      logo.alt='X';
      logo.className='cr-x-logo';
      const links=document.createElement('div');
      links.className='cr-post-links';
      const stamp=x.cloneNode(false);
      stamp.removeAttribute('aria-label');
      stamp.className='cr-stamp';
      stamp.append(when);
      links.append(stamp,x);
      row.replaceChildren(profile,logo,links);
      head.addEventListener('click',openPost);
    }else row.replaceChildren(profile,when,x);
    head.classList.add('cr-compact-head');
    head.replaceChildren(row);
  }
  for(const post of newTimeline)compactHeader(post.querySelector('.timeline-head'),post.dataset.cardradarPilot);
  // Use the reviewed single-line photo metadata. Show X attribution once with
  // the active post above the grouped photos.
  const storeHeaders=new Map();
  if(area)for(const card of document.querySelectorAll('.store-group[data-brand=dragonstar] .store-post-card[data-cr-source]')){
    const meta=card.querySelector('.store-post-meta');
    const row=meta?.querySelector(':scope > .cr-pilot-attribution');
    if(!row)continue;
    row.remove();
    if(storeHeaders.has(card.dataset.crSource))continue;
    const holder=document.createElement('div');
    holder.className='cr-store-source-head';
    holder.append(row);
    compactHeader(holder,card.dataset.crSource);
    storeHeaders.set(card.dataset.crSource,holder);
  }
  refreshTimes();
  setInterval(refreshTimes,60000);
  window.addEventListener('pageshow',refreshTimes);
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden)refreshTimes();
  });
  for(const rail of document.querySelectorAll('[data-post-photo-rail]')){
    const sourceCards=Array.from(rail.querySelectorAll(':scope > .post-body-card'));
    if(!sourceCards.length)continue;
    const grouped=rail.classList.contains('store-post-carousel');
    const source=new Map();
    for(const card of sourceCards){
      const t=card.querySelector('.local-text'); if(!t)continue;
      if(area)linkText(t);
      source.set(card.dataset.crSource,t);
    }
    sourceCards.forEach(c=>c.remove());
    const old=rail.nextElementSibling;
    if(old?.classList.contains('post-source-shortcut'))old.remove();
    const box=document.createElement('section');
    box.className='cr-post-info';
    box.setAttribute('aria-label','投稿本文');
    box.hidden=true;
    const more=document.createElement('button');
    more.className='cr-source-more';
    more.type='button'; more.textContent='さらに表示'; more.hidden=true;
    more.setAttribute('aria-expanded','false');
    if(area){
      rail.before(box);
      box.addEventListener('click',openPost);
    }
    else rail.after(box);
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
        box.dataset.crSource=id;
        current=id;
        setOpen(false);
        const header=grouped?storeHeaders.get(id):null;
        if(header){
          const group=rail.closest('.store-group');
          const count=group.querySelector('.cr-post-counter');
          if(count)header.querySelector('.cr-post-links').append(count);
          group.classList.add('cr-has-author');
        }
        box.replaceChildren(...(header?[header,text,more]:[text,more]));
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

// Restore the separately reviewed photo geometry. Post captions remain below the photo.
(() => {
  'use strict';
  const area=['/osaka-nihonbashi.html', '/osaka-nihonbashi'].includes(location.pathname);
  const detail=/^\/stores\/dragonstar-(?:nihonbashi-[23])\.html$/.test(location.pathname);
  if(!area&&!detail)return;
  const railCss=document.createElement('style');
  railCss.textContent="/* Match the original store card sizing; let the next slide's edge peek through. */\n@media (max-width: 600px) {\n  .timeline-images.post-photo-rail > .timeline-image {\n    flex-basis:min(86vw, 430px, calc(100% - 12px));\n    width:min(86vw, 430px, calc(100% - 12px));\n    max-width:min(86vw, 430px, calc(100% - 12px));\n  }\n  #timelineView .timeline-list,\n  .store-timeline-list { min-width:0; grid-template-columns:minmax(0,1fr); }\n  .post-with-source-rail .timeline-image > img {\n    width:100%; height:auto; box-sizing:border-box; object-fit:contain;\n  }\n}\n\n@media (max-width: 600px) {\n  /* Preserve the 86vw look but also leave a glimpse in narrower containers. */\n  #storeView .store-group[data-brand=\"dragonstar\"] .store-post-card {\n    flex-basis:min(86vw, 430px, calc(100% - 5px)) !important;\n    width:min(86vw, 430px, calc(100% - 5px)) !important;\n    min-width:min(86vw, 430px, calc(100% - 5px)) !important;\n    max-width:min(86vw, 430px, calc(100% - 5px)) !important;\n  }\n}\n\n@media (max-width: 600px) {\n  /* Fill the existing card, not the viewport. Keep the full image in its own ratio. */\n  #storeView .store-group[data-brand=\"dragonstar\"] .store-post-image:not(.is-landscape),\n  #storeView .store-group[data-brand=\"dragonstar\"] .store-post-image.is-landscape.landscape-mode-original {\n    width:100% !important;\n    box-sizing:border-box;\n  }\n  #storeView .store-group[data-brand=\"dragonstar\"] .store-post-image:not(.is-landscape) > img,\n  #storeView .store-group[data-brand=\"dragonstar\"] .store-post-image.is-landscape.landscape-mode-original > img {\n    flex:0 0 auto;\n    width:100%;\n    height:auto;\n    max-height:none;\n    box-sizing:border-box;\n  }\n}\n\n/* Give the verified composite one buy list per slide without stretching it. */\n#storeView .store-group[data-brand=\"dragonstar\"] .store-post-image.landscape-mode-table:has(:is(.table-split-mode-grid4x2,.table-split-mode-grid2x1)) {\n  height:auto;\n}\n#storeView .store-group[data-brand=\"dragonstar\"] .store-post-image.landscape-mode-table :is(.table-split-mode-grid4x2,.table-split-mode-grid2x1) {\n  height:auto;\n}\n#storeView .store-group[data-brand=\"dragonstar\"] .store-post-image.landscape-mode-table :is(.table-split-mode-grid4x2,.table-split-mode-grid2x1) .table-split-frame {\n  flex:0 0 auto;\n  min-height:0;\n  height:auto;\n}\n\n#storeView .store-group[data-brand=\"dragonstar\"] .store-image-controls.store-split-picker {\n  display:grid;\n  grid-template-columns:auto minmax(0,1fr);\n  align-items:center;\n  gap:10px;\n  margin-inline:6px;\n  font-size:.875rem;\n  color:#d8d6cb;\n}\n.store-group[data-brand=\"dragonstar\"] .store-split-picker select {\n  appearance:none;\n  width:100%;\n  min-height:38px;\n  padding:.35rem 2rem .35rem .7rem;\n  border:1px solid rgba(232,228,210,.36);\n  border-radius:8px;\n  background:linear-gradient(45deg,transparent 50%,#d8d6cb 50%) calc(100% - 15px) 50%/5px 5px no-repeat,\n    linear-gradient(135deg,#d8d6cb 50%,transparent 50%) calc(100% - 10px) 50%/5px 5px no-repeat,#111212;\n  color:#f3f1e8;\n  font:inherit;\n  font-size:1rem;\n  color-scheme:dark;\n  cursor:pointer;\n}\n.store-group[data-brand=\"dragonstar\"] .store-split-picker select:focus-visible {outline:2px solid #c2e7fd;outline-offset:2px}\n\n.modal-toolbar {display:flex;align-items:center;justify-content:space-between;gap:8px}\n.modal-zoom-toggle {\n  min-height:44px;padding:.35rem .75rem;border:1px solid #6d7379;\n  border-radius:8px;background:#23282f;color:#f1f5f9;font:inherit;cursor:pointer;\n}\n.modal-zoom-toggle[hidden]{display:none}\n.modal.tapped-photo-viewer .modal-image-wrap {\n  max-height: min(70svh, 920px);\n  overscroll-behavior:contain;\n  touch-action:pan-x pan-y pinch-zoom;\n}\n.modal.tapped-photo-viewer .modal-image-wrap > .modal-image {\n  display:block !important;width:100%;max-width:none;height:auto;object-fit:contain;\n}\n.modal.tapped-photo-viewer .modal-image-wrap > :is(.landscape-split,.landscape-mode-switch,.landscape-hint) {\n  display:none !important;\n}\n.modal.tapped-photo-viewer.tapped-photo-zoomed .modal-image-wrap > .modal-image {width:200%}\n@media(max-width:600px){\n  .modal.tapped-photo-viewer{padding:8px}\n  .modal.tapped-photo-viewer .modal-inner{padding:8px}\n}\n\n.post-body-card[hidden], .post-source-shortcut button[hidden] {display:none !important}\n.post-source-shortcut:has(button[hidden]) {display:none}\n.cr-offline-pilot {margin:12px auto;padding:.6rem .9rem;border:1px solid #84673a;border-radius:8px;background:#211a0e;color:#fff2d5;font-size:.9375rem}\n\n.offline-fixture-viewer :is(#timelineModalTweetLink,#modalTweetLink,button[onclick=\"loadTweetEmbed()\"]){display:none !important}\n";
  document.head.append(railCss);
  if(!area)return;
  function getStableLandscapeMetrics(img){
    const width=img.naturalWidth||Number(img.getAttribute('width'));
    const height=img.naturalHeight||Number(img.getAttribute('height'));
    return {ratio:width>0&&height>0?width/height:1,
      sourceUrl:(typeof getHighResImageUrl==='function'?getHighResImageUrl(img.getAttribute('src')):null)||img.getAttribute('src')};
  }
  let nextRefresh=0;
  function notifyRail(){
    if(nextRefresh)return;
    nextRefresh=requestAnimationFrame(()=>{
      nextRefresh=0;
      if(typeof applyFilters==='function')applyFilters();
      else if(typeof setupScrollIndicators==='function')setupScrollIndicators();
    });
  }
function getDragonstarTableGrid(mode) {
  if (mode === "grid2x1") return { cols: 2, rows: 1, className: "table-split-mode-grid2x1" };
  if (mode === "grid4x2") return { cols: 4, rows: 2, className: "table-split-mode-grid4x2" };
  if (mode === "grid2x2") return { cols: 2, rows: 2, className: "table-split-mode-grid2x2" };
  if (mode === "grid3x2") return { cols: 3, rows: 2, className: "table-split-mode-grid3x2" };
  return { cols: 3, rows: 1, className: "table-split-mode-row3" };
}

function getStoreTableSliceKey(card) {
  if (!card) return "";
  if (!card.dataset.storeTableSliceKey) {
    card.dataset.storeTableSliceKey = `storeTable_${Math.random().toString(36).slice(2)}`;
  }
  return card.dataset.storeTableSliceKey;
}

function clearStoreTableRailSlices(target) {
  const card = target?.closest(".store-post-card");
  const carousel = card?.closest(".store-post-carousel");
  if (!card || !carousel) return;
  const key = card.dataset.storeTableSliceKey;
  if (!key) return;
  carousel.querySelectorAll(`[data-store-table-slice-for="${key}"]`).forEach(item => item.remove());
}

// Generated from saved pixels by tools/poster_layouts.py. Unknown media stays whole.
  const posterLayouts = new Map();
  for(const key of ["HaCoqyrXMAAljZN", "HaCorL1XwAA2hfa", "HaBkAhjXcAArs8d", "HaBkA2eXoAA0l1E", "HZ-j0kEXsAEUSDM", "HZ-j09CXwAAOovu", "HZ9fFWNWwAA9jQa", "HZ9fFrXWMAAQ8in"]){
    posterLayouts.set(key, {"mode": "grid4x2", "size": [2560, 1810], "boxes": [[0, 0, 640, 905], [640, 0, 1280, 905], [1280, 0, 1920, 905], [1920, 0, 2560, 905], [0, 905, 640, 1810], [640, 905, 1280, 1810], [1280, 905, 1920, 1810], [1920, 905, 2560, 1810]]});
  }
  for(const key of ["HaCorfUXsAAcAui", "HaBkBKhXkAAYXT2", "HZ-j1XyWgAA1v8d", "HZ9fF9uWIAAzFox"]){
    posterLayouts.set(key, {"mode": "notice", "size": [2560, 1810], "boxes": [[0, 0, 640, 905], [640, 0, 1280, 905], [0, 905, 640, 1810], [640, 905, 1280, 1810], [1280, 0, 2560, 1810]]});
  }
  for(const key of ["HaCa9ElWQAALS9d", "HaCa9Y2WgAAcYHX", "HaCa93JWUAAqfS3", "HaBkAklWoAAnX3O", "HaBkA5wXUAApadA", "HaBkBZAWAAAFeKP", "HZ-_LAsXkAAxYrD", "HZ-_LW7W0AAG-BO", "HZ-_L1eXkAEJrMu", "HZ-IQMXWEAA3s54", "HZ-IQfnWgAAKsUG", "HZ-IQ9DXgAAuROE", "HZ9RUBvWUAEVjVl", "HZ9RUUlXYAAFE12", "HZ9RUw1WoAAtsKA"]){
    posterLayouts.set(key, {"mode": "grid2x2", "size": [800, 1130], "boxes": [[0, 0, 400, 566], [400, 0, 800, 566], [0, 566, 400, 1130], [400, 566, 800, 1130]]});
  }
  for(const key of ["HaCa9s_X0AA5o2t", "HaBkBN5WAAAhCQ7", "HZ-_LqUW4AIJ8Kw", "HZ-IQySWsAEfW1j", "HZ9RUnAX0AA2g6b"]){
    posterLayouts.set(key, {"mode": "grid4x2", "size": [800, 564], "boxes": [[0, 0, 200, 283], [200, 0, 400, 283], [400, 0, 600, 283], [600, 0, 800, 283], [0, 283, 200, 564], [200, 283, 400, 564], [400, 283, 600, 564], [600, 283, 800, 564]]});
  }
  for(const key of ["HZ9ZcquWgAAGM5y"]){
    posterLayouts.set(key, {"mode": "mixed", "size": [2172, 2560], "boxes": [[0, 0, 543, 768], [543, 0, 1086, 768], [1086, 0, 1629, 768], [1629, 0, 2172, 768], [0, 768, 543, 1536], [543, 768, 1086, 1536], [1086, 768, 1629, 1536], [1629, 768, 2172, 1536], [0, 1536, 362, 2048], [362, 1536, 724, 2048], [724, 1536, 1086, 2048], [1086, 1536, 1448, 2048], [1448, 1536, 1810, 2048], [1810, 1536, 2172, 2048], [0, 2048, 362, 2560], [362, 2048, 724, 2560], [724, 2048, 1086, 2560], [1086, 2048, 1448, 2560], [1448, 2048, 1810, 2560], [1810, 2048, 2172, 2560]]});
  }

// Join only complete, adjacent 2x2 rectangles. Keep the original on any mismatch.
function overview(layout) {
  const columns = {grid4x2:[4,4], notice:[2,2], mixed:[4,4,6,6]}[layout?.mode];
  if (!columns) return null;
  const {boxes,size:[width,height]} = layout;
  const notice = layout.mode === 'notice' ? boxes.at(-1) : null;
  const edge = notice ? notice[0] : width;
  if (notice && (notice[1] !== 0 || notice[2] !== width || notice[3] !== height)) return null;
  const groups = [];
  let offset = 0, top = 0;
  for (let row = 0; row < columns.length; row += 2) {
    const count = columns[row];
    const middle = boxes[offset]?.[3], bottom = boxes[offset + count]?.[3];
    if (!(top < middle && middle < bottom && bottom <= height)) return null;
    let left = 0;
    for (let col = 0; col < count; col++) {
      const a = boxes[offset + col], b = boxes[offset + count + col];
      if (!a || !b || a[0] !== left || b[0] !== left || a[2] !== b[2] ||
          a[2] <= left || a[1] !== top || a[3] !== middle ||
          b[1] !== middle || b[3] !== bottom) return null;
      if (col % 2 === 0) groups.push([left,top,a[2],bottom]);
      else groups.at(-1)[2] = a[2];
      left = a[2];
    }
    if (left !== edge) return null;
    offset += 2 * count;
    top = bottom;
  }
  if (top !== height || offset + Number(!!notice) !== boxes.length) return null;
  if (notice) groups.push(notice);
  return {mode:'auto', size:layout.size, boxes:groups};
}

function panels(mode, layout, ratio) {
  if(layout?.mode===mode){
    const [w,h]=layout.size;
    return layout.boxes.map(([left,top,right,bottom],i)=>{
      const width=right-left, height=bottom-top;
      return {index:i+1,cols:w/width,rows:h/height,ratio:width/height,
        x:width===w?0:left*100/(w-width),y:height===h?0:top*100/(h-height)};
    });
  }
  const {cols,rows}=getDragonstarTableGrid(mode);
  return Array.from({length:cols*rows},(_,i)=>({
    index:i+1,cols,rows,ratio:ratio*rows/cols,
    x:(i%cols)*100/(cols-1),y:Math.floor(i/cols)*100
  }));
}

function makeStoreTableSliceHtml(sourceUrl, {cols,rows,ratio,x,y,index}, total) {
  return `
    <div class="landscape-slice store-table-slice" style="--table-cols:${cols}; --table-rows:${rows}; --table-slice-ratio:${ratio}; --table-bg-x:${x}%; --table-bg-y:${y}%; --table-image:url('${sourceUrl}')">
      <span class="landscape-slice-label">表${index} / ${total}</span>
      <span class="landscape-slice-frame table-split-frame"><span class="table-split-slice" aria-hidden="true"></span></span>
    </div>`;
}

function renderStoreTableRailSlices(target, grid, sourceUrl, slices, addPicker) {
  const card = target?.closest(".store-post-card");
  const carousel = card?.closest(".store-post-carousel");
  if (!card || !carousel) return;
  clearStoreTableRailSlices(target);
  const key = getStoreTableSliceKey(card);
  const actionHtml = card.querySelector(".store-post-actions")?.outerHTML || "";
  const baseMeta = card.querySelector(".store-post-meta")?.textContent?.trim() || "";
  let insertAfter = card;
  slices.slice(1).forEach(slice => {
    const clone = document.createElement("article");
    clone.className = "store-post-card store-table-slice-card";
    Object.entries(card.dataset).forEach(([name, value]) => {
      clone.dataset[name] = value;
    });
    clone.dataset.storeTableSliceFor = key;
    clone.innerHTML = `
      <div class="store-post-meta">${baseMeta} / 表${slice.index} / ${slices.length}</div>
      <div class="store-image-item" data-brand-id="${target.dataset.brandId || ""}" data-shop-slug="${target.dataset.shopSlug || ""}">
        <div class="timeline-image store-post-image store-table-slice-image is-landscape landscape-mode-table" aria-label="買取表の分割画像" style="cursor:default">
          <div class="landscape-split store-view-landscape-split ${grid.className}">
            ${makeStoreTableSliceHtml(sourceUrl, slice, slices.length)}
          </div>
        </div>
      </div>
      ${actionHtml}
    `;
    addPicker(clone.querySelector(".store-image-item"),slice.index,slices.length);
    clone.querySelectorAll(".landscape-slice-label").forEach(label => label.remove());
    insertAfter.insertAdjacentElement("afterend", clone);
    insertAfter = clone;
  });
}

function removePhotoOpen(node){
  const remove=new Set(['onclick','onkeydown','role','tabindex','title','type']);
  let photo=node;
  if(node.tagName==='BUTTON'){
    photo=document.createElement('div');
    for(const a of node.attributes)if(!remove.has(a.name))photo.setAttribute(a.name,a.value);
    photo.append(...node.childNodes);
    node.replaceWith(photo);
  }else for(const name of remove)node.removeAttribute(name);
  photo.style.cursor='default';
  return photo;
}
  const categories={x_post_single:'シングル',x_post_fixed:'定額',x_post_box:'BOX',x_post_psa:'PSA',x_post_other:'その他'};
  function toolbar(picker,anchor,index,total){
    const type=anchor.closest('[data-types]').dataset.types;
    const category=document.createElement('span');
    category.className='cr-category';
    category.dataset.type=type;
    category.textContent=categories[type]||type;
    const number=document.createElement('span');
    number.className='cr-image-number';
    number.textContent='画像 '+index+'/'+total;
    const piece=document.createElement('span');
    piece.className='cr-piece';
    const select=picker.querySelector('select');
    select.setAttribute('aria-label','画像 '+index+' の分割');
    const control=document.createElement('span');
    control.className='cr-mode';
    const label=document.createElement('span');
    label.className='cr-mode-label';
    label.setAttribute('aria-hidden','true');
    control.append(label,select);
    picker.replaceChildren(category,number,piece,control);
    picker.classList.add('cr-tools');
  }

  // Each source owns its selection and all following panels until the next photo.
  function setupPhoto(target, picker, store){
    const img=target.querySelector(':scope > img');
    if(!img)return;
    const anchor=store?target.closest('.store-post-card'):target;
    const rail=anchor.parentElement;
    const originals=Array.from(rail.children).filter(el=>store?
      el.matches('.store-post-card:not(.store-table-slice-card)')&&el.dataset.status===anchor.dataset.status:
      el.matches('.timeline-image:not([data-feed-panel])'));
    toolbar(picker,anchor,originals.indexOf(anchor)+1,originals.length);
    picker.parentElement.prepend(picker);
    const select=picker.querySelector('select');
    select.removeAttribute('onchange');
    const url=new URL(img.src,location.href);
    const key=url.hostname==='pbs.twimg.com'&&url.pathname.match(/^\/media\/([\w-]+)(?:\.jpg)?$/)?.[1];
    const layout=posterLayouts.get(key);
    const standard=overview(layout);
    select.prepend(new Option('自動','auto'));
    if(layout?.mode==='mixed')select.add(new Option('20表','mixed'));
    if(layout?.mode==='notice')select.add(new Option('4表＋案内','notice'));
    let chosen, lastRatio;

    function change(event){
      event.stopPropagation();
      chosen=event.target.value;
      render();
      // Return to this photo even when switching from its last panel.
      rail.scrollLeft+=anchor.getBoundingClientRect().left-rail.getBoundingClientRect().left-
        parseFloat(getComputedStyle(rail).paddingLeft);
      if(store)notifyRail();
      select.focus({preventScroll:true});
    }
    function addPicker(parent,index,total){
      const copy=picker.cloneNode(true);
      const control=copy.querySelector('select');
      control.value=select.value;
      control.addEventListener('change',change);
      copy.querySelector('.cr-piece').textContent='分割 '+index+'/'+total;
      parent.prepend(copy);
    }
    function render(){
      const {ratio,sourceUrl}=getStableLandscapeMetrics(img);
      lastRatio=ratio;
      const wide=ratio>=1.35;
      if(wide&&!select.querySelector('[value="grid2x1"]')){
        select.querySelector('[value=original]').after(new Option('左右2分割','grid2x1'));
        if(layout?.mode==='grid4x2')select.add(new Option('4列×2段','grid4x2'));
      }
      select.value=chosen||'auto';
      picker.querySelector('.cr-mode-label').textContent=select.selectedOptions[0].textContent;
      const split=select.value==='auto' ? !!standard : select.value!=='original';
      if(store)clearStoreTableRailSlices(target);
      else while(target.nextElementSibling?.hasAttribute('data-feed-panel'))target.nextElementSibling.remove();
      target.querySelector(':scope > .landscape-split')?.remove();
      target.classList.toggle('is-landscape',store||split);
      target.classList.toggle('landscape-mode-table',split);
      target.classList.toggle('landscape-mode-original',!split);
      const piece=picker.querySelector('.cr-piece');
      piece.textContent='';
      if(!split)return;
      const grid={className:'table-split-mode-'+select.value};
      const slices=panels(select.value,select.value==='auto'?standard:layout,ratio);
      piece.textContent='分割 1/'+slices.length;
      function draw(panel,slice){
        const frame=document.createElement('div');
        frame.className='landscape-split '+grid.className;
        if(store)frame.classList.add('store-view-landscape-split');
        frame.innerHTML=makeStoreTableSliceHtml(sourceUrl,slice,slices.length);
        panel.append(frame);
      }
      draw(target,slices[0]);
      if(store){
        renderStoreTableRailSlices(target,grid,sourceUrl,slices,addPicker);
        return;
      }
      let previous=target;
      for(const slice of slices.slice(1)){
        const panel=target.cloneNode(false);
        panel.removeAttribute('id');
        panel.dataset.feedPanel='';
        draw(panel,slice);
        const count=target.querySelector('.image-count');
        if(count)panel.append(count.cloneNode(true));
        addPicker(panel,slice.index,slices.length);
        previous.after(panel);
        previous=panel;
      }
    }
    select.addEventListener('change',change);
    if(!store&&typeof upgradeImageElement==='function')upgradeImageElement(img);
    img.addEventListener('load',()=>{
      if(getStableLandscapeMetrics(img).ratio!==lastRatio){
        render();
        if(store)notifyRail();
      }
    });
    render();
  }
  const template=document.querySelector('#storeView .store-group[data-brand="dragonstar"] .store-split-picker');
  if(!template)return;
  const basePicker=template.cloneNode(true);
  for(const picker of document.querySelectorAll('#storeView .store-group[data-brand="dragonstar"] .store-split-picker')){
    const target=picker.closest('.store-image-item').querySelector('.store-post-image');
    if(target)setupPhoto(removePhotoOpen(target),picker,true);
  }
  for(const photo of document.querySelectorAll('#timelineList [data-cardradar-pilot] .post-photo-rail > .timeline-image')){
    const target=removePhotoOpen(photo);
    const picker=basePicker.cloneNode(true);
    target.append(picker);
    setupPhoto(target,picker,false);
  }
  if(typeof applyFilters==='function')applyFilters();
})();
