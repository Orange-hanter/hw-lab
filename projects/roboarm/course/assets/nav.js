// Shared sidebar navigation. Renders into <aside id="nav"></aside>.
(function () {
  const target = document.getElementById('nav');
  if (!target) return;

  const sections = window.RoboArmCourse?.sections ?? [];
  const escapeHtml = (value) => String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

  const path = location.pathname.split('/').pop() || 'index.html';

  let html = '<a href="index.html" class="brand"><span class="logo"></span>Robo<span style="color:var(--accent)">Arm</span></a>';

  for (const section of sections) {
    html += `<h2>${escapeHtml(section.title)}</h2><ul>`;
    for (const item of section.items) {
      const active = item.href === path ? ' class="active"' : '';
      html += `<li><a href="${escapeHtml(item.href)}"${active}>${escapeHtml(item.label)}</a></li>`;
    }
    html += '</ul>';
  }

  target.innerHTML = html;
})();
