"""Desktop launcher for YoTro/alibaba-seller-mcp. OAuth runs outside the MCP session."""
import getpass
import json
import os
import secrets
import socket
import sys
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from alibaba_seller_mcp.alibaba.auth import SellerAuth
from alibaba_seller_mcp.alibaba.client import AlibabaClient
from alibaba_seller_mcp.alibaba.errors import AlibabaAPIError
from alibaba_seller_mcp.config import Config
from alibaba_seller_mcp.storage import TokenStore, atomic_write

ROOT = Path(__file__).resolve().parent
PRODUCTS = ROOT / "products"
STORE = (Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "AlibabaSellerMCP" if os.name == "nt"
         else Path.home() / "Library/Application Support/AlibabaSellerMCP")
CURRENT = STORE / "current.json"
DEFAULT_REDIRECT = "https://127.0.0.1:8721/callback"


def config():
    data = json.loads(CURRENT.read_text(encoding="utf-8")) if CURRENT.exists() else {}
    return Config(app_key=data.get("key", ""), app_secret=data.get("secret", ""),
                  redirect_uri=data.get("redirect", ""), state_dir=STORE / data.get("profile", "empty"),
                  allowed_paths=(PRODUCTS,))


def receive_callback(target, nonce, url):
    """Open the seller consent page after reserving the registered loopback port."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from time import monotonic

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            parts=urlsplit(self.path)
            params=parse_qs(parts.query)
            if (self.headers.get("Host")!=target.netloc or parts.path!=target.path
                    or params.get("state")!=[nonce] or len(params.get("code",[]))!=1):
                self.send_error(400,"Invalid authorization response")
                return
            self.server.captured=target._replace(query=parts.query)
            self.send_response(200)
            self.send_header("Content-Type","text/plain; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.end_headers()
            self.wfile.write("已接收回调。请返回终端查看店铺授权结果。".encode())

    class LocalServer(HTTPServer):
        captured=None
        def get_request(self):
            sock,addr=super().get_request()
            sock.settimeout(3)
            return sock,addr

    try:
        listener=LocalServer(("127.0.0.1",8721),Callback)
    except OSError:
        raise ValueError("本机 8721 端口不可用，未打开授权页。请先检查端口占用。") from None
    with listener:
        listener.timeout=1
        print("请在浏览器核对店铺并授权。本机将自动接收回调，等待 5 分钟。")
        if not webbrowser.open(url):
            print(url)
        deadline=monotonic()+300
        while listener.captured is None and monotonic()<deadline:
            listener.handle_request()
        if listener.captured is None:
            raise ValueError("等待本机回调超时，请核对回调地址后重试。")
        return listener.captured


def authorize():
    print("国际站单店授权。请在本机输入，密钥和回调地址不会回显。")
    print("授权成功会切换本机当前店铺。请先关闭已连接的 MCP 会话。")
    key = input("App Key > ").strip()
    secret = getpass.getpass("App Secret > ").strip()
    redirect = input(f"回调 URL（回车默认 {DEFAULT_REDIRECT}）> ").strip() or DEFAULT_REDIRECT
    target = urlsplit(redirect)
    if not key or not secret or not target.hostname or target.fragment or target.username:
        raise ValueError("请检查应用信息和回调地址。")
    if target.scheme != "https" and not (target.scheme == "http" and target.hostname in ("127.0.0.1","localhost")):
        raise ValueError("请使用 HTTPS 或本机回调地址。")
    profile = secrets.token_hex(12)
    cfg = Config(app_key=key, app_secret=secret, redirect_uri=redirect, state_dir=STORE / profile)
    auth = SellerAuth(cfg, AlibabaClient(cfg), TokenStore(cfg.token_store_path))
    nonce = secrets.token_urlsafe(32)
    url = auth.build_authorize_url(state=nonce)
    if redirect == DEFAULT_REDIRECT:
        # Reserve the local port without listening. The browser keeps the URL
        # after redirect. No TLS certificate or trust-store changes are needed.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reserved:
            try:
                reserved.bind(("127.0.0.1", 8721))
            except OSError:
                raise ValueError("本机 8721 端口被占用，未打开授权页。请关闭占用该端口的程序后重试。") from None
            print("请在浏览器核对店铺并同意授权。跳回本机时可能提示无法连接。")
            keys = "Ctrl+L、Ctrl+C" if os.name == "nt" else "⌘L、⌘C"
            print(f"在地址栏按 {keys}，复制以 https://127.0.0.1:8721/callback 开头且含 code 和 state 的完整网址。")
            print("只粘贴到当前终端，不要发给任何人。无需安装证书或忽略浏览器安全警告。")
            if not webbrowser.open(url):
                print(url)
            callback = urlsplit(getpass.getpass("粘贴完整跳转网址并回车（不回显）> ").strip())
    elif redirect=="http://127.0.0.1:8721/callback":
        callback=receive_callback(target,nonce,url)
    else:
        print("请在浏览器核对店铺并同意授权。跳转后复制完整地址。")
        if not webbrowser.open(url):
            print(url)
        callback = urlsplit(getpass.getpass("粘贴跳转后完整地址并回车 > ").strip())
    query = parse_qs(callback.query)
    if (callback.scheme, callback.netloc, callback.path or "/") != (target.scheme, target.netloc, target.path or "/"):
        raise ValueError("回调地址与登记信息不一致。")
    if query.get("state") != [nonce] or len(query.get("code", [])) != 1:
        raise ValueError("回调缺少有效 code 或 state，请重新授权。")
    token = auth.exchange_code(query["code"][0])
    atomic_write(CURRENT, json.dumps(dict(key=key, secret=secret, redirect=redirect, profile=profile)))
    print("授权成功，当前账户为", token["account_key"], "。请重新连接 MCP。")


def serve():
    from alibaba_seller_mcp import server
    if PRODUCTS.is_symlink() or PRODUCTS.is_junction():
        raise RuntimeError("products must be a real directory")
    PRODUCTS.mkdir(exist_ok=True)
    os.chdir(PRODUCTS)
    server.ctx._config = config()
    server.mcp.run()


if __name__ == "__main__":
    if os.name != "nt":
        os.umask(0o077)
    if sys.argv[1:] == ["--authorize"]:
        try:
            authorize()
        except AlibabaAPIError as exc:
            sys.exit(f"授权失败，请核查应用资格、密钥及回调。错误码 {exc.code} / {exc.sub_code}")
        except (ValueError, KeyboardInterrupt, EOFError) as exc:
            sys.exit(str(exc) or "已取消")
        except Exception:
            sys.exit("授权未完成。请核对回调、网络连接和应用状态后重试。")
    elif len(sys.argv) == 1:
        serve()
    else:
        sys.exit("Usage: launch.py [--authorize]")
