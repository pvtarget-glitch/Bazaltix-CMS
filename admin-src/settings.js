function settingsView() {
  const x = (settingsEdit ??= clone(state.settings));
  return (
    pageHeader(
      'Дизайн и настройки',
      'Общие параметры меняются сразу на всех опубликованных страницах.',
      button('save-settings', 'Сохранить', 'primary'),
    ) +
    `${extensionsPanel()}<div data-scope="settings"><div class="panel"><h2>Внешний вид</h2><div class="studio-intro"><button type="button" class="primary" data-studio>Мастер оформления</button><span>Выберите готовый стиль, настройте шапку, меню и подвал. Сравните вид на компьютере, планшете и телефоне.</span></div><div class="theme-options">${[
      ['blue', 'Сервисный центр', '#245cca'],
      ['orange', 'Коммерческий', '#d95f13'],
      ['green', 'Минимализм', '#12685b'],
    ]
      .map(
        ([k, t, c]) =>
          `<button type="button" class="theme ${x.theme === k ? 'active' : ''}" data-action="theme" data-theme="${k}" data-color="${c}"><span style="background:${c}"></span>${t}</button>`,
      )
      .join(
        '',
      )}</div>${field('Название сайта', 'name', x.name)}${mediaSelect('Логотип', 'logo', x.logo)}${field('Подпись в шапке', 'headerNote', x.headerNote)}${select(
      'Компоновка шапки',
      'headerLayout',
      x.headerLayout || 'default',
      [
        ['default', 'Обычная'],
        ['center', 'По центру'],
        ['compact', 'Компактная'],
      ],
    )}${select('Компоновка подвала', 'footerLayout', x.footerLayout || 'default', [
      ['default', 'Обычная'],
      ['center', 'По центру'],
      ['compact', 'Компактная'],
    ])}${field('Текст в подвале', 'footerNote', x.footerNote, 'textarea')}${mediaSelect('Иконка сайта (favicon)', 'favicon', x.favicon)}${mediaSelect('Общая обложка ссылок (Open Graph)', 'ogImage', x.ogImage)}${field('Акцентный цвет', 'accent', x.accent, 'color')}${select(
      'Шрифт',
      'font',
      x.font,
      [
        ['system', 'Современный'],
        ['serif', 'С засечками'],
      ],
    )}${select('Скругление', 'radius', x.radius, [
      ['rounded', 'Скруглённые'],
      ['square', 'Строгие'],
    ])}<div class="two">${studioControls(x)}</div><details class="look-details"><summary>Углы, тени, меню и вид на телефоне</summary><div class="two">${lookFields(x,...Object.keys(lookOptions))}</div></details>${designFields(x)}${slotEditor(x, 'headerOrder', 'Шапка', ['brand', 'menu', 'phone'])}${slotEditor(x, 'footerOrder', 'Подвал', ['identity', 'legal'])}</div>${themePanel(x)}<div class="panel"><h2>Контакты и реквизиты</h2><div class="two">${[
      ['Телефон', 'phone'],
      ['Telegram · имя без @', 'telegramContact'],
      ['WhatsApp · номер без плюса', 'whatsappContact'],
      ['Город / районы', 'city'],
      ['График', 'hours'],
      ['Наименование / ФИО', 'provider'],
      ['Статус (ИП, ООО, самозанятый)', 'status'],
      ['ИНН', 'inn'],
      ['ОГРН / ОГРНИП и регистрация', 'registration'],
      ['Адрес для обращений', 'address'],
    ]
      .map(([t, k]) => field(t, k, x[k] ?? ''))
      .join(
        '',
      )}</div>${field('Условия оказания услуг, оплаты, сроков, гарантии и претензий', 'terms', x.terms, 'textarea')}${field('Фактические условия обработки персональных данных', 'privacy', x.privacy, 'textarea')}${field('Электронная почта владельца сайта', 'ownerEmail', x.ownerEmail, 'email')}${field('Электронная почта по вопросам ПД', 'privacyEmail', x.privacyEmail, 'email')}${field('Фактические сроки хранения серверных журналов', 'logRetention', x.logRetention)}<p class="muted">Укажите реальные сведения хостинга. Шаблоны и памятка входят в docs/user/LEGAL.md.</p></div><div class="panel" ${moduleEnabled('requests')?'':'hidden'}><h2>Формы заявок и персональные данные</h2><p class="muted">${esc(formLegalWarnings(x).join(' · ') || 'Основные правовые поля заполнены (не юридическая экспертиза).')}</p>${select(
      'Приём заявок',
      'formsEnabled',
      x.formsEnabled,
      [
        ['no', 'Выключен (сайт-визитка)'],
        ['yes', 'Включён'],
      ],
    )}${field('Отдельное согласие на обработку ПД для заявок', 'consentText', x.consentText, 'textarea')}${field('Срок хранения заявок, дней (1–90)', 'retentionDays', x.retentionDays, 'number', 'min="1" max="90"')}${field('Правовая проверка (необязательно: ПРОВЕРЕНО)', 'formsReview', x.formsReview)}<p class="muted">Подтвердите проверку оснований, уведомления Роскомнадзора, локализации, договоров с хостером, сроков удаления и прав субъектов. Реквизиты и правовая проверка не блокируют настройки. До публичного запуска заполните реальные документы. На локальном стенде можно тестировать с пустыми документами (только вымышленные данные). На публичном хостинге для приёма нужны заполненные политика и отдельное согласие, остальные реквизиты не блокируют форму. Формы не включаются автоматически. Запланируйте ежедневный запуск tools/purge-requests.php. Отключение не удаляет уже принятые заявки; их можно удалить в разделе «Заявки».</p></div><div class="panel"><h2>Публикация и SEO</h2>${field('Адрес сайта для поиска и соцсетей (https://example.ru)', 'baseUrl', x.baseUrl)}${state.demoContent ? field('Проверка демо-данных (необязательно: ПРОВЕРЕНО)', 'demoReview', x.demoReview) : ''}${check('Разрешить индексацию и убрать отметку демонстрации', 'live', x.live)}<p class="muted">Включение доступно и без заполнения реквизитов. Перед публичным запуском проверьте реальные данные, содержание страниц и применимые правовые требования. Это не юридическая сертификация.</p></div></div><div class="panel"><h2>Перенаправления (301)</h2><p>При смене адреса опубликованной страницы CMS создаёт правило автоматически.</p><div class="actions"><label>Старый путь<input id="redirect-from" placeholder="/old-page"></label><label>Куда направить<select id="redirect-to">${opts(state.pages.filter(r=>r.published).map(r=>[r.id,r.published.title+' · '+path(r.published)]),'')}</select></label>${button('redirect-add','Добавить 301')}</div>${
      Object.entries(state.redirects || {})
        .map(
          ([from, pid]) =>
            `<div class="item-row"><span>${esc(from)} → ${esc(path(get(state.pages, pid)?.published || get(state.pages, pid)?.draft || { slug: '', category: '' }))}</span>${button('redirect-delete', 'Удалить', '', 'data-from="' + esc(from) + '"')}</div>`,
        )
        .join('') || '<p>Пока нет перенаправлений.</p>'
    }</div>`
  );
}
function backupView() {
  return (
    pageHeader('Резервные копии', 'Экспорт содержимого и медиатеки.') +
    `<div class="panel"><h2>Архив ZIP</h2><p>Содержит страницы, корзину, категории, общий прайс, шаблоны, настройки и загруженные файлы. Пароль администратора не включён.</p>${button('backup', 'Скачать резервную копию', 'primary')}<h2>Восстановление</h2><p>Заменяет содержимое, но не пароль. Индексация отключается до повторной проверки. Сначала скачайте текущую копию.</p><label>ZIP v0.2.0–v${esc(state.version)}<input id="restore-file" type="file" accept=".zip,application/zip"></label>${button('backup-check', 'Проверить архив без восстановления')}${button('restore-backup', 'Восстановить архив', 'danger')}<div id="backup-check-result" aria-live="polite"></div><p class="muted">До 64 МБ, с учётом лимитов PHP. site.json до 16 МиБ. Для больших сайтов используйте закрытую офлайн-копию: tools/offline-backup.py (см. docs/install/BACKUP.md). Неиспользуемые старые изображения остаются на диске.</p></div>`
  );
}

