(() => {
  const buttons = Array.from(document.querySelectorAll('.screening-menu button'));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function show(button, animate) {
    for (const candidate of buttons) {
      const selected = candidate === button;
      const panel = document.getElementById(candidate.getAttribute('aria-controls'));
      candidate.setAttribute('aria-pressed', String(selected));
      if (!selected) panel.querySelectorAll('video').forEach(video => video.pause());
      panel.hidden = !selected;
      if (selected && animate && !reduced.matches) {
        panel.animate([{opacity: .35, transform:'translateY(8px)'}, {opacity:1, transform:'none'}], {duration:360,easing:'ease-out'});
      }
    }
  }
  buttons.forEach(button => button.addEventListener('click', () => show(button, true)));
  show(buttons[0], false);
  function openTrace() { document.querySelector('.trace-fold').open = true; }
  document.querySelector('#replay-moment').addEventListener('click', openTrace);
  if (location.hash === '#trace-explorer') openTrace();
  window.addEventListener('hashchange', () => { if (location.hash === '#trace-explorer') openTrace(); });
})();

async function connectProgressTraces() {
  const response = await fetch('assets/timeline.json');
  if (!response.ok) return;
  const {fps, cases} = await response.json();
  const ns = 'http://www.w3.org/2000/svg';
  for (const chart of document.querySelectorAll('[data-clip]')) {
    const video = chart.previousElementSibling;
    const svg = chart.querySelector('svg');
    const {scores, terminal} = cases[chart.dataset.clip];
    const points = scores.pivot.map(([control, score]) => [3 + 394 * control / terminal, 56 - 52 * score]);
    const path = document.createElementNS(ns, 'polyline');
    path.setAttribute('points', points.map(p => p.join(',')).join(' '));
    const cursor = document.createElementNS(ns, 'circle');
    cursor.setAttribute('r', '3.2');
    svg.append(path, cursor);
    function update() {
      const step = Math.round(video.currentTime * fps);
      const i = Math.max(0, scores.pivot.findLastIndex(sample => sample[0] <= step));
      cursor.setAttribute('cx', points[i][0]);
      cursor.setAttribute('cy', points[i][1]);
    }
    video.addEventListener('timeupdate', update);
    video.addEventListener('seeked', update);
    update();
  }
}
connectProgressTraces().catch(() => {
  document.querySelectorAll('.clip-score').forEach(chart => chart.hidden = true);
});
document.querySelector('.trace-fold').addEventListener('toggle', event => {
  if (event.currentTarget.open && traceData) updateTrace();
});
