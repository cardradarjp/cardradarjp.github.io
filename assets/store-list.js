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
  const warning = node('p','sl-note','★ はこの端末に保存され、お気に入りの店舗が先頭に並びます。');
  panel.before(warning);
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
    if (!sources.size) field('確認日・根拠');
    for(const [url,date] of sources) field('確認日・根拠',link(date+' 公式情報',url));
    field('投稿',meta.textContent);
    field('取扱種別',card.querySelectorAll('.store-panel-meta')[1]?.textContent);
    details.append(summary,fields);
    const line = node('div','sl-line');
    line.append(link('公式X','https://x.com/'+handle));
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
    return {card,row,slug,name,star,chain,brand:brand||slug,
      search:fold([name,chain,handle,brand,card.dataset.search].join(' '))};
  });
  const groups = new Map();
  const collapsed = new Set();
  const chains = new Set(rows.filter(r=>rows.some(s=>s!==r && s.brand===r.brand)).map(r=>r.brand));
  // English aliases are limited to kana used in saved shop posts.
  const kana = new Map([
    ['girafull','じらふる'], ['lotus','ろーたす'], ['poem','ぽえむ'],
    ['買取','かいとり'], ['鑑定屋','かんていや'], ['晴れる屋','はれるや'],
    ['竜星の嵐','りゅうせいのあらし'], ['大阪','おおさか'], ['難波','なんば'],
    ['日本橋','にっぽんばし'], ['販売','はんばい'], ['本店','ほんてん']
  ]);
  const collator = new Intl.Collator('ja', {numeric:true});
  function orderKey(name) {
    let text = fold(name);
    for (const [label,reading] of kana) text=text.replaceAll(label,reading);
    return (/^[ぁ-ゖ]/.test(text)?'0':'1')+text;
  }
  for (const r of rows) {
    r.nameKey=orderKey(r.name);
    r.groupKey=chains.has(r.brand)?orderKey(r.chain):r.nameKey;
  }
  function compare(a,b) {
    const favA=favorites.has(a.slug), favB=favorites.has(b.slug);
    return Number(favB)-Number(favA) ||
      (!favA && collator.compare(a.groupKey,b.groupKey)) ||
      collator.compare(a.nameKey,b.nameKey) || collator.compare(a.slug,b.slug);
  }
  function arrange() {
    panel.replaceChildren();
    groups.clear();
    for(const r of [...rows].sort(compare)) {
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
    const term=fold(search);
    for (const r of rows) {
      const hide=!matchesItem(r.card,'') || !r.search.includes(term);
      r.card.classList.toggle('hidden',hide);
      r.row.hidden=hide;
    }
    for (const group of groups.values()) {
      group.hidden=!group.querySelector('.sl-row:not([hidden])');
      if(term && term!==lastSearch) group.open=true;
    }
    lastSearch=term;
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
})();
