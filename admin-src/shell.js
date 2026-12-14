function flash(message = '', err = '') {
  notice = message;
  error = err;
  const el = document.querySelector('#messages');
  if (el)
    el.innerHTML = message
      ? `<div class="success" role="status">${esc(message)}</div>`
      : err
        ? `<div class="error" role="alert">${esc(err)}</div>`
        : '';
}
function guard() {
  return !dirty || confirm('Есть несохранённые изменения. Покинуть редактор?');
}
function go(v) {
  if (!canView(v)) return;
  if (!guard()) return;
  if (view === 'requests') crmFilters = {};
  if (v === 'diagnostics') diagnostics = null;
  if (v === 'readiness') releaseReport = null;
  if (view === 'settings' && dirty) settingsEdit = null;
  if (view === 'menu') resetMenuDrafts();
  endEditing();
  dirty = false;
  editor = null;
  record = null;
  globalEdit = null;
  if(view!=='pages'&&v==='pages'){pageStatus='';pageQuery='';filter=''}
  view = v;
  notice = error = '';
  render();
}
function openEditor(row = null, copy = false) {
  if (!guard()) return;
  if (view === 'menu') resetMenuDrafts();
  endEditing();
  previewScroll = 0;
  record = copy ? null : row;
  editor = row
    ? clone(row.draft)
    : {
        title: '',
        slug: '',
        category: filter,
        seo: '',
        description: '',
        nav: false,
        blocks: [defaults('hero')],
      };
  if (copy) {
    editor.title += ' — копия';
    editor.slug = (editor.slug || 'home') + '-copy';
    editor.id = '';
    editor.nav = false;
  }
  active = 0;
  tab = 'blocks';
  view = 'editor';
  dirty = copy;
  beginEditing();
  notice = error = '';
  render();
}
function shell(content) {
  const nav = [
    ['pages', '▤', 'Страницы'],
    ...(isOwner() && state.storageMode === 'sqlite' ? [['analytics', '▥', 'Аналитика']] : []),
    ...(isOwner() ? [['products', '▦', 'Товары']] : []),
    ['categories', '▦', state.siteConfig?'Категории страниц':'Категории техники'],
    ...(isOwner() ? [['modules','◫','Модули сайта'],['industries','◈','Отраслевые шаблоны']] : []),
    ['prices', '₽', 'Общий прайс'],
    ['catalog', '▦', 'Справочники'],
    ['menu', '☰', 'Меню'],
    ['templates', '▧', 'Шаблоны'],
    ['globals', '▣', 'Общие блоки'],
    ['media', '▨', 'Медиатека'],
    ['settings', '⚙', 'Дизайн и настройки'],
    ['backup', '↓', 'Резервные копии'],
    ...(isOwner() ? [['updates','↻','Обновления']] : []),
    ['diagnostics', '✓', 'Диагностика'],
    ['readiness', '◎', 'Подготовка к запуску'],
    ['users', '♙', 'Пользователи'],
    ...(!isOwner() ? [['seo', '◎', 'SEO страниц']] : []),
    ['security', '🔒', 'Безопасность'],
    ['requests', '✉', 'Заявки'],
    ['trash', '▥', 'Корзина'],
    ['search', '⌕', 'Поиск'],
    ['help', '?', 'Справка'],
  ];
  root.innerHTML = `<div class="layout"><aside><a class="brand" href="/admin"><span class="mark" aria-hidden="true"></span><span>Bazaltix CMS<small>${esc(state.version)}</small></span></a><button type="button" class="expand-nav" data-work="nav" aria-expanded="false">Все разделы</button><nav>${panelNavigation(nav)}</nav><div class="side-bottom"><a href="/" target="_blank" rel="noopener">${panelIcon("open")} Открыть сайт</a><form method="post"><input type="hidden" name="csrf" value="${esc(csrf)}"><button name="action" value="logout">Выйти</button></form><small>v${esc(state.version)} · ${esc(state.storageMode.toUpperCase())}</small></div></aside><main class="main"><div class="topbar"><span>${isOwner() ? 'Управление сайтом' : esc(state.account.login) + ' · ' + roleTitles[state.account.role]}</span>${interfaceSelector()}<button type="button" data-work="theme">${panelDark?'☀ Светлая':'☾ Тёмная'}</button><button type="button" id="trusted-status" class="pill" data-action="trusted-stop" title="Завершить доверенный режим" hidden></button><span id="dirty-indicator" role="status" class="pill" ${dirty ? '' : 'hidden'}>Несохранённые изменения</span>${button('nav', '⌕ Поиск', '', 'data-view="search"')}<span class="pill ${state.settings?.live ? 'published' : ''}">${state.settings?.live ? 'Индексация разрешена' : 'Демонстрационный режим'}</span></div><div id="mode-tools"></div>${panelTrail(nav)}<div id="messages"></div><div id="security-welcome" hidden></div>${content}</main></div>`;
  applyInterfaceMode();
  if(view==="editor") bindListMoves();
  flash(notice, error);
  renderSecuritySummary();
  drawRequestBadge();
}
function pageHeader(title, desc, actions = '') {
  return `<div class="page-header"><div><h1>${esc(title)}</h1><p>${esc(desc)}</p></div><div class="actions">${actions}</div></div>`;
}

