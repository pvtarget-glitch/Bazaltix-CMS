function categoryView() {
  return (
    pageHeader(
      state.siteConfig?'Категории страниц':'Категории техники',
      'Создавайте независимые разделы с едиными шаблонами.',
      button('new-category', '+ Категория', 'primary'),
    ) +
    `<div class="panel" ${moduleEnabled('kits')?'':'hidden'}><h2>Готовые комплекты</h2><p class="muted">17 страниц-черновиков, справочники, иллюстрация и скрытое дерево меню. Цены не выдумываются; существующие категории не перезаписываются.</p><div class="kit-grid">${[
      ['washers', 'Стиральные машины', 'stiralnye-mashiny', 1],
      ['fridges', 'Холодильники', 'holodilniki', 10],
      ['dishwashers', 'Посудомоечные машины', 'posudomoechnye-mashiny', 11],
      ['televisions', 'Телевизоры', 'televizory', 16],
      ['ovens', 'Духовые шкафы', 'duhovye-shkafy', 17],
      ['hobs', 'Варочные панели', 'varochnye-paneli', 18],
      ['airconditioners', 'Кондиционеры', 'kondicionery', 19],
      ['microwaves', 'Микроволновые печи', 'mikrovolnovye-pechi', 20],
    ]
      .map(
        ([k, t, sl, n]) =>
          `<div class="kit-card"><img src="/uploads/${n.toString(16).padStart(32, '0')}.webp" alt=""><strong>${t}</strong>${state.categories.some((c) => c.slug === sl) ? '<small>Категория уже есть</small>' : button('install-kit', 'Создать комплект', 'primary', `data-kit="${k}"`)}</div>`,
      )
      .join(
        '',
      )}</div></div><div class="panel">${state.categories.map((c) => `<div class="item-row"><div><strong>${esc(c.title)}</strong><small>/${esc(c.slug)} · ${c.enabled ? 'Включена' : 'Скрыта'} · ${get(state.categoryMenus, c.id)?.root.enabled ? 'Меню включено' : get(state.categoryMenus, c.id) ? 'Меню ожидает проверки' : 'Старое меню'}</small></div><div class="actions">${button('nav', 'Меню', '', 'data-view="menu"')}${button('bulk-open', 'Массовые действия', '', `data-id="${c.id}"`)}${button('edit-category', 'Изменить', '', `data-id="${c.id}"`)}${button('category-design-open', 'Оформление', '', `data-id="${c.id}"`)}${button('delete-category', 'Удалить', 'danger', `data-id="${c.id}"`)}</div></div>`).join('')}</div>${categoryEdit ? `<div class="panel" data-scope="category"><h2>${categoryEdit.id ? 'Редактирование' : 'Новая категория'}</h2>${field('Название', 'title', categoryEdit.title)}${field('Адрес', 'slug', categoryEdit.slug)}${field('Описание', 'description', categoryEdit.description, 'textarea')}${check('Показывать на сайте после публикации страниц', 'enabled', categoryEdit.enabled)}${!categoryEdit.id ? '<p class="muted">Автоматически создаются черновики обзора, услуг, неисправностей, цен и марок, а также выключенное дерево меню.</p>' : ''}${button('save-category', 'Сохранить', 'primary')}</div>` : ''}${categoryDesignPanel()}`
  );
}
function priceView() {
  return (
    pageHeader(
      'Общий прайс',
      'Одна позиция может использоваться на любом количестве страниц.',
      button('new-price', '+ Позиция', 'primary'),
    ) +
    `<div class="panel">${state.prices.map((p) => `<div class="item-row"><div><strong>${esc(p.title)}</strong><small>${esc(get(state.categories, p.category)?.title || 'Общая')} · ${esc(p.price || 'Цена не указана')}</small></div><div class="actions">${button('edit-price', 'Изменить', '', `data-id="${p.id}"`)}${button('delete-price', 'Удалить', 'danger', `data-id="${p.id}"`)}</div></div>`).join('')}</div>${priceEdit ? `<div class="panel" data-scope="price"><h2>Позиция прайса</h2>${select('Категория', 'category', priceEdit.category, categories())}${field('Название работы', 'title', priceEdit.title)}${field('Стоимость (например 1 500 ₽)', 'price', priceEdit.price)}${field('Условия, что включено', 'note', priceEdit.note, 'textarea')}${button('save-price', 'Сохранить', 'primary')}</div>` : ''}`
  );
}

function catalogView() {
  const rows = state.catalog.filter((r) => !catalogFilter || r.type === catalogFilter);
  return (
    pageHeader(
      'Справочники',
      'Записи можно повторно использовать в блоках нужной категории.',
      button('catalog-new', '+ Запись', 'primary'),
    ) +
    `<div class="panel"><label>Тип<select id="catalog-filter">${opts([['', 'Все'], ...Object.entries(catalogTypes)], catalogFilter)}</select></label>${rows.map((r) => `<div class="item-row"><div><strong>${esc(r.title)}</strong><small>${esc(catalogTypes[r.type])} · ${esc(get(state.categories, r.category)?.title || 'Все категории')}</small></div><div class="actions">${r.pageId && get(state.pages, r.pageId) ? button('edit', 'Открыть страницу', '', `data-id="${r.pageId}"`) : button('catalog-page', 'Создать страницу', '', `data-id="${r.id}"`)}${button('catalog-edit', 'Изменить', '', `data-id="${r.id}"`)}${button('catalog-delete', 'Удалить', 'danger', `data-id="${r.id}"`)}</div></div>`).join('') || '<p>Записей пока нет.</p>'}</div>${catalogEdit ? `<div class="panel" data-scope="catalog"><h2>Запись справочника</h2>${select('Тип', 'type', catalogEdit.type, Object.entries(catalogTypes))}${select('Категория', 'category', catalogEdit.category, categories())}${field('Название', 'title', catalogEdit.title)}${field('Описание', 'text', catalogEdit.text, 'textarea')}${select('Связанная страница (ссылка после публикации)', 'pageId', catalogEdit.pageId || '', [['', 'Не привязана'], ...state.pages.map((r) => [r.id, r.draft.title + ' · ' + path(r.draft)])])}${field('Внутренняя ссылка (если страница не привязана)', 'link', catalogEdit.link)}${mediaSelect('Изображение', 'image', catalogEdit.image)}${field('Alt', 'alt', catalogEdit.alt)}${button('catalog-save', 'Сохранить', 'primary')}</div>` : ''}`
  );
}
