let crmFilters = {},
  crmNew = null,
  crmPending = false;
function drawRequestBadge() {
  const link = root.querySelector('nav [data-view="requests"]');
  if (!link) return;
  link.querySelector('.crm-count')?.remove();
  if (crmNew) {
    const badge = document.createElement('span');
    badge.className = 'crm-count';
    badge.textContent = String(crmNew);
    badge.title = 'Новые заявки';
    link.appendChild(badge);
  }
}
async function requestBadge() {
  if (crmPending || !state || !moduleEnabled('requests') || state.storageMode !== 'sqlite' || !can('requests') || document.hidden) return;
  crmPending = true;
  try {
    const r = await api('requests-count', {}, false, true);
    if (crmNew !== null && r.count > crmNew && view === 'requests') {
      const el = root.querySelector('#crm-notice');
      if (el) el.textContent = 'Новых заявок · ' + r.count + '. Обновите список после сохранения правок.';
    }
    crmNew = r.count;
    drawRequestBadge();
  } catch {
    crmNew = 0;
    drawRequestBadge();
  } finally {
    crmPending = false;
  }
}
function requestsView() {
  requestPage = 1;
  const targetId = /^#cms=([a-f0-9]{16})$/.exec(location.hash);
  crmFilters = targetId ? { query: targetId[1] } : {};
  if (targetId) history.replaceState(null, '', '/admin');
  return (
    pageHeader(
      'Заявки',
      'Обработка обращений и история контактов',
      button('requests-refresh', 'Обновить') + button('requests-purge', 'Удалить все', 'danger'),
    ) +
    (isOwner()
      ? `<details class="panel"><summary>Приём заявок · ${state.settings.formsEnabled === 'yes' ? 'включён' : 'выключен'}</summary><p>${esc(formLegalWarnings(state.settings).join(' · ') || 'Основные правовые поля заполнены.')}</p><p>Заявки не входят в ZIP сайта. Уведомления без данных клиента настраиваются в разделе «Безопасность».</p></details>`
      : '') +
    '<p id="crm-notice" role="status"></p><div id="requests-list" aria-live="polite">Загрузка…</div>'
  );
}
const crmTime = (ts) => esc(new Date(ts * 1000).toLocaleString('ru-RU'));
function crmCard(row, r) {
  const attr = 'data-id="' + esc(row.id) + '"';
  const agents = r.team.map((k) => [k, k]);
  if (row.assignee && !r.team.includes(row.assignee))
    agents.push([row.assignee, row.assignee + ' (нет доступа)']);
  const events = row.timeline
    .map((e) => {
      const parts = [r.contacts[e.kind]];
      if (e.status) parts.push(e.status.map((k) => r.states[k]).join(' → '));
      if (e.assignee) parts.push(e.assignee.map((k) => k || 'Без ответственного').join(' → '));
      return `<li><strong>${esc(e.user)}</strong> · ${crmTime(e.at)}<br>${esc(parts.join(' · '))}<div class="crm-text">${esc(e.comment)}</div></li>`;
    })
    .join('');
  const controls = can('process')
    ? `<details class="crm-edit" data-revision="${row.revision}"><summary>Обработать заявку</summary><div class="crm-grid">
 <label>Статус<select name="nextStatus">${opts(Object.entries(r.states), row.status)}</select></label>
 <label>Ответственный<select name="assignee">${opts([['', 'Не назначен'], ...agents], row.assignee)}</select></label>
 <label>Тип записи<select name="kind">${opts(Object.entries(r.contacts), 'note')}</select></label></div>
 <label>Внутренний комментарий<textarea name="comment" rows="2" maxlength="500" placeholder="Например, договорились о звонке завтра"></textarea></label>
 <p class="muted">Запись видна сотрудникам с доступом к заявкам. Клиенту ничего не отправляется.</p>
 ${button('crm-save', 'Сохранить', 'primary', attr)}</details>`
    : '';
  return `<article class="panel crm-card" data-revision="${row.revision}" ${attr}><div class="item-row"><div><strong>${esc(row.form)}</strong><small>${crmTime(row.created)} · ${esc(row.path)} · № ${esc(row.id)}</small></div><div class="actions"><span class="pill crm-${esc(row.status)}">${esc(r.states[row.status])}</span><b>${esc(row.assignee || 'Без ответственного')}</b></div></div>
 ${row.product ? `<p>Артикул · ${esc(row.product.sku)} · Цена при обращении · ${row.product.price === '' ? 'по запросу' : esc(row.product.price) + ' ₽'}</p>` : ''}<p>Телефон: ${esc(row.phone)}</p>${row.name ? `<p>Имя: ${esc(row.name)}</p>` : ''}${row.message ? `<p class="crm-text">Описание: ${esc(row.message)}</p>` : ''}
 ${controls}<details><summary>История · ${row.timeline.length + 1}</summary><ol class="crm-history">${events}<li>Заявка получена · ${crmTime(row.created)}</li></ol></details>
 <details><summary>Зафиксированное согласие</summary><p>${esc(row.operator)}</p><p class="crm-text">${esc(row.consent)}</p><small>${esc(row.consentHash)}</small></details>
 <div class="item-row"><small>Удалить не позднее ${crmTime(row.expires)}</small>${button('requests-delete', 'Удалить', 'danger', attr)}</div></article>`;
}
function showRequests(r, filters) {
  const target = root.querySelector('#requests-list');
  if (!target) return;
  requestPage = r.page;
  crmFilters = filters;
  dirty = false;
  root.querySelector('#dirty-indicator').hidden = true;
  root.querySelector('#crm-notice').textContent = '';
  const agents = r.agents.map((k) => [k, k]);
  if (filters.agent && filters.agent !== '-' && !r.agents.includes(filters.agent))
    agents.push([filters.agent, filters.agent]);
  target.innerHTML = `<section class="panel"><div id="crm-filters" class="crm-grid"><label>Поиск<input type="search" autocomplete="off" name="query" maxlength="80" placeholder="Телефон, имя, текст, №" value="${esc(filters.query || '')}"></label>
 <label>Статус<select name="status">${opts([['', 'Все статусы'], ...Object.entries(r.states)], filters.status)}</select></label>
 <label>Ответственный<select name="agent">${opts([['', 'Все сотрудники'], ['-', 'Не назначен'], ...agents], filters.agent)}</select></label>
 <label>С даты (UTC)<input type="date" name="from" value="${esc(filters.from || '')}"></label><label>По дату (UTC)<input type="date" name="to" value="${esc(filters.to || '')}"></label></div>
 <div class="actions">${button('crm-filter', 'Найти', 'primary')}${button('crm-reset', 'Сбросить')}${can('export') ? button('crm-export', 'Скачать CSV по фильтрам') : ''}</div></section>
 <div class="crm-stats">${[['Найдено', r.total], ...Object.entries(r.stats).map(([k, n]) => [r.states[k], n]), ['Без ответственного', r.unassigned]].map(([k, n]) => `<div><small>${esc(k)}</small><b>${n}</b></div>`).join('')}</div>
 ${r.rows.map((row) => crmCard(row, r)).join('') || '<p>Заявок нет.</p>'}
 <div class="actions">${r.page > 1 ? button('requests-prev', '← Назад') : ''} Страница ${r.page} из ${Math.max(1, Math.ceil(r.total / 20))} ${r.page * 20 < r.total ? button('requests-next', 'Далее →') : ''}</div>`;
  requestBadge();
}
async function loadRequests(filters = crmFilters, page = requestPage) {
  const target = root.querySelector('#requests-list');
  if (!target) return;
  const seq = ++requestLoadSeq;
  try {
    const r = await api('requests-list', { ...filters, page });
    if (target.isConnected && seq === requestLoadSeq) showRequests(r, filters);
  } catch (e) {
    if (target.isConnected && seq === requestLoadSeq) {
      if (!target.childElementCount) target.textContent = e.message;
      else flash('', e.message);
    }
  }
}
