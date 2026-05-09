#!/usr/bin/env python3
"""
bd_ppt_json → .pptx 导出工具 (v2.0 — 精美视觉还原版)

将百度 AI PPT 接口返回的 SSE 数据（bd_ppt_json）转换为标准 .pptx 文件，
还原背景图、精确布局、文字样式、形状填充、内容图片等视觉元素。

用法:
    python3 export-pptx.py <sse_result_file> <output_pptx_path>

示例:
    python3 export-pptx.py /tmp/ppt_result.txt /tmp/北京旅行攻略.pptx

依赖:
    pip install python-pptx
"""

import hashlib
import json
import os
import re
import sys
import urllib.request
from io import BytesIO

from pptx import Presentation
from pptx.util import Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

# ─── Constants ──────────────────────────────────────────────────────────────

PX_TO_EMU = 9525  # 1px at 96dpi = 9525 EMU
SLIDE_W_EMU = 12192000  # 1280 * 9525
SLIDE_H_EMU = 6858000   # 720 * 9525
IMAGE_CACHE_DIR = '/tmp/bdppt_image_cache'
USER_AGENT = 'pan.baidu.com'
IMAGE_TIMEOUT = 15

SHAPE_MAP = {
    'roundRect': MSO_SHAPE.ROUNDED_RECTANGLE,
    'rect': MSO_SHAPE.RECTANGLE,
    'ellipse': MSO_SHAPE.OVAL,
    'triangle': MSO_SHAPE.ISOSCELES_TRIANGLE,
    'parallelogram': MSO_SHAPE.PARALLELOGRAM,
    'rightArrow': MSO_SHAPE.RIGHT_ARROW,
    'leftBrace': MSO_SHAPE.LEFT_BRACE,
    'leftBracket': MSO_SHAPE.LEFT_BRACKET,
    'rightBracket': MSO_SHAPE.RIGHT_BRACKET,
    'diamond': MSO_SHAPE.DIAMOND,
    'hexagon': MSO_SHAPE.HEXAGON,
    'pentagon': MSO_SHAPE.PENTAGON,
    'star5': MSO_SHAPE.STAR_5_POINT,
}

ALIGN_MAP = {
    'left': PP_ALIGN.LEFT,
    'center': PP_ALIGN.CENTER,
    'right': PP_ALIGN.RIGHT,
    'dist': PP_ALIGN.DISTRIBUTE,
    'justify': PP_ALIGN.JUSTIFY,
}


# ─── Coordinate Helpers ────────────────────────────────────────────────────

def px(val):
    """Convert px value to EMU."""
    if val is None:
        return 0
    return round(float(val) * PX_TO_EMU)


def parse_css_px(css_val):
    """Parse CSS px string like '9.6px' to float. Returns 0 on failure."""
    if not css_val or css_val == '':
        return 0.0
    if isinstance(css_val, (int, float)):
        return float(css_val)
    m = re.match(r'([-\d.]+)\s*px', str(css_val))
    return float(m.group(1)) if m else 0.0


def parse_css_pct(css_val):
    """Parse CSS percentage like '140%' to float ratio (1.4)."""
    if not css_val:
        return None
    m = re.match(r'([-\d.]+)\s*%', str(css_val))
    return float(m.group(1)) / 100.0 if m else None


def hex_to_rgb(hex_str):
    """Parse '#825d43' to RGBColor. Returns None on failure."""
    if not hex_str or not isinstance(hex_str, str):
        return None
    h = hex_str.lstrip('#')
    if len(h) != 6:
        return None
    try:
        return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except (ValueError, TypeError):
        return None


# ─── Image Download & Cache ────────────────────────────────────────────────

def _ensure_cache_dir():
    os.makedirs(IMAGE_CACHE_DIR, exist_ok=True)


def _cache_path(url):
    h = hashlib.sha256(url.encode()).hexdigest()[:24]
    # guess extension
    ext = '.png'
    lower = url.split('?')[0].lower()
    for e in ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'):
        if lower.endswith(e):
            ext = e
            break
    return os.path.join(IMAGE_CACHE_DIR, h + ext)


