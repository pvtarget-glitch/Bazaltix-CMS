function pagesView() {

  return (
    pageHeader(
      state.settings?.name || 'Страницы',
      'Обзор сайта · выберите показатель, чтобы отфильтровать страницы.',
      (state.pages.some(r=>r.published?.slug===''&&!r.published.category)?'<button type="button" data-work="homepage">Править главную</button>':'')+button('new-page', '+ Новая страница', 'primary') + (can('drafts')?'<button type="button" data-page-wizard>Собрать по шагам</button>':''),
    ) +
    recoveryPanel() + overview() +
    (isOwner() && moduleEnabled('analytics') && state.storageMode === 'sqlite' ? '<div id="traffic-summary"></div>' : '') +
    pageBrowser()
  );
}
function pageTable(rows){
  return `<div class="table-scroll"><table><thead><tr><th>Название / адрес</th><th>Категория</th><th>Состояние</th><th>Действия</th></tr></thead><tbody>${rows.map((r) => `<tr><td><strong>${esc(r.draft.title)}</strong><small>${esc(path(r.draft))}</small>${r.updatedBy ? `<small>Изменил · ${esc(r.updatedBy)}</small>` : ''}</td><td>${esc(get(state.categories, r.draft.category)?.title || 'Общая')}</td><td><span class="pill ${r.published ? 'published' : ''}">${r.published ? (JSON.stringify(r.draft) === JSON.stringify(r.published) ? 'Опубликована' : 'Есть правки') : 'Черновик'}</span></td><td><div class="actions">${button('edit', 'Редактировать', '', `data-id="${r.id}"`)}${r.published ? `<a class="button" href="${esc(path(r.published))}" target="_blank" rel="noopener" aria-label="Открыть страницу в новой вкладке">${panelIcon("open")}</a>` : ''}${button('copy', 'Копия', '', `data-id="${r.id}"`)}${r.published?.slug === '' ? '' : button('delete-page', 'Удалить', 'danger', `data-id="${r.id}"`)}</div></td></tr>`).join('')}</tbody></table></div>`;
}

function templatesView() {
  return (
    pageHeader('Шаблоны страниц', 'Сохраните набор блоков в редакторе и применяйте на других страницах.') +
    `<div class="panel">${state.templates.length ? state.templates.map((t) => `<div class="item-row"><div><strong>${esc(t.title)}</strong><small>${t.blocks.length} блоков</small></div>${button('delete-template', 'Удалить', 'danger', `data-id="${t.id}"`)}</div>`).join('') : '<p>Пока нет шаблонов. Откройте страницу и нажмите «Сохранить как шаблон».</p>'}</div>`
  );
}

function allTemplates() {
  const make = (type, title, variant = 'standard') => ({ ...defaults(type), title, variant });
  return [
    {
      id: 'builtin-landing',
      title: 'Готовый · Лендинг ремонта',
      blocks: [
        make('hero', 'Ремонт техники', 'feature'),
        make('benefits', 'Преимущества'),
        { ...make('cards', 'Услуги', 'outline'), catalog: true },
        make('price', 'Стоимость ремонта'),
        make('steps', 'Как мы работаем'),
        make('faq', 'Вопросы и ответы'),
        make('call', 'Связаться с мастером'),
      ],
    },
    {
      id: 'builtin-fault',
      title: 'Готовый · Неисправность',
      blocks: [
        make('hero', 'Диагностика неисправности'),
        make('text', 'Возможные причины'),
        make('price', 'Стоимость работ'),
        make('call', 'Уточнить условия'),
      ],
    },
    {
      id: 'builtin-brand',
      title: 'Готовый · Производитель',
      blocks: [
        make('hero', 'Ремонт техники производителя'),
        { ...make('faults', 'Неисправности'), catalog: true },
        make('price', 'Стоимость работ'),
        make('call', 'Связаться с мастером'),
      ],
    },
    ...state.templates,
  ];
}

function trashView() {
  const total = (state.trash || []).length,
    pages = Math.max(1, Math.ceil(total / 20));
  trashPageIndex = Math.max(0, Math.min(trashPageIndex, pages - 1));
  return (
    pageHeader(
      'Корзина',
      'До 200 страниц. Восстановление возвращает черновик, не включает публикацию или меню.',
    ) +
    `<div class="panel">${
      (state.trash || [])
        .slice(trashPageIndex * 20, trashPageIndex * 20 + 20)
        .map(
          (r) =>
            `<div class="item-row trash-row"><div><strong>${esc(r.draft.title)}</strong><small>${esc(path(r.draft))} · ${esc(new Date(r.deletedAt).toLocaleString('ru-RU'))}</small></div><div class="actions">${button('trash-restore', 'Восстановить', '', 'data-id="' + esc(r.id) + '"')}${button('trash-purge', 'Удалить навсегда', 'danger', 'data-id="' + esc(r.id) + '"')}</div></div>`,
        )
        .join('') || '<p>Корзина пуста.</p>'
    }</div><div class="actions">${trashPageIndex > 0 ? button('trash-prev', '← Назад') : ''}<span>Страница ${trashPageIndex + 1} из ${pages} · всего ${total}</span>${trashPageIndex + 1 < pages ? button('trash-next', 'Далее →') : ''}</div>`
  );
}
