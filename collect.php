<?php
declare(strict_types=1);
// PHP 8.2+, PDO MySQL or SQLite. Keep configuration one level ABOVE the web root.
ini_set('display_errors','0');
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
header("Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'");
header('X-Content-Type-Options: nosniff');
function stop(int $status) { http_response_code($status); exit; }
set_exception_handler(function(Throwable $e){stop(503);});
define('STUDY_APP',true);
$config=require dirname(__DIR__).'/study-private.php';
$local=PHP_SAPI==='cli-server' && $_SERVER['REMOTE_ADDR']==='127.0.0.1';
if (!$local && ($_SERVER['HTTPS']??'')!=='on') { if ($_SERVER['REQUEST_METHOD']==='GET'){stop(403);} stop(403); }
$origin=$_SERVER['HTTP_ORIGIN']??'';
$method=$_SERVER['REQUEST_METHOD'];
$action=$_GET['action']??'';
function database(): PDO {
    global $config;
    $db=new PDO($config['dsn'],$config['user'],$config['pass'],[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
    $db->exec("CREATE TABLE IF NOT EXISTS responses (id CHAR(64) PRIMARY KEY, created CHAR(20) NOT NULL, payload MEDIUMTEXT NOT NULL)");
    $db->exec("CREATE TABLE IF NOT EXISTS study_events (pid CHAR(64), seq INT, stamp BIGINT, step INT, item INT, kind VARCHAR(12), times_json TEXT, PRIMARY KEY(pid,seq))");
    $db->exec("CREATE TABLE IF NOT EXISTS study_codes (pid CHAR(64), expert CHAR(1), content MEDIUMTEXT, PRIMARY KEY(pid,expert))");
    return $db;
}
function checked($x): void {if(!$x)stop(422);}
function validText($v,$limit):bool {
    return is_string($v) && trim($v)!=='' && !str_contains($v,chr(0)) && preg_match('/^.{1,'.$limit.'}$/usD',$v)===1;
}
function number($s,$lo,$hi):bool {
    return is_string($s) && ctype_digit($s) && strlen($s)<=3 && (int)$s>=$lo && (int)$s<=$hi;
}
function durationList($x){
    checked(is_array($x)&&array_is_list($x)&&count($x)===8);
    foreach($x as $n)checked(is_int($n)&&$n>=0&&$n<=31536000);
}
if (in_array($action,['submit','event'],true)){
    if (!$config['enabled'] || $origin!==$config['pages'])stop(403);
    header('Access-Control-Allow-Origin: '.$config['pages']);
    header('Vary: Origin');
    header('Access-Control-Allow-Methods: POST, OPTIONS');
    header('Access-Control-Allow-Headers: Content-Type');
    if($method==='OPTIONS')stop(204);
    if($method!=='POST' || explode(';',$_SERVER['CONTENT_TYPE']??'')[0]!==($action==='event'?'text/plain':'application/json'))stop(415);
    if((int)($_SERVER['CONTENT_LENGTH']??0)>160000)stop(413);
    $p=json_decode(file_get_contents('php://input',false,null,0,160001),true,8);
    checked(is_array($p) && is_string($p['id']??null) && preg_match('/^[a-f0-9]{32}$/D',$p['id']));
    $legacy=($p['consent']??'')==='live1' && $config['version']==='live1';
    checked($legacy || ($p['consent']??'')==='study2');
    if($action==='event'){
        checked(!$legacy && count($p)===7);
        foreach(['step','item','seq'] as $k)checked(is_int($p[$k]??null));
        checked($p['seq']>0 && $p['seq']<=100000 && $p['step']>=1 && $p['step']<=8 && $p['item']>=1 && $p['item']<=[0,34,12,84,10,6,30,1,18][$p['step']]);
        checked(in_array($p['kind']??'',['enter','active','pause','hidden','resume','leave','finish'],true));
        durationList($p['times']??null);
        try{database()->prepare('INSERT INTO study_events VALUES(?,?,?,?,?,?,?)')->execute([hash('sha256',$p['id']),$p['seq'],time(),$p['step'],$p['item'],$p['kind'],json_encode($p['times'])]);}
        catch(PDOException $e){if($e->getCode()!=='23000')throw $e;}
        stop(204);
    }
    checked(count($p)===4 || (!$legacy && count($p)===5 && isset($p['times'])));
    if(isset($p['times']))durationList($p['times']);
    $f=$p['profile']??null; $a=$p['answers']??null;
    checked(is_array($f) && count($f)===7 && is_array($a) && count($a)===($legacy?196:195));
    checked(number($f['age']??null,18,110) && number($f['child_count']??null,0,99) && validText($f['direction']??null,120));
    foreach(['course'=>['Б4','С4','С5','С6','М1','М2'],'gender'=>['М','Ж'],
        'family'=>['В браке','В отношениях, без брака','Не в браке и не в отношениях'],
        'work'=>['Не работаю','Работаю по специальности','Работаю не по специальности','Работаю частично по специальности']] as $k=>$opts)
        checked(in_array($f[$k]??null,$opts,true));
    foreach([1,34,12,84,10,6,30,1,18] as $i=>$count){
        if(!$i&&!$legacy)continue;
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
$expert=($_GET['role']??'')==='expert';
$home='collect.php'.($expert?'?role=expert':'');
$keys=is_file(dirname(__DIR__).'/study-experts.php')?require dirname(__DIR__).'/study-experts.php':[];
$role=$_SESSION['role']??'';
function currentKey($role){
    global $config,$keys;
    return $role==='research'?hash('sha256',$config['admin']):($keys[$role]??'');
}
$auth=($_SESSION['until']??0)>time() && currentKey($role)!=='' && hash_equals(currentKey($role),$_SESSION['key']??'') && ($expert?in_array($role,['A','B','C'],true):$role==='research');
$error='';
function redirectTo($url){header('Location: '.$url,true,303);exit;}
function esc($s){return htmlspecialchars((string)$s,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');}
if($method==='POST'){
    if(!hash_equals($token,$_POST['csrf']??''))stop(403);
    if(isset($_POST['logout'])){session_destroy();redirectTo($home);}
    if(isset($_POST['password'])){
        $pw=$_POST['password'];
        $account='';
        if($expert){
            foreach(['A','B','C'] as $name)
                if(isset($keys[$name]) && hash_equals($keys[$name],hash('sha256',$pw)))$account=$name;
        }elseif(password_verify($pw,$config['admin']))$account='research';
        if($account){
            session_regenerate_id(true);
            $_SESSION=['csrf'=>bin2hex(random_bytes(24)),'until'=>time()+1800,'role'=>$account,'key'=>currentKey($account)];
            redirectTo($home);
        }
        sleep(1);$error='Не удалось войти. Проверьте пароль и выбранный кабинет.';
    }elseif(!$auth)stop(403);
}
$title=$expert?'Кабинет эксперта':'Кабинет исследователя';
function pageHead(){
    global $title,$token,$auth;
    ?><!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title><?=$title?></title><style>
    *{box-sizing:border-box}body{margin:4vw auto;padding:0 4vw;max-width:1440px;background:#faf8f1;color:#193e37;font:16px/1.55 system-ui}
    h1,h2,h3{font:normal clamp(30px,4vw,48px)/1.1 Georgia}h2{font-size:30px}h3{font-size:23px}
    article,details,section{background:white;border-radius:20px;padding:20px;margin:18px 0;overflow:auto}
    summary{cursor:pointer;font-weight:600}a{color:#17665a;text-underline-offset:4px}nav,header,.row{display:flex;flex-wrap:wrap;gap:14px;align-items:center}header{justify-content:space-between}
    button,input,select,textarea{font:inherit;padding:10px;border:1px solid #aac2b9;border-radius:9px;max-width:100%}button{background:#14574c;color:white;border:0;padding:12px 24px;cursor:pointer}
    label{display:grid;gap:5px;margin:10px 0}table{border-collapse:separate;border-spacing:0;font-variant-numeric:tabular-nums;font-size:14px;width:100%}
    td,th{padding:9px;border-bottom:1px solid #dae6df;text-align:left;min-width:94px;max-width:450px;overflow-wrap:anywhere;white-space:pre-wrap}
    tr:nth-child(even){background:#f5f8f5}th{position:sticky;top:0;background:#e6efe8;z-index:1}td:first-child,th:first-child{position:sticky;left:0;background:#edf3ee;min-width:135px}th:first-child{z-index:2}
    .scroll{max-height:65vh;overflow:auto}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:16px}
    blockquote{margin:10px 0;padding:14px;background:#fff5e7;white-space:pre-wrap;overflow-wrap:anywhere}progress{accent-color:#287364;width:100%}strong{color:#94442e}
    .save{position:sticky;bottom:0;background:#faf8f1;padding:12px 0}small{display:block;color:#42645b}
    @media print{header form,button,nav{display:none}.scroll{max-height:none}}
    </style><header><h1><?=$title?></h1>
    <?php if($auth):?><form method="post"><input type="hidden" name="csrf" value="<?=$token?>"><button name="logout">Выйти</button></form><?php endif;?></header><?php
}
if(!$auth){
    if($action!=='')stop(403);
    pageHead();?>
    <article style="max-width:440px"><form method="post"><input type="hidden" name="csrf" value="<?=$token?>">
    <label>Пароль<input type="password" name="password" required autocomplete="current-password"></label>
    <p role="alert"><?=$error?></p><button>Войти</button></form></article>
    <a href="<?=$expert?'collect.php':'?role=expert'?>"><?=$expert?'Кабинет исследователя':'Кабинет эксперта'?></a><?php exit;
}
$_SESSION['until']=time()+1800;
$db=database();
$meta=json_decode(file_get_contents(__DIR__.'/scales.json'),true,12,JSON_THROW_ON_ERROR);
$fields=['group'=>'Группа мотивов','tone'=>'Окраска','severity'=>'Выраженность проблемы','emotion'=>'Эмоциональность речи','defense'=>'Возможная защита и основания','conflict'=>'Несоответствия','note'=>'Комментарий'];
if(!$expert){require __DIR__.'/research.php';exit;}
if($action!=='')stop(403);
$list=$db->prepare("SELECT r.id,r.payload,c.content FROM responses r LEFT JOIN study_codes c ON c.pid=r.id AND c.expert=? ORDER BY r.created,r.id");
$list->execute([$role]);
$queue=[];
foreach($list as $r){
    if((json_decode($r['payload'],true)['consent']??'')!=='study2')continue;
    $ref=substr(hash_hmac('sha256',$r['id'],$keys[$role]),0,16);
    $queue[$ref]=[$r['id'],json_decode($r['content']??'{}',true)];
}
$ref=$_GET['ref']??'';
if($ref!==''&&!isset($queue[$ref]))stop(404);
if($ref!==''){
    [$pid,$codes]=$queue[$ref];
    if($method==='POST'){
        $new=[];
        foreach($fields as $k=>$label)for($i=1;$i<=12;$i++){
            $v=trim($_POST[$k.$i]??'');
            if($v==='')continue;
            checked(validText($v,1000));
            if(in_array($k,['tone','severity']))checked(in_array($v,array_map('strval',range($k==='tone'?-3:0,$k==='tone'?3:6)),true));
            $new[$k.$i]=$v;
        }
        $db->beginTransaction();
        $db->prepare('DELETE FROM study_codes WHERE pid=? AND expert=?')->execute([$pid,$role]);
        $db->prepare('INSERT INTO study_codes VALUES(?,?,?)')->execute([$pid,$role,json_encode($new,JSON_UNESCAPED_UNICODE)]);
        $db->commit();
        redirectTo($home.'&ref='.$ref.'&saved=1');
    }
}
pageHead();
echo '<p>Эксперт '.$role.' · <a href="'.$home.'">Все работы</a></p>';
if($ref===''){
    if(!$queue)echo '<article>Пока нет отправленных анкет.</article>';
    foreach($queue as $key=>[$pid,$c]){
        $done=0;
        for($i=1;$i<=12;$i++)if(isset($c['tone'.$i],$c['severity'.$i],$c['group'.$i]))$done++;
        echo '<article><a href="?role=expert&amp;ref='.$key.'">Работа '.substr((string)$key,0,8).'</a> · Основные поля заполнены для '.$done.' из 12 фраз</article>';
    }
    exit;
}
$q=$db->prepare('SELECT payload FROM responses WHERE id=?');$q->execute([$pid]);
$a=json_decode($q->fetchColumn(),true)['answers'];
?>
<h2>Работа <?=esc(substr($ref,0,8))?></h2>
<p>Оценивайте текст по согласованному кодировочному руководству. Окраска от −3 (отрицательная) до +3 (положительная), 0 означает нейтральную. Выраженность проблемы от 0 (не наблюдается) до 6 (максимальная). Если данных недостаточно, оставьте поле пустым. Для гипотез укажите основание в тексте.</p>
<?php if(isset($_GET['saved']))echo '<strong>Оценки сохранены.</strong>';?>
<form method="post"><input type="hidden" name="csrf" value="<?=$token?>">
<?php for($i=1;$i<=12;$i++):?>
<article><h3><?=$i?>. <?=esc($meta['questions'][2][$i-1])?></h3><blockquote><?=esc($a["q2_$i"])?></blockquote><div class="grid">
<?php foreach($fields as $k=>$label):$name=$k.$i;$v=$codes[$name]??'';?>
<label><?=$label?>
<?php if($k==='tone'||$k==='severity'):?>
<select name="<?=$name?>"><option value="">Не оценено</option>
<?php foreach(($k==='tone'?range(-3,3):range(0,6)) as $n):?><option <?=$v===(string)$n?'selected':''?>><?=$n?></option><?php endforeach;?></select>
<?php else:?><textarea maxlength="1000" name="<?=$name?>"><?=esc($v)?></textarea><?php endif;?></label>
<?php endforeach;?></div></article><?php endfor;?>
<div class="save"><button>Сохранить оценки</button> Можно сохранить часть работы и вернуться позже.</div></form>

