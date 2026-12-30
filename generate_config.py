"""Generate examples only. Never edit live MCP clients or access seller credentials."""
import json
import shlex
from pathlib import Path

base = Path(__file__).resolve().parent
folder = base / "agent-config"
if folder.is_symlink():
    raise SystemExit("配置目录不能为软链接。")
folder.mkdir(exist_ok=True)
script = str(base / "start.sh")
command = {"command": "/bin/sh", "args": [script]}
stdio = {"type": "stdio", **command}


def write(name, data):
    dest = folder / name
    if dest.is_symlink():
        raise SystemExit("配置文件不能为软链接。")
    if isinstance(data, dict):
        data = json.dumps(data, indent=2, ensure_ascii=False)
    dest.write_text(data.rstrip() + "\n", encoding="utf-8")


write("mcp.json", {"mcpServers": {"alibaba-seller": stdio}})
write("claude_desktop_config.json", {"mcpServers": {"alibaba-seller": command}})
write("vscode-mcp.json", {"servers": {"alibaba-seller": stdio}})
write("codex.toml", '[mcp_servers.alibaba-seller]\ncommand = "/bin/sh"\nargs = '
      + json.dumps([script], ensure_ascii=False) + '\nstartup_timeout_sec = 60\ntool_timeout_sec = 180')
write("claude-code.txt", "claude mcp add --scope user --transport stdio alibaba-seller -- /bin/sh "
      + shlex.quote(script))
print("配置文件已生成于", folder)
print("请按 README.md 合并所需配置。未修改其他应用的设置。")
