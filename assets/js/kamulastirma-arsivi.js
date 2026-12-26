function makeCopyButton(label, getHash) {
  const wrapper = document.createElement('div');
  wrapper.className = 'archive-share';
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  const status = document.createElement('span');
  status.setAttribute('role', 'status');
  wrapper.append(button, status);

  button.addEventListener('click', async () => {
    const url = new URL(location.pathname, location.origin);
    url.hash = getHash();
    wrapper.querySelector('input')?.remove();
    status.textContent = '';
    try {
      await navigator.clipboard.writeText(url.href);
      status.textContent = 'Bağlantı kopyalandı.';
    } catch {
      const field = document.createElement('input');
      field.readOnly = true;
      field.value = url.href;
      field.setAttribute('aria-label', label);
      wrapper.append(field);
      field.focus();
      field.select();
      status.textContent = 'Seçili bağlantıyı kopyalayabilirsiniz.';
    }
  });
  return wrapper;
}

function setupDistrictMap(panel) {
  const archive = panel.closest('[data-publications]');
  const form = archive.querySelector('[data-publication-filters]');
  const select = form.elements.namedItem('topic');
  const results = archive.querySelector('#ilce-sonuclari');
  const cards = archive.querySelectorAll('[data-publication]');
  const districtShare = archive.querySelector('[data-share-district]');
  for (const card of cards) {
    card.append(makeCopyButton('Bu ilanın bağlantısını kopyala', () => '#' + card.id));
  }
  districtShare.append(makeCopyButton('İlçenin bağlantısını kopyala', () => '#ilce-' + select.value));
  const totals = new Map();
  for (const card of cards) {
    for (const key of new Set(card.dataset.topic.split('|'))) {
      totals.set(key, (totals.get(key) || 0) + 1);
    }
  }

  const controls = [];
  const index = panel.querySelector('[data-map-index]');
  const other = panel.querySelector('[data-map-other]');
  for (const option of select.options) {
    const key = option.value;
    const name = key ? option.text : 'Tüm kayıtlar';
    const count = key ? totals.get(key) || 0 : cards.length;
    const region = key && panel.querySelector(`g[data-map-key="${key}"]`);
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.mapKey = key;
    const number = document.createElement('span');
    number.textContent = count;
    button.append(name, number);
    const label = `${name}, ${count} kayıt`;
    button.setAttribute('aria-label', label);
    (region ? index : other).append(button);
    controls.push(button);
    if (region) {
      region.setAttribute('aria-label', label);
      panel.querySelector(`[data-label-key="${key}"] .map-count`).textContent = count;
      if (count >= 2) region.classList.add('map-multiple');
      if (count >= 5) region.classList.add('map-many');
      controls.push(region);
    }
  }

  function syncSelection() {
    districtShare.hidden = !select.value;
    for (const control of controls) {
      control.setAttribute('aria-pressed', String(control.dataset.mapKey === select.value));
    }
  }

  function displayDistrict(key) {
    form.reset();
    select.value = key;
    form.dispatchEvent(new Event('input', { bubbles: true }));
    syncSelection();
  }

  function setAddress(hash, push) {
    const url = new URL(location.href);
    if (url.hash === hash) return;
    url.hash = hash;
    if (push) history.pushState(null, '', url);
    else history.replaceState(null, '', url);
  }

  function focusResult(target) {
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: 'start' });
  }

  function selectDistrict(key) {
    displayDistrict(key);
    setAddress(key ? '#ilce-' + key : '#ilce-sonuclari', true);
    focusResult(results);
  }

  function restoreAddress() {
    const hash = location.hash.slice(1);
    const key = hash.startsWith('ilce-') ? hash.slice(5) : '';
    if (key && Array.from(select.options).some(option => option.value === key)) {
      if (select.value !== key) displayDistrict(key);
      focusResult(results);
      return;
    }
    if (!hash || hash === 'ilce-sonuclari') {
      displayDistrict('');
      return;
    }

    const card = document.getElementById(hash);
    if (!card?.matches('[data-publication]')) return;
    displayDistrict('');
    const details = card.querySelector('details');
    if (details) details.open = true;
    focusResult(card);
  }

  panel.addEventListener('click', event => {
    const control = event.target.closest('[data-map-key], [data-label-key]');
    if (control) selectDistrict(control.dataset.mapKey ?? control.dataset.labelKey);
  });
  panel.addEventListener('keydown', event => {
    if (!event.target.matches('g[data-map-key]')) return;
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    selectDistrict(event.target.dataset.mapKey);
  });
  select.addEventListener('input', () => {
    syncSelection();
    setAddress(select.value ? '#ilce-' + select.value : '#ilce-sonuclari', false);
  });
  form.addEventListener('click', event => {
    if (event.target.closest('[type="reset"]')) setAddress('#ilce-sonuclari', false);
  });
  window.addEventListener('hashchange', restoreAddress);
  form.addEventListener('reset', () => setTimeout(syncSelection, 0));
  syncSelection();
  panel.hidden = false;
  restoreAddress();
}

