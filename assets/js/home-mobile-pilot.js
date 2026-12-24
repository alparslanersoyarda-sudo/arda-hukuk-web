/* ARDA WEB: mobile home only. Move existing controls; restore their exact desktop locations. */
(() => {
  const home = document.querySelector('main.home-page');
  const intro = home?.querySelector('.home-introduction');
  const originalTools = home?.querySelector('.home-services .home-tools');
  const editorial = intro?.querySelector('.home-editorial-links');
  const label = originalTools?.querySelector(':scope > label');
  const form = originalTools?.querySelector(':scope > form[data-home-search]');
  const picker = originalTools?.querySelector(':scope > .document-picker');
  const feedback = originalTools?.querySelector(':scope > .home-search-feedback');
  const article = editorial?.querySelector('a[href="makaleler.html"]');
  const topicLinks = ['calisma-alanlari.html', 'dava-rehberleri.html'].map(path =>
    document.querySelector('.menu a[href="' + path + '"]'));
  if (!intro || !editorial || !label || !form || !picker || !feedback || !article || topicLinks.some(a => !a)) return;
  const media = window.matchMedia('(max-width: 800px)');
  const address = document.querySelector('.topbar .home-office-address');
  const contact = home.querySelector('.home-first-contact a[href*="iletisim.html"]');
  const locality = home.querySelector('.home-location')?.textContent.trim();
  const moved = [label, form, picker, feedback, article];
  let slots = [], panel, locationLink;

  function apply() {
    if (media.matches === Boolean(panel)) return;
    const focused = document.activeElement;
    const restoreFocus = moved.some(node => node.contains(focused));
    if (media.matches) {
      slots = moved.map(node => {
        const marker = document.createComment('mobile-home-original');
        node.before(marker);
        return { node, marker };
      });
      panel = document.createElement('div');
      panel.className = 'home-tools home-mobile-tools';
      const quick = document.createElement('div');
      quick.className = 'home-mobile-quick';
      for (const link of topicLinks) quick.append(link.cloneNode(true));
      quick.append(article, picker);
      panel.append(label, form, quick, feedback);
      editorial.before(panel);
      if (address && contact && locality) {
        locationLink = document.createElement('a');
        locationLink.className = 'home-mobile-locality';
        locationLink.href = contact.href;
        locationLink.textContent = locality;
        address.append(locationLink);
      }
      document.body.classList.add('home-mobile-pilot');
    } else {
      for (const {node, marker} of slots) marker.replaceWith(node);
      slots = [];
      panel.remove();
      panel = undefined;
      locationLink?.remove();
      locationLink = undefined;
      document.body.classList.remove('home-mobile-pilot');
    }
    if (restoreFocus && focused instanceof HTMLElement && focused !== document.activeElement) {
      focused.focus({preventScroll: true});
    }
  }
  apply();
  if (media.addEventListener) media.addEventListener('change', apply);
  else media.addListener(apply);
})();
