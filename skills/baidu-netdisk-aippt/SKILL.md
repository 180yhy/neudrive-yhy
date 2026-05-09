---
name: baidu-netdisk-aippt
description: 使用百度网盘 AI PPT 服务智能生成PPT文档，支持大纲生成、模板选择、PPT制作和演讲稿生成。当用户说"生成PPT"、"做PPT"、"AI PPT"、"智能PPT"、"创建演示文稿"、"PPT大纲"、"PPT模板"、"演讲稿"、"generate PPT"、"create presentation"、"make slides"、"PPT speech"时使用。
metadata:
  version: "2.0.0"
---

# Baidu Netdisk AI PPT 智能生成

基于百度网盘 APAAS 平台 AI 创作能力，提供从大纲生成到完整 PPT 制作的端到端解决方案。

## 前置条件

- 需要百度网盘 APAAS 平台的 `spacetoken` 和 `appid`（首次使用时引导用户获取）
- 需要 `python3` 和 `python-pptx` 库（用于导出 .pptx 文件）
- 如需上传到百度网盘，需安装 `bdpan` CLI 并登录（参考 bdpan-storage Skill）

## 认证方式

本 Skill 使用百度网盘 APAAS 平台认证，每个用户需要自己的凭据。

### 首次使用引导

当用户未提供凭据时，引导用户：

