(()=>{
'use strict';
const approvedRailURLs = new Map(Array.from(document.querySelectorAll('.post-body-card[data-cr-url]'), p=>[p.dataset.crUrl,p.dataset.crFixture==='true']));

function goToApprovedSlide(rail,target,behavior){
  const pad=parseFloat(getComputedStyle(rail).scrollPaddingLeft)||0;
  const delta=target.getBoundingClientRect().left-rail.getBoundingClientRect().left;
  rail.scrollTo({left:Math.max(0,rail.scrollLeft+delta-pad),behavior});
}

function setupApprovedRail(rail){
  const bodyCards=Array.from(rail.querySelectorAll(':scope > .post-body-card'));
  const button=rail.nextElementSibling?.querySelector('.post-source-jump[data-direction=source]');
  const photos=new Map(bodyCards.map(card=>[card.dataset.crSource,document.getElementById(card.dataset.crPhoto)]));
  const panels=new Map(bodyCards.map(card=>[card.dataset.crSource,card]));
  const isStore=rail.classList.contains('store-post-carousel');
  if(!button || !bodyCards.length) return;
  if(!isStore) for(const slide of rail.querySelectorAll(':scope > .timeline-image'))slide.dataset.crSource=bodyCards[0].dataset.crSource;

  let started=false,frame=0,anchorCheck=false;
  function setActive(){
    if(!rail.clientWidth) return;
    const start=rail.getBoundingClientRect().left+(parseFloat(getComputedStyle(rail).scrollPaddingLeft)||0);
    const nearest=Array.from(rail.children).filter(x=>!x.hidden && x.getBoundingClientRect().width>0).reduce((best,c)=>{
      const dist=Math.abs(c.getBoundingClientRect().left-start);
      return !best || dist<best.dist?{c,dist}:best;
    },null)?.c;
    const body=panels.get(nearest?.dataset.crSource);
    button.hidden=!body;
    if(body){
      button.dataset.crSource=body.dataset.crSource;
      button.setAttribute('aria-controls',body.id);
    }else{
      delete button.dataset.crSource;
      button.removeAttribute('aria-controls');
    }
  }
  function fitText(body,maxHeight){
    if(maxHeight<190)return;
    const text=body.querySelector('.local-text');
    const expand=body.querySelector('.post-source-expand');
    body.classList.add('collapsible-post');
    body.style.setProperty('--cr-photo-height',Math.ceil(maxHeight)+'px');
    if(body.classList.contains('post-expanded'))return;
    const line=parseFloat(getComputedStyle(text).lineHeight);
    const chrome=body.getBoundingClientRect().height-text.getBoundingClientRect().height-(expand.hidden?0:expand.getBoundingClientRect().height+4);
    const needsMore=text.scrollHeight>maxHeight-chrome-2;
    const control=needsMore?(expand.getBoundingClientRect().height||44)+4:0;
    text.style.setProperty('--cr-text-lines',String(Math.max(1,Math.min(99,Math.floor((maxHeight-chrome-control-2)/line)))));
    expand.hidden=!needsMore;
  }
  function layout(){
    frame=0;
    if(!rail.clientWidth)return;
    for(const body of bodyCards){
      const photo=photos.get(body.dataset.crSource);
      body.hidden=!photo || photo.hidden || photo.classList.contains('hidden') || photo.classList.contains('range-hidden');
    }
    const visible=Array.from(rail.children).filter(x=>!x.hidden && !x.matches('.post-body-card') && x.getBoundingClientRect().width>0);
    if(!started && visible.length){
      started=true;
      goToApprovedSlide(rail,visible[0],'instant');
    }
    if(anchorCheck){
      anchorCheck=false;
      const hasVisible=visible.some(x=>x.getBoundingClientRect().right>rail.getBoundingClientRect().left);
      if(!hasVisible && visible.length)goToApprovedSlide(rail,visible[0],'instant');
    }
    if(!isStore){
      const first=visible[0]?.getBoundingClientRect().height;
      if(first>=190)rail.style.setProperty('--cr-first-photo-height',Math.ceil(first)+'px');
    }
    const tallest=Math.max(0,...visible.map(x=>x.getBoundingClientRect().height));
    for(const body of bodyCards)if(!body.hidden)fitText(body,tallest);
    setActive();
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(layout);}
  if('ResizeObserver' in window){
    const observer=new ResizeObserver(schedule);
    const track=()=>{
      observer.disconnect();
      observer.observe(rail);
      for(const slide of rail.children)if(!slide.matches('.post-body-card'))observer.observe(slide);
      schedule();
    };
    new MutationObserver(track).observe(rail,{childList:true});
    track();
  }
  // Observe legacy filters' effects without changing how it counts and orders cards.
  if(isStore)new MutationObserver(()=>{
    anchorCheck=true;
    schedule();
  }).observe(rail,{attributes:true,attributeFilter:['class'],subtree:true});
  rail.addEventListener('load',schedule,true);
  rail.addEventListener('post-text-toggle',schedule);
  rail.addEventListener('scroll',setActive,{passive:true});
  window.addEventListener('resize',schedule,{passive:true});
  document.querySelector('#timelineViewButton')?.addEventListener('click',schedule);
  document.querySelector('#storeViewButton')?.addEventListener('click',schedule);
  layout();
}

document.addEventListener('click',event=>{
  const expand=event.target.closest('.post-source-expand');
  if(expand){
    const expanded=expand.getAttribute('aria-expanded')==='true';
    expand.setAttribute('aria-expanded',String(!expanded));
    expand.textContent=expanded?'さらに表示':'折りたたむ';
    const body=expand.closest('.post-body-card');
    body.classList.toggle('post-expanded',!expanded);
    if(expanded)document.getElementById(expand.getAttribute('aria-controls')).scrollTop=0;
    body.closest('[data-post-photo-rail]').dispatchEvent(new Event('post-text-toggle'));
    return;
  }
  const trigger=event.target.closest('.post-source-jump[data-rail][data-cr-source]');
  if(!trigger)return;
  const rail=document.getElementById(trigger.dataset.rail);
  const back=trigger.dataset.direction==='images';
  const target=document.getElementById(rail.id+(back?'-first-':'-body-')+trigger.dataset.crSource);
  if(!target || target.hidden)return;
  const behavior=matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth';
  (back?(target.matches('button')?target:target.querySelector('[role=button],button')||target):target).focus({preventScroll:true});
  goToApprovedSlide(rail,target,behavior);
  const top=rail.getBoundingClientRect().top;
  if(top<0 || top>window.innerHeight-90)rail.scrollIntoView({block:'start',inline:'nearest',behavior});
});

document.querySelectorAll('[data-post-photo-rail]').forEach(setupApprovedRail);


})();
