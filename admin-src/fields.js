const defaults = (t) => ({
  id: uid(),
  type: t,
  title: types[t],
  text: '',
  items: t === 'columns' ? columnSamples() : [],
  image: '',
  alt: '',
  bg: 'default',
  columns: t === 'columns' ? 2 : 3,
  spacing: 'normal',
  width: 'normal',
  priceIds: [],
  visible: true,
  variant: 'standard',
  catalog: false,
  catalogCategory: '',
  layout: 'default',
  titleSize: 'auto',
  textSize: 'auto',
  textAlign: 'auto',
  titleColor: '',
  textColor: '',
  buttonLabel: '',
  heroArt: 'none',
  ...extensionDefaults(t),
});
const categories = () => [['', 'Без категории'], ...state.categories.map((c) => [c.id, c.title])];
const path = (p) => {
  const c = state.categories.find((c) => c.id === p.category);
  return (c ? '/' + c.slug : '') + (p.slug && (!c || p.slug !== 'obzor') ? '/' + p.slug : '') || '/';
};
const get = (arr, id) => arr.find((x) => x.id === id);
const opts = (arr, v) =>
  arr
    .map(
      ([k, t]) => `<option value="${esc(k)}" ${String(k) === String(v) ? 'selected' : ''}>${esc(t)}</option>`,
    )
    .join('');
const field = (label, key, value, kind = 'text', extra = '') =>
  `<label>${esc(label)}${kind === 'textarea' ? `<textarea data-field="${key}" ${extra}>${esc(value)}</textarea>` : `<input data-field="${key}" type="${kind}" value="${esc(value)}" ${extra}>`}</label>`;
const select = (label, key, value, arr) =>
  `<label>${esc(label)}<select data-field="${key}">${opts(arr, value)}</select></label>`;
const check = (label, key, v) =>
  `<label class="check"><input type="checkbox" data-field="${key}" ${v ? 'checked' : ''}> ${esc(label)}</label>`;
const button = (a, t, cls = '', attrs = '') =>
  !allowedButton(a, attrs)
    ? ''
    : `<button type="button" class="${cls}" data-action="${a}" ${attrs}>${esc(t)}</button>`;
const mediaSelect = (label, key, value) =>
  select(label, key, value, [['', 'Без изображения'], ...state.media.map((m) => [m.path, m.title])]);
