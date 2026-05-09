#!/usr/bin/env python3
"""
知识库文档处理脚本

功能:
1. 从如流知识库抓取文档内容
2. 转换为 Markdown 格式
3. 下载文档中的图片到本地
4. 支持图片分析（需要配置 LLM API-key）

认证方式:
- 个人认证: COMATE_AUTH_TOKEN 环境变量
- 数字员工认证: KU_AK 和 KU_SK 环境变量

图片处理:
- 图片保存到 {doc_id}_images/ 目录
- 图片命名为 image_{id}.png（id 基于 URL hash 生成）
- 配置了 LLM_API_KEY 时额外分析图片内容

用法:
    python fetch_doc.py <doc_guid> [options]
    python fetch_doc.py --url "https://ku.baidu-int.com/..." [options]

示例:
    python fetch_doc.py eIplYaBdVDXA4F
    python fetch_doc.py eIplYaBdVDXA4F -o ./my_docs
    python fetch_doc.py eIplYaBdVDXA4F --no-analyze-images
    python fetch_doc.py eIplYaBdVDXA4F --api-key "your-api-key"
"""

import argparse
import base64
import hashlib
import json
import os
import ssl
import sys
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
from urllib.parse import unquote

# ============================================================================
# 配置
# ============================================================================

# 知识库 API 配置
KU_API_BASE_PERSONAL = 'http://10.11.152.208:8701/api/process/ku'
KU_API_BASE_DIGITAL = 'https://ku.baidu-int.com/wiki/so'

# LLM 配置
LLM_API_BASE = os.getenv('LLM_API_BASE', 'https://qianfan.baidubce.com/v2')
LLM_API_KEY = os.getenv('LLM_API_KEY', '')
LLM_MODEL = os.getenv('LLM_MODEL', 'ernie-5.0')

# 内网图片域名
INTRANET_IMAGE_DOMAINS = [
    'weiyun.baidu.com',
    'rte.weiyun.baidu.com',
]

# SSL 上下文
SSL_CONTEXT = ssl.create_default_context()
SSL_CONTEXT.check_hostname = False
SSL_CONTEXT.verify_mode = ssl.CERT_NONE
if hasattr(ssl, 'OP_LEGACY_SERVER_CONNECT'):
    SSL_CONTEXT.options |= ssl.OP_LEGACY_SERVER_CONNECT


# ============================================================================
# 工具函数
# ============================================================================

def generate_image_id(url: str) -> str:
    """基于 URL 生成图片 ID（6位 hash）"""
    return hashlib.md5(url.encode()).hexdigest()[:6]


# ============================================================================
# 认证客户端
# ============================================================================

