<?php
declare(strict_types=1);
if(!defined('STUDY_APP')||!$auth||$role!=='research'){http_response_code(403);exit;}
function avg($v){return count($v)?array_sum($v)/count($v):null;}
function median($v){
    sort($v,SORT_NUMERIC);$n=count($v);
    return $n?($v[intdiv($n,2)]+$v[intdiv($n-1,2)])/2:null;
}
function variance($v){
    $m=avg($v);$s=0;
    foreach($v as $x)$s+=($x-$m)**2;
    return count($v)>1?$s/(count($v)-1):null;
}
function fmt($v){return $v===null?'—':(is_float($v)?round($v,3):$v);}
function corr($a,$b){
    if(count($a)<3||!variance($a)||!variance($b))return null;
    $x=avg($a);$y=avg($b);$sum=0;
    foreach($a as $i=>$v)$sum+=($v-$x)*($b[$i]-$y);
    return $sum/(count($a)-1)/sqrt(variance($a)*variance($b));
}
function ranks($a){
    $sorted=$a;sort($sorted,SORT_NUMERIC);$lookup=[];
    foreach($sorted as $i=>$v)$lookup[(string)$v][]=$i+1;
    return array_map(fn($v)=>avg($lookup[(string)$v]),$a);
}
function download($name,$rows){
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename='.$name.'.csv');
    $f=fopen('php://output','wb');fwrite($f,chr(239).chr(187).chr(191));
    if($rows)fputcsv($f,array_keys(reset($rows)),';','"','');
    foreach($rows as $r)fputcsv($f,array_map(fn($v)=>is_string($v)&&preg_match('/^[\s\p{Z}\p{Cf}]*[=+@-]/u',$v)?"'".$v:$v,$r),';','"','');
    exit;
}
function grid($label,$rows,$name=''){
    global $version;
    echo '<details><summary>'.esc($label).' · '.count($rows).'</summary>';
    if($name&&$rows)echo '<p><a href="?version='.$version.'&amp;action='.$name.'">Скачать CSV</a></p>';
    if($rows){
        echo '<div class="scroll"><table><thead><tr>';
        foreach(array_keys(reset($rows)) as $k)echo '<th>'.esc($k).'</th>';
        echo '</tr></thead><tbody>';
        foreach($rows as $row){
            echo '<tr>';
            foreach($row as $k=>$v){
                $value=esc(fmt($v));
                if($k==='id')$value='<a href="?version='.$version.'&amp;id='.esc($v).'">'.esc(substr($v,0,12)).'</a>';
                echo '<td>'.$value.'</td>';
            }
            echo '</tr>';
        }
        echo '</tbody></table></div>';
    }else echo '<p>Пока нет данных.</p>';
    echo '</details>';
}
function bar($label,$n,$total){
    echo '<div>'.esc($label).' · '.$n.' из '.$total.'<progress value="'.$n.'" max="'.max(1,$total).'"></progress></div>';
}
$version=($_GET['version']??'')==='live1'?'live1':'study2';
$raw=$scores=$keysTable=$observed=$totals=$issues=$durations=$courses=$profiles=[];
$labels=array_slice($meta['titles'],1,8,true);
$scales=$meta['scales'];
foreach($scales as $name=>[$i,$nums,$meaning,$mean]){
    $keysTable[]=['Шкала'=>$name,'Раздел'=>$labels[$i],'Пункты'=>implode(', ',$nums),'Расчёт'=>($mean?'Среднее':'Сумма').($i===4?' после сдвига на −1':''),'Смысл'=>'Больше '.$meaning];
}
$keysTable[]=['Шкала'=>'Самооценка интеллекта','Раздел'=>$labels[7],'Пункты'=>'1','Расчёт'=>'Прямой ответ','Смысл'=>'Самооценка, не измерение IQ'];
foreach($db->query('SELECT * FROM responses ORDER BY created') as $r){
    $id=$r['id'];$p=json_decode($r['payload'],true);
    if($p['consent']!==$version)continue;
    $a=$p['answers'];$profile=$p['profile'];ksort($profile);ksort($a,SORT_NATURAL);
    $profiles[$id]=$profile;
    $raw[$id]=['id'=>$id,'finished'=>$r['created'],'consent'=>$version]+$profile+$a;
    $courses[$profile['course']]=($courses[$profile['course']]??0)+1;
    $scores[$id]=['id'=>$id];
    foreach($scales as $name=>[$i,$nums,$meaning,$mean]){
        $values=[];
        foreach($nums as $j){
            $v=(int)$a['q'.$i.'_'.abs($j)];
            $values[]=($j<0?$meta['maximum'][$i]+1-$v:$v)-($i===4?1:0);
        }
        $observed[$name][]=$values;
        $totals[$name][]=array_sum($values);
        $scores[$id][$name]=$mean?avg($values):array_sum($values);
    }
    $scores[$id]['Самооценка интеллекта']=(int)$a['q7_1'];
    if(isset($p['times']))$durations[$id]=$p['times'];
    foreach([1,3,6,8] as $i){
        $vals=[];
        foreach($meta['questions'][$i] as $j=>$text)$vals[]=$a['q'.$i.'_'.($j+1)];
        if(count(array_unique($vals))===1)$issues[]=['id'=>$id,'Проверить'=>'Один вариант во всём разделе «'.$labels[$i].'»'];
    }
    if(count(array_unique(array_map('trim',array_slice($a,$version==='live1'?35:34,12))))<4)$issues[]=['id'=>$id,'Проверить'=>'Менее четырёх разных продолжений фраз'];
}
$n=count($raw);
$timeline=$last=$history=$reach=$stale=$minutes=$journeys=$pauses=[];
$events=['enter'=>'Вход','active'=>'Работа','pause'=>'Пауза','hidden'=>'Вкладка скрыта','resume'=>'Возврат','leave'=>'Переход','finish'=>'Отчёт'];
if($version==='study2'){
    foreach($db->query('SELECT * FROM study_events ORDER BY pid,seq') as $e){
        $id=$e['pid'];$step=$e['step'];$kind=$e['kind'];
        $last[$id]=$e;$reach[$step][$id]=true;
        if(in_array($kind,['pause','hidden']))$pauses[$step][$id]=true;
        $history[$id]??=$e['stamp'];
        $timeline[]=['id'=>$id,'UTC'=>gmdate('Y-m-d H:i:s',(int)$e['stamp']),'Событие'=>$events[$kind],'Раздел'=>$labels[$step],'Пункт'=>$e['item'],'Накоплено, с'=>array_sum(json_decode($e['times_json'],true))];
    }
}
foreach(array_unique(array_merge(array_keys($last),array_keys($raw))) as $id){
    $e=$last[$id]??null;
    $times=$durations[$id]??($e?json_decode($e['times_json'],true):null);
    $sent=isset($raw[$id]);
    $status=$sent?'Отправлена':($e['kind']==='finish'?'Отчёт без отправки':$events[$e['kind']]);
    if(!$sent&&$e['kind']!=='finish'&&time()-$e['stamp']>86400){
        $status='Нет событий более суток';$stale[$e['step']][$id]=true;
    }
    if($sent&&isset($durations[$id]))$minutes[]=array_sum($durations[$id])/60;
    $row=['id'=>$id,'Статус'=>$status,'Первое событие UTC'=>$e?gmdate('Y-m-d H:i:s',(int)$history[$id]):null,'Последнее событие UTC'=>$e?gmdate('Y-m-d H:i:s',(int)$e['stamp']):null,'Отправка UTC'=>$raw[$id]['finished']??null,'Раздел'=>$e?$labels[$e['step']]:null,'Пункт'=>$e['item']??null,'Минуты'=>$times?array_sum($times)/60:null];
    foreach($labels as $i=>$label)$row[$label.' (с)']=$times[$i-1]??null;
    $journeys[$id]=$row;
}
$codes=$ratings=$agreement=$disagree=[];
foreach($db->query('SELECT * FROM study_codes') as $r){
    $id=$r['pid'];if(!isset($raw[$id]))continue;
    $c=json_decode($r['content'],true);
    for($i=1;$i<=12;$i++){
        $line=['id'=>$id,'Фраза'=>$i,'Эксперт'=>$r['expert']];
        foreach($fields as $k=>$label){
            $v=$c[$k.$i]??null;
            if($v!==null&&in_array($k,['tone','severity']))$v=(int)$v;
            $line[$label]=$v;
            $ratings[$id][$i][$k][$r['expert']]=$v;
        }
        $codes[]=$line;
    }
}
foreach(['group','tone','severity'] as $k)foreach(['AB','AC','BC'] as $pair){
    $x=$y=[];$loss=$matches=0;
    $dist=fn($u,$v)=>$k==='group'?(int)((string)$u!==(string)$v):($u-$v)**2;
    foreach($ratings as $id=>$list)foreach($list as $i=>$entry){
        $u=$entry[$k][$pair[0]]??null;$v=$entry[$k][$pair[1]]??null;
        if($u===null||$v===null)continue;
        $x[]=$u;$y[]=$v;$loss+=$dist($u,$v);$matches+=(int)($u===$v);
        if($u!==$v)$disagree[]=['id'=>$id,'Фраза'=>$i,'Показатель'=>$fields[$k],'Пара'=>$pair,'Первый'=>$u,'Второй'=>$v];
    }
    $m=count($x);$expected=0;
    foreach(array_count_values($x) as $u=>$f)foreach(array_count_values($y) as $v=>$g)$expected+=$dist($u,$v)*$f*$g;
    $agreement[]=['Пара'=>$pair,'Показатель'=>$fields[$k],'Пар фраз'=>$m,'Совпало, %'=>$m?100*$matches/$m:null,'κ'=>$expected?1-$loss*$m/$expected:null];
}
$summary=$pairs=$notes=$columns=[];
if($n){
    foreach(array_slice(array_keys(reset($scores)),1) as $name){
        $x=$columns[$name]=array_column($scores,$name);
        $alpha=null;$var=variance($x);
        if(isset($observed[$name])&&variance($totals[$name])>0){
            $k=count($observed[$name][0]);$sum=0;
            for($i=0;$i<$k;$i++)$sum+=variance(array_column($observed[$name],$i));
            $alpha=$k/($k-1)*(1-$sum/variance($totals[$name]));
        }
        $summary[]=['Показатель'=>$name,'N'=>$n,'Среднее'=>avg($x),'Медиана'=>median($x),'SD'=>$var===null?null:sqrt($var),'Мин.'=>min($x),'Макс.'=>max($x),'α'=>$alpha];
        if($n>=3&&$var==0)$notes[]='Нет разброса по показателю «'.$name.'». Корреляция не определена.';
        if($alpha!==null&&$alpha<0)$notes[]='Отрицательная α для «'.$name.'». Сверьте обратные пункты и состав шкалы.';
    }
    $names=array_keys($columns);
    foreach($names as $i=>$a)foreach(array_slice($names,$i+1) as $b){
        $x=$columns[$a];$y=$columns[$b];
        $r=corr($x,$y);$rho=corr(ranks($x),ranks($y));
        $overlap=isset($scales[$a],$scales[$b])&&$scales[$a][0]===$scales[$b][0]&&array_intersect(array_map('abs',$scales[$a][1]),array_map('abs',$scales[$b][1]));
        $pairs[]=['Шкала 1'=>$a,'Шкала 2'=>$b,'N'=>$n,'r Пирсона'=>$r,'ρ Спирмена'=>$rho,'Общие пункты'=>$overlap?'Да':'Нет'];
        if($n>=10&&$r!==null&&abs($r-$rho)>.25)$notes[]='Коэффициенты заметно расходятся для «'.$a.'» и «'.$b.'». Посмотрите на выбросы и форму связи.';
    }
}
$exports=['csv'=>$raw,'scores'=>$scores,'journeys'=>$journeys,'events'=>$timeline,'codes'=>$codes,'agreement'=>$agreement,'summary'=>$summary,'pairs'=>$pairs,'issues'=>$issues,'diff'=>$disagree,'keys'=>$keysTable];
if(isset($exports[$action]))download($action,$exports[$action]);
pageHead();
echo '<nav><a href="?version=study2">8 разделов</a> <a href="?version=live1">Архив прежней версии</a></nav>';
if(isset($_GET['id'])){
    $id=$_GET['id'];if(!isset($journeys[$id]))stop(404);
    echo '<h2>Анкета '.esc(substr($id,0,12)).'</h2>';
    grid('Прохождение',[$journeys[$id]]);
    grid('Журнал',array_filter($timeline,fn($r)=>$r['id']===$id));
    if(isset($raw[$id])){
        grid('Сведения участника',[$profiles[$id]]);
        $items=[];
        foreach($labels as $i=>$label)foreach($meta['questions'][$i] as $j=>$text){
            $k='q'.$i.'_'.($j+1);
            $items[]=['Код'=>$k,'Раздел'=>$label,'Вопрос'=>$text,'Ответ'=>$raw[$id][$k]];
        }
        grid('Ответы по пунктам',$items);grid('Показатели',[$scores[$id]]);
        grid('Экспертные оценки',array_filter($codes,fn($r)=>$r['id']===$id));
    }
    exit;
}
?>
<h2><?=$version==='study2'?'Текущая выборка':'Архив · прежняя батарея'?></h2>
<div class="grid">
<article>Отправлено анкет<h2><?=$n?></h2></article>
<article>Среднее время<h2><?=fmt(avg($minutes))?> мин</h2>С замером времени · <?=count($minutes)?></article>
<article>Медиана времени<h2><?=fmt(median($minutes))?> мин</h2>Без длинных пауз</article>
</div>
<?php if($version==='study2'):?>
<h2>Где делают перерывы</h2>
<p>События поступают только с отдельного согласия. Отмечено <?=count($last)?> прохождений. Последний пункт — ориентир по последнему сигналу. Потеря связи и закрытие вкладки могут выглядеть одинаково. Отсутствие событий за сутки не доказывает отказ.</p>
<div class="grid"><?php foreach($labels as $i=>$label):
$count=count($reach[$i]??[]);$elapsed=[];
foreach($durations as $t)$elapsed[]=$t[$i-1]/60;?>
<article><b><?=$i?>. <?=esc($label)?></b>
<?php bar('Дошли',$count,count($last));bar('Была пауза или скрытие',count($pauses[$i]??[]),$count);bar('Нет событий более суток',count($stale[$i]??[]),$count);?>
<small>Медиана у отправивших · <?=fmt(median($elapsed))?> мин</small></article>
<?php endforeach;?></div>
<p>Таймер считает время в открытом разделе до 90 секунд после последнего ввода. Время на ввод сведений о себе и чтение отчёта не входит. Длительное чтение может быть недооценено.</p>
<?php
if($stale){
    $counts=array_map('count',$stale);arsort($counts);$k=array_key_first($counts);
    echo '<article>Больше всего длительных остановок в разделе «'.esc($labels[$k]).'» ('.$counts[$k].'). Сравните доли от дошедших до каждого раздела. В пилоте уточните, мешали ли длина раздела, инструкция или неудобство ввода.</article>';
}
grid('Время и статус по участникам',$journeys,'journeys');
grid('Журнал событий',$timeline,'events');
endif;?>
<h2>Анкеты и расчёты</h2>
<p>Нажмите на код, чтобы открыть ответы вместе с формулировками. Прочерк означает отсутствие данных или невозможность расчёта. В CSV сохранён полный код для объединения таблиц.</p>
<?php if($courses):?><article><?php foreach($courses as $k=>$v)bar($k,$v,$n);?></article><?php endif;
grid('Сырые ответы',$raw,'csv');
grid('Показатели по участникам',$scores,'scores');
grid('Что вошло в расчёт',$keysTable,'keys');?>
<p>Отрицательный номер обозначает обратный пункт. Для него из максимума плюс один вычитается ответ. В шкале оптимизма затем из каждого значения вычитается единица. В TEIQue-SF пункты 1 и 25 предъявляются, но не входят в итог.</p>
<?php grid('Поводы перепроверить анкету',$issues,'issues');?>
<p>Повторы могут быть содержательным ответом. Ни одна анкета не исключается автоматически.</p>
<h2>Как связаны ожидания и благополучие</h2>
<?php
$optimism=$columns['Диспозиционный оптимизм']??[];
if($n){
    echo '<article><h3>Распределение оптимизма</h3>';
    foreach([[0,4],[5,9],[10,14],[15,19],[20,24]] as [$lo,$hi])
        bar("$lo–$hi",count(array_filter($optimism,fn($x)=>$x>=$lo&&$x<=$hi)),$n);
    echo '<small>Интервалы служат для отображения частот и не являются нормативными уровнями.</small></article>';
}
if($n<3)echo '<p>Для расчёта связей нужны хотя бы три полные анкеты с разбросом оценок. На малых выборках коэффициенты нестабильны.</p>';
else{
    echo '<article><h3>Связи с оптимизмом</h3>';
    foreach(['Эмоциональное благополучие','Психологическое благополучие','Эмоциональный интеллект как черта','Потребность в познании'] as $name){
        $x=$columns[$name];$r=corr($optimism,$x);$rho=corr(ranks($optimism),ranks($x));
        echo '<p>'.esc($name).' · r = '.fmt($r).' · ρ = '.fmt($rho).'</p>';
        if($r!==null){
            $size=abs($r)*50;$left=$r<0?50-$size:50;$color=$r<0?'#ab5134':'#166a5c';
            echo '<div style="background:#edf1ed;border-radius:4px"><div style="height:14px;background:'.$color.';margin-left:'.$left.'%;width:'.$size.'%"></div></div><div class="row" style="justify-content:space-between"><small>−1</small><small>0</small><small>+1</small></div>';
        }
    }
    echo '</article>';
    $r=corr($optimism,$columns['Психологическое благополучие']);
    if($r!==null){
        $notes[]='В этой выборке линейная связь оптимизма с психологическим благополучием '.($r>0?'положительная':($r<0?'отрицательная':'нулевая')).' (r = '.fmt($r).', N = '.$n.'). Это описание выборки. Для вывода о точности оценки нужны интервалы неопределённости.';
    }
}
grid('Описательные статистики и согласованность',$summary,'summary');
grid('Связи между всеми показателями',$pairs,'pairs');?>
<p>SD показывает разброс ответов вокруг среднего. α Кронбаха отражает внутреннюю согласованность пунктов, но сама по себе не подтверждает валидность. r описывает линейную связь, ρ сравнивает ранги с учётом совпадений. Общие пункты могут усиливать наблюдаемую связь.</p>
<h2>Незавершённые предложения</h2>
<?php
echo '<article>';
foreach(['A','B','C'] as $who)bar('Эксперт '.$who,count(array_filter($codes,fn($r)=>$r['Эксперт']===$who&&isset($r['Группа мотивов'],$r['Окраска'],$r['Выраженность проблемы']))),12*$n);
echo '</article>';
grid('Независимые оценки',$codes,'codes');
grid('Согласие экспертов',$agreement,'agreement');
grid('Расхождения по фразам',$disagree,'diff');?>
<p>Сравниваются только фразы, оценённые обоими экспертами в паре. Для групп мотивов κ Коэна учитывает точное совпадение названий, для порядковых оценок используются квадратичные веса. При отсутствии вариации κ может быть неопределённой. Фразы одного человека зависимы. Не считайте их отдельными респондентами.</p>
<h2>Что учесть в ВКР</h2>
<article><?php foreach($notes as $text)echo '<p>'.esc($text).'</p>';?>
<p>Добровольный набор на одном факультете ограничивает перенос выводов. Сопоставьте представленность курсов с планом набора. Пропуски в журнале могут отражать отказ от передачи времени.</p>
<p>Самоотчёты собираются одновременно. Общий способ ответа и текущее настроение могут влиять сразу на несколько шкал. Причинность по такой связи установить нельзя.</p>
<p>Заранее выделите основные гипотезы. Для остальных сравнений проверьте поправку на множественность и устойчивость результатов без отмеченных анкет. Скрипт analysis.py считает скорректированные p и регрессию по выгрузке.</p>
<p>Перед основным этапом сверяйте трактовку категорий на тренировочных фразах, закрепите правила кодирования и оцените согласие на независимом материале. Для проверки устойчивости ожиданий полезен повторный замер.</p></article></html>

