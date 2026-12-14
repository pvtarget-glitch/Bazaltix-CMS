const sampleItems = (rows) => rows.map(([title, text]) => ({ title, text, image: '', alt: '', link: '' }));
function columnSamples() {
  return sampleItems([
    ['Готовые решения', 'Посмотрите примеры и выберите подходящий вариант.'],
    ['Индивидуальный проект', 'Расскажите о задаче, чтобы мы предложили решение.'],
  ]);
}
function sectionSamples() {
  const choices = [
    [
      'hero',
      'Первый экран',
      'От идеи до готового проекта',
      'Поможем выбрать материалы и спланировать работу.',
      { bg: 'soft', layout: 'center', buttonLabel: 'Обсудить проект' },
    ],
    ['columns', 'Два направления', 'Выберите формат', '', { variant: 'flat', tileGap: '24', phoneCols: '1' }],
    [
      'cards',
      'Три услуги',
      'Что мы делаем',
      '',
      {
        variant: 'soft',
        items: sampleItems([
          ['Консультация', 'Обсуждаем ваши пожелания.'],
          ['Подбор', 'Сравниваем варианты.'],
          ['Оформление', 'Готовим итоговое предложение.'],
        ]),
      },
    ],
    [
      'steps',
      'Этапы работы',
      'Как начать',
      '',
      {
        items: sampleItems([
          ['Свяжитесь с нами', 'Опишите свою задачу.'],
          ['Выберите вариант', 'Обсудим детали вместе.'],
          ['Согласуйте план', 'Уточним сроки и стоимость.'],
        ]),
      },
    ],
    [
      'price',
      'Цены',
      'Стоимость работ',
      '',
      {
        items: sampleItems([
          ['Консультация', 'По запросу'],
          ['Подготовка проекта', 'По смете'],
        ]),
      },
    ],
    [
      'faq',
      'Частые вопросы',
      'Вопросы и ответы',
      '',
      {
        items: sampleItems([
          ['Как получить расчёт?', 'Опишите задачу и укажите размеры.'],
          ['От чего зависят сроки?', 'От объёма работ и выбранных материалов.'],
        ]),
      },
    ],
    [
      'text',
      'О компании',
      'О нас',
      'Мы помогаем подобрать решение с учётом ваших задач и бюджета.',
      { width: 'narrow' },
    ],
    [
      'call',
      'Звонок',
      'Остались вопросы?',
      'Обсудите детали со специалистом.',
      { bg: 'soft', layout: 'center', buttonLabel: 'Позвонить' },
    ],
    ['contacts', 'Контакты', 'Как нас найти', 'Свяжитесь с нами перед визитом.', {}],
    [
      'form',
      'Обратная связь',
      'Заказать звонок',
      'Оставьте номер для связи.',
      { formName: true, buttonLabel: 'Перезвоните мне' },
    ],
  ];
  const enabled = new Set(availableBlockTypes().map(([type]) => type));
  return choices.filter(([type]) => enabled.has(type));
}
function builderDialog(title, html) {
  const d = document.createElement('dialog');
  d.className = 'builder-dialog';
  d.setAttribute('aria-label', title);
  d.innerHTML =
    '<header><h2>' +
    esc(title) +
    '</h2><button type="button" class="dismiss">Закрыть</button></header>' +
    html;
  d.querySelector('.dismiss').onclick = () => d.close();
  d.onclose = () => d.remove();
  document.body.append(d);
  d.showModal();
  return d;
}
function openSections(after) {
  if (busy || !canAddBlock()) return;
  const choices = sectionSamples();
  const d = builderDialog(
    'Готовые секции',
    '<p>Выберите пример. Все тексты, фото и оформление можно менять.</p><div class="section-choices">' +
      choices
        .map(
          ([type, name, title], i) =>
            '<button type="button" data-choice="' +
            i +
            '" data-kind="' +
            type +
            '"><span aria-hidden="true" class="sample-' +
            type +
            '"><i></i><i></i><i></i></span><strong>' +
            esc(name) +
            '</strong><small>' +
            esc(title) +
            '</small></button>',
        )
        .join('') +
      '</div>',
  );
  d.querySelectorAll('[data-choice]').forEach(
    (el) =>
      (el.onclick = () => {
        const [type, , title, text, opts] = choices[Number(el.dataset.choice)];
        d.close();
        active = Math.min(editor.blocks.length, after + 1);
        editor.blocks.splice(active, 0, { ...defaults(type), title, text, ...opts });
        touch();
        render();
        revealSection();
      }),
  );
}
let revealId = '';
function revealSection() {
  revealId = editor.blocks[active]?.id || '';
  root.querySelector('.properties')?.scrollIntoView({ block: 'nearest' });
}
function itemMoves(i, count) {
  return (
    '<button type="button" data-item-grip title="Перетащите элемент" aria-label="Переместить элемент">⠿</button><button type="button" data-build="up" aria-label="Выше" ' +
    (!i ? 'disabled' : '') +
    '>↑</button><button type="button" data-build="down" aria-label="Ниже" ' +
    (i === count - 1 ? 'disabled' : '') +
    '>↓</button>'
  );
}
function builderSettings(b) {
  const grid = (listTypes.has(b.type) || b.type.startsWith('x-')) && !['price', 'faq'].includes(b.type);
  const choose = (title, key, list) => select(title, key, b[key] || '', [['', 'Авто'], ...list]);
  const scalar = (title, key, values, unit) => {
    const current = Number(b[key]);
    if (b[key] && !values.includes(current)) values.push(current);
    return choose(
      title,
      key,
      values.sort((a, b) => a - b).map((n) => [n, n + unit]),
    );
  };
  const px = (title, key, values) =>
    choose(
      title,
      key,
      values.map((x) => [x, x + ' пикс.']),
    );
  return (
    '<details class="builder-more"><summary>Размеры и фон</summary>' +
    scalar('Ширина секции', 'sectionWidth', [50, 60, 70, 80, 90, 100], '%') +
    px('Ширина содержимого до', 'maxBody', [480, 640, 800, 960, 1200]) +
    scalar('Минимальная высота', 'minHeight', [160, 240, 360, 480, 640], ' пикс.') +
    (grid ? px('Между карточками', 'tileGap', [0, 8, 16, 24, 32, 48]) : '') +
    field('Свой цвет фона', 'fill', b.fill || '#ffffff', 'color') +
    '<button type="button" data-build="clear">Вернуть фон темы</button></details><details class="builder-more"><summary>На телефоне</summary><small>Для экранов до 640 пикселей</small>' +
    (grid
      ? choose('Карточек в ряд', 'phoneCols', [
          [1, 'Одна'],
          [2, 'Две'],
        ])
      : '') +
    px('Отступы внутри', 'phonePad', [8, 16, 24, 32, 48]) +
    scalar('Ширина секции', 'phoneWidth', [80, 85, 90, 95, 100], '%') +
    scalar('Минимальная высота', 'phoneHeight', [0, 120, 200, 320], ' пикс.') +
    px('Размер заголовка', 'phoneTitle', [20, 24, 28, 32]) +
    choose('Выравнивание', 'phoneAlign', [
      ['left', 'Слева'],
      ['center', 'По центру'],
      ['right', 'Справа'],
    ]) +
    '</details>'
  );
}
function blockFields(b, shared = false) {
  const html = rawBlockFields(b, shared);
  if (shared || b.globalId || ['space', 'divider'].includes(b.type)) return html;
  const t = document.createElement('div');
  t.innerHTML = html;
  const take = (selector) =>
    Array.from(t.querySelectorAll(selector), (node) => {
      node.remove();
      return node.outerHTML;
    }).join('');
  const primary = take(':scope > label:has([data-field=title]),:scope > label:has([data-field=text])');
  const group = (title, body) =>
    body ? '<details class="builder-more"><summary>' + title + '</summary>' + body + '</details>' : '';
  const actions = take('.block-actions,[data-action=make-global]');
  const photo = take(
    ':scope > label:has([data-field=image]),:scope > label:has([data-field=alt]),label:has(#block-file),[data-action=block-upload],label:has([data-field=heroArt])',
  );
  const style = take('.two,label:has([data-field=layout]),label:has([data-field=variant])');
  const typo = take('.type-controls');
  return (
    primary +
    group('Оформление', sectionLookButtons()+style) +
    typo +
    (b.type === 'form' ? '' : builderSettings(b)) +
    group('Фото и иллюстрации', photo) +
    t.innerHTML +
    group('Действия с блоком', actions)
  );
}
function showPoints() {
  const session = editing;
  const points = session.checkpoints;
  const d = builderDialog(
    'Снимки страницы',
    '<p>Снимки доступны до выхода из редактора или перезагрузки. Хранятся последние 8. Возврат можно отменить.</p><form><label>Название<input maxlength="60" placeholder="Например, до смены оформления"></label><button class="primary">Создать снимок</button></form><div data-points></div>',
  );
  const input = d.querySelector('input');
  const list = d.querySelector('[data-points]');
  function renderPoints() {
    list.innerHTML = points
      .map(
        ({ name }, i) =>
          '<p><button type="button" data-point="' + i + '">Вернуть · ' + esc(name) + '</button></p>',
      )
      .join('');
  }
  renderPoints();
  d.querySelector('form').onsubmit = (e) => {
    e.preventDefault();
    if (session !== editing) return;
    points.unshift({
      name: input.value.trim() || new Date().toLocaleTimeString(),
      data: JSON.stringify(editor),
      index: active,
    });
    points.splice(8);
    input.value = '';
    renderPoints();
    input.focus();
  };
  list.onclick = (e) => {
    const button = e.target.closest('[data-point]');
    if (!button || session !== editing) return;
    const point = points[Number(button.dataset.point)];
    editor = JSON.parse(point.data);
    active = point.index;
    tab = 'blocks';
    d.close();
    touch();
    render();
  };
}
async function fullView() {
  const d = builderDialog(
    'Просмотр черновика',
    '<div class="actions"><button type="button" data-size="desktop">ПК</button><button type="button" data-size="mobile">Телефон</button></div><iframe title="Просмотр черновика" sandbox="allow-same-origin"></iframe>',
  );
  d.classList.add('builder-full');
  const frame = d.querySelector('iframe');
  function resize(size) {
    frame.style.maxWidth = size === 'mobile' ? '390px' : '100%';
    d.querySelectorAll('[data-size]').forEach((btn) =>
      btn.classList.toggle('selected', btn.dataset.size === size),
    );
  }
  resize(screen);
  d.querySelectorAll('[data-size]').forEach((btn) => (btn.onclick = () => resize(btn.dataset.size)));
  try {
    const page = {
      ...editor,
      title: editor.title || 'Новая страница',
      slug: editor.slug || (editor.category ? 'preview' : ''),
    };
    const r = await api('preview', { page, id: record?.id || '' }, true);
    frame.onload = () => {
      const doc = frame.contentDocument;
      if (!doc) return;
      doc.querySelector('.demo')?.remove();
      doc.addEventListener('click', (e) => {
        if (e.target.closest('a')) e.preventDefault();
      });
    };
    frame.srcdoc = await r.text();
  } catch (e) {
    d.close();
    flash('', e.message);
  }
}
root.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-build]');
  if (!btn || busy || view !== 'editor') return;
  const a = btn.dataset.build;
  if (['outline', 'properties', 'preview-panel'].includes(a)) {
    root.querySelector('.editor-grid .' + a)?.scrollIntoView({ block: 'start' });
    return;
  }
  if (a === 'sections') return openSections(active);
  if (a === 'points') return showPoints();
  if (a === 'view') return fullView();
  const b = editor.blocks[active];
  if (a === 'clear') {
    delete b.fill;
    btn.parentElement.querySelector('input').value = '#ffffff';
    touch();
    return;
  }
  const i = Number(btn.closest('[data-item]').dataset.item),
    j = i + (a === 'up' ? -1 : 1);
  if (b.items[j]) {
    [b.items[i], b.items[j]] = [b.items[j], b.items[i]];
    touch();
    render();
  }
});
