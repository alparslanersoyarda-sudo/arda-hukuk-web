const language = document.documentElement.lang || 'tr';
const plural = new Intl.PluralRules(language);

document.addEventListener('DOMContentLoaded', () => {
  const header = document.querySelector('header');
  if (header) {
    const updateHeaderOffset = () => document.documentElement.style.setProperty(
      '--sticky-header-offset', `${Math.ceil(header.getBoundingClientRect().height) + 12}px`
    );
    updateHeaderOffset();
    if (typeof ResizeObserver === 'function') {
      const headerObserver = new ResizeObserver(updateHeaderOffset);
      headerObserver.observe(header);
    } else {
      window.addEventListener('resize', updateHeaderOffset, { passive: true });
    }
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

function normalizeCaseNumber(value) {
  return searchText(value).trim().replace(/\s*(?:esas|e\.?|iflas)$/u, '').trim().replace(/\s*\/\s*/gu, '/');
}

function normalizeParcel(value) {
  const text = value.trim().toUpperCase();
  const th = /^TH\s*(\d+)$/.exec(text);
  return th ? 'TH ' + th[1] : text.replace(/\s*\/\s*|\s+/g, '/');
}

function matchesParcel(parcels, block, parcel) {
  if (!block && !parcel) return true;
  return parcels.some(entry => {
    const parts = entry.split('/');
    const entryBlock = parts.length === 2 ? parts[0] : '';
    const entryParcel = parts.at(-1);
    return (!block || block === entryBlock)
      && (!parcel || (parcel.includes('/') ? parcel === entry : parcel === entryParcel));
  });
}

function setupPublications(section) {
  const form = section.querySelector('[data-publication-filters]');
  if (!form) return;
  const query = form.elements.namedItem('query');
  const topic = form.elements.namedItem('topic');
  const kind = form.elements.namedItem('kind');
  const parcel = form.elements.namedItem('parcel');
  const block = form.elements.namedItem('block');
  const caseNumber = form.elements.namedItem('caseNumber');
  const year = form.elements.namedItem('year');
  const count = section.querySelector('[data-publication-count]');
  const empty = section.querySelector('[data-publication-empty]');
  if (!query || !count || !empty) return;
  const cards = Array.from(section.querySelectorAll('[data-publication]'), card => ({
    card,
    topics: (card.dataset.topic || '').split('|'),
    caseNumbers: card.dataset.caseNumbers?.split(' ') ?? [],
    years: card.dataset.years?.split(' ') ?? [],
    parcels: parcel ? Array.from(card.querySelectorAll('[data-parcel]'), item => normalizeParcel(item.textContent)) : [],
    text: searchText((card.dataset.searchName ?? card.textContent) + ' ' + (card.dataset.keywords || ''))
  }));

  function update() {
    const general = query.value.trim();
    const parcelQuery = parcel && /^(?:\d+\s*\/\s*\d+|TH\s*\d+)$/i.test(general);
    const terms = parcelQuery ? [] : searchText(general).split(/\s+/).filter(Boolean);
    const blockNumber = block?.value.trim() || '';
    const parcelNumber = normalizeParcel(parcel?.value || '');
    const exactParcel = parcelQuery ? normalizeParcel(general) : '';
    const exactCase = normalizeCaseNumber(caseNumber?.value || '');
    let visible = 0;
    for (const { card, topics, caseNumbers, years, parcels, text } of cards) {
      card.hidden = !terms.every(term => text.includes(term))
        || Boolean(topic?.value && !topics.includes(topic.value))
        || Boolean(kind?.value && card.dataset.kind !== kind.value)
        || !matchesParcel(parcels, blockNumber, parcelNumber)
        || Boolean(exactCase && !caseNumbers.includes(exactCase))
        || Boolean(year?.value && !years.includes(year.value))
        || Boolean(exactParcel && !parcels.includes(exactParcel));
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
