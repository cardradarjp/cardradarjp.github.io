(()=>{
"use strict";
if(location.pathname!=="/stores/dragonstar-nihonbashi-3.html")return;
const data={"timeline":["<article class=\"post-with-source-rail timeline-post store-timeline-post\" data-cardradar-pilot=\"2134523104487436711\">\n  <div class=\"timeline-head\">\n    <div class=\"timeline-store\">ドラスタ 日本橋3号店</div>\n    <div class=\"timeline-meta\">確認：12/20 14:35<span class=\"timeline-type\">　シングル</span></div>\n  </div>\n\n  <div class=\"timeline-images post-photo-rail\" id=\"post-rail-detail-2134523104487436711\" data-post-photo-rail aria-label=\"買取表画像と投稿本文\"><div class=\"post-source-note post-body-card\" id=\"post-rail-detail-2134523104487436711-body-2134523104487436711\" data-cr-source=\"2134523104487436711\" data-cr-photo=\"post-rail-detail-2134523104487436711-first-2134523104487436711\" data-cr-url=\"https://x.com/ds_nipponbashi3/status/2134523104487436711\" data-cr-fixture=\"false\" tabindex=\"-1\" aria-label=\"投稿本文\">\n      <p class=\"post-body-label\">投稿本文</p>\n      <section class=\"local-post-source\" aria-label=\"投稿元\"><a class=\"local-author\" href=\"https://x.com/ds_nipponbashi3\">\n          <img width=\"40\" height=\"40\" src=\"https://pbs.twimg.com/profile_images/1722789297957605376/APTfmUbs_normal.jpg\" alt=\"\">\n          <span><strong>ドラゴンスター日本橋3号店</strong><small>@ds_nipponbashi3</small></span></a>\n          <a class=\"local-x\" href=\"https://x.com/ds_nipponbashi3/status/2134523104487436711\" aria-label=\"Xで見る\"><img src=\"/assets/cardradar-source-x.png\" width=\"18\" height=\"18\" alt=\"X\"></a>\n      <div class=\"local-text\" id=\"post-rail-detail-2134523104487436711-body-2134523104487436711-text\">🔥🔥🔥\n🔥ドラ　🔥\n🔥スタ　🔥\n🔥３号　🔥\n🔥🔥🔥　ORASTA‼️\n\n🔥🔥<a href=\"https://x.com/search?q=%23%E3%83%9D%E3%82%B1%E3%83%A2%E3%83%B3%E3%82%AB%E3%83%BC%E3%83%89\">#ポケモンカード</a>　高価買取🔥🔥\n🔥🔥12/17更新Ver.🔥🔥\n\n本日も買取キャンペーン継続中❗❗\n生憎のお天気ですが、是非、お持ち込み下さい❗❗\n\nｹﾞﾝｶﾞｰVMAX(ﾎｲﾙ)(020/019)[SA] ￥250,000\nﾃﾞﾃﾞﾝﾈGX(175/173 SR)[SA] ￥20,000\nﾌﾞｰｽﾀｰV(073/069 SR)[SA] ￥15,000\n\n※商品の状態や、在庫状況により減額の可能性があり、表示価格の適用外となる場合がございます。\n\n＃ポケカ　＃ドラ３号</div>\n      <button class=\"post-source-jump post-source-expand\" type=\"button\" aria-expanded=\"false\" aria-controls=\"post-rail-detail-2134523104487436711-body-2134523104487436711-text\" hidden>さらに表示</button>\n      <div class=\"post-links\"><a class=\"post-permalink\" href=\"https://x.com/ds_nipponbashi3/status/2134523104487436711\"><time datetime=\"2026-12-20T05:35:40+00:00\">2026/12/20 14:35 JST</time></a> · <a class=\"view-on-x\" href=\"https://x.com/ds_nipponbashi3/status/2134523104487436711\">Xで見る</a></div></section>\n      <button class=\"post-source-jump post-source-back\" type=\"button\" data-rail=\"post-rail-detail-2134523104487436711\" data-direction=\"images\" data-cr-source=\"2134523104487436711\">写真に戻る</button>\n    </div>\n\n    <button class=\"timeline-image\" id=\"post-rail-detail-2134523104487436711-first-2134523104487436711\" type=\"button\" onclick=\"openMedia('ds-dora3-single_2134523104487436711_0')\">\n      <img src=\"https://pbs.twimg.com/media/HZ9ZcquWgAAGM5y.jpg\" alt=\"ドラスタ 日本橋3号店の買取表画像 1\" width=\"2172\" height=\"2560\" loading=\"lazy\" decoding=\"async\">\n      <span class=\"zoom-badge\">拡大</span>\n      <span class=\"image-count\">画像 1 / 1</span>\n      <span class=\"landscape-hint\">横スクロールで確認</span>\n    </button>\n\n  </div><div class=\"post-source-shortcut\"><button class=\"post-source-jump\" type=\"button\" data-rail=\"post-rail-detail-2134523104487436711\" data-direction=\"source\" hidden>投稿本文</button></div>\n</article>"],"stores":[],"media":{"ds-dora3-single_2134523104487436711_0":{"image_url":"https://pbs.twimg.com/media/HZ9ZcquWgAAGM5y.jpg","tweet_url":"https://x.com/ds_nipponbashi3/status/2134523104487436711","summary":"🔥🔥🔥 🔥ドラ 🔥 🔥スタ 🔥 🔥３号 🔥 🔥🔥🔥 ORASTA‼️ 🔥🔥#ポケモンカード 高価買取🔥🔥 🔥🔥12/17更新Ver.🔥🔥 本日も買取キャンペーン継続中❗❗ 生憎のお...","type_label":"シングル"}}};
const detail=true;
function fragments(markup) {
  const temp=document.createElement('template'); temp.innerHTML=markup; return temp.content;
}
function mount() {
  const timeline=document.querySelector(detail?'.store-timeline-list':'#timelineList');
  const keys=detail?(typeof MEDIA_ITEMS==='object'?MEDIA_ITEMS:null):(typeof TIMELINE_MEDIA==='object'?TIMELINE_MEDIA:null);
  if(!timeline||!keys||timeline.querySelector('[data-cardradar-pilot]')||Object.keys(data.media).some(k=>Object.hasOwn(keys,k)))return;

  function showAttribution(target, body) {
    if(!target||!body)return;
    const profile=body.querySelector('.local-author'), x=body.querySelector('.local-x');
    if(!profile||!x)return;
    const line=document.createElement('div');line.className='cr-pilot-attribution';
    line.append(profile.cloneNode(true),x.cloneNode(true));
    target.prepend(line);
  }
  const art=fragments(data.timeline.join(''));
  if (art.children.length!==data.timeline.length)return;
  for(const post of art.children) showAttribution(post.querySelector('.timeline-head'),post.querySelector('.post-body-card'));
  const stores=[];
  for(const s of data.stores){
    const name='ドラスタ 日本橋'+s.slug.slice(-1)+'号店 ';
    const group=Array.from(document.querySelectorAll('.store-group')).find(g=>g.dataset.search?.startsWith(name));
    const rail=group?.querySelector('.store-post-carousel');
    if(!rail||rail.hasAttribute('data-post-photo-rail'))return;
    const addition=fragments(s.html.join(''));
    const bodyById=new Map(Array.from(addition.querySelectorAll('.post-body-card')).map(x=>[x.dataset.crSource,x]));
    for(const card of addition.querySelectorAll('.store-post-card')){
      showAttribution(card.querySelector('.store-post-meta'),bodyById.get(card.dataset.crSource));
    }
    stores.push({s,group,rail,addition});
  }
  const css=document.createElement('link');css.rel='stylesheet';css.href='/assets/cardradar-photo-pilot.css?v=1';
  css.addEventListener('load',()=>{
    Object.assign(keys,data.media);
    timeline.prepend(art);
    for (const {s,group,rail,addition} of stores){
      rail.prepend(addition);rail.id=s.railId;rail.setAttribute('data-post-photo-rail','');
      rail.setAttribute('aria-label','買取表画像と投稿本文');
      rail.after(fragments(s.shortcut));
      const latest=group.querySelector('.store-group-meta span:first-child');
      if(latest){const txt='最新日：'+s.latest.slice(5).replace('-','/');latest.textContent=txt;
        const template=group.dataset.defaultMetaHtml;
        if(template)group.dataset.defaultMetaHtml=template.replace(/最新日：\d{2}\/\d{2}/,txt);
      }
    }
    if(!detail&&typeof applyFilters==='function')applyFilters();
    if(typeof setupScrollIndicators==='function')setupScrollIndicators();
    const railScript=document.createElement('script');railScript.src='/assets/cardradar-photo-pilot.js?v=1';
    document.head.append(railScript);
  },{once:true});
  document.head.append(css);
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});
else mount();

})();
