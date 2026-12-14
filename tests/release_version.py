"""Final release version and content-backup compatibility (no real data)."""
import pathlib, subprocess
root=pathlib.Path(__file__).resolve().parents[1]
code=r'''require "core.php"; require "restore.php";
if(VERSION!==json_decode(file_get_contents(ROOT.'/INTEGRITY.json'),true,16,JSON_THROW_ON_ERROR)['version']) throw new RuntimeException("Wrong release version");
$d=blankSite();
foreach(["1.0.0-rc1","1.0.0-rc2","1.0.0-rc3","1.0.0-rc4","1.0.0","1.0.1","1.0.2","1.0.3","1.0.4","1.0.5","1.0.6","1.0.7","1.0.8","1.0.9","1.1.0","1.2.0","1.3.0","1.4.0","1.5.0","1.6.0","1.7.0","1.8.0","1.9.0","2.0.0","2.1.0","2.2.0","2.3.0","2.4.0","2.5.0","2.6.0","2.7.0","2.8.0","2.9.0","2.10.0","2.11.0","2.12.0","2.13.0","2.13.1","2.13.2","2.13.3","2.13.4","2.13.5","2.13.6","2.13.7","2.14.0","2.14.1","2.14.2",VERSION] as $v){
 $d["version"]=$v; $r=validateBackup($d);
 if(count($r["pages"])!==37||$r["version"]!==VERSION||array_column($r["pages"],"id")!==array_column($d["pages"],"id")) throw new RuntimeException("Backup compatibility: ".$v);
}
$d["version"]="9.9.9"; $rejected=false;
try{validateBackup($d);}catch(RuntimeException $e){$rejected=true;}
if(!$rejected) throw new RuntimeException("Unknown version accepted");
echo "Final version, RC1-RC4, 1.0.0–".VERSION." backup schema, page IDs, unknown version rejection: OK\n";
'''
subprocess.run(["php","-r",code],cwd=root,check=True)
