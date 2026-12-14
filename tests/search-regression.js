// Run with node tests/search-regression.js from any working directory.
// Exercises the actual browser search function against the PHP demo seed.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const state=JSON.parse(execFileSync('php',['-r','require "core.php"; echo j(blankSite());'],{cwd:root,encoding:'utf8'}));
const code=fs.readFileSync(path.join(root,'public/assets/admin.js'),'utf8');
const target={innerHTML:'',textContent:''};
const shellRoot={innerHTML:'',addEventListener(){},querySelector(){return null}};
const context=vm.createContext({
  fixture:state,document:{addEventListener(){},querySelector:q=>q==='#app'?shellRoot:target},
  setInterval(){},window:{addEventListener(){}}
});
const start=code.indexOf('// Module: start\n');
assert.ok(start>0);
vm.runInContext(code.slice(0,start),context);
vm.runInContext('state=fixture',context);
assert.equal(vm.runInContext('adminActions.size',context),151);
function search(q){target.innerHTML='';target.textContent='';context.query=q;vm.runInContext('searchQuery=query;updateSearch()',context);return target.innerHTML||target.textContent;}
const home=state.pages.find(r=>r.draft.slug==='');
assert.ok(home);assert.match(search('стиральных'),new RegExp(`data-id="${home.id}"`));
assert.match(search('СТИРАЛЬНЫХ'),/Ремонт стиральных машин на дому/);
assert.match(search(' /stiralnye-mashiny '),/data-action="edit"/);
assert.match(search('пароль'),/data-view="security"/);
assert.equal(search('несуществующий-запрос-0987'),'<p>Ничего не найдено.</p>');
assert.equal(search('  '),'Введите название или адрес.');
home.draft.seo='Уникальный SEO заголовок';assert.match(search('Уникальный SEO'),new RegExp(`data-id="${home.id}"`));
home.draft.description='Особое описание <img src=x onerror=alert(1)>';const html=search('Особое описание');assert.ok(html.includes('&lt;img'));assert.ok(!html.includes('<img src=x'));
assert.equal((search('стиральных').match(new RegExp(`data-id="${home.id}"`,'g'))||[]).length,1);
console.log('Search regression: real 37-page demo, block heading, SEO, URL, section, no results, escaping, deduplication: OK');

// The sidebar must use the backend-provided version, including after upgrades.
vm.runInContext('flash=()=>{};renderSecuritySummary=()=>{}',context);
const engineVersion=state.version;
assert.equal(engineVersion,JSON.parse(fs.readFileSync(path.join(root,'INTEGRITY.json'),'utf8')).version);
for(const [version,mode,expected] of [[engineVersion,'sqlite','v'+engineVersion+' · SQLITE'],['9.8.7','json','v9.8.7 · JSON'],['<test>','sqlite','v&lt;test&gt; · SQLITE']]){
 state.version=version;state.storageMode=mode;vm.runInContext('shell("")',context);
 assert.ok(shellRoot.innerHTML.includes(`<small>${expected}</small>`));
 assert.ok(!shellRoot.innerHTML.includes('v1.0.0-rc2'));
}
state.version=engineVersion;
console.log('Sidebar version: PHP-derived value, dynamic display, both storage modes, HTML escaping: OK');