class KuAuthClient:
    """知识库认证客户端"""

    def __init__(self):
        self.token = self._get_comate_token()
        self.ak = None
        self.sk = None
        self.base_url = KU_API_BASE_PERSONAL
        self.use_digital_auth = False

    def _get_comate_token(self) -> str:
        """获取 Comate 认证 Token"""
        # 优先从环境变量获取
        token = os.getenv('COMATE_AUTH_TOKEN')
        if token:
            return token.strip()

        # 从登录文件获取
        login_file = Path.home() / '.comate' / 'login'
        if login_file.exists():
            with open(login_file, 'r', encoding='utf-8') as f:
                token = f.read().strip()
                if token:
                    return token

        return ""

    def _get_headers(self) -> Dict[str, str]:
        """构建请求头"""
        headers = {
            'Content-Type': 'application/json',
            'x-ac-Authorization': self.token
        }
        if self.use_digital_auth:
            headers['ak'] = self.ak
            headers['sk'] = self.sk
        return headers

    def query_content(self, doc_id: str = None, url: str = None) -> Dict[str, Any]:
        """查询文档正文内容"""
        if not doc_id and not url:
            raise ValueError("doc_id 和 url 至少提供一个")

        data = {"showDocInfo": True}
        if doc_id:
            data["docId"] = doc_id
        if url:
            data["url"] = url

        return self._request("/ku/openapi/queryContent", data)

    def _request(self, endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """发送 HTTP 请求"""
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers=headers,
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                result = json.loads(response.read().decode('utf-8'))

            response_code = result.get('code') or result.get('returnCode')
            if response_code in [403, 60413]:
                if not self.use_digital_auth:
                    self._switch_to_digital_auth()
                    return self._request(endpoint, data)

            return result

        except urllib.error.HTTPError as e:
            if e.code == 403 and not self.use_digital_auth:
                self._switch_to_digital_auth()
                return self._request(endpoint, data)
            try:
                result = json.loads(e.read().decode('utf-8'))
                response_code = result.get('code') or result.get('returnCode')
                if response_code in [403, 60413] and not self.use_digital_auth:
                    self._switch_to_digital_auth()
                    return self._request(endpoint, data)
                return result
            except:
                raise
        except Exception as e:
            if not self.token and not self.use_digital_auth:
                self._switch_to_digital_auth()
                return self._request(endpoint, data)
            raise

    def _switch_to_digital_auth(self):
        """切换到数字员工身份认证"""
        print("\n🔄 个人身份认证失败，尝试切换到数字员工身份认证...")
        print("💡 如需使用个人身份认证，请设置环境变量：")
        print("   export COMATE_AUTH_TOKEN=\"your-token\"")
        print("   Token获取: https://console.cloud.baidu-int.com/onetool/auth-manage/my-services")

        self.ak = os.getenv('KU_AK', '')
        self.sk = os.getenv('KU_SK', '')

        if not self.ak or not self.sk:
            raise ValueError("认证失败：请设置 COMATE_AUTH_TOKEN 或 KU_AK/KU_SK 环境变量")

        self.base_url = KU_API_BASE_DIGITAL
        self.use_digital_auth = True
        print("✅ 已切换到数字员工身份认证\n")


# ============================================================================
# JSON 转 Markdown
# ============================================================================

class KuJsonToMarkdown:
    """知识库文档 JSON 转 Markdown 转换器

    支持的块类型:
    - title, heading, paragraph
    - unordered-list-item, ordered-list-item, bulleted-list, numbered-list, todo-list-item
    - table（纯文本/HTML合并单元格/图片矩阵描述性文本）
    - image, image-gallery
    - code, block-code, inline-code
    - quote, blockquote, callout
    - divider, hr
    - inline-formula, formula
    - attachment, embed, diagram, mindmap
    - layout-group, layout-cell
    - table-of-contents
    - card, card-item（扁平化处理）
    - mention（行内链接）
    - link
    """

    # 表格中图片数量阈值，超过此值转为描述性文本
    TABLE_IMAGE_THRESHOLD = 1

    def __init__(self, doc_id: str = "", image_map: Dict[str, str] = None,
                 url_mapping: Dict[str, str] = None):
        self.lines = []
        self.image_urls = []  # 收集所有图片 URL
        self.doc_id = doc_id
        self.image_map = image_map or {}  # 图片描述映射
        self.url_mapping = url_mapping or {}  # 图片 URL -> 本地路径映射

    def convert(self, raw, add_title=True) -> Tuple[str, List[str]]:
        """将 JSON 转换为 Markdown，返回 (markdown, image_urls)"""
        content, title = self._extract_content_and_title(raw)
        if add_title and title:
            self.lines.append(f"# {title}")
            self.lines.append("")
        self._render_blocks(content)
        return self._cleanup("\n".join(self.lines)), self.image_urls

    def _extract_content_and_title(self, raw):
        """提取内容和标题"""
        title = None
        content = raw

        if isinstance(raw, dict):
            result = raw.get("result")
            if isinstance(result, dict):
                content = result.get("content", [])
                doc_info = result.get("docInfo", {})
                if isinstance(doc_info, dict):
                    title = doc_info.get("title") or title
                title = result.get("title") or title
            elif "content" in raw:
                content = raw.get("content", [])

        if isinstance(content, dict):
            content = [content]
        if not isinstance(content, list):
            raise ValueError("Unsupported JSON format")
        return content, title

    def _render_blocks(self, blocks):
        """渲染多个块"""
        for block in blocks:
            self._render_block(block)

    def _render_block(self, block):
        """渲染单个块，支持所有 morpho 块类型"""
        if not isinstance(block, dict):
            return

        btype = block.get("type")

        # ---- 基础类型 ----
        if btype == "title":
            text = self._inline_text(block.get("children", []))
            if text:
                self._add_line(f"# {text}")
                self._add_blank()
            return

        if btype == "heading":
            level = int(block.get("level", 1) or 1)
            level = max(1, min(level, 6))
            order = (block.get("order") or "").strip()
            text = self._inline_text(block.get("children", []))
            if text:
                prefix = f"{order} " if order and not text.startswith(order) else ""
                self._add_line(f"{'#' * level} {prefix}{text}".rstrip())
                self._add_blank()
            return

        if btype == "paragraph":
            text = self._inline_text(block.get("children", []))
            if text:
                self._add_line(text)
                self._add_blank()
            return

        # ---- 列表类型 ----
        if btype == "unordered-list-item":
            depth = int(block.get("depth", 0) or 0)
            text = self._inline_text(block.get("children", []))
            if text:
                indent = "  " * max(0, depth)
                self._add_line(f"{indent}- {text}")
            return

        if btype == "ordered-list-item":
            depth = int(block.get("depth", 0) or 0)
            index = int(block.get("index", 1) or 1)
            text = self._inline_text(block.get("children", []))
            if text:
                indent = "  " * max(0, depth)
                marker = self._ordered_marker(depth, index)
                self._add_line(f"{indent}{marker} {text}")
            return

        if btype == "bulleted-list":
            for child in block.get("children", []):
                if isinstance(child, dict) and child.get("type") == "list-item":
                    text = self._inline_text(child.get("children", []))
                    if text:
                        self._add_line(f"- {text}")
            self._add_blank()
            return

        if btype == "numbered-list":
            for idx, child in enumerate(block.get("children", []), 1):
                if isinstance(child, dict) and child.get("type") == "list-item":
                    text = self._inline_text(child.get("children", []))
                    if text:
                        depth = child.get("depth", 0)
                        marker = self._ordered_marker(depth, idx)
                        indent = "  " * max(0, depth)
                        self._add_line(f"{indent}{marker} {text}")
            self._add_blank()
            return

        if btype == "todo-list-item":
            checked = block.get("checked", False)
            text = self._inline_text(block.get("children", []))
            if text:
                checkbox = "[x]" if checked else "[ ]"
                self._add_line(f"- {checkbox} {text}")
            return

        # ---- 引用和标注类型 ----
        if btype in ("blockquote", "quote"):
            quote_text = self._block_text(block.get("children", []))
            if quote_text:
                for line in quote_text.splitlines():
                    self._add_line(f"> {line}" if line else ">")
                self._add_blank()
            return

        if btype == "callout":
            emoji = block.get("emoji", "")
            text = self._block_text(block.get("children", []))
            if text:
                lines = text.split("\n")
                for idx, line in enumerate(lines):
                    if emoji and idx == 0:
                        self._add_line(f"> {emoji} {line}")
                    else:
                        self._add_line(f"> {line}")
                self._add_blank()
            return

        # ---- 代码类型 ----
        if btype == "code":
            language = block.get("language", "")
            code = self._inline_text(block.get("children", []))
            self._add_line(f"```{language}")
            self._add_line(code)
            self._add_line("```")
            self._add_blank()
            return

        if btype == "block-code":
            language = block.get("language", "")
            code_lines = []
            for child in block.get("children", []):
                if isinstance(child, dict):
                    if child.get("type") == "block-code-line":
                        code_lines.append(self._inline_text(child.get("children", [])))
                    elif "text" in child:
                        code_lines.append(child["text"])
            code = "\n".join(code_lines)
            self._add_line(f"```{language}")
            self._add_line(code)
            self._add_line("```")
            self._add_blank()
            return

        if btype == "inline-code":
            text = self._inline_text(block.get("children", []))
            if text:
                self._add_line(f"`{text}`")
                self._add_blank()
            return

        # ---- 图片类型 ----
        if btype == "image":
            self._render_image(block)
            return

        if btype == "image-gallery":
            for idx, child in enumerate(block.get("children", []), 1):
                if isinstance(child, dict) and child.get("type") == "image":
                    self._render_image(child)
            return

        # ---- 表格 ----
        if btype == "table":
            self._render_table(block)
            self._add_blank()
            return

        # ---- mention / link ----
        if btype == "mention":
            mention = self._render_mention(block)
            if mention:
                self._add_line(mention)
                self._add_blank()
            return

        if btype == "link":
            href = block.get("href", "")
            text = self._inline_text(block.get("children", [])) or block.get("title", href)
            if href:
                self._add_line(f"[{text}]({href})")
                self._add_blank()
            return

        # ---- 分隔线 ----
        if btype in ("divider", "hr"):
            self._add_line("---")
            self._add_blank()
            return

        # ---- 公式 ----
        if btype == "inline-formula":
            formula = block.get("formula", "") or self._inline_text(block.get("children", []))
            if formula:
                self._add_line(f"${formula}$")
                self._add_blank()
            return

        if btype == "formula":
            formula = block.get("formula", "") or self._inline_text(block.get("children", []))
            if formula:
                self._add_line(f"$$\n{formula}\n$$")
                self._add_blank()
            return

        # ---- 附件和嵌入 ----
        if btype == "attachment":
            name = block.get("name", "附件")
            url = block.get("url", "")
            size = block.get("size", "")
            line = f"📎 [{name}]({url})"
            if size:
                line += f" ({size})"
            self._add_line(line)
            self._add_blank()
            return

        if btype == "embed":
            embed_type = block.get("embedType", "embed")
            url = block.get("url", "")
            title = block.get("title", "嵌入内容")
            self._add_line(f"🔗 [{title}]({url}) [{embed_type}]")
            self._add_blank()
            return

        if btype == "diagram":
            title = block.get("title", "流程图")
            self._add_line(f"**流程图**: {title}")
            self._add_blank()
            return

        if btype == "mindmap":
            title = block.get("title", "思维导图")
            self._add_line(f"**思维导图**: {title}")
            self._add_blank()
            return

        # ---- 布局类型 ----
        if btype == "layout-group":
            for child in block.get("children", []):
                if isinstance(child, dict) and child.get("type") == "layout-cell":
                    self._render_block(child)
            return

        if btype == "layout-cell":
            self._render_blocks(block.get("children", []))
            return

        # ---- 目录 ----
        if btype == "table-of-contents":
            self._add_line("[目录]")
            self._add_blank()
            return

        # ---- 卡片类型（扁平化处理） ----
        if btype == "card":
            for child in block.get("children", []):
                if isinstance(child, dict) and child.get("type") == "card-item":
                    self._render_block(child)
            return

        if btype == "card-item":
            self._render_blocks(block.get("children", []))
            return

        # ---- 其他：递归处理 children ----
        children = block.get("children")
        if isinstance(children, list):
            self._render_blocks(children)

    def _render_mention(self, node):
        """渲染 mention 链接"""
        name = (node.get("mentionName") or "").strip() or "mention"
        token = (node.get("mentionToken") or "").strip()
        mention_id = (node.get("mentionId") or "").strip()
        if token:
            # mentionToken格式: zsk$$encoded_url
            if "$$" in token:
                encoded_url = token.split("$$", 1)[1]
                url = unquote(encoded_url)
                return f"[{name}]({url})"
        if mention_id:
            return f"[{name}](doc:{mention_id})"
        return name

    def _render_image(self, block):
        """渲染图片块"""
        src = block.get("src", "").strip()
        caption = block.get("caption", "").strip()

        if src:
            # 收集图片 URL
            self.image_urls.append(src)

            # 生成图片 ID
            img_id = generate_image_id(src)

            # 获取本地路径
            local_path = self.url_mapping.get(src, f"./{self.doc_id}_images/image_{img_id}.png")

            # 检查是否有分析结果
            if src in self.image_map:
                description = self.image_map[src]
                label = f"**{caption}** ({img_id})" if caption else f"**图片 {img_id}**"
                self._add_line(f"\n{label}")
                self._add_line(f"- 描述: {description}")
                self._add_line(f"- 文件: {local_path}")
                self._add_blank()
            else:
                label = f"**{caption}** ({img_id})" if caption else f"**图片 {img_id}**"
                self._add_line(f"\n{label}")
                self._add_line(f"- 文件: {local_path}")
                self._add_blank()

    def _inline_text(self, children, block_mode=False):
        """提取内联文本"""
        if isinstance(children, str):
            return children.strip()
        if isinstance(children, dict):
            return self._inline_text([children])
        if not isinstance(children, list):
            return ""

        parts = []
        for child in children:
            rendered = self._inline_node(child)
            if not rendered:
                continue
            is_image = isinstance(child, dict) and child.get("type") == "image"
            if is_image and parts:
                parts.append("\n")
            parts.append(rendered)

        text = "".join(parts)
        return text.replace("\u00a0", " ").strip()

    def _inline_node(self, node):
        """渲染内联节点"""
        if isinstance(node, str):
            return node
        if not isinstance(node, dict):
            return ""

        ntype = node.get("type")

        if ntype == "mention":
            return self._render_mention(node)

        if ntype == "link":
            href = node.get("href", "")
            text = self._inline_text(node.get("children", [])) or node.get("title", href)
            return f"[{text}]({href})" if href else text

        if ntype == "image":
            src = (node.get("src") or "").strip()
            if not src:
                return ""
            self.image_urls.append(src)
            img_id = generate_image_id(src)
            local_path = self.url_mapping.get(src, f"./{self.doc_id}_images/image_{img_id}.png")
            return f"[图片 {img_id}]({local_path})"

        if ntype == "inline-code":
            text = node.get("text", "") or self._inline_text(node.get("children", []))
            return f"`{text}`"

        if ntype == "inline-formula":
            formula = node.get("formula", "") or self._inline_text(node.get("children", []))
            return f"${formula}$" if formula else ""

        if ntype == "ordered-list-item":
            depth = int(node.get("depth", 0) or 0)
            index = int(node.get("index", 1) or 1)
            text = self._inline_text(node.get("children", []), block_mode=True).strip()
            if not text:
                return ""
            marker = self._ordered_marker(depth, index)
            indent = "&nbsp;&nbsp;" * max(0, depth)
            return f"{indent}{marker} {text}"

        if ntype == "unordered-list-item":
            depth = int(node.get("depth", 0) or 0)
            text = self._inline_text(node.get("children", []), block_mode=True).strip()
            if not text:
                return ""
            indent = "&nbsp;&nbsp;" * max(0, depth)
            return f"{indent}- {text}"

        if ntype == "paragraph":
            return self._inline_text(node.get("children", []), block_mode=True)

        if "text" in node:
            text = str(node.get("text", ""))
            return self._apply_marks(node, text)

        children = node.get("children")
        if isinstance(children, list):
            return self._inline_text(children, block_mode=True)
        return ""

    def _apply_marks(self, leaf, text):
        """应用文本格式标记"""
        if not text:
            return ""
        out = text
        if leaf.get("bold"):
            out = f"**{out}**"
        if leaf.get("italic"):
            out = f"*{out}*"
        if leaf.get("code"):
            out = f"`{out}`"
        if leaf.get("del") or leaf.get("strikethrough"):
            out = f"~~{out}~~"
        return out

    def _ordered_marker(self, depth, index):
        """生成有序列表标记（奇数层级字母，偶数层级数字）"""
        index = max(1, index)
        if depth % 2 == 1:
            if index <= 26:
                return f"{chr(ord('a') + index - 1)}."
            return f"a{index}."
        return f"{index}."

    def _block_text(self, blocks):
        """渲染块文本（创建临时转换器，避免污染主状态）"""
        if not isinstance(blocks, list):
            return ""
        temp = KuJsonToMarkdown(
            doc_id=self.doc_id,
            image_map=self.image_map,
            url_mapping=self.url_mapping
        )
        temp._render_blocks(blocks)
        # 合并临时转换器收集的图片URL到主转换器
        for url in temp.image_urls:
            if url not in self.image_urls:
                self.image_urls.append(url)
        return temp._cleanup("\n".join(temp.lines)).strip()

    def _render_table(self, table):
        """渲染表格（支持纯文本/图片矩阵描述性文本/合并单元格 Markdown）"""
        rows = table.get("children", [])
        if not isinstance(rows, list) or not rows:
            return

        grid, has_span, all_images = self._build_table_grid(rows)
        if not grid:
            return

        if len(all_images) >= self.TABLE_IMAGE_THRESHOLD:
            # 图片对比矩阵转为描述性文本
            self._render_image_table_description(grid, all_images)
        else:
            self._render_table_markdown(grid)

    def _build_table_grid(self, rows):
        """构建表格网格（支持合并单元格），返回 (grid, has_span, all_images)"""
        grid = []
        has_span = False
        all_images = []

        for r_idx, row in enumerate(rows):
            if isinstance(row, dict) and row.get("type") != "table-row":
                # 兼容无 type 字段的格式
                if "children" not in row:
                    continue
            while len(grid) <= r_idx:
                grid.append([])
            row_cells = row.get("children", []) if isinstance(row, dict) else []
            if not isinstance(row_cells, list):
                row_cells = []

            c_idx = 0
            for cell in row_cells:
                if not isinstance(cell, dict):
                    continue
                while c_idx < len(grid[r_idx]) and grid[r_idx][c_idx] is None:
                    c_idx += 1

                data = cell.get("data", {}) if isinstance(cell.get("data"), dict) else {}
                colspan = int(data.get("colspan", 1) or 1)
                rowspan = int(data.get("rowspan", 1) or 1)
                has_span = has_span or colspan > 1 or rowspan > 1

                # 收集单元格内的图片
                cell_images = self._collect_images_from_children(cell.get("children", []))
                all_images.extend(cell_images)

                # 提取纯文本（排除图片节点，避免将图片链接混入 cell_text）
                text = self._extract_text_no_image(cell.get("children", []))
                cell_obj = {
                    "text": text,
                    "images": cell_images,
                    "colspan": max(1, colspan),
                    "rowspan": max(1, rowspan)
                }

                self._set_cell(grid, r_idx, c_idx, cell_obj)

                for dc in range(1, cell_obj["colspan"]):
                    self._set_placeholder(grid, r_idx, c_idx + dc)

                for dr in range(1, cell_obj["rowspan"]):
                    for dc in range(cell_obj["colspan"]):
                        self._set_placeholder(grid, r_idx + dr, c_idx + dc)

                c_idx += cell_obj["colspan"]

        width = max((len(r) for r in grid), default=0)
        for r in grid:
            if len(r) < width:
                r.extend([{"text": "", "images": [], "colspan": 1, "rowspan": 1}] * (width - len(r)))

        return grid, has_span, all_images

    def _collect_images_from_children(self, children):
        """递归收集所有图片节点"""
        images = []
        if not isinstance(children, list):
            return images
        for child in children:
            if not isinstance(child, dict):
                continue
            if child.get("type") == "image":
                images.append(child)
            elif "children" in child:
                images.extend(self._collect_images_from_children(child["children"]))
        return images

    def _extract_text_no_image(self, children):
        """提取纯文本，跳过图片节点（用于表格单元格 text 字段）"""
        if not isinstance(children, list):
            return ""
        parts = []
        for child in children:
            if not isinstance(child, dict):
                continue
            ctype = child.get("type", "")
            if ctype == "image":
                continue  # 跳过图片
            if "text" in child:
                text = str(child["text"])
                parts.append(self._apply_marks(child, text))
            elif "children" in child:
                parts.append(self._extract_text_no_image(child["children"]))
        return "".join(parts).replace("\u00a0", " ").strip()

    def _render_image_table_description(self, grid, all_images):
        """将图片对比矩阵转换为描述性文本"""
        # 输出表头维度
        if grid:
            header_texts = []
            for cell in grid[0]:
                if cell is not None and cell.get("text", "").strip():
                    header_texts.append(cell["text"])
            if header_texts:
                self._add_line(f"**表格对比维度**: {' | '.join(header_texts)}")
                self._add_blank()

        # 构建表头映射
        header_map = self._build_table_header_map(grid)

        # 处理每个图片
        img_counter = 0
        for row_idx, row in enumerate(grid):
            for col_idx, cell in enumerate(row):
                if cell is None:
                    continue
                cell_images = cell.get("images", [])
                cell_text = cell.get("text", "")
                for img in cell_images:
                    img_counter += 1
                    src = img.get("src", "")
                    # 优先用表头映射作为位置信息，其次用单元格文本，最后用行列号
                    header_pos = header_map.get((row_idx, col_idx), "")
                    position_info = header_pos or cell_text or f"行{row_idx+1}-列{col_idx+1}"

                    img_id = generate_image_id(src)
                    if src and src not in self.image_urls:
                        self.image_urls.append(src)
                    local_path = self.url_mapping.get(src, f"./{self.doc_id}_images/image_{img_id}.png")
                    description = self.image_map.get(src, "")
                    caption = img.get("caption", "").strip()

                    self._add_line(f"**图片 {img_counter}** ({position_info})")
                    self._add_line(f"- ID: {img_id}")
                    if caption:
                        self._add_line(f"- 说明: {caption}")
                    if description:
                        self._add_line(f"- 描述: {description}")
                    self._add_line(f"- 文件: {local_path}")
                    self._add_blank()

    def _build_table_header_map(self, grid):
        """构建表格单元格到表头的映射"""
        header_map = {}
        if not grid:
            return header_map

        main_header = grid[0]
        data_start_row = 1

        # 判断第二行是否为子表头（所有单元格均无图片且有文本内容）
        sub_header = []
        if len(grid) > 1:
            second_row = grid[1]
            has_text = any(c is not None and c.get("text", "").strip() for c in second_row)
            has_images = any(c is not None and c.get("images") for c in second_row)
            if has_text and not has_images:
                sub_header = second_row
                data_start_row = 2

        # 列到主表头的映射
        col_to_main = {}
        current_col = 0
        for cell in main_header:
            if cell is None:
                current_col += 1
                continue
            text = cell.get("text", "")
            colspan = cell.get("colspan", 1)
            for i in range(colspan):
                if text:
                    col_to_main[current_col + i] = text
            current_col += colspan

        # 列到子表头的映射
        col_to_sub = {}
        current_col = 0
        for cell in sub_header:
            if cell is None:
                current_col += 1
                continue
            text = cell.get("text", "")
            colspan = cell.get("colspan", 1)
            for i in range(colspan):
                if text:
                    col_to_sub[current_col + i] = text
            current_col += colspan

        # 为数据行构建位置信息
        for row_idx in range(data_start_row, len(grid)):
            for col_idx, cell in enumerate(grid[row_idx]):
                if cell is None:
                    continue
                main_text = col_to_main.get(col_idx, "")
                sub_text = col_to_sub.get(col_idx, "")
                if main_text and sub_text:
                    header_map[(row_idx, col_idx)] = f"{main_text}-{sub_text}"
                elif main_text:
                    header_map[(row_idx, col_idx)] = main_text
                elif sub_text:
                    header_map[(row_idx, col_idx)] = sub_text

        return header_map

    def _set_cell(self, grid, r, c, cell):
        while len(grid) <= r:
            grid.append([])
        while len(grid[r]) <= c:
            grid[r].append({"text": "", "images": [], "colspan": 1, "rowspan": 1})
        grid[r][c] = cell

    def _set_placeholder(self, grid, r, c):
        while len(grid) <= r:
            grid.append([])
        while len(grid[r]) <= c:
            grid[r].append({"text": "", "images": [], "colspan": 1, "rowspan": 1})
        grid[r][c] = None

    def _render_table_markdown(self, grid):
        """渲染表格为 Markdown 格式（统一处理，合并单元格用标注表示）"""
        def md_cell(cell):
            if not cell:
                return ""
            text = str(cell.get("text", "")).replace("|", "\\|").replace("\n", "<br>").strip()
            colspan = cell.get("colspan", 1)
            rowspan = cell.get("rowspan", 1)
            if colspan > 1 or rowspan > 1:
                text = f"{text} [合并{colspan}列{rowspan}行]"
            return text

        if not grid:
            return
        max_cols = max(len(r) for r in grid)
        header_row = grid[0]
        header = [md_cell(c) for c in header_row]
        while len(header) < max_cols:
            header.append("")
        self._add_line("| " + " | ".join(header) + " |")
        self._add_line("| " + " | ".join(["---"] * max_cols) + " |")

        for row in grid[1:]:
            vals = [md_cell(c) for c in row]
            while len(vals) < max_cols:
                vals.append("")
            self._add_line("| " + " | ".join(vals) + " |")

    def _add_line(self, line):
        self.lines.append(line.rstrip())

    def _add_blank(self):
        if not self.lines or self.lines[-1] != "":
            self.lines.append("")

    def _cleanup(self, text):
        """清理多余空行"""
        lines = text.splitlines()
        out = []
        blank = False
        for line in lines:
            is_blank = not line.strip()
            if is_blank and blank:
                continue
            out.append(line.rstrip())
            blank = is_blank
        return "\n".join(out).strip() + "\n"


# ============================================================================
# 图片下载
# ============================================================================

def detect_image_format(file_path: str) -> str:
    """检测图片格式"""
    try:
        with open(file_path, 'rb') as f:
            header = f.read(12)
        if header[:8] == b'\x89PNG\r\n\x1a\n':
            return 'png'
        if header[:2] == b'\xff\xd8':
            return 'jpg'
        if header[:6] in (b'GIF87a', b'GIF89a'):
            return 'gif'
        if header[:4] == b'RIFF' and header[8:12] == b'WEBP':
            return 'webp'
        if header[:2] == b'BM':
            return 'bmp'
        return 'png'  # 默认 png
    except Exception:
        return 'png'


def download_image(url: str, output_dir: str, image_id: str) -> Tuple[bool, str, str]:
    """下载单张图片，返回 (success, filename, original_url)"""
    try:
        temp_path = os.path.join(output_dir, f'_temp_{image_id}')
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=60, context=SSL_CONTEXT) as response:
            with open(temp_path, 'wb') as f:
                f.write(response.read())

        ext = detect_image_format(temp_path)
        filename = f'image_{image_id}.{ext}'
        final_path = os.path.join(output_dir, filename)

        if os.path.exists(temp_path):
            if os.path.exists(final_path):
                os.remove(final_path)
            os.rename(temp_path, final_path)

        return True, filename, url

    except Exception as e:
        return False, str(e), url


