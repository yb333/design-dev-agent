#!/usr/bin/env python3
"""contest-segment deck 内容页生成器：重写 deck 内四个内容 section（CS:SECTIONS 标记块）。

用法：python3 docs/ppt/contest-segment_deck-studio.gen.py
版式：云山模板；每页一张主图（viewBox 与像素 1:1），全页浅色，只留一处深色或红色的重点。
页序：总图 → 前向（产出可验证）→ 后向（回路）→ 性能。总图给三块编号，展开页页眉用同一个名字，
右上角放一张小总图把本页展开的部分涂深。
改文字、坐标、数字一律走本文件；封面与结束页在标记块外，直接改 deck。
每行文字独立 <text>，deck 内按 E 可逐行改。页面文案与数字口径见同目录 .plan.md。
"""
from pathlib import Path

DECK = Path(__file__).with_name('contest-segment_deck-studio.html')
BEGIN = '<!-- CS:SECTIONS:BEGIN -->'
END = '<!-- CS:SECTIONS:END -->'
TOTAL = 6                  # deck 总页数（封面 + 4 内容页 + 结束页），页码用

# 云山 token + 语义色。每页最多两个彩色：深蓝（主链路、关键数字）/ 红（证伪、根因），琥珀只标「人」
NAVY, BLUE = '#16294a', '#2f6fd0'
G_BG, G_BG2, G_BD, GL = '#f3f5f8', '#e4e8ee', '#c9d2dd', '#9aa7b8'      # 浅灰底 / 更浅的块 / 线框 / 中灰线
AMBER, AMBER_BG, AMBER_DK = '#f59e0b', '#fef3c7', '#9a5b00'
RED = '#c5221f'
T1, T2, T3, T4 = '#1f2a3d', '#4b5b73', '#7b8899', '#aab5c3'
FONT = 'PingFang SC,Microsoft YaHei,sans-serif'
MONO = 'ui-monospace,Menlo,Consolas,monospace'


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def T(x, y, s, size=14, fill=T1, weight=None, anchor='start', mono=False, op=None):
    """一行文字。anchor 只用 start / middle / end，一律关键字传。"""
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    w = f' font-weight="{weight}"' if weight else ''
    f = f' font-family="{MONO}"' if mono else ''
    o = f' opacity="{op:g}"' if op is not None else ''
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{fill}"{w}{a}{f}{o}>'
            f'{esc(s)}</text>')


def R(x, y, w, h, fill='#fff', stroke='none', sw=1, rx=6, dash=None, op=None):
    s = f' stroke="{stroke}" stroke-width="{sw:g}"' if stroke != 'none' else ''
    d = f' stroke-dasharray="{dash}"' if dash else ''
    o = f' opacity="{op:g}"' if op is not None else ''
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" '
            f'fill="{fill}"{s}{d}{o}/>')


def L(x1, y1, x2, y2, stroke=T4, sw=1.4, marker=None, dash=None):
    m = f' marker-end="url(#{marker})"' if marker else ''
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{stroke}" '
            f'stroke-width="{sw:g}"{m}{d}/>')


def P(d, stroke=T4, sw=1.4, marker=None, dash=None, fill='none'):
    m = f' marker-end="url(#{marker})"' if marker else ''
    ds = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"{m}{ds} '
            f'stroke-linejoin="round"/>')


def HUMAN(cx, cy, r, size):
    """人的确认点：琥珀圆内写「人」。"""
    return (f'<circle cx="{cx:g}" cy="{cy:g}" r="{r:g}" fill="{AMBER_BG}" stroke="{AMBER}" '
            f'stroke-width="2.2"/>' + T(cx, cy + size * 0.36, '人', size, AMBER_DK, 700, anchor='middle'))


def svg_open(pid, h):
    def mk(name, color):
        return (f'<marker id="{pid}-{name}" markerUnits="userSpaceOnUse" markerWidth="12" '
                f'markerHeight="12" refX="10" refY="6" orient="auto">'
                f'<polygon points="0 0,12 6,0 12" fill="{color}"/></marker>')
    defs = mk('an', NAVY) + mk('ag', T4)
    return (f'<svg viewBox="0 0 1740 {h}" width="1740" height="{h}" '
            f'xmlns="http://www.w3.org/2000/svg" font-family="{FONT}"><defs>{defs}</defs>')


