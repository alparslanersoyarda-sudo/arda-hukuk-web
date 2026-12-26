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
  // Limit open mobile popovers to the visible screen, including a fixed
  // contact bar and a reduced visual viewport (rotation/onscreen keyboard).
  const mobileNavigation = matchMedia('(max-width: 960px)');
  const languageChoices = languageMenu?.querySelector('.language-choices');
  const constrainMobilePopovers = () => {
    const popovers = [menu, languageChoices];
    if (!mobileNavigation.matches) {
      for (const popover of popovers) {
        if (!popover) continue;
        for (const property of ['max-height', 'overflow-y', 'overscroll-behavior-y'])
          popover.style.removeProperty(property);
      }
      return;
    }
    const viewport = window.visualViewport;
    let bottom = viewport ? viewport.offsetTop + viewport.height : window.innerHeight;
    const contactBar = document.querySelector('.mobile-contact-bar');
    if (contactBar?.getClientRects().length)
      bottom = Math.min(bottom, contactBar.getBoundingClientRect().top);
    for (const popover of popovers) {
      if (!popover?.getClientRects().length) continue;
      const top = popover.getBoundingClientRect().top;
      popover.style.maxHeight = `${Math.max(44, Math.floor(bottom - top - 8))}px`;
      popover.style.overflowY = 'auto';
      popover.style.overscrollBehaviorY = 'contain';
    }
  };
  window.addEventListener('resize', constrainMobilePopovers, { passive: true });
  window.addEventListener('scroll', constrainMobilePopovers, { passive: true });
  window.visualViewport?.addEventListener('resize', constrainMobilePopovers, { passive: true });
  window.visualViewport?.addEventListener('scroll', constrainMobilePopovers, { passive: true });
  languageMenu?.addEventListener('toggle', constrainMobilePopovers);
  if (button && menu) {
    const closeMenu = () => {
      menu.classList.remove('open');
      button.setAttribute('aria-expanded', 'false');
    };
    button.addEventListener('click', () => {
      if (languageMenu) languageMenu.open = false;
      button.setAttribute('aria-expanded', String(menu.classList.toggle('open')));
      constrainMobilePopovers();
    });
    languageMenu?.addEventListener('toggle', () => {
      if (languageMenu.open) closeMenu();
      constrainMobilePopovers();
    });
    document.addEventListener('click', event => {
      if (mobileNavigation.matches && menu.classList.contains('open')
          && !button.contains(event.target) && !menu.contains(event.target)) closeMenu();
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
    if (className === 'language-code' || className === 'language-name') {
      part.setAttribute('translate', 'no');
      part.classList.add('notranslate');
    }
    part.textContent = value;
    part.setAttribute('aria-hidden', 'true');
    summary.append(part);
  }

  const choices = document.createElement('div');
  choices.className = 'language-choices';
  choices.append(...switcher.children);
  for (const choice of choices.querySelectorAll('a[hreflang]')) {
    choice.setAttribute('translate', 'no');
    choice.classList.add('notranslate');
  }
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

function companySearchText(value) {
  return searchText(value)
    .replace(/\ba\s*\.\s*s\.?(?=\s|[,;|]|$)|\bas\.?(?=\s*(?:[,;|]|$))/gu, 'anonim sirketi')
    .replace(/\bltd\s*\.?\s*sti\.?(?=\s|[,;|]|$)/gu, 'limited sirketi');
}

function normalizeCaseNumber(value) {
  return searchText(value).trim().replace(/\s*(?:esas|e|iflas)\.?$/u, '').trim().replace(/\s*\/\s*/gu, '/');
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
  const normalizeQuery = form.hasAttribute('data-company-search') ? companySearchText : searchText;
  const cards = Array.from(section.querySelectorAll('[data-publication]'), card => ({
    card,
    topics: (card.dataset.topic || '').split('|'),
    caseNumbers: [
      ...(card.dataset.caseNumbers?.split(' ') ?? []),
      ...(parcel ? Array.from(card.querySelectorAll('[data-case]'), item => normalizeCaseNumber(item.textContent)) : []),
    ],
    years: card.dataset.years?.split(' ') ?? [],
    parcels: parcel ? Array.from(card.querySelectorAll('[data-parcel]'), item => normalizeParcel(item.textContent)) : [],
    text: normalizeQuery(card.dataset.searchName ?? card.textContent) + ' ' + normalizeQuery(card.dataset.keywords || '')
  }));

  function update() {
    const general = query.value.trim();
    const reference = parcel && /^(?:(?<number>\d+\s*\/\s*\d+)(?<caseSuffix>\s*(?:esas|e\.?))?|(?<temporaryParcel>TH\s*\d+))$/i.exec(general)?.groups;
    const terms = reference ? [] : normalizeQuery(general).split(/\s+/).filter(Boolean);
    const blockNumber = block?.value.trim() || '';
    const parcelNumber = normalizeParcel(parcel?.value || '');
    const generalParcel = reference && !reference.caseSuffix ? normalizeParcel(reference.number || reference.temporaryParcel) : '';
    const generalCase = reference?.number ? normalizeCaseNumber(reference.number) : '';
    const exactCase = normalizeCaseNumber(caseNumber?.value || '');
    let visible = 0;
    for (const { card, topics, caseNumbers, years, parcels, text } of cards) {
      const matchesReference = (generalParcel && parcels.includes(generalParcel))
        || (generalCase && caseNumbers.includes(generalCase));
      card.hidden = !terms.every(term => text.includes(term))
        || Boolean(topic?.value && !topics.includes(topic.value))
        || Boolean(kind?.value && card.dataset.kind !== kind.value)
        || !matchesParcel(parcels, blockNumber, parcelNumber)
        || Boolean(exactCase && !caseNumbers.includes(exactCase))
        || Boolean(year?.value && !years.includes(year.value))
        || Boolean(reference && !matchesReference);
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

/* ARDA WEB 2.1 - progressive enhancement of article reading */
(() => {
  if (!/\/makaleler\/[^/]+\.html$/.test(location.pathname)) return;
  function setupReading() {
    const article = document.querySelector('main article.content, main .content');
    if (!article || article.dataset.readingReady) return;
    article.dataset.readingReady = 'true';
    const lang = document.documentElement.lang || 'tr';
    const labels = {tr:['Tahmini okuma süresi','dk','İçindekiler'],en:['Estimated reading time','min','Contents'],ru:['Время чтения','мин','Содержание'],bg:['Време за четене','мин','Съдържание'],el:['Χρόνος ανάγνωσης','λεπτά','Περιεχόμενα']}[lang] || ['Reading time','min','Contents'];
    const headings = Array.from(article.querySelectorAll('h2')).filter(h => !h.closest('.related,.guide-toc,.article-reading-toc'));
    const words = (article.innerText || article.textContent).trim().split(/\s+/u).filter(Boolean).length;
    const meta = document.createElement('p'); meta.className = 'article-reading-meta';
    meta.textContent = `${labels[0]}: ${Math.max(1,Math.ceil(words/200))} ${labels[1]}`;
    article.prepend(meta);
    if (headings.length >= 3 && !article.querySelector('.guide-toc')) {
      const details = document.createElement('details'); details.className = 'article-reading-toc';
      const summary = document.createElement('summary'); summary.textContent = labels[2];
      const ul = document.createElement('ul');
      headings.forEach((h,i) => {
        if (!h.id) {let id=`okuma-bolum-${i+1}`; while(document.getElementById(id)) id+='-x';h.id=id;}
        const li=document.createElement('li');const link=document.createElement('a');link.href='#'+encodeURIComponent(h.id);link.textContent=h.textContent;li.append(link);ul.append(li);
      });details.append(summary,ul);meta.after(details);
    }
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const bar=document.createElement('div');bar.className='reading-progress';bar.setAttribute('aria-hidden','true');document.body.append(bar);
      let pending=false;
      function update(){pending=false; const rect=article.getBoundingClientRect(); const range=Math.max(1,rect.height-innerHeight); const ratio=Math.min(1,Math.max(0,-rect.top/range));bar.style.transform=`scaleX(${ratio})`;}
      function queue(){if(!pending){pending=true;requestAnimationFrame(update);}}
      addEventListener('scroll',queue,{passive:true});addEventListener('resize',queue,{passive:true});update();
    }
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',setupReading,{once:true});else setupReading();
})();
