let reportDays = 7,
  metricKey = 'views';
const metricLabels = {
  views: 'Просмотры',
  visitors: 'Посетители по дням',
  calls: 'Телефон',
  chats: 'Мессенджеры',
  leads: 'Заявки',
  converted: 'С заявкой',
};
const sourceNames = {
  direct: 'Прямой / неизвестно',
  search: 'Поиск',
  social: 'Соцсети',
  campaign: 'UTM',
  internal: 'Внутренний переход',
  referral: 'Другие сайты',
};
const statsNum = (n) => Number(n).toLocaleString('ru-RU');
const conversion = (t) =>
  t.visitors
    ? ((100 * t.converted) / t.visitors).toLocaleString('ru-RU', { maximumFractionDigits: 2 }) + ' %'
    : '—';
function analyticsView() {
  return (
    pageHeader(
      'Аналитика',
      'Статистика сайта и текущая загрузка команды',
      button('stats-refresh', 'Обновить'),
    ) + '<div id="traffic-report" aria-live="polite">Загрузка…</div>'
  );
}
function statsChart(r) {
  const pairs = Object.entries(r.daily),
    max = Math.max(1, ...pairs.map(([, d]) => d[metricKey]));
  const date = (s) => s.slice(8) + '.' + s.slice(5, 7);
  return `<section class="panel"><div class="item-row"><h2>По дням · UTC</h2><select id="metric-key" aria-label="Показатель графика">${opts(Object.entries(metricLabels), metricKey)}</select></div>
 <div class="traffic-chart" aria-label="${metricLabels[metricKey]}">${pairs.map(([day, d]) => `<div title="${date(day)} · ${d[metricKey]}"><div style="height:${(100 * d[metricKey]) / max}%">${pairs.length === 7 ? `<b>${d[metricKey]}</b>` : ''}</div></div>`).join('')}</div>
 <div class="traffic-axis"><span>${date(pairs[0][0])}</span><span>Максимум за день · ${statsNum(Math.max(...pairs.map(([, d]) => d[metricKey])))}</span><span>${date(pairs.at(-1)[0])}</span></div>
 <details><summary>Посмотреть по дням</summary><div class="table-scroll"><table><thead><tr><th>Дата</th>${Object.values(
   metricLabels,
 )
   .map((t) => `<th>${t}</th>`)
   .join('')}</tr></thead><tbody>${pairs
   .slice()
   .reverse()
   .map(
     ([day, d]) =>
       `<tr><td>${day}</td>${Object.keys(metricLabels)
         .map((k) => `<td>${statsNum(d[k])}</td>`)
         .join('')}</tr>`,
   )
   .join('')}</tbody></table></div></details></section>`;
}
function statsTable(r, dim, title) {
  const rows = r.top[dim] || [];
  const label = (v) =>
    dim === 'source'
      ? sourceNames[v] || v
      : dim === 'campaign'
        ? JSON.parse(v)
            .map((x) => x || '—')
            .join(' / ') || 'Прочие метки'
        : v;
  return `<section class="panel"><h2>${title}</h2>${dim === 'campaign' ? '<p class="muted">Источник / канал / кампания / объявление / ключевое слово</p>' : ''}${rows.length ? `<div class="table-scroll"><table><thead><tr><th>Название</th><th>Просмотры</th><th>Телефон</th><th>Мессенджеры</th><th>Заявки</th></tr></thead><tbody>${rows.map((d) => `<tr><td>${esc(label(d.label))}</td><td>${statsNum(d.views)}</td><td>${statsNum(d.calls)}</td><td>${statsNum(d.chats)}</td><td>${statsNum(d.leads)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">За выбранный период данных пока нет.</p>'}</section>`;
}
function trafficCards(pairs) {
  return (
    '<div class="crm-stats">' +
    pairs.map(([title, v]) => `<div><small>${title}</small><b>${esc(String(v))}</b></div>`).join('') +
    '</div>'
  );
}
function drawReport(r, el) {
  const t = r.total;
  el.innerHTML = `<section class="panel"><div class="item-row"><strong>Сбор статистики · ${r.enabled ? 'включён' : 'выключен'}</strong><div class="actions">${button('stats-control', r.enabled ? 'Отключить' : 'Включить', 'primary', 'data-op="' + (r.enabled ? 'disable' : 'enable') + '"')}${button('stats-control', 'Очистить статистику', 'danger', 'data-op="clear"')}</div></div>
 <p class="muted">Сбор начинается с согласия посетителя. Активность админки исключена. До включения проверьте политику сайта. Используйте обезличенные метки кампаний.</p></section>
 <div class="item-row"><h2>Сайт</h2><div class="actions">${[7, 30, 90].map((n) => button('stats-days', n + ' дней', r.days === n ? 'primary' : '', 'data-index="' + n + '"')).join('')}</div></div>
 ${trafficCards([
   ...Object.entries(metricLabels)
     .slice(0, 5)
     .map(([k, v]) => [v, statsNum(t[k])]),
   ['Конверсия', conversion(t)],
 ])}
 <p class="muted">Посетители суммируются по дням. Конверсия показывает долю браузеров с принятой заявкой за сутки по всем дням периода. Телефон и мессенджеры учитывают нажатия.</p>
 ${statsChart(r)}
 <div class="item-row"><h2>CRM · сейчас</h2>${button('nav', 'Открыть заявки', '', 'data-view="requests"')}</div>
 ${trafficCards([
   ['Новые', r.crm.new],
   ['В работе', r.crm.active],
   ['Ожидают ответа', r.crm.waiting],
   ['Выполнены', r.crm.done],
   ['Отменены', r.crm.cancelled],
 ])}
 <p class="muted">Здесь учтены все действующие заявки, включая поступившие без согласия на статистику. Период выше относится к сайту.</p>
 ${statsTable(r, 'page', 'Популярные страницы')}${statsTable(r, 'category', 'Категории')}${statsTable(r, 'source', 'Источники переходов')}${statsTable(r, 'campaign', 'Кампании UTM')}`;
  el.querySelector('#metric-key').onchange = (e) => {
    metricKey = e.target.value;
    drawReport(r, el);
    el.querySelector('#metric-key').focus({ preventScroll: true });
  };
}
async function loadAnalytics(summary = false) {
  const el = root.querySelector(summary ? '#traffic-summary' : '#traffic-report');
  if (!el) return;
  try {
    const r = await api('analytics-report', { days: summary ? 7 : reportDays });
    if (!el.isConnected) return;
    if (summary) {
      el.innerHTML =
        `<div class="item-row"><strong>Сводка · 7 дней</strong>${button('nav', 'Аналитика →', '', 'data-view="analytics"')}</div>` +
        trafficCards([
          ['Просмотры', r.enabled ? statsNum(r.total.views) : '—'],
          ['Заявки сайта', r.enabled ? statsNum(r.total.leads) : '—'],
          ['Новые в CRM сейчас', r.crm.new],
          ['В работе сейчас', r.crm.active],
        ]) +
        (r.enabled ? '' : '<small>Статистика сайта выключена. Сводка CRM доступна.</small>');
    } else drawReport(r, el);
  } catch (e) {
    if (el.isConnected) el.textContent = e.message;
  }
}
registerAction(['stats-refresh', 'stats-days', 'stats-control'], async ({ a, i, el }) => {
  if (a === 'stats-days') reportDays = i;
  if (a === 'stats-control') {
    const operation = el.dataset.op;
    if (
      operation === 'clear' &&
      !confirm('Удалить всю статистику посещений? Это действие необратимо. Заявки в CRM сохранятся.')
    )
      return;
    await api('analytics-control', { operation });
  }
  await loadAnalytics();
});
