(() => {
  const form = document.querySelector('[data-home-search]');
  if (!form) return;

  const tools = form.closest('.home-hero-layout');
  const input = form.elements.namedItem('query');
  const status = tools.querySelector('[role="status"]');
  const suggestionsHeading = tools.querySelector('.home-search-suggestions');
  const results = tools.querySelector('.home-search-results');
  const picker = tools.querySelector('.document-picker');
  const pickerSummary = picker.querySelector('summary');
  const archiveLink = tools.querySelector('[data-archive-search]');
  const sources = [
    ['dava-rehberleri.html', form.dataset.guideLabel],
    ['makaleler.html', form.dataset.articleLabel],
    ['calisma-alanlari.html', form.dataset.areaLabel],
  ];
  const featuredGuides = [
    'tapu-davasi-belge-kontrolu',
    'kira-davalari-ilk-basvuru-rehberi',
    'kamulastirma-bilirkisi-raporu-incelemesi',
    'vekaletname-rehberi',
  ].map(slug => `dava-rehberleri/${slug}.html`);
  const normalize = value => searchText(value).replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const aliasesByPath = new Map([
    [featuredGuides[1], form.dataset.rentalAliases.split('|').map(normalize)],
    [featuredGuides[3], form.dataset.proxyAliases.split('|').map(normalize)],
  ]);
  const shortcut = tools.querySelector('a[href][data-search-aliases]');
  const shortcutPath = shortcut?.getAttribute('href').split('#')[0];
  if (shortcutPath) aliasesByPath.set(shortcutPath, shortcut.dataset.searchAliases.split('|').map(normalize));
  const catalogRequests = new Map();
  let timer;
  let revision = 0;
  if (archiveLink) sources.push([archiveLink.href, archiveLink.dataset.archiveSearch]);

  async function readCatalog([path, label]) {
    const url = new URL(path, document.baseURI);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);
    let html;
    try {
      const response = await fetch(url, { signal: controller.signal });
      if (!response.ok) throw new Error(`Catalog unavailable: ${path}`);
      html = await response.text();
    } finally {
      clearTimeout(timeout);
    }

    const catalog = new DOMParser().parseFromString(html, 'text/html');
    const cards = [...catalog.querySelectorAll('article[data-publication]')];
    if (!cards.length) throw new Error(`Catalog is empty: ${path}`);

    return cards.map(card => {
      const heading = card.querySelector('h3');
      const href = heading.querySelector('a[href]')?.getAttribute('href') || '#' + card.id;
      const title = heading.textContent.trim();
      const titleText = normalize(title);
      const summary = card.querySelector('.publication-summary')?.textContent.trim() || '';
      const topic = card.querySelector('.publication-topic')?.textContent || '';
      const catalogAliases = (card.dataset.searchAliases || '').split('|').map(normalize).filter(Boolean);
      const aliases = [...(aliasesByPath.get(href) || []), ...catalogAliases];
      const references = Array.from(card.querySelectorAll('[data-parcel], [data-case]'), el => el.textContent.trim());
      return {
        title,
        titleText,
        label,
        href: href === shortcutPath ? shortcut.href : new URL(href, url).href,
        searchSection: card.dataset.searchSection,
        path: href,
        references,
        archiveRecord: path === archiveLink?.href,
        aliases,
        terms: [...new Set(normalize([title, topic, ...aliases].join(' ')).split(' '))],
        text: normalize([title, topic, summary, card.dataset.keywords || '', ...aliases, ...references].join(' ')),
      };
    });
  }

  function loadCatalog(source) {
    const [path] = source;
    if (!catalogRequests.has(path)) {
      const request = readCatalog(source).catch(error => {
        catalogRequests.delete(path);
        throw error;
      });
      catalogRequests.set(path, request);
    }
    return catalogRequests.get(path);
  }

  async function loadIndex() {
    const catalogs = await Promise.allSettled(sources.map(loadCatalog));
    return {
      entries: catalogs.flatMap(catalog => catalog.status === 'fulfilled' ? catalog.value : []),
      partial: catalogs.some(catalog => catalog.status === 'rejected'),
    };
  }

  function findMatches(entries, query, references) {
    const terms = query.split(' ');
    return entries
      .filter(entry => references.every(ref => entry.references.includes(ref))
        && terms.every(term => entry.text.includes(term)))
      .map(entry => ({
        entry,
        score: (entry.aliases.includes(query) ? 100 : 0)
          + (entry.titleText.includes(query) ? 10 : 0)
          + terms.filter(term => entry.titleText.includes(term)).length,
      }))
      .sort((left, right) => right.score - left.score)
      .map(({ entry }) => {
        if (!entry.searchSection || !entry.aliases.includes(query)) return entry;
        const destination = new URL(entry.href);
        destination.hash = entry.searchSection;
        return { ...entry, href: destination.href };
      });
  }

  function editDistance(word, other) {
    let row = Array.from({ length: other.length + 1 }, (_, index) => index);
    for (const [index, letter] of Array.from(word).entries()) {
      const next = [index + 1];
      for (const [column, candidate] of Array.from(other).entries()) {
        next.push(Math.min(next[column] + 1, row[column + 1] + 1, row[column] + Number(letter !== candidate)));
      }
      row = next;
    }
    return row[other.length];
  }

  function suggest(entries, query) {
    const terms = query.split(' ');
    const ranked = entries.map(entry => {
      let score = 0;
      for (const term of terms) {
        if (entry.terms.includes(term)) {
          score += 3;
          continue;
        }
        const maxDistance = term.length >= 9 ? 2 : term.length >= 4 ? 1 : 0;
        if (maxDistance && entry.terms.some(word =>
          Math.abs(word.length - term.length) <= maxDistance && editDistance(term, word) <= maxDistance
        )) score++;
      }
      return { entry, score };
    }).filter(match => match.score > 0).sort((left, right) => right.score - left.score);

    if (ranked.length) {
      return {
        entries: ranked.filter(match => match.score === ranked[0].score).slice(0, 4).map(match => match.entry),
        heading: form.dataset.suggestionsLabel,
      };
    }
    return {
      entries: featuredGuides.map(path => entries.find(entry => entry.path === path)).filter(Boolean),
      heading: form.dataset.featuredLabel,
    };
  }

  function renderMatches(matches, suggestion, partial) {
    const visible = suggestion?.entries || matches;
    const items = visible.map(({ title, href, label }) => {
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = href;
      link.textContent = title;
      const type = document.createElement('span');
      type.textContent = label;
      link.append(type);
      item.append(link);
      return item;
    });
    results.replaceChildren(...items);
    results.hidden = items.length === 0;
    suggestionsHeading.textContent = suggestion?.heading || '';
    suggestionsHeading.hidden = !suggestion || items.length === 0;
    let message = `${form.dataset.countLabel} (${matches.length})`;
    if (partial) message += '. ' + form.dataset.partialLabel;
    else if (!matches.length) message += '. ' + form.dataset.emptyLabel;
    status.textContent = message;
  }

  async function runSearch(query, references, currentRevision, submitted) {
    status.textContent = form.dataset.loadingLabel;
    try {
      const { entries, partial } = await loadIndex();
      if (currentRevision !== revision) return;
      if (!entries.length) {
        status.textContent = form.dataset.errorLabel;
        return;
      }
      const matches = findMatches(entries, query, references);
      if (submitted && matches.length === 1 && matches[0].archiveRecord && (!partial || references.length)) {
        window.location.assign(matches[0].href);
        return;
      }
      const suggestions = matches.length || references.length ? null : suggest(entries, query);
      renderMatches(matches, suggestions, partial);
    } catch {
      if (currentRevision === revision) status.textContent = form.dataset.errorLabel;
    }
  }

  function queueSearch(delay) {
    clearTimeout(timer);
    const currentRevision = ++revision;
    const query = normalize(input.value);
    const references = archiveLink
      ? Array.from(input.value.matchAll(/\b\d+\s*\/\s*\d+\b/g), match => match[0].replace(/\s/g, ''))
      : [];
    results.replaceChildren();
    results.hidden = true;
    suggestionsHeading.hidden = true;
    status.textContent = '';
    if (query.length < 2) return;
    if (delay) {
      timer = setTimeout(() => runSearch(query, references, currentRevision), delay);
    } else {
      runSearch(query, references, currentRevision, true);
    }
  }

  input.addEventListener('input', event => {
    if (!event.isComposing) queueSearch(180);
  });
  input.addEventListener('compositionend', () => queueSearch(180));
  form.addEventListener('submit', event => {
    event.preventDefault();
    queueSearch(0);
  });
  document.querySelector('[data-document-picker-shortcut]')?.addEventListener('click', () => {
    picker.open = true;
    pickerSummary.focus({ preventScroll: true });
  });
  document.addEventListener('focusin', event => {
    if (picker.open && !picker.contains(event.target)) picker.open = false;
  });
  picker.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || !picker.open) return;
    picker.open = false;
    pickerSummary.focus();
  });
  form.hidden = false;
})();
