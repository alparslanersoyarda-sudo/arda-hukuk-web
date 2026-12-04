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
      displayDistrict(key);
      focusResult(results);
      return;
    }
    displayDistrict('');
    const card = document.getElementById(hash);
    if (card?.matches('[data-publication]')) {
      const details = card.querySelector('details');
      if (details) details.open = true;
      focusResult(card);
    }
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

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-district-map]').forEach(setupDistrictMap);
});
