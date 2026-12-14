function addMark(svg, tag, attributes, label = '') {
  const mark = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attributes)) mark.setAttribute(key, value);
  mark.textContent = label;
  svg.append(mark);
  return mark;
}

async function connectProgressTraces() {
  const response = await fetch('assets/timeline.json');
  if (!response.ok) throw Error('Progress data unavailable');
  const {fps, cases} = await response.json();
  const lastStep = Math.max(...Object.values(cases).map(rollout => rollout.terminal));
  const x = step => 34 + 250 * step / lastStep;
  const y = score => 244 - 221 * score;
  for (const chart of document.querySelectorAll('[data-clip]')) {
    const video = chart.closest('article').querySelector('video');
    const svg = chart.querySelector('svg');
    const samples = cases[chart.dataset.clip].scores.pivot;
    addMark(svg, 'text', {x: 34, y: 13}, 'PIVOT progress');
    for (const score of [0, 0.5, 1]) {
      addMark(svg, 'line', {x1: 34, y1: y(score), x2: 284, y2: y(score)});
      addMark(svg, 'text', {x: 25, y: y(score) + 4, 'text-anchor': 'end'}, score);
    }
    addMark(svg, 'line', {x1: 34, y1: 23, x2: 34, y2: 244});
    for (const sec of [0, 10, 20, lastStep / fps]) {
      addMark(svg, 'text', {x: x(sec * fps), y: 260, 'text-anchor': 'middle'}, sec);
    }
    addMark(svg, 'text', {x: 159, y: 279, 'text-anchor': 'middle'}, 'Time (s)');
    addMark(svg, 'polyline', {points: samples.map(([step, score]) => x(step) + ',' + y(score)).join(' ')});
    const cursor = addMark(svg, 'circle', {r: 4});
    function update() {
      const step = video.currentTime * fps;
      const i = Math.max(0, samples.findLastIndex(sample => sample[0] <= step));
      cursor.setAttribute('cx', x(samples[i][0]));
      cursor.setAttribute('cy', y(samples[i][1]));
    }
    video.addEventListener('timeupdate', update);
    video.addEventListener('seeked', update);
    update();
  }
}
connectProgressTraces().catch(() => {
  document.querySelectorAll('.clip-score').forEach(chart => chart.hidden = true);
});

function connectDomainScore(slide, samples) {
  const video = slide.querySelector('video');
  const anchor = slide.querySelector('.domain-anchor');
  const svg = slide.querySelector('svg');
  const output = slide.querySelector('output');
  const meter = slide.querySelector('.domain-meter i');
  const values = samples.map(s => s[1]);
  const lo = Math.floor(Math.min(...values) * 10) / 10;
  const hi = Math.ceil(Math.max(...values) * 10) / 10;
  const lastTime = samples.at(-1)[0];
  const x = t => 38 + 203 * t / lastTime;
  const fraction = v => (v - lo) / (hi - lo);
  const y = v => 115 - 99 * fraction(v);
  for (const score of [lo, hi]) {
    addMark(svg, 'line', {x1: 38, x2: 241, y1: y(score), y2: y(score)});
    addMark(svg, 'text', {x: 32, y: y(score) + 4, 'text-anchor': 'end'}, score.toFixed(1));
  }
  addMark(svg, 'text', {x: 38, y: 137}, '0 s');
  addMark(svg, 'text', {x: 241, y: 137, 'text-anchor': 'end'}, lastTime + ' s');
  addMark(svg, 'polyline', {points: samples.map(([t,v]) => x(t) + ',' + y(v)).join(' ')});
  const dot = addMark(svg, 'circle', {r: 4});
  let previous = -1;
  function update(time) {
    const i = Math.max(0, samples.findLastIndex(s => s[0] <= time + .00001));
    if (i === previous) return;
    previous = i;
    const [t, score, node] = samples[i];
    anchor.style.backgroundPosition = (node % 6) * 20 + '% ' + Math.floor(node / 6) * 100 / 3 + '%';
    dot.setAttribute('cx', x(t));
    dot.setAttribute('cy', y(score));
    output.textContent = score.toFixed(2).replace('-', '−');
    meter.style.transform = 'scaleX(' + fraction(score) + ')';
  }
  if ('requestVideoFrameCallback' in video) {
    const frame = (_, info) => {
      update(info.mediaTime);
      video.requestVideoFrameCallback(frame);
    };
    video.requestVideoFrameCallback(frame);
  } else {
    video.addEventListener('timeupdate', () => update(video.currentTime));
  }
  video.addEventListener('seeked', () => update(video.currentTime));
  update(0);
}