def download_image(url):
    """Download image with caching. Returns bytes or None."""
    if not url or not url.startswith('http'):
        return None
    _ensure_cache_dir()
    cp = _cache_path(url)
    if os.path.exists(cp) and os.path.getsize(cp) > 0:
        with open(cp, 'rb') as f:
            return f.read()
    try:
        req = urllib.request.Request(url)
        req.add_header('User-Agent', USER_AGENT)
        with urllib.request.urlopen(req, timeout=IMAGE_TIMEOUT) as resp:
            data = resp.read()
        if data and len(data) > 100:
            with open(cp, 'wb') as f:
                f.write(data)
            return data
    except Exception:
        pass
    return None


# ─── Style Resolution ──────────────────────────────────────────────────────

def resolve_r_styles(r_list):
    """Parse an r[] array like ['color_#825d43', 'font-size_24px'] to a dict."""
    result = {}
    if not r_list or not isinstance(r_list, list):
        return result
    for entry in r_list:
        if not isinstance(entry, str) or '_' not in entry:
            continue
        idx = entry.index('_')
        prop = entry[:idx]
        val = entry[idx + 1:]
        result[prop] = val
    return result


def resolve_span_font(span, page_style=None):
    """Resolve a span's font properties. Returns dict with color, size_pt, bold, font_name."""
    props = {}
    r_styles = resolve_r_styles(span.get('r', []))

    # Color: prefer themeFill.color, then r[] color, then fallback
    theme_fill = span.get('themeFill')
    if theme_fill and theme_fill.get('color'):
        props['color'] = hex_to_rgb(theme_fill['color'])
    elif 'color' in r_styles:
        props['color'] = hex_to_rgb(r_styles['color'])

    # Font size: px * 0.75 = pt
    if 'font-size' in r_styles:
        px_val = parse_css_px(r_styles['font-size'])
        if px_val > 0:
            props['size_pt'] = px_val * 0.75

    # Bold
    if r_styles.get('font-weight') == '700':
        props['bold'] = True

    # Font family
    if 'font-family' in r_styles:
        props['font_name'] = r_styles['font-family']

    return props


def resolve_paragraph_props(p_node):
    """Resolve paragraph alignment and spacing from p.r[]."""
    props = {}
    r_styles = resolve_r_styles(p_node.get('r', []))

    if 'text-align' in r_styles:
        props['alignment'] = ALIGN_MAP.get(r_styles['text-align'])

    if 'line-height' in r_styles:
        pct = parse_css_pct(r_styles['line-height'])
        if pct:
            props['line_spacing'] = pct
    elif '--lineHeight' in r_styles:
        try:
            props['line_spacing'] = float(r_styles['--lineHeight'])
        except (ValueError, TypeError):
            pass

    if 'letter-spacing' in r_styles:
        px_val = parse_css_px(r_styles['letter-spacing'])
        if px_val > 0:
            props['letter_spacing_pt'] = px_val * 0.75

    return props


# ─── Background Rendering ──────────────────────────────────────────────────

def set_slide_background_image(slide, image_bytes):
    """Set slide background image via lxml manipulation."""
    try:
        image_part, rId = slide.part.get_or_add_image_part(BytesIO(image_bytes))
    except Exception:
        return

    cSld = slide._element.find(qn('p:cSld'))
    if cSld is None:
        return

    # Remove existing bg
    old_bg = cSld.find(qn('p:bg'))
    if old_bg is not None:
        cSld.remove(old_bg)

    # Build <p:bg><p:bgPr><a:blipFill>...</a:blipFill><a:effectLst/></p:bgPr></p:bg>
    from lxml import etree

    bg = etree.SubElement(cSld, qn('p:bg'))
    cSld.remove(bg)
    cSld.insert(0, bg)  # bg must be first child of cSld

    bgPr = etree.SubElement(bg, qn('p:bgPr'))

    blipFill = etree.SubElement(bgPr, qn('a:blipFill'))
    blipFill.set('dpi', '0')
    blipFill.set('rotWithShape', '0')

    blip = etree.SubElement(blipFill, qn('a:blip'))
    blip.set(qn('r:embed'), rId)

    stretch = etree.SubElement(blipFill, qn('a:stretch'))
    etree.SubElement(stretch, qn('a:fillRect'))

    etree.SubElement(bgPr, qn('a:effectLst'))


def set_slide_background_color(slide, hex_color):
    """Set solid background color as fallback."""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    rgb = hex_to_rgb(hex_color)
    if rgb:
        fill.fore_color.rgb = rgb


