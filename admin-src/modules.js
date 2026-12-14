function moduleEnabled(key) {
  return (
    !state?.siteConfig ||
    ![
      'products',
      'catalog',
      'prices',
      'analytics',
      'requests',
      'gallery',
      'team',
      'reviews',
      'kits',
    ].includes(key) ||
    state.siteConfig.modules.includes(key)
  );
}
function availableBlockTypes() {
  const sections = {
    price: 'prices',
    team: 'team',
    reviews: 'reviews',
    gallery: 'gallery',
    form: 'requests',
  };
  return Object.entries(types)
    .filter(([type]) => moduleEnabled(sections[type]) && (!type.startsWith('x-') || get(state.extensions||[],type)?.enabled))
    .map(([k, t]) => [k, k === 'team' && state.siteConfig ? 'Команда' : t]);
}
function moduleCenter() {
  return (
    pageHeader('Модули сайта', 'Выберите набор инструментов. Страницы, адреса и записи сохранятся.') +
    '<div id="module-center">Загрузка…</div>'
  );
}
async function loadModuleCenter() {
  const target = root.querySelector('#module-center');
  if (!target) return;
  try {
    const { profiles, labels, current, revision, liveProducts, collect, forms } = await api('modules-list');
    if (!target.isConnected) return;
    const hints = {
      products: liveProducts
        ? 'Витрина уже настроена. Модуль управляет её видимостью.'
        : 'Товары, варианты и таблицы. Публикация включается отдельно в «Товарах».',
      prices: 'Общий прайс и блоки цен на страницах.',
      catalog: 'Справочники и связанные с ними записи в блоках.',
      requests: forms
        ? 'Приём заявок включён. Отключение остановит приём.'
        : 'Заявки и история контактов. Формы включаются отдельно в настройках.',
      analytics: collect
        ? 'Сбор статистики включён. Отключение остановит сбор.'
        : 'Отчёты и источники переходов. Сбор включается отдельно.',
      reviews: 'Отзывы в редакторе и на сайте.',
      gallery: 'Галереи фотографий для проектов и работ.',
      team: 'Блоки с сотрудниками и специалистами.',
      kits: 'Готовые разделы для ремонта бытовой техники.',
    };
    target.innerHTML = `<section class="panel"><div class="goods-fields"><label>Профиль сайта<select id="module-profile">${opts(
      Object.entries(profiles).map(([k, [name]]) => [k, name]),
      current.profile,
    )}</select></label>
  <div><button id="module-defaults" type="button">Вернуть набор профиля</button></div></div>
  <p>При выборе профиля изменится список ниже. Можно настроить каждый модуль отдельно.</p>
  <label class="check"><input type="checkbox" id="module-drafts">Добавить недостающие черновики профиля</label>
  <p class="muted">Занятые адреса будут пропущены. Индивидуальный профиль не добавляет черновиков.</p></section>
  <section class="panel"><h2>Доступные модули <span class="pill" id="module-total"></span></h2>
  <div class="module-grid">${Object.entries(labels)
    .map(
      ([key, title]) =>
        `<label class="module-option"><input type="checkbox" value="${esc(key)}" ${current.modules.includes(key) ? 'checked' : ''}><span><strong>${esc(title)}</strong><small>${esc(hints[key])}</small></span></label>`,
    )
    .join('')}</div>
  <p>Отключённые блоки исчезнут с сайта, но останутся в редакторе. После возврата модуля формы и сбор статистики потребуется включить заново.</p>
  <div id="module-impact" role="status"></div>
  <div class="actions"><button type="button" class="primary" id="module-save">Сохранить настройки</button><button type="button" id="module-reset">Отменить изменения</button></div></section>`;
    const select = target.querySelector('#module-profile'),
      flags = [...target.querySelectorAll('.module-option input')],
      drafts = target.querySelector('#module-drafts');
    const chosen = () => flags.filter((input) => input.checked).map((input) => input.value);
    const draw = () => {
      drafts.disabled = select.value === 'custom';
      if (drafts.disabled) drafts.checked = false;
      const keys = chosen();
      target.querySelector('#module-total').textContent = keys.length + ' из ' + flags.length;
      const delta = current.modules.filter((key) => !keys.includes(key)).map((key) => labels[key]);
      target.querySelector('#module-impact').textContent = delta.length
        ? 'Будут отключены · ' + delta.join(', ')
        : '';
    };
    const changed = () => {
      dirty = true;
      root.querySelector('#dirty-indicator').hidden = false;
      draw();
    };
    const defaults = () => {
      for (const input of flags) input.checked = profiles[select.value][1].includes(input.value);
      changed();
    };
    select.onchange = defaults;
    target.querySelector('#module-defaults').onclick = defaults;
    target.querySelector('#module-reset').onclick = () => {
      dirty = false;
      render();
    };
    drafts.onchange = changed;
    flags.forEach((input) => (input.onchange = changed));
    draw();
    const save = target.querySelector('#module-save');
    save.onclick = async () => {
      if (busy) return;
      busy = true;
      save.disabled = true;
      try {
        const result = await api('modules-save', {
          profile: select.value,
          modules: chosen(),
          revision,
          drafts: drafts.checked,
        });
        state = result.state;
        dirty = false;
        goods = null;
        render();
        flash('Настройки обновлены. Добавлено черновиков · ' + result.added);
      } catch (e) {
        flash('', e.message);
      } finally {
        save.disabled = false;
        busy = false;
      }
    };
  } catch (e) {
    if (target.isConnected) target.textContent = e.message;
  }
}
