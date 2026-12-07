# traffic.mbar.vn

Прогноз туристического потока по городам Вьетнама на 7 / 30 / 90 дней для кафе, ресторанов и отелей. Этапы 0–1 ТЗ.

```
backend/   Python: бесплатные источники (статистика CSV, NASA POWER, MET Norway, ЦБ РФ, Википедия, GDELT, RSS), Prophet-ансамбль, FastAPI, Celery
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

## Только бесплатные источники

Платных подписок и ключей нет: статистика NSO / Cục Du lịch / провинций (CSV), погода NASA POWER + MET Norway, курсы Банка России, интерес и маршруты из Википедии, тон СМИ GDELT, новости RSS + собственный классификатор, тексты по шаблонам. Подробно — `docs/DATA_SOURCES.md`.

## Сигнальный слой (страны-источники)

Поверх базового прогноза (ансамбль Prophet + сезонная модель): интерес к курорту в Википедии на языке страны, погода дома, курс к донгу, тон СМИ, праздники стран, политические/визовые/авиа-события → ожидание по каждой стране → поправка к прогнозу города с учётом долей стран. Код: `backend/app/forecast/markets_model.py`, `report_signals.py`, `ingest/signals_live.py`. В отчёте — блок «Откуда едут гости», сигналы в драйверах, уровень рисков. API: `GET /v1/signals/{city}`.

## Экономия ресурсов

Модель переобучается только при новой статистике или раз в неделю (`ModelCache`, отпечаток опубликованных данных); ежедневно — пересчёт по сохранённой модели и свежим сигналам (~5 с на все города). HTTP — с кэшем, 304-ревалидацией, паузами и backoff (`ingest/http.py`). Точность контролируется бэктестом и журналом «прогноз vs факт».

## Демо-данные

Пока не загружена реальная статистика, история синтетическая (`source_id = demo_*`) и везде помечена «Демо-данные». Реальные месяцы из CSV вытесняют демо помесячно; живые сигналы (погода, курсы, Википедия, GDELT) пишутся поверх демо автоматически.

## Локальный запуск

```bash
cd backend && pip install -r requirements.txt
python -m app.cli bootstrap            # справочники + демо + прогнозы + бэктест (~40 с), SQLite
python -m app.cli signals              # живые бесплатные сигналы: погода, курсы, Википедия, GDELT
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
docker compose exec api python -m app.cli bootstrap --with-official   # + автоматическая дозагрузка всей официальной истории
sudo cp deploy/nginx.conf /etc/nginx/sites-available/traffic.mbar.vn && sudo ln -s ../sites-available/traffic.mbar.vn /etc/nginx/sites-enabled/
sudo certbot --nginx -d traffic.mbar.vn && sudo nginx -s reload
```

DNS: A-запись `traffic` → IP сервера.
Расписание (Celery beat, Asia/Ho_Chi_Minh): официальная статистика NSO 06:10 ежедневно, провинции каждые 6 ч (без ручной загрузки); RSS каждые 30 мин; сигналы 03:40 (маршруты — по понедельникам); пересчёт отчётов 04:40; AeroDataBox (если задан ключ бесплатного тарифа) — 00:05 и 12:05.
Новый город = строка в `backend/app/ingest/reference.py` (или в таблице `city`) — код не меняется; страница города появляется после ночной пересборки фронтенда (`docker compose build web && docker compose up -d web`).


## Установка на сервер mbar.vn (без Docker)

```bash
git clone https://github.com/Amazingzonder89/traffic-mbar.git /srv/traffic
bash /srv/traffic/deploy/install.sh      # первая установка: зависимости, данные, pm2, cron
bash /srv/traffic/deploy/check.sh        # проверка
bash /srv/traffic/deploy/update.sh       # обновление; --list и <commit> — откат
```
API: 127.0.0.1:8100 (pm2 `traffic-api`), сайт: 127.0.0.1:3100 (pm2 `traffic-web`), база /var/lib/traffic/traffic.db, журнал заданий /var/lib/traffic/cron.log.
