const industryLabels = {
  repair: 'Ремонт техники',
  build: 'Строительство',
  auto: 'Автосервис',
  furniture: 'Мебель',
  factory: 'Производство',
  estate: 'Недвижимость',
  beauty: 'Салон красоты',
  photo: 'Фотограф',
  office: 'Корпоративный сайт',
  landing: 'Лендинг',
};
function industryView() {
  return (
    pageHeader(
      'Отраслевые шаблоны',
      'Посмотрите пример сайта в новой вкладке или добавьте его страницы в черновики.',
    ) +
    '<section class="panel"><p>При добавлении сохраняются ваша главная, меню, профиль и оформление. Цвета и макет шапки в полном примере относятся к новой установке. Сначала опубликуйте внутренние страницы, затем обзорную.</p></section><div class="industry-grid" id="industry-grid">Загрузка…</div>'
  );
}
async function loadIndustries() {
  const host = root.querySelector('#industry-grid');
  if (!host) return;
  try {
    const { items } = await api('industry-list');
    if (!host.isConnected) return;
    host.innerHTML = Object.entries(items)
      .map(
        ([key, [title, brand, profile, theme, accent, heading]]) =>
          `<section class="panel industry-choice" style="border-top:5px solid ${esc(accent)}"><small>${esc(brand)} · ${key === 'landing' ? '1 страница' : '4 страницы'}</small><h2>${esc(title)}</h2><p>${esc(heading)}</p>
     <div class="actions"><a class="button" rel="noopener" target="_blank" href="/admin?industryPreview=${encodeURIComponent(key)}">Предпросмотр ↗</a><button type="button" data-industry="${esc(key)}">Добавить черновики</button></div></section>`,
      )
      .join('');
    for (const btn of host.querySelectorAll('[data-industry]'))
      btn.onclick = async () => {
        if (busy) return;
        const industry = btn.dataset.industry;
        busy = true;
        try {
          const r = await api('industry-add', { industry });
          state = r.state;
          filter = '';
          view = 'pages';
          render();
          flash('Добавлено черновиков · ' + r.added + '. Публичные страницы сохранены без изменений.');
        } catch (e) {
          flash('', e.message);
        } finally {
          busy = false;
        }
      };
  } catch (e) {
    host.textContent = e.message;
  }
}