function designFields(x) {
  return `<h3>Глобальное оформление</h3><div class="two">${select('Ширина сайта', 'siteWidth', x.siteWidth, [
    ['standard', 'Обычная · 1250 px'],
    ['wide', 'Широкая · 1530 px'],
    ['narrow', 'Узкая · 1050 px'],
  ])}${select('Основной текст', 'bodySize', x.bodySize, [
    ['standard', '16 px'],
    ['small', '15 px'],
    ['large', '18 px'],
  ])}${select('Плотность блоков', 'density', x.density, [
    ['standard', 'Обычная'],
    ['compact', 'Компактная'],
    ['airy', 'Свободная'],
  ])}${select('Форма кнопок', 'buttonShape', x.buttonShape, [
    ['inherit', 'Как в теме'],
    ['square', 'Прямоугольная'],
    ['pill', 'Овальная'],
  ])}</div><h3>Элементы шапки и подвала</h3><div class="two">${select(
    'Телефон в шапке',
    'headerPhone',
    x.headerPhone,
    [
      ['show', 'Показывать'],
      ['hide', 'Скрыть'],
    ],
  )}${select('Подпись под названием', 'headerSubtitle', x.headerSubtitle, [
    ['show', 'Показывать'],
    ['hide', 'Скрыть'],
  ])}${select('График в подвале', 'footerHours', x.footerHours, [
    ['show', 'Показывать'],
    ['hide', 'Скрыть'],
  ])}</div><p class="muted">Правовая ссылка в подвале и основное меню всегда сохраняются. Настройки применяются после сохранения.</p>`;
}

