"""Launch an isolated editable showcase using only a clean distribution."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
seed=r'''
require "core.php";
install(trim(fgets(STDIN)));
mutate(function($d){
    foreach(['pages','categories','categoryMenus','prices','catalog','media','globalBlocks','templates','trash','redirects'] as $key)$d[$key]=[];
    $d['menu']=null;
    $d['settings']=array_replace($d['settings'],[
        'name'=>'Студия дома','headerNote'=>'Техника под заказ','footerNote'=>'Учебная витрина. Модели и цены вымышлены.',
        'live'=>false,'formsEnabled'=>'yes','retentionDays'=>'1','phone'=>'','theme'=>'green','accent'=>'#126457'
    ]);
    $add=function($title,$slug,$blocks)use(&$d){
        $p=cleanPage(page($title,$slug,'',$blocks,true),$d,id());
        $d['pages'][]=['id'=>$p['id'],'draft'=>$p,'published'=>$p,'history'=>[]];
        return $p['id'];
    };
    $group=id();$items=[];
    foreach([
        [1,'wash-7','Стиральная машина W7','34 900 ₽','Загрузка 7 кг · глубина 46 см · отжим до 1 200 об/мин'],
        [10,'cool-320','Холодильник C320','49 900 ₽','Объём 320 л · ширина 60 см · две камеры'],
        [16,'screen-43','Телевизор S43','28 900 ₽','Диагональ 43 дюйма · разрешение 4K · три входа HDMI']
    ] as [$image,$slug,$title,$price,$info]){
        $path=sprintf('/uploads/%032x.webp',$image);
        $d['media'][]=['id'=>id(),'path'=>$path,'title'=>$title,'alt'=>$title,'folder'=>'Витрина'];
        $items[]=['id'=>id(),'group'=>$group,'slug'=>$slug,'title'=>$title,'sku'=>strtoupper($slug),
            'images'=>[$path],'stock'=>'order','price'=>preg_replace('/[^0-9]/','',$price),
            'text'=>'Менеджер подтвердит дату поставки и стоимость. Для проверки используйте вымышленный номер.',
            'specs'=>str_replace(' · ',"\n",$info),'published'=>true,'popular'=>true];
    }
    $items[0]["variants"]=[["label"=>"Графит","sku"=>"W7-GR","price"=>"35900","old"=>"39900","stock"=>"available"]];
    $add('Витрина','',[block('heading','Техника под заказ','Выберите модель, чтобы посмотреть характеристики и запросить наличие.')]);
    $d['products']=productClean(['enabled'=>true,'groups'=>[['id'=>$group,'title'=>'Техника для дома','slug'=>'home']],'items'=>$items],$d);
    return $d;
});
'''
parser=argparse.ArgumentParser(description='Временная витрина на чистой копии CMS')
parser.add_argument('--port',type=int,default=8091)
args=parser.parse_args()
if not 1024<=args.port<=65535:
    parser.error('Выберите порт от 1024 до 65535')
if any(p.name not in {'.gitkeep','.htaccess'} for p in (root/'storage').iterdir()):
    parser.error('Распакуйте чистый архив в отдельную папку для демонстрации.')
env=os.environ.copy()
env.pop('SERVICE_CMS_STORAGE',None)
with tempfile.TemporaryDirectory(prefix='cms-showcase-') as tmp:
    site=Path(tmp)/'demo'
    shutil.copytree(root,site,ignore=shutil.ignore_patterns('storage','vendor','__pycache__','.git'))
    (site/'storage').mkdir(mode=0o700)
    shutil.copy2(root/'storage'/'.htaccess',site/'storage'/'.htaccess')
    password=secrets.token_urlsafe(20)
    subprocess.run(['php','-r',seed],cwd=site,env=env,input=password+'\n',text=True,check=True)
    addr=f'127.0.0.1:{args.port}'
    print(f'Витрина http://{addr}/\nПанель http://{addr}/admin\nЛогин owner\nПароль этой демоверсии {password}',flush=True)
    print('Только вымышленные данные. Ctrl+C остановит сервер и удалит временную копию.',flush=True)
    try:
        subprocess.run(['php','-S',addr,'-t','public','router.php'],cwd=site,env=env,check=True)
    except KeyboardInterrupt:
        pass
