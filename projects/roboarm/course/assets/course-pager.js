// Renders previous/next page links from the shared course manifest.
(function () {
  const target = document.querySelector('.pager');
  if (!target) return;

  const pages = (window.RoboArmCourse?.sections ?? []).flatMap((section) => section.items);
  const path = location.pathname.split('/').pop() || 'index.html';
  const currentIndex = pages.findIndex((item) => item.href === path);
  if (currentIndex < 0) return;

  const escapeHtml = (value) => String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

  const previous = pages[currentIndex - 1];
  const next = pages[currentIndex + 1];
  const previousHtml = previous
    ? `<a href="${escapeHtml(previous.href)}">← ${escapeHtml(previous.label)}</a>`
    : '<span></span>';
  const nextHtml = next
    ? `<a href="${escapeHtml(next.href)}">${escapeHtml(next.label)} →</a>`
    : '<span></span>';

  target.innerHTML = `${previousHtml}${nextHtml}`;
})();
