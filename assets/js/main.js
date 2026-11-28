document.addEventListener('DOMContentLoaded', () => {
  const button = document.querySelector('.menu-toggle');
  const menu = document.querySelector('.menu');
  if (button && menu) {
    button.setAttribute('aria-expanded', 'false');
    button.setAttribute('aria-label', 'Menüyü aç veya kapat');
    button.addEventListener('click', () => {
      const isOpen = menu.classList.toggle('open');
      button.setAttribute('aria-expanded', String(isOpen));
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && menu.classList.contains('open') && button.offsetWidth > 0) {
        menu.classList.remove('open');
        button.setAttribute('aria-expanded', 'false');
        button.focus();
      }
    });
  }

  document.querySelectorAll('[data-publications]').forEach(setupPublications);
});

function searchText(value) {
  return value.toLocaleLowerCase('tr').normalize('NFD').replace(/\p{M}/gu, '').replaceAll('ı', 'i');
}

function setupPublications(section) {
  const form = section.querySelector('[data-publication-filters]');
  const query = form.elements.namedItem('query');
  const topic = form.elements.namedItem('topic');
  const kind = form.elements.namedItem('kind');
  const count = section.querySelector('[data-publication-count]');
  const unit = count.dataset.publicationCount || 'yayın';
  const empty = section.querySelector('[data-publication-empty]');
  const cards = [...section.querySelectorAll('[data-publication]')].map(card => ({
    card,
    topics: card.dataset.topic.split('|'),
    text: searchText(card.textContent + ' ' + (card.dataset.keywords || ''))
  }));

  function update() {
    const terms = searchText(query.value).trim().split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const { card, topics, text } of cards) {
      const matchesTopic = !topic?.value || topics.includes(topic.value);
      const matchesKind = !kind?.value || card.dataset.kind === kind.value;
      const matchesQuery = terms.every(term => text.includes(term));
      card.hidden = !(matchesTopic && matchesKind && matchesQuery);
      if (!card.hidden) visible++;
    }
    count.textContent = `${visible} ${unit}`;
    empty.hidden = visible > 0;
  }

  form.addEventListener('input', update);
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('reset', () => setTimeout(update, 0));
  form.hidden = false;
  update();
}
