(() => {
  const toggle = document.querySelector('[data-office-map-toggle]');
  if (!toggle) return;

  const panel = document.getElementById(toggle.getAttribute('aria-controls'));
  const showLabel = toggle.textContent;
  const mapUrl = 'https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3012.4368196047253!2d27.504200599999994!3d40.9719148!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x14b48a9b22887413%3A0x3ca9d2fd0f0090f0!2sAvukat%20Alparslan%20Ersoy%20Arda%20%26%20Arabulucu%20Avukat%20Muzaffer%20Onur%20Karaman!5e0!3m2!1str!2str!4v1796205583351!5m2!1str!2str';

  toggle.addEventListener('click', () => {
    if (!panel.hidden) {
      panel.hidden = true;
      panel.replaceChildren();
      toggle.setAttribute('aria-expanded', 'false');
      toggle.textContent = showLabel;
      return;
    }

    const map = document.createElement('iframe');
    map.title = panel.dataset.mapTitle;
    map.referrerPolicy = 'no-referrer';
    map.allowFullscreen = true;
    map.src = mapUrl;
    panel.replaceChildren(map);
    panel.hidden = false;
    toggle.setAttribute('aria-expanded', 'true');
    toggle.textContent = toggle.dataset.hideLabel;
  });
  toggle.hidden = false;
})();
