# 阿里巴巴国际站上图助手 · v1.1.0

Windows x64 和 macOS 本地 MCP 服务，面向单店卖家。通过 Alibaba.com 开放平台读取母款、上传图片、按新规格生成商品草稿。无需 Agent 操作浏览器填表。基于 [YoTro/alibaba-seller-mcp 0.3.0](https://github.com/YoTro/alibaba-seller-mcp/tree/187ed1248bd3461627293fe212e430e27bb53665) 改编，保留 MIT 许可。

**仅上传图片时，文件进入图片银行。** 生成类似款草稿会将新图片关联到新草稿。已禁用正式发布、覆盖在售商品和通用 API 调用。请核对商品草稿后再自行发布。

## 安装与自检

下载对应系统的 ZIP，完整解压到长期使用的本地文件夹。每台电脑只需安装一份。请在可信电脑上使用，勿将已放入商品资料的目录转发给他人。

| 系统 | 第一次安装 | 授权店铺 | 移动文件夹后重新生成配置 |
| --- | --- | --- | --- |
| Windows 10/11 x64 | 一键安装.bat | 授权店铺.bat | 生成接入配置.bat |
| macOS | 一键安装.command | 授权店铺.command | 生成接入配置.command |

1. 双击对应的安装文件。Windows 如缺少 uv 会调用 WinGet，macOS 如缺少 uv 且已有 Homebrew 会调用 brew。没有相应包管理器时，请先[安装 uv](https://docs.astral.sh/uv/getting-started/installation/)，然后重开安装程序。安装需要联网，会准备 Python 3.12 和依赖。Windows 版原生运行，不需要 WSL。
2. 看到 `MCP mock PASS` 和 `MCP stdio PASS (12 tools)` 后再接入。前者模拟授权、上传与草稿，后者检查配置和服务握手，均不调用店铺 API。若失败，先保留报错并检查网络、目录权限和 uv。Mac 也可在项目目录执行 `/bin/sh start.sh --selftest && /bin/sh start.sh --config`，Windows 在命令提示符中执行 `start.bat --install`。
3. 新电脑首次使用时双击授权文件，步骤见下节。同一台电脑的同一系统用户可以复用有效授权。请勿把旧电脑的凭据目录复制到新电脑。安装、授权和生成配置彼此独立。
4. 现在打开 `agent-config`。以下任选一个或多个客户端，在每个客户端单独添加一次。仅向你信任的本地客户端开放，模型服务可能会处理工具返回的店铺信息。配置都不含店铺密钥。不要把密钥发给 Agent。
5. 在接入的 Agent 新会话里测试「只调用 alibaba-seller 的 alibaba_auth_status 核对店铺，再调用 product_list 查看前 5 款。如果工具不可用就停止，不上传图片、不创建草稿、不操作电脑。」出现实际工具调用记录后核对店铺与商品。

## 三个客户端如何连接

选择 **本地 stdio**。命令框只填可执行文件，参数按顺序逐项填写，含空格的路径仍是一项。单行输入框可用 txt 中的完整启动命令。工作目录和环境变量可留空。每次移动程序目录后重新生成配置并更新已登记路径。多个客户端共用授权，请避免同时提交同一新品。

| 客户端 | 具体操作 |
| --- | --- |
| [Accio Work](https://zh.accio.com/wow/doc-changelog.html) | 在支持自定义 MCP 的桌面版本中，打开设置里的 MCP，添加自定义服务器，选 Stdio (Local)。照 `accio-work.txt` 填。若有 mcpServers JSON 导入入口，可用 `accio-work.json`。 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-manager/README.zh.md) | 在桌面端 Settings 的 MCP 服务器管理中新增 stdio，按 `deepseek-harness.txt` 填写并启用。若手动编辑管理器的 config.servers，可参考 `deepseek-harness.json`，合并其中的 alibaba-seller 条目。该文件仅适用于管理器的 servers 格式。 |
| [WorkBuddy](https://open.workbuddy.cn/docs/connector) | 在支持自定义连接器的桌面端，打开连接器或 MCP，新增本地 MCP。按 `workbuddy.json` 合并 mcpServers 下的条目。有独立命令和参数框时也可照 `accio-work.txt` 填。添加后为当前任务启用。 |
| [DeepSeek 模型 + Cherry Studio](https://github.com/deepseek-ai/awesome-deepseek-agent/blob/main/docs/cherry_studio.zh-CN.md) | 在 Cherry Studio 的模型服务中配置 DeepSeek API Key，选择支持工具调用的模型，再到设置 → MCP 添加 `cherry-studio.json`，在会话里启用服务。模型 API 可能单独计费。 |

客户端菜单会因版本、账号和组织策略而异。如果界面只有 HTTP/SSE 地址、禁用本地进程或只能选内置工具，请换到支持自定义 stdio 的桌面端。GitHub 下载链接不能充当 MCP 服务器地址。DeepSeek 普通聊天网页和手机 App 不在此接入范围。

### 其他 Agent

- Cursor 等支持 mcpServers 的客户端用 `mcp.json`。Claude Desktop 用 `claude_desktop_config.json`。VS Code 取 `vscode-mcp.json` 的 servers 条目合并到 .vscode/mcp.json。
- Codex 用 `codex.toml` 合并到用户 config.toml。Mac 也可双击「接入Codex.command」。[Claude Code](https://code.claude.com/docs/en/mcp) 用户执行 `claude-code.txt` 中的命令，Windows 使用 PowerShell。
- 生成器只写示例文件，不修改客户端设置。请保留已有配置，避免注册两次。重新连接或重启客户端后再检查工具列表。若本机路径改变，重新生成配置即可。

## 批量生成草稿

把每款新眼镜的图片放在 `products` 下独立的型号文件夹，例如 `products/E503/main/01.jpg`。可让 Agent 先用 `product_reference` 选定母款，再调用 `product_preview_batch`，一次传入 1 至 20 款。每款填写 `model`、英文 `title`、`folder`，并按需填写 `parameters`、`colors`、`source`、`main_images`、`detail_images`、`price_tiers`、`omit`、`description`。这些字段与单款预览一致。

预览返回每款属性、图片、缺失项和警告。只有 `ready=true` 才会给出 `batch_id`。核对全部预览后，用 `product_create_batch_drafts(batch_id)` 顺序创建新草稿。每款上传新图到图片银行并关联草稿，原商品不变。发生错误或结果不确定时批次停下，先核对店铺草稿箱和图片银行，再用同一批次编号继续。已确认成功的款式会复用原草稿编号。工具不会正式发布商品，运营人员需要逐款审核草稿后自行发布。

回调地址变更时，Mac 双击 `重新授权.command`，Windows 双击 `重新授权.bat`。在本机终端填入控制台当前登记的完整 HTTPS 回调地址。本入口复用当前系统用户保存的应用密钥并核对原店铺，成功后更新本机保存的回调地址。请仅将带 code 的跳转网址粘贴到该终端。

## 店铺授权

1. 进入 [Alibaba.com 开放平台](https://open.alibaba.com/app/index.htm)，在应用控制台确认已有应用的 App Key、App Secret、登记回调 URL 和 [图片银行上传权限](https://developer.alibaba.com/docs/api.htm?apiId=24463)（方法名 `alibaba.icbu.photobank.upload`）。普通卖家登录不能代替应用授权。若没有对应权限，需要在平台申请，能否开通取决于应用资格。
2. 双击 **授权店铺.bat** 或 **授权店铺.command**。在本机终端输入 App Key 和 App Secret，密钥不回显。控制台保存的地址为 `https://127.0.0.1:8721/callback` 时，回调 URL 直接按回车。浏览器里确认店铺并授权，跳转到本机后可能显示无法连接。在地址栏按 Ctrl+L、Ctrl+C（Mac 用 ⌘L、⌘C），复制带 code 和 state 的完整回调网址，仅粘贴到该终端并按回车。无需安装证书。若地址栏没有 code 或 state，请检查授权结果和已登记的回调地址。程序为本机 HTTPS 回调预留端口，手动复制一次即可。如控制台确实登记了 `http://127.0.0.1:8721/callback`，请输入该 HTTP 地址，脚本会自动接收。请勿分享密钥、回调网址或令牌。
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

- 在本目录运行 Windows 的 `start.bat --selftest` 或 Mac 的 `/bin/sh start.sh --selftest`，首次会安装 Python 3.12 及 requirements.txt 固定版本依赖。自检使用临时图片、虚拟账号和模拟 HTTP 响应，看到 MCP mock PASS 表示本地流程通过。它不能验证真实店铺权限。
- 本版沿用上游的 open-api.alibaba.com 网关，图片走 /sync，授权换令牌及商品接口走 /rest。公开的旧版 TOP 接口页展示的是另一套网关和签名配置。仅持旧平台应用的用户需先核对是否支持这些端点。
- MCP 只允许从 products 读取商品素材。接入该服务的 Agent 可在授权店铺上传图片和创建草稿，请仅连接可信客户端。凭据及令牌以明文保存在当前用户的本地文件夹，Windows 为 `%LOCALAPPDATA%\AlibabaSellerMCP`，Mac 为 `~/Library/Application Support/AlibabaSellerMCP`。请保护系统账号和文件权限。重新授权会使用独立缓存，旧授权目录仍保留。切换店铺前关闭所有连接，完成授权后再重启。
- 如需停用，执行 `codex mcp remove alibaba-seller` 并移除其他客户端对应配置。在平台撤销授权后，可自行清理上述本机凭据目录。请勿分享个人凭据目录或打包真实商品资料。
