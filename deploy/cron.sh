#!/usr/bin/env bash
# Installs / shows / removes the traffic.mbar.vn schedule in the user's crontab (marked block, mbar.vn lines untouched).
set -euo pipefail
APP=/srv/traffic
PY="$APP/venv/bin/python"
LOG=/var/lib/traffic/cron.log
RUN="cd $APP/backend && flock -n /tmp/traffic.lock nice -n 10 $PY -m app.cli"
BLOCK="# >>> traffic.mbar.vn (Asia/Ho_Chi_Minh)
CRON_TZ=Asia/Ho_Chi_Minh
*/30 * * * * $RUN rss >> $LOG 2>&1
20 */6 * * * $RUN provinces >> $LOG 2>&1
5 0,12 * * * $RUN flights >> $LOG 2>&1
40 3 * * * $RUN daily >> $LOG 2>&1 && $PY -m app.cli export $APP/frontend/data >> $LOG 2>&1
10 6 * * * $RUN official >> $LOG 2>&1
0 4 * * 1 tail -n 5000 $LOG > $LOG.tmp && mv $LOG.tmp $LOG
# <<< traffic.mbar.vn"
current=$(crontab -l 2>/dev/null | sed '/# >>> traffic.mbar.vn/,/# <<< traffic.mbar.vn/d' || true)
case "${1:-show}" in
  install) printf '%s\n%s\n' "$current" "$BLOCK" | sed '/^$/N;/^\n$/D' | crontab -; echo "расписание установлено";;
  remove)  printf '%s\n' "$current" | crontab -; echo "расписание убрано";;
  *)       crontab -l | sed -n '/# >>> traffic.mbar.vn/,/# <<< traffic.mbar.vn/p';;
esac
