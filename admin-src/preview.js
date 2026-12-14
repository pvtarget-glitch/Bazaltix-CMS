function bindPreview(frame) {
  const doc = frame.contentDocument;
  if (!doc) return;
  doc.addEventListener('keydown', editShortcut);
  const style = doc.createElement('style');
  style.textContent =
    '.preview-controls{display:flex;flex-wrap:wrap;gap:4px;align-items:center;margin:0 0 5px;padding:5px;background:#edf3ff;border:1px solid #b5c8ef;border-radius:6px;color:#23436d;font:12px system-ui}.preview-controls button{border:1px solid #b5c8ef;border-radius:4px;background:white;color:#23436d;cursor:pointer;padding:4px 8px}.preview-controls .grip{cursor:grab}.preview-active{outline:2px solid #245cca;outline-offset:2px}.preview-controls .grip.moving{background:#2159cb;color:white;cursor:grabbing}';
  doc.head.append(style);
  canvasStyle(doc);
  bindSiteTools(doc);

  doc.querySelectorAll('[data-edit-block]').forEach((section) => {
    const index = editor.blocks.findIndex((b) => b.id === section.dataset.editBlock);
    if (index < 0) return;
    const bar = doc.createElement('div');
    bar.className = 'preview-controls';
    section.before(bar);
    const mk = (label, title, fn) => {
      const b = doc.createElement('button');
      b.type = 'button';
      b.textContent = label;
      b.title = title;
      b.setAttribute('aria-label', title);
      b.addEventListener('click', fn);
      bar.append(b);
      return b;
    };
    const grip = mk('⠿ ' + blockTypeName(editor.blocks[index].type), 'Выбрать или перетащить блок', () => {
      active = index;
      render();
    });
    mk('+ Секция', 'Вставить секцию после этой', () => openSections(index));
    grip.className = 'grip';
    sectionDrag(grip, section, index);
    mk('↑', 'Переместить выше', () => move(index, index - 1)).disabled = index === 0;
    mk('↓', 'Переместить ниже', () => move(index, index + 1)).disabled = index === editor.blocks.length - 1;
    mk('+ Текст', 'Добавить текст после блока', () => {
      if (!canAddBlock()) return;
      editor.blocks.splice(index + 1, 0, defaults('text'));
      active = index + 1;
      touch();
      render();
    });
    mk('⧉', 'Дублировать блок', () => {
      if (!canAddBlock()) return;
      const b = clone(editor.blocks[index]);
      b.id = uid();
      editor.blocks.splice(index + 1, 0, b);
      active = index + 1;
      touch();
      render();
    });
    mk('×', 'Удалить блок', () => {
      if (confirm('Удалить блок?')) {
        editor.blocks.splice(index, 1);
        active = Math.max(0, index - 1);
        touch();
        render();
      }
    });
    bindCanvasSection(section, editor.blocks[index], mk);
    bindTileMoves(section,editor.blocks[index]);
    if (index === active) section.classList.add('preview-active');
  });
  doc.querySelectorAll('a').forEach((a) => a.addEventListener('click', (e) => e.preventDefault()));
  doc.querySelectorAll('[data-edit-field]').forEach((el) => {
    const placement = editor?.blocks.find((b) => b.id === el.closest('[data-edit-block]')?.dataset.editBlock);
    if (placement?.globalId) {
      el.title = 'Общий блок: редактируется в библиотеке';
      return;
    }
    el.contentEditable = 'plaintext-only';
    el.style.cursor = 'text';
    el.title = 'Нажмите, чтобы редактировать';
    const id = el.closest('[data-edit-block]')?.dataset.editBlock;
    const key = el.dataset.editField;
    const itemIndex = el.hasAttribute('data-edit-item') ? Number(el.dataset.editItem) : null;
    el.addEventListener('focus', () => {
      clearTimeout(previewTimer);
      previewSeq++;
      inlineEditing = true;
      const i = editor?.blocks.findIndex((b) => b.id === id);
      if (i >= 0) {
        active = i;
        const prop = root.querySelector('.properties');
        if (prop)
          prop.innerHTML = `<h2>${esc(blockTypeName(editor.blocks[i].type))}</h2>` + blockFields(editor.blocks[i]);
        root
          .querySelectorAll('.outline-row')
          .forEach((r) => r.classList.toggle('active', Number(r.dataset.index) === i));
      }
      el.style.outline = '2px dashed #245cca';
    });
    el.addEventListener('input', () => {
      const b = editor?.blocks.find((b) => b.id === id);
      if (!b) return;
      const target = itemIndex === null ? b : b.items[itemIndex];
      if (!target) return;
      canvasText(target, key, el.innerText);
      markDirty(el);
      const scope = itemIndex === null ? '.properties' : `.properties [data-item="${itemIndex}"]`;
      const f = root.querySelector(`${scope} [data-field="${key}"]`);
      if (f) f.value = target[key];
      if (key === 'title' && itemIndex === null) {
        const row = root.querySelector(`.outline-row[data-index="${active}"] small`);
        if (row) row.textContent = b.title || 'Без заголовка';
      }
    });
    el.addEventListener('blur', () => {
      inlineEditing = false;
      el.style.outline = '';
    });
    el.addEventListener('keydown', (e) => {
      if (key === 'title' && e.key === 'Enter') {
        e.preventDefault();
        el.blur();
      }
    });
  });
}

async function refreshPreview() {
  clearTimeout(previewTimer);
  const frame = document.querySelector('#preview');
  if (!frame || !editor) return;
  const seq = ++previewSeq;
  try {
    const p = {
      ...editor,
      title: editor.title || 'Новая страница',
      slug: editor.slug || (editor.category ? 'preview' : ''),
    };
    const r = await api('preview', { page: p, id: record?.id || '' }, true);
    const html = await r.text();
    if (seq === previewSeq && frame.isConnected && !inlineEditing) {
      const y = frame.contentWindow?.scrollY || previewScroll;
      frame.onload = () => {
        bindPreview(frame);
        frame.contentWindow.scrollTo(0, y);
        if (revealId) {
          const id = revealId;
          revealId = '';
          const node = Array.from(frame.contentDocument.querySelectorAll('[data-edit-block]')).find(
            (el) => el.dataset.editBlock === id,
          );
          if (node) frame.contentWindow.scrollTo(0, Math.max(0, node.offsetTop - 64));
        }
      };
      frame.srcdoc = html;
    }
  } catch (e) {
    if (frame.isConnected) frame.srcdoc = '<p>Заполните корректные параметры страницы для предпросмотра.</p>';
  }
}
