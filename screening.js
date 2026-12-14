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
  const dots = document.querySelector('.domain-dots');
  const live = document.querySelector('#domain-now');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const count = slides.length;
  const videoAt = i => slides[i].querySelector('video');
  let selected = 0;
  let visited = false;
  let touch = null;
  let lastSwipe = -Infinity;

  function select(index, play = false) {
    selected = (index + count) % count;
    slides.forEach((slide, i) => {
      let distance = (i - selected + count) % count;
      if (distance > count / 2) distance -= count;
      const front = distance === 0;
      const side = Math.abs(distance) === 1;
      slide.dataset.seat = front ? 'front' : side ? (distance < 0 ? 'left' : 'right') : (distance < 0 ? 'far-left' : 'far-right');
      slide.inert = !front && !side;
      slide.querySelector('.domain-stage').inert = !front;
      const pick = slide.querySelector('.domain-pick');
      pick.disabled = !side;
      dots.children[i].setAttribute('aria-pressed', String(front));
      if (!front) videoAt(i).pause();
    });
    const active = videoAt(selected);
    live.textContent = slides[selected].getAttribute('aria-label') + ', ' + (selected + 1) + ' of ' + count;
    if (play && !document.hidden) {
      if (active.ended) active.currentTime = 0;
      active.play().catch(() => {});
    }
  }
  function choose(i) {
    visited = true;
    select(i, !reduced.matches || !videoAt(selected).paused);
  }
  slides.forEach((slide, i) => {
    const dot = document.createElement('button');
    dot.type = 'button';
    dot.setAttribute('aria-label', 'Show ' + slide.getAttribute('aria-label'));
    dot.addEventListener('click', () => choose(i));
    dots.append(dot);
    slide.querySelector('.domain-pick').addEventListener('click', () => {
      if (performance.now() - lastSwipe > 350) choose(i);
    });
    videoAt(i).addEventListener('ended', () => {
      if (i === selected && i < count - 1 && !reduced.matches) select(i + 1, true);
    });
  });
  rail.parentElement.addEventListener('keydown', event => {
    if (!['ArrowLeft','ArrowRight'].includes(event.key) || event.target.closest('video')) return;
    event.preventDefault();
    choose(selected + (event.key === 'ArrowLeft' ? -1 : 1));
    if (dots.contains(event.target)) dots.children[selected].focus({preventScroll:true});
  });
  rail.addEventListener('touchstart', event => {
    visited = true;
    touch = null;
    if (event.touches.length !== 1) return;
    const point = event.touches[0];
    const video = event.target.closest('video');
    if (video && point.clientY > video.getBoundingClientRect().bottom - 45) return;
    touch = [point.clientX, point.clientY];
  }, {passive:true});
  rail.addEventListener('touchcancel', () => { touch = null; });
  rail.addEventListener('touchend', event => {
    if (!touch) return;
    const point = event.changedTouches[0];
    const dx = point.clientX - touch[0], dy = point.clientY - touch[1];
    touch = null;
    if (Math.abs(dx) < 36 || Math.abs(dx) < Math.abs(dy) * 1.3) return;
    lastSwipe = performance.now();
    choose(selected + (dx < 0 ? 1 : -1));
  }, {passive:true});

  select(0);
  rail.classList.add('ready');
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) videoAt(selected).pause();
      if (entry.intersectionRatio >= .5 && !visited && !document.hidden && !reduced.matches) {
        visited = true;
        select(selected, true);
      }
    }, {threshold:[0,.5]}).observe(rail);
  }
  fetch('assets/domain/matches.json?v=six').then(response => {
    if (!response.ok) throw Error('Match data unavailable');
    return response.json();
  }).then(data => slides.forEach(slide => connectDomainScore(slide, data[slide.dataset.domain].samples)))
    .catch(() => slides.forEach(slide => { slide.querySelector('.domain-side').hidden = true; }));
}
connectDomainGallery();
