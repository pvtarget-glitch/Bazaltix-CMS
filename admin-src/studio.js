const studioPalettes = [
  ['Океан', '#205bc4', 'blue', '#eaf1ff'],
  ['Хвоя', '#12685b', 'green', '#e7f2eb'],
  ['Терракота', '#b74516', 'orange', '#ffefdb'],
  ['Слива', '#743b93', 'blue', '#eaf1ff'],
  ['Графит', '#293746', 'green', '#e7f2eb'],
  ['Янтарь', '#ffbd3d', 'orange', '#ffefdb'],
];
const studioOptions = {
  fontPair: [
    'Шрифты заголовков и текста',
    {
      classic: 'Как в теме',
      editorial: 'Georgia + системный',
      modern: 'Arial + системный',
      book: 'Системный + Georgia',
    },
  ],
  cardLook: [
    'Карточки',
    { classic: 'Как в теме', lift: 'Мягкая тень', line: 'Цветной контур', plain: 'Без рамки' },
  ],
  photoLook: [
    'Фотографии',
    { classic: 'Как в теме', round: 'Скруглённые', straight: 'Прямые углы', frame: 'Белая рамка' },
  ],
  autoInk: ['Контраст текста на цветном фоне', { off: 'Как в теме', on: 'Автоматический' }],
};
function studioControls(x) {
  return Object.entries(studioOptions)
    .map(([k, [title, values]]) => select(title, k, x[k] || Object.keys(values)[0], Object.entries(values)))
    .join('');
}
function choosePair(x) {
  if (x.fontPair !== 'classic') x.font = x.fontPair === 'book' ? 'serif' : 'system';
}
function studioSlot(x, k, title, defaults) {
  const labels = {
    brand: 'Название',
    menu: 'Меню',
    phone: 'Телефон',
    identity: 'О сайте',
    legal: 'Правовая информация',
  };
  const slots = (x[k] || defaults).split(',');
  return (
    '<h3>' +
    title +
    '</h3><div class="studio-slots">' +
    slots
      .map(
        (v, i) =>
          '<div draggable="true" data-row="' +
          k +
          '" data-pos="' +
          i +
          '"><b>' +
          esc(labels[v]) +
          '</b><div><button type="button" aria-label="' +
          labels[v] +
          ' раньше" data-slot="' +
          k +
          '" data-i="' +
          i +
          '" data-d="-1" ' +
          (i ? '' : 'disabled') +
          '>←</button><button type="button" aria-label="' +
          labels[v] +
          ' позже" data-slot="' +
          k +
          '" data-i="' +
          i +
          '" data-d="1" ' +
          (i === slots.length - 1 ? 'disabled' : '') +
          '>→</button></div></div>',
      )
      .join('') +
    '</div>'
  );
}
function studioWizard(part = '') {
  const inPage = view === 'editor' && isOwner();
  const settingsRev = state.rev;
  const original = inPage ? state.settings : settingsEdit;
  const x = clone(original);
  const sample = state.pages.find((r) => r.draft.slug === '' && !r.draft.category);
  const page = inPage
    ? {
        ...clone(editor),
        title: editor.title || 'Новая страница',
        slug: editor.slug || (editor.category ? 'preview' : ''),
      }
    : sample
      ? clone(sample.draft)
      : { title: 'Пример', slug: 'preview', category: '', blocks: [] };
  if (!inPage && !page.blocks.length)
    page.blocks = [defaults('hero'), { ...defaults('columns'), title: 'Наши направления' }];
  const d = builderDialog(
    'Мастер оформления',
    '<div class="studio-body"><div><div class="look-tabs"></div><div class="studio-form"></div><div class="actions"><button type="button" data-prev>Назад</button><button type="button" data-next class="primary">Далее</button></div></div><div class="studio-canvas"><div class="actions"><button type="button" data-device="desktop">ПК</button><button type="button" data-device="tablet">Планшет</button><button type="button" data-device="mobile">Телефон</button><button type="button" data-jump="header">Шапка</button><button type="button" data-jump="footer">Подвал</button><small role="status"></small><button type="button" data-reset-look>Вернуть исходный вид</button></div><div class="look-viewport"><iframe title="Пример оформления" sandbox="allow-same-origin"></iframe></div></div></div>',
  );
  d.classList.add('studio');
  const panel = d.querySelector('.studio-form'),
    frame = d.querySelector('iframe'),
    status = d.querySelector('[role=status]');
  const device = studioFrame(d, frame);
  device('desktop');
  let step = 0,
    timer,
    seq = 0;
  function preview(changed = '') {
    clearTimeout(timer);
    const id = ++seq;
    if (inPage) frame.inert = true;
    status.textContent = 'Обновляем…';
    timer = setTimeout(async () => {
      try {
        const r = await api(
          'preview',
          { page, id: (inPage ? record : sample)?.id || '', appearance: x },
          true,
        );
        const html = await r.text();
        if (!d.open || id !== seq) return;
        const y = frame.contentWindow?.scrollY || 0;
        frame.onload = () => {
          const doc = frame.contentDocument;
          if (!doc || id !== seq) return;
          doc.querySelector('.demo')?.remove();
          frame.inert = false;
          enableLookMenu(doc);
          if (inPage) bindSiteText(doc, x, panel, status);
          doc.addEventListener('click', (ev) => {
            if (ev.target.closest('a')) ev.preventDefault();
          });
          const scroll = changed.startsWith('footer')
            ? doc.documentElement.scrollHeight
            : changed.startsWith('header') || ['name', 'palette', 'fontPair'].includes(changed)
              ? 0
              : y;
          frame.contentWindow.scrollTo({ top: scroll, left: 0, behavior: 'instant' });
          status.textContent = inPage ? 'Текст в рамке можно править' : 'Только просмотр';
        };
        frame.srcdoc = html;
      } catch (err) {
        if (id === seq) status.textContent = err.message;
      }
    }, 180);
  }
  const layout = [
    ['default', 'Обычная'],
    ['center', 'По центру'],
    ['compact', 'Компактная'],
  ];
  const show = [
    ['show', 'Показывать'],
    ['hide', 'Скрыть'],
  ];
  function paint() {
    const titles = ['Название сайта', 'Цвет и детали', 'Шапка и подвал', 'Проверьте результат'];
    d.querySelector('.look-tabs').innerHTML = ['Сайт', 'Стиль', 'Макет', 'Итог']
      .map(
        (t, i) =>
          '<button type="button" data-stage="' +
          i +
          '" aria-pressed="' +
          (step === i) +
          '">' +
          t +
          '</button>',
      )
      .join('');
    const parts = [
      '<p>Укажите название и коротко опишите, чем вы занимаетесь.</p>' +
        field('Название', 'name', x.name, 'text', 'maxlength="90"') +
        field('Подпись', 'headerNote', x.headerNote || '') +
        field('Текст внизу страницы', 'footerNote', x.footerNote || '', 'textarea'),
      lookCards(x) +
        '<p>Выберите палитру или задайте свой акцент. Палитры включают автоконтраст.</p><div class="studio-colors">' +
        studioPalettes
          .map(
            ([title, color, , soft], i) =>
              '<button type="button" data-palette="' +
              i +
              '" aria-pressed="' +
              (x.accent.toLowerCase() === color) +
              '"><span style="background:linear-gradient(100deg,' +
              color +
              ' 62%,' +
              soft +
              ' 62%)"></span>' +
              title +
              '</button>',
          )
          .join('') +
        '</div>' +
        field('Свой акцент', 'accent', x.accent, 'color') +
        studioControls(x) +
        lookFields(x, 'cornerStyle', 'surfaceDepth') +
        select('Кнопки', 'buttonShape', x.buttonShape, [
          ['inherit', 'Как в теме'],
          ['pill', 'Овальные'],
          ['square', 'Прямоугольные'],
        ]),
      '<p>Перетащите элемент или используйте стрелки. Состав ссылок меняется в разделе «Меню».</p>' +
        studioSlot(x, 'headerOrder', 'Шапка', 'brand,menu,phone') +
        lookFields(x, 'headerTone', 'headerNav') +
        select('Компоновка шапки', 'headerLayout', x.headerLayout, layout) +
        select('Подпись', 'headerSubtitle', x.headerSubtitle, show) +
        select('Телефон', 'headerPhone', x.headerPhone, show) +
        studioSlot(x, 'footerOrder', 'Подвал', 'identity,legal') +
        select('Компоновка подвала', 'footerLayout', x.footerLayout, layout) +
        lookFields(x, 'footerTone') +
        select('График', 'footerHours', x.footerHours, show) +
        '<h3 id="tablet-looks">Планшет</h3><p class="muted">От 641 до 1024 пикселей. Выбранные параметры имеют приоритет над общими.</p>' +
        lookFields(x, 'tabletSpacing', 'tabletColumns') +
        '<h3 id="mobile-looks">Телефон</h3><p class="muted">Эти настройки действуют до 850 пикселей. Отступы отдельной секции имеют приоритет.</p>' +
        lookFields(x, 'mobileMenu', 'mobileBrand', 'mobileSpacing', 'mobileFooter'),
      '<p>Посмотрите страницу в обоих размерах. Проверьте текст кнопок и фотографии.</p><p>«Применить» перенесёт изменения в настройки. Чтобы их увидели посетители, нажмите «Сохранить» в разделе дизайна.</p>',
    ];
    if (inPage) {
      parts[2] = parts[2]
        .replace(
          '<h3>Шапка</h3>',
          '<h3>Шапка</h3>' +
            field('Название', 'name', x.name) +
            field('Подпись', 'headerNote', x.headerNote || ''),
        )
        .replace(
          '<h3>Подвал</h3>',
          '<h3>Подвал</h3>' + field('Текст внизу страницы', 'footerNote', x.footerNote || '', 'textarea'),
        );
      parts[3] =
        '<p>Оформление изменится на всём сайте. Содержимое открытой страницы останется в редакторе.</p>';
    }
    panel.scrollTop = 0;
    panel.innerHTML = '<small>Шаг ' + (step + 1) + ' из 4</small><h3>' + titles[step] + '</h3>' + parts[step];
    d.querySelector('[data-prev]').disabled = !step;
    d.querySelector('[data-next]').hidden = inPage && step === 3;
    d.querySelector('[data-next]').textContent = step === 3 ? 'Применить' : 'Далее';
  }
  panel.oninput = (e) => {
    const k = e.target.dataset.field;
    if (!k) return;
    if (k === 'storedLook') {
      const saved = get(state.designThemes, e.target.value);
      if (saved) {
        Object.assign(x, clone(saved.design));
        paint();
        preview('palette');
      }
      return;
    }
    x[k] = e.target.value;
    if (k.startsWith('mobile')) device('mobile');
    if (k.startsWith('tablet')) device('tablet');
    panel
      .querySelectorAll('[data-look]')
      .forEach((btn) =>
        btn.setAttribute(
          'aria-pressed',
          String(Object.entries(lookPresets[btn.dataset.look][2]).every(([key, v]) => x[key] === v)),
        ),
      );
    if (k === 'fontPair') choosePair(x);
    if (k === 'accent')
      panel
        .querySelectorAll('[data-palette]')
        .forEach((el) =>
          el.setAttribute('aria-pressed', String(studioPalettes[el.dataset.palette][1] === x.accent)),
        );
    preview(k === 'mobileFooter' ? 'footer' : k.startsWith('mobile') ? 'header' : k);
  };
  panel.onclick = (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    if (btn.dataset.slot) {
      const k = btn.dataset.slot,
        i = Number(btn.dataset.i),
        j = i + Number(btn.dataset.d),
        arr = x[k].split(',');
      [arr[i], arr[j]] = [arr[j], arr[i]];
      x[k] = arr.join(',');
    } else if (btn.dataset.look !== undefined) {
      Object.assign(x, lookPresets[btn.dataset.look][2], {
        autoInk: 'on',
        mobileMenu: 'classic',
        mobileFooter: 'classic',
      });
      choosePair(x);
    } else if (btn.dataset.palette !== undefined) {
      const [, accent, theme] = studioPalettes[btn.dataset.palette];
      Object.assign(x, { accent, theme, autoInk: 'on' });
    } else return;
    const pos = panel.scrollTop;
    paint();
    panel.scrollTop = pos;
    preview(btn.dataset.slot || 'palette');
  };
  d.querySelector('[data-prev]').onclick = () => {
    d.scrollTop = 0;
    step--;
    paint();
  };
  d.querySelector('[data-next]').onclick = () => {
    if (!step && !x.name.trim()) {
      const n = panel.querySelector('input');
      n.setCustomValidity('Введите название сайта');
      n.reportValidity();
      n.oninput = () => n.setCustomValidity('');
      return;
    }
    if (step < 3) {
      step++;
      paint();
      d.scrollTop = 0;
      return;
    }
    if (inPage) return saveDesign();
    d.close();
    settingsEdit = x;
    dirty = true;
    render();
    flash('Оформление выбрано. Для обновления сайта нажмите «Сохранить».');
  };
  d.querySelectorAll('[data-device]').forEach(
    (el) =>
      (el.onclick = () => {
        device(el.dataset.device);
        if (el.dataset.device === 'tablet' && step === 2)
          panel.querySelector('#tablet-looks')?.scrollIntoView({ block: 'nearest' });
        if (el.dataset.device === 'mobile' && step === 2)
          panel.querySelector('#mobile-looks')?.scrollIntoView({ block: 'nearest' });
      }),
  );
  d.querySelectorAll('[data-jump]').forEach(
    (btn) =>
      (btn.onclick = () => {
        if (!x.name.trim()) {
          step = 0;
          paint();
          panel.querySelector('input').focus();
          return;
        }
        step = 2;
        paint();
        const part = btn.dataset.jump;
        const slot = panel.querySelector('[data-row="' + part + 'Order"]').parentElement;
        panel.scrollTop +=
          slot.previousElementSibling.getBoundingClientRect().top - panel.getBoundingClientRect().top;
        preview(part);
      }),
  );
  const reset = d.querySelector('[data-reset-look]');
  reset.onclick = () => {
    for (const k of [
      ...Object.keys(lookOptions),
      ...Object.keys(studioOptions),
      'theme',
      'font',
      'accent',
      'buttonShape',
      'radius',
      'siteWidth',
      'bodySize',
      'density',
      'headerLayout',
      'footerLayout',
      'headerOrder',
      'footerOrder',
      'headerSubtitle',
      'headerPhone',
      'footerHours',
    ]) {
      if (k in original) x[k] = original[k];
      else delete x[k];
    }
    paint();
    preview('palette');
  };
  d.querySelector('.look-tabs').onclick = (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    if (!x.name.trim()) {
      step = 0;
      paint();
      panel.querySelector('input').focus();
      return;
    }
    step = Number(btn.dataset.stage);
    paint();
    d.scrollTop = 0;
  };
  let drag = null;
  panel.ondragstart = (e) => {
    const tile = e.target.closest('[data-row]');
    if (!tile) return;
    drag = tile.dataset;
    e.dataTransfer.setData('text/plain', tile.dataset.pos);
  };
  panel.ondragend = () => (drag = null);
  panel.ondragover = (e) => {
    if (drag && e.target.closest('[data-row]')?.dataset.row === drag.row) e.preventDefault();
  };
  panel.ondrop = (e) => {
    const tile = e.target.closest('[data-row]');
    if (!tile || !drag || tile.dataset.row !== drag.row) return;
    e.preventDefault();
    const k = drag.row,
      arr = x[k].split(','),
      pos = panel.scrollTop;
    arr.splice(Number(tile.dataset.pos), 0, arr.splice(Number(drag.pos), 1)[0]);
    x[k] = arr.join(',');
    drag = null;
    paint();
    panel.scrollTop = pos;
    preview(k);
  };
  d.addEventListener('close', () => clearTimeout(timer));
  async function saveDesign() {
    if (!x.name.trim()) {
      step = 0;
      paint();
      panel.querySelector('input').focus();
      return;
    }
    if (busy || !confirm('Применить оформление ко всему сайту? Черновик страницы останется без публикации.'))
      return;
    busy = true;
    const body = d.querySelector('.studio-body');
    body.inert = true;
    d.querySelector('.dismiss').disabled = true;
    d.oncancel = (e) => e.preventDefault();
    try {
      await mutate('settings', '', x, settingsRev);
      settingsEdit = null;
      d.close();
      refreshPreview();
      flash('Оформление сайта сохранено. Страница не опубликована.');
    } catch (err) {
      clearTimeout(timer);
      seq++;
      d.querySelector('[data-site-result]').textContent = err.message;
    } finally {
      busy = false;
      body.inert = false;
      d.querySelector('.dismiss').disabled = false;
      d.oncancel = null;
    }
  }
  if (inPage) {
    d.querySelector('header h2').textContent = 'Оформление всего сайта';
    const row = d.querySelector('[data-next]').parentElement;
    row.insertAdjacentHTML(
      'beforeend',
      '<button type="button" class="primary" data-save-site>Сохранить для всего сайта</button><small role="alert" data-site-result></small>',
    );
    d.querySelector('[data-save-site]').onclick = saveDesign;
    step = 1;
  }
  paint();
  if (inPage && ['header', 'footer'].includes(part)) d.querySelector('[data-jump="' + part + '"]').click();
  else preview();
}
let easyEditing = false;
try {
  easyEditing = localStorage.getItem('service-editor-mode') === 'easy';
} catch {}
function modeSwitch() {
  return (
    '<div class="actions mode-choice"><small>Редактор</small>' +
    ['Простой', 'Расширенный']
      .map(
        (name, i) =>
          '<button type="button" data-mode="' +
          i +
          '" aria-pressed="' +
          (easyEditing === (i === 0)) +
          '" class="' +
          (easyEditing === (i === 0) ? 'selected' : '') +
          '">' +
          name +
          '</button>',
      )
      .join('') +
    '</div>'
  );
}
function pageWizard() {
  const d = builderDialog(
    'Новая страница',
    '<form class="page-steps"><h3>1 · Выберите задачу</h3><select aria-label="Задача"><option>Услуги</option><option>Витрина направлений</option><option>О компании</option><option>Контакты</option></select><h3>2 · Назовите страницу</h3><label>Заголовок<input required maxlength="120"></label><label>Адрес после /<input required maxlength="90" pattern="[a-z0-9]+(?:-[a-z0-9]+)*" title="Латинские буквы в нижнем регистре, цифры и дефис"></label><h3>3 · Выберите секции</h3><div class="plan"></div><p>В редакторе замените примеры своими текстами и сохраните первый черновик. Публикация выполняется отдельно.</p><button class="primary">Открыть в редакторе</button></form>',
  );
  const form = d.querySelector('form'),
    sel = form.querySelector('select'),
    [title, slug] = form.querySelectorAll('input');
  const plans = [
    ['services', ['hero', 'cards', 'steps', 'price', 'faq', 'call']],
    ['collection', ['hero', 'columns', 'cards', 'contacts']],
    ['about', ['text', 'columns', 'steps', 'contacts']],
    ['contacts', ['contacts', 'form']],
  ];
  const samples = sectionSamples();
  let lastTitle = '',
    lastSlug = '';
  function populate() {
    slug.setCustomValidity('');
    const [base, kinds] = plans[sel.selectedIndex];
    let suffix = 1;
    const previousSlug = slug.value;
    if (!title.value || title.value === lastTitle) title.value = sel.selectedOptions[0].textContent;
    lastTitle = sel.selectedOptions[0].textContent;
    slug.value = base;
    while (state.pages.some((p) => [p.draft, p.published].some((v) => v?.slug === slug.value)))
      slug.value = base + '-' + ++suffix;
    const suggestion = slug.value;
    if (previousSlug && previousSlug !== lastSlug) slug.value = previousSlug;
    lastSlug = suggestion;
    form.querySelector('.plan').innerHTML = kinds
      .map((k) => samples.find((s) => s[0] === k))
      .filter(Boolean)
      .map(
        ([k, n]) =>
          '<label class="check"><input type="checkbox" checked value="' + k + '">' + esc(n) + '</label>',
      )
      .join('');
  }
  sel.onchange = populate;
  populate();
  form.onsubmit = (e) => {
    e.preventDefault();
    const chosen = Array.from(form.querySelectorAll(':checked'))
      .filter((el) => el.type === 'checkbox')
      .map((el) => samples.find((s) => s[0] === el.value));
    if (!title.value.trim() || !chosen.length) {
      form.querySelector('.plan').setAttribute('role', 'alert');
      if (!form.querySelector('small'))
        form
          .querySelector('.plan')
          .insertAdjacentHTML('beforeend', '<small>Нужны заголовок и хотя бы одна секция.</small>');
      return;
    }
    if (
      state.pages.some((p) =>
        [p.draft, p.published].some((v) => v && v.category === filter && v.slug === slug.value),
      )
    ) {
      slug.setCustomValidity('Адрес уже занят');
      slug.reportValidity();
      slug.oninput = () => slug.setCustomValidity('');
      return;
    }
    d.close();
    openEditor();
    if (view !== 'editor') return;
    editor.title = title.value.trim();
    editor.slug = slug.value;
    editor.blocks = chosen.map(([type, , name, text, extra]) => ({
      ...defaults(type),
      title: name,
      text,
      ...extra,
    }));
    editor.blocks[0].title = editor.title;
    easyEditing = true;
    dirty = true;
    beginEditing();
    touch();
    render();
  };
}
root.addEventListener('input', (e) => {
  if (view === 'settings' && e.target.dataset.field === 'fontPair') {
    choosePair(settingsEdit);
    root.querySelector('[data-field=font]').value = settingsEdit.font;
  }
});
root.addEventListener('click', (e) => {
  const b = e.target.closest('[data-studio],[data-mode],[data-page-wizard]');
  if (!b || busy) return;
  if (view === 'settings' && b.hasAttribute('data-studio')) return studioWizard();
  if (view === 'pages' && can('drafts') && b.hasAttribute('data-page-wizard')) return pageWizard();
  if (view === 'editor' && b.hasAttribute('data-mode')) {
    easyEditing = b.dataset.mode === '0';
    try {
      localStorage.setItem('service-editor-mode', easyEditing ? 'easy' : 'advanced');
    } catch {}
    render();
  }
});
