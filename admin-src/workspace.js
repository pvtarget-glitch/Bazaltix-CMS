const panelIcons = {
  pages: 'M5 3h10l4 4v14H5z M14 3v5h5M8 12h8M8 16h6',
  categories: 'M3 6h7l2 2h9v12H3z M3 10h18',
  media: 'M3 4h18v16H3z M3 16l5-5 5 5 3-3 5 5 M16 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
  globals: 'M3 4h8v8H3zM14 4h7v8h-7zM3 15h18v5H3z',
  templates: 'M4 3h16v18H4zM4 9h16M10 9v12',
  trash: 'M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15M10 10v7m4-7v7',
  products: 'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5m-9 5v10M7 5l9 5',
  prices: 'M7 21V4h7a5 5 0 0 1 0 10H4m0 3h10',
  catalog: 'M4 5h16M4 12h16M4 19h16M8 3v18',
  requests: 'M2 5h20v14H2zM2 5l10 8L22 5',
  analytics: 'M4 20V10m5 10V4m6 16v-6m5 6V7',
  menu: 'M3 5h18M3 12h18M3 19h18',
  settings: 'M3 6h4m4 0h10M3 12h11m4 0h3M3 18h5m4 0h9M7 4h4v4H7zM14 10h4v4h-4zM8 16h4v4H8z',
  industries: 'M2 20V8l7 4V8l7 4V4h5v16z M6 16h1m4 0h1m4 0h1',
  modules: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  readiness: 'M4 4h16v16H4zM7 12l3 3 7-7',
  users: 'M15 21v-2a6 6 0 0 0-12 0v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4q6 3 0 7m1 3q5 1 4 7',
  security: 'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5',
  backup: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  updates:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
  diagnostics: 'M2 12h5l3-8 4 16 3-8h5',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 5 2l-2 2v1m0 3v.2',
  open: 'M13 4h7v7M20 4L9 15M10 5H4v15h15v-6',
};
function panelIcon(key) {
  return (
    '<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    (panelIcons[key] || panelIcons.search) +
    '"/></svg>'
  );
}
const navGroups = [
  ['Материалы', ['pages', 'categories', 'media', 'globals', 'templates', 'trash']],
  ['Каталог', ['products', 'prices', 'catalog']],
  ['Аудитория', ['requests', 'analytics', 'seo']],
  ['Сайт', ['menu', 'settings', 'industries', 'modules', 'readiness']],
  ['Управление', ['users', 'security', 'backup', 'updates', 'diagnostics', 'search', 'help']],
];
const workspaceTips = {
  pages:
    'Выберите «Дерево», чтобы найти страницу внутри категории. Фильтр «Есть правки» показывает опубликованные страницы с изменённым черновиком.',
  editor:
    'Нажмите на текст или фото в предпросмотре. Сохраните первый черновик вручную. Посетители увидят изменения после публикации.',
  media:
    'Папки помогают находить фото. Перемещение и смена названия не меняют ссылки на сайте. Для нескольких файлов отметьте их галочками.',
  settings: 'В мастере можно примерить оформление. Кнопка «Сохранить» меняет общие настройки сайта.',
  menu: 'Сначала опубликуйте страницу, затем добавьте её в меню. Проверьте вложенные пункты и сохраните изменения.',
  categories:
    'Категории объединяют страницы и задают первую часть их адреса. Перед сменой адреса проверьте ссылки.',
  requests:
    'Откройте заявку, чтобы назначить ответственного и добавить заметку. Фильтры помогут найти обращения по статусу.',
  products: 'Для первого товара задайте название и категорию. Проверьте карточку перед публикацией.',
  backup:
    'Перед обновлением сохраните полную копию сайта вместе с файлами и базой. Храните её вне публичной папки.',
  templates:
    'Шаблон создаёт независимую копию. Для синхронного изменения на нескольких страницах используйте общие блоки.',
  globals: 'Изменения общего блока после публикации отобразятся на всех страницах, где он подключён.',
  users:
    'Оставьте сотруднику только нужные разделы. Настройки учётной записи доступны в разделе безопасности.',
};
let panelDark = false,
  treeMode = false,
  pageStatus = '',
  pageQuery = '';
