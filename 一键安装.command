#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null && command -v brew >/dev/null; then
  brew install uv || exit 1
fi
if /bin/sh ./start.sh --selftest && /bin/sh ./start.sh --config; then
  open "$PWD/agent-config"
else
  printf '安装未完成，请查看上方提示和 README.md。按回车退出。'
  read -r done
  exit 1
fi