def thumb(hi):
    """右上角的小总图：hi 里的部分涂深。chain=整条交付主线；in/design/sql/ut/out=主线上的节点
    （输入 / 设计 / SQL·DQ / UT / 制品）；tools / roles / loop=脚本工具 / 模型岗 / 回路三条带。"""
    o = [f'<svg viewBox="0 0 360 92" width="432" height="110.4" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="{FONT}">']
    for name, y in (('交付主线', 13), ('脚本工具', 31), ('模型岗', 49), ('回路', 67)):
        o.append(T(0, y, name, 11, T2))
    nodes = (('in', '输入'), ('design', '设计'), ('sql', 'SQL·DQ'), ('ut', 'UT'), ('out', '制品'))
    for i, (k, name) in enumerate(nodes):
        x, w = 62 + i * 60, 54
        on = 'chain' in hi or k in hi
        o.append(R(x, 2, w, 14, NAVY if on else G_BG2, rx=2))
        o.append(T(x + w / 2, 12.5, name, 9.5, '#fff' if on else T2, 700, anchor='middle'))
        o.append(R(x, 22, w, 6, NAVY if 'tools' in hi else G_BG2, rx=1))
    for x in (62, 160, 258):
        o.append(R(x, 38, 94, 12, NAVY if 'roles' in hi else G_BG2, rx=2))
    o.append(R(62, 56, 294, 12, NAVY if 'loop' in hi else G_BG2, rx=6))
    o.append(T(0, 84, '总图 · 深色为本页展开的部分', 10.5, T3))
    o.append('</svg>')
    return '<div style="position:absolute;top:72px;right:90px;width:432px;height:110.4px">' + ''.join(o) + '</div>'


def section(num, label, eyebrow, title, claim, body, extra=''):
    return (f'<section class="slide" data-label="{label}">\n'
            f'  <div class="brand-corner"><i></i><i></i></div>\n'
            f'  <div class="eyebrow">{eyebrow}</div>\n'
            f'  <h3 class="title">{title}</h3>\n'
            f'  <p class="claim">{claim}</p>\n'
            f'{extra}\n'
            f'  <div class="body-area" style="margin-top:18px">\n{body}\n  </div>\n'
            f'  <div class="page-num">{num:02d} / {TOTAL}</div>\n</section>\n')


