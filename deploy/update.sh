#!/usr/bin/env bash
# Update traffic.mbar.vn from GitHub.   bash /srv/traffic/deploy/update.sh            — to the latest main
#                                       bash /srv/traffic/deploy/update.sh --list     — recent versions
#                                       bash /srv/traffic/deploy/update.sh <commit>   — to a version (rollback)
set -euo pipefail
APP=/srv/traffic
DATA=/var/lib/traffic
cd "$APP"
git fetch -q origin main
if [ "${1:-}" = "--list" ]; then git log --oneline -15 origin/main; exit 0; fi
TARGET=${1:-origin/main}
echo "1/5  Резервная копия базы"
mkdir -p "$DATA/backups"
[ -f "$DATA/traffic.db" ] && sqlite3 "$DATA/traffic.db" ".backup '$DATA/backups/traffic-$(date +%Y%m%d-%H%M).db'" 2>/dev/null \
  || cp "$DATA/traffic.db" "$DATA/backups/traffic-$(date +%Y%m%d-%H%M).db" 2>/dev/null || true
ls -1t "$DATA"/backups/*.db 2>/dev/null | tail -n +8 | xargs -r rm -f   # keep 7
echo "2/5  Код → $(git rev-parse --short "$TARGET")"
git checkout -q --detach "$TARGET"
echo "3/5  Backend"
"$APP/venv/bin/pip" install -q -r backend/requirements.txt
(cd backend && "$APP/venv/bin/python" -m app.cli migrate >/dev/null && "$APP/venv/bin/python" -m app.cli export "$APP/frontend/data" >/dev/null)
pm2 restart traffic-api --update-env >/dev/null
echo "4/5  Frontend (сборка ~3 мин)"
cd frontend && npm ci --no-audit --no-fund --silent
set -a; . "$APP/.env"; set +a
NODE_OPTIONS=--max-old-space-size=1024 npm run build --silent
pm2 restart traffic-web --update-env >/dev/null
echo "5/5  Проверка"
bash "$APP/deploy/check.sh" --short
