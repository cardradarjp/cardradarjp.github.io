(() => {
  'use strict';
  const panel = document.getElementById('storePanel');
  if (!panel) return;
  const key = 'cardradar.osaka.favorites.v1';
  const facts = window.cardRadarStoreInfo || {};
  const node = (tag, cls, text) => {
    const el = document.createElement(tag);
    el.className = cls;
    el.textContent = text || '';
    return el;
  };
  function link(label, url) {
    const el = node('a','sl-link',label);
    el.href = url;
    el.target = '_blank';
    el.rel = 'noopener noreferrer';
    return el;
  }
  const fold = text => text.normalize('NFKC').toLowerCase()
    .replace(/[ァ-ヶ]/g,c=>String.fromCharCode(c.charCodeAt(0)-96))
    .replace(/[\s@・!_-]/g,'');
  const labels = ['すべて','受付中','受付終了','不明','受付前'];
  const weekdays = ['sun','mon','tue','wed','thu','fri','sat'];
  function status(info, jst, normal) {
    const iso = jst.toISOString();
    const day = info.days?.[iso.slice(0,10)];
    let windows;
    if (normal) {
      const wd = weekdays[jst.getUTCDay()];
      windows = info.schedule?.filter(r=>r.tz==='Asia/Tokyo' &&
        (r.days.includes(wd) || r.days.includes('daily'))).map(r=>[r.start,r.end]);
      if (!windows?.length || !info.buyback_hours_text?.source) return 3;
    } else {
      if (!day?.source || !day.checked || !day.type || day.confirmed!==true ||
          !['平日','土曜','日曜','祝日','特別'].includes(day.kind)) return 3;
      windows=day.windows;
    }
    if (!Array.isArray(windows)) return 3;
    const now = iso.slice(11,16);
    let open = false, later = false;
    for (const pair of windows) {
      if (!Array.isArray(pair) || pair.length !== 2) return 3;
      const [from,to] = pair;
      const clock = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
      if (!clock.test(from) || !(clock.test(to) || to==='24:00') || from>=to) return 3;
      if (from<=now && now<to) open = true;
      if (now<from) later = true;
    }
    return open ? 1 : later ? 4 : 2;
  }
  const controls = node('div','sl-controls');
  const mode = node('label','sl-mode');
  const normal = node('input','');
  normal.type='checkbox';
  const modeText=node('span','');
  mode.append(normal,modeText);
  const warning = node('p','sl-note','日本時間。祝日・年末年始・臨時変更が未確認の日は受付不明です。★はこの端末に保存します。');
  const options = node('div','sl-options');
  options.setAttribute('role','group');
  options.setAttribute('aria-label','買取受付状況');
  let filter = 0;
  labels.forEach((label,i)=>{
    const button = node('button','',label);
    button.type='button';
    button.onclick=()=>{filter=i; refresh();};
    options.append(button);
  });
  normal.onchange=refresh;
  controls.append(options,mode,warning);
  panel.before(controls);
  let favorites = new Set();
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (Array.isArray(saved)) favorites = new Set(saved);
  } catch {}
  const rows = Array.from(panel.querySelectorAll('.store-panel-card'), card => {
    const slug = card.pathname.split('/').pop().replace(/\.html$/,'');
    const info = facts[slug] || {};
    const {handle,brand,chain} = card.dataset;
    const name = card.querySelector('.store-panel-name').textContent;
    const meta = card.querySelector('.store-panel-meta');
    const latest = meta.textContent.match(/最新日：[^ ]+/)?.[0] || '最新日：未取得';
    const row = node('article','sl-row');
    const star = node('button','sl-star');
    star.type='button';
    const state = node('span','sl-state');
    const head = node('div','sl-head');
    const details = node('details','sl-info');
    const summary = node('summary','','店舗情報');
    const fields = node('dl','');
    function field(label, value) {
      const dd=node('dd','');
      dd.append(value || '不明');
      fields.append(node('dt','',label),dd);
      return dd;
    }
    const sources=new Map();
    for(const [k,label] of Object.entries({address:'住所・階',opening_hours_text:'営業時間',
        buyback_hours_text:'買取受付',regular_holidays:'定休日'})) {
      const item=info[k];
      field(label,item?.value);
      if(item?.source) sources.set(item.source,item.checked);
    }
    const today = field('本日の受付');
    if (!sources.size) field('確認日・根拠');
    for(const [url,date] of sources) field('確認日・根拠',link(date+' 公式情報',url));
    field('投稿',meta.textContent);
    field('取扱種別',card.querySelectorAll('.store-panel-meta')[1]?.textContent);
    details.append(summary,fields);
    const line = node('div','sl-line');
    line.append(state,link('公式X','https://x.com/'+handle));
    if (info.address) line.append(link('地図','https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(info.address.value)));
    card.replaceChildren(card.querySelector('.store-panel-name'),node('span','store-panel-meta sl-latest',latest));
    card.setAttribute('aria-label',name+' 店舗詳細 '+latest);
    head.append(card,star);
    row.append(head,line,details);
    star.onclick=()=>{
      if (favorites.has(slug)) favorites.delete(slug); else favorites.add(slug);
      try { localStorage.setItem(key,JSON.stringify([...favorites])); }
      catch { warning.textContent='端末に保存できないため、お気に入りは今回の表示中のみ有効です。'; }
      const y=star.getBoundingClientRect().top;
      arrange(); refresh();
      star.focus({preventScroll:true});
      window.scrollBy({top:star.getBoundingClientRect().top-y,behavior:'instant'});
    };
    return {card,row,slug,name,star,state,today,info,chain,brand:brand||slug,
      search:fold([name,chain,handle,brand,card.dataset.search].join(' '))};
  });
  const groups = new Map();
  const collapsed = new Set();
  const chains = new Set(rows.filter(r=>rows.some(s=>s!==r && s.brand===r.brand)).map(r=>r.brand));
  function arrange() {
    panel.replaceChildren();
    groups.clear();
    for(const r of [...rows].sort((a,b)=>Number(favorites.has(b.slug))-Number(favorites.has(a.slug)))) {
      const fav = favorites.has(r.slug);
      r.star.textContent=fav?'★':'☆';
      r.star.setAttribute('aria-pressed',String(fav));
      r.star.setAttribute('aria-label',r.name+' お気に入り'+(fav?'解除':'登録'));
      if (!fav && chains.has(r.brand)) {
        if (!groups.has(r.brand)) {
          const root=node('details','sl-chain');
          root.open=!collapsed.has(r.brand);
          root.ontoggle=()=>root.open?collapsed.delete(r.brand):collapsed.add(r.brand);
          root.append(node('summary','',r.chain));
          groups.set(r.brand,root);
          panel.append(root);
        }
        groups.get(r.brand).append(r.row);
      } else panel.append(r.row);
    }
  }
  let lastSearch='';
  window.crStoreFilter = search=>{
    const time=new Date(Date.now()+9*3600000);
    modeText.textContent='通常予定で絞り込む（'+'日月火水木金土'[time.getUTCDay()]+'曜 '+time.toISOString().slice(11,16)+'）';
    const term=fold(search);
    for (const r of rows) {
      const actual=status(r.info,time,false);
      const index=normal.checked?status(r.info,time,true):actual;
      const day=r.info.days?.[time.toISOString().slice(0,10)];
      r.state.textContent=index===3?'受付不明':(normal.checked?'通常：':'')+labels[index];
      r.state.dataset.open=String(index===1);
      r.today.textContent=actual===3?'不明':day.kind+'・'+day.type+' '+(day.windows.map(w=>w.join('〜')).join(' / ')||'受付なし');
      if (actual!==3 && /^https:\/\//.test(day.source)) r.today.append(link(day.checked+' 公式情報',day.source));
      const hide=!matchesItem(r.card,'') || !r.search.includes(term) || !!filter && filter!==index;
      r.card.classList.toggle('hidden',hide);
      r.row.hidden=hide;
    }
    for (const group of groups.values()) {
      group.hidden=!group.querySelector('.sl-row:not([hidden])');
      if(term && term!==lastSearch) group.open=true;
    }
    lastSearch=term;
    Array.from(options.children).forEach((b,i)=>b.setAttribute('aria-pressed',String(i===filter)));
    for(const input of document.querySelectorAll('.search-input')) {
      input.dataset.original ||= input.placeholder;
      input.placeholder=currentView==='list'?'店名・@名・系列で検索':input.dataset.original;
    }
  };
  function refresh() {
    window.crStoreFilter(document.getElementById('searchInput').value);
    updateResultCount();
  }
  arrange();
  setInterval(()=>{if(currentView==='list') refresh();},30000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden && currentView==='list') refresh();});
})();