# ─── Text Rendering ────────────────────────────────────────────────────────

def apply_text_content(text_frame, c_nodes, page_data):
    """Render p/span/ul/li hierarchy into a python-pptx text_frame."""
    if not c_nodes or not isinstance(c_nodes, list):
        return

    page_style = page_data.get('style', {})
    first_para = True

    for node in c_nodes:
        if not isinstance(node, dict):
            continue

        t = node.get('t', '')

        if t == 'p':
            _render_paragraph(text_frame, node, page_style, first_para)
            first_para = False

        elif t == 'ul':
            ul_children = node.get('c', [])
            if isinstance(ul_children, list):
                for li_node in ul_children:
                    if isinstance(li_node, dict) and li_node.get('t') == 'li':
                        _render_paragraph(text_frame, li_node, page_style, first_para, is_bullet=True)
                        first_para = False


def _render_paragraph(text_frame, p_node, page_style, first_para, is_bullet=False):
    """Render a single paragraph (from p or li node)."""
    if first_para:
        para = text_frame.paragraphs[0]
    else:
        para = text_frame.add_paragraph()

    # Paragraph-level style
    p_props = resolve_paragraph_props(p_node)
    if p_props.get('alignment') is not None:
        para.alignment = p_props['alignment']
    if p_props.get('line_spacing'):
        para.line_spacing = p_props['line_spacing']

    # Bullet marker via lxml
    if is_bullet:
        try:
            pPr = para._p.get_or_add_pPr()
            buChar = pPr.find(qn('a:buChar'))
            if buChar is None:
                from lxml import etree
                buChar = etree.SubElement(pPr, qn('a:buChar'))
            buChar.set('char', '\u2022')
        except Exception:
            pass

    # Process child spans
    children = p_node.get('c', [])
    if isinstance(children, list):
        for span_node in children:
            if not isinstance(span_node, dict):
                continue
            if span_node.get('t') == 'span':
                _render_span(para, span_node, page_style)


def _render_span(para, span_node, page_style):
    """Render a text run from a span node."""
    text = span_node.get('c', '')
    if not isinstance(text, str) or not text:
        return

    # Clean trailing newlines
    text = text.rstrip('\n')
    if not text:
        return

    run = para.add_run()
    run.text = text

    font_props = resolve_span_font(span_node, page_style)
    if font_props.get('color'):
        run.font.color.rgb = font_props['color']
    if font_props.get('size_pt'):
        run.font.size = Pt(font_props['size_pt'])
    if font_props.get('bold'):
        run.font.bold = True
    if font_props.get('font_name'):
        run.font.name = font_props['font_name']


# ─── Element Renderers ─────────────────────────────────────────────────────

def render_textbox(slide, el, page_data):
    """Render a textbox element with precise positioning and styled text."""
    left = px(el.get('left', 0))
    top = px(el.get('top', 0))
    width = px(el.get('width', 200))
    height = px(el.get('height', 100))

    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = el.get('wordWrap', True)

    # Margins from insets
    for attr, prop in [('lIns', 'margin_left'), ('rIns', 'margin_right'),
                       ('tIns', 'margin_top'), ('bIns', 'margin_bottom')]:
        ins_val = el.get(attr)
        if ins_val:
            emu_val = round(parse_css_px(ins_val) * PX_TO_EMU)
            if emu_val >= 0:
                setattr(tf, prop, emu_val)

    # Vertical alignment
    v_align = el.get('textAlign', 'top')
    anchor_map = {'top': 't', 'center': 'ctr', 'middle': 'ctr', 'bottom': 'b'}
    anchor = anchor_map.get(v_align, 't')
    try:
        bodyPr = tf._txBody.find(qn('a:bodyPr'))
        if bodyPr is not None:
            bodyPr.set('anchor', anchor)
    except Exception:
        pass

    # Render text content
    c_nodes = el.get('c', [])
    if isinstance(c_nodes, list) and c_nodes:
        apply_text_content(tf, c_nodes, page_data)

    # Apply rotation
    if el.get('rotate'):
        try:
            txBox.rotation = float(el['rotate'])
        except (ValueError, TypeError):
            pass


