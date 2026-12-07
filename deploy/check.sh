#!/usr/bin/env bash
# Health check: processes, API, site, sources, schedule. Prints no secrets.
APP=/srv/traffic
ok(){ echo "  ок      $1"; }; bad(){ echo "  ОШИБКА  $1"; }
echo "Процессы:"
for p in traffic-api traffic-web; do pm2 describe "$p" 2>/dev/null | grep -q "status.*online" && ok "$p" || bad "$p не запущен → pm2 logs $p --lines 50"; done
echo "Сервисы:"
curl -sf -m 5 http://127.0.0.1:8100/health >/dev/null && ok "API отвечает" || bad "API не отвечает"
code=$(curl -s -o /dev/null -w '%{http_code}' -m 10 http://127.0.0.1:3100/CXR/); [ "$code" = 200 ] && ok "сайт отдаёт отчёт" || bad "сайт: HTTP $code"
code=$(curl -s -o /dev/null -w '%{http_code}' -m 10 https://traffic.mbar.vn/); [ "$code" = 200 ] && ok "https://traffic.mbar.vn открыт" || echo "  —       https://traffic.mbar.vn: HTTP $code (nginx/SSL ещё не настроены?)"
[ "${1:-}" = "--short" ] && exit 0
echo "Расписание:"; crontab -l 2>/dev/null | grep -q "traffic.mbar.vn" && ok "cron установлен" || bad "нет cron → bash $APP/deploy/cron.sh install"
cd "$APP/backend" && "$APP/venv/bin/python" -m app.cli status 2>/dev/null
echo "Последние строки журнала заданий:"; tail -n 5 /var/lib/traffic/cron.log 2>/dev/null || echo "  (пока пусто)"