function render() {
  loadInterfaceMode();
  registerBlocks();
  const oldAside = root.querySelector('aside'),
    oldNav = oldAside?.querySelector('nav');
  const sideScroll = oldAside?.scrollTop || 0,
    navScroll = oldNav?.scrollTop || 0;
  const focusedView = document.activeElement?.closest('aside nav button')?.dataset.view;
  const previous = root.querySelector('#preview');
  if (previous?.contentWindow) previewScroll = previous.contentWindow.scrollY || 0;
  inlineEditing = false;
  shell(
    {
      users: usersView,
      seo: seoView,
      products: productsView,
      modules: moduleCenter,
      industries: industryView,
      pages: pagesView,
      analytics: analyticsView,
      editor: renderEditor,
      categories: categoryView,
      globals: globalView,
      bulk: bulkView,
      prices: priceView,
      templates: templatesView,
      catalog: catalogView,
      menu: menuView,
      media: mediaView,
      settings: settingsView,
      backup: backupView,
      updates: updatesView,
      diagnostics: diagnosticsView,
      readiness: readinessView,
      security: securityView,
      trash: trashView,
      search: searchView,
      help: helpView,
      requests: requestsView,
    }[view](),
  );
  if (view === 'editor') updateSaveBar();
  const newAside = root.querySelector('aside'),
    newNav = newAside?.querySelector('nav');
  if (newAside) newAside.scrollTop = sideScroll;
  if (newNav) {
    newNav.scrollTop = navScroll;
    if (focusedView) {
      const item = Array.from(newNav.querySelectorAll('button[data-view]')).find(
        (b) => b.dataset.view === focusedView,
      );
      item?.focus({ preventScroll: true });
    }
  }
  if (view === 'editor' && tab === 'blocks') refreshPreview();
  if (view === 'analytics') loadAnalytics();
  if (view === 'pages' && moduleEnabled('analytics')) loadAnalytics(true);
  if(view==='modules')loadModuleCenter();
  if(view==='industries')loadIndustries();
  if (view === 'products') loadProducts();
  if (view === 'users') loadTeam();
  if (view === 'updates') loadUpdates();
  if (view === 'security') {
    loadAudit();
    loadFactor();
    loadNoticeStatus();
    loadNoticeSettings();
    loadSessionControl();
    loadPriceAudit();
  }
  if (view === 'diagnostics' && !diagnostics && !loadingDiagnostics) refreshDiagnostics();
  if (view === 'search') updateSearch();
  if (view === 'requests') loadRequests();
  if(view==='media'&&state.mediaUsage)checkMediaSelection();
  if (view === 'media' && !state.mediaUsage && !mediaUsageFailed) loadMediaCounts();
  if (view === 'readiness' && !releaseReport && !releaseLoading) loadReadiness();
}
