# TaskFlow API

[![CI](https://github.com/Ak1daItsMe/taskflow-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Ak1daItsMe/taskflow-api/actions/workflows/ci.yml)

REST API для управления задачами команды: пользователи, проекты, метки, задачи и комментарии. Данные хранятся в PostgreSQL, структура базы создаётся миграциями Alembic, приложение и база запускаются одной командой в Docker Compose.

## Стек

- Python 3.12, FastAPI, Pydantic 2;
- PostgreSQL 16, SQLAlchemy 2 (синхронный), Alembic;
- Docker и Docker Compose;
- журналирование на стандартном модуле `logging`, CI на GitHub Actions.

## Быстрый запуск

Нужны только установленные Docker и Docker Compose. Python и PostgreSQL ставить отдельно не требуется.

```bash
docker compose up --build
curl http://localhost:8000/health
```

Если всё в порядке, `/health` отвечает `{"status":"ok","database":"up"}`. При старте Compose ждёт готовности PostgreSQL, применяет миграции (`alembic upgrade head`) и запускает API на `http://localhost:8000`.

- Интерактивная документация (Swagger UI): <http://localhost:8000/docs>;
- схема OpenAPI: <http://localhost:8000/openapi.json>.

Остановка с сохранением данных базы — `Ctrl+C` или

```bash
docker compose down
```

Команда `docker compose down -v` дополнительно удаляет volume с данными PostgreSQL. Используйте её только для полного сброса.

### Настройка через `.env`

Приложение работает и без `.env`: значения по умолчанию зашиты в `docker-compose.yml`. Чтобы их изменить, скопируйте пример и отредактируйте:

```bash
cp .env.example .env
```

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `POSTGRES_USER` | `taskflow` | пользователь PostgreSQL |
| `POSTGRES_PASSWORD` | `taskflow` | пароль PostgreSQL |
| `POSTGRES_DB` | `taskflow` | имя базы данных |
| `LOG_LEVEL` | `INFO` | уровень журналирования: `DEBUG`, `INFO`, `WARNING`, `ERROR` или `CRITICAL` |

Строка подключения `DATABASE_URL` для контейнера API собирается из этих трёх переменных, хост в ней — имя сервиса `db`. Настоящий `.env` добавлен в `.gitignore` и не попадает ни в Git, ни в образ.

## Модель данных

Пять таблиц создаются одной начальной миграцией.

| Таблица | Назначение | Ключевые ограничения |
|---|---|---|
| `users` | пользователи команды | `email` уникален, `role` — `operator` или `admin` |
| `projects` | проекты | — |
| `labels` | метки задач | `name` уникален, `color` в формате `#RRGGBB` |
| `tasks` | задачи проекта | ссылки на проект, исполнителя и метку; `status` — `open`, `in_progress`, `done`; `priority` — `low`, `medium`, `high` |
| `comments` | комментарии к задачам | непустой `body`, ссылки на задачу и автора |

Правила удаления заданы на уровне базы:

- удаляется проект — удаляются его задачи и комментарии (`CASCADE`);
- удаляется задача — удаляются её комментарии (`CASCADE`);
- удаляется исполнитель или метка — соответствующее поле задачи становится `NULL` (`SET NULL`);
- удалить пользователя, у которого есть комментарии, нельзя (`RESTRICT`).

## API

Для каждого ресурса (`users`, `projects`, `labels`, `tasks`, `comments`) работают пять операций.

| Метод | URL | Код ответа | Что делает |
|---|---|---|---|
| `GET` | `/v1/{resource}` | 200 | список записей |
| `GET` | `/v1/{resource}/{id}` | 200 | одна запись |
| `POST` | `/v1/{resource}` | 201 | создаёт запись и возвращает её |
| `PATCH` | `/v1/{resource}/{id}` | 200 | меняет только переданные поля |
| `DELETE` | `/v1/{resource}/{id}` | 204 | удаляет запись, тело ответа пустое |

Дополнительно:

| Метод | URL | Назначение |
|---|---|---|
| `GET` | `/health` | проверяет соединение с БД; отвечает 200, если база доступна, и 503, если нет |
| `GET` | `/v1/tasks?project_id=1&status=open` | задачи проекта со статусом `open`; фильтры можно комбинировать или опускать |
| `GET` | `/v1/comments?task_id=1` | комментарии задачи |

Коды ошибок:

| Код | Когда |
|---|---|
| 404 | записи с таким `id` нет |
| 409 | дубликат уникального значения или нарушение внешнего ключа; в `detail` — понятное объяснение |
| 422 | ошибка входных данных: неверный тип, пустое обязательное поле, неизвестное значение статуса или служебное поле (`id`, `created_at`) в теле запроса |

## Примеры запросов

Примеры рассчитаны на bash (Git Bash, Linux, macOS), значения в телах — латиницей, чтобы их можно было скопировать и выполнить в любом терминале. Кириллицу API тоже принимает, но `curl` в Git Bash на Windows перекодирует аргументы командной строки в системную кодировку, поэтому не-ASCII текст из аргумента `-d` до сервера доходит испорченным. В таком случае сохраните тело запроса в файл в кодировке UTF-8 и передайте его как `-d @user.json`.

Создайте пользователя, проект и метку:

```bash
curl -X POST http://localhost:8000/v1/users \
  -H "Content-Type: application/json" \
  -d '{"email": "ivan@example.com", "display_name": "Ivan Ivanov", "role": "admin"}'

curl -X POST http://localhost:8000/v1/projects \
  -H "Content-Type: application/json" \
  -d '{"name": "API course", "description": "Homework project"}'

curl -X POST http://localhost:8000/v1/labels \
  -H "Content-Type: application/json" \
  -d '{"name": "bug", "color": "#ef4444"}'
```

Ответ на первый запрос — код 201 и созданная запись:

```json
{"id":1,"email":"ivan@example.com","display_name":"Ivan Ivanov","role":"admin","created_at":"2026-12-05T04:31:41.750269Z"}
```

Создайте задачу со ссылками на них и добавьте комментарий:

```bash
curl -X POST http://localhost:8000/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"project_id": 1, "assignee_id": 1, "label_id": 1, "title": "Set up Alembic", "priority": "high"}'

curl -X POST http://localhost:8000/v1/comments \
  -H "Content-Type: application/json" \
  -d '{"task_id": 1, "author_id": 1, "body": "Migration is ready"}'
```

Получите списки с фильтрами и одну запись:

```bash
curl "http://localhost:8000/v1/tasks?project_id=1&status=open"
curl "http://localhost:8000/v1/comments?task_id=1"
curl http://localhost:8000/v1/tasks/1
```

Измените статус задачи — меняются только переданные поля:

```bash
curl -X PATCH http://localhost:8000/v1/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "done"}'
```

Удалите проект: ответ 204 без тела, а задачи и комментарии проекта удалятся каскадом:

```bash
curl -i -X DELETE http://localhost:8000/v1/projects/1
curl -i http://localhost:8000/v1/tasks/1   # 404 Not Found
```

Примеры ошибок:

```bash
# 409: почта уже занята
curl -i -X POST http://localhost:8000/v1/users \
  -H "Content-Type: application/json" \
  -d '{"email": "ivan@example.com", "display_name": "Copy"}'

# 409: проекта с id 999999 не существует
curl -i -X POST http://localhost:8000/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"project_id": 999999, "title": "Orphan"}'

# 422: невалидная почта
curl -i -X POST http://localhost:8000/v1/users \
  -H "Content-Type: application/json" \
  -d '{"email": "not-an-email", "display_name": "X"}'
```

## Миграции

Схема базы меняется только миграциями; приложение не вызывает `Base.metadata.create_all()`.

Внутри контейнера API:

```bash
docker compose exec api alembic current        # текущая ревизия
docker compose exec api alembic history        # история ревизий
```

Проверка миграций на пустой базе — применить, откатить и применить снова:

```bash
docker compose exec api alembic upgrade head
docker compose exec api alembic downgrade base
docker compose exec api alembic upgrade head
```

`alembic downgrade base` удаляет все таблицы приложения вместе с данными — выполняйте её только там, где данные не жалко.

При запуске вне Docker Alembic берёт адрес базы из переменной окружения `DATABASE_URL`:

```bash
DATABASE_URL=postgresql+psycopg2://taskflow:taskflow@localhost:5432/taskflow alembic upgrade head
```

## Логирование

Журнал построен на стандартном модуле `logging`. Уровень задаётся переменной окружения `LOG_LEVEL` — в `.env`, в `docker-compose.yml` или прямо при запуске:

```bash
LOG_LEVEL=DEBUG docker compose up --build
```

Регистр значения не важен (`debug`, `Debug`). Неизвестное значение, например `LOG_LEVEL=verbose`, останавливает запуск с понятной ошибкой: молча переключиться на неправильный уровень приложение не может.

| Уровень | Когда появляется в журнале |
|---|---|
| `DEBUG` | детали запроса (адрес клиента, параметры фильтров) и SQL-запросы SQLAlchemy |
| `INFO` | запуск и остановка приложения, проверка базы при старте, каждая пара «запрос → ответ» с кодом и временем выполнения |
| `WARNING` | ошибки клиента: ответы 4xx, причины отказа валидации, конфликты уникальности и внешних ключей |
| `ERROR` | ответы 5xx, неперехваченные исключения, недоступная база при обращении к `/health` |
| `CRITICAL` | база недоступна при старте: приложение не может работать и завершает работу с кодом 3 |

Уровень по умолчанию — `INFO`. Все записи, включая сообщения Uvicorn, идут в `stdout` в едином формате, поэтому `docker compose logs api` читается одинаково. Собственный журнал запросов заменяет access-лог Uvicorn, и строки не дублируются. Строка подключения `DATABASE_URL` с паролем в журнал не попадает.

Пример журнала при `LOG_LEVEL=DEBUG`:

```text
2026-12-05 04:41:08 | INFO     | uvicorn.error | Started server process [1]
2026-12-05 04:41:08 | INFO     | app.main | Starting TaskFlow API
2026-12-05 04:41:08 | DEBUG    | app.main | Log level: DEBUG
2026-12-05 04:41:08 | INFO     | app.main | Database connection verified
2026-12-05 04:41:08 | INFO     | uvicorn.error | Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
2026-12-05 04:41:10 | DEBUG    | app.main | Request POST /v1/users from 172.18.0.1:39444
2026-12-05 04:41:10 | INFO     | app.main | POST /v1/users -> 201 in 25.7 ms
2026-12-05 04:41:11 | WARNING  | app.crud | Conflict while saving: User with this email already exists
2026-12-05 04:41:11 | WARNING  | app.main | POST /v1/users -> 409 in 5.3 ms
```

Настройка находится в `app/logging_config.py`: уровень, формат и подключение сторонних логгеров к общему обработчику. Уровни используют `app/main.py` (жизненный цикл, журнал запросов, обработчики ошибок) и `app/crud.py` (конфликты базы).

## CI

Пайплайн GitHub Actions (`.github/workflows/ci.yml`) запускается при push в `main` и `develop` и для каждого Pull Request'а в эти ветки. Он состоит из трёх независимых джоб:

| Джоба | Что проверяет | Команда |
|---|---|---|
| Проверка стиля | форматирование кода | `ruff format --check .` |
| Анализатор кода | неиспользуемые импорты и переменные, порядок импортов, подозрительные конструкции, устаревший синтаксис | `ruff check .` |
| Тесты | миграции (`upgrade` → `downgrade` → `upgrade`), тесты API на PostgreSQL 16, запуск всего стека через Docker Compose | `pytest -v`, `docker compose up --build` |

Для тестов поднимается сервисный контейнер `postgres:16`. Стиль и анализ не требуют базы и выполняются параллельно с тестами. Если любая джоба падает, Pull Request нельзя считать готовым. Результаты — на вкладке Actions репозитория.

## Ветки и Git Flow

Работа ведётся по Git Flow:

| Ветка | Назначение |
|---|---|
| `main` | стабильные версии с тегами |
| `develop` | интеграция готовых задач |
| `feature/<login>-<тема>` | одна задача: создаётся от `develop`, вливается в `develop` через Pull Request |
| `release/<версия>` | подготовка релиза из `develop` для `main` с тегом версии |

Напрямую в `main` и `develop` не пушат: изменения попадают туда только через Pull Request, а слияние возможно только при зелёном CI.

Версии:

- `v1.0.0` — TaskFlow API: пять таблиц, CRUD, фильтры, миграции Alembic, Docker Compose;
- `v1.1.0` — CI из трёх джоб и логирование с настройкой через `LOG_LEVEL`.

Подробности — в [CHANGELOG.md](CHANGELOG.md).

## Разработка без Docker

```bash
python -m venv .venv
source .venv/Scripts/activate        # Windows; на Linux и macOS — source .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg2://taskflow:taskflow@localhost:5432/taskflow
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

База должна быть доступна по адресу из `DATABASE_URL` (например, контейнер `db` из Compose с проброшенным портом 5432).

## Тесты, стиль и линтер

```bash
pip install -r requirements-dev.txt

pytest                      # тесты API: 129 проверок
ruff format --check .       # стиль кода
ruff check .                # статический анализатор
```

По умолчанию `pytest` разворачивает схему во временном файле SQLite и работает без Docker. Чтобы прогнать те же тесты на PostgreSQL, задайте адрес одноразовой тестовой базы — её таблицы пересоздаются:

```bash
TEST_DATABASE_URL=postgresql+psycopg2://taskflow:taskflow@localhost:5432/taskflow_test pytest
```

Тесты проверяют CRUD всех пяти ресурсов, коды 201, 204, 404, 409 и 422, фильтры задач и комментариев, правила каскадного удаления, доступность `/docs` и все пять уровней журнала.

## Структура проекта

```text
.
├── app/
│   ├── main.py            приложение FastAPI, /health, журнал запросов
│   ├── config.py          настройки из переменных окружения
│   ├── database.py        engine, Base и зависимость get_db
│   ├── logging_config.py  уровень и формат журнала из LOG_LEVEL
│   ├── models.py          пять ORM-моделей SQLAlchemy
│   ├── schemas.py         Pydantic-схемы запросов и ответов
│   ├── crud.py            общие функции роутеров: поиск записи, сохранение с обработкой 409
│   └── routers/           по роутеру на каждый ресурс
├── alembic/
│   ├── env.py             берёт DATABASE_URL из окружения и передаёт Alembic метаданные моделей
│   └── versions/          начальная миграция: пять таблиц, связи и ограничения
├── tests/                 pytest-тесты API
├── .github/workflows/ci.yml  пайплайн: стиль, анализатор кода, тесты
├── alembic.ini
├── pyproject.toml         настройки pytest и ruff
├── Dockerfile
├── docker-compose.yml     сервисы api и db, именованный volume pgdata
├── .dockerignore
├── .env.example
├── requirements.txt
└── requirements-dev.txt
```

## Диагностика

```bash
docker compose ps                      # состояние сервисов
docker compose logs -f api             # логи API: применение миграций и запросы
docker compose logs db                 # логи PostgreSQL
docker compose exec db psql -U taskflow -d taskflow   # консоль базы
```

Если API не отвечает, проверьте, что контейнер `db` в состоянии `healthy`, а в `DATABASE_URL` указан хост `db`, а не `localhost`: внутри контейнера `localhost` — это сам контейнер API.
