/* Motion directs attention to the evidence, without changing the data. */
(() => {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const header = document.querySelector('.site-header');
  const progress = document.querySelector('#reading-progress');
  const links = [...header.querySelectorAll('nav a')];
  const sections = links.map(link => document.querySelector(link.hash));
  let scheduled = false;
  function readingPosition() {
    const height = document.documentElement.scrollHeight - innerHeight;
    progress.style.transform = 'scaleX(' + Math.max(0, Math.min(1, scrollY / Math.max(1, height))) + ')';
    const boundary = header.offsetHeight + innerHeight * .22;
    let current = -1;
    sections.forEach((section, index) => {
      if (section.getBoundingClientRect().top <= boundary) current = index;
    });
    links.forEach((link, index) => {
      link.classList.toggle('current', index === current);
      if (index === current) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
    scheduled = false;
  }
  function requestReadingPosition() {
    if (!scheduled) { scheduled = true; requestAnimationFrame(readingPosition); }
  }
  addEventListener('scroll', requestReadingPosition, {passive:true});
  addEventListener('resize', requestReadingPosition);
  readingPosition();

  if (!('IntersectionObserver' in window)) return;
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    const el = entry.target;
    if (!reduced.matches) el.classList.add('arrived');
    observer.unobserve(el);
  }), {threshold: .12, rootMargin:'0px 0px -36px 0px'});
  document.querySelectorAll('.hero-visual, .section-heading, .explorer-panel, .matching-panel, .evidence-panel, .method-grid, .equation-card, .demo-heading, .video-card, .gallery-layout').forEach(el => observer.observe(el));

  // In-view accent singles out the primary evidence currently being read.
  // All cards remain fully legible even when no card has focus.
  const cards = [...document.querySelectorAll('.evidence-panel')];
  const focusObserver = new IntersectionObserver(entries => {
    entries.forEach(entry => entry.target.classList.toggle('in-focus',entry.isIntersecting));
  }, {rootMargin:'-20% 0px -40% 0px', threshold:0});
  cards.forEach(el => focusObserver.observe(el));
})();
