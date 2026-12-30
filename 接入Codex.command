#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="$PATH:/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS"
if ! command -v codex >/dev/null; then
    echo "未找到 Codex CLI，请按 README.md 手动合并 codex.toml。"
elif codex mcp get alibaba-seller >/dev/null 2>&1; then
    echo "已存在 alibaba-seller 配置，保留原配置。请核对启动路径。"
elif codex mcp add alibaba-seller -- /bin/sh "$PWD/start.sh"; then
    echo "已注册到当前用户的 Codex。请重新连接或重启 Codex 后使用。"
else
    echo "注册失败，请按 README.md 手动合并 codex.toml。"
    exit 1
fi
printf '\n按回车键退出'
read -r done
