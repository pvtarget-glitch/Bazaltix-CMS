// The studio uses its own settings copy. Page undo and publication remain independent.
function propertyTools(block) {
  const size = block && !block.globalId && !['space', 'divider', 'form'].includes(block.type);
  if (!size && !isOwner()) return '';
  return (
    '<div class="property-tools">' +
    (size ? '<button type="button" data-property="size">Размеры и отступы</button>' : '') +
    (isOwner()
      ? '<details><summary>Весь сайт</summary><div class="actions"><button type="button" data-property="header">Шапка</button><button type="button" data-property="style">Стиль</button><button type="button" data-property="footer">Подвал</button></div><small>Изменения применяются на всех страницах.</small></details>'
      : '') +
    '</div>'
  );
}
root.addEventListener('click', (ev) => {
  const btn = ev.target.closest('[data-property]');
  if (!btn || view !== 'editor' || busy) return;
  if (btn.dataset.property === 'size') sizePanel(editor.blocks[active]);
  else if (isOwner()) studioWizard(btn.dataset.property);
});
function bindSiteTools(doc) {
  if (!isOwner()) return;
  for (const [selector, part, title] of [
    ['header.top', 'header', 'Править шапку'],
    ['footer', 'footer', 'Править подвал'],
  ]) {
    const area = doc.querySelector(selector);
    if (!area) continue;
    const bar = doc.createElement('div');
    bar.className = 'site-edit-strip';
    bar.style.cssText = 'display:flex;gap:6px;flex-wrap:wrap;background:#edf3ff;padding:5px';
    for (const [key, text] of [
      [part, title],
      ['style', 'Стиль сайта'],
    ]) {
      const btn = doc.createElement('button');
      btn.type = 'button';
      btn.dataset.sitePart = key;
      btn.textContent = text;
      btn.style.cssText =
        'background:white;border:1px solid #bfd2f3;border-radius:6px;color:#234679;font:600 13px system-ui;padding:6px 10px;cursor:pointer';
      btn.onclick = () => {
        if (!busy) studioWizard(key);
      };
      bar.append(btn);
    }
    area.before(bar);
  }
}
function bindSiteText(doc, x, panel, status) {
  const brand = doc.querySelector('header.top .brand > span:last-child');
  if (brand && brand.firstChild?.nodeType === 3) {
    const name = doc.createElement('span');
    name.dataset.siteName = '';
    brand.firstChild.replaceWith(name);
    name.textContent = x.name;
  }
  for (const [selector, key] of [
    ['[data-site-name]', 'name'],
    ['.brand-note', 'headerNote'],
    ['.foot-inner > div > strong', 'name'],
    ['.foot-inner > div:has(> strong) > p:last-child', 'footerNote'],
  ]) {
    const node = doc.querySelector(selector);
    if (!node) continue;
    node.contentEditable = 'plaintext-only';
    node.dataset.siteText = key;
    node.title = 'Нажмите для редактирования на всём сайте';
    node.style.cssText +=
      ';outline:1px dashed currentColor;outline-offset:3px;cursor:text;min-width:2em;min-height:1em;display:inline-block';
    node.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && key !== 'footerNote') {
        e.preventDefault();
        node.blur();
      }
    });
    node.addEventListener('input', () => {
      x[key] = node.innerText;
      const field = panel.querySelector('[data-field="' + key + '"]');
      if (field) field.value = x[key];
      for (const other of doc.querySelectorAll('[data-site-text="' + key + '"]'))
        if (other !== node) other.textContent = x[key];
      status.textContent = 'Изменения ещё не сохранены';
    });
  }
}
function bindListMoves() {
  const block = editor?.blocks[active];
  if (!block || block.globalId || !(block.items?.length > 1)) {
    root.querySelectorAll('.properties [data-item-grip]').forEach((btn) => btn.remove());
    return;
  }
  const nodes = [...root.querySelectorAll('.properties .item-editor[data-item]')];
  for (const node of nodes) {
    const grip = node.querySelector('[data-item-grip]');
    if (grip) bindItemGrip(grip, node, nodes, block, 'item');
  }
}
function bindTileMoves(section, block) {
  if (block.globalId || !(block.items?.length > 1)) return;
  const tiles = [...section.querySelectorAll('[data-local-tile]')];
  if (tiles.length < 2) return;
  for (const tile of tiles) {
    const grip = tile.ownerDocument.createElement('button');
    grip.type = 'button';
    grip.className = 'canvas-extra';
    grip.textContent = '⠿ Переместить';
    grip.dataset.tileGrip = '';
    tile.prepend(grip);
    bindItemGrip(grip, tile, tiles, block, 'localTile');
  }
}
function bindItemGrip(grip, node, nodes, block, key) {
  const doc = node.ownerDocument,
    win = doc.defaultView;
  const index = Number(node.dataset[key]);
  let target = null,
    pointer = null;
  grip.style.touchAction = 'none';
  grip.style.cursor = 'grab';
  grip.title = 'Перетащите на другую позицию или используйте стрелки на клавиатуре';
  function move(to) {
    if (busy || !editor.blocks.includes(block) || !block.items[to] || index === to) return;
    const [item] = block.items.splice(index, 1);
    block.items.splice(to, 0, item);
    canvasCommit(block);
    if (key === 'item') root.querySelector('.properties [data-item="' + to + '"] [data-item-grip]')?.focus();
  }
  function stop() {
    if (target) target.style.removeProperty('box-shadow');
    target = null;
    const id = pointer;
    pointer = null;
    if (id !== null && grip.hasPointerCapture(id)) grip.releasePointerCapture(id);
    win.removeEventListener('blur', stop);
  }
  grip.onkeydown = (e) => {
    if (e.key === 'Escape') {
      stop();
      return;
    }
    if (['ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight'].includes(e.key)) {
      e.preventDefault();
      e.stopPropagation();
      move(index + (['ArrowUp', 'ArrowLeft'].includes(e.key) ? -1 : 1));
    }
  };
  grip.onpointerdown = (e) => {
    if (busy || e.button !== 0 || !e.isPrimary) return;
    e.preventDefault();
    e.stopPropagation();
    grip.focus({ preventScroll: true });
    pointer = e.pointerId;
    grip.setPointerCapture(pointer);
    win.addEventListener('blur', stop);
  };
  grip.onpointermove = (e) => {
    if (e.pointerId !== pointer) return;
    const hit = doc.elementFromPoint(e.clientX, e.clientY);
    const next = nodes.find((el) => el !== node && el.contains(hit));
    if (target !== next) {
      if (target) target.style.removeProperty('box-shadow');
      target = next;
      if (target) target.style.boxShadow = 'inset 0 0 0 3px #2563eb';
    }
    const scroller = key === 'item' ? node.closest('.properties') : null;
    const box = scroller?.getBoundingClientRect();
    const delta =
      e.clientY < (box?.top || 0) + 36 ? -14 : e.clientY > (box?.bottom || win.innerHeight) - 36 ? 14 : 0;
    if (delta)
      (scroller && scroller.scrollHeight > scroller.clientHeight ? scroller : win).scrollBy(0, delta);
  };
  grip.onpointerup = (e) => {
    if (e.pointerId !== pointer) return;
    const to = target ? Number(target.dataset[key]) : index;
    stop();
    move(to);
  };
  grip.onlostpointercapture = grip.onpointercancel = stop;
}
