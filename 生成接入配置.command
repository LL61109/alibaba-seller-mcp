#!/bin/sh
cd "$(dirname "$0")" || exit 1
if /bin/sh ./start.sh --config; then
  open "$PWD/agent-config"
else
  printf '生成未完成，请检查终端提示。按回车退出。'
  read -r done
  exit 1
fi
