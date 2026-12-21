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