try {
  panelDark = localStorage.getItem('service-panel-theme') === 'dark';
  treeMode = localStorage.getItem('service-page-view') === 'tree';
} catch {}
function panelNavigation(nav) {
  const links = new Map(nav.filter(([v]) => canView(v)).map((r) => [r[0], r]));
  return navGroups
    .map(([label, keys]) => {
      const group = keys
        .filter((k) => links.has(k))
        .map((k) => {
          const [v, , t] = links.get(k);
          const current =
            view === v || (view === 'editor' && v === 'pages') || (view === 'bulk' && v === 'categories');
          return (
            '<button type="button" class="' +
            (current ? 'selected' : '') +
            '" data-action="nav" data-view="' +
            v +
            '" ' +
            (current ? 'aria-current="page"' : '') +
            '>' +
            panelIcon(v) +
            esc(t) +
            '</button>'
          );
        })
        .join('');
      return group ? '<div class="nav-caption">' + label + '</div>' + group : '';
    })
    .join('');
}
function panelTrail(nav) {
  const key = view === 'editor' ? 'pages' : view === 'bulk' ? 'categories' : view;
  const title = nav.find(([v]) => v === key)?.[2] || 'Управление';
  const parent = navGroups.find(([, keys]) => keys.includes(key))?.[0] || '';
  const tip = workspaceTips[view];
  return (
    '<div class="panel-trail"><div>' +
    (canView('pages') && view !== 'pages'
      ? '<button type="button" class="trail-link" data-work="home">Обзор</button> / '
      : '') +
    '<span>' +
    esc(parent) +
    '</span> / ' +
    (key === view
      ? '<strong>' + esc(title) + '</strong>'
      : button('nav', title, 'trail-link', 'data-view="' + key + '"') +
        ' / ' +
        esc(view === 'editor' ? editor.title || 'Новая страница' : 'Групповая правка')) +
    '</div>' +
    (tip
      ? '<button type="button" data-work="tip" aria-expanded="false" aria-controls="panel-tip">? Подсказка</button>'
      : '') +
    '</div>' +
    (tip ? '<div id="panel-tip" hidden>' + esc(tip) + '</div>' : '')
  );
}
function rowState(r) {
  if (!r.published) return 'draft';
  return JSON.stringify(r.draft) === JSON.stringify(r.published) ? 'live' : 'changed';
}
function overview() {
  const counts = { draft: 0, live: 0, changed: 0 };
  state.pages.forEach((r) => counts[rowState(r)]++);
  const cards = [
    ['', 'Все страницы', state.pages.length],
    ['published', 'Опубликовано', counts.live + counts.changed],
    ['draft', 'Черновики', counts.draft],
    ['changed', 'Есть правки', counts.changed],
  ];
  return (
    '<section class="overview" aria-label="Обзор сайта">' +
    cards
      .map(
        ([k, label, n]) =>
          '<button type="button" data-work="status" data-key="' +
          k +
          '" aria-pressed="' +
          (pageStatus === k) +
          '"><span>' +
          label +
          '</span><b>' +
          n +
          '</b></button>',
      )
      .join('') +
    '</section>'
  );
}
function pageBrowser() {
  return (
    '<section class="panel page-browser"><div class="page-filters"><label>Найти страницу<input type="search" id="page-query" placeholder="Название или адрес" value="' +
    esc(pageQuery) +
    '"></label><label>Категория<select id="filter">' +
    opts([['', 'Все категории'], ...state.categories.map((c) => [c.id, c.title])], filter) +
    '</select></label><div class="view-choice"><button data-work="list" aria-pressed="' +
    !treeMode +
    '">Список</button><button data-work="tree" aria-pressed="' +
    treeMode +
    '">Дерево</button></div><button data-work="clear">Сбросить</button></div><div id="page-results">' +
    pageResults() +
    '</div></section>'
  );
}
function pageResults() {
  const q = pageQuery.trim().toLocaleLowerCase();
  const rows = state.pages.filter(
    (r) =>
      (!filter || r.draft.category === filter) &&
      (!pageStatus || (pageStatus === 'published' ? r.published : rowState(r) === pageStatus)) &&
      (!q || (r.draft.title + ' ' + path(r.draft)).toLocaleLowerCase().includes(q)),
  );
  const count =
    '<p class="result-count" role="status">Найдено ' + rows.length + ' из ' + state.pages.length + '</p>';
  if (!rows.length) return count + '<p>Попробуйте другой запрос или сбросьте фильтры.</p>';
  if (!treeMode) return count + pageTable(rows);
  const groups = new Map();
  for (const r of rows) {
    const id = r.draft.category || '';
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(r);
  }
  return (
    count +
    '<div class="page-tree">' +
    Array.from(groups, ([id, items]) => {
      const cat = get(state.categories, id);
      return (
        '<details open><summary>' +
        esc(cat?.title || 'Без категории') +
        ' <small>(' +
        items.length +
        ')</small></summary><div>' +
        pageTable(items) +
        '</div></details>'
      );
    }).join('') +
    '</div>'
  );
}
function paintResults() {
  const el = root.querySelector('#page-results');
  if (!el) return;
  el.innerHTML = pageResults();
  root
    .querySelectorAll('[data-work=status]')
    .forEach((b) => b.setAttribute('aria-pressed', String(pageStatus === b.dataset.key)));
  root.querySelector('[data-work=tree]').setAttribute('aria-pressed', String(treeMode));
  root.querySelector('[data-work=list]').setAttribute('aria-pressed', String(!treeMode));
}
root.addEventListener('input', (e) => {
  if (e.target.id === 'page-query') {
    pageQuery = e.target.value;
    paintResults();
  }
});
root.addEventListener('click', (e) => {
  const el = e.target.closest('[data-work]');
  if (!el || busy) return;
  const op = el.dataset.work;
  if (op === 'home') return go('pages');
  if (op === 'homepage' && view === 'pages' && can('drafts')) {
    const home = state.pages.find((r) => r.published?.slug === '' && !r.published.category);
    if (home) openEditor(home);
    return;
  }
  if (op === 'theme') {
    panelDark = !panelDark;
    document.documentElement.classList.toggle('admin-dark', panelDark);
    el.textContent = panelDark ? '☀ Светлая' : '☾ Тёмная';
    try {
      localStorage.setItem('service-panel-theme', panelDark ? 'dark' : 'light');
    } catch {}
  } else if (op === 'tip') {
    const tip = root.querySelector('#panel-tip');
    tip.hidden = !tip.hidden;
    el.setAttribute('aria-expanded', String(!tip.hidden));
  } else if (op === 'nav') {
    const menu = root.querySelector('aside nav');
    const expanded = menu.classList.toggle('expanded');
    el.setAttribute('aria-expanded', String(expanded));
    el.textContent = expanded ? 'Свернуть' : 'Все разделы';
  } else if (view === 'pages') {
    if (op === 'tree' || op === 'list') {
      treeMode = op === 'tree';
      try {
        localStorage.setItem('service-page-view', op);
      } catch {}
    }
    if (op === 'status') {
      pageStatus = el.dataset.key;
      filter = '';
      pageQuery = '';
    }
    if (op === 'clear') {
      filter = '';
      pageStatus = '';
      pageQuery = '';
    }
    root.querySelector('#filter').value = filter;
    root.querySelector('#page-query').value = pageQuery;
    paintResults();
  }
});
