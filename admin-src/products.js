let goods = null;
const stockLabels = { available: 'В наличии', order: 'Под заказ', absent: 'Нет в наличии' };
function productsView() {
  return (
    pageHeader('Товары', 'Витрина с заявками в CRM', button('goods-refresh', 'Обновить')) +
    '<div id="goods">Загрузка…</div>'
  );
}
async function loadProducts() {
  const box = root.querySelector('#goods');
  if (!box) return;
  try {
    const data = await api('products-list');
    if (box.isConnected) displayGoods(data);
  } catch (e) {
    if (box.isConnected) box.textContent = e.message;
  }
}
function groupLabel(g) {
  let labels = [g.title],
    parent = g.parent;
  while (parent && labels.length < 5) {
    const p = get(goods.groups, parent);
    if (!p) break;
    labels.unshift(p.title);
    parent = p.parent;
  }
  return labels.join(' / ');
}
function goodsRow(row, kind) {
  const item = kind === 'items',
    attr = 'data-id="' + esc(row.id) + '" data-kind="' + kind + '"';
  return `<div class="item-row goods-row">${item && row.images.length ? `<img width="58" height="58" src="${esc(row.images[0])}" alt="">` : ''}<div><strong>${esc(item ? row.title : groupLabel(row))}</strong><small>${item ? `${esc(row.sku)} · ${row.price === '' ? 'Цена по запросу' : esc(row.price) + ' ₽'} · ${stockLabels[row.stock]} · ${row.published ? 'Опубликован' : 'Скрыт'}` : '/products/' + esc(row.slug)}</small></div><div class="actions">${goods.enabled && (!item || row.published) ? `<a class="button" target="_blank" rel="noopener" href="/products/${esc(row.slug)}">Открыть</a>` : ''}${button('goods-edit', 'Изменить', '', attr)}${button('goods-delete', 'Удалить', 'danger', attr)}</div></div>`;
}
function displayGoods(data) {
  goods = data;
  dirty = false;
  const box = root.querySelector('#goods');
  if (!box) return;
  root.querySelector('#dirty-indicator').hidden = true;
  box.innerHTML = `<section class="panel"><div class="item-row"><strong>Витрина · ${goods.enabled ? 'включена' : 'выключена'}</strong><div class="actions">${goods.enabled ? '<a class="button" href="/products" target="_blank" rel="noopener">Открыть каталог ↗</a>' : ''}${button('goods-toggle', goods.enabled ? 'Отключить' : 'Включить', 'primary')}</div></div><p>Отключение скрывает витрину и сохраняет товары. ${!moduleEnabled('requests')?'Заявки отключены в разделе «Модули сайта».':state.settings.formsEnabled === 'yes' ? 'Заявки включены.' : 'Для заявок включите формы в разделе «Дизайн и настройки».'}</p></section>
 <div id="goods-editor"></div>
 <section class="panel" id="goods-batch"></section>
 <section class="panel"><div class="item-row"><h2>Категории · ${goods.groups.length}</h2>${button('goods-edit', '+ Категория', '', 'data-kind="groups"')}</div>${goods.groups.map((g) => goodsRow(g, 'groups')).join('')}</section>
 <section class="panel"><div class="item-row"><h2>Товары · ${goods.items.length}</h2>${button('goods-edit', '+ Товар', 'primary', 'data-kind="items"')}</div><label>Поиск по названию или артикулу<input type="search" id="goods-search"></label><div id="goods-items">${goods.items.map((r) => goodsRow(r, 'items')).join('') || '<p>Добавьте первый товар. Его можно подготовить при выключенной витрине.</p>'}</div></section>`;
  initBatch(box.querySelector('#goods-batch'), data);
  box.querySelector('#goods-search').oninput = (e) => {
    const q = e.target.value.trim().toLowerCase();
    box.querySelector('#goods-items').innerHTML =
      goods.items
        .filter((r) =>
          (r.title + ' ' + r.sku + ' ' + (r.variants || []).map((v) => v.label + ' ' + v.sku).join(' '))
            .toLowerCase()
            .includes(q),
        )
        .map((r) => goodsRow(r, 'items'))
        .join('') || '<p>Ничего не найдено</p>';
  };
}
function editGoods(kind, id) {
  const item = kind === 'items',
    row = get(goods[kind], id) || {},
    parent = item ? 'group' : 'parent';
  const text = (key, title, multi = false) =>
    `<label>${title}${multi ? `<textarea rows="4" name="${key}">${esc(row[key] || '')}</textarea>` : `<input name="${key}" value="${esc(row[key] || '')}">`}</label>`;
  const check = (key, title) =>
    `<label class="check"><input type="checkbox" name="${key}" ${row[key] ? 'checked' : ''}>${title}</label>`;
  const box = root.querySelector('#goods-editor');
  box.innerHTML = `<section class="panel"><h2>${item ? 'Карточка товара' : 'Категория'}</h2><div class="goods-fields">${text('title', 'Название')}${text('slug', 'Адрес после /products/')}<label>${item ? 'Категория' : 'Родительская категория'}<select name="${parent}">${opts([['', 'Без категории'], ...goods.groups.filter((g) => g.id !== id).map((g) => [g.id, groupLabel(g)])], row[parent])}</select></label></div>
 ${item ? `<div class="goods-fields">${text('sku', 'Артикул / SKU')}${text('price', 'Цена, ₽')}${text('old', 'Старая цена, ₽')}<label>Наличие<select name="stock">${opts(Object.entries(stockLabels), row.stock)}</select></label></div><small>Пустая цена означает «По запросу». Старая цена добавляет товар в акции.</small>` : ''}
 ${text('text', 'Описание', true)}
 ${item ? `${text('specs', 'Характеристики, по одной в строке. Например, Вес: 2 кг', true)}<h3>Галерея</h3><p>До 8 фотографий из медиатеки. Первое выбранное изображение будет обложкой.</p><div class="goods-fields">${Array.from({ length: 8 }, (_, n) => `<label>Фото ${n + 1}<select name="photo${n}">${opts([['', 'Не выбрано'], ...state.media.map((m) => [m.path, m.title || m.path])], row.images?.[n])}</select></label>`).join('')}</div>` : ''}
 ${text('seo', 'SEO-заголовок')}${text('description', 'Описание для поиска', true)}
 ${item ? `<div class="goods-fields">${check('popular', 'Популярные товары')}${check('new', 'Новинки')}${check('published', 'Опубликовать')}</div>` : '<small>Категории видны сразу при включённой витрине.</small>'}
 <div class="actions">${button('goods-save', 'Сохранить', 'primary', 'data-kind="' + kind + '" data-id="' + esc(id) + '"')}${button('goods-cancel', 'Отмена')}</div></section>`;
  if (item) {
    const panel = document.createElement('div');
    panel.innerHTML =
      '<h3>Варианты товара</h3><p>Данные выше относятся к основному варианту. Можно добавить до 20 вариантов с отдельными ценами и артикулами.</p><div id="offer-list"></div><button type="button" class="button">+ Добавить вариант</button>';
    box.querySelector('.goods-fields').nextElementSibling.after(panel);
    const list = panel.querySelector('#offer-list'),
      add = panel.querySelector('button');
    function appendOffer(v = {}) {
      const field = document.createElement('fieldset');
      field.className = 'goods-fields';
      field.innerHTML =
        '<legend>Дополнительный вариант</legend>' +
        Object.entries({
          label: 'Название варианта',
          sku: 'Артикул варианта',
          price: 'Цена, ₽',
          old: 'Старая цена, ₽',
        })
          .map(([k, label]) => `<label>${label}<input data-offer="${k}" value="${esc(v[k] || '')}"></label>`)
          .join('') +
        `<label>Наличие<select data-offer="stock">${opts(Object.entries(stockLabels), v.stock)}</select></label><button class="button danger" type="button">Убрать вариант</button>`;
      field.querySelector('button').onclick = () => {
        field.remove();
        add.disabled = false;
        box.oninput();
      };
      list.append(field);
      add.disabled = list.children.length >= 20;
      return field;
    }
    (row.variants || []).forEach(appendOffer);
    add.onclick = () => {
      appendOffer().querySelector('input').focus();
      box.oninput();
    };
  }
  box.oninput = () => {
    dirty = true;
    root.querySelector('#dirty-indicator').hidden = false;
  };
  box.scrollIntoView({ block: 'start' });
  box.querySelector('input').focus({ preventScroll: true });
}
registerAction(
  ['goods-refresh', 'goods-toggle', 'goods-edit', 'goods-delete', 'goods-cancel', 'goods-save'],
  async ({ a, id, el }) => {
    if (a !== 'goods-save' && !guard()) return;
    if (a === 'goods-refresh') return loadProducts();
    if (a === 'goods-cancel') return displayGoods(goods);
    const kind = el.dataset.kind;
    if (a === 'goods-edit') {
      dirty = false;
      root.querySelector('#dirty-indicator').hidden = true;
      return editGoods(kind, id);
    }
    const payload = { revision: goods.revision, kind, id };
    if (a === 'goods-toggle') {
      payload.kind = 'enabled';
      payload.value = !goods.enabled;
    }
    if (a === 'goods-delete') {
      if (!confirm('Удалить запись? Восстановление возможно из резервной копии.')) return;
      payload.remove = true;
    }
    if (a === 'goods-save') {
      const data = { images: [] };
      for (const input of root.querySelectorAll('#goods-editor [name]')) {
        if (input.name.startsWith('photo')) {
          if (input.value) data.images.push(input.value);
        } else data[input.name] = input.type === 'checkbox' ? input.checked : input.value.trim();
      }
      if (kind === 'items')
        data.variants = Array.from(root.querySelectorAll('#offer-list fieldset'), (field) =>
          Object.fromEntries(
            Array.from(field.querySelectorAll('[data-offer]'), (input) => [
              input.dataset.offer,
              input.value.trim(),
            ]),
          ),
        );
      payload.data = data;
    }
    displayGoods(await api('products-save', payload));
    state.mediaUsage = null;
    flash('Витрина обновлена.');
    root.querySelector('#goods').scrollIntoView();
  },
);

