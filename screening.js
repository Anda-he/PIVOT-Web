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