function connectDomainGallery() {
  const rail = document.querySelector('#domain-pair');
  const slides = [...rail.querySelectorAll('.domain-slide')];
  const nav = document.querySelector('.domain-nav');
  const buttons = [...nav.querySelectorAll('button')];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let selected = 0;
  let intended = null;
  let interacted = false;
  let timer;
  const videoAt = i => slides[i].querySelector('video');
  function showIndex(i) {
    selected = i;
    slides.forEach((slide, n) => {
      slide.inert = i !== n;
      if (i !== n) videoAt(n).pause();
    });
    buttons[0].disabled = i === 0;
    buttons[1].disabled = i === slides.length - 1;
    nav.querySelector('span').textContent = (i + 1) + ' / ' + slides.length;
  }
  function start(i) {
    const video = videoAt(i);
    if (video.ended) video.currentTime = 0;
    video.play().catch(() => {});
  }
  function go(i, play) {
    if (i < 0 || i >= slides.length || i === selected) return;
    intended = {i, play};
    videoAt(selected).pause();
    rail.scrollTo({left: slides[i].offsetLeft, behavior: reduced.matches ? 'instant' : 'smooth'});
  }
  function settle() {
    const i = slides.reduce((best, item, n) =>
      Math.abs(item.offsetLeft - rail.scrollLeft) < Math.abs(slides[best].offsetLeft - rail.scrollLeft) ? n : best, 0);
    const changed = selected !== i;
    const play = intended?.i === i ? intended.play : changed && !reduced.matches;
    intended = null;
    showIndex(i);
    if (play && !document.hidden && rail.getBoundingClientRect().bottom > 0 && rail.getBoundingClientRect().top < innerHeight) start(i);
  }
  rail.addEventListener('scroll', () => {
    clearTimeout(timer);
    timer = setTimeout(settle, 120);
  }, {passive: true});
  buttons.forEach(button => button.addEventListener('click', () => {
    interacted = true;
    go(selected + Number(button.dataset.shift), !reduced.matches || !videoAt(selected).paused);
  }));
  rail.addEventListener('keydown', event => {
    if (event.target !== rail || !['ArrowLeft','ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    interacted = true;
    go(selected + (event.key === 'ArrowLeft' ? -1 : 1), !reduced.matches || !videoAt(selected).paused);
  });
  rail.addEventListener('pointerdown', () => { interacted = true; }, {passive: true});
  slides.forEach((_, i) => videoAt(i).addEventListener('ended', () => {
    if (selected === i && !reduced.matches) go(i + 1, true);
  }));
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(entries => {
      const entry = entries[0];
      if (!entry.isIntersecting) videoAt(selected).pause();
      if (entry.intersectionRatio >= .55 && !interacted && !document.hidden && !reduced.matches) {
        interacted = true;
        start(selected);
      }
    }, {threshold: [0,.55]}).observe(rail);
  }
  showIndex(0);
  nav.hidden = false;
  fetch('assets/domain/matches.json').then(response => {
    if (!response.ok) throw Error('Match data unavailable');
    return response.json();
  }).then(data => slides.forEach(slide => connectDomainScore(slide, data[slide.dataset.domain].samples)))
    .catch(() => slides.forEach(slide => { slide.querySelector('.domain-side').hidden = true; }));
}
connectDomainGallery();