function initBatch(box, data) {
  const groups = data.groups.map((g) => [g.id, groupLabel(g)]);
  const pick = (key, label, values) =>
    `<label>${label}<select data-batch="${key}">${opts([['', 'Без изменений'], ...values], '')}</select></label>`;
  const flags = [
    ['yes', 'Да'],
    ['no', 'Нет'],
  ];
  box.innerHTML = `<h2>Работа с каталогом</h2>
  <div class="actions"><button type="button" data-job="import">Импорт</button><button type="button" data-job="edit">Массовое изменение</button><button type="button" data-job="csv">Скачать CSV</button><button type="button" data-job="xlsx">Скачать XLSX</button>${data.undo ? '<button type="button" data-job="undo">Откатить последнюю операцию</button>' : ''}</div>
  <div id="batch-work"></div><div role="status" id="batch-info"></div><div id="batch-preview"></div>`;
  const work = box.querySelector('#batch-work'),
    info = box.querySelector('#batch-info'),
    preview = box.querySelector('#batch-preview');
  let epoch = 0;
  const reset = () => {
    epoch++;
    preview.replaceChildren();
    info.textContent = '';
  };
  const action = (fn) => async () => {
    if (dirty) {
      info.textContent = 'Сохраните изменения в редакторе или закройте его.';
      return;
    }
    const current = epoch;
    try {
      await fn(current);
    } catch (e) {
      if (epoch === current) info.textContent = e.message;
    }
  };
  const show = async (spec) => {
    reset();
    const current = epoch;
    const req = { kind: 'batch', revision: data.revision, ...spec };
    info.textContent = 'Проверяем изменения…';
    try {
      const result = await api('products-preview', req);
      if (current !== epoch || !box.isConnected) return;
      const changes = result.changes;
      info.textContent = changes.length ? 'Изменится позиций: ' + changes.length : 'Изменений нет.';
      if (!changes.length) return;
      preview.innerHTML = `<div class="batch-diff">${changes.map(([sku, op, fields]) => `<div><strong>${esc(op)} · ${esc(sku)}</strong>${fields.map(([name, from, to]) => `<div>${esc(name)} · <del>${esc(from || '—')}</del> → <b>${esc(to || '—')}</b></div>`).join('')}</div>`).join('')}</div>
      <p>${spec.mode === 'undo' ? 'Откат вернёт прежний каталог. Повторить отменённую операцию автоматически нельзя.' : 'Доступен один откат до следующей правки каталога. Изменения опубликованных товаров сразу видны посетителям.'}</p>
      <div class="actions"><button type="button" class="primary" id="batch-apply">${spec.mode === 'undo' ? 'Подтвердить откат' : 'Применить изменения'}</button><button type="button" id="batch-cancel">Отмена</button></div>`;
      preview.querySelector('#batch-cancel').onclick = reset;
      const apply = preview.querySelector('#batch-apply');
      apply.onclick = action(async () => {
        apply.disabled = true;
        try {
          const next = await api('products-save', { ...req, token: result.token });
          if (!box.isConnected) return;
          displayGoods(next);
          flash(spec.mode === 'undo' ? 'Каталог восстановлен.' : 'Изменения применены.');
        } finally {
          apply.disabled = false;
        }
      });
      info.scrollIntoView({ block: 'nearest' });
    } catch (e) {
      if (epoch === current) info.textContent = e.message;
    }
  };
  work.oninput = reset;
  function importer() {
    work.innerHTML =
      '<p>CSV в UTF-8 или XLSX с одним листом. До 1 500 записей и 1,9 МБ. Первая строка содержит заголовки. Артикул определяет товар. Пустые ячейки сохраняют прежние значения. Новые модели без признака публикации скрыты.</p><label>Файл с товарами<input type="file" accept=".xlsx,.csv"></label><div id="batch-columns"></div>';
    const file = work.querySelector('input'),
      cols = work.querySelector('#batch-columns');
    file.onchange = action(async () => {
      reset();
      cols.replaceChildren();
      if (!file.files[0]) return;
      const current = epoch,
        form = new FormData();
      form.append('table', file.files[0]);
      info.textContent = 'Читаем таблицу…';
      const table = await api('products-read', form);
      if (epoch !== current) return;
      info.textContent = '';
      const fields = Object.entries(data.fields);
      cols.innerHTML = `<h3>Сопоставление столбцов · ${table.rows.length} записей</h3><div class="goods-fields">${table.headers
        .map((h, k) => {
          const name = h.trim().toLowerCase();
          const match =
            fields.find(([key, title]) => key === name || title.toLowerCase() === name)?.[0] || '';
          return `<label>${esc(h || 'Столбец ' + (k + 1))}<select>${opts([['', 'Пропустить'], ...fields], match)}</select><small>${esc((table.rows[0][k] || '').slice(0, 80))}</small></label>`;
        })
        .join('')}</div><button type="button" id="batch-check">Предпросмотр импорта</button>`;
      cols.querySelector('button').onclick = action(() =>
        show({
          mode: 'import',
          rows: table.rows,
          map: Array.from(cols.querySelectorAll('select'), (s) => s.value),
        }),
      );
    });
  }
  function editor() {
    work.innerHTML = `<div class="goods-fields"><label>Поиск по названию или артикулу<input type="search"></label><label>Отбор по категории<select id="batch-cat">${opts([['', 'Все категории'], ['none', 'Без категории'], ...groups], '')}</select></label></div>
    <div class="actions"><button type="button" id="batch-all">Выбрать найденные</button><button type="button" id="batch-none">Снять выбор</button><span id="batch-count"></span></div>
    <div class="batch-diff">${data.items.map((r, i) => `<label class="check"><input type="checkbox" data-row="${i}">${esc(r.sku)} · ${esc(r.title)} · ${esc(r.price === '' ? 'По запросу' : r.price + ' ₽')}</label>`).join('')}</div>
    <div class="goods-fields"><label>Изменить цену на %<input data-batch="percent" placeholder="Например, -10 или 5"></label>${pick('stock', 'Наличие', Object.entries(stockLabels))}${pick('group', 'Перенести в категорию', [['none', 'Без категории'], ...groups])}${pick('published', 'Опубликовать', flags)}${pick('popular', 'Популярные', flags)}${pick('new', 'Новинки', flags)}</div>
    <label class="check"><input type="checkbox" data-batch="clearOld">Убрать старую цену</label>
    <label class="check"><input type="checkbox" data-batch="variants">Изменить цены и наличие также у вариантов</label>
    <button type="button" id="batch-check">Предпросмотр изменений</button>`;
    const rows = [...work.querySelectorAll('[data-row]')],
      search = work.querySelector('[type=search]'),
      cat = work.querySelector('#batch-cat');
    const chosen = () => rows.filter((r) => r.checked).map((r) => data.items[r.dataset.row].id);
    const count = () => (work.querySelector('#batch-count').textContent = 'Выбрано: ' + chosen().length);
    const filter = () => {
      rows.forEach((el) => {
        const item = data.items[el.dataset.row];
        const visible =
          (!cat.value || cat.value === (item.group || 'none')) &&
          (item.title + ' ' + item.sku).toLowerCase().includes(search.value.trim().toLowerCase());
        el.parentElement.hidden = !visible;
        if (!visible) el.checked = false;
      });
      count();
    };
    search.oninput = cat.onchange = filter;
    rows.forEach((el) => (el.onchange = count));
    for (const id of ['all', 'none'])
      work.querySelector('#batch-' + id).onclick = () => {
        reset();
        rows.forEach((r) => (r.checked = id === 'all' && !r.parentElement.hidden));
        count();
      };
    count();
    work.querySelector('#batch-check').onclick = action(() => {
      const fields = {};
      for (const el of work.querySelectorAll('[data-batch]')) {
        const key = el.dataset.batch;
        if (el.type === 'checkbox') fields[key] = el.checked;
        else if (el.value)
          fields[key] = ['published', 'new', 'popular'].includes(key)
            ? el.value === 'yes'
            : el.value === 'none'
              ? ''
              : el.value.trim();
      }
      return show({ mode: 'edit', ids: chosen(), fields });
    });
  }
  box.querySelectorAll('[data-job]').forEach(
    (btn) =>
      (btn.onclick = action(async () => {
        const job = btn.dataset.job;
        if (['xlsx', 'csv'].includes(job)) {
          const r = await api('products-export', { format: job }, true);
          downloadBlob(await r.blob(), 'products.' + job);
          return;
        }
        reset();
        work.replaceChildren();
        if (job === 'import') importer();
        if (job === 'edit') editor();
        if (job === 'undo') await show({ mode: 'undo' });
      })),
  );
}