def download_images(urls: List[str], output_dir: str, doc_id: str) -> Dict[str, str]:
    """批量下载图片，返回 {original_url: local_path} 映射"""
    if not urls:
        return {}

    urls = list(dict.fromkeys(urls))  # 去重
    images_dir = os.path.join(output_dir, f'{doc_id}_images')
    os.makedirs(images_dir, exist_ok=True)

    print(f'\n📥 开始下载 {len(urls)} 张图片到 {images_dir}')

    url_mapping = {}
    success_count = 0

    for i, url in enumerate(urls):
        image_id = generate_image_id(url)
        success, result, original_url = download_image(url, images_dir, image_id)
        if success:
            success_count += 1
            # 使用相对路径
            url_mapping[original_url] = f'./{doc_id}_images/{result}'
            print(f'  ✅ [{i + 1}/{len(urls)}] image_{image_id}.{result.split(".")[-1]}')
        else:
            print(f'  ❌ [{i + 1}/{len(urls)}] 下载失败: {result[:50]}')

    print(f'📊 下载完成: 成功 {success_count}/{len(urls)}')
    return url_mapping


# ============================================================================
# 图片分析器
# ============================================================================

class ImageAnalyzer:
    """图片分析器 - 使用多模态 LLM 分析图片（使用 base64 编码）"""

    def __init__(self, api_key: str = None, api_base: str = None, model: str = None):
        self.api_key = api_key or LLM_API_KEY
        self.api_base = api_base or LLM_API_BASE
        self.model = model or LLM_MODEL
        self.enabled = bool(self.api_key)

        if self.enabled:
            print(f"✅ 图片分析已启用 (模型: {self.model})")
        else:
            print("ℹ️  未配置 LLM_API_KEY，跳过图片分析")
            print("   配置方式: export LLM_API_KEY=\"your-api-key\"")

    def _download_image_as_base64(self, url: str) -> str:
        """下载图片并转换为 base64"""
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=60, context=SSL_CONTEXT) as response:
                image_data = response.read()
                content_type = response.headers.get("Content-Type", "image/png")

            # 转换为 base64
            base64_str = base64.b64encode(image_data).decode("utf-8")
            return f"data:{content_type};base64,{base64_str}"
        except Exception as e:
            raise Exception(f"下载图片失败: {str(e)}")

    def analyze_images(self, image_urls: List[str], images_dir: str = None) -> Dict[str, str]:
        """
        分析图片列表，返回 {url: description} 映射

        参数:
            image_urls: 图片 URL 列表
            images_dir: 本地图片目录（优先从本地读取）
        """
        if not self.enabled or not image_urls:
            return {}

        try:
            from openai import OpenAI
        except ImportError:
            print("⚠️  需要安装 openai 包: pip install openai")
            return {}

        import time

        client = OpenAI(api_key=self.api_key, base_url=self.api_base)
        image_map = {}
        max_retries = 3  # 最大重试次数

        print(f"\n🔍 开始分析 {len(image_urls)} 张图片...")

        for i, url in enumerate(image_urls):
            img_id = generate_image_id(url)

            for retry in range(max_retries):
                try:
                    # 优先从本地读取图片
                    base64_image = None
                    if images_dir and os.path.exists(images_dir):
                        # 查找本地图片文件，按扩展名顺序查找
                        for ext in ['png', 'jpg', 'jpeg', 'gif', 'webp']:
                            local_path = os.path.join(images_dir, f"image_{img_id}.{ext}")
                            if os.path.exists(local_path):
                                with open(local_path, 'rb') as f:
                                    image_data = f.read()
                                # 修复：正确处理 jpg/jpeg 的 MIME 类型
                                if ext in ('jpg', 'jpeg'):
                                    mime_type = "image/jpeg"
                                else:
                                    mime_type = f"image/{ext}"
                                base64_str = base64.b64encode(image_data).decode("utf-8")
                                base64_image = f"data:{mime_type};base64,{base64_str}"
                                break

                    # 如果本地没有，从 URL 下载
                    if not base64_image:
                        base64_image = self._download_image_as_base64(url)

                    response = client.chat.completions.create(
                        model=self.model,
                        messages=[
                            {
                                "role": "user",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": "请简洁描述这张图片的内容，包括：图片类型、主要信息、关键数据（如有）。控制在100字以内。"
                                    },
                                    {
                                        "type": "image_url",
                                        "image_url": {"url": base64_image}
                                    }
                                ]
                            }
                        ],
                        max_tokens=200,
                        temperature=0
                    )
                    description = response.choices[0].message.content.strip()
                    # 处理空描述的情况
                    if not description:
                        description = "[图片描述为空，请手动补充]"
                    image_map[url] = description
                    print(f"  ✅ [{i+1}/{len(image_urls)}] image_{img_id} 分析完成")
                    break  # 成功则跳出重试循环

                except Exception as e:
                    error_msg = str(e)[:100]
                    if retry < max_retries - 1:
                        retry_delay = 2 ** retry  # 指数退避：1s, 2s, 4s
                        print(f"  ⚠️  [{i+1}/{len(image_urls)}] image_{img_id} 分析失败，{retry_delay}秒后重试 ({retry+1}/{max_retries}): {error_msg}")
                        time.sleep(retry_delay)
                    else:
                        print(f"  ❌ [{i+1}/{len(image_urls)}] image_{img_id} 分析失败（已重试{max_retries}次）: {error_msg}")
                        image_map[url] = f"[图片分析失败: {error_msg}]"

        return image_map


