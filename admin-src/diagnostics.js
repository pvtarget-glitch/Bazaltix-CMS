function diagnosticsView() {
  return (
    pageHeader(
      'Диагностика хостинга',
      'Проверка окружения и готовности к публикации. Не является юридическим или полным аудитом безопасности.',
      button('diagnostics-refresh', 'Проверить заново', 'primary'),
    ) +
    performanceView(diagnostics?.performance) + imageDiagnostics(diagnostics?.images) +
    `<div class="panel"><h2>Проверки</h2>${diagnostics ? diagnostics.checks.map((r) => `<div class="item-row"><div><strong>${esc(r.title)}</strong><small>${esc(r.detail)}</small></div><span class="pill ${r.ok ? 'published' : ''}">${r.ok ? 'OK' : 'Проверить'}</span></div>`).join('') + `<p>Черновиков: ${diagnostics.drafts}. Выключенных деревьев меню: ${diagnostics.hiddenMenus}.</p><h2>Проверка содержимого</h2>${diagnostics.issues?.length ? diagnostics.issues.map((r) => `<div class="item-row"><div><strong>${esc(r.title)}</strong><small>${esc(r.path)} · ${esc(r.detail)}</small></div></div>`).join('') : '<p>Проблем в проверенных ссылках и изображениях не обнаружено.</p>'}` : '<p>Нажмите «Проверить заново».</p>'}</div>`
  );
}

async function loadReadiness() {
  if (releaseLoading) return;
  releaseLoading = true;
  try {
    releaseReport = await api('readiness');
    if (view === 'readiness') render();
  } catch (e) {
    flash('', e.message);
  } finally {
    releaseLoading = false;
  }
}
function readinessView() {
  const r = releaseReport;
  const done = r?.steps.filter(x=>x.ok).length || 0;
  const links = {
    contacts: 'settings',
    prices: 'prices',
    demo: 'settings',
    content: 'diagnostics',
    seo: 'pages',
    domain: 'settings',
    environment: 'diagnostics',
    '2fa': 'security',
    legal: 'settings',
    live: 'settings',
  };
  return (
    pageHeader(
      'Подготовка к запуску',
      'Мастер проверки сайта: ничего не меняет и не публикует автоматически.',
      button('readiness-refresh', 'Проверить заново', 'primary'),
    ) +
    (r
      ? `<div class="panel"><h2>Готовность сайта · ${Math.round(100*done/r.steps.length)}%</h2><progress class="launch-progress" aria-label="Готовность сайта" value="${done}" max="${r.steps.length}"></progress><p>Пройдено проверок — ${done} из ${r.steps.length}. Ниже показаны опубликованные страницы. «Исправить» открывает проверку текущего черновика.</p><p class="muted">Рекомендации, а не юридическая экспертиза или разрешение на запуск. Сначала заполните данные, затем проверьте сайт на хостинге.</p>${r.steps.map((x) => `<div class="item-row"><div><strong>${esc(x.title)}</strong><small>${esc(x.detail)}</small></div><div class="actions"><span class="pill ${x.ok ? 'published' : ''}">${x.ok ? 'OK' : 'Проверить'}</span>${button('nav', x.ok?'Открыть':'Исправить', '', 'data-view="' + links[x.id] + '"')}</div></div>`).join('')}</div><div class="panel"><h2>Что проверить на страницах</h2><p>Опубликовано и доступно: ${r.published}. Общие CSS/JS: ${Math.round(r.assetBytes / 1024)} КиБ. Размер файлов — оценка без HTML, сжатия, кеша и сетевых задержек; не измерение скорости загрузки.</p>${button('readiness-filter', readinessOnlyIssues ? 'Показать все страницы' : 'Только с замечаниями')}${
          r.pages
            .filter((p) => !readinessOnlyIssues || p.issues.length)
            .map(
              (p) =>
                `<div class="item-row"><div><strong>${esc(p.title)}</strong><small>${esc(p.path)} · ${Math.round(p.resourceBytes / 1024)} КиБ · ${p.imageCount} изображений</small><small>${esc(p.issues.join(' · ') || 'Замечаний нет')}</small></div>${button('review-draft', 'Исправить', '', 'data-id="' + esc(p.id) + '"')}${button('edit-seo', 'Открыть SEO', '', 'data-id="' + esc(p.id) + '"')}</div>`,
            )
            .join('') || '<p>Замечаний в этой выборке нет.</p>'
        }</div><div class="panel"><h2>Ручная проверка перед запуском</h2><p>Проверьте цены и юридические сведения, меню, смартфон, звонок по номеру, вход и 2FA, экспорт и восстановление копии на отдельном сайте, HTTPS и закрытое хранилище. Только затем разрешайте индексацию.</p></div>`
      : '<div class="panel">Нажмите «Проверить заново», если данные не загрузились.</div>')
  );
}

