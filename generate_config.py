"""Write examples only, without accessing credentials or editing live clients."""
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path


def examples(base, windows, python):
    if windows:
        cmd = str(python)
        args = ["-E", "-s", "-B", "-X", "utf8", str(base / "launch.py")]
        line = subprocess.list2cmdline([cmd, *args])
        # claude-code.txt is executed in PowerShell.
        quoted = " ".join("'" + s.replace("'", "''") + "'" for s in [cmd, *args])
    else:
        cmd, args = "/bin/sh", [str(base / "start.sh")]
        line = quoted = shlex.join([cmd, *args])
    command = {"command": cmd, "args": args}
    stdio = {"type": "stdio", **command}
    common = {"mcpServers": {"alibaba-seller": stdio}}
    fields = ("名称\nalibaba-seller\n\n类型\nstdio\n\n命令（command）\n" + cmd
              + "\n\n参数（args，每行一项，整条路径算一项）\n" + "\n".join(args)
              + "\n\n只有单行启动命令框时使用下面这一行\n" + line
              + "\n\n环境变量、工作目录均可留空。请勿粘贴店铺密钥或授权回调。")
    return {
        "mcp.json": common,
        "workbuddy.json": common,
        "accio-work.json": common,
        "accio-work.txt": fields,
        "deepseek-harness.json": {"servers": {"alibaba-seller": {
            "transport": "stdio", **command}}},
        "deepseek-harness.txt": fields,
        "cherry-studio.json": common,
        "claude_desktop_config.json": {"mcpServers": {"alibaba-seller": command}},
        "vscode-mcp.json": {"servers": {"alibaba-seller": stdio}},
        "codex.toml": ('[mcp_servers.alibaba-seller]\ncommand = ' + json.dumps(cmd, ensure_ascii=False)
                       + '\nargs = ' + json.dumps(args, ensure_ascii=False)
                       + '\nstartup_timeout_sec = 60\ntool_timeout_sec = 180'),
        "claude-code.txt": "claude mcp add --scope user --transport stdio alibaba-seller -- " + quoted,
    }


def generate(base):
    folder = base / "agent-config"
    if folder.is_symlink() or folder.is_junction():
        raise SystemExit("配置目录不能是链接。")
    folder.mkdir(exist_ok=True)
    for name, data in examples(base, os.name == "nt", sys.executable).items():
        dest = folder / name
        if dest.is_symlink() or dest.is_junction():
            raise SystemExit("配置文件不能是链接。")
        if isinstance(data, dict):
            data = json.dumps(data, indent=2, ensure_ascii=False)
        dest.write_text(data.rstrip() + "\n", encoding="utf-8")
    print("配置文件已生成于", folder)
    print("请按 README.md 合并所需配置。未修改其他应用的设置。")


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent)
