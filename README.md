# traffic.mbar.vn

Прогноз туристического потока по городам Вьетнама на 7 / 30 / 90 дней для кафе, ресторанов и отелей. Этапы 0–1 ТЗ.

```
backend/   Python: ingestion (AeroDataBox, FiinGroup, RSS, праздники), Prophet, FastAPI, Celery
frontend/  Next.js 15 + Tailwind + Recharts, собственная дизайн-система
DESIGN.md  дизайн-система и UX-решения
docs/screenshots/  ключевые флоу: landing → поиск → отчёт → смена горизонта → сравнение, тёмная тема, мобильный
deploy/    nginx для поддомена
```

## Что работает сейчас

- 10 городов: 5 с прогнозом (SGN, HAN, DAD, CXR, PQC), 5 только со статистикой (HUI, DLI, HPH, VDO, UIH) — показывают состояние «partial».
- Батч: дневной ряд (месячная статистика × профиль прилётов, наукаст текущего месяца) → Prophet с праздниками Вьетнама, COVID исключён → горизонты 7/30/90, интервалы 80/95% по сэмплам, **откалиброванные бэктестом** (6 точек за 12 мес., MAPE) → драйверы → шаблонные тексты RU/EN → `report_cache`.
- API читает только `report_cache` (+ Redis): 3–30 мс. Ключ API, 60 запросов/мин, CORS, `Cache-Control … stale-while-revalidate`.
- Фронтенд: все страницы и состояния, две темы, RU/EN, адаптив, a11y, витрина `/showcase/`.

## Сигнальный слой (страны-источники)

Поверх Prophet: поиск (Вордстат, Naver), погода дома (Open-Meteo), курсы к донгу (Банк России), тон СМИ (GDELT), праздники стран, политические/визовые/авиа-события (RSS + Claude) → ожидание по каждой стране → поправка к прогнозу города с учётом долей стран. Код: `backend/app/forecast/markets_model.py`, `report_signals.py`, `ingest/signals_live.py`. В отчёте — блок «Откуда едут гости», сигналы в драйверах, уровень рисков. API: `GET /v1/signals/{city}`.

**Как подключать источники и вносить статистику без платных сервисов — `docs/DATA_SOURCES.md`.**

## Демо-данные

Ключей FiinGroup и AeroDataBox пока нет, поэтому для этих источников генерируются **синтетические** ряды (`source_id = demo_*`): правдоподобная форма (сезоны, Тет, COVID и восстановление), но **не реальная статистика**. Интерфейс везде помечает их бейджем «Демо-данные».
Чтобы включить реальные данные — добавить ключ в `.env`; fetcher'ы уже написаны (`backend/app/ingest/aerodatabox.py`, `fiingroup.py`), демо для этого источника перестанет генерироваться.

> AeroDataBox Free (400 units/мес) хватает на 5 аэропортов при опросе раз в 6–12 ч. OpenSky в проде не использовать без коммерческой лицензии.

## Локальный запуск

```bash
cd backend && pip install -r requirements.txt
python -m app.cli bootstrap            # справочники + демо + прогнозы + бэктест (~40 с), SQLite
python -m app.cli signals              # живые сигналы (курсы, GDELT, погода, поиск — что доступно)
python -m app.cli import-stats file.csv  # официальная статистика из CSV (шаблон backend/templates/)
uvicorn app.api.main:app --port 8000
python -m app.cli export ../frontend/data   # снапшот для статической сборки

cd ../frontend && npm ci
API_URL=http://localhost:8000 npm run dev    # или без API_URL — из снапшота ./data
npm run build:static                         # статический сайт в out/
```

Тесты: `cd backend && pytest`.

## Прод (тот же сервер, что mbar.vn)

```bash
cp .env.example .env    # задать API_KEYS / API_KEY и ключи источников
docker compose up -d --build
docker compose exec api python -m app.cli bootstrap
sudo cp deploy/nginx.conf /etc/nginx/sites-available/traffic.mbar.vn && sudo ln -s ../sites-available/traffic.mbar.vn /etc/nginx/sites-enabled/
sudo certbot --nginx -d traffic.mbar.vn && sudo nginx -s reload
```

DNS: A-запись `traffic` → IP сервера.
Расписание (Celery beat, Asia/Ho_Chi_Minh): прилёты — ежечасный тик, каждый аэропорт по своему интервалу (4–6 ч ключевые, 24 ч остальные); FiinGroup 03:10; RSS каждые 30 мин; Claude-обогащение новостей 04:00 (этап 2); пересчёт прогнозов 04:40.
Новый город = строка в `backend/app/ingest/reference.py` (или в таблице `city`) — код не меняется; страница города появляется после ночной пересборки фронтенда (`docker compose build web && docker compose up -d web`).

## Этап 2 — уже подготовлено

`nlg/claude.py`: классификация новостей и пояснения к прогнозу через Claude API с проверкой — любой текст с числом, которого нет во входных данных, отбрасывается и заменяется шаблоном. Включается ключом `ANTHROPIC_API_KEY`.
