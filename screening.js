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
  const x0 = 33, x1 = 285, yTop = 34, yBase = 241;
  const y = score => yBase - (yBase - yTop) * score;
  for (const chart of document.querySelectorAll('[data-clip]')) {
    const video = chart.closest('article').querySelector('video');
    const svg = chart.querySelector('svg');
    const rollout = cases[chart.dataset.clip];
    const eventCaption = video.parentElement.querySelector('.camera-event');
    const loss = rollout.keyEvents.find(e => e.label === 'Grasp lost');
    const events = rollout.keyEvents.filter(e => e.label.startsWith('Grasp'));
    const span = 8 * fps;
    const clipId = 'plot-' + chart.dataset.clip;
    const clip = addMark(addMark(svg, 'defs', {}), 'clipPath', {id:clipId});
    addMark(clip, 'rect', {x:x0, y:yTop-4, width:x1-x0, height:yBase-yTop+8});
    addMark(svg, 'text', {x:x0, y:12}, 'Progress score');
    for (const [name,offset,color] of [['PIVOT',135,'#f0a684'],['TOPReward',205,'#93c6d1']]) {
      const swatch=addMark(svg,'line',{x1:offset,x2:offset+14,y1:9,y2:9});
      swatch.style.stroke=color;
      swatch.style.strokeWidth='2.3';
      if(name==='TOPReward') swatch.style.strokeDasharray='4 2';
      addMark(svg,'text',{x:offset+18,y:12},name);
    }
    for (const value of [0, .5, 1]) {
      addMark(svg, 'line', {x1:x0, x2:x1, y1:y(value), y2:y(value)});
      addMark(svg, 'text', {x:x0-6, y:y(value)+4, 'text-anchor':'end'}, value);
    }
    const ticks = Array.from({length:5}, () => addMark(svg, 'text', {y:259,'text-anchor':'middle'}));
    addMark(svg, 'text', {x:(x0+x1)/2, y:279,'text-anchor':'middle'}, 'Time (s)');
    const markers = events.map(e => {
      const group = addMark(svg, 'g', {class:'trace-event ' + (e===loss?'lost':'restored')});
      addMark(group, 'line', {x1:0,x2:0,y1:yTop,y2:yBase});
      addMark(group, 'text', {x:0,y:yTop-8,'text-anchor':'middle'}, e===loss?'Slip':'Regrasp');
      return {event:e, group};
    });
    const plot = addMark(svg,'g',{'clip-path':'url(#'+clipId+')'});
    const methods = ['topreward','pivot'].map(method => {
      const group = addMark(plot, 'g', {class:'method-'+method});
      return {samples:rollout.scores[method],line:addMark(group,'polyline',{}),dot:addMark(group,'circle',{r:3.7})};
    });
    let previousStart = -1;
    function update() {
      const step = video.currentTime * fps;
      const start = Math.min(Math.max(0,rollout.terminal-span), Math.max(0, Math.floor(step/fps-7)*fps));
      const x = t => x0 + (x1-x0)*(t-start)/span;
      if (start !== previousStart) {
        ticks.forEach((label,i) => {
          label.setAttribute('x',x(start+i*span/4));
          label.textContent = (start+i*span/4)/fps;
        });
        for (const {event,group} of markers) {
          const inside = event.control>=start && event.control<=start+span;
          group.setAttribute('visibility',inside?'visible':'hidden');
          if (inside) group.setAttribute('transform','translate('+x(event.control)+' 0)');
        }
        methods.forEach(m => m.line.setAttribute('points',m.samples.map(([t,v])=>x(t)+','+y(v)).join(' ')));
        previousStart = start;
      }
      for (const m of methods) {
        const sample = m.samples.findLast(([t])=>t<=step+1e-5) || m.samples[0];
        m.dot.setAttribute('cx',x(sample[0]));
        m.dot.setAttribute('cy',y(sample[1]));
      }
      const currentEvent = events.find(e=>step>=e.control && step<e.control+fps*1.3);
      eventCaption.hidden = !currentEvent;
      if (currentEvent) {
        eventCaption.textContent = currentEvent===loss ? 'Grasp lost' : 'Grasp restored';
        eventCaption.classList.toggle('restored',currentEvent!==loss);
      }
      chart.classList.toggle('at-slip',currentEvent===loss);
    }
    video.addEventListener('timeupdate',update);
    video.addEventListener('seeked',update);
    const replay = chart.querySelector('.replay-slip');
    replay.hidden = false;
    replay.addEventListener('click',() => {
      stopPair();
      video.currentTime = Math.max(0,loss.control/fps-1.25);
      video.play().catch(()=>{});
    });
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
  fetch('assets/domain/matches.json?v=sink-rollout').then(response => {
    if (!response.ok) throw Error('Match data unavailable');
    return response.json();
  }).then(data => slides.forEach(slide => connectDomainScore(slide, data[slide.dataset.domain].samples)))
    .catch(() => slides.forEach(slide => { slide.querySelector('.domain-side').hidden = true; }));
}
connectDomainGallery();

function connectGainFilms() {
  const gallery=document.querySelector('.gain-gallery');
  if (!gallery) return;
  const clips=[...gallery.querySelectorAll('.gain-film')];
  const button=gallery.querySelector('.gain-play');
  let enabled=!matchMedia('(prefers-reduced-motion: reduce)').matches;
  let visible=false;
  function sync() {
    const play=enabled && visible && !document.hidden;
    button.textContent=enabled?'Pause clips':'Play clips';
    for (const video of clips) {
      if (play) video.play().catch(()=>{video.controls=true;});
      else video.pause();
    }
  }
  for (const video of clips) {
    const card=video.closest('.gain-card');
    const onset=Number(card.dataset.onset);
    const output=card.querySelector('output');
    video.controls=false;
    function show(time) {
      const gained=time+1e-6>=onset;
      if (card.dataset.gained!==String(gained)) {
        card.dataset.gained=String(gained);
        output.textContent=gained?'1':'0';
      }
    }
    if ('requestVideoFrameCallback' in video) {
      const frame=(_,meta)=>{show(meta.mediaTime);video.requestVideoFrameCallback(frame);};
      video.requestVideoFrameCallback(frame);
    } else video.addEventListener('timeupdate',()=>show(video.currentTime));
    video.addEventListener('seeked',()=>show(video.currentTime));
    show(0);
  }
  button.hidden=false;
  button.addEventListener('click',()=>{enabled=!enabled;sync();});
  document.addEventListener('visibilitychange',sync);
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;sync();}).observe(gallery);
}
connectGainFilms();
