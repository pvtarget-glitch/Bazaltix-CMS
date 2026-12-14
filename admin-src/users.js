const roleTitles = {
  owner: 'Владелец',
  admin: 'Администратор',
  editor: 'Редактор',
  seo: 'SEO-специалист',
  operator: 'Оператор заявок',
};
const rightTitles = {
  drafts: 'Черновики страниц, общих блоков и шаблоны',
  publish: 'Публикация и снятие страниц, корзина и удаление шаблонов',
  seo: 'Отдельный редактор SEO',
  media: 'Медиатека и загрузка',
  prices: 'Общий прайс',
  catalog: 'Категории и справочники',
  menu: 'Меню сайта',
  requests: 'Просмотр заявок',
  process: 'Обработка заявок и назначение ответственных',
  export: 'Экспорт заявок в CSV',
  erase: 'Удаление отдельных заявок',
  audit: 'Журнал действий',
};
function isOwner() {
  return !state?.account || state.account.role === 'owner';
}
function can(right) {
  return isOwner() || state.account.rights.includes(right);
}
function canView(v) {
  if(!moduleEnabled(v))return false;
  if (isOwner()) return true;
  if (v === 'security') return true;
  return can(
    {
      pages: 'drafts',
      editor: 'drafts',
      globals: 'drafts',
      templates: 'drafts',
      categories: 'catalog',
      bulk: 'catalog',
      catalog: 'catalog',
      menu: 'menu',
      trash: 'publish',
      prices: 'prices',
      requests: 'requests',
      media: 'media',
      seo: 'seo',
    }[v],
  );
}
function allowedButton(a, attrs) {
  if (a === 'nav')return canView(attrs.match(/data-view="([^"]+)"/)?.[1]);
  if (isOwner()) return true;

  if (
    ['publish', 'unpublish', 'global-publish', 'bulk-publish', 'delete-page', 'delete-template'].includes(a)
  )
    return can('publish');
  if (a === 'requests-delete') return can('erase');
  return ![
    'requests-purge',
    'trash-purge',
    'delete-category',
    'install-kit',
    'install-library',
    'library-install',
  ].includes(a);
}
function usersView() {
  return (
    pageHeader(
      'Пользователи',
      'Владелец управляет доступом. У каждого сотрудника свой пароль и своя 2FA.',
      button('users-refresh', 'Обновить'),
    ) + '<div id="team">Загрузка…</div>'
  );
}
let team;
async function loadTeam() {
  const target = root.querySelector('#team');
  if (!target) return;
  try {
    const data = await api('users-list');
    if (target.isConnected) showTeam(data);
  } catch (e) {
    target.textContent = e.message;
  }
}
function showTeam(data) {
  team = data;
  const target = root.querySelector('#team');
  if (!target) return;
  target.innerHTML =
    '<section class="panel"><div class="item-row"><strong>owner</strong>Владелец · управление в разделе «Безопасность»</div>' +
    data.users
      .map(
        (u) =>
          `<div class="item-row"><div><strong>${esc(u.login)}</strong><small>${roleTitles[u.role]} · ${u.blocked ? 'Заблокирован' : 'Активен'} · 2FA ${u.factor ? 'включена' : 'выключена'} · Сессий ${u.sessions.length}</small></div>${button('user-edit', 'Управление', '', 'data-id="' + esc(u.login) + '"')}</div>`,
      )
      .join('') +
    '</section><div id="user-card"></div>';
  userCard();
}
function userCard(u) {
  const role = u?.role || 'editor';
  const target = root.querySelector('#user-card');
  target.innerHTML = `<section class="panel"><h2>${u ? 'Доступ · ' + esc(u.login) : 'Новый сотрудник'}</h2><label>Логин<input id="team-login" maxlength="32" placeholder="Например, anna" value="${esc(u?.login || '')}" ${u ? 'readonly' : ''}></label><label>Роль<select id="team-role">${opts(
    Object.keys(team.roles).map((k) => [k, roleTitles[k]]),
    role,
  )}</select></label><p class="muted">Смена роли вернёт её стандартные права. Затем можно изменить их вручную.</p><div id="team-rights"></div><label>${u ? 'Новый пароль (оставьте пустым, чтобы сохранить старый)' : 'Пароль от 12 до 72 байт'}<input type="password" id="team-pass" autocomplete="new-password"></label><label class="check"><input type="checkbox" id="team-block" ${u?.blocked ? 'checked' : ''}>Заблокировать вход</label>${u?.factor ? '<label class="check"><input type="checkbox" id="team-reset">Сбросить 2FA и резервные коды</label>' : ''}<p>Сохранение завершает все сессии этого сотрудника.</p><div class="actions">${button('user-save', u ? 'Сохранить доступ' : 'Создать сотрудника', 'primary', 'data-id="' + esc(u?.login || '') + '"')}${u ? button('user-edit', 'Новый сотрудник') : ''}</div>${(u?.sessions || []).map((s) => `<div class="item-row">Активность · ${esc(new Date(s.seen * 1000).toLocaleString('ru-RU'))}${button('session-revoke', 'Завершить', '', 'data-id="' + esc(s.id) + '"')}</div>`).join('')}</section>`;
  const rights = (values) => {
    target.querySelector('#team-rights').innerHTML = Object.entries(rightTitles)
      .map(
        ([k, v]) =>
          `<label class="check"><input type="checkbox" value="${k}" ${values.includes(k) ? 'checked' : ''}>${v}</label>`,
      )
      .join('');
  };
  rights(u?.rights || team.roles[role]);
  target.querySelector('#team-role').onchange = (e) => rights(team.roles[e.target.value]);
}
registerAction(['users-refresh'], loadTeam);
registerAction(['user-edit'], ({ id }) => {
  userCard(team.users.find((u) => u.login === id));
  root.querySelector('#user-card').scrollIntoView();
});
registerAction(['user-save'], async ({ id }) => {
  const q = (k) => root.querySelector('#team-' + k);
  const payload = {
    login: id || q('login').value.trim().toLowerCase(),
    revision: team.users.find((u) => u.login === id)?.revision,
    role: q('role').value,
    rights: Array.from(q('rights').querySelectorAll('input:checked'), (el) => el.value),
    password: q('pass').value,
    blocked: q('block').checked,
    resetFactor: !!q('reset')?.checked,
  };
  showTeam(await api('users-save', payload));
  flash('Доступ сохранён для ' + payload.login);
});
function seoView() {
  return (
    pageHeader('SEO страниц', 'Изменения попадут в черновик. Для публикации обратитесь к администратору.') +
    state.pages
      .map(
        (r) =>
          `<details class="panel"><summary>${esc(r.draft.title)}</summary><label>SEO-заголовок<input value="${esc(r.draft.seo || '')}"></label><label>Описание<textarea>${esc(r.draft.description || '')}</textarea></label>${button('seo-save', 'Сохранить черновик', 'primary', 'data-id="' + esc(r.id) + '"')}<small>${esc(r.updatedBy || '')}</small></details>`,
      )
      .join('')
  );
}
registerAction(['seo-save'], async ({ el, id }) => {
  const card = el.closest('details'),
    row = get(state.pages, id),
    data = { seo: card.querySelector('input').value, description: card.querySelector('textarea').value };
  const result = await api('seo-save', { id, revision: row.revision, data });
  const saved = get(result.state.pages, id);
  Object.assign(row, saved);
  card.querySelector('small').textContent = 'Сохранено · ' + (state.account?.login || 'owner');
  flash('SEO сохранено в черновике');
});
