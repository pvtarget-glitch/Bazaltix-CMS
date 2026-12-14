// Each editing session writes its own slot. Never persist credentials or the encryption key.
const recoveryPrefix = 'service-cms:page:v1:';
let recoveryKey,
  recoveryRows = [];
async function initRecovery() {
  const meta = document.querySelector('meta[name=page-recovery]');
  if (!meta?.content) return;
  const raw = meta.content;
  meta.remove();
  try {
    recoveryKey = await crypto.subtle.importKey(
      'raw',
      Uint8Array.from(atob(raw), (c) => c.charCodeAt(0)),
      { name: 'AES-GCM' },
      false,
      ['encrypt', 'decrypt'],
    );
    await readRecoveries();
  } catch {
    recoveryKey = null;
  }
}
function bytes64(bytes) {
  let raw = '';
  for (let offset = 0; offset < bytes.length; offset += 8192)
    raw += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
  return btoa(raw);
}
async function decryptRecovery(slot, raw = localStorage.getItem(slot)) {
  const stored = JSON.parse(raw);
  const data = await crypto.subtle.decrypt(
    {
      name: 'AES-GCM',
      iv: Uint8Array.from(atob(stored.iv), (c) => c.charCodeAt(0)),
      additionalData: new TextEncoder().encode(slot),
    },
    recoveryKey,
    Uint8Array.from(atob(stored.body), (c) => c.charCodeAt(0)),
  );
  return JSON.parse(new TextDecoder().decode(data));
}
async function readRecoveries() {
  if (!recoveryKey) return;
  const found = [];
  for (const slot of Object.keys(localStorage).filter((k) => k.startsWith(recoveryPrefix))) {
    try {
      const meta = JSON.parse(localStorage.getItem(slot));
      if (Date.now() - meta.at > 7 * 86400000) {
        localStorage.removeItem(slot);
        continue;
      }
      const data = await decryptRecovery(slot);
      if (localStorage.getItem(slot)) found.push({ slot, title: data.page.title, at: data.at });
    } catch {
      /* Different installation or key. Never open an unauthenticated payload. */
    }
  }
  recoveryRows = found.sort((a, b) => b.at - a.at);
}
function removeRecovery(slot) {
  try {
    localStorage.removeItem(slot);
  } catch {
    return false;
  }
  recoveryRows = recoveryRows.filter((r) => r.slot !== slot);
  return true;
}
function clearRecovery(session) {
  session.serial++;
  if (!removeRecovery(session.slot) && session.local) session.warning = 'Не удалось удалить копию в браузере';
  session.local = false;
}
async function cacheRecovery(session) {
  const serial = ++session.serial;
  session.local = false;
  if (!recoveryKey) {
    session.warning = 'Копия в браузере недоступна';
    updateSaveBar();
    return;
  }
  const at = Date.now(),
    slot = session.slot,
    iv = crypto.getRandomValues(new Uint8Array(12));
  const content = JSON.stringify({ page: editor, id: record?.id, revision: record?.revision, at });
  try {
    const body = await crypto.subtle.encrypt(
      { name: 'AES-GCM', iv, additionalData: new TextEncoder().encode(slot) },
      recoveryKey,
      new TextEncoder().encode(content),
    );
    if (serial !== session.serial) return;
    localStorage.setItem(slot, JSON.stringify({ at, iv: bytes64(iv), body: bytes64(new Uint8Array(body)) }));
    session.local = true;
    session.warning = '';
    if (session.source && session.source !== slot) {
      if (localStorage.getItem(session.source) === session.sourceValue) removeRecovery(session.source);
      session.sourceValue = null;
      session.source = null;
    }
  } catch {
    if (serial !== session.serial) return;
    session.local = false;
    session.warning = 'Не удалось обновить копию в браузере. Сохраните вручную.';
  }
  if (session === editing) updateSaveBar();
}
function recoveryPanel() {
  if (!recoveryRows.length) return '';
  return `<section class="panel recovered"><h2>Несохранённые правки</h2><p>Копии из этого браузера за последние 7 дней. Проверьте, не открыта ли страница в другой вкладке.</p>${recoveryRows.map((r, i) => `<div class="item-row"><span>${esc(r.title || 'Новая страница')} · ${esc(new Date(r.at).toLocaleString('ru-RU'))}</span>${button('recover-draft', 'Восстановить', '', 'data-index="' + i + '"')}${button('discard-draft', 'Удалить копию', 'danger', 'data-index="' + i + '"')}</div>`).join('')}</section>`;
}
registerAction(['recover-draft', 'discard-draft'], async ({ a, i }) => {
  const slot = recoveryRows[i].slot;
  if (a === 'discard-draft') {
    if (confirm('Удалить эту локальную копию?')) {
      removeRecovery(slot);
      render();
    }
    return;
  }
  let saved, raw;
  try {
    raw = localStorage.getItem(slot);
    saved = await decryptRecovery(slot, raw);
  } catch {
    throw Error('Копия уже удалена или недоступна. Обновите страницу.');
  }
  const row = saved.id ? get(state.pages, saved.id) : null;
  const stale = saved.id && (!row || row.revision !== saved.revision);
  if (stale && !confirm('Версия на сервере изменилась. Открыть восстановленный текст отдельной копией?'))
    return;
  openEditor(stale ? null : row);
  editor = saved.page;
  if (stale) {
    editor.id = '';
    editor.slug = 'copy-' + uid();
    editor.nav = false;
  }
  editing.source = slot;
  editing.sourceValue = raw;
  editing.paused = true;
  editing.message = 'Восстановлено. Проверьте правки и сохраните вручную.';
  tab = 'settings';
  markDirty();
  render();
});
