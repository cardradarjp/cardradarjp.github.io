(() => {
  const DATA_URL = 'manual_posts.json';
  const WIDGETS_URL = 'https://platform.twitter.com/widgets.js';
  const normalizeName = value => String(value || '').replace(/[\s　]/g, '');
  const typeMap = {'シングル':'x_post_single','BOX':'x_post_box','定額':'x_post_fixed','PSA・鑑定品':'x_post_psa','未分類':'x_post_other'};

  const ensureStyles = () => {
    if (document.getElementById('manual-posts-integration-style')) return;
    const style = document.createElement('style');
    style.id = 'manual-posts-integration-style';
    style.textContent = `
      .manual-post-card{min-width:min(86vw,430px);height:auto!important;min-height:0!important;align-self:flex-start;padding:12px;border:1px solid rgba(255,255,255,.14);border-radius:16px;background:linear-gradient(180deg,rgba(31,39,52,.98),rgba(17,22,31,.98));scroll-snap-align:start}
      .manual-post-card .manual-post-badge{display:inline-flex;margin:2px 2px 10px;padding:4px 9px;border:1px solid rgba(255,255,255,.14);border-radius:999px;font-size:11px;font-weight:800}
      .manual-post-card .manual-post-embed{width:100%;min-height:120px}
      .manual-post-card .twitter-tweet,.manual-post-card iframe{margin:0 auto!important;max-width:100%!important}
      .manual-post-card .manual-post-fallback{display:grid;gap:10px;padding:14px;color:#d8dee8;font-size:13px;line-height:1.65}
      .manual-post-card .manual-post-fallback a{display:flex;align-items:center;justify-content:center;min-height:46px;border-radius:12px;background:#eef3fa;color:#10141c;text-decoration:none;font-weight:800}
    `;
    document.head.appendChild(style);
  };

  const loadWidgets = () => new Promise((resolve, reject) => {
    if (window.twttr?.widgets?.load) return resolve(window.twttr);
    const finish = () => window.twttr?.widgets?.load ? resolve(window.twttr) : reject(new Error('X widgets API unavailable'));
    const existing = [...document.scripts].find(script => script.src === WIDGETS_URL);
    if (existing) {
      existing.addEventListener('load', finish, {once:true});
      existing.addEventListener('error', reject, {once:true});
      setTimeout(() => window.twttr?.widgets?.load && resolve(window.twttr), 0);
      return;
    }
    const script = document.createElement('script');
    script.src = WIDGETS_URL;
    script.async = true;
    script.charset = 'utf-8';
    script.addEventListener('load', finish, {once:true});
    script.addEventListener('error', reject, {once:true});
    document.head.appendChild(script);
  });

  const findStoreGroup = storeName => {
    const target = normalizeName(storeName);
    return [...document.querySelectorAll('.store-group')].find(group => normalizeName(group.querySelector('.store-group-name')?.textContent || '') === target);
  };

  const makeFallback = item => {
    const fallback = document.createElement('div');
    fallback.className = 'manual-post-fallback';
    const message = document.createElement('div');
    message.textContent = item.oembedError ? 'Xの埋め込み情報を取得できませんでした。Xで投稿を確認してください。' : '埋め込みを読み込めませんでした。Xで投稿を確認してください。';
    const link = document.createElement('a');
    link.href = item.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = 'Xで投稿を開く';
    fallback.append(message, link);
    return fallback;
  };

  const makeCard = item => {
    const article = document.createElement('article');
    article.className = 'manual-post-card store-post-card';
    article.dataset.status = item.statusId || '';
    article.dataset.store = item.store || '';
    article.dataset.types = typeMap[item.category] || 'x_post_other';
    article.dataset.manualPost = 'true';
    const badge = document.createElement('div');
    badge.className = 'manual-post-badge';
    badge.textContent = `手動登録・${item.category || '未分類'}`;
    const embed = document.createElement('div');
    embed.className = 'manual-post-embed';
    if (item.oembedHtml) embed.innerHTML = item.oembedHtml;
    article.append(badge, embed);
    article._manualItem = item;
    return article;
  };

  const renderEmbeds = async cards => {
    if (!cards.length) return;
    try {
      const twttr = await loadWidgets();
      await Promise.all(cards.map(async card => {
        const item = card._manualItem;
        const embed = card.querySelector('.manual-post-embed');
        if (!item.oembedHtml) {
          embed.replaceChildren(makeFallback(item));
          return;
        }
        try {
          await twttr.widgets.load(embed);
          await new Promise(resolve => setTimeout(resolve, 1800));
          if (!embed.querySelector('iframe')) embed.replaceChildren(makeFallback(item));
        } catch (error) {
          console.warn('CardRadar oEmbed render failed.', item.statusId, error);
          embed.replaceChildren(makeFallback(item));
        }
      }));
    } catch (error) {
      console.warn('CardRadar X widgets could not be loaded.', error);
      cards.forEach(card => card.querySelector('.manual-post-embed').replaceChildren(makeFallback(card._manualItem)));
    }
  };

  const integrate = async () => {
    if (!document.getElementById('storeGroupList')) return;
    ensureStyles();
    try {
      const response = await fetch(`${DATA_URL}?t=${Date.now()}`, {cache:'no-store'});
      if (!response.ok) return;
      const items = await response.json();
      const cards = [];
      items.forEach(item => {
        // Keep archived manual Dragon Star items in storage, not in the live list.
        const isDragonStar = /^(ドラスタ|ドラゴンスター)/.test(normalizeName(item?.store));
        if (isDragonStar && /^\d{4}-\d{2}-\d{2}/.test(item?.registeredAt || '') && item.registeredAt.slice(0,10) < '2026-12-20') return;
        if (!item?.statusId || document.querySelector(`[data-manual-post="true"][data-status="${CSS.escape(String(item.statusId))}"]`)) return;
        const group = findStoreGroup(item.store);
        const account = group?.dataset.manualAccount;
        if (account && account.toLowerCase() !== String(item.account).toLowerCase()) return;
        let rail = group?.querySelector('.store-post-carousel');
        if (!rail && account) {
          rail = document.createElement('div');
          rail.className = 'store-post-carousel';
          group.append(rail);
          delete group.dataset.waiting;
          group.classList.remove('is-waiting');
          group.querySelector('.store-status-badge')?.remove();
          group.dataset.defaultMeta = group.dataset.expandedMeta = '手動登録';
          group.querySelector('.store-group-meta').textContent = '手動登録';
        }
        if (!rail) return;
        const card = makeCard(item);
        if (typeof postTime === 'function') {
          card.dataset.brand = group.dataset.brand;
          card.dataset.search = [item.store, item.category, account ? '@' + item.account : item.account].join(' ');
          card.dataset.rangeExpanded = '1';
          card.dataset.rangeDefault = '1';
        }
        rail.prepend(card);
        cards.push(card);
        group.dataset.types = `${group.dataset.types || ''} ${typeMap[item.category] || 'x_post_other'}`.trim();
      });
      if (cards.length && typeof postTime === 'function') applyFilters();
      await renderEmbeds(cards);
    } catch (error) {
      console.warn('CardRadar manual posts could not be loaded.', error);
    }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', integrate, {once:true});
  else integrate();
})();

/* Load the separately verified photo-only rollout on the area page. */
if (['/osaka-nihonbashi.html', '/osaka-nihonbashi'].includes(location.pathname)) {
  const cardRadarPhotoPilot = document.createElement('script');
  cardRadarPhotoPilot.src = '/assets/cardradar-photo-osaka-nihonbashi.js?v=20261227-190';
  document.head.append(cardRadarPhotoPilot);
}