def render_shape(slide, el, page_data):
    """Render a shape element with fill, outline, and optional text."""
    left = px(el.get('left', 0))
    top = px(el.get('top', 0))
    width = px(el.get('width', 100))
    height = px(el.get('height', 100))

    formula = el.get('pathFormula', 'rect') or 'rect'
    shape_type = SHAPE_MAP.get(formula, MSO_SHAPE.RECTANGLE)

    shape = slide.shapes.add_shape(shape_type, left, top, width, height)

    # Fill
    fill_type = el.get('fillType', 'solid')
    theme_fill = el.get('themeFill', {}) or {}
    el_opacity = el.get('opacity', 1)
    if isinstance(el_opacity, str):
        try:
            el_opacity = float(el_opacity)
        except (ValueError, TypeError):
            el_opacity = 1

    if fill_type == 'solid':
        color = hex_to_rgb(theme_fill.get('color')) if theme_fill.get('color') else None
        if color:
            shape.fill.solid()
            shape.fill.fore_color.rgb = color
            # Apply opacity via lxml if not 1.0
            fill_opacity = theme_fill.get('opacity', el_opacity)
            if isinstance(fill_opacity, (int, float)) and fill_opacity < 1:
                _set_fill_alpha(shape, fill_opacity)
        else:
            shape.fill.background()  # transparent
    elif fill_type == 'gradient':
        _apply_gradient_fill(shape, el)
    elif fill_type in ('noFill', 'none', 'grpFill', ''):
        shape.fill.background()
    else:
        shape.fill.background()

    # Outline
    outline = el.get('outline', {}) or {}
    if outline and outline.get('width'):
        try:
            shape.line.width = Pt(float(outline['width']))
        except (ValueError, TypeError):
            pass
        outline_color = None
        if outline.get('themeColor') and outline['themeColor'].get('color'):
            outline_color = hex_to_rgb(outline['themeColor']['color'])
        elif outline.get('color'):
            outline_color = hex_to_rgb(outline['color'])
        if outline_color:
            shape.line.color.rgb = outline_color
        if outline.get('fillType') == 'noFill':
            shape.line.fill.background()
    else:
        shape.line.fill.background()  # no outline by default

    # Text inside shape
    c_nodes = el.get('c', [])
    if isinstance(c_nodes, list) and c_nodes:
        tf = shape.text_frame
        tf.word_wrap = el.get('wordWrap', True)

        # Margins
        for attr, prop in [('lIns', 'margin_left'), ('rIns', 'margin_right'),
                           ('tIns', 'margin_top'), ('bIns', 'margin_bottom')]:
            ins_val = el.get(attr)
            if ins_val:
                emu_val = round(parse_css_px(ins_val) * PX_TO_EMU)
                if emu_val >= 0:
                    setattr(tf, prop, emu_val)

        # Vertical alignment
        v_align = el.get('textAlign', 'top')
        anchor_map = {'top': 't', 'center': 'ctr', 'middle': 'ctr', 'bottom': 'b'}
        try:
            bodyPr = tf._txBody.find(qn('a:bodyPr'))
            if bodyPr is not None:
                bodyPr.set('anchor', anchor_map.get(v_align, 't'))
        except Exception:
            pass

        apply_text_content(tf, c_nodes, page_data)

    # Rotation
    if el.get('rotate'):
        try:
            shape.rotation = float(el['rotate'])
        except (ValueError, TypeError):
            pass


def _set_fill_alpha(shape, opacity):
    """Set fill opacity via lxml alpha element."""
    try:
        from lxml import etree
        solidFill = shape._element.find('.//' + qn('a:solidFill'))
        if solidFill is not None:
            srgb = solidFill.find(qn('a:srgbClr'))
            if srgb is not None:
                alpha = srgb.find(qn('a:alpha'))
                if alpha is None:
                    alpha = etree.SubElement(srgb, qn('a:alpha'))
                alpha.set('val', str(int(opacity * 100000)))
    except Exception:
        pass