# ============================================================================
# 主函数
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='知识库文档处理 - 转换为 Markdown',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
认证方式:
  个人认证: export COMATE_AUTH_TOKEN="your-token"
  数字员工: export KU_AK="ak" && export KU_SK="sk"
  Token获取: https://console.cloud.baidu-int.com/onetool/auth-manage/my-services

图片分析:
  配置 API: export LLM_API_KEY="your-api-key"
  可选配置: export LLM_API_BASE="https://..." export LLM_MODEL="model-name"

示例:
  %(prog)s eIplYaBdVDXA4F
  %(prog)s eIplYaBdVDXA4F -o ./my_output
  %(prog)s --url "https://ku.baidu-int.com/knowledge/xxx/DOC_ID"
  %(prog)s eIplYaBdVDXA4F --api-key "your-api-key"
        """
    )

    parser.add_argument('doc_guid', nargs='?', help='文档 GUID')
    parser.add_argument('--url', help='知识库文档完整 URL')
    parser.add_argument('--output-dir', '-o', default='./output',
                        help='输出目录 (默认: ./output)')
    parser.add_argument('--no-download', action='store_true',
                        help='不下载图片')
    parser.add_argument('--no-analyze-images', action='store_true',
                        help='跳过图片分析')
    parser.add_argument('--api-key', help='LLM API Key (优先级高于环境变量)')
    parser.add_argument('--api-base', help='LLM API Base URL')
    parser.add_argument('--model', help='多模态模型名称')

    args = parser.parse_args()

    # 验证参数
    if not args.doc_guid and not args.url:
        parser.error("请提供 doc_guid 或 --url")

    # 确定文档 ID
    doc_id = args.doc_guid
    if args.url and not doc_id:
        doc_id = args.url.rstrip('/').split('/')[-1]

    # 创建输出目录
    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    print(f"📄 正在获取文档: {doc_id}")

    # 获取文档内容
    try:
        client = KuAuthClient()
        result = client.query_content(doc_id=doc_id, url=args.url)
    except ValueError as e:
        print(f"❌ 认证失败: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 获取文档失败: {e}")
        sys.exit(1)

    if not result.get('success'):
        print(f"❌ API 调用失败: {result.get('msg', '未知错误')}")
        sys.exit(1)

    # 提取文档信息
    doc_info = result.get('result', {}).get('docInfo', {})
    doc_title = doc_info.get('title', '') or doc_info.get('name', '') or doc_id

    print(f"📝 文档标题: {doc_title}")

    # 保存原始 JSON
    json_path = os.path.join(output_dir, f"{doc_id}.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"✅ JSON 已保存: {json_path}")

    # 转换为 Markdown（第一遍，收集图片 URL）
    converter = KuJsonToMarkdown(doc_id=doc_id)
    markdown, image_urls = converter.convert(result, add_title=True)

    print(f"📊 文档统计: {len(markdown)} 字符, {len(image_urls)} 张图片")

    # 下载图片
    url_mapping = {}
    if image_urls and not args.no_download:
        url_mapping = download_images(image_urls, output_dir, doc_id)

    # 图片分析
    image_map = {}
    if image_urls and not args.no_analyze_images:
        images_dir = os.path.join(output_dir, f'{doc_id}_images')
        analyzer = ImageAnalyzer(
            api_key=args.api_key,
            api_base=args.api_base,
            model=args.model
        )
        image_map = analyzer.analyze_images(image_urls, images_dir)

    # 重新转换（使用本地图片路径和图片描述）
    if url_mapping or image_map:
        print("\n📝 使用本地图片路径重新生成 Markdown...")
        converter = KuJsonToMarkdown(
            doc_id=doc_id,
            image_map=image_map,
            url_mapping=url_mapping
        )
        markdown, _ = converter.convert(result, add_title=True)

    # 保存 Markdown
    md_path = os.path.join(output_dir, f"{doc_id}.md")
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(markdown)
    print(f"\n✅ Markdown 已保存: {md_path}")

    # 输出摘要
    print(f"\n{'='*50}")
    print("处理完成!")
    print(f"{'='*50}")
    print(f"文档标题: {doc_title}")
    print(f"Markdown 长度: {len(markdown)} 字符")
    print(f"图片数量: {len(image_urls)}")
    if url_mapping:
        print(f"已下载图片: {len(url_mapping)} 张")
    if image_map:
        print(f"已分析图片: {len(image_map)} 张")
    print(f"\n输出目录: {output_dir}")
    print(f"  - {doc_id}.md")
    print(f"  - {doc_id}.json")
    if url_mapping:
        print(f"  - {doc_id}_images/ ({len(url_mapping)} 张图片)")


if __name__ == "__main__":
    main()
