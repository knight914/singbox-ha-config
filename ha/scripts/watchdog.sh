#!/bin/sh
# sing-box 守护：进程不在就拉起来；日志超过 50MB 就截断
ADDON=app_678b1402_turbo4
LOG=/config/data/sing-box/sing-box.log
while true; do
  if ! docker exec "$ADDON" sh -c 'pgrep -f "sing-box run" >/dev/null 2>&1'; then
    docker start "$ADDON" >/dev/null 2>&1
    sleep 4
    docker exec -d "$ADDON" sh -c 'cd /config/data/sing-box && exec ./sing-box run --disable-color -c /config/data/sing-box/config.json -D /config/data/sing-box >> /config/data/sing-box/sing-box.log 2>&1'
    echo "$(date +%F' '%T) restart sing-box"
  fi
  docker exec "$ADDON" sh -c "[ \$(stat -c %s $LOG 2>/dev/null || echo 0) -gt 50000000 ] && : > $LOG" 2>/dev/null
  sleep 20
done