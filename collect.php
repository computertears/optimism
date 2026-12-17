<?php
declare(strict_types=1);
// PHP 8.2+, PDO MySQL or SQLite. Keep configuration one level ABOVE the web root.
ini_set('display_errors','0');
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'");
header('X-Content-Type-Options: nosniff');
function stop(int $status): never { http_response_code($status); exit; }
set_exception_handler(function(Throwable $e){stop(503);});
$config=require dirname(__DIR__).'/study-private.php';
$local=PHP_SAPI==='cli-server' && $_SERVER['REMOTE_ADDR']==='127.0.0.1';
if (!$local && ($_SERVER['HTTPS']??'')!=='on') stop(403);
$origin=$_SERVER['HTTP_ORIGIN']??'';
$method=$_SERVER['REQUEST_METHOD'];
$action=$_GET['action']??'';
function database(): PDO {
    global $config;
    $db=new PDO($config['dsn'],$config['user'],$config['pass'],[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
    $db->exec("CREATE TABLE IF NOT EXISTS responses (id CHAR(64) PRIMARY KEY, created CHAR(20) NOT NULL, payload MEDIUMTEXT NOT NULL)");
    return $db;
}
function checked($x): void {if(!$x)stop(422);}
function validText($v,$limit):bool {
    return is_string($v) && trim($v)!=='' && !str_contains($v,chr(0)) && preg_match('/^.{1,'.$limit.'}$/usD',$v)===1;
}
function number($s,$lo,$hi):bool {
    return is_string($s) && ctype_digit($s) && strlen($s)<=3 && (int)$s>=$lo && (int)$s<=$hi;
}
if ($action==='submit'){
    if (!$config['enabled'] || $origin!==$config['pages'])stop(403);
    header('Access-Control-Allow-Origin: '.$config['pages']);
    header('Vary: Origin');
    header('Access-Control-Allow-Methods: POST, OPTIONS');
    header('Access-Control-Allow-Headers: Content-Type');
    if($method==='OPTIONS')stop(204);
    if($method!=='POST' || explode(';',$_SERVER['CONTENT_TYPE']??'')[0]!=='application/json')stop(415);
    if((int)($_SERVER['CONTENT_LENGTH']??0)>160000)stop(413);
    $p=json_decode(file_get_contents('php://input',false,null,0,160001),true,8);
    checked(is_array($p) && count($p)===4 && ($p['consent']??'')===$config['version'] && preg_match('/^[a-f0-9]{32}$/D',$p['id']??''));
    $f=$p['profile']??null; $a=$p['answers']??null;
    checked(is_array($f) && count($f)===7 && is_array($a) && count($a)===196);
    checked(number($f['age']??null,18,110) && number($f['child_count']??null,0,99) && validText($f['direction']??null,120));
    foreach(['course'=>['Б4','С4','С5','С6','М1','М2'],'gender'=>['М','Ж'],
        'family'=>['В браке','В отношениях, без брака','Не в браке и не в отношениях'],
        'work'=>['Не работаю','Работаю по специальности','Работаю не по специальности','Работаю частично по специальности']] as $k=>$opts)
        checked(in_array($f[$k]??null,$opts,true));
    foreach([1,34,12,84,10,6,30,1,18] as $i=>$count){
        for($j=1;$j<=$count;$j++){
            $v=$a["q{$i}_$j"]??null;
            checked(is_string($v));
            if($i===0){$colors=str_split($v);sort($colors,SORT_STRING);checked(implode('',$colors)==='01234567');}
            elseif($i===2)checked(validText($v,1200));
            else checked(number($v,$i===7?55:1,[0,5,0,6,5,6,7,145,5][$i]));
        }
    }
    $id=hash('sha256',$p['id']);
    unset($p['id']);ksort($p['answers']);ksort($p['profile']);
    $payload=json_encode($p,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);
    $db=database();
    try{$db->prepare('INSERT INTO responses VALUES(?,?,?)')->execute([$id,gmdate('Y-m-d\TH:i:s\Z'),$payload]);}
    catch(PDOException $e){
        if($e->getCode()!=='23000')throw $e;
        $q=$db->prepare('SELECT payload FROM responses WHERE id=?');$q->execute([$id]);
        if($q->fetchColumn()!==$payload)stop(409);
    }
    header('Content-Type: application/json');echo '{"saved":true}';exit;
}
if (!in_array($method,['POST','GET'],true))stop(405);
session_name('study_lab');
ini_set('session.use_strict_mode','1');
session_set_cookie_params(['secure'=>!$local,'httponly'=>true,'samesite'=>'Strict','path'=>'/']);
session_start();
$_SESSION['csrf']??=bin2hex(random_bytes(24));
$token=$_SESSION['csrf'];
$auth=($_SESSION['until']??0)>time() && ($_SESSION['key']??'')===hash('sha256',$config['admin']);
$error='';
if($method==='POST'){
    if(!hash_equals($token,$_POST['csrf']??''))stop(403);
    if(isset($_POST['logout'])){session_destroy();header('Location: collect.php');exit;}
    if(password_verify($_POST['password']??'',$config['admin'])){
        session_regenerate_id(true);
        $_SESSION=['csrf'=>bin2hex(random_bytes(24)),'until'=>time()+1800,'key'=>hash('sha256',$config['admin'])];
        header('Location: collect.php');exit;
    }
    sleep(1);$error='Ошибка входа';
}
if($action==='csv'){
    if(!$auth)stop(403);
    $rows=database()->query('SELECT * FROM responses ORDER BY created');
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename=responses.csv');
    $out=fopen('php://output','wb');fwrite($out,"\xef\xbb\xbf");
    $first=true;
    foreach($rows as $row){
        $p=json_decode($row['payload'],true);
        $data=['id'=>$row['id'],'finished'=>$row['created'],'consent'=>$p['consent']]+$p['profile']+$p['answers'];
        if($first){fputcsv($out,array_keys($data),';','"','');$first=false;}
        fputcsv($out,array_map(fn($v)=>preg_match('/^\s*[=+@-]/u',$v)?"'".$v:$v,$data),';','"','');
    }
    exit;
}
if($action!=='')stop(404);
if($auth){$db=database();$count=$db->query('SELECT COUNT(*) FROM responses')->fetchColumn();}
?>
<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Кабинет исследователя</title>
<style>body{background:#f7f5ef;color:#183d39;font:17px/1.6 system-ui;margin:8vh auto;padding:1rem;max-width:640px}main{background:white;padding:6%;border-radius:24px}h1{font:normal clamp(26px,5vw,39px) Georgia}input,button,a{display:block;font:inherit;padding:.65rem 1rem;margin:1rem 0;border-radius:12px;border:1px solid #386a62;max-width:100%;box-sizing:border-box}button,a{background:#236359;color:white;text-decoration:none;cursor:pointer;width:fit-content}li{padding:.5rem;border-bottom:1px solid #ddd}</style>
<main><h1>Кабинет исследователя</h1>
<form method="post"><input type="hidden" name="csrf" value="<?=$token?>">
<?php if(!$auth): ?>
<label>Пароль<input required type="password" name="password" autocomplete="current-password"></label><button>Войти</button><?=$error?>
<?php else: ?>
<p>Завершённых анкет <strong><?=$count?></strong></p>
<?php if($count): ?><a href="?action=csv">Скачать ответы в CSV</a><h2>Последние 20 анкет</h2><ol>
<?php foreach($db->query('SELECT id, created FROM responses ORDER BY created DESC LIMIT 20') as $row): ?>
<li><?=htmlspecialchars(substr($row['id'],0,10).' · '.$row['created'])?></li>
<?php endforeach; ?></ol><?php endif; ?>
<p>Время указано в UTC. Сеанс действует 30 минут.</p><button name="logout">Выйти</button>
<?php endif; ?></form></main></html>