function seoLengthText() {
  return `Title: ${Array.from(editor?.seo || editor?.title || '').length} символов (ориентир до 65) · Description: ${Array.from(editor?.description || '').length} символов (ориентир до 170)`;
}
root.addEventListener('input', (ev) => {
  const el = ev.target;
  if (el.id === 'block-library-search') {
    const q = el.value.trim().toLocaleLowerCase('ru');
    let n = 0;
    for (const b of root.querySelectorAll('.library-grid [data-type]')) {
      const show = (types[b.dataset.type] || '').toLocaleLowerCase('ru').includes(q);
      b.hidden = !show;
      if (show) n++;
    }
    root.querySelector('#block-library-count').textContent = 'Найдено: ' + n;
  } else if (
    el.closest('[data-scope="page"]') &&
    ['seo', 'description', 'title'].includes(el.dataset.field)
  ) {
    const label = root.querySelector('#seo-length');
    if (label) label.textContent = seoLengthText();
  }
});

let loadingDiagnostics = false;
async function refreshDiagnostics() {
  if (loadingDiagnostics) return;
  loadingDiagnostics = true;
  try {
    diagnostics = await api('diagnostics');
    if (view === 'diagnostics') render();
  } catch (e) {
    if (view === 'diagnostics') flash('', e.message);
  } finally {
    loadingDiagnostics = false;
  }
}

function performanceView(p) {
  if (!p) return '<section class="panel"><h2>Производительность</h2>Обновляем показатели…</section>';
  if (!p.available)
    return '<section class="panel"><h2>Кеш недоступен</h2>Проверьте SQLite и права на папку storage. Страницы формируются при каждом запросе.</section>';
  const total = p.hits + p.misses;
  const percent = total ? ((100 * p.hits) / total).toFixed(1) + '%' : '—';
  const avg = (time, n) => (n ? (time / n / 1000).toFixed(2) + ' мс' : '—');
  const metric = (value, label) => `<div><b>${esc(value)}</b><small>${esc(label)}</small></div>`;
  return `<section class="panel" id="cache-panel">
    <div class="item-row"><h2>Кеш страниц</h2><span class="pill ${p.enabled ? 'published' : ''}">${p.enabled ? 'Включён' : 'Отключён'}</span></div>
    <div class="stats">${metric(percent, 'Из кеша')}${metric(p.hits, 'Попадания')}${metric(p.misses, 'Записи')}${metric(p.entries + ' / ' + p.routes, 'В кеше / маршрутов')}</div>
    <p>HTML в кеше · ${(p.bytes / 1048576).toFixed(2)} МиБ. Среднее время обработки в PHP · ${avg(p.hit_us, p.hits)} из кеша, ${avg(p.miss_us, p.misses)} при формировании.</p>
    <p class="muted">Учитываются попадания и успешные записи с последнего сброса. Запросы с cookie, параметрами и страницы с активными формами пропускаются. Срок хранения — 15 минут. Публикация сразу обновляет версию кеша.</p>
    <div class="actions">${button('cache-control', p.enabled ? 'Отключить кеш' : 'Включить кеш', '', 'data-operation="' + (p.enabled ? 'disable' : 'enable') + '"')}${button('cache-control', 'Очистить кеш', '', 'data-operation="clear"')}</div>
    <small>Обе команды удаляют сохранённый HTML и сбрасывают статистику.</small>
  </section>`;
}
