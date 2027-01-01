"""Offline config checks and a real stdio handshake. Never call shop tools."""
import asyncio
import json
import os
import shlex
import sys
import tomllib
from pathlib import Path, PureWindowsPath

from mcp import Client, StdioServerParameters
from generate_config import examples

BASE = Path(__file__).resolve().parent


def check(files, cmd, args):
    for name, key in (("mcp.json", "mcpServers"), ("workbuddy.json", "mcpServers"),
                      ("accio-work.json", "mcpServers"), ("cherry-studio.json", "mcpServers"),
                      ("deepseek-harness.json", "servers"), ("vscode-mcp.json", "servers"),
                      ("claude_desktop_config.json", "mcpServers"), ("codex.toml", "mcp_servers")):
        entry = files[name][key]["alibaba-seller"]
        assert entry["command"] == cmd and entry["args"] == args, name
        if name == "deepseek-harness.json":
            assert entry["transport"] == "stdio"
        elif name not in ("claude_desktop_config.json", "codex.toml"):
            assert entry["type"] == "stdio"
    for name in ("deepseek-harness.txt", "accio-work.txt"):
        assert cmd in files[name].splitlines()
        assert "\n".join(args) in files[name]
    if cmd == "/bin/sh":
        assert shlex.split(files["claude-code.txt"])[-2:] == [cmd, *args]
    else:
        assert all("'" + part.replace("'", "''") + "'" in files["claude-code.txt"]
                   for part in [cmd, *args])


def test_configs():
    example = PureWindowsPath(r"C:\Users\测试 用户\店铺 & 图片")
    exe = example / "环境" / "Scripts" / "python.exe"
    simulated = examples(example, True, exe)
    simulated["codex.toml"] = tomllib.loads(simulated["codex.toml"])
    check(simulated, str(exe), ["-E","-s","-B","-X","utf8",str(example / "launch.py")])
    files = {}
    for name in examples(BASE, os.name == "nt", sys.executable):
        data = (BASE / "agent-config" / name).read_text(encoding="utf-8")
        files[name] = (json.loads(data) if name.endswith(".json") else
                       tomllib.loads(data) if name.endswith(".toml") else data)
    if os.name == "nt":
        cmd, args = sys.executable, ["-E","-s","-B","-X","utf8",str(BASE / "launch.py")]
    else:
        cmd, args = "/bin/sh", [str(BASE / "start.sh")]
    check(files, cmd, args)
    return cmd, args


async def probe(cmd, args):
    # Launch only the known program after validating paths, never arbitrary config.
    async with Client(StdioServerParameters(command=cmd, args=args, env={k: os.environ[k] for k in ("LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME", "PATH") if k in os.environ})) as client:
        result = await client.list_tools()
        tools = {t.name for t in getattr(result, "tools", result)}
        assert len(tools) == 14 and {"alibaba_auth_status", "product_list", "product_upload_image",
                                   "product_preview_similar", "product_create_similar_draft"} <= tools
        print("MCP stdio PASS (14 tools) | 配置检查通过，未调用店铺接口。")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(probe(*test_configs()), timeout=60))
