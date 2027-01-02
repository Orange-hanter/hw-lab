// Renders the course overview cards on docs/index.html from the shared manifest.
(function () {
  const target = document.getElementById('course-overview');
  if (!target) return;

  const sections = window.RoboArmCourse?.sections ?? [];
  const escapeHtml = (value) => String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

  let html = '';

  for (const section of sections) {
    const items = section.items.filter((item) => item.href !== 'index.html' && item.description && item.icon);
    if (items.length === 0) continue;

    html += `<h3>${escapeHtml(section.title)}</h3><div class="card-grid">`;
    for (const item of items) {
      const iconClass = item.iconColor ? `icon ${escapeHtml(item.iconColor)}` : 'icon';
      html += `<a class="card" href="${escapeHtml(item.href)}">`;
      html += `<div class="${iconClass}">${escapeHtml(item.icon)}</div>`;
      html += `<h3>${escapeHtml(item.label)}</h3>`;
      html += `<p>${escapeHtml(item.description)}</p>`;
      html += '</a>';
    }
    html += '</div>';
  }

  target.innerHTML = html;
})();
