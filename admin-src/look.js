const lookOptions = {
  tabletSpacing:['Отступы на планшете',{classic:'Как в теме',compact:'Компактные',airy:'Свободные'}],
  tabletColumns:['Колонки на планшете',{classic:'Как в теме',one:'Одна',two:'Две',three:'Три'}],
  cornerStyle: [
    'Углы секций',
    { classic: 'Как в теме', sharp: 'Прямые', small: 'Слегка округлые', round: 'Округлые' },
  ],
  surfaceDepth: [
    'Тени секций',
    { classic: 'Как в теме', flat: 'Без теней', soft: 'Лёгкие', raised: 'Выраженные' },
  ],
  headerNav: ['Пункты меню', { classic: 'Обычные', tabs: 'Кнопки', line: 'Подчёркивание' }],
  headerTone: [
    'Фон шапки',
    { classic: 'Как в теме', paper: 'Белый', soft: 'Светлый оттенок', ink: 'Тёмный' },
  ],
  footerTone: [
    'Фон подвала',
    { classic: 'Как в теме', paper: 'Белый', soft: 'Светлый оттенок', ink: 'Тёмный' },
  ],
  mobileMenu: ['Меню на телефоне', { classic: 'Под кнопкой «Меню»', open: 'Всегда видно' }],
  mobileBrand: [
    'Шапка на телефоне',
    { classic: 'Как на ПК', compact: 'Компактная без подписи', center: 'Логотип по центру' },
  ],
  mobileSpacing: ['Отступы секций', { classic: 'Как в теме', compact: 'Компактные', airy: 'Свободные' }],
  mobileFooter: [
    'Подвал на телефоне',
    { classic: 'Как на ПК', left: 'В столбик слева', center: 'В столбик по центру' },
  ],
};
const lookPresets = [
  [
    'Студия',
    'Для портфолио и мастерских',
    {
      theme: 'green',
      accent: '#156653',
      fontPair: 'editorial',
      headerNav: 'line',
      headerTone: 'paper',
      footerTone: 'soft',
      surfaceDepth: 'flat',
      cornerStyle: 'round',
      cardLook: 'plain',
      photoLook: 'round',
      buttonShape: 'pill',
      headerLayout: 'center',
      footerLayout: 'center',
      mobileBrand: 'center',
      mobileSpacing: 'airy',
    },
  ],
  [
    'Деловой',
    'Для компаний и услуг',
    {
      theme: 'blue',
      accent: '#2356be',
      fontPair: 'modern',
      headerNav: 'tabs',
      headerTone: 'ink',
      footerTone: 'ink',
      surfaceDepth: 'soft',
      cornerStyle: 'small',
      cardLook: 'lift',
      photoLook: 'straight',
      buttonShape: 'square',
      headerLayout: 'compact',
      footerLayout: 'default',
      mobileBrand: 'compact',
      mobileSpacing: 'compact',
    },
  ],
  [
    'Витрина',
    'Для каталога и коллекций',
    {
      theme: 'orange',
      accent: '#b84215',
      fontPair: 'modern',
      headerNav: 'tabs',
      headerTone: 'paper',
      footerTone: 'paper',
      surfaceDepth: 'raised',
      cornerStyle: 'round',
      cardLook: 'lift',
      photoLook: 'frame',
      buttonShape: 'pill',
      headerLayout: 'default',
      footerLayout: 'compact',
      mobileBrand: 'compact',
      mobileSpacing: 'classic',
    },
  ],
  [
    'Журнал',
    'Для статей и проектов',
    {
      theme: 'blue',
      accent: '#643579',
      fontPair: 'book',
      headerNav: 'line',
      headerTone: 'soft',
      footerTone: 'ink',
      surfaceDepth: 'flat',
      cornerStyle: 'sharp',
      cardLook: 'line',
      photoLook: 'straight',
      buttonShape: 'square',
      headerLayout: 'center',
      footerLayout: 'default',
      mobileBrand: 'center',
      mobileSpacing: 'airy',
    },
  ],
];
function lookFields(x, ...keys) {
  return keys
    .map((k) => select(lookOptions[k][0], k, x[k] || 'classic', Object.entries(lookOptions[k][1])))
    .join('');
}
function lookCards(x) {
  const cards = lookPresets
    .map(([title, desc, values], i) => {
      const current = Object.entries(values).every(([k, v]) => x[k] === v);
      return (
        '<button type="button" class="look-card" data-look="' +
        i +
        '" aria-pressed="' +
        current +
        '" style="--swatch:' +
        values.accent +
        '"><span class="look-mini" aria-hidden="true"><i></i><i></i><i></i></span><b>' +
        title +
        '</b><small>' +
        desc +
        '</small></button>'
      );
    })
    .join('');
  const custom = (state.designThemes || []).map((t) => [t.id, t.title]);
  return (
    '<h3>Готовые стили</h3><div class="look-grid">' +
    cards +
    '</div>' +
    (custom.length ? select('Мои темы', 'storedLook', '', [['', 'Выберите тему'], ...custom]) : '') +
    '<p class="muted">Стиль меняет оформление, сохраняя текст и фотографии.</p>'
  );
}
function studioFrame(d, frame) {
  const viewport = frame.parentElement;
  function fit() {
    const mobile = d.dataset.screen === 'mobile';
    const width = mobile ? 390 : d.dataset.screen==='tablet'?768:1280;
    const ratio = Math.min(1, viewport.clientWidth / width);
    frame.style.width = width + 'px';
    frame.style.height = Math.ceil(viewport.clientHeight / ratio) + 'px';
    frame.style.transform = 'scale(' + ratio + ')';
    frame.style.left = Math.max(0, (viewport.clientWidth - width * ratio) / 2) + 'px';
  }
  const observer = new ResizeObserver(fit);
  observer.observe(viewport);
  d.addEventListener('close', () => observer.disconnect(), { once: true });
  return (device) => {
    d.dataset.screen = device;
    d.querySelectorAll('[data-device]').forEach((b) => {
      b.classList.toggle('selected', b.dataset.device === device);
      b.setAttribute('aria-pressed', String(b.dataset.device === device));
    });
    fit();
  };
}
function enableLookMenu(doc) {
  const bar = doc.querySelector('.top'),
    button = bar?.querySelector('.mobile-menu-toggle');
  if (!button || bar.closest('.mobileMenu-open')) return;
  bar.classList.add('mobile-menu-ready');
  button.onclick = () =>
    button.setAttribute('aria-expanded', String(bar.classList.toggle('mobile-menu-open')));
}
