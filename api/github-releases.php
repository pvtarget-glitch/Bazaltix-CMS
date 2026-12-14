<?php
declare(strict_types=1);
const BAZALTIX_REPO='pvtarget-glitch/Bazaltix-CMS';
const BAZALTIX_RELEASES='https://github.com/'.BAZALTIX_REPO.'/releases/';
function githubEnabled():bool
{
    return getenv('BAZALTIX_GITHUB_UPDATES')==='1';
}
function githubURLAllowed(string $url):bool
{
    if(strlen($url)>8192||preg_match('/[\x00-\x20\x7f\\\\]/',$url))return false;
    $parts=parse_url($url);
    if(!$parts||($parts['scheme']??'')!=='https'||array_intersect(['user','pass','port','fragment'],array_keys($parts)))return false;
    $host=$parts['host']??'';
    $path=$parts['path']??'';
    if($host==='github.com')return str_starts_with($url,BAZALTIX_RELEASES)&&!str_contains($path,'..')&&!str_contains($path,'%');
    return in_array($host,['release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com'],true);
}
function githubRead(string $url,int $limit):string
{
    $deadline=microtime(true)+($limit>32768?40:12);
    for($i=0;$i<=4;$i++){
        deployCheck(githubURLAllowed($url)&&microtime(true)<$deadline,'Проверьте адрес релиза GitHub.');
        $ctx=stream_context_create(['http'=>['timeout'=>min(10,$deadline-microtime(true)),'follow_location'=>0,'max_redirects'=>0,'ignore_errors'=>true,
            'header'=>"User-Agent: Bazaltix-CMS/".VERSION."\r\nAccept: application/octet-stream\r\nConnection: close\r\n"],
            'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
        $fp=@fopen($url,'rb',false,$ctx);
        deployCheck(is_resource($fp),'GitHub недоступен. Проверьте HTTPS и allow_url_fopen.');
        try{
            $headers=stream_get_meta_data($fp)['wrapper_data']??[];
            $status=(int)(explode(' ',$headers[0]??'')[1]??0);
            if(in_array($status,[301,302,303,307,308],true)){
                $location='';
                foreach($headers as $line)if(stripos($line,'Location:')===0)$location=trim(substr($line,9));
                $url=str_starts_with($location,'/'.BAZALTIX_REPO.'/releases/')?'https://github.com'.$location:$location;
                continue;
            }
            deployCheck($status===200,'Нет опубликованного файла релиза на GitHub.');
            $raw='';
            while(!feof($fp)){
                $chunk=@fread($fp,65536);
                deployCheck($chunk!==false&&($chunk!==''||feof($fp))&&microtime(true)<$deadline&&strlen($raw)+strlen($chunk)<=$limit,'Проверьте размер и доступность файла релиза.');
                $raw.=$chunk;
            }
            return $raw;
        }finally{fclose($fp);}
    }
    throw new RuntimeException('Слишком много перенаправлений GitHub.');
}
function githubRequestHash():?string
{
    if(isset($_FILES['release'])||!githubEnabled())return null;
    $input=jsonInput();
    deployCheck(($input['source']??null)==='github'&&is_string($input['sha256']??null)&&preg_match('/^[a-f0-9]{64}$/D',$input['sha256'])===1,'Обновите список выпусков.');
    return $input['sha256'];
}
// Return a request-scoped handle. Closing the handle also removes its temporary file.
function githubArchive(array $channel)
{
    $version=$channel['version'];
    $url=BAZALTIX_RELEASES.'download/v'.$version.'/bazaltix-cms-v'.$version.'.zip';
    $raw=githubRead($url,RELEASE_MAX_BYTES);
    $fp=tmpfile();
    deployCheck($fp!==false&&fwrite($fp,$raw)===strlen($raw)&&fflush($fp),'Не удалось подготовить ZIP.');
    return $fp;
}
