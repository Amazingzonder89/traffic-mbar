#!/usr/bin/env bash
# traffic.mbar.vn — first install on the mbar.vn VPS (no Docker: Python venv + pm2 + cron + nginx, SQLite).
# Run as user mbar:   bash /srv/traffic/deploy/install.sh
set -euo pipefail
APP=/srv/traffic
DATA=/var/lib/traffic
cd "$APP"

echo "1/8  Проверка окружения"
command -v python3 >/dev/null || { echo "нет python3: sudo apt install -y python3 python3-venv"; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' || { echo "нужен Python 3.10+"; exit 1; }
python3 -m venv --help >/dev/null 2>&1 || { echo "нет venv: sudo apt install -y python3-venv"; exit 1; }
command -v node >/dev/null && command -v pm2 >/dev/null || { echo "нужны node и pm2 (они уже стоят для mbar.vn)"; exit 1; }
FREE_MB=$(free -m | awk '/Mem:/{print $7}')
[ "$FREE_MB" -lt 600 ] && echo "   внимание: свободно ${FREE_MB} МБ памяти; переобучение модели берёт ~400 МБ — запускаем его ночью"

echo "2/8  Папка данных $DATA"
sudo mkdir -p "$DATA" && sudo chown "$USER" "$DATA"

echo "3/8  Настройки (.env) — ключи генерируются здесь и нигде не печатаются"
if [ ! -f "$APP/.env" ]; then
  KEY=$(openssl rand -hex 24)
  cat > "$APP/.env" <<ENV
DATABASE_URL=sqlite:///$DATA/traffic.db
DEMO_MODE=true
LIVE_SIGNALS=true
API_KEYS=$KEY
CORS_ORIGINS=https://traffic.mbar.vn,https://mbar.vn
API_URL=http://127.0.0.1:8100
API_KEY=$KEY
AERODATABOX_KEY=
ENV
  chmod 600 "$APP/.env"
  echo "   .env создан (ключ API: $(echo -n "$KEY" | wc -c) символов)"
else
  echo "   .env уже есть — не трогаю"
fi
ln -sf "$APP/.env" "$APP/backend/.env"
ln -sf "$APP/.env" "$APP/frontend/.env.production.local"

echo "4/8  Backend: зависимости (первый раз ~5 мин)"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
"$APP/venv/bin/pip" install -q -r "$APP/backend/requirements.txt"

echo "5/8  Данные: справочники, демо, официальная статистика, прогнозы (~3–10 мин)"
cd "$APP/backend"
"$APP/venv/bin/python" -m app.cli bootstrap --with-official 2>&1 | tail -5
"$APP/venv/bin/python" -m app.cli export "$APP/frontend/data" >/dev/null

echo "6/8  Frontend: сборка (~3 мин; на время сборки mbar.vn может притормаживать)"
cd "$APP/frontend"
npm ci --no-audit --no-fund --silent
set -a; . "$APP/.env"; set +a
NODE_OPTIONS=--max-old-space-size=1024 npm run build --silent

echo "7/8  Запуск через pm2"
cd "$APP"
pm2 delete traffic-api traffic-web >/dev/null 2>&1 || true
pm2 start "$APP/venv/bin/uvicorn" --name traffic-api --cwd "$APP/backend" --interpreter none -- \
  app.api.main:app --host 127.0.0.1 --port 8100 --workers 1
pm2 start npm --name traffic-web --cwd "$APP/frontend" -- start -- -p 3100 -H 127.0.0.1
pm2 save

echo "8/8  Расписание (cron)"
bash "$APP/deploy/cron.sh" install

echo
echo "Готово. Осталось (один раз, нужны права sudo):"
echo "  sudo cp $APP/deploy/nginx.conf /etc/nginx/sites-available/traffic.mbar.vn"
echo "  sudo ln -sf /etc/nginx/sites-available/traffic.mbar.vn /etc/nginx/sites-enabled/"
echo "  sudo nginx -t && sudo systemctl reload nginx"
echo "  sudo certbot --nginx -d traffic.mbar.vn"
echo "Проверка:  bash $APP/deploy/check.sh"
