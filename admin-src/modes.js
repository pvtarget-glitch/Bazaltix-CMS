const interfaceModes = { simple:'Простой', advanced:'Расширенный', developer:'Разработчик' };
let interfaceMode = 'advanced', interfaceKey = '', showFullMenu = false;
function loadInterfaceMode() {
  const key = 'service-interface:' + (state.account?.login || 'owner');
  if (interfaceKey === key) return;
  interfaceKey = key;
  let saved;
  try { saved = localStorage.getItem(key); } catch {}
  interfaceMode = Object.hasOwn(interfaceModes, saved) ? saved : 'advanced';
  if (saved) easyEditing = interfaceMode === 'simple';
  showFullMenu = false;
}
function interfaceSelector() {
  return '<select aria-label="Режим интерфейса" title="Режим интерфейса" data-interface-mode>' +
    Object.entries(interfaceModes).map(([k,label])=>'<option value="'+k+'" '+(interfaceMode===k?'selected':'')+'>'+label+'</option>').join('')+'</select>';
}
function applyInterfaceMode() {
  const tools = root.querySelector('#mode-tools');
  if (!tools) return;
  const basic = ['pages','products','prices','menu','media','requests','security','help','search','trash'];
  let caption, extra = false;
  const simple = interfaceMode==='simple';
  for(const item of root.querySelectorAll('aside nav > *')){
    if(item.classList.contains('nav-caption')){
      caption=item;
      caption.hidden=true;
      continue;
    }
    const secondary = !basic.includes(item.dataset.view) && !item.hasAttribute('aria-current');
    extra ||= secondary;
    item.hidden = simple && !showFullMenu && secondary;
    if(!item.hidden && caption) caption.hidden=false;
  }
  tools.innerHTML='';
  if(simple && extra){
    tools.innerHTML='<button type="button" aria-expanded="'+showFullMenu+'">'+(showFullMenu?'Скрыть дополнительные разделы':'Показать все разделы')+'</button>';
    tools.firstChild.onclick=()=>{
      showFullMenu=!showFullMenu;
      applyInterfaceMode();
      tools.firstChild.focus();
    };
  }
  if(interfaceMode==='developer'){
    const info=['CMS '+state.version,state.storageMode.toUpperCase(),'Раздел '+view,'Ревизия '+state.rev];
    if(view==='editor' && editor){
      info.push('ID '+(editor.id||'новая страница'),'Блоков '+editor.blocks.length);
      if(editor.blocks[active]) info.push(editor.blocks[active].type);
    }
    tools.innerHTML='<code>'+esc(info.join(' · '))+'</code>'+
      [['diagnostics','Диагностика'],['updates','Обновления']].filter(([key])=>canView(key) && (key!=='updates'||isOwner()))
      .map(([key,title])=>button('nav',title,'','data-view="'+key+'"')).join('');
  }
}
root.addEventListener('change',ev=>{
  if(!ev.target.matches('[data-interface-mode]'))return;
  const value=ev.target.value;
  if(!Object.hasOwn(interfaceModes,value))return;
  interfaceMode=value;
  showFullMenu=false;
  try{localStorage.setItem(interfaceKey,value);}catch{}
  easyEditing=value==='simple';
  root.querySelector('.editor-grid')?.classList.toggle('easy-edit',easyEditing);
  for(const toggle of root.querySelectorAll('.mode-choice [data-mode]')){
    const current=(toggle.dataset.mode==='0')===easyEditing;
    toggle.classList.toggle('selected',current);
    toggle.setAttribute('aria-pressed',String(current));
  }
  applyInterfaceMode();
});
