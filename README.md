# Эмоции и взгляд на жизнь

[Анкета](https://computertears.github.io/optimism/) · [Кабинет исследователя](https://optimism-msu.duckdns.org/collect.php) · [Схема в PDF](architecture.pdf)

Анкета работает в браузере через Brython. Черновики хранятся на устройстве участника. Передача реальных ответов отключена. Кабинет на Cludex использует PHP и MySQL.

![Архитектура опубликованного сайта](architecture.svg)

## Расчёты и статистика на Python

Выполняйте команды из корня проекта в отдельном окружении Python. Положите исходный CSV кабинета в закрытую папку вне репозитория. В примере это соседняя папка data.

```bash
python score_csv.py ../data/responses.csv ../data/scores.csv
python -m pip install -r requirements.txt
python analysis.py ../data/responses.csv ../data/statistics.html
```

Для расчёта 21 показателя в score_csv.py достаточно стандартной библиотеки Python, methods.py и bank.json. Для статистики установите зависимости из requirements.txt. Обе команды читают исходные ответы. Для HTML-отчёта требуется минимум три полные анкеты. Выберите новые имена выходных файлов при повторном запуске.

Подробности приведены в [PYTHON.md](PYTHON.md). Файлы collect.php, connect.py и submission.py описаны в [DATABASE.md](DATABASE.md). Отдельная серверная версия находится в [archive/flask](archive/flask/).