# ══════════════════════════════════════════════════════════════════
# 第 1 页 · 总图：多 agent 协作架构
# 重点：深色的交付主线；其余全是浅色线框。三块编号 = 后三页各展开哪里
# ══════════════════════════════════════════════════════════════════
def page1():
    pid = 'p1'
    o = [svg_open(pid, 790)]

    def chip(x0, x1, s):
        o.append(R(x0, 60, x1 - x0, 52, NAVY, rx=8))
        o.append(T((x0 + x1) / 2, 93, s, 16, '#fff', 700, anchor='middle'))

    def tool(x0, x1, s):
        o.append(R(x0, 162, x1 - x0, 56, '#fff', G_BD, 1.2, 8))
        o.append(T((x0 + x1) / 2, 196, s, 14, T1, 700, anchor='middle'))

    def num(cx, cy, n):
        o.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="11" fill="#fff" stroke="{BLUE}" stroke-width="1.6"/>')
        o.append(T(cx, cy + 4.5, str(n), 13, BLUE, 700, anchor='middle'))

    o.append(T(0, 18, '编排岗：起岗位、跑工具、守确认点，是唯一的编排者；不写脚本、不读输入原文', 13.5, T2))
    # 展开框 2：交付主线 + 脚本工具
    o.append(R(8, 34, 1724, 214, 'none', BLUE, 1.4, 14, '7 5'))
    o.append(R(1444, 22, 288, 28, '#fff', BLUE, 1.4, 14))
    o.append(T(1588, 41, '2  产出怎么做才可验证', 13.5, BLUE, 700, anchor='middle'))
    # 交付主线（本页重点）
    o.append(T(0, 82, '交付主线', 16, NAVY, 700))
    o.append(T(0, 104, '只传产物', 12, T3))
    chip(150, 294, '需求 · 映射')
    o.append(L(294, 86, 308, 86, T4, 1.6, f'{pid}-ag'))
    chip(316, 436, '精简输入')
    num(447, 61, 4)
    o.append(L(436, 86, 450, 86, T4, 1.6, f'{pid}-ag'))
    chip(458, 662, '设计')
    o.append(L(662, 86, 673, 86, T4, 1.6))
    o.append(HUMAN(692, 86, 19, 15))
    o.append(T(692, 142, '设计确认', 12.5, AMBER_DK, 700, anchor='middle'))
    o.append(L(711, 86, 722, 86, T4, 1.6, f'{pid}-ag'))
    chip(730, 880, '加工 SQL')
    chip(896, 1046, 'DQ 规则 SQL')
    o.append(T(888, 50, '并行', 12.5, BLUE, 700, anchor='middle'))
    num(1024, 45, 4)
    o.append(P('M805 112 V130 H1078 V88', T4, 1.4))
    o.append(L(1046, 86, 1100, 86, T4, 1.6, f'{pid}-ag'))
    chip(1110, 1220, 'UT')
    o.append(L(1220, 86, 1241, 86, T4, 1.6))
    o.append(HUMAN(1260, 86, 19, 15))
    o.append(T(1260, 142, '交付确认', 12.5, AMBER_DK, 700, anchor='middle'))
    o.append(L(1279, 86, 1288, 86, T4, 1.6, f'{pid}-ag'))
    chip(1300, 1410, '制品')
    o.append(L(1410, 86, 1428, 86, T4, 1.6, f'{pid}-ag'))
    o.append(T(1490, 68, '后三页分别展开', 13, T3))
    o.append(T(1490, 94, '2  产出怎么做才可验证', 13.5, BLUE, 700))
    o.append(T(1490, 118, '3  出错怎么回环', 13.5, BLUE, 700))
    o.append(T(1490, 142, '4  为什么快', 13.5, BLUE, 700))
    # 脚本工具
    o.append(R(8, 150, 1724, 80, G_BG, rx=10))
    o.append(T(24, 186, '脚本工具', 16, NAVY, 700))
    num(104, 181, 4)
    o.append(T(24, 208, '检查与装配，不靠模型', 12, T3))
    tool(150, 436, '预处理 · 预检 · 输入压缩')
    tool(458, 662, '设计检查（51 条）· 关联实测')
    tool(730, 880, '切片 · SQL 检查')
    tool(896, 1046, '切片 · DQ 检查')
    tool(1110, 1220, 'UT 两阶段')
    tool(1300, 1410, '制品装配')
    # 模型岗
    o.append(T(0, 326, '模型岗', 16, NAVY, 700))
    o.append(T(0, 348, '只写各自的产物', 12, T3))
    for cx in (406, 785, 993):
        o.append(L(cx - 4, 236, cx - 4, 258, T4, 1.6, f'{pid}-ag'))
        o.append(L(cx + 4, 236, cx + 4, 258, T4, 1.6, f'{pid}-ag'))
    o.append(R(150, 262, 512, 140, '#fff', NAVY, 1.6, 10))
    o.append(T(406, 302, '设计岗', 20, NAVY, 700, anchor='middle'))
    o.append(T(406, 334, '读精简输入，写设计', 15, T2, anchor='middle'))
    o.append(T(406, 366, '每个关联写一句结论：关联键是否唯一', 14.5, T1, anchor='middle'))
    o.append(R(690, 262, 190, 140, '#fff', NAVY, 1.6, 10))
    o.append(T(785, 302, '编码岗', 20, NAVY, 700, anchor='middle'))
    o.append(T(785, 332, '每条规则起一个', 13.5, T3, anchor='middle'))
    o.append(T(785, 362, '读切片，写加工 SQL', 14.5, T2, anchor='middle'))
    o.append(R(896, 262, 194, 140, '#fff', NAVY, 1.6, 10))
    o.append(T(993, 302, 'DQ 岗', 20, NAVY, 700, anchor='middle'))
    o.append(T(993, 332, '只读需求，写 DQ 规则', 13.5, T2, anchor='middle'))
    o.append(T(993, 362, '不复核别人的产出', 14.5, T1, anchor='middle'))
    # 展开框 3 + 回路
    o.append(R(8, 428, 1724, 300, 'none', BLUE, 1.4, 14, '7 5'))
    o.append(R(1508, 416, 224, 28, '#fff', BLUE, 1.4, 14))
    o.append(T(1620, 435, '3  出错怎么回环', 13.5, BLUE, 700, anchor='middle'))
    o.append(R(20, 440, 1700, 264, G_BG, rx=12))
    o.append(T(36, 568, '回路', 16, NAVY, 700))
    o.append(T(36, 590, '出错之后', 12, T3))

    def lb(x0, x1, y, name, sub):
        o.append(R(x0, y, x1 - x0, 52, '#fff', G_BD, 1.4, 8))
        o.append(T((x0 + x1) / 2, y + 22, name, 15, NAVY, 700, anchor='middle'))
        o.append(T((x0 + x1) / 2, y + 43, sub, 12.5, T3, anchor='middle'))

    lb(150, 300, 534, 'UT 失败', '报错只是症状')
    lb(340, 570, 534, '自动定位', '沿链路逐环对照')
    lb(610, 830, 534, '分流', '看问题出在哪一环')
    lb(870, 1150, 480, '技术问题 → 回原岗自动修', '最多 3 轮，不进人')
    lb(870, 1150, 600, '业务问题 → 带根因交人', '根因 · 证据 · 可选方案')
    lb(1210, 1420, 534, '重验 · 接着跑', '只重跑失败的那段')
    o.append(L(300, 560, 332, 560, T4, 1.6, f'{pid}-ag'))
    o.append(L(570, 560, 602, 560, T4, 1.6, f'{pid}-ag'))
    o.append(P('M830 560 H850 V506 H862', T4, 1.6, f'{pid}-ag'))
    o.append(P('M850 560 V626 H862', T4, 1.6, f'{pid}-ag'))
    o.append(P('M1150 506 H1180 V552 H1202', T4, 1.6, f'{pid}-ag'))
    o.append(P('M1150 626 H1180 V568 H1202', T4, 1.6, f'{pid}-ag'))
    o.append(P('M1315 534 V410', T4, 1.6, f'{pid}-ag'))
    o.append(T(1327, 476, '回到原岗位', 12.5, T3))
    o.append(T(150, 692, '技术问题＝SQL 报错、实现与设计不一致；业务问题＝口径、数据粒度这类要人定的', 13.5, T3))
    o.append('</svg>')
    return section(2, '1.1 总图', '1.1 · 设计开发段 / 总图',
                   '多 agent 协作架构：<span class="key">模型生成、脚本校验、人做裁决，出错走回路</span>',
                   '生成、校验、裁决分开：模型岗各写各的产物，脚本负责检查，人只做确认；后三页分别展开图中的 2、3、4',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 2 页 · 前向：产出可验证（展开总图的 2）
# 重点：红色的「实测不唯一 → 证伪」结论；三道工序全部浅色
# ══════════════════════════════════════════════════════════════════
def page2():
    pid = 'p2'
    o = [svg_open(pid, 760)]

    def head(x, n, name, sub):
        o.append(f'<circle cx="{x + 24}" cy="30" r="22" fill="{NAVY}"/>')
        o.append(T(x + 24, 39, n, 21, '#fff', 700, anchor='middle'))
        o.append(T(x + 58, 40, name, 25, NAVY, 700))
        o.append(T(x + 58, 68, sub, 15, T2))

    def chevron(x):
        o.append(f'<path d="M{x - 10} 415 L{x + 12} 445 L{x - 10} 475" fill="none" stroke="{G_BG2}" '
                 f'stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')

    def cross(cx, cy):
        o.append(f'<circle cx="{cx}" cy="{cy}" r="10" fill="#6b7a8f"/>')
        o.append(f'<path d="M{cx - 4.5} {cy - 4.5} L{cx + 4.5} {cy + 4.5} M{cx + 4.5} {cy - 4.5} '
                 f'L{cx - 4.5} {cy + 4.5}" stroke="#fff" stroke-width="2"/>')

    def check(cx, cy):
        o.append(f'<path d="M{cx - 6} {cy} L{cx - 1} {cy + 6} L{cx + 9} {cy - 7}" fill="none" '
                 f'stroke="#6b7a8f" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')

    head(0, '1', '结构化', '把判断写成明确的声明')
    head(580, '2', '规范检查', '脚本按固定规则查')
    head(1160, '3', '真实数据验证', '到库里实际查一遍')
    chevron(548)
    chevron(1128)

    # ① 结构化
    o.append(R(0, 100, 520, 112, G_BG, G_BD, 1.2, 14, '6 4'))
    o.append(T(28, 142, '“客户表按客户号应该唯一，', 18, T2))
    o.append(T(28, 176, '  删除的记录不算。”', 18, T2))
    o.append(T(504, 202, '需求原话', 12.5, T3, anchor='end'))
    o.append(L(260, 220, 260, 256, T4, 2, f'{pid}-ag'))
    o.append(T(276, 244, '设计岗必须写成', 14, T2, 700))
    o.append(R(0, 260, 520, 336, '#fff', G_BD, 1.4, 10))
    o.append(L(0, 372, 520, 372, G_BG2, 1))
    o.append(L(0, 484, 520, 484, G_BG2, 1))
    o.append(T(20, 328, '字段归属', 15, BLUE, 700))
    o.append(T(130, 328, 'c.del_flag', 19, NAVY, 700, mono=True))
    o.append(T(130, 356, '写明属于哪张表——订单表、客户表都有 del_flag', 13, T3))
    o.append(T(20, 440, '加工逻辑', 15, BLUE, 700))
    o.append(T(130, 440, "nvl(c.del_flag,'N')='N'", 17, BLUE, 700, mono=True))
    o.append(T(130, 468, '（删除标识为空或为 N 的记录有效）', 13.5, T3))
    o.append(T(20, 552, '关联结论', 15, BLUE, 700))
    o.append(T(130, 552, 'c.cust_id 唯一', 19, NAVY, 700))
    o.append(T(130, 580, '每个关联一句：关联键是否唯一', 13, T3))
    o.append(T(0, 646, '写法明确，脚本才查得了', 15, T1, 700))
    o.append(T(0, 674, '编码岗照搬表达式，不改口径', 13.5, T3))

    # ② 规范检查
    for sx, name in ((760, '写法规范'), (920, '对照库表')):
        o.append(R(sx, 110, 56, 410, G_BG, G_BD, 1.2, 6))
        o.append(T(sx + 28, 100, name, 13, T2, 700, anchor='middle'))
    for y, item, stop, label in ((185, 'del_flag', 1, '没写归属'), (290, 'c.cust_no', 2, '库里没有这列'),
                                 (395, 'c.del_flag', 0, '通过'), (500, 'c.cust_id', 0, '通过')):
        o.append(T(586, y + 5, item, 15, T1, mono=True))
        o.append(L(700, y, 758, y, GL, 1.6))
        if stop == 1:
            cross(788, y)
            o.append(T(832, y + 5, label, 14.5, T1, 700))
            continue
        o.append(f'<circle cx="788" cy="{y}" r="4.5" fill="#fff"/>')
        o.append(L(816, y, 918, y, GL, 1.6))
        if stop == 2:
            cross(948, y)
            o.append(T(992, y + 5, label, 14.5, T1, 700))
        else:
            o.append(f'<circle cx="948" cy="{y}" r="4.5" fill="#fff"/>')
            o.append(L(976, y, 1000, y, GL, 1.6))
            check(1012, y)
            o.append(T(1030, y + 5, label, 14.5, T2, 700))
    o.append(T(580, 566, '固定规则，零漏报；查不了库时降为提醒', 15, T1, 700))
    o.append(T(580, 594, '字段归属、加工逻辑、关联结论，同一把尺子查三行', 13.5, T3))

    # ③ 真实数据验证（本页重点：红色结论）
    o.append(R(1160, 96, 340, 50, '#fff', NAVY, 1.6, 8))
    o.append(T(1330, 128, '声明：c.cust_id 唯一', 17, NAVY, 700, anchor='middle'))
    o.append(L(1330, 154, 1330, 196, T4, 2, f'{pid}-ag'))
    o.append(T(1346, 184, '到库里实测', 14, T2, 700))
    base = 380
    # 柱高 = 该键在真实数据里的行数；三个重复键 ×3/×2/×2 共多出 4 行，对应回路页的「膨胀 0.4%」
    for i, (cnt, bad, name) in enumerate(((1, False, ''), (3, True, 'C0042'), (1, False, ''),
                                          (2, True, 'C0044'), (1, False, ''), (2, True, 'C0077'))):
        bx, w = 1196 + i * 48, 30
        h = cnt * 26
        o.append(R(bx, base - h, w, h, RED if bad else G_BG2, 'none' if bad else G_BD, 1, rx=3))
        if bad:
            o.append(T(bx + w / 2, base + 22, name, 12.5, T2, anchor='middle', mono=True))
            o.append(T(bx + w / 2, base - h - 8, f'×{cnt}', 16, RED, 700, anchor='middle'))
    o.append(L(1166, base, 1500, base, GL, 1.4))
    o.append(T(1508, 384, '行数', 12.5, T3))
    o.append(R(1160, 424, 580, 216, RED, rx=10))
    o.append(T(1184, 470, '实测 3 个重复 → 证伪', 24, '#fff', 700))
    o.append(T(1184, 512, '查得出在哪张表：客户表，不是订单表', 16, '#fff'))
    o.append(T(1184, 550, '带着证据交人定，不替人猜怎么收敛', 14.5, '#fff'))
    o.append(T(1184, 598, '出错后的定位用的也是这套办法（见回路）', 13.5, '#fff', op=.9))
    o.append(T(1160, 690, '另一路验证：DQ 岗只读需求，独立重算一遍，再和主链路比', 15, T1, 700))
    o.append(T(1160, 718, '两边对不上 = 需求有歧义，或某一边做错了', 13.5, T3))
    o.append('</svg>')
    return section(3, '1.2 产出可验证', '1.2 · 展开总图的 2：交付主线 + 脚本工具',
                   '产出结构化、脚本规范检查、真实数据验证：<span class="key">让模型的产出可验证</span>',
                   '模型写下的每条判断都是明确的写法：脚本按规范查得了，到真实数据里验得了',
                   '\n'.join(o), thumb({'chain', 'tools'}))


# ══════════════════════════════════════════════════════════════════
# 第 3 页 · 后向：回路（展开总图的 3）
# 重点：红框——比不上的那一环、被证伪的声明；回路、两条出路全浅色
# ══════════════════════════════════════════════════════════════════
def page3():
    pid = 'p3'
    o = [svg_open(pid, 790)]

    def lb(x0, x1, name):
        o.append(R(x0, 0, x1 - x0, 40, G_BG, G_BD, 1.2, 8))
        o.append(T((x0 + x1) / 2, 26, name, 14.5, T1, 700, anchor='middle'))

    for x0, x1, name in ((0, 190, '中断'), (226, 416, '定位根因'), (452, 630, '分流'),
                         (666, 890, '修复 或 人决'), (926, 1150, '重验 · 接着跑')):
        lb(x0, x1, name)
    for a, b in ((190, 226), (416, 452), (630, 666), (890, 926)):
        o.append(L(a, 20, b - 4, 20, T4, 1.6, f'{pid}-ag'))
    o.append(P('M1038 44 V60 H95 V48', T4, 1.4, f'{pid}-ag'))
    o.append(T(566, 76, '最多 3 轮，修不好带着证据停', 12.5, T3, anchor='middle'))

    o.append(T(0, 138, '逐环对照', 20, NAVY, 700))
    o.append(T(112, 138, '沿“需求 → 设计 → SQL → 数据”，相邻两环比一比；比不上的那一环，就是根因所在', 14.5, T2))

    def cn(x0, x1, name, sub):
        o.append(R(x0, 176, x1 - x0, 56, '#fff', G_BD, 1.4, 8))
        o.append(T((x0 + x1) / 2, 200, name, 16, NAVY, 700, anchor='middle'))
        o.append(T((x0 + x1) / 2, 221, sub, 12.5, T3, anchor='middle'))

    def lens(cx, n, bad=False):
        col = RED if bad else GL
        o.append(f'<circle cx="{cx}" cy="204" r="17" fill="#fff" stroke="{col}" stroke-width="2"/>')
        o.append(T(cx, 210, str(n), 15, col if bad else T2, 700, anchor='middle'))

    cn(0, 230, '需求', '需求方写的关联条件')
    o.append(L(230, 204, 400, 204, GL, 1.6))
    lens(315, 1)
    cn(400, 630, '设计', '设计岗写的条件与结论')
    o.append(L(630, 204, 800, 204, GL, 1.6))
    lens(715, 2)
    cn(800, 1030, '加工 SQL', '编码岗写的')
    o.append(L(1030, 204, 1200, 204, GL, 1.6))
    lens(1115, 3, bad=True)
    cn(1200, 1430, '真实数据', '库里实际的行')
    o.append(T(315, 268, '一致 → 问题不在需求与设计之间', 14.5, T2, 700, anchor='middle'))
    o.append(T(715, 268, '一致 → 问题不在设计与实现之间', 14.5, T2, 700, anchor='middle'))
    for y, q, a in ((330, '错在哪', '哪一环比不上，哪一条声明'),
                    (366, '为什么', '哪条假设在数据里不成立，证据是什么'),
                    (402, '怎么办', '按出问题的环节，决定谁来修（见下）')):
        o.append(T(0, y, q, 17, NAVY, 700))
        o.append(T(96, y, a, 14.5, T2))
    # 本页重点
    o.append(R(960, 296, 780, 214, RED, rx=10))
    o.append(T(984, 338, '对照 3 不成立：问题在“设计 → 数据”这一环', 21, '#fff', 700))
    o.append(T(984, 378, '设计岗写的“客户号唯一”，在真实数据里被证伪', 17, '#fff'))
    o.append(T(984, 416, '证据：3 个重复键，差在地区码；膨胀 0.4%', 15, '#fff'))
    o.append(T(984, 454, '需求与设计一致 → 问题在数据侧', 15, '#fff', 700))
    o.append(T(984, 488, '带着这些交人，不替人猜怎么收敛', 13.5, '#fff', op=.9))
    # 怎么办：两条出路
    o.append(R(0, 544, 820, 210, G_BG, G_BD, 1.2, 10))
    o.append(T(24, 584, '技术问题：回原岗自动修', 20, NAVY, 700))
    o.append(T(24, 620, 'SQL 报错、实现与设计不一致——报错本身就指出规则和列', 15, T2))
    o.append(T(24, 650, '恢复原会话改，最多 3 轮，重验后接着跑，不进人', 15, T2))
    o.append(T(24, 694, '例：SQL 报列不存在 → 定位到规则与列 → 编码岗改 → 重验通过', 13.5, T3))
    o.append(T(24, 720, '修不好：带着定位证据停，不空转', 13.5, T3))
    o.append(R(860, 544, 880, 210, G_BG, G_BD, 1.2, 10))
    o.append(T(884, 584, '业务问题：带着根因交人', 20, NAVY, 700))
    o.append(T(884, 620, '口径、数据粒度这类要人定的——交根因、证据、可选的处理方式', 15, T2))
    o.append(T(884, 650, '可选：修源端 ｜ 补采纳已声明的条件 ｜ 知情接受并留痕', 15, T1))
    o.append(T(884, 694, '例：人选“修源端”→ 答案带回设计岗 → 改完再过设计确认', 13.5, T3))
    o.append(T(884, 724, '人选完，答案带回原会话，只重跑失败的那一段', 15.5, NAVY, 700))
    o.append('</svg>')
    return section(4, '1.3 回路', '1.3 · 展开总图的 3：回路',
                   '出错后自动定位根因：<span class="key">技术问题自动修，业务问题交人定，定完接着跑</span>',
                   '回路的核心：出错后答得上三问——错在哪、为什么、怎么办',
                   '\n'.join(o), thumb({'loop'}))


# ══════════════════════════════════════════════════════════════════
# 第 4 页 · 性能（展开总图的 4）
# 重点：深色块「少等 20 分钟」；时间轴其余浅色
# ══════════════════════════════════════════════════════════════════
def page4():
    pid = 'p4'
    o = [svg_open(pid, 740)]
    X0, S = 640, 12.0                                   # 横轴：1 分钟 = 12px
    LB, MB = '#c5cfdb', '#dde2ea'                       # 按计划执行的条 / 改造前的条（都浅色）

    def tm(m):
        return X0 + S * m

    def bar(x0, x1, y, h, name, fill, color=NAVY, size=16, stroke='none'):
        o.append(R(x0, y, x1 - x0, h, fill, stroke, 1.2, 6))
        o.append(T((x0 + x1) / 2, y + h / 2 + size * 0.36, name, size, color, 700, anchor='middle'))

    def gate(cx, cy, name, ly):
        o.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="13" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="2"/>')
        o.append(T(cx, ly, name, 13, AMBER_DK, 700, anchor='middle'))

    def pbox(x0, x1, y, name, sub=None):
        o.append(R(x0, y, x1 - x0, 44, '#fff', G_BD, 1.4, 8))
        if sub:
            o.append(T((x0 + x1) / 2, y + 19, name, 14.5, NAVY, 700, anchor='middle'))
            o.append(T((x0 + x1) / 2, y + 37, sub, 12.5, T2, anchor='middle'))
        else:
            o.append(T((x0 + x1) / 2, y + 28, name, 14.5, NAVY, 700, anchor='middle'))

    # 图例
    o.append(R(96, 14, 22, 14, NAVY, rx=3))
    o.append(T(126, 26, '模型岗', 13, T2))
    o.append(R(192, 14, 22, 14, G_BG2, G_BD, 1, 3))
    o.append(T(222, 26, '脚本', 13, T2))
    o.append(f'<circle cx="288" cy="21" r="9" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="1.6"/>')
    o.append(T(304, 26, '设计确认', 13, T2))

    # 动态生成的执行计划
    o.append(T(96, 58, '动态生成的执行计划', 19, NAVY, 700))
    o.append(T(292, 58, '从设计里算出来：规则按先后排，能并行的放一批；按计划起岗位，不临场决定', 14.5, T3))
    pbox(96, 216, 112, '1  设计岗')
    o.append(L(216, 134, 240, 134, T4, 1.8, f'{pid}-ag'))
    pbox(246, 426, 112, '2  装配检查 · 关联实测')
    o.append(L(426, 134, 450, 134, T4, 1.8, f'{pid}-ag'))
    gate(464, 134, '设计确认', 104)
    o.append(L(478, 134, 512, 134, T4, 1.8, f'{pid}-ag'))
    o.append(L(520, 90, 520, 178, GL, 5))
    o.append(T(528, 76, '同批并行发起', 12.5, T2, 700))
    o.append(L(520, 106, 528, 106, T4, 1.8, f'{pid}-ag'))
    pbox(536, 826, 84, '3  编码岗 · 规则组 1', 'R1 ∥ R2 ∥ R3　组内并行')
    o.append(L(826, 106, 850, 106, T4, 1.8, f'{pid}-ag'))
    o.append(T(838, 76, '一组做完再做下一组', 12.5, T3, 700, anchor='middle'))
    pbox(856, 1046, 84, '规则组 2', 'R4 ∥ R5')
    o.append(L(1046, 106, 1080, 106, T4, 1.8, f'{pid}-ag'))
    o.append(L(520, 162, 528, 162, T4, 1.8, f'{pid}-ag'))
    pbox(536, 826, 140, 'DQ 岗', '有 DQ 需求才起')
    o.append(L(826, 162, 1080, 162, T4, 1.8))
    o.append(T(840, 182, '没有 DQ 需求：计划里写明跳过', 12.5, T3))
    o.append(L(1088, 90, 1088, 178, GL, 5))
    o.append(L(1088, 134, 1114, 134, T4, 1.8, f'{pid}-ag'))
    pbox(1120, 1260, 112, '4  UT 两阶段')
    o.append(L(1260, 134, 1284, 134, T4, 1.8, f'{pid}-ag'))
    gate(1298, 134, '交付确认', 104)
    o.append(L(1312, 134, 1346, 134, T4, 1.8, f'{pid}-ag'))
    pbox(1352, 1502, 112, '5  制品装配')

    # 时间轴：改造前（浅色参照）
    o.append(R(tm(40), 236, tm(60) - tm(40), 300, BLUE, op=0.10))
    o.append(T(0, 268, '改造前', 17, T2, 700))
    o.append(T(0, 290, 'DQ 排在设计确认之前', 12.5, T3))
    bar(tm(0), tm(40), 248, 44, '设计岗', MB, T2, 14)
    bar(tm(40), tm(60), 248, 44, 'DQ 岗', '#dfe7f2', NAVY, 14)
    gate(tm(60), 270, '设计确认', 241)
    bar(tm(60), tm(78), 248, 44, '编码岗', MB, T2, 14)
    bar(tm(78), tm(86), 248, 44, 'UT', '#eef1f5', T2, 13, G_BD)
    gate(tm(86), 270, '交付确认', 241)
    # 本页重点
    o.append(T(1240, 322, '按执行计划并行', 16, NAVY, 700, anchor='middle'))
    o.append(R(1124, 334, 232, 78, NAVY, rx=10))
    o.append(T(1240, 372, '少等 20 分钟', 29, '#fff', 700, anchor='middle'))
    o.append(T(1240, 398, '到设计确认 · 实测', 12.5, '#dce7f8', anchor='middle'))
    # 按计划执行
    o.append(T(0, 462, '按计划执行', 17, NAVY, 700))
    bar(tm(0), tm(40), 420, 82, '设计岗', LB)
    gate(tm(40), 461, '设计确认', 522)
    bar(1120, 1290, 420, 38, '规则组 1', LB, NAVY, 13)
    o.append(L(1290, 439, 1312, 439, T4, 1.6, f'{pid}-ag'))
    bar(1316, 1440, 420, 38, '规则组 2', LB, NAVY, 13)
    bar(1120, 1440, 462, 38, 'DQ 岗', '#d5e2f4', NAVY, 13)
    bar(1440, 1536, 420, 80, 'UT', '#eef1f5', NAVY, 15, G_BD)
    gate(1536, 461, '交付确认', 522)
    # 输入压缩
    o.append(T(96, 330, '输入压缩', 20, NAVY, 700))
    o.append(T(96, 354, '脚本派生，不是模型摘要', 14, T3))
    o.append(R(96, 420, 204, 82, G_BG, G_BD, 1.4, 8, '6 4'))
    o.append(T(198, 455, '需求 + 字段映射', 14, T2, 700, anchor='middle'))
    o.append(T(198, 483, '133KB', 18, NAVY, 700, anchor='middle'))
    o.append(L(300, 420, 372, 456, NAVY, 1.8))
    o.append(L(300, 502, 372, 462, NAVY, 1.8))
    o.append(R(384, 459, 116, 12, NAVY, rx=3))
    o.append(T(442, 446, '精简输入 24KB', 13.5, NAVY, 700, anchor='middle'))
    o.append(T(512, 462, '−82%', 26, NAVY, 700))
    o.append(L(500, 471, 634, 471, T4, 1.6, f'{pid}-ag'))
    # 校验脚本化
    o.append(T(0, 572, '校验脚本化', 18, NAVY, 700))
    o.append(R(96, 546, tm(86) - 96, 44, G_BG, G_BD, 1.2, 6))
    o.append(T(112, 574, '0 次模型调用', 13.5, NAVY, 700))
    for cx, s in ((358, '预处理 · 预检 · 输入压缩'), (880, '设计检查 51 条 · 关联实测 · 建表 DDL'),
                  (1280, '切片 · SQL 检查 · DQ 检查'), (1488, 'UT 两阶段'), (1612, '制品装配')):
        o.append(T(cx, 574, s, 13, T1, 700, anchor='middle'))
    o.append(T(96, 628, '检查与装配 4 毫秒（51 条检查），预处理 0.4 秒', 14, T2))
    o.append(T(96, 656, '算过的不重算：失败只重跑失败的那一段', 13.5, T3))
    o.append(T(0, 716, '时间轴时长为示意；实测数：设计确认少等 20 分钟（原来 40 分钟）、输入 −82%、检查与预处理耗时', 12.5, T3))
    o.append('</svg>')
    return section(5, '1.4 性能', '1.4 · 展开总图的 4：输入压缩 · 并行 · 脚本工具',
                   '用脚本压缩上下文、动态生成执行计划：<span class="key">交付更快，模型调用更少</span>',
                   '实测：设计岗输入 −82%，设计确认少等 20 分钟，检查与装配零模型调用',
                   '\n'.join(o), thumb({'in', 'sql', 'tools'}))


SECTIONS = page1() + '\n' + page2() + '\n' + page3() + '\n' + page4()


def main():
    html = DECK.read_text(encoding='utf-8')
    if BEGIN in html:
        i, j = html.index(BEGIN), html.index(END)
        new = html[:i] + BEGIN + '\n' + SECTIONS + html[j:]
    else:                                   # 首跑：接管脚手架的内容页骨架
        i = html.index('<!-- ═══ 内容页骨架')
        j = html.index('<section class="slide ending"')
        new = html[:i] + BEGIN + '\n' + SECTIONS + END + '\n\n' + html[j:]
    DECK.write_text(new, encoding='utf-8')
    print(f'已重写 4 个内容页 → {DECK.name}（{len(SECTIONS)} 字符）')


if __name__ == '__main__':
    main()
