# 阿里巴巴国际站上图助手

这是 [YoTro/alibaba-seller-mcp 0.3.0](https://github.com/YoTro/alibaba-seller-mcp/tree/187ed1248bd3461627293fe212e430e27bb53665) 的 Mac 单店精简版，沿用原项目 MIT 许可。面向 Alibaba.com 国际站卖家。支持本机 stdio MCP，图片通过开放平台上传。日常操作无需控制鼠标键盘，也不需要 Anthropic API Key。

**上传图片只会写入图片银行。** 如要关联新商品，可以另建商品草稿。此版本禁用了真实发布、覆盖在售商品和通用 API 调用，也没有接入浏览器自动化。重复提交同一份已成功的类似款预览，会返回已有草稿编号。

## 下载和接入其他 Agent

同一台 Mac、同一系统用户可以复用现有目录和店铺授权。每个客户端分别注册一次。仓库和 ZIP 均不含任何店铺凭据。仅支持本地标准输入输出（stdio），要求客户端能启动本机进程。GitHub 地址用于下载，不能填进只接受远程 MCP URL 的输入框。

1. 登录有访问权限的 GitHub 账号，到 [Releases](https://github.com/LL61109/alibaba-seller-mcp/releases/latest) 下载 `alibaba-seller-mcp-mac.zip`，解压至长期使用的目录。也可以在终端执行 `gh repo clone LL61109/alibaba-seller-mcp`。
2. 新 Mac 先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，有 Homebrew 时可执行 `brew install uv`。在解压目录运行 `/bin/sh start.sh --selftest`，确认输出 `MCP mock PASS`。首次会安装 Python 3.12 和固定版本依赖。
3. 双击 **生成接入配置.command**，或在项目目录运行 `/bin/sh start.sh --config`。打开生成的 `agent-config` 文件夹，根据下表操作。移动目录后要重新生成并更新客户端里的启动路径。
4. 新电脑首次使用请按下节授权。重新连接客户端后先说“调用 alibaba_auth_status 确认店铺，再用 product_list 列出前 5 款。只读，不上传，不创建草稿”。

| 客户端 | 接入方式 |
| --- | --- |
| Codex | 双击「接入Codex.command」，或合并生成的 `codex.toml` 到 `~/.codex/config.toml` |
| [Claude Code](https://code.claude.com/docs/en/mcp) | 在终端运行 `claude-code.txt` 里的命令，用 `claude mcp get alibaba-seller` 查看 |
| Claude Desktop | 将 `claude_desktop_config.json` 中的 alibaba-seller 条目合并进客户端同名配置 |
| Cursor 等使用 mcpServers 的客户端 | 将 `mcp.json` 中的 alibaba-seller 条目合并到 MCP 配置 |
| VS Code | 将 `vscode-mcp.json` 的 servers 条目合并到工作区 `.vscode/mcp.json` |

保留其他已有的 MCP 服务。生成器只创建示例文件，不会替你改其他应用。配置文件内有本机绝对路径，无需分享。接入的 Agent 可以用本机现有授权读取商品、上传图片和创建草稿，仅接入可信客户端。

## 店铺授权

1. 进入 [Alibaba.com 开放平台](https://open.alibaba.com/app/index.htm)，在应用控制台确认已有应用的 App Key、App Secret、登记回调 URL 和 [图片银行上传权限](https://developer.alibaba.com/docs/api.htm?apiId=24463)（方法名 `alibaba.icbu.photobank.upload`）。普通卖家登录不能代替应用授权。若没有对应权限，需要在平台申请，能否开通取决于应用资格。
2. 双击 **授权店铺.command**。在本机终端输入 App Key 和 App Secret，密钥不回显。控制台保存的地址为 `https://127.0.0.1:8721/callback` 时，回调 URL 直接按回车。浏览器里确认店铺并授权，跳转到本机后可能显示无法连接。在地址栏按 ⌘L、⌘C，复制带 code 和 state 的完整回调网址，仅粘贴到该终端并按回车。无需安装证书。若地址栏没有 code 或 state，请检查授权结果和已登记的回调地址。程序为本机 HTTPS 回调预留端口，手动复制一次即可。如控制台确实登记了 `http://127.0.0.1:8721/callback`，请输入该 HTTP 地址，脚本会自动接收。请勿分享密钥、回调网址或令牌。
3. 将图片放进 products 下的 SKU 文件夹。可用 01.jpg、02.jpg 等补零编号。每次先确认 alibaba_auth_status 的账户，再执行写操作。

## 眼镜上新 · 发布类似产品

每次从本店一条已发布商品读取最新参数，通过 API 组装一条**新草稿**。不需要手写 JSON 或另建发布模板。无需打开卖家后台操作“发布类似产品”按钮。字段复用范围由开放平台返回的数据决定，无法保证与后台一键复制完全相同。

### 第一次选择母款

授权后，可先让 Agent 调用 product_list 列出本店商品，再用 product_reference 按 ID 检查型号、材质与配色。同一标题可能有不同的配色。选好后，将完整商品链接或数字 ID 交给 Agent。

> 用 alibaba-seller 的 product_reference 读取这条已发布的眼镜，设为默认母款（remember=true），列出名称、可选材质和颜色。只设置母款，不创建草稿。

只记录商品 ID 和类目 ID，保存在当前授权对应的本机目录。重新授权后请重新指定母款。若类目未能自动识别，请向 Agent 补充数字类目 ID。一次性参考别的商品可在预览时指定 source，不会覆盖默认母款。

### 以后每一款

把主图和详情图按文件名排序放在 products 下，例如：

```text
products/
  E502/
    main/01.jpg
    main/02.jpg
    detail/01.jpg
```

直接告诉 Agent 真实的新款参数。以下数据仅作演示。

> 用默认母款发布类似产品。新款 E502，TR90 镜框，黑色和金色，镜片宽 52 mm、鼻梁 18 mm、镜腿 145 mm，图片在 E502 文件夹。根据这些事实拟英文标题，沿用原价和起订量。先给我看差异，暂不上传。

确认后可说“使用刚才的预览上传并生成一份新草稿”。如果有多款，每个型号建一个文件夹，Agent 可依次处理。只提供新主图时不会沿用旧详情图。

- product_preview_similar 只存本地预览。主图 1 至 6 张，按文件名排序，建议先补零。参数接受常用中文字段名和英文值，也可传类目字段 ID。匹配不到的常用尺寸可写入该类目支持的自定义属性。镜框材质和镜框颜色若属于销售规格，会写入 saleProp 并关联每个 SKU。通过 colors 提供镜框颜色，parameters 可同时填写固定的镜框材质、镜片材质等。每款允许一个规格有多个值，不自动生成多个维度的全部排列组合，也不分配每个颜色的专属图片。销售规格请显式填写，避免沿用旧款。
- 核对预览里的材质、尺寸、品牌、价格、起订量、交期、单位和缺失项。沿用的类目属性仍可能含前款规格，可在 parameters 覆盖或用 omit 排除。price_tiers 可覆盖支持阶梯价的类目，按原币种传入起订量和单价。旧商品 ID、旧主图、详情图、旧 SKU、库存、旧标题和详细介绍不会直接复制。未提供的新文案不会自动补写。
- product_create_similar_draft 按预览编号上传并建草稿。预览 24 小时有效，图片或类目规则变化需重新预览。重复调用已成功的同一预览会返回原草稿 ID。提交中断后先核对图片银行和草稿箱。预览与提交记录保存在当前授权的 previews 文件夹。
- 所需权限包括 alibaba.icbu.product.list、alibaba.icbu.product.schema.render、alibaba.icbu.product.schema.get、alibaba.icbu.photobank.upload 和 alibaba.icbu.product.schema.add.draft。自动查类目可能额外用到 alibaba.icbu.product.id.encrypt、alibaba.icbu.product.get。以应用控制中心授予的实际接口为准，不能用正式发布接口代替草稿接口。

## 仅上传图片的指令

> 用 alibaba-seller 列出 SKU001 文件夹里的图片，按文件名排序，检查尺寸和文件格式。确认店铺已授权后逐张上传到图片银行，返回文件名、file_id、链接、是否复用及失败原因。只上传图片，不创建草稿，不操作浏览器。

list_local_images 递归列出图片，read_local_media 检查文件。product_upload_image 每次上传一张，可选 group_id 指定图片银行分组。Agent 根据清单循环调用。缓存按本次授权、图片内容和分组复用。缓存命中不会向远端检查图片是否已被删除。网络超时先核对图片银行或草稿箱，避免重复提交。

## 进阶用法 · 从完整商品资料新建草稿（类似款无需此步骤）

先用 product_get_schema 和 category_get_attributes 查询实际类目要求。把资料保存为 products/SKU001/product.json，图片路径相对于这个 JSON 文件。以下仅演示结构，需替换真实类目、标题、属性和价格等资料。

```json
{
  "category_id": "替换为真实类目ID",
  "language": "en_US",
  "fields": {"productTitle": "Replace with your product title"},
  "main_images": ["main/01.jpg", "main/02.jpg"],
  "detail_images": ["detail/01.jpg"]
}
```

调用 product_create_draft，传入 manifest_path 为 SKU001/product.json。主图最多 6 张，依次上传并绑定到新草稿。若之前上传到指定图片分组，应在清单中使用相同的 photobank_group_id。检查 product_id、biz_success 和 missing_required。product_render_draft 只返回草稿字段名和类型，图片效果仍需在店铺中查看。草稿需另外开通对应的 schema.get、schema.add.draft 等接口，以本店应用权限和实际网关响应为准。

## 本机运行与权限

- 安装 uv 后在本目录运行 `/bin/sh start.sh --selftest`，首次会安装 Python 3.12 及 requirements.txt 固定版本依赖。自检使用临时图片、虚拟账号和模拟 HTTP 响应，看到 MCP mock PASS 表示本地流程通过。它不能验证真实店铺权限。
- 本版沿用上游的 open-api.alibaba.com 网关，图片走 /sync，授权换令牌及商品接口走 /rest。公开的旧版 TOP 接口页展示的是另一套网关和签名配置。仅持旧平台应用的用户需先核对是否支持这些端点。
- MCP 只允许从 products 读取商品素材。接入该服务的 Agent 可在授权店铺上传图片和创建草稿，请仅连接可信客户端。凭据及令牌保存在 ~/Library/Application Support/AlibabaSellerMCP 的本地明文文件中，权限限当前用户。重新授权会使用独立缓存，旧授权目录仍保留。切换店铺前关闭所有连接，完成授权后再重启。
- 如需停用，执行 `codex mcp remove alibaba-seller` 并移除其他客户端对应配置。在平台撤销授权后，可自行清理上述本机凭据目录。请勿分享个人凭据目录或打包真实商品资料。
