function socialEditor() {
  return (
    '<div class="seo-columns"><section class="panel"><h2>Карточка ссылки</h2><p class="muted">Оставьте поля пустыми, чтобы использовать данные страницы. Эти настройки не меняют заголовок в поиске.</p>' +
    field(
      'Заголовок для соцсетей',
      'shareTitle',
      editor.shareTitle || '',
      'text',
      'maxlength="240" placeholder="Из заголовка страницы"',
    ) +
    field(
      'Описание для соцсетей',
      'shareDescription',
      editor.shareDescription || '',
      'textarea',
      'maxlength="500" placeholder="Из описания страницы"',
    ) +
    select('Обложка ссылки', 'shareImage', editor.shareImage || '', [
      ['', 'Автоматически'],
      ...state.media.map((m) => [m.path, m.title]),
    ]) +
    '<p class="muted">Можно выбрать фотографию из медиатеки. Горизонтальная обложка с главным объектом по центру лучше переносит обрезку.</p></section>' +
    '<section class="panel seo-samples"><h2>Предпросмотр</h2><div id="seo-samples">' +
    socialSamples() +
    '</div><small>Поисковики и соцсети могут изменить текст, обрезать фото или показать сохранённую ранее карточку.</small></section></div>'
  );
}
function socialSamples() {
  const x = state.settings,
    title = editor.seo.trim() || editor.title.trim(),
    desc = editor.description.trim();
  const base = (x.baseUrl || '').trim().replace(/\/+$/, '');
  const url = (base || 'Адрес сайта') + path(editor);
  const pictures = [editor.shareImage, x.ogImage];
  let excerpt = '';
  for (const block of editor.blocks) {
    if (!block.visible) continue;
    const b = block.globalId ? get(state.globalBlocks, block.globalId)?.published : block;
    if (!b?.visible || (b.type === 'gallery' && !moduleEnabled('gallery'))) continue;
    if (b.type.startsWith('x-') || ['hero', 'split', 'text', 'image'].includes(b.type)) {
      pictures.push(b.image);
      if (!excerpt)
        excerpt = Array.from((b.text || '').trim())
          .slice(0, 170)
          .join('');
    }
    if (b.type.startsWith('x-') || ['gallery', 'cards', 'articles'].includes(b.type))
      pictures.push(...b.items.map((i) => i.image));
  }
  pictures.push(x.logo);
  const media = new Set(state.media.map((m) => m.path));
  const image = pictures.find((v) => v && media.has(v));
  const name = (editor.shareTitle || '').trim() || title;
  const text = (editor.shareDescription || '').trim() || desc || excerpt;
  const note = !base
    ? 'Укажите адрес сайта в настройках, чтобы CMS добавила теги для соцсетей.'
    : !image
      ? 'Выберите обложку в медиатеке.'
      : editor.shareImage
        ? 'Выбрана обложка страницы.'
        : image === x.ogImage
          ? 'Используется общая обложка сайта.'
          : 'Обложка подобрана автоматически.';
  return (
    '<h3>В поиске</h3><div class="seo-search"><small>' +
    esc(url) +
    '</small><strong>' +
    esc(title) +
    '</strong><span>' +
    esc(desc || 'Добавьте описание для поиска') +
    '</span></div>' +
    '<h3>В соцсетях</h3><div class="seo-social">' +
    (image ? '<img alt="" src="' + esc(image) + '">' : '') +
    '<div><small>' +
    esc(base.replace(/^https?:\/\//i, '') || x.name) +
    '</small><strong>' +
    esc(name) +
    '</strong><span>' +
    esc(text || 'Добавьте описание ссылки') +
    '</span></div></div><p class="muted">' +
    esc(note) +
    '</p>'
  );
}
root.addEventListener('input', (ev) => {
  const box = root.querySelector('#seo-samples');
  if (box && ev.target.closest('[data-scope="page"]')) box.innerHTML = socialSamples();
});
