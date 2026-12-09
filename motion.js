/* Deliberate scroll choreography. No scroll hijacking or altered chart data. */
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
  // Reveal individual reading units as they enter the main reading area.
  // The short, staggered delay lets the heading lead its visual evidence.
  const revealTargets = [...document.querySelectorAll([
    '.hero-results > a','.section-heading > *','.teaser-heading',
    '.teaser-evidence','.teaser-bottom','.explorer-top','.explorer-body',
    '.matching-top','.reference-rail','.matching-body','.score-flow',
    '.method-step','.equation-card','.evidence-header','.global-evidence > div',
    '.matrix-scroll','.mobile-local','.action-plots > div','.bc-evidence > div',
    '.evidence-note','.demo-heading','.video-card','.gallery-layout',
    '.closing > h2','.resource-card'
  ].join(','))];
  const chartTargets = [...document.querySelectorAll(
    '#global-chart,#depth-chart,#action-libero,#action-pro,#bc-seeds,#bc-task-chart,#mobile-local-chart,#local-matrix'
  )];
  const revealObserver = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting && entry.boundingClientRect.bottom > 0) return;
    entry.target.classList.add('revealed');
    revealObserver.unobserve(entry.target);
  }), {threshold:0,rootMargin:'0px 0px -9% 0px'});
  const chartObserver = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting && entry.boundingClientRect.bottom > 0) return;
    if (!entry.target.getClientRects().length) return;
    entry.target.classList.add('chart-shown');
    chartObserver.unobserve(entry.target);
  }), {threshold:0,rootMargin:'0px 0px -12% 0px'});
  if (!reduced.matches) {
    revealTargets.forEach(el => {
      const siblings=Array.from(el.parentElement.children).filter(e=>revealTargets.includes(e));
      const order=Math.max(0,siblings.indexOf(el));
      el.style.setProperty('--reveal-delay',Math.min(260,75+order*60)+'ms');
      if (el.getBoundingClientRect().top < innerHeight*.35) return;
      el.classList.add('scroll-reveal');
      revealObserver.observe(el);
    });
    chartTargets.forEach(el=>{el.classList.add('chart-awaiting');chartObserver.observe(el)});
  }
  // Keyboard navigation or reduced-motion preferences must never leave content hidden.
  document.addEventListener('focusin',e=>{
    e.target.closest('.scroll-reveal')?.classList.add('revealed');
  });
  reduced.addEventListener('change',e=>{
    if(!e.matches)return;
    revealTargets.forEach(el=>el.classList.add('revealed'));
    chartTargets.forEach(el=>el.classList.add('chart-shown'));
  });
  const focusObserver = new IntersectionObserver(entries => {
    entries.forEach(entry => entry.target.classList.toggle('in-focus',entry.isIntersecting));
  }, {rootMargin:'-20% 0px -40% 0px', threshold:0});
  document.querySelectorAll('.evidence-panel').forEach(el => focusObserver.observe(el));
})();
