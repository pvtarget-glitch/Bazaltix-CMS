function cmsFormChoice(b) {
  const forms = JSON.parse(document.getElementById('app')?.dataset.formCatalog || '{}');
  const choices = Object.entries(forms).map(([id,title]) => [id, title + ' · ' + id.slice(0,8)]);
  if (b.formsId && !forms[b.formsId]) choices.push([b.formsId,'Нет в каталоге · ' + b.formsId]);
  if (!choices.length) return '';
  return select('Приём заявок','formsId',b.formsId || '',[['','Встроенная форма CMS'],...choices]) +
    '<p class="muted">Внешняя форма принимает ответы в Bazaltix Forms. Поля и включение локальной формы ниже относятся только к CMS.</p>';
}

function updateEditorCount(input) {
  if (view !== 'editor' || !input?.dataset?.field) return;
  const page = !!input.closest('[data-scope=page]');
  const limits = page
    ? { title: 240, slug: 100, seo: 240, description: 500 }
    : { title: 500, text: 16000, alt: 300, buttonLabel: 100 };
  const max = limits[input.dataset.field];
  if (!max || !input.closest('label')) return;
  const count = input.closest('label').querySelector('.byte-count') || document.createElement('small');
  count.className = 'byte-count';
  const size = new TextEncoder().encode(input.value.trim()).length;
  count.textContent = Array.from(input.value).length + ' симв. · ' + size + '/' + max + ' байт';
  count.style.color = size > max ? '#be123c' : '';
  input.after(count);
}
root.addEventListener('focusin', (e) => updateEditorCount(e.target));
root.addEventListener('input', (e) => updateEditorCount(e.target));
function renderEditor() {
  const b = editor.blocks[active];
  return (
    pageHeader(
      editor.title || 'Новая страница',
      (record?.updatedBy?'Последнее изменение · '+record.updatedBy+'. ':'')+'Блоков ' + editor.blocks.length + '/80. Изменения видны посетителям только после публикации.',
      button('assistant', 'Проверить страницу') + button('save', 'Сохранить черновик') + button('publish', 'Опубликовать', 'primary'),
    ) +
    saveBar() + (tab==="blocks"?modeSwitch():"") +
    `<div class="editor-top actions">${button('nav', '← Страницы', '', `data-view="pages"`)}${record?.published ? `<a class="button" href="${esc(path(record.published))}" target="_blank" rel="noopener">Открыть страницу ↗</a>` : ''}${button('tab', 'Блоки', tab === 'blocks' ? 'selected' : '', 'data-tab="blocks"')}${button('tab', 'Параметры и SEO', tab === 'settings' ? 'selected' : '', 'data-tab="settings"')}${button('tab', 'История', tab === 'history' ? 'selected' : '', 'data-tab="history"')}${button('save-template', 'Сохранить как шаблон')}${record?.published && record.published.slug !== '' ? button('unpublish', 'Снять с публикации', 'danger') : ''}</div>` +
    (tab === 'settings'
      ? `<div class="panel" data-scope="page">${field('Название страницы', 'title', editor.title)}${field('Адрес (латиница; пустой — главная)', 'slug', editor.slug)}${select('Категория', 'category', editor.category, categories())}${check('Показывать в меню', 'nav', editor.nav)}${check('Не индексировать эту страницу и исключить из Sitemap','noindex',editor.noindex)}${field('SEO title', 'seo', editor.seo)}${field('Meta description', 'description', editor.description, 'textarea')}${button('fill-seo', 'Заполнить пустые поля SEO')}<p class="muted" id="seo-length">${seoLengthText()}</p>${socialEditor()}</div>`
      : tab === 'history'
        ? revisionPanel()
        : `<div class="builder-jump"><button type="button" data-build="outline">Блоки</button><button type="button" data-build="properties">Правка</button><button type="button" data-build="preview-panel">Вид</button></div><div class="editor-grid ${easyEditing?"easy-edit":""}"><section class="panel outline"><h2>Блоки страницы</h2><button type="button" class="primary" data-build="sections">＋ Готовая секция</button><p class="muted">Перетаскивайте мышью или используйте стрелки.</p><div id="outline">${editor.blocks.map((x, i) => `<div class="outline-row ${i === active ? 'active' : ''}" draggable="true" data-index="${i}"><span class="handle" title="Перетащить">⠿</span><button type="button" class="block-select" data-action="select-block" data-index="${i}">${esc(x.globalId ? 'Общий · ' + (get(state.globalBlocks, x.globalId)?.title || blockTypeName(x.type)) : blockTypeName(x.type))}<small>${esc(x.globalId ? get(state.globalBlocks, x.globalId)?.published?.title || 'Связанный блок' : x.title || 'Без заголовка')}${x.visible ? '' : ' · скрыт'}</small></button></div>`).join('')}</div><label>Добавить блок<select id="new-type">${opts(availableBlockTypes(), 'hero')}</select></label>${button('add-block', '+ Добавить', 'primary')}${blockClipboard ? button('clipboard-paste', 'Вставить скопированный блок') : ''}${sharedPicker()}<details class="builder-more"><summary>Каталог и шаблоны</summary><details class="block-library"><summary>Каталог блоков</summary><label>Найти блок<input type="search" id="block-library-search" placeholder="Например: гарантии"></label><p class="muted" id="block-library-count">${availableBlockTypes().length} блоков</p><div class="library-grid">${availableBlockTypes()
            .map(
              ([k, t]) =>
                `<button type="button" data-action="add-library" data-type="${k}"><span class="mini-block mini-${k}"><i></i><i></i><i></i></span>${esc(t)}</button>`,
            )
            .join(
              '',
            )}</div></details><label>Применить шаблон<select id="template-choice">${opts([['', 'Выберите шаблон'], ...allTemplates().map((t) => [t.id, t.title])], '')}</select></label>${button('apply-template', 'Применить')}</details></section><section class="panel properties" data-scope="block"><h2>${b ? esc(blockTypeName(b.type)) : 'Выберите блок'}</h2>${propertyTools(b)}${b ? blockFields(b) : '<p>Добавьте первый блок страницы.</p>'}</section><section class="panel preview-panel ${canvasWide?"canvas-wide":""}"><div class="preview-head"><div><h2>Предпросмотр</h2><small>Нажмите на текст для правки. Перетащите блок за ручку или используйте стрелки.</small></div><div class="actions">${button('screen', 'ПК', screen === 'desktop' ? 'selected' : '', 'data-screen="desktop"')}${button('screen', 'Телефон', screen === 'mobile' ? 'selected' : '', 'data-screen="mobile"')}${canvasTools()}<button type="button" data-build="view">Только просмотр</button>${button('preview', '↻')}</div></div><div class="preview-wrap ${screen}"><iframe id="preview" title="Предпросмотр страницы" sandbox="allow-same-origin"></iframe></div></section></div>`)
  );
}
function rawBlockFields(b, shared = false) {
  if (b.globalId && !shared)
    return `<p class="muted">Связанный общий блок: ${esc(get(state.globalBlocks, b.globalId)?.title || 'Не найден')}. Содержимое меняется в разделе «Общие блоки».</p>${check('Показывать на этой странице', 'visible', b.visible)}${button('move-up', '↑')}${button('move-down', '↓')}${button('detach-global', 'Сделать независимой копией')}${button('remove-block', 'Удалить со страницы', 'danger')}`;
  return `${shared ? '' : `<div class="actions block-actions">${button('move-up', '↑')}${button('move-down', '↓')}${button('copy-block', 'Дублировать')}${button('clipboard-copy', 'Копировать в буфер')}${button('remove-block', 'Удалить', 'danger')}</div>${button('make-global', 'Создать общий блок из этого')}`}${select(
    'Компоновка',
    'layout',
    b.layout || 'default',
    [
      ['default', 'Обычная'],
      ['reverse', 'Фото слева'],
      ['center', 'По центру'],
      ['list', 'Список'],
    ],
  )}${check('Показывать блок', 'visible', b.visible)}${
    !['divider', 'space'].includes(b.type)
      ? `<details class="type-controls"><summary>Типографика и цвет</summary>${select(
          'Размер заголовка',
          'titleSize',
          b.titleSize || 'auto',
          [
            ['auto', 'По теме'],
            ['small', 'Малый'],
            ['medium', 'Средний'],
            ['large', 'Крупный'],
          ],
        )}${select('Размер текста', 'textSize', b.textSize || 'auto', [
          ['auto', 'По теме'],
          ['small', 'Малый'],
          ['medium', 'Средний'],
          ['large', 'Крупный'],
        ])}${select('Выравнивание', 'textAlign', b.textAlign || 'auto', [
          ['auto', 'По теме'],
          ['left', 'Слева'],
          ['center', 'По центру'],
          ['right', 'Справа'],
        ])}${field('Цвет заголовка (#RRGGBB или пусто)', 'titleColor', b.titleColor || '')}${field('Цвет текста (#RRGGBB или пусто)', 'textColor', b.textColor || '')}${['hero', 'call', 'promo'].includes(b.type) ? field('Текст кнопки звонка', 'buttonLabel', b.buttonLabel || '') : ''}</details>`
      : ''
  }${
    !['divider', 'space'].includes(b.type)
      ? field('Заголовок', 'title', b.title) +
        field('Текст', 'text', b.text, 'textarea') +
        mediaSelect('Изображение', 'image', b.image) +
        `<label ${can('media')?'':'hidden'}>Загрузить фото в блок<input ${can('media')?'':'disabled'} id="block-file"  type="file" accept="image/png,image/jpeg,image/webp"></label>${button('block-upload', 'Загрузить и выбрать')}` +
        field('Описание изображения (alt)', 'alt', b.alt) +
        (b.type === 'hero'
          ? select('Встроенная иллюстрация (если нет изображения)', 'heroArt', b.heroArt || 'none', [
              ['none', 'Нет'],
              ['washer', 'Стиральная машина'],
              ...Object.entries(industryLabels),
            ])
          : '')
      : ''
  }<div class="two">${select('Фон', 'bg', b.bg, [
    ['default', 'По умолчанию'],
    ['soft', 'Мягкий'],
    ['accent', 'Акцентный'],
    ['white', 'Белый'],
  ])}${select('Отступы', 'spacing', b.spacing, [
    ['compact', 'Малые'],
    ['normal', 'Обычные'],
    ['large', 'Большие'],
  ])}${select('Ширина', 'width', b.width, [
    ['normal', 'Обычная'],
    ['wide', 'Широкая'],
    ['narrow', 'Узкая'],
  ])}${select('Колонки', 'columns', b.columns, [
    [1, '1'],
    [2, '2'],
    [3, '3'],
    [4, '4'],
  ])}</div>${select('Оформление', 'variant', b.variant || 'standard', [
    ['standard', 'Стандартное'],
    ['outline', 'Контур'],
    ['minimal', 'Минимализм'],
    ['feature', 'Акцент'],
    ['soft', 'Мягкие карточки'],
    ['flat', 'Без рамок'],
  ])}${moduleEnabled('catalog') && catalogTypes[b.type] ? check('Добавлять записи из общего справочника', 'catalog', b.catalog) + select('Категория справочника', 'catalogCategory', b.catalogCategory || '', [['', 'Категория страницы'], ...state.categories.map((c) => [c.id, c.title])]) : ''}${(listTypes.has(b.type) || b.type.startsWith('x-')) ? `<h3>Элементы блока</h3>${b.items.map((r, i) => `<div class="item-editor" data-item="${i}"><div class="item-row"><strong>Элемент ${i + 1}</strong>${shared?'':itemMoves(i,b.items.length)}${button('remove-item', 'Удалить', 'danger', `data-index="${i}"`)}</div>${field(extensionLabel(b.type,'title',b.type === 'faq' ? 'Вопрос' : 'Название'), 'title', r.title)}${field(extensionLabel(b.type,'text',b.type === 'faq' ? 'Ответ' : b.type === 'price' ? 'Цена / условия' : 'Описание'), 'text', r.text, 'textarea')}${!['faq', 'price'].includes(b.type) ? field('Внутренняя ссылка (например /kontakty)', 'link', r.link) + mediaSelect('Изображение', 'image', r.image) + field('Alt', 'alt', r.alt) : ''}</div>`).join('')}${button('add-item', '+ Элемент')}` : ''}${b.type === 'form' ? `${cmsFormChoice(b)}<h3>Поля формы CMS</h3><p class="muted">Телефон обязателен. Для приёма заявок включите формы в настройках, заполните правовые сведения и опубликуйте страницу. Предпросмотр не отправляет данные.</p>${check('Имя (необязательно)', 'formName', b.formName)}${check('Описание неисправности (необязательно)', 'formMessage', b.formMessage)}${field('Надпись кнопки', 'buttonLabel', b.buttonLabel || 'Отправить заявку')}` : ''}${b.type === 'price' ? `<h3>Позиции из общего прайса</h3>${state.prices.map((p) => `<label class="check"><input type="checkbox" data-price="${p.id}" ${b.priceIds.includes(p.id) ? 'checked' : ''}> ${esc(p.title)} · ${esc(p.price || 'не указана')}</label>`).join('')}` : ''}`;
}

