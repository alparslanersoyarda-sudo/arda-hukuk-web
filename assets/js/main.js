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
  if (button && menu) {
    button.addEventListener('click', () => {
      button.setAttribute('aria-expanded', String(menu.classList.toggle('open')));
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && button.offsetWidth && menu.classList.contains('open')) {
        menu.classList.remove('open');
        button.setAttribute('aria-expanded', 'false');
        button.focus();
      }
    });
  }

  document.querySelectorAll('[data-publications]').forEach(setupPublications);
});

function searchText(value) {
  return value.toLocaleLowerCase(language).normalize('NFD').replace(/\p{M}/gu, '').replaceAll('ı', 'i');
}

function setupPublications(section) {
  const form = section.querySelector('[data-publication-filters]');
  const query = form.elements.namedItem('query');
  const topic = form.elements.namedItem('topic');
  const kind = form.elements.namedItem('kind');
  const count = section.querySelector('[data-publication-count]');
  const empty = section.querySelector('[data-publication-empty]');
  const cards = Array.from(section.querySelectorAll('[data-publication]'), card => ({
    card,
    topics: card.dataset.topic.split('|'),
    text: searchText(card.textContent + ' ' + (card.dataset.keywords || ''))
  }));

  function update() {
    const terms = searchText(query.value).trim().split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const { card, topics, text } of cards) {
      card.hidden = !terms.every(term => text.includes(term))
        || Boolean(topic?.value && !topics.includes(topic.value))
        || Boolean(kind?.value && card.dataset.kind !== kind.value);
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
