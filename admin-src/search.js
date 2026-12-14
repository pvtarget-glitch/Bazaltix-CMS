function searchView() {
  return (
    pageHeader(
      'Поиск по CMS',
      'Поиск по названиям, адресам, SEO, заголовкам блоков, справочникам, изображениям и разделам.',
    ) +
    `<div class="panel"><label>Поисковый запрос<input id="cms-search" type="search" value="${esc(searchQuery)}" placeholder="Например: холодильник" autocomplete="off" maxlength="200"></label><div id="cms-search-results" aria-live="polite"></div></div>`
  );
}
function updateSearch() {
  const target = document.querySelector('#cms-search-results');
  if (!target) return;
  const normalize = (value) => String(value ?? '').toLocaleLowerCase('ru');
  const q = normalize(searchQuery.trim());
  if (!q) {
    target.textContent = 'Введите название или адрес.';
    return;
  }
  const result = [];
  const add = (title, detail, section, id = '', extra = []) => {
    if (!moduleEnabled(section)) return;
    const direct = normalize(`${title} ${detail}`).includes(q);
    const match = direct ? '' : extra.find((value) => normalize(value).includes(q));
    if (direct || match)
      result.push({
        title,
        detail: match ? `${detail} · ${match}` : detail,
        section,
        id,
        rank: direct ? 0 : 1,
      });
  };
  // Search current drafts, including the headings visible in the page editor.
  // Do not scan revision history or the full body of every block on each keystroke.
  for (const r of state.pages) {
    const p = r.draft;
    add(p.title, path(p), 'pages', r.id, [p.seo, p.description, ...(p.blocks || []).map((b) => b.title)]);
  }
  for (const r of state.trash || []) add(r.draft.title, 'Корзина · ' + path(r.draft), 'trash');
  for (const [key, section, label] of [
    ['categories', 'categories', 'Категория'],
    ['prices', 'prices', 'Прайс'],
    ['catalog', 'catalog', 'Справочник'],
    ['media', 'media', 'Медиатека'],
    ['globalBlocks', 'globals', 'Общий блок'],
    ['templates', 'templates', 'Шаблон'],
  ])
    for (const r of state[key] || [])
      add(r.title, `${label} · ${r.slug || r.price || r.folder || r.text || ''}`, section);
  for (const [section, title] of [
    ['settings', 'Дизайн и настройки'],
    ['modules','Профиль и модули сайта'],
    ['industries','Отраслевые шаблоны'],
    ['products','Товары и витрина'],
    ['analytics','Аналитика'],
    ['requests','Заявки и CRM'],
    ['security', 'Безопасность пароль двухфакторная авторизация'],
    ['backup', 'Резервные копии'],
    ['diagnostics', 'Диагностика'],
    ['menu', 'Меню'],
    ['help', 'Справка'],
    ['trash', 'Корзина'],
  ])
    add(title, 'Раздел CMS', section);
  result.sort((a, b) => a.rank - b.rank);
  target.innerHTML = result.length
    ? `<p class="muted">Найдено: ${result.length}${result.length > 80 ? ' · показаны первые 80' : ''}</p>` +
      result
        .slice(0, 80)
        .map(
          (r) =>
            `<div class="item-row trash-row"><div><strong>${esc(r.title)}</strong><small>${esc(String(r.detail).slice(0, 200))}</small></div>${r.id ? button('edit', 'Редактировать', '', 'data-id="' + esc(r.id) + '"') : button('search-section', 'Открыть раздел', '', 'data-view="' + esc(r.section) + '"')}</div>`,
        )
        .join('')
    : '<p>Ничего не найдено.</p>';
}
root.addEventListener('input', (e) => {
  if (e.target.id === 'cms-search') {
    searchQuery = e.target.value;
    updateSearch();
  }
});
