const root = document.querySelector('#app'),
  csrf = document.querySelector('meta[name=csrf-token]').content;
const types = {
  hero: 'Первый экран',
  heading: 'Заголовок',
  text: 'Текст',
  image: 'Изображение',
  split: 'Текст и фото',
  gallery: 'Фотогалерея',
  columns: 'Колонки с фото',
  cards: 'Карточки услуг',
  price: 'Прайс-лист',
  faults: 'Неисправности',
  promo: 'Акция',
  warranty: 'Гарантии',
  call: 'Призыв к звонку',
  steps: 'Этапы работы',
  benefits: 'Преимущества',
  brands: 'Производители',
  faq: 'Вопросы и ответы',
  team: 'Мастера',
  reviews: 'Отзывы',
  areas: 'Районы работы',
  contacts: 'Контакты',
  articles: 'Статьи',
  errors: 'Коды ошибок',
  divider: 'Разделитель',
  space: 'Отступ',
  form: 'Форма заявки',
};
const listTypes = new Set([
  'gallery',
  'cards',
  'columns',
  'price',
  'faults',
  'steps',
  'benefits',
  'brands',
  'faq',
  'team',
  'reviews',
  'areas',
  'articles',
  'errors',
]);
const esc = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const clone = (x) => JSON.parse(JSON.stringify(x));
const uid = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(8)), (x) => x.toString(16).padStart(2, '0')).join('');
let blockClipboard = null,
  globalEdit = null,
  bulkCategory = '',
  bulkSelected = new Set(),
  bulkSuffix = '',
  bulkDescription = '',
  bulkOverwrite = false;
let state,
  view = 'pages',
  editor = null,
  record = null,
  active = 0,
  dirty = false,
  notice = '',
  error = '',
  filter = '',
  screen = 'desktop',
  tab = 'blocks',
  drag = -1,
  previewSeq = 0,
  busy = false;

let categoryEdit = null,
  priceEdit = null,
  categoryDesignEdit = null;

let mediaFilter = '',
  mediaFolder = '',
  mediaUse = '';
let mediaUsagePending = null,
  mediaUsageFailed = false;

let settingsEdit = null;

const catalogTypes = {
  cards: 'Услуги',
  brands: 'Производители',
  errors: 'Коды ошибок',
  faults: 'Неисправности',
};
let catalogEdit = null,
  catalogFilter = '',
  menuStarted = false,
  menuDraft = null,
  inlineEditing = false;
let menuDirty = false;
const treeDrafts = new Map();

let diagnostics = null;

let previewScroll = 0;
let previewTimer;
function queuePreview() {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(refreshPreview, 400);
}

let trashPageIndex = 0;

let searchQuery = '';

let releaseReport = null,
  releaseLoading = false,
  readinessOnlyIssues = true;

let requestPage = 1,
  requestLoadSeq = 0;

let securitySummary = null,
  trustClockOffset = 0;
