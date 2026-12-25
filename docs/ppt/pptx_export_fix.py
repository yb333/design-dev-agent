#!/usr/bin/env python3
"""deck-studio 可编辑导出的后处理：修五处导出器缺陷（2026-12-04/25 实测，在 Apple 的渲染器——Keynote、系统快速预览——里可见）。

① 不折行的文字框宽度是贴着字量出来的、没有余量：换个渲染器排出来略宽，最后一个字折到下一行，
   压住下面的内容（四个内容页的标题和副句、封面的副标题都中招）。做法：给 wrap="none" 的文字框留横向余量——
   左对齐往右、居中往两边、右对齐往左——字的位置不变。
② ⤷ 按钮导出把带光晕的元素转成图片后，塞进“元素盒子 + 光晕外沿”的大框里，图片被拉伸
   （标题下的细横条变成粗条）。做法：图片与摆放框长宽比对不上时，按图片实际比例（转图片固定 2 倍图）居中摆放。
③ 命令行导出（html2pptx --mode editable）把这类元素连页面白底一起截成不透明图片，压在照片或浅色页脚上露出白块。
   做法：按“本色以透明度叠在白底上”的合成公式，把白底还原成透明。
④ 渐变色标写错：导出器给每个色标外面多包了一层 <a:solidFill>（exporter.js 的 gradFill 复用了纯色的拼装函数），
   不符合 OOXML（色标下直接放颜色元素），凡是用渐变填充的图形都画成黑的（流程条、柱子、色块）。
   做法：把色标下的包装拆掉，颜色元素直接挂在色标上。
⑤ 自定义形状的路径坐标空间太小：导出器按像素取整写 a:path 的 w、h 和顶点坐标（只有几十到几百），
   Apple 的渲染器把它画成一个点（能力雷达图的五边形网格和数据多边形整个不见）；只放大坐标，
   它又按“坐标 = 绝对尺寸”来读，图形变大、偏向右下。
   做法：每条路径的坐标空间换成形状自身的尺寸（EMU），顶点按同一比例换算——与 python-pptx 的写法相同。

用法：python3 docs/ppt/pptx_export_fix.py <导出器产出的.pptx> <输出.pptx>
核对方法：把 pptx 拆成单页文件，逐个 qlmanage -t -s 1920 出图（快速预览只渲染第一页），与 HTML 截图对照。
根治在技能侧（editable-scene.mjs 文字框宽度、两条导出路径转图片的摆放与底色、exporter.js 渐变色标与自定义形状的坐标空间）；技能修好后本脚本可删。
"""
from __future__ import annotations

import io
import sys
import zipfile
from collections import deque
from pathlib import Path
from xml.etree import ElementTree as ET

from lxml import etree
from PIL import Image

A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS = {'a': A, 'p': P}
EMU_PER_PX = 6350                      # 1920×1080 画布：1px 的 EMU 数
SLACK_RATIO, MIN_SLACK_PX = 0.25, 24   # 文字框余量：宽度的 1/4，且不少于 24px


