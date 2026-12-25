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
  headerStyle.textContent+='.cr-store-source-head{margin-bottom:.3rem}';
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
  // Use the reviewed single-line photo metadata. Show X attribution once with
  // the active post below the group, not above every photo and generated slice.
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
        const header=grouped?storeHeaders.get(id):null;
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
  const handled=new WeakSet();
  function getStableLandscapeMetrics(img){
    const width=img.naturalWidth||Number(img.getAttribute('width'));
    const height=img.naturalHeight||Number(img.getAttribute('height'));
    return {ratio:width>0&&height>0?width/height:1,
      sourceUrl:(typeof getHighResImageUrl==='function'?getHighResImageUrl(img.getAttribute('src')):null)||img.getAttribute('src')};
  }
  function getLandscapeMode(){return 'original';}
  function isDragonstarStoreViewImage(target){return handled.has(target);}
  // The approved New Arrival gallery uses these three controls for wide photos only.
  const mobileFeed=matchMedia('(max-width:760px)');
  // Keep a single native snap rail. Every extra panel belongs to its source photo.
  function renderFeedPhoto(target,img){
    while(target.nextElementSibling?.hasAttribute('data-feed-panel'))target.nextElementSibling.remove();
    renderLandscapeView(target,img);
    if(!mobileFeed.matches)return;
    const split=target.querySelector(':scope > .landscape-split');
    let previous=target;
    for(const piece of Array.from(split.querySelectorAll('.landscape-slice')).slice(1)){
      const panel=target.cloneNode(false);
      panel.removeAttribute('id');
      panel.dataset.feedPanel='';
      const frame=split.cloneNode(false);
      frame.append(piece);
      panel.append(frame);
      const count=target.querySelector(':scope > .image-count');
      if(count)panel.append(count.cloneNode(true));
      previous.after(panel);
      renderLandscapeModeSwitch(panel,target.dataset.feedLandscapeMode||'half',target);
      previous=panel;
    }
  }
  function renderLandscapeModeSwitch(target,mode,source=target){
    let controls=target.querySelector(':scope > .landscape-mode-switch');
    if(!target.matches('#timelineList [data-cardradar-pilot] .timeline-image')){
      controls?.remove();return;
    }
    if(!controls){
      controls=document.createElement('span');
      controls.className='landscape-mode-switch';
      target.append(controls);
    }
    controls.replaceChildren();
    for(const [key,title] of [['original','元画像'],['half','左右2分割'],['quarter','2列×2段']]){
      const b=document.createElement('span');
      b.className='landscape-mode-button'+(key===mode?' is-active':'');
      b.setAttribute('role','button');b.setAttribute('aria-pressed',String(key===mode));
      b.tabIndex=0;b.dataset.landscapeMode=key;b.textContent=title;
      const use=e=>{
        e.preventDefault();e.stopPropagation();
        source.dataset.feedLandscapeMode=key;
        const rail=source.parentElement;
        renderFeedPhoto(source,source.querySelector(':scope > img'));
        rail.scrollLeft+=source.getBoundingClientRect().left-rail.getBoundingClientRect().left-7;
        if(typeof setupScrollIndicators==='function')setupScrollIndicators(rail);
        if(e.type==='keydown')source.querySelector('.landscape-mode-button.is-active')?.focus({preventScroll:true});
      };
      b.addEventListener('click',use);
      b.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' ')use(e);});
      controls.append(b);
    }
  }
  function syncStoreTableControls(target,mode){
    const select=target.closest('.store-image-item')?.querySelector('.store-split-picker select');
    if(select&&select.value!==mode)select.value=mode;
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

function makeStoreTableSliceHtml(sourceUrl, grid, ratio, index, x, y) {
  const total = grid.cols * grid.rows;
  return `
    <div class="landscape-slice store-table-slice" style="--table-cols:${grid.cols}; --table-rows:${grid.rows}; --table-slice-ratio:${((ratio * grid.rows) / grid.cols).toFixed(4)}; --table-bg-x:${x}%; --table-bg-y:${y}%; --table-image:url('${sourceUrl}')">
      <span class="landscape-slice-label">表${index} / ${total}</span>
      <span class="landscape-slice-frame table-split-frame"><span class="table-split-slice" aria-hidden="true"></span></span>
    </div>`;
}

function makeStoreLandscapeSliceHtml(sourceUrl, label, sliceClass) {
  return `
    <div class="landscape-slice ${sliceClass}">
      <span class="landscape-slice-label">${label}</span>
      <span class="landscape-slice-frame"><img src="${sourceUrl}" alt=""></span>
    </div>`;
}

function renderStoreLandscapeRailSlices(target, mode, sourceUrl, slices) {
  const card = target?.closest(".store-post-card");
  const carousel = card?.closest(".store-post-carousel");
  if (!card || !carousel) return;
  clearStoreTableRailSlices(target);
  const key = getStoreTableSliceKey(card);
  const actionHtml = card.querySelector(".store-post-actions")?.outerHTML || "";
  const baseMeta = card.querySelector(".store-post-meta")?.textContent?.trim() || "";
  const modeClass = mode === "quarter" ? "landscape-mode-quarter" : "landscape-mode-half";
  let insertAfter = card;
  slices.slice(1).forEach(slice => {
    const clone = document.createElement("article");
    clone.className = "store-post-card store-table-slice-card";
    Object.entries(card.dataset).forEach(([name, value]) => {
      clone.dataset[name] = value;
    });
    clone.dataset.storeTableSliceFor = key;
    clone.innerHTML = `
      <div class="store-post-meta">${baseMeta} / ${slice.label}</div>
      <div class="store-image-item" data-brand-id="${target.dataset.brandId || ""}" data-shop-slug="${target.dataset.shopSlug || ""}">
        <div class="timeline-image store-post-image store-table-slice-image is-landscape ${modeClass}" aria-label="買取表の分割画像" style="cursor:default">
          <div class="landscape-split store-view-landscape-split">
            ${makeStoreLandscapeSliceHtml(sourceUrl, slice.label, slice.className)}
          </div>
        </div>
      </div>
      ${actionHtml}
    `;
    insertAfter.insertAdjacentElement("afterend", clone);
    insertAfter = clone;
  });
}

function renderStoreTableRailSlices(target, grid, ratio, sourceUrl, slices) {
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
            ${makeStoreTableSliceHtml(sourceUrl, grid, ratio, slice.index, slice.x, slice.y)}
          </div>
        </div>
      </div>
      ${actionHtml}
    `;
    clone.querySelectorAll(".landscape-slice-label").forEach(label => label.remove());
    insertAfter.insertAdjacentElement("afterend", clone);
    insertAfter = clone;
  });
}

function renderLandscapeView(target, img) {
  const savedMode = getLandscapeMode();
  const { ratio, sourceUrl } = getStableLandscapeMetrics(img);
  const isStoreViewImage = target.classList.contains("store-post-image");
  const isDragonstarTableImage = isDragonstarStoreViewImage(target);
  // This verified photo contains four columns by two rows of separate buy lists.
  const eightTables = isDragonstarTableImage && target.dataset.verifiedTableGrid === "4x2";
  if (isDragonstarTableImage && ratio >= 1.35) {
    const picker = target.closest(".store-image-item")?.querySelector(".store-split-picker select");
    if (picker) {
      if (!picker.querySelector('[value="grid2x1"]')) {
        picker.options[0].after(new Option("左右2分割", "grid2x1"));
      }
      if (eightTables && !picker.querySelector('[value="grid4x2"]')) {
        picker.add(new Option("4列×2段", "grid4x2"));
      }
    }
  }
  const storeTableMode = isDragonstarTableImage
    ? (target.dataset.storeTableManual === "true" ? target.dataset.storeTableMode : (eightTables ? "grid4x2" : (ratio >= 1.35 ? "grid2x2" : "original")))
    : "";
  const mode = isDragonstarTableImage
    ? (storeTableMode === "original" ? "original" : "table")
    : (isStoreViewImage ? (target.dataset.storeLandscapeMode || (ratio >= 1.35 ? "half" : "original"))
    : (target.matches(".timeline-image") ? (target.dataset.feedLandscapeMode || "half") : (savedMode === "table" ? "half" : savedMode)));
  target.classList.toggle("landscape-mode-original", mode === "original");
  target.classList.toggle("landscape-mode-half", mode === "half");
  target.classList.toggle("landscape-mode-quarter", mode === "quarter");
  target.classList.toggle("landscape-mode-table", mode === "table");
  renderLandscapeModeSwitch(target, mode);
  if (isDragonstarTableImage) syncStoreTableControls(target, storeTableMode);
  let split = target.querySelector(".landscape-split");
  if (!split) {
    split = document.createElement("div");
    split.className = "landscape-split";
    img.insertAdjacentElement("afterend", split);
  }
  split.classList.toggle("store-view-landscape-split", target.classList.contains("store-post-image"));
  split.classList.remove("table-split-mode-row3", "table-split-mode-grid3x2", "table-split-mode-grid2x2", "table-split-mode-grid4x2", "table-split-mode-grid2x1");
  if (mode === "original") {
    clearStoreTableRailSlices(target);
    split.innerHTML = "";
    return;
  }
  if (mode === "table") {
    const grid = getDragonstarTableGrid(storeTableMode);
    split.classList.add(grid.className);
    split.style.setProperty("--table-cols", grid.cols);
    split.style.setProperty("--table-rows", grid.rows);
    split.style.setProperty("--table-slice-ratio", ((ratio * grid.rows) / grid.cols).toFixed(4));
    split.style.removeProperty("--landscape-panel-ratio");
    const slices = [];
    for (let row = 0; row < grid.rows; row += 1) {
      for (let col = 0; col < grid.cols; col += 1) {
        const index = row * grid.cols + col + 1;
        const x = grid.cols === 1 ? 0 : (col / (grid.cols - 1)) * 100;
        const y = grid.rows === 1 ? 0 : (row / (grid.rows - 1)) * 100;
        slices.push({ index, x, y });
      }
    }
    split.innerHTML = makeStoreTableSliceHtml(sourceUrl, grid, ratio, slices[0].index, slices[0].x, slices[0].y);
    if (isDragonstarTableImage) renderStoreTableRailSlices(target, grid, ratio, sourceUrl, slices);
    return;
  }
  clearStoreTableRailSlices(target);
  if (mode === "quarter") {
    split.style.setProperty("--landscape-panel-ratio", ratio.toFixed(4));
    const labels = isStoreViewImage
      ? ["4分割：左上", "4分割：右上", "4分割：左下", "4分割：右下"]
      : ["左上", "右上", "左下", "右下"];
    const quarterSlices = [
      { label: labels[0], className: "is-top-left" },
      { label: labels[1], className: "is-top-right" },
      { label: labels[2], className: "is-bottom-left" },
      { label: labels[3], className: "is-bottom-right" },
    ];
    split.innerHTML = isStoreViewImage
      ? makeStoreLandscapeSliceHtml(sourceUrl, quarterSlices[0].label, quarterSlices[0].className)
      : quarterSlices.map(slice => makeStoreLandscapeSliceHtml(sourceUrl, slice.label, slice.className)).join("");
    if (isStoreViewImage) renderStoreLandscapeRailSlices(target, "quarter", sourceUrl, quarterSlices);
    return;
  }
  split.style.removeProperty("--landscape-panel-ratio");
  const halfLabels = isStoreViewImage ? ["2分割：左", "2分割：右"] : ["左半分", "右半分"];
  const halfSlices = [
    { label: halfLabels[0], className: "is-left" },
    { label: halfLabels[1], className: "is-right" },
  ];
  split.innerHTML = isStoreViewImage
    ? makeStoreLandscapeSliceHtml(sourceUrl, halfSlices[0].label, halfSlices[0].className)
    : halfSlices.map(slice => makeStoreLandscapeSliceHtml(sourceUrl, slice.label, slice.className)).join("");
  if (isStoreViewImage) renderStoreLandscapeRailSlices(target, "half", sourceUrl, halfSlices);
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
  for(const photo of document.querySelectorAll('.timeline-post[data-cardradar-pilot] .timeline-image')){
    removePhotoOpen(photo);
  }

  if(area)for(const select of document.querySelectorAll('.store-group[data-brand="dragonstar"] .store-split-picker select')){
    const item=select.closest('.store-image-item');
    const target=item?.querySelector('.store-post-image');
    const img=target?.querySelector(':scope > img');
    if(!img)continue;
    handled.add(target);
    removePhotoOpen(target);
    if(img.getAttribute('src')==="https://pbs.twimg.com/media/HZ-_LqUW4AIJ8Kw.jpg")target.dataset.verifiedTableGrid='4x2';
    select.removeAttribute('onchange');
    const redraw=()=>{
      target.classList.add('is-landscape');
      renderLandscapeView(target,img);
    };
    select.addEventListener('change',e=>{
      e.stopPropagation();
      const allowed=['original','row3','grid3x2','grid2x2','grid4x2','grid2x1'];
      target.dataset.storeTableManual='true';
      target.dataset.storeTableMode=allowed.includes(select.value)?select.value:'original';
      redraw();notifyRail(target);
    });
    if(!(img.complete&&img.naturalWidth))img.addEventListener('load',()=>{redraw();notifyRail(target);},{once:true});
    redraw();
  }
  if(area&&typeof applyFilters==='function')applyFilters();
  // Match the reviewed feed on the new data; never bind the store or detail rail here.
  if(area){
    const galleryCss=document.createElement('style');
    galleryCss.textContent=`
      /* Override the generic portrait-only rail without changing other stores. */
      #timelineView #timelineList [data-cardradar-pilot] .timeline-images.post-photo-rail{padding-bottom:9px}
      @media(max-width:600px){
        #timelineView #timelineList [data-cardradar-pilot] .post-photo-rail>.timeline-image{
          flex-basis:min(86vw,430px,calc(100% - 12px));
        }
      }
      @media(max-width:760px){
        #timelineView [data-cardradar-pilot] .post-photo-rail>.timeline-image.is-landscape:not(.landscape-mode-original){
          overflow:clip;max-height:none;overscroll-behavior-y:auto;
          --cr-feed-crop-h:clamp(160px,calc(var(--cr-first-photo-height, min(60vh, 500px)) - 76px), min(58vh, 440px));
        }
        #timelineView [data-cardradar-pilot] .timeline-image.is-landscape:not(.landscape-mode-original)>.landscape-split{
          display:flex;flex-wrap:nowrap;align-items:flex-start;gap:8px;
          width:100%;min-width:0;max-width:100%;box-sizing:border-box;
          overflow:clip;
          --cr-feed-slice-ratio:var(--landscape-panel-ratio,var(--cr-feed-half-ratio,.75));
        }
        #timelineView [data-cardradar-pilot] .timeline-image>.landscape-hint{
          display:none;
        }
        #timelineView [data-cardradar-pilot] .timeline-image .landscape-slice-frame img{
          border:0;padding:0;border-radius:0;
        }
        #timelineView [data-cardradar-pilot] .timeline-image>.scroll-progress,
        #timelineView [data-cardradar-pilot] .timeline-image>.landscape-split>.scroll-progress{
          display:none!important;
        }
        #timelineView [data-cardradar-pilot] .timeline-image>.landscape-split>.landscape-slice{
          flex:0 0 100%;min-width:0;max-width:100%;
          display:flex;flex-direction:column;align-items:center;
        }
        #timelineView [data-cardradar-pilot] .timeline-image .landscape-slice-frame{
          aspect-ratio:var(--cr-feed-slice-ratio); width:min(100%,calc(var(--cr-feed-crop-h) * var(--cr-feed-slice-ratio)));
          max-height:var(--cr-feed-crop-h); flex:none;
        }
      }
    `;
    document.head.append(galleryCss);
    const feed=document.getElementById('timelineView');
    const rails=Array.from(feed.querySelectorAll('[data-cardradar-pilot] .timeline-images.post-photo-rail'));
    for(const rail of rails){
      const first=rail.querySelector(':scope > .timeline-image');
      let frame=0;
      function measure(){
        frame=0;
        if(!rail.clientWidth||!first)return;
        const h=first.getBoundingClientRect().height;
        if(h>=240){const v=Math.ceil(h)+'px';if(rail.style.getPropertyValue('--cr-first-photo-height')!==v)rail.style.setProperty('--cr-first-photo-height',v);}
      }
      function schedule(){if(!frame)frame=requestAnimationFrame(measure);}
      if(first&&'ResizeObserver' in window)new ResizeObserver(schedule).observe(first);
      document.getElementById('timelineViewButton')?.addEventListener('click',schedule);
      for(const image of rail.querySelectorAll(':scope > .timeline-image')){
        const img=image.querySelector(':scope > img');if(!img)continue;
        function initialize(){
          const {ratio,sourceUrl}=getStableLandscapeMetrics(img);
          if(!sourceUrl)return;
          const wide=ratio>=1.35;
          image.style.setProperty('--cr-feed-half-ratio',String(ratio/2));
          const mode=image.dataset.feedLandscapeMode||'half';
          const previous=image.dataset.crReviewedFeedShape;
          const current=sourceUrl+':'+ratio+':'+mode+':'+mobileFeed.matches;
          if(previous!==current){
            image.classList.toggle('is-landscape',wide);
            if(wide)renderFeedPhoto(image,img);
            else {
              image.querySelector(':scope > .landscape-split')?.remove();
              image.querySelector(':scope > .landscape-mode-switch')?.remove();
              image.classList.remove('landscape-mode-original','landscape-mode-half','landscape-mode-quarter');
            }
            image.dataset.crReviewedFeedShape=current;
          }
          schedule();
        }
        mobileFeed.addEventListener('change',initialize);
        img.addEventListener('load',initialize);
        if(typeof upgradeImageElement==='function')upgradeImageElement(img);
        initialize();
      }
      schedule();
    }
    if(typeof setupScrollIndicators==='function')setupScrollIndicators(feed);
  }


})();