async function writePage(publish, automatic) {
  if (!editor.title.trim()) {
    if (automatic) throw Object.assign(Error('Заполните название'), { status: 400 });
    tab = 'settings';
    render();
    flash('', 'Укажите название страницы.');
    return;
  }
  if (!editor.slug && (!record || record.published?.slug !== '') && !editor.category) {
    if (automatic) throw Object.assign(Error('Заполните адрес'), { status: 400 });
    tab = 'settings';
    render();
    flash('', 'Укажите адрес новой страницы.');
    return;
  }
  const snapshot = JSON.stringify(editor);
  const payload = {
    id: record?.id || '',
    data: editor,
    revision: record?.revision || '',
    siteRev: state.rev,
    partial: true,
  };
  let result;
  try {
    result = await api(publish ? 'page-publish' : 'page-save', payload, false, automatic);
  } catch (err) {
    if (err.status !== 409 || automatic) throw err;
    reportWriteError(err);
    await showConflict();
    return;
  }
  if (result.page) {
    const i = state.pages.findIndex((p) => p.id === result.page.id);
    if (i < 0) state.pages.push(result.page);
    else state.pages[i] = result.page;
    state.rev = result.rev;
    if (result.categoryMenus) state.categoryMenus = result.categoryMenus;
    if (result.redirects) state.redirects = result.redirects;
    record = result.page;
  } else {
    state = result.state;
    record = get(state.pages, result.savedId);
  }
  mediaUsageFailed = false;
  releaseReport = null;
  const s = editing;
  s.base = JSON.stringify(record.draft);
  s.savedAt = new Date().toLocaleTimeString('ru-RU');
  s.paused = false;
  s.retries = 0;
  s.message = '';
  if (JSON.stringify(editor) !== snapshot) {
    editor.id = record.id;
    s.last = JSON.stringify(editor);
    cacheRecovery(s);
    scheduleDraft();
    dirty = true;
    flash('Предыдущая версия сохранена. Есть новые несохранённые изменения.');
    return;
  }
  clearRecovery(s);
  dirty = false;
  if (automatic) {
    s.base = s.last = snapshot;
    const indicator = root.querySelector('#dirty-indicator');
    if (indicator) indicator.hidden = true;
    return;
  }
  editor = clone(record.draft);
  s.last = s.base;
  if (tab === 'history') record.history = (await api('history', { kind: 'pages', id: record.id })).history;
  notice = publish ? 'Страница опубликована.' : 'Черновик сохранён.';
  render();
}
function markDirty(group = null) {
  dirty = true;
  if (view === 'editor') trackEdit(group);
  const el = document.querySelector('#dirty-indicator');
  if (el) el.hidden = false;
}
async function showConflict() {
  const latest = await api('state');
  const current = get(latest.pages, record.id);
  const dialog = document.createElement('dialog');
  dialog.className = 'page-conflict';
  dialog.innerHTML =
    '<h2>Страница изменилась</h2><p>Сохранение отменено. Ваш текст остался в редакторе.</p><div></div><form method="dialog"><button value="stay">Продолжить работу</button> <button value="copy">Создать черновик-копию</button> <button value="reload">Загрузить с сервера</button></form>';
  for (const [title, page] of [
    ['Ваш вариант', editor],
    ['На сервере', current?.draft],
  ]) {
    const label = document.createElement('label');
    label.textContent = title;
    const field = document.createElement('textarea');
    field.readOnly = true;
    field.value = page ? JSON.stringify(page, null, 2) : 'Страница удалена';
    label.append(field);
    dialog.querySelector('div').append(label);
  }
  dialog.querySelector('[value=reload]').disabled = !current;
  document.body.append(dialog);
  dialog.addEventListener(
    'close',
    () => {
      dialog.remove();
      if (dialog.returnValue === 'copy') {
        editing.undo = [];
        editing.redo = [];
        editing.group = null;
        state = latest;
        record = null;
        editor.id = '';
        editor.nav = false;
        editor.slug = 'copy-' + uid();
        editing.base = '';
        editing.last = JSON.stringify(editor);
        dirty = true;
        editing.paused = true;
        editing.message = 'Копия · сохраните вручную';
        cacheRecovery(editing);
        tab = 'settings';
        render();
        flash('Укажите адрес копии и сохраните её как черновик.');
      } else if (
        dialog.returnValue === 'reload' &&
        confirm('Отбросить свои правки и открыть серверную версию?')
      ) {
        state = latest;
        dirty = false;
        openEditor(current);
      }
    },
    { once: true },
  );
  dialog.showModal();
}
function canAddBlock() {
  if (editor.blocks.length < 80) return true;
  flash('', 'Достигнут лимит в 80 блоков. Удалите блок перед добавлением нового.');
  return false;
}
function touch(group = null) {
  markDirty(group);
  queuePreview();
}
function move(from, to) {
  if (to < 0 || to >= editor.blocks.length || from === to) return;
  const [b] = editor.blocks.splice(from, 1);
  editor.blocks.splice(to, 0, b);
  active = to;
  touch();
  render();
}