function setupRecentNotices(section) {
  const cards = [...section.closest('[data-publications]').querySelectorAll('article[data-publication][data-kind]:not([data-kind="karar"])')];
  const notices = cards.map(card => ({
    card,
    added: card.querySelector('[data-archive-added]'),
    published: card.querySelector('[data-archive-published]'),
  })).filter(notice => notice.added && notice.published);
  notices.sort((a, b) => b.added.dateTime.localeCompare(a.added.dateTime)
    || b.published.dateTime.localeCompare(a.published.dateTime));
  const list = section.querySelector('ol');
  for (const { card, added, published } of notices.slice(0, 3)) {
    const item = document.createElement('li');
    const title = document.createElement('a');
    title.href = '#' + card.id;
    title.textContent = card.querySelector('h3').textContent.trim();
    item.append(title);
    for (const [label, date] of [['Yayım tarihi', published], ['Arşive eklenme tarihi', added]]) {
      const line = document.createElement('p');
      line.append(label + ' ', date.cloneNode(true));
      item.append(line);
    }
    list.append(item);
  }
  list.addEventListener('click', event => {
    const link = event.target.closest('a');
    if (link?.hash === location.hash) window.dispatchEvent(new Event('hashchange'));
  });
  section.hidden = list.childElementCount === 0;
}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-archive-recent]').forEach(setupRecentNotices);
  document.querySelectorAll('[data-district-map]').forEach(setupDistrictMap);
});


// Keep the actual search form before the long map and recent-record lists on
// phones. The original desktop order is restored on resize; records are never
// duplicated and all controls remain in the same data-publications section.
document.addEventListener('DOMContentLoaded', () => {
  const map = document.querySelector('[data-district-map]');
  const recent = document.querySelector('[data-archive-recent]');
  const tools = document.querySelector('.archive-tools');
  if (!map || !recent || !tools) return;
  const narrow = matchMedia('(max-width: 800px)');
  const mapSlot = document.createComment('district map position');
  const recentSlot = document.createComment('recent records position');
  map.before(mapSlot);
  recent.before(recentSlot);
  const panel = document.createElement('details');
  panel.className = 'archive-mobile-supplement';
  const summary = document.createElement('summary');
  summary.textContent = 'İlçe haritası ve son eklenen ilanlar';
  panel.append(summary);
  function layoutArchive() {
    if (narrow.matches && !panel.isConnected) {
      tools.after(panel);
      panel.append(map, recent);
    } else if (!narrow.matches && panel.isConnected) {
      mapSlot.after(map);
      recentSlot.after(recent);
      panel.remove();
    }
  }
  function revealLinkedSupplement() {
    if (!panel.isConnected || !location.hash) return;
    const target = document.getElementById(location.hash.slice(1));
    if (target && panel.contains(target)) {
      panel.open = true;
      requestAnimationFrame(() => target.scrollIntoView({block:'start'}));
    }
  }
  narrow.addEventListener('change', () => { layoutArchive(); revealLinkedSupplement(); });
  window.addEventListener('hashchange', revealLinkedSupplement);
  layoutArchive();
  revealLinkedSupplement();
});
