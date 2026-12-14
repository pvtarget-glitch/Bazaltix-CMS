<?php
/** Starter packs are deliberately drafts; no invented prices or claims. */
function installKit(array $d,string $key):array {
 $packs=[
 'washers'=>['Стиральные машины','stiralnye-mashiny','Ремонт стиральных машин',1,['Не сливает воду','Не отжимает','Не греет воду','Шумит и вибрирует'],['Диагностика','Ремонт сливной системы','Ремонт системы нагрева','Ремонт привода'],['LG','Samsung','Bosch','Indesit']],
 'fridges'=>['Холодильники','holodilniki','Ремонт холодильников',10,['Не охлаждает','Образуется лёд','Не включается','Сильно шумит'],['Диагностика','Ремонт системы охлаждения','Замена уплотнителя','Ремонт системы управления'],['Atlant','Bosch','LG','Samsung']],
 'dishwashers'=>['Посудомоечные машины','posudomoechnye-mashiny','Ремонт посудомоечных машин',11,['Не набирает воду','Не сливает воду','Плохо моет','Не сушит посуду'],['Диагностика','Ремонт сливной системы','Ремонт системы нагрева','Ремонт системы подачи воды'],['Bosch','Electrolux','Beko','Indesit']],
 'televisions'=>['Телевизоры','televizory','Ремонт телевизоров',16,['Нет изображения','Нет звука','Не включается','Изображение искажено'],['Диагностика','Ремонт подсветки','Ремонт платы питания','Ремонт системы управления'],['LG','Samsung','Sony','Philips']],
 'ovens'=>['Духовые шкафы','duhovye-shkafy','Ремонт духовых шкафов',17,['Не нагревается','Неравномерно нагревается','Не включается','Не закрывается дверца'],['Диагностика','Ремонт системы нагрева','Ремонт управления','Ремонт дверцы'],['Bosch','Electrolux','Hansa','Beko']],
 'hobs'=>['Варочные панели','varochnye-paneli','Ремонт варочных панелей',18,['Не включается','Не нагревается','Не реагирует управление','Показывает ошибку'],['Диагностика','Ремонт системы нагрева','Ремонт управления','Ремонт питания'],['Bosch','Electrolux','Gorenje','Hansa']],
 'airconditioners'=>['Кондиционеры','kondicionery','Ремонт кондиционеров',19,['Не охлаждает','Не включается','Протекает','Сильно шумит'],['Диагностика','Обслуживание системы','Ремонт управления','Ремонт системы вентиляции'],['LG','Samsung','Haier','Hisense']],
 'microwaves'=>['Микроволновые печи','mikrovolnovye-pechi','Ремонт микроволновых печей',20,['Не нагревает','Не включается','Не вращается поддон','Не реагирует управление'],['Диагностика','Ремонт системы нагрева','Ремонт привода поддона','Ремонт управления'],['LG','Samsung','Panasonic','Sharp']]];
 if(!isset($packs[$key]))throw new RuntimeException('Неизвестный комплект.');
 [$name,$slug,$title,$n,$faults,$services,$brands]=$packs[$key];
 foreach($d['categories'] as $c)if($c['slug']===$slug)throw new RuntimeException('Такая категория уже есть. Комплект не перезаписывает данные.');
 foreach($d['pages'] as $r)foreach(['draft','published'] as $k)if($r[$k]&&$r[$k]['category']===''&&$r[$k]['slug']===$slug)throw new RuntimeException('Адрес уже занят.');
 $cat=id();$d['categories'][]=['id'=>$cat,'slug'=>$slug,'title'=>$name,'description'=>'Диагностика и ремонт. Условия обслуживания уточняются по телефону.','enabled'=>true];
 $image='/uploads/'.sprintf('%032x',$n).'.webp';$size=getimagesize(ROOT.'/public'.$image);if(!$size)throw new RuntimeException('Иллюстрация комплекта отсутствует.');
 if(!in_array($image,array_column($d['media'],'path'),true))$d['media'][]=['id'=>id(),'path'=>$image,'title'=>$name.' — иллюстрация','width'=>$size[0],'height'=>$size[1],'folder'=>'Стартовый дизайн'];
 $add=function($p)use(&$d,$name){if($p['slug']!=='obzor')$p['seo']=$p['title'].' — '.$name;else $p['seo']=$p['blocks'][0]['title'];$p['description']=$p['seo'].'. Условия, сроки и стоимость уточняются у исполнителя.';checkPath($p,$d,$p['id']);$d['pages'][]=['id'=>$p['id'],'draft'=>$p,'published'=>null,'history'=>[]];};
 $hero=function($t,$text)use($image,$name){$b=block('hero',$t,$text);$b['image']=$image;$b['alt']='Иллюстрация: '.$name;$b['spacing']='large';return $b;};
 $call=fn()=>block('call','Связаться с мастером','Условия, сроки и стоимость уточняются по телефону.');
 $price=block('price','Стоимость работ','Стоимость согласуется до начала работ. Заполните фактические расценки.');
 foreach($services as $t){$pid=id();$d['prices'][]=['id'=>$pid,'category'=>$cat,'title'=>$t,'price'=>'','note'=>''];$price['priceIds'][]=$pid;}
 $catalogBlock=function($type,$title){$b=block($type,$title);$b['catalog']=true;return $b;};
 $cards=$catalogBlock('cards','Услуги');$symptoms=$catalogBlock('faults','Распространённые неисправности');$makers=$catalogBlock('brands','Производители');
 $add(page($name,'obzor',$cat,[$hero($title,'Опишите неисправность и модель техники. Возможность и условия ремонта уточняются у исполнителя.'),$symptoms,$cards,$price,$makers,$call()],true));
 foreach(['uslugi'=>['Услуги',$cards],'neispravnosti'=>['Неисправности',$symptoms],'ceny'=>['Цены',$price],'marki'=>['Производители',$makers]] as $sl=>[$t,$b])$add(page($t,$sl,$cat,[$b,$call()],true));
 foreach(['faults'=>$faults,'cards'=>$services,'brands'=>$brands] as $type=>$rows)foreach($rows as $i=>$t){$text=$type==='faults'?'Для определения причины требуется диагностика.':($type==='cards'?'Условия выполнения работ уточняются до начала ремонта.':'Возможность ремонта конкретной модели уточняется у исполнителя.');$sl=($type==='faults'?'simptom':($type==='cards'?'usluga':'brand')).'-'.($i+1);$p=page($t,$sl,$cat,[$hero($t,$text),$price,$call()]);$add($p);$d['catalog'][]=['id'=>id(),'category'=>$cat,'type'=>$type,'title'=>$t,'text'=>$text,'image'=>$type==='faults'?$image:'','alt'=>$name,'link'=>'','pageId'=>$p['id']];}
 return addCategoryMenu($d,$cat);
}
