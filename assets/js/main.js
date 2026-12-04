const language = document.documentElement.lang || 'tr';
const plural = new Intl.PluralRules(language);

document.addEventListener('DOMContentLoaded', () => {
  const header = document.querySelector('header');
  if (header) {
    const updateHeaderOffset = () => document.documentElement.style.setProperty(
      '--sticky-header-offset', `${Math.ceil(header.getBoundingClientRect().height) + 12}px`
    );
    updateHeaderOffset();
    const headerObserver = new ResizeObserver(updateHeaderOffset);
    headerObserver.observe(header);
  }

  const button = document.querySelector('.menu-toggle');
  const menu = document.querySelector('#ana-menu');
  const languageMenu = setupLanguageMenu();
  if (button && menu) {
    const closeMenu = () => {
      menu.classList.remove('open');
      button.setAttribute('aria-expanded', 'false');
    };
    button.addEventListener('click', () => {
      if (languageMenu) languageMenu.open = false;
      button.setAttribute('aria-expanded', String(menu.classList.toggle('open')));
    });
    languageMenu?.addEventListener('toggle', () => {
      if (languageMenu.open) closeMenu();
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && button.offsetWidth && menu.classList.contains('open')) {
        closeMenu();
        button.focus();
      }
    });
  }

  document.querySelectorAll('[data-publications]').forEach(setupPublications);
});

function setupLanguageMenu() {
  const switcher = document.querySelector('.language-switcher');
  const active = switcher?.querySelector('a[aria-current="true"]');
  if (!active) return null;

  const details = document.createElement('details');
  details.className = switcher.className;

  const summary = document.createElement('summary');
  const name = active.textContent.trim();
  summary.setAttribute('aria-label', `${switcher.getAttribute('aria-label')}, ${name}`);
  for (const [className, value] of [
    ['language-globe', '🌐'],
    ['language-name', name],
    ['language-code', active.hreflang.toUpperCase()],
  ]) {
    const part = document.createElement('span');
    part.className = className;
    part.textContent = value;
    part.setAttribute('aria-hidden', 'true');
    summary.append(part);
  }

  const choices = document.createElement('div');
  choices.className = 'language-choices';
  choices.append(...switcher.children);
  details.append(summary, choices);
  switcher.replaceWith(details);

  details.addEventListener('keydown', event => {
    if (event.key === 'Escape' && details.open) {
      details.open = false;
      summary.focus();
      event.stopPropagation();
    }
  });
  document.addEventListener('click', event => {
    if (details.open && !details.contains(event.target)) details.open = false;
  });

  return details;
}

function searchText(value) {
  return value.toLocaleLowerCase(language).normalize('NFD').replace(/\p{M}/gu, '').replaceAll('ı', 'i');
}

function setupPublications(section) {
  const form = section.querySelector('[data-publication-filters]');
  const query = form.elements.namedItem('query');
  const topic = form.elements.namedItem('topic');
  const kind = form.elements.namedItem('kind');
  const parcel = form.elements.namedItem('parcel');
  const count = section.querySelector('[data-publication-count]');
  const empty = section.querySelector('[data-publication-empty]');
  const cards = Array.from(section.querySelectorAll('[data-publication]'), card => ({
    card,
    topics: card.dataset.topic.split('|'),
    parcels: parcel ? Array.from(card.querySelectorAll('[data-parcel]'), item => item.textContent.trim()) : [],
    text: searchText(card.textContent + ' ' + (card.dataset.keywords || ''))
  }));

  function update() {
    const terms = searchText(query.value).trim().split(/\s+/).filter(Boolean);
    const parcelInput = parcel?.value.trim() || '';
    const thParcel = /^th\s*(\d+)$/i.exec(parcelInput);
    const parcelNumber = thParcel ? 'TH ' + thParcel[1] : parcelInput.replace(/\s*\/\s*|\s+/g, '/');
    let visible = 0;
    for (const { card, topics, parcels, text } of cards) {
      card.hidden = !terms.every(term => text.includes(term))
        || Boolean(topic?.value && !topics.includes(topic.value))
        || Boolean(kind?.value && card.dataset.kind !== kind.value)
        || Boolean(parcelNumber && !parcels.includes(parcelNumber));
      if (!card.hidden) visible++;
    }
    const unit = count.getAttribute(`data-count-${plural.select(visible)}`) || count.dataset.publicationCount || 'yayın';
    count.textContent = `${visible} ${unit}`;
    empty.hidden = visible !== 0;
  }

  form.addEventListener('input', update);
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('reset', () => setTimeout(update, 0));
  form.hidden = false;
  update();
}
