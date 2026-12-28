# Эмоции и взгляд на жизнь

[Анкета](https://computertears.github.io/optimism/) · [Исследователь](https://optimism-msu.duckdns.org/collect.php) · [Эксперт](https://optimism-msu.duckdns.org/collect.php?role=expert)

Версия study2 включает восемь разделов и 195 ответов. На GitHub Pages работает Brython. Полная анкета передаётся по кнопке после отчёта. Отдельно можно согласиться на передачу технических событий. Для кабинетов используется действующая база PHP/PDO на Cludex. Перед публикацией см. [обновление сервера](DATABASE.md).

## Сборка и локальный анализ

Из корня репозитория выполните python connect.py для обновления клиентского кода и ключа кабинета. Для анализа сохраните CSV из кабинета вне публичной папки.

    python score_csv.py ../data/responses.csv ../data/scores.csv
    python -m pip install -r requirements.txt
    python analysis.py ../data/responses.csv ../data/statistics.html

[Ключи и расчёты](PYTHON.md) · [Длительность и варианты пилота](PILOT.md)

Схемы architecture.pdf и architecture.svg и прототип в archive относятся к прежним версиям.
