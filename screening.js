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