const designChoices94 = {
  theme: [
    'Тема',
    [
      ['blue', 'Сервисный центр'],
      ['orange', 'Коммерческий'],
      ['green', 'Минимализм'],
    ],
  ],
  radius: [
    'Скругление',
    [
      ['rounded', 'Скруглённые'],
      ['square', 'Строгие'],
    ],
  ],
  font: [
    'Шрифт',
    [
      ['system', 'Современный'],
      ['serif', 'С засечками'],
    ],
  ],
  siteWidth: [
    'Ширина',
    [
      ['standard', 'Обычная'],
      ['wide', 'Широкая'],
      ['narrow', 'Узкая'],
    ],
  ],
  bodySize: [
    'Текст',
    [
      ['standard', 'Обычный'],
      ['small', 'Мелкий'],
      ['large', 'Крупный'],
    ],
  ],
  density: [
    'Плотность',
    [
      ['standard', 'Обычная'],
      ['compact', 'Компактная'],
      ['airy', 'Свободная'],
    ],
  ],
  buttonShape: [
    'Кнопки',
    [
      ['inherit', 'Стандартные'],
      ['square', 'Прямоугольные'],
      ['pill', 'Овальные'],
    ],
  ],
};
function categoryDesignPanel() {
  if (!categoryDesignEdit) return '';
  const x = categoryDesignEdit;
  return `<div class="panel" data-scope="category-design"><h2>Оформление: ${esc(get(state.categories, x.id)?.title)}</h2><p class="muted">Меняется только дизайн страниц этой категории, включая предпросмотр. Пустое значение наследуется от сайта. Сохранение применяется сразу.</p><div class="two">${Object.entries(
    designChoices94,
  )
    .map(([k, [t, options]]) => select(t, k, x[k] || '', [['', 'Наследовать'], ...options]))
    .join(
      '',
    )}${field('Акцент #RRGGBB (пусто — наследовать)', 'accent', x.accent || '')}</div><div class="actions">${button('category-design-save', 'Сохранить оформление', 'primary')}${button('category-design-reset', 'Сбросить к общему')}</div></div>`;
}
function slotEditor(x, k, title, defaults) {
  const labels = {
    brand: 'Логотип и название',
    menu: 'Главное меню',
    phone: 'Телефон',
    identity: 'Название, исполнитель, подпись',
    legal: 'Правовая информация и график',
  };
  const a = (x[k] || defaults.join(',')).split(',');
  return `<h3>${title}: порядок элементов</h3><div class="slot-list">${a.map((v, i) => `<div class="item-row"><strong>${esc(labels[v] || v)}</strong><div class="actions">${i ? button('slot-move', '↑', '', 'data-key="' + k + '" data-index="' + i + '" data-delta="-1"') : ''}${i < a.length - 1 ? button('slot-move', '↓', '', 'data-key="' + k + '" data-index="' + i + '" data-delta="1"') : ''}</div></div>`).join('')}</div>`;
}
function themePanel(x) {
  return `<div class="panel"><h2>Мои темы оформления</h2><p class="muted">Только оформление: без контактов, реквизитов и содержимого. Применение загружает параметры в редактор; нажмите «Сохранить», чтобы опубликовать.</p>${button('theme-save-custom', 'Сохранить текущий дизайн как тему', 'primary')}${packageField('theme','Тема из файла JSON')}${(state.designThemes || []).map((t) => `<div class="item-row"><strong>${esc(t.title)}</strong><div class="actions">${button('theme-apply-custom', 'Применить', '', 'data-id="' + esc(t.id) + '"')}${button('theme-download','Экспорт JSON','','data-id="' + esc(t.id) + '"')}${button('theme-delete-custom', 'Удалить', 'danger', 'data-id="' + esc(t.id) + '"')}</div></div>`).join('')}</div>`;
}

function formLegalWarnings(x) {
  const out = [];
  if (!x.provider || !x.status || !x.address) out.push('Не заполнены сведения об исполнителе');
  if (['ИП', 'ООО'].includes(x.status) && (!x.inn || !x.registration))
    out.push('Не заполнены ИНН / регистрация');
  if (!x.ownerEmail || !x.privacyEmail) out.push('Не указаны контакты владельца и по ПД');
  if (!x.privacy || !x.consentText) out.push('Не заполнены политика / согласие');
  if (!x.logRetention) out.push('Не указан срок журналов');
  if (x.formsReview !== 'ПРОВЕРЕНО') out.push('Правовая проверка не отмечена');
  return out;
}