def _apply_gradient_fill(shape, el):
    """Apply gradient fill from element's gradient data."""
    gradient = el.get('gradient', {}) or {}
    gs_list = gradient.get('gsList', [])
    if not gs_list or len(gs_list) < 2:
        shape.fill.background()
        return

    try:
        shape.fill.gradient()
        angle = gradient.get('angle', 0)
        if isinstance(angle, (int, float)):
            shape.fill.gradient_angle = angle

        for i, gs in enumerate(gs_list[:3]):  # max 3 stops
            color = hex_to_rgb(gs.get('color'))
            if color and i < len(shape.fill.gradient_stops):
                stop = shape.fill.gradient_stops[i]
                stop.color.rgb = color
                stop.position = gs.get('pos', i * 0.5)
    except Exception:
        shape.fill.background()


def render_image(slide, el, page_data):
    """Download and place an image at precise position."""
    url = el.get('c', '')
    if not url or not isinstance(url, str) or not url.startswith('http'):
        return

    left = px(el.get('left', 0))
    top = px(el.get('top', 0))
    width = px(el.get('width', 200))
    height = px(el.get('height', 200))

    image_bytes = download_image(url)
    if not image_bytes:
        # Placeholder gray rect for content images
        tag = el.get('tag', '')
        if tag and tag.startswith('$img'):
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor(0xE0, 0xE0, 0xE0)
            shape.line.fill.background()
        return

    try:
        pic = slide.shapes.add_picture(BytesIO(image_bytes), left, top, width, height)

        # Apply clipping
        clip_top = el.get('clipTop', 0) or 0
        clip_bottom = el.get('clipBottom', 0) or 0
        clip_left = el.get('clipLeft', 0) or 0
        clip_right = el.get('clipRight', 0) or 0

        total_h = el.get('height', 0) or 1
        total_w = el.get('width', 0) or 1

        if clip_top or clip_bottom or clip_left or clip_right:
            # python-pptx crop values are relative (0.0 to 1.0)
            img_full_h = (el.get('height', 0) or 0) + clip_top + clip_bottom
            img_full_w = (el.get('width', 0) or 0) + clip_left + clip_right
            if img_full_h > 0 and img_full_w > 0:
                pic.crop_top = clip_top / img_full_h
                pic.crop_bottom = clip_bottom / img_full_h
                pic.crop_left = clip_left / img_full_w
                pic.crop_right = clip_right / img_full_w

        # Opacity
        opacity = el.get('opacity', 1)
        if isinstance(opacity, (int, float)) and opacity < 1:
            pass  # python-pptx doesn't directly support image opacity

    except Exception as e:
        print(f"  警告: 图片渲染失败: {e}", file=sys.stderr)


def render_group(slide, el, page_data):
    """Render group element by recursively rendering child elements."""
    children = el.get('c', [])
    if not isinstance(children, list):
        return

    for child in children:
        if not isinstance(child, dict):
            continue
        _dispatch_element(slide, child, page_data)


def render_line(slide, el, page_data):
    """Render a line/connector element."""
    left = px(el.get('left', 0))
    top = px(el.get('top', 0))
    width = px(el.get('width', 100))
    height = px(el.get('height', 2))

    # Use a thin rectangle to simulate a line
    if height < px(3):
        height = px(1)

    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, max(height, Emu(12700)))
    shape.fill.solid()

    # Color
    theme_color = el.get('themeColor', {}) or {}
    color = hex_to_rgb(theme_color.get('color'))
    if color:
        shape.fill.fore_color.rgb = color
    else:
        shape.fill.fore_color.rgb = RGBColor(0xCC, 0xCC, 0xCC)

    shape.line.fill.background()

    # Dashed style via lxml
    style = el.get('style', '')
    if style == 'dashed':
        try:
            from lxml import etree
            ln = shape._element.find('.//' + qn('a:ln'))
            if ln is not None:
                prstDash = ln.find(qn('a:prstDash'))
                if prstDash is None:
                    prstDash = etree.SubElement(ln, qn('a:prstDash'))
                prstDash.set('val', 'dash')
        except Exception:
            pass


def render_icon(slide, el, page_data):
    """Render icon as a small colored oval placeholder."""
    left = px(el.get('left', 0))
    top = px(el.get('top', 0))
    width = px(el.get('width', 32))
    height = px(el.get('height', 32))

    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, left, top, width, height)

    theme_fill = el.get('themeFill', {}) or {}
    color = hex_to_rgb(theme_fill.get('color'))
    if color:
        shape.fill.solid()
        shape.fill.fore_color.rgb = color
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(0x82, 0x5D, 0x43)

    shape.line.fill.background()