def widen_text_boxes(xml: bytes) -> tuple[bytes, int]:
    """给一页里所有不折行且有文字的形状留横向余量。返回 (新 xml, 处理个数)。
    用 lxml 而不是标准库 ElementTree：后者会把命名空间前缀改写成 ns0 并丢掉“没用到”的声明，
    幻灯片根节点上 mc:Ignorable 引用的前缀一旦没有声明，PowerPoint 会报文件损坏。"""
    root = etree.fromstring(xml)
    done = 0
    for sp in root.iter(f'{{{P}}}sp'):
        body = sp.find('.//a:bodyPr', NS)
        if body is None or body.get('wrap') != 'none':
            continue
        if not ''.join(t.text or '' for t in sp.iter(f'{{{A}}}t')).strip():
            continue
        xfrm = sp.find('p:spPr/a:xfrm', NS)
        if xfrm is None:
            continue
        off, ext = xfrm.find('a:off', NS), xfrm.find('a:ext', NS)
        x, cx = int(off.get('x')), int(ext.get('cx'))
        ppr = sp.find('.//a:pPr', NS)
        algn = (ppr.get('algn') if ppr is not None else None) or 'l'
        slack = int(max(SLACK_RATIO * cx, MIN_SLACK_PX * EMU_PER_PX))
        if algn == 'ctr':
            off.set('x', str(x - slack // 2))
        elif algn == 'r':
            off.set('x', str(x - slack))
        ext.set('cx', str(cx + slack))
        done += 1
    return etree.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True), done


def _unblend(color: tuple, alpha: float) -> tuple:
    """已知像素 color 是本色以 alpha 叠在白底上的结果，反解出 (本色, 透明度)。"""
    if alpha <= 0.004:
        return (0, 0, 0, 0)
    base = tuple(int(round(min(255, max(0, (ch - 255 * (1 - alpha)) / alpha)))) for ch in color)
    return (*base, int(round(alpha * 255)))


def _fix_bar(im: Image.Image) -> Image.Image | None:
    """蓝色光晕横条（蓝色系、又宽又扁）：芯保持本色不透明；光晕与抗锯齿边反解成“本色 + 透明度”。"""
    rgb = im.convert('RGB')
    px, (w, h) = rgb.load(), rgb.size
    contrast, color = max(((255 - px[x, y][0], px[x, y]) for y in range(h) for x in range(w)), key=lambda t: t[0])
    if not (color[2] > color[0] + 60 and color[2] >= color[1]) or w < 4 * h:
        return None
    out = Image.new('RGBA', (w, h))
    op = out.load()
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            alpha = min(1.0, (255 - c[0]) / (255 - 110))      # 红色通道对比强的算芯
            op[x, y] = (*c, 255) if alpha >= 1 else _unblend(c, alpha)
    return out


def _fix_logo(im: Image.Image, white: int = 245) -> Image.Image | None:
    """标志等小图：只把与图片边缘相连的白底变透明；抗锯齿边、贴边的光晕反解；本体与内部的白保持原色。"""
    rgb = im.convert('RGB')
    px, (w, h) = rgb.load(), rgb.size
    bg = [[False] * w for _ in range(h)]
    queue: deque[tuple[int, int]] = deque()

    def mark(x: int, y: int) -> None:
        if min(px[x, y]) >= white and not bg[y][x]:
            bg[y][x] = True
            queue.append((x, y))

    for x in range(w):
        mark(x, 0)
        mark(x, h - 1)
    for y in range(h):
        mark(0, y)
        mark(w - 1, y)
    while queue:                                   # 从边缘往里泛洪：连通的白才算底
        x, y = queue.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                mark(nx, ny)
    if not any(any(row) for row in bg):
        return None
    out = Image.new('RGBA', (w, h))
    op, near = out.load(), 3
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            by_bg = any(0 <= x + dx < w and 0 <= y + dy < h and bg[y + dy][x + dx]
                        for dx in range(-near, near + 1) for dy in range(-near, near + 1))
            at_border = x < near or y < near or x >= w - near or y >= h - near
            if bg[y][x] and not by_bg:
                op[x, y] = (0, 0, 0, 0)
            elif min(c) >= 150 and (bg[y][x] or by_bg or at_border):
                op[x, y] = _unblend(c, 1 - min(c) / 255)
            else:
                op[x, y] = (*c, 255)
    return out


def fix_white_background(data: bytes) -> tuple[bytes, str] | None:
    """600×80 以内的不透明小图才看（横条、标志）；大背景图不动。"""
    im = Image.open(io.BytesIO(data))
    if im.mode != 'RGB' or im.size[1] > 80 or im.size[0] > 600:
        return None
    fixed = _fix_bar(im) or _fix_logo(im)
    if fixed is None:
        return None
    buf = io.BytesIO()
    fixed.save(buf, 'PNG')
    return buf.getvalue(), f'{im.size[0]}×{im.size[1]}'


def _slide_rels(zip: zipfile.ZipFile, slide_xml: str) -> dict[str, bytes]:
    """幻灯片里每个 r:embed 对应的媒体字节。"""
    rels_name = slide_xml.replace('ppt/slides/', 'ppt/slides/_rels/') + '.rels'
    if rels_name not in zip.namelist():
        return {}
    out = {}
    for rel in ET.fromstring(zip.read(rels_name)):
        target = rel.get('Target', '')
        if rel.get('Type', '').endswith('/image') and target.startswith('../media/'):
            out[rel.get('Id')] = zip.read('ppt/media/' + target[len('../media/'):])
    return out


def unstretch_pictures(xml: bytes, media: dict[str, bytes]) -> tuple[bytes, int]:
    """⤷ 导出把转成图片的元素硬塞进元素的布局框，图片被拉伸（光晕横条变成粗条）。
    图片本身与摆放框的长宽比对不上时，按图片实际比例（转图片固定 2 倍图）居中摆放。"""
    root = etree.fromstring(xml)
    done = 0
    for pic in root.iter(f'{{{P}}}pic'):
        blip = pic.find('.//a:blip', NS)
        xfrm = pic.find('p:spPr/a:xfrm', NS)
        data = media.get(blip.get(f'{{{R}}}embed')) if blip is not None else None
        if not data or xfrm is None:
            continue
        iw, ih = Image.open(io.BytesIO(data)).size
        off, ext = xfrm.find('a:off', NS), xfrm.find('a:ext', NS)
        x, y, cx, cy = int(off.get('x')), int(off.get('y')), int(ext.get('cx')), int(ext.get('cy'))
        if abs(cx / cy - iw / ih) < 0.03 * iw / ih:
            continue
        nw, nh = iw / 2 * EMU_PER_PX, ih / 2 * EMU_PER_PX
        off.set('x', str(round(x + (cx - nw) / 2)))
        off.set('y', str(round(y + (cy - nh) / 2)))
        ext.set('cx', str(round(nw)))
        ext.set('cy', str(round(nh)))
        done += 1
    return etree.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True), done