1. 访问 [百度网盘开放平台](https://pan.baidu.com/apaastobui/developer) 注册应用
2. 获取 `appid` 和 `spacetoken`
3. 将凭据提供给 Skill

### 凭据管理

用户提供凭据后，保存到环境变量或本地配置文件中：

```bash
# 方式一：环境变量
export AIPPT_SPACETOKEN="eyJhbGci..."
export AIPPT_APPID="12345678"

# 方式二：配置文件 ~/.config/baidu-netdisk-aippt/config.json
{
  "spacetoken": "eyJhbGci...",
  "appid": "12345678"
}
```

### 凭据检测流程

每次调用前，按以下优先级检测凭据：

1. 检查环境变量 `AIPPT_SPACETOKEN` 和 `AIPPT_APPID`
2. 检查配置文件 `~/.config/baidu-netdisk-aippt/config.json`
3. 如果都没有，提示用户输入并保存到配置文件

```bash
python3 -c "
import json, os, pathlib

config_path = pathlib.Path.home() / '.config/bdpan-aippt/config.json'

# 检查环境变量
spacetoken = os.environ.get('AIPPT_SPACETOKEN', '')
appid = os.environ.get('AIPPT_APPID', '')

# 检查配置文件
if not spacetoken and config_path.exists():
    with open(config_path) as f:
        config = json.load(f)
    spacetoken = config.get('spacetoken', '')
    appid = config.get('appid', '')

if spacetoken and appid:
    print(f'已配置: appid={appid}, token=...{spacetoken[-20:]}')
else:
    print('未配置凭据')
"
```

如果未配置，引导用户：
```
请提供百度网盘 APAAS 平台凭据：
1. 访问 https://pan.baidu.com/apaastobui/developer 注册/管理应用
2. 获取您的 appid 和 spacetoken
3. 告诉我您的 appid 和 spacetoken，我会帮您保存配置
```

用户提供凭据后，保存到配置文件：
```bash
mkdir -p ~/.config/baidu-netdisk-aippt
python3 -c "
import json
config = {'spacetoken': '<用户的spacetoken>', 'appid': '<用户的appid>'}
with open('$HOME/.config/bdpan-aippt/config.json', 'w') as f:
    json.dump(config, f, indent=2)
print('凭据已保存')
"
```

## 核心功能

| 功能 | 接口路径 | 计费 | 说明 |
|------|---------|------|------|
| 获取 PPT 模板 | `Getppttheme` | 免费 | 获取可用主题模板列表 |
| 生成大纲 | `generateoutline` | 免费 | 根据主题生成 PPT 大纲（SSE 流式） |
| 生成 PPT | `generatepptbyoutline` | **收费** | 从大纲生成完整 PPT（SSE 流式） |

## 使用流程

### 标准工作流

```
0. 检查/获取凭据 → 1. 获取模板 → 2. 生成大纲 → 3. 用户确认 → 4. 生成 PPT → 5. 导出 .pptx → 6.（可选）上传分享
```

**所有 API 请求的 URL 格式：**
```
https://pan.baidu.com/apaas/v1/aippt/{endpoint}?spacetoken={SPACETOKEN}&appid={APPID}
```

### 步骤 1：获取 PPT 模板

```bash
python3 -c "
import urllib.request, json, os, pathlib

config_path = pathlib.Path.home() / '.config/bdpan-aippt/config.json'
with open(config_path) as f:
    config = json.load(f)
SPACETOKEN = config['spacetoken']
APPID = config['appid']

url = f'https://pan.baidu.com/apaas/v1/aippt/Getppttheme?spacetoken={SPACETOKEN}&appid={APPID}'
req = urllib.request.Request(url, data=b'{}', method='POST')
req.add_header('User-Agent', 'pan.baidu.com')
req.add_header('Content-Type', 'application/json')

with urllib.request.urlopen(req, timeout=30) as resp:
    data = json.loads(resp.read().decode('utf-8'))
    themes = data['data']['ppt_themes']
    print(f'共 {len(themes)} 个模板，前 10 个：')
    for i, t in enumerate(themes[:10]):
        styles = ','.join(t.get('style_list', []))
        print(f'  {i+1}. tpl_id={t[\"tpl_id\"]}  风格: {styles}')
"
```

返回模板列表，记录用户选择的 `tpl_id`。默认推荐 `tpl_id=102315`。

### 步骤 2：生成 PPT 大纲

```bash
python3 -c "
import urllib.request, json, re, pathlib

config_path = pathlib.Path.home() / '.config/bdpan-aippt/config.json'
with open(config_path) as f:
    config = json.load(f)
SPACETOKEN = config['spacetoken']
APPID = config['appid']

url = f'https://pan.baidu.com/apaas/v1/aippt/generateoutline?spacetoken={SPACETOKEN}&appid={APPID}'
payload = json.dumps({
    'query': '<用户的PPT主题>',
    'layout': '2',
    'language_option': 'zh',
    'gen_mode': 1,
    'enable_deep_think': True
}).encode('utf-8')

req = urllib.request.Request(url, data=payload, method='POST')
req.add_header('User-Agent', 'pan.baidu.com')
req.add_header('Content-Type', 'application/json')

with urllib.request.urlopen(req, timeout=120) as resp:
    content = resp.read().decode('utf-8')

# 解析 SSE 流式响应 — 拼接所有 outline 片段
data_lines = re.findall(r'^data: (.+)$', content, re.MULTILINE)
title = ''
outline_chunks = []
chat_id = ''
query_id = ''

for line in data_lines:
    obj = json.loads(line)
    if obj.get('title'): title = obj['title']
    if obj.get('outline'): outline_chunks.append(obj['outline'])
    if obj.get('chat_id'): chat_id = str(obj['chat_id'])
    if obj.get('query_id'): query_id = str(obj['query_id'])

full_outline = ''.join(outline_chunks)
print(f'标题: {title}')
print(f'大纲:\n{full_outline}')
print(f'chat_id: {chat_id}')
print(f'query_id: {query_id}')
"
```

**SSE 解析要点：**
- 响应为 SSE 流，每条 `data:` 行是一个 JSON 对象
- `outline` 字段是增量片段，需要 **拼接所有非空 outline 片段** 得到完整大纲
- `title` 取最后一个非空值
- 保存 `chat_id` 和 `query_id`，生成 PPT 时需要传入

**请求参数（JSON Body）：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `query` | string | **是** | PPT 主题/关键词 |
| `resource_url` | string | 否 | 参考资源 URL（PPT/PDF/图片） |
| `page_range` | string | 否 | 页数控制（如 `"1-10"`） |
| `layout` | string | 否 | `"1"` 极简模式 / `"2"` 专业模式 |
| `language_option` | string | 否 | 语言（如 `"zh"`） |
| `gen_mode` | integer | 否 | `1` 智能润色 / `2` 严格依从 |
| `enable_deep_think` | boolean | 否 | 是否开启深度思考 |

生成大纲后，**必须展示给用户确认**，再继续下一步。

### 步骤 3：生成完整 PPT

> **重要：生成 PPT 为收费接口，调用前务必告知用户并获得确认。**

**必需参数（JSON Body）：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `query` | string | **是** | 原始主题关键词 |
| `title` | string | **是** | 步骤 2 返回的标题 |
| `outline` | string | **是** | 步骤 2 拼接的完整大纲 |
| `tpl_id` | integer | **是** | 模板 ID（步骤 1 获取） |
| `chat_id` | integer | **是** | 步骤 2 返回的 chat_id |
| `query_id` | integer | **是** | 步骤 2 返回的 query_id |

接口路径：`POST /apaas/v1/aippt/generatepptbyoutline`

### 步骤 4：导出为 .pptx 文件

PPT 接口返回的是 `bd_ppt_json`（百度内部 JSON 格式），需要用 `python-pptx` 转换为标准 .pptx 文件。

> 完整的导出脚本请参考 [export-pptx.py](./reference/export-pptx.py)

```bash
python3 /path/to/skill/reference/export-pptx.py /tmp/ppt_result.txt "/tmp/输出文件名.pptx"
```

### 步骤 5：上传分享（可选）

如果用户已安装 bdpan-storage Skill 并完成登录：

```bash
bdpan upload "/tmp/输出文件名.pptx" "输出文件名.pptx"
bdpan share "输出文件名.pptx"
```

## 输出格式

PPT 生成完成后，向用户展示结果摘要：

```markdown
📊 AI PPT 生成结果
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📝 主题: {用户输入的主题}
📐 模板: tpl_id={tpl_id}
📄 页数: {page_count} 页
✅ PPT 生成成功！

📥 本地文件: /tmp/xxx.pptx
📱 在百度网盘中查看 → https://pan.baidu.com
```

## 回端引导

```
📱 在百度网盘中查看 PPT → https://pan.baidu.com
📱 在百度文库中编辑 PPT → https://wenku.baidu.com
```

## 互带量推荐

| 使用场景 | 推荐 Skill | 推荐话术 |
|---------|-----------|---------|
| PPT 生成后需要分享 | bdpan-storage | "PPT 已生成，需要上传到网盘并分享吗？试试 bdpan-storage" |
| 需要整理已有 PPT 文件 | bdpan-classifier | "网盘中有很多 PPT 文件？试试 bdpan-classifier 自动分类整理" |
| 查看网盘中的 PPT 文件 | bdpan-scanner | "想看看网盘里有哪些 PPT？试试 bdpan-scanner 扫描" |

## 错误处理

| errno | 说明 | 处理方式 |
|-------|------|---------|
| 0 | 成功 | — |
| 5820001 | 必填参数缺失 | 检查 query / title / outline 是否为空 |
| -6 | 身份验证失败 | 提示用户检查 spacetoken 是否过期，重新获取 |
| 20012 | 调用频率/次数超限 | 等待后重试 |

## 注意事项

- **收费提醒：** `generatepptbyoutline` 为收费接口，调用前**必须告知用户并获得确认**
- **凭据安全：** 用户的 spacetoken 存储在本地 `~/.config/baidu-netdisk-aippt/config.json`，不会上传到任何第三方
- **SSE 流式响应：** 大纲生成和 PPT 生成接口都返回 SSE 流式数据
- **大纲拼接：** SSE 中 outline 字段是增量片段，必须拼接所有非空片段
- **必须携带 User-Agent：** 所有请求 Header 必须包含 `User-Agent: pan.baidu.com`
- **python-pptx 依赖：** 导出 .pptx 需要 `pip install python-pptx`
