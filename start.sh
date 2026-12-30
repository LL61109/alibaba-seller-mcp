#!/bin/sh
set -eu
cd "$(dirname "$0")"
base="$PWD"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo '未找到 uv。请安装 uv 后重试，例如使用 Homebrew 执行 brew install uv。' >&2
  exit 1
fi
# Keep the environment outside iCloud-managed Documents.
venv="$(uv cache dir)/alibaba-seller-mcp/eyewear-1"
if [ ! -x "$venv/bin/python" ] || ! cmp -s requirements.txt "$venv/ready"; then
  uv venv --allow-existing --python 3.12 "$venv" >&2
  uv pip install --python "$venv/bin/python" -r "$base/requirements.txt" >&2
  cp requirements.txt "$venv/ready"
fi
if [ "${1-}" = "--config" ]; then
  "$venv/bin/python" -I -B "$base/generate_config.py"
  exec "$venv/bin/python" -E -s -B "$base/check_clients.py"
fi
if [ "${1-}" = "--selftest" ]; then
  exec "$venv/bin/python" -E -s -B "$base/selftest.py"
fi
exec "$venv/bin/python" -E -s -B "$base/launch.py" "$@"