def fix_gradient_stops(xml: bytes) -> tuple[bytes, int]:
    """拆掉渐变色标下的 <a:solidFill> 包装：<a:gs><a:solidFill><a:srgbClr/></a:solidFill></a:gs> → <a:gs><a:srgbClr/></a:gs>。
    色标里只能直接放颜色元素；多了这层包装，Apple 的渲染器把整个渐变画成黑的。"""
    root = etree.fromstring(xml)
    done = 0
    for gs in root.iter(f'{{{A}}}gs'):
        for wrap in gs.findall('a:solidFill', NS):
            if len(wrap):
                gs.replace(wrap, wrap[0])
                done += 1
    return etree.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True), done


def rescale_custom_geometry(xml: bytes) -> tuple[bytes, int]:
    """把自定义形状（a:custGeom）每条路径的坐标空间换成形状自身的尺寸（EMU）：w、h 取形状的 cx、cy，顶点坐标按同一比例换算。
    导出器按像素取整写路径坐标（宽高只有几十到几百）。Apple 的渲染器读这种路径时既可能画成一个点，
    放大后又按“坐标 = 绝对尺寸”来读（图形变大、偏向右下）；换成与 python-pptx 相同的写法（路径空间 = 形状尺寸），
    Powerpoint 按比例、Apple 按绝对值，两种读法结果一致。"""
    root = etree.fromstring(xml)
    done = 0
    for sp in root.iter(f'{{{P}}}sp'):
        geom = sp.find('p:spPr/a:custGeom', NS)
        ext = sp.find('p:spPr/a:xfrm/a:ext', NS)
        if geom is None or ext is None:
            continue
        cx, cy = int(ext.get('cx')), int(ext.get('cy'))
        for path in geom.iter(f'{{{A}}}path'):
            w, h = float(path.get('w') or 0), float(path.get('h') or 0)
            if not (0 < w and 0 < h):
                continue
            sx, sy = cx / w, cy / h
            if abs(sx - 1) < 1e-9 and abs(sy - 1) < 1e-9:
                continue

            def put(el, key, k):
                if el.get(key) is not None:
                    el.set(key, str(round(float(el.get(key)) * k)))

            put(path, 'w', sx); put(path, 'h', sy)
            for el in path.iter():
                if el.tag == f'{{{A}}}pt':
                    put(el, 'x', sx); put(el, 'y', sy)
                elif el.tag == f'{{{A}}}arcTo':
                    put(el, 'wR', sx); put(el, 'hR', sy)
            done += 1
    return etree.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True), done


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(next(line for line in __doc__.splitlines() if line.startswith('用法')))
        return 2
    src, dst = Path(argv[1]), Path(argv[2])
    boxes, stretched, stops, paths, images = 0, 0, 0, 0, []
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.startswith('ppt/slides/slide') and item.filename.endswith('.xml'):
                data, n = fix_gradient_stops(data)
                stops += n
                data, n = rescale_custom_geometry(data)
                paths += n
                data, n = widen_text_boxes(data)
                boxes += n
                data, n = unstretch_pictures(data, _slide_rels(zin, item.filename))
                stretched += n
            elif item.filename.startswith('ppt/media/') and item.filename.endswith('.png'):
                res = fix_white_background(data)
                if res:
                    data, size = res
                    images.append(f'{Path(item.filename).name}（{size}）')
            zout.writestr(item, data)
    print(f'渐变色标去掉包装 {stops} 处；自定义形状路径换成形状尺寸 {paths} 条；文字框留余量 {boxes} 个；'
          f'被拉伸的图片摆正 {stretched} 张；白底还原成透明 {len(images)} 张：{"、".join(images) or "无"} → {dst}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