# ─── Element Dispatcher ────────────────────────────────────────────────────

def _dispatch_element(slide, el, page_data):
    """Route element to correct renderer based on dataType or t."""
    if not isinstance(el, dict):
        return

    data_type = el.get('dataType', '')
    t = el.get('t', '')

    # Image elements have t='img'
    if t == 'img' or data_type == 'image':
        render_image(slide, el, page_data)
        return

    handlers = {
        'textbox': render_textbox,
        'shape': render_shape,
        'group': render_group,
        'line': render_line,
        'icon': render_icon,
    }

    handler = handlers.get(data_type)
    if handler:
        handler(slide, el, page_data)


def _collect_elements(node):
    """Collect renderable elements from the nested c[] structure."""
    elements = []
    if not isinstance(node, dict):
        return elements

    # If this node has a dataType or t='img', it's a renderable element
    if node.get('dataType') or node.get('t') == 'img':
        elements.append(node)
        return elements

    # Otherwise recurse into c[]
    children = node.get('c', [])
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                elements.extend(_collect_elements(child))

    return elements


# ─── SSE Parsing (preserved from v1) ──────────────────────────────────────

def parse_sse_slides(sse_content):
    """从 SSE 响应中解析幻灯片数据"""
    data_lines = re.findall(r'^data: (.+)$', sse_content, re.MULTILINE)

    slides_data = []
    page_count = 0
    errno = -1

    for line in data_lines:
        try:
            obj = json.loads(line)
            errno = obj.get('errno', errno)
            if obj.get('page_count'):
                page_count = obj['page_count']
            ppt_json_str = obj.get('bd_ppt_json', '')
            if ppt_json_str:
                try:
                    parsed = json.loads(ppt_json_str)
                    if isinstance(parsed, list):
                        slides_data.extend(parsed)
                except json.JSONDecodeError:
                    pass
        except json.JSONDecodeError:
            continue

    return slides_data, page_count, errno


# ─── Main Build ────────────────────────────────────────────────────────────

def build_pptx(slides_data):
    """将幻灯片数据构建为精美 PPTX 文件"""
    prs = Presentation()
    prs.slide_width = Emu(SLIDE_W_EMU)
    prs.slide_height = Emu(SLIDE_H_EMU)
    blank_layout = prs.slide_layouts[6]

    total = len(slides_data)

    for i, slide_data in enumerate(slides_data):
        print(f"  渲染第 {i + 1}/{total} 页...", end='', flush=True)

        slide = prs.slides.add_slide(blank_layout)

        # 1. Background
        bg = slide_data.get('background', {})
        bg_url = bg.get('image', '') if isinstance(bg, dict) else ''
        if bg_url:
            img_bytes = download_image(bg_url)
            if img_bytes:
                set_slide_background_image(slide, img_bytes)
            else:
                # Try theme background color
                theme_color = bg.get('themeColor', {})
                if isinstance(theme_color, dict) and theme_color.get('color'):
                    set_slide_background_color(slide, theme_color['color'])

        # 2. Collect and render all elements
        elements = _collect_elements(slide_data)
        rendered = 0
        for el in elements:
            try:
                _dispatch_element(slide, el, slide_data)
                rendered += 1
            except Exception as e:
                dt = el.get('dataType', el.get('t', '?'))
                print(f"\n  警告: 第{i + 1}页元素({dt})渲染失败: {e}", file=sys.stderr)

        print(f" ({rendered} 个元素)")

    return prs


# ─── CLI Entry ─────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 3:
        print(f"用法: python3 {sys.argv[0]} <sse_result_file> <output.pptx>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]

    with open(input_file, 'r', encoding='utf-8') as f:
        content = f.read()

    slides_data, page_count, errno = parse_sse_slides(content)

    if errno != 0:
        print(f"错误: API 返回 errno={errno}")
        sys.exit(1)

    if not slides_data:
        print("错误: 未解析到幻灯片数据")
        sys.exit(1)

    print(f"解析到 {len(slides_data)} 页幻灯片，开始渲染...")

    prs = build_pptx(slides_data)
    prs.save(output_file)

    size_kb = os.path.getsize(output_file) / 1024
    print(f"\n导出成功: {output_file} ({size_kb:.0f} KB, {len(prs.slides)} 页)")


if __name__ == '__main__':
    main()
