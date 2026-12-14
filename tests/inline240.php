<?php
require dirname(__DIR__).'/core.php';
require ROOT.'/restore.php';
function ensureInline(bool $ok):void{if(!$ok)throw new RuntimeException('Inline fields regression');}
$b=cleanBlock(['type'=>'hero','title'=>'  Тест 🌍 <1>','titleMarks'=>[[2,6,3],[7,8,4]],'padTop'=>24,'padBottom'=>180,'buttonHref'=>'/contacts']);
ensureInline(inlineText($b,'title')==='<em><strong>Тест</strong></em> <u>🌍</u> &lt;1&gt;');
ensureInline($b['padTop']===24&&!isset($b['padBottom'])&&$b['buttonHref']==='/contacts');
$v=cleanBlock(['type'=>'hero','buttonHref'=>'//invalid','title'=>'abc','titleMarks'=>[[-1,1,2],[0,2,8],[0,1,'html']]]);
ensureInline(!isset($v['buttonHref'])&&!isset($v['titleMarks']));
$d=blankSite();
$d['templates'][]=['id'=>id(),'title'=>'Образец','blocks'=>[$b]];
$r=validateBackup($d);
$restored=end($r['templates'])['blocks'][0];
ensureInline(inlineText($restored,'title')===inlineText($b,'title')&&$restored['buttonHref']==='/contacts'&&$restored['padTop']===24);
echo "Unicode, emphasis, spacing, links, escaping and section backup OK\n";
