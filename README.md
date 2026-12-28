# BEAR RUSSIA — Orange Forum

Рабочая основа форума с оранжевой темой, адаптивной вёрсткой и базовой системой аккаунтов, тем, ответов, префиксов и административных рангов.

## Что уже реализовано

- Структура основных разделов и подразделов, восстановленная по сохранённой странице BEAR RUSSIA.
- Оранжевая тема, тёмная верхняя панель, карточки разделов и мобильная адаптация.
- Регистрация, вход и выход из аккаунта; пароли хранятся в виде хешей.
- Создание тем и публикация ответов.
- Префиксы тем: «На рассмотрении», «Одобрено», «Отказано», «Закрыто».
- Изменение префикса пользователями с должностью модератора или выше.
- Профили, список администрации и страница иерархии.
- 17 должностей, перенесённых с присланных скриншотов.
- Назначение/снятие рангов, журнал изменений и проверка иерархии полномочий.
- SQLite для хранения данных; база создаётся автоматически при первом запуске.

## Локальный запуск

Требуется Python 3.10 или новее.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
flask --app app create-admin founder
flask --app app run --host 0.0.0.0 --port 5000
```

Команда `create-admin` попросит ввести пароль дважды и создаст аккаунт с должностью «Основатель». После запуска откройте `http://127.0.0.1:5000`.

Для стабильной работы задайте собственный `SECRET_KEY` в переменных окружения. Не публикуйте пароль администратора и не используйте демонстрационные секреты.

## Развёртывание на Render

В проекте есть `render.yaml` и `Procfile`. Создайте новый Web Service из репозитория и выберите Blueprint или укажите:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`

Blueprint создаёт постоянный диск в `/var/data` и хранит SQLite-базу по пути `/var/data/forum.db`. После первого запуска откройте Shell сервиса и выполните:

```bash
flask --app app create-admin founder
```

Затем задайте надёжный пароль. Переменная `SECRET_KEY` создаётся Blueprint автоматически.

## Важное ограничение исходных материалов

Исходный файл `BEAR RUSSIA` — сохранённая HTML-страница главной страницы, а не полный экспорт форума или база XenForo. Поэтому в проект перенесены видимые разделы и подразделы. Тексты всех существующих тем, их авторы, ответы, вложения, реальные аккаунты и настройки оригинального XenForo в файле отсутствуют и автоматически не восстановлены. Два пустых элемента иерархии на скриншотах не получили выдуманных названий.

Это самостоятельный форумный проект, а не модифицированная установка XenForo. Для переноса полного содержимого оригинального форума потребуется экспорт данных/резервная копия.


## Stage 2.1 hardening notes

- Render IP handling uses one trusted reverse-proxy hop through Werkzeug ProxyFix.
  Do not read client-supplied forwarding headers directly in application code.
- SQLite uses WAL mode and a busy timeout for more reliable concurrent access.
- A consistent SQLite backup is created before startup schema migrations. The five
  most recent pre-startup backups are retained under `backups/` beside the database.
- Security-log retention can be maintained with:
  `flask --app app cleanup-security-log --days 90`
- Existing duplicate registration-IP hashes in legacy databases are normalized
  before creating the unique index. The oldest account keeps the hash; later
  duplicate records are detached (NULL) rather than deleting accounts.
- Moderation history now stores before/after values for title, prefix and forum moves.

Before deploying, verify that `SECRET_KEY` is set to a long random secret and that
Render's persistent disk is mounted at `/var/data`.
