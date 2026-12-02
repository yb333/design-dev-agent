#!/usr/bin/env python3
"""contest-segment deck 内容页生成器：重写 deck 内三个内容 section（CS:SECTIONS 标记块）。

用法：python3 docs/ppt/contest-segment_deck-studio.gen.py
版式：云山模板；每页一张主图作焦点（viewBox 与像素 1:1），辅助信息是图上的标注。
改文字、坐标、数字一律走本文件；封面与结束页在标记块外，直接改 deck。
每行文字独立 <text>，deck 内按 E 可逐行改。页面文案与数字口径见同目录 .plan.md。
"""
from pathlib import Path

DECK = Path(__file__).with_name('contest-segment_deck-studio.html')
BEGIN = '<!-- CS:SECTIONS:BEGIN -->'
END = '<!-- CS:SECTIONS:END -->'
TOTAL = 5                  # deck 总页数（封面 + 3 内容页 + 结束页），页码用

# 云山 token + 语义色（琥珀只表人闸口，红只表失败回环与反模式）
NAVY, DEEP, BLUE, BLUELT = '#16294a', '#0d2240', '#2f6fd0', '#63b3ff'
LINE = '#d5d9de'
TOOL_BG, TOOL_BD = '#eef4fd', '#bcd3f3'
SPINE_BG = '#f3f5f8'
AMBER, AMBER_BG, AMBER_DK = '#f59e0b', '#fef3c7', '#9a5b00'
RED, RED_BG = '#c5221f', '#fdecec'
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
    """人的裁决点：琥珀圆内写「人」。不用 polygon——导出器会丢 polygon，闭合 path 会导出失败。"""
    return (f'<circle cx="{cx:g}" cy="{cy:g}" r="{r:g}" fill="{AMBER_BG}" stroke="{AMBER}" '
            f'stroke-width="2.5"/>' + T(cx, cy + size * 0.36, '人', size, AMBER_DK, 700, anchor='middle'))


def BAN(cx, cy, r=10):
    """禁止记号：红圈加斜杠。"""
    k = r * 0.62
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{RED}" stroke-width="2.2"/>'
            f'<line x1="{cx - k:.1f}" y1="{cy + k:.1f}" x2="{cx + k:.1f}" y2="{cy - k:.1f}" '
            f'stroke="{RED}" stroke-width="2.2"/>')


def svg_open(pid, h):
    def mk(name, color):
        return (f'<marker id="{pid}-{name}" markerUnits="userSpaceOnUse" markerWidth="12" '
                f'markerHeight="12" refX="10" refY="6" orient="auto">'
                f'<polygon points="0 0,12 6,0 12" fill="{color}"/></marker>')
    defs = mk('an', NAVY) + mk('ab', BLUE) + mk('ar', RED) + mk('ag', T3)
    return (f'<svg viewBox="0 0 1740 {h}" width="1740" height="{h}" '
            f'xmlns="http://www.w3.org/2000/svg" font-family="{FONT}"><defs>{defs}</defs>')


def section(num, label, eyebrow, title, claim, body):
    return (f'<section class="slide" data-label="{label}">\n'
            f'  <div class="brand-corner"><i></i><i></i></div>\n'
            f'  <div class="eyebrow">{eyebrow}</div>\n'
            f'  <h3 class="title">{title}</h3>\n'
            f'  <p class="claim">{claim}</p>\n'
            f'  <div class="body-area" style="margin-top:18px">\n{body}\n  </div>\n'
            f'  <div class="page-num">{num:02d} / {TOTAL}</div>\n</section>\n')


# ══════════════════════════════════════════════════════════════════
# 第 1 页 · agent team 的架构与协作规程
# 焦点：一张图——产物主线在上、工具在中、模型岗在下，失败回环画在最下一层
# ══════════════════════════════════════════════════════════════════
def page1():
    pid = 'p1'
    o = [svg_open(pid, 760)]
    # 外框 = 编排岗
    o.append(R(0, 0, 1740, 760, fill='#fbfcfe', stroke='#cfd8e3', sw=1.2, rx=16))
    o.append(R(0, 0, 670, 48, NAVY, rx=14))
    o.append(R(0, 30, 670, 18, NAVY, rx=0))
    o.append(T(24, 31, '编排岗', 17, '#fff', 700))
    o.append(T(96, 31, '唯一编排点：跑工具 · 起岗位 · 分流 · 守闸口', 15, '#fff'))
    o.append(T(646, 31, '不写脚本 · 不读输入原文', 14, '#cfe0fb', anchor='end'))

    # ── 产物主线 ──
    o.append(R(16, 48, 1708, 124, fill=SPINE_BG, rx=10))
    o.append(T(34, 106, '结构化产物', 16, NAVY, 700))
    o.append(T(34, 130, '只经产物交接', 12.5, T3))
    o.append(T(236, 80, '上游：需求 · 字段映射', 12.5, T3, anchor='middle'))
    o.append(L(150, 114, 302, 114, T4, 1.6, f'{pid}-an'))

    def chip(x0, x1, s):
        o.append(R(x0, 88, x1 - x0, 52, '#fff', '#b9c5d6', 1.2, 8))
        o.append(T((x0 + x1) / 2, 121, s, 15.5, NAVY, 700, anchor='middle'))

    def gate(cx, name, sub):
        o.append(HUMAN(cx, 114, 24, 16))
        o.append(T(cx, 78, name, 14, AMBER_DK, 700, anchor='middle'))
        o.append(T(cx, 162, sub, 12.5, T3, anchor='middle'))

    chip(310, 420, '紧凑视图')
    o.append(L(420, 114, 446, 114, T4, 1.6, f'{pid}-an'))
    chip(454, 628, '设计决策 · TS')
    o.append(L(628, 114, 642, 114, T4, 1.6))
    gate(668, '闸口①', '设计确认')
    o.append(L(694, 114, 706, 114, T4, 1.6))
    chip(714, 884, '加工 SQL')
    chip(930, 1100, '质检 SQL')
    o.append(P('M704 114 V70 H916 V114 H920', T4, 1.6, f'{pid}-an'))      # 分叉：质检与编码并行
    o.append(T(810, 62, '并行', 12.5, T3, anchor='middle'))
    chip(1140, 1280, 'UT 报告')
    o.append(P('M820 140 V158 H1128 V118', T4, 1.6))                       # 汇合
    o.append(L(1100, 114, 1132, 114, T4, 1.6, f'{pid}-an'))
    o.append(L(1280, 114, 1284, 114, T4, 1.6))
    gate(1310, '闸口②', '交付确认')
    chip(1340, 1450, '制品包')
    o.append(L(1336, 114, 1340, 114, T4, 1.6))
    o.append(L(1450, 114, 1700, 114, T4, 1.6, f'{pid}-an'))
    o.append(T(1587, 80, '下游：可测试的数据资产', 12.5, T3, anchor='middle'))

    # ── 工具层 ──
    o.append(R(16, 196, 1708, 96, fill=TOOL_BG, rx=10))
    o.append(T(34, 238, '确定性工具', 16, NAVY, 700))
    o.append(T(34, 262, '同输入必同结果', 12.5, T3))

    def strip(x0, x1, name, sub):
        cx = (x0 + x1) / 2
        o.append(R(x0, 208, x1 - x0, 72, '#fff', TOOL_BD, 1.2, 8))
        o.append(T(cx, 240, name, 15, NAVY, 700, anchor='middle'))
        if sub:
            o.append(T(cx, 264, sub, 12.5, T3, anchor='middle'))

    strip(150, 634, '预处理 · 预检 · 装配校验（51 条）· 关联实测', '结构闭合 · 引用存在 · 关联安全 ｜ 只管形式，不管方案')
    strip(714, 884, '切片 · 静态检查', '字段覆盖 · 表达式对账')
    strip(930, 1100, '闭包切片 · 质检校验', '需求对照 · 幻觉列')
    strip(1140, 1280, 'UT 两阶段', '预检 + 执行')
    strip(1340, 1450, '制品装配', '')

    # ── 模型岗 ──
    o.append(T(34, 408, '模型岗', 16, NAVY, 700))
    o.append(T(34, 432, '只写自己的产物', 12.5, T3))

    def role(cx, half, title, sub1, sub2, tag):
        o.append(R(cx - half, 350, half * 2, 140, NAVY, rx=12))
        o.append(T(cx, 392, title, 18, '#fff', 700, anchor='middle'))
        o.append(T(cx, 420, sub1, 13.5, '#dce7f8', anchor='middle'))
        o.append(T(cx, 441, sub2, 13.5, '#dce7f8', anchor='middle'))
        o.append(T(cx, 468, tag, 12.5, BLUELT, anchor='middle'))
        # 岗位 ↔ 工具：会话内自跑
        o.append(L(cx - 6, 284, cx - 6, 344, T4, 1.4, f'{pid}-ag'))
        o.append(L(cx + 6, 346, cx + 6, 286, T4, 1.4, f'{pid}-ag'))
        o.append(T(cx + 18, 321, '自跑 · 秒级', 12, T3))

    role(392, 242, '设计岗', '读紧凑视图', '写设计决策', '每个关联带一条安全结论')
    role(799, 95, '编码岗 × N', '读单规则切片', '写加工 SQL', '每条规则起一个 · 表达式直搬')
    role(1015, 95, '质检岗', '读需求闭包切片', '写质检 SQL', '不读设计口径与加工 SQL')
    o.append(T(1470, 424, 'UT 与制品阶段没有模型岗：纯工具执行', 13, T3, anchor='middle'))

    # ── 失败处置：回环画在最下一层 ──
    o.append(T(34, 606, '失败处置', 16, RED, 700))
    o.append(T(34, 630, '回环到根因', 12.5, T3))
    xd = 1240                                             # UT 工具条内：失败从这里出发
    o.append(P(f'M{xd} 284 V722 H1076', RED, 3.2))        # 干线：UT → 人定根因
    # 细回环：SQL 报错类 → 原岗自修
    o.append(P(f'M{xd} 548 H799 V500', RED, 1.6, f'{pid}-ar', '6 4'))
    o.append(L(1015, 548, 1015, 502, RED, 1.6, f'{pid}-ar', '6 4'))
    o.append(T(907, 538, 'SQL 报错类 → 自修复', 13, RED, 700, anchor='middle'))
    o.append(T(1128, 538, '恢复原会话 · 最多 3 轮', 12.5, RED, anchor='middle'))
    # 禁走：告警不回质检岗
    o.append(L(xd, 452, 1124, 452, T3, 1.4, f'{pid}-ag', '5 4'))
    o.append(BAN(1182, 452))
    o.append(T(1176, 426, '告警不自动回修', 12.5, T2, 700, anchor='middle'))
    o.append(T(1176, 443, '攒到闸口② 人判', 12.5, T2, anchor='middle'))

    def badge(cx, cy, n):
        o.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="12" fill="{RED}"/>')
        o.append(T(cx, cy + 5, str(n), 14, '#fff', 700, anchor='middle'))

    # 规程五步，沿干线编号
    badge(xd, 330, 1)
    o.append(T(xd + 24, 335, '自诊断：UT 报告落盘，带样例', 13, T2, 700))
    badge(xd, 592, 2)
    o.append(T(xd - 24, 597, '自诊断：工具定位，逐表查键唯一性，指出哪张表贡献了重复', 13, T2, 700, anchor='end'))
    o.append(HUMAN(1040, 722, 36, 22))
    o.append(T(1040, 652, '人定根因：带定位证据交人，不空转', 14, AMBER_DK, 700, anchor='middle'))
    o.append(T(1040, 674, '选项：修源端 ｜ 补采纳已声明条件 ｜ 知情接受并留痕', 12.5, T3, anchor='middle'))
    o.append(P('M1004 722 H392 V502', RED, 3.2, f'{pid}-ar'))
    o.append(T(1160, 712, '数据类问题', 13.5, RED, 700, anchor='middle'))
    badge(900, 722, 4)
    o.append(T(878, 704, '自修复：带答案回环，只带裁决，不带分析', 13.5, RED, 700, anchor='middle'))
    badge(392, 600, 5)
    o.append(T(416, 596, '自修复：恢复原会话重验', 13.5, RED, 700))
    o.append(T(416, 616, '改了设计必回闸口①', 13.5, RED, 700))
    # 禁走：数据类不回编码岗
    o.append(L(720, 722, 720, 502, T3, 1.4, f'{pid}-ag', '5 4'))
    o.append(BAN(720, 600))
    o.append(T(704, 650, '数据问题禁回编码岗', 14, RED, 700, anchor='end'))
    o.append(T(704, 670, '模型在报错压力下会把「做对」换成「过检」', 12.5, T2, anchor='end'))
    o.append(T(704, 690, '去重消症状 · 置空打补丁 · 改字段类型', 12.5, T2, anchor='end'))
    # 图例
    lx, ly = 1272, 636
    o.append(L(lx, ly, lx + 46, ly, RED, 3))
    o.append(T(lx + 58, ly + 5, '必须经人裁决的回环（数据类）', 13, T2))
    o.append(L(lx, ly + 30, lx + 46, ly + 30, RED, 1.6, dash='6 4'))
    o.append(T(lx + 58, ly + 35, '原岗可自修的回环（SQL 报错类）', 13, T2))
    o.append(BAN(lx + 23, ly + 60, 8))
    o.append(T(lx + 58, ly + 65, '禁止的捷径', 13, T2))
    o.append('</svg>')

    capabilities = (
        '<div style="display:flex;gap:30px;margin-top:8px;font-size:14.5px;line-height:1.5;white-space:nowrap">'
        '<span style="color:var(--ys-navy);font-weight:700">得到的能力</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">自诊断</b>　报错带层级导航，关联实测指出哪张表贡献了重复</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">自修复</b>　SQL 报错类恢复原会话修，最多 3 轮；修不好带证据交人</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">修根因</b>　数据类禁回编码岗，由人定根因后带答案回环</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">改不了判据</b>　写权限 = 产物域；改了设计必回闸口①</span>'
        '</div>')
    svg = '\n'.join(o)
    return section(2, '1.1 架构与规程', '1.1 · 设计开发段 / 架构与规程',
                   'agent team 的架构与协作规程：<span class="key">具备自诊断、自修复能力</span>',
                   '生成、校验、裁决三权分立；失败由工具定位到根因——SQL 报错类自修，数据与语义类由人裁决后带答案回环',
                   svg + capabilities)


# ══════════════════════════════════════════════════════════════════
# 第 2 页 · 外化、判定、实证
# 焦点：三道工序的流水线，一个例子（订单 ⋈ 客户）从头走到尾
# ══════════════════════════════════════════════════════════════════
def page2():
    pid = 'p2'
    o = [svg_open(pid, 800)]

    def head(x, n, title, sub):
        o.append(f'<circle cx="{x + 22}" cy="28" r="22" fill="{NAVY}"/>')
        o.append(T(x + 22, 37, n, 21, '#fff', 700, anchor='middle'))
        o.append(T(x + 56, 38, title, 28, NAVY, 700))
        o.append(T(x + 56, 68, sub, 15, T2))

    def chevron(x):
        o.append(f'<path d="M{x - 10} 300 L{x + 14} 332 L{x - 10} 364" fill="none" stroke="{BLUELT}" '
                 f'stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')

    # ── 1 外化 ──
    head(0, '1', '外化', '让判断写在外面：设计岗的产出是结构化声明')
    o.append(R(0, 96, 500, 104, '#f6f7f9', T4, 1.4, 16, '6 4'))
    o.append(L(64, 200, 34, 226, T4, 1.4))
    o.append(L(34, 226, 44, 200, T4, 1.4))
    o.append(R(44, 197, 20, 6, '#f6f7f9', rx=0))
    o.append(T(28, 132, '“客户表按客户号应该唯一，', 17, T2))
    o.append(T(28, 166, '  删除的记录不算。”', 17, T2))
    o.append(T(486, 191, '自然语言 · 机器读不了', 12.5, T3, anchor='end'))
    o.append(L(250, 210, 250, 244, NAVY, 3, f'{pid}-an'))
    o.append(T(266, 234, '设计岗必须写成', 14, T2, 700))
    o.append(R(0, 252, 500, 364, '#fff', LINE, 1.2, 10))
    o.append(R(0, 252, 500, 38, NAVY, rx=10))
    o.append(R(0, 272, 500, 18, NAVY, rx=0))
    o.append(T(16, 277, '设计声明', 15, '#fff', 700))
    o.append(L(0, 398, 500, 398, LINE, 1))
    o.append(L(0, 506, 500, 506, LINE, 1))
    for y0, name in ((290, '引用'), (398, '口径'), (506, '断言')):
        o.append(T(16, y0 + 42, name, 15, BLUE, 700))
    o.append(T(84, 334, 'c.del_flag', 18, NAVY, 700, mono=True))
    o.append(T(84, 368, '订单表、客户表都有 del_flag：归属必须写明，一律「别名.字段」', 13.5, T3))
    o.append(T(84, 442, "nvl(c.del_flag,'N')='N'", 17, BLUE, 700, mono=True))
    o.append(T(324, 442, '（删除标识为空或为 N 有效）', 12.5, T3))
    o.append(T(84, 476, '半角 = 可执行的表达式，全角 = 解释', 13.5, T2))
    o.append(T(488, 476, '编码岗直搬表达式', 13.5, T2, anchor='end'))
    o.append(T(84, 550, 'c.cust_id 唯一', 17, NAVY, 700))
    o.append(T(84, 584, '关联 o ⋈ c 的安全结论；每个关联一条，按别名一一对应', 13.5, T3))
    chevron(530)

    # ── 2 判定 ──
    head(560, '2', '判定', '封闭规则 + 真实库：确定性判定，不靠模型')
    rows = [(162, 'del_flag', 'ban1', '未限定', None),
            (200, 'c.cust.cust_id', 'ban1', '三段式', None),
            (286, 'c.cust_no', 'ban2', '库里没有', '幻觉列 / 过期引用'),
            (348, 'c.del_flag', 'ok', '存在', None),
            (410, 'o.cust_id', 'ok', '存在', None)]
    for sx, name in ((712, '纯语法'), (890, '查真实库')):
        o.append(R(sx, 116, 60, 316, '#dbe8fb', BLUE, 1.4, 6))
        o.append(R(sx, 94, 60, 26, BLUE, rx=5))
        o.append(T(sx + 30, 112, name, 13.5, '#fff', 700, anchor='middle'))

    def cross(cx, cy):
        o.append(f'<circle cx="{cx}" cy="{cy}" r="11" fill="{RED}"/>')
        o.append(f'<path d="M{cx - 5} {cy - 5} L{cx + 5} {cy + 5} M{cx + 5} {cy - 5} L{cx - 5} {cy + 5}" '
                 f'stroke="#fff" stroke-width="2"/>')

    for y, item, kind, label, sub in rows:
        o.append(T(566, y + 5, item, 14.5, T1, mono=True))
        o.append(L(700, y, 710, y, T4, 1.6))
        if kind == 'ban1':
            cross(742, y)
            o.append(T(786, y + 6, label, 14, RED, 700))
            if sub:
                o.append(T(786, y + 25, sub, 12.5, T3))
        else:
            o.append(f'<circle cx="742" cy="{y}" r="4.5" fill="#fff"/>')
            o.append(L(772, y, 888, y, T4, 1.6))
            if kind == 'ban2':
                cross(920, y)
                o.append(T(956, y + 6, label, 14, RED, 700))
                if sub:
                    o.append(T(956, y + 25, sub, 12.5, T3))
            else:
                o.append(f'<circle cx="920" cy="{y}" r="4.5" fill="#fff"/>')
                o.append(L(950, y, 972, y, T4, 1.6))
                o.append(f'<path d="M980 {y} L987 {y + 7} L1000 {y - 8}" fill="none" stroke="{BLUE}" '
                         f'stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>')
                o.append(T(1010, y + 6, label, 14, NAVY, 700))
    o.append(T(742, 468, '封闭规则，零漏报', 14.5, NAVY, 700, anchor='middle'))
    o.append(T(742, 492, '不靠白名单枚举', 12.5, T3, anchor='middle'))
    # 真实库
    o.append(R(860, 474, 120, 74, '#fff', BLUE, 1.5, 0))
    o.append(f'<ellipse cx="920" cy="548" rx="60" ry="14" fill="#fff" stroke="{BLUE}" stroke-width="1.5"/>')
    o.append(f'<ellipse cx="920" cy="474" rx="60" ry="14" fill="#fff" stroke="{BLUE}" stroke-width="1.5"/>')
    o.append(L(920, 458, 920, 438, BLUE, 1.8, f'{pid}-ab'))
    o.append(T(920, 506, '真实库表结构', 13.5, NAVY, 700, anchor='middle'))
    o.append(T(920, 527, '+ 设计声明集', 12.5, T3, anchor='middle'))
    o.append(T(566, 602, '真值来自真实库：幻觉与过期引用一并拦；查不到库时降为告警，不硬拦', 14, T2))
    o.append(T(566, 630, '同一把尺子量三行：引用查存在 ｜ 口径做表达式对账 ｜ 断言查条目齐全', 13, T3))
    chevron(1110)

    # ── 3 实证 ──
    head(1140, '3', '实证', '判定不了的，拿声明到真实数据上做实验')
    # 断言-实证
    o.append(T(1140, 108, '断言 · 实证', 16.5, NAVY, 700))
    o.append(R(1140, 124, 260, 44, '#fff', NAVY, 1.4, 8))
    o.append(T(1270, 152, '声明：c.cust_id 唯一', 15.5, NAVY, 700, anchor='middle'))
    o.append(L(1270, 172, 1270, 214, T4, 1.8, f'{pid}-ag'))
    o.append(T(1284, 200, '按声明条件在真实库计数', 13, T2))
    base = 352
    for bx, cnt, bad in ((1196, 3, True), (1262, 1, False), (1328, 1, False)):
        h = cnt * 26
        o.append(R(bx, base - h, 40, h, RED if bad else TOOL_BD, rx=3))
        o.append(T(bx + 20, base + 22, f'C00{41 + (bx - 1196) // 66}', 12.5, T2, anchor='middle', mono=True))
        o.append(T(bx + 20, base - h - 8, f'×{cnt}', 15 if bad else 13, RED if bad else T2,
                   700 if bad else None, anchor='middle'))
    o.append(L(1166, base, 1396, base, T4, 1.4))
    o.append(T(1404, 348, '行数', 12.5, T3))
    o.append(T(1140, 398, '声明唯一，实测不唯一 → 证伪', 16, RED, 700))
    o.append(T(1140, 426, '工具逐表归因：重复来自客户表 c，不是订单表 o', 13, T2))
    o.append(T(1140, 450, '带证据上报人，由人定收敛口径', 13, T2))
    # 差分质检
    o.append(T(1470, 108, '差分质检', 16.5, NAVY, 700))
    o.append(R(1470, 126, 176, 58, NAVY, rx=8))
    o.append(T(1558, 151, '主链路', 15, '#fff', 700, anchor='middle'))
    o.append(T(1558, 172, '设计 → 编码', 12.5, '#dce7f8', anchor='middle'))
    o.append(R(1470, 224, 176, 58, '#fff', BLUE, 1.4, 8))
    o.append(T(1558, 259, '质检岗 · 独立重算', 15, BLUE, 700, anchor='middle'))
    o.append(L(1646, 155, 1688, 197, T4, 1.6, f'{pid}-ag'))
    o.append(L(1646, 253, 1688, 211, T4, 1.6, f'{pid}-ag'))
    o.append(f'<circle cx="1704" cy="204" r="20" fill="#fff" stroke="{BLUE}" stroke-width="1.8"/>')
    o.append(T(1704, 210, '比', 15, BLUE, 700, anchor='middle'))
    o.append(T(1470, 318, '一致 → 通过', 14, NAVY, 700))
    o.append(T(1470, 344, '不一致 → 需求歧义或缺陷', 14, RED, 700))
    o.append(T(1470, 384, '输入隔离：只读需求与字段映射，', 13, T2))
    o.append(T(1470, 406, '不读设计口径与加工 SQL，不碰中间表', 13, T2))
    # 收口
    o.append(HUMAN(1152, 512, 13, 12))
    o.append(T(1176, 518, '机器能判的判完，剩下的语义终裁交人（闸口①②）', 15.5, AMBER_DK, 700))
    o.append(T(1176, 546, '质检岗是探测器不是裁判：非零行是告警，不是结论', 13, T2))

    # ── 底部：点睛 + 证据（降为脚注级）──
    o.append(L(0, 640, 1740, 640, LINE, 1))
    o.append(T(0, 682, '点睛', 13.5, BLUE, 700))
    o.append(T(48, 682, '写路径按名投影', 15.5, NAVY, 700))
    o.append(T(0, 718, 'INSERT INTO t (清单) SELECT 清单 FROM (原 SELECT) _src', 17, BLUE, 700, mono=True))
    o.append(T(0, 752, '列清单与投影同源书写、按名对齐，与 SELECT 内层顺序无关：列错位从「检测」变成「不可能」', 14, T2))
    o.append(T(0, 780, '模板示例直喂校验器：模板不能与校验器漂移', 13, T3))
    o.append(T(1150, 682, '51 条装配校验，报错带层级导航；1777 条测试守护', 15.5, NAVY, 700))
    o.append(T(1150, 712, '校验是岗位的工作台工具：写、跑、按报错修，会话内秒级反馈', 14, T2))
    o.append(T(1150, 740, '成本近零：装配 + 51 条校验 4 毫秒', 13.5, T3))
    o.append('</svg>')
    return section(3, '1.2 外化判定实证', '1.2 · 设计开发段 / 外化·判定·实证',
                   '外化、判定、实证：<span class="key">让模型的产出可验证</span>',
                   '模型的语义产出本来不可判定——分三步变成可判定、可实验的形态',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 3 页 · 同一个架构为什么快
# 焦点：一张时间轴（改造前 / 现行），三个省时点标在它起作用的位置
# ══════════════════════════════════════════════════════════════════
def page3():
    pid = 'p3'
    o = [svg_open(pid, 800)]
    X0, S = 330, 13.0                                   # 横轴：1 分钟 = 13px

    def tm(m):
        return X0 + S * m

    # 图例
    o.append(R(0, 6, 22, 14, NAVY, rx=3))
    o.append(T(30, 18, '模型岗', 13, T2))
    o.append(R(96, 6, 22, 14, TOOL_BG, TOOL_BD, 1, 3))
    o.append(T(126, 18, '确定性工具', 13, T2))
    o.append(f'<circle cx="222" cy="13" r="9" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="1.6"/>')
    o.append(T(238, 18, '人闸口', 13, T2))

    def bar(x0, x1, y, h, name, fill, stroke='none', color='#fff', size=15):
        o.append(R(x0, y, x1 - x0, h, fill, stroke, 1.2, 6))
        o.append(T((x0 + x1) / 2, y + h / 2 + size * 0.36, name, size, color, 700, anchor='middle'))

    def tick(x, y, h):
        o.append(R(x, y, 12, h, TOOL_BG, TOOL_BD, 1, 2))

    def gate(cx, cy, name):
        o.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="13" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="2"/>')
        o.append(T(cx, cy - 44, name, 13, AMBER_DK, 700, anchor='middle'))

    # 省下的等待（焦点）
    o.append(R(tm(40), 40, tm(20), 266, BLUE, op=0.10))
    # 改造前
    o.append(T(0, 86, '改造前', 19, T2, 700))
    o.append(T(0, 110, '质检排在设计确认之前', 13, T3))
    tick(318, 60, 60)
    tick(tm(40) - 12, 60, 60)
    bar(tm(0), tm(40), 60, 60, '设计岗', NAVY)
    tick(tm(60) - 12, 60, 60)
    bar(tm(40), tm(60), 60, 60, '质检岗', BLUE)
    gate(tm(60), 90, '闸口①')
    tick(tm(78) - 12, 60, 60)
    bar(tm(60), tm(78), 60, 60, '编码岗', NAVY)
    bar(tm(78), tm(86), 60, 60, 'UT', TOOL_BG, TOOL_BD, NAVY, 14)
    gate(tm(86), 90, '闸口②')
    # 现行
    o.append(T(0, 248, '现行', 19, BLUE, 700))
    o.append(T(0, 272, '设计确认后，编码与质检并行', 13, T3))
    tick(318, 220, 66)
    tick(tm(40) - 12, 220, 66)
    bar(tm(0), tm(40), 220, 66, '设计岗', NAVY)
    gate(tm(40), 253, '闸口①')
    tick(tm(60) - 12, 220, 30)
    tick(tm(60) - 12, 256, 30)
    bar(tm(40), tm(60), 220, 30, '编码岗 × N', NAVY, size=13)
    bar(tm(40), tm(60), 256, 30, '质检岗', BLUE, size=13)
    bar(tm(60), tm(68), 220, 66, 'UT', TOOL_BG, TOOL_BD, NAVY, 14)
    gate(tm(68), 253, '闸口②')
    # 焦点数字
    o.append(P(f'M{tm(40) + 4:g} 136 V146 H{tm(60) - 4:g} V136', BLUE, 2.2))
    o.append(T(980, 184, '少等 20 分钟', 32, BLUE, 700, anchor='middle'))
    o.append(T(980, 212, '计划驱动并行 · 内网实测', 13, BLUE, anchor='middle'))

    # 引线
    o.append(P(f'M590 292 V344 H270 V396', T4, 1.3, dash='5 4'))
    o.append(P('M980 310 V344 H850 V396', T4, 1.3, dash='5 4'))
    o.append(P('M1167 292 V344 H1450 V396', T4, 1.3, dash='5 4'))

    # ① 上下文工程 → 输入更小：先技术，再结果，最后怎么做
    o.append(T(0, 424, '上下文工程', 21, NAVY, 700))
    o.append(T(0, 450, '确定性投影 + 按需取料', 14.5, T2))
    o.append(T(0, 506, '−82%', 46, BLUE, 700))
    o.append(T(150, 504, '设计岗输入视图 133KB → 24KB（264 字段）', 16, T1, 700))
    o.append(T(0, 542, '视图由脚本从同一份事实源派生，不是模型摘要；压缩靠去噪去重，不裁信息', 13.5, T2))
    o.append(T(0, 566, '优化场景实测：设计岗输入约 13K token', 13.5, T3))
    o.append(T(0, 598, '推：常用输入由脚本预先投影；拉：9 个岗位工具按需取料', 13.5, T2))
    o.append(T(0, 622, '闭包切片 · 预填表单 · 零参数派生 · 输出即用', 13, T3))
    # ② 计划驱动并行 → 等待更短
    o.append(T(580, 424, '计划驱动并行', 21, NAVY, 700))
    o.append(T(580, 450, '并行分组写进设计，执行计划由工具派生', 14.5, T2))
    o.append(T(580, 506, '闸口① 少等 20 分钟', 26, BLUE, 700))
    o.append(T(580, 534, '内网实测，基线 40 分钟', 13.5, T3))
    o.append(T(580, 568, '数据流依赖 + 调度分组，装配校验闭合、无环；', 13.5, T2))
    o.append(T(580, 592, '组内并行、组间串行；没需求不起岗；失败只恢复那一个会话', 13.5, T2))
    # ③ 脚本化 + 落盘复用 → 调用更少
    o.append(T(1160, 424, '脚本化 + 落盘复用', 21, NAVY, 700))
    o.append(T(1160, 450, '确定性步骤交给脚本，算过的不重算', 14.5, T2))
    o.append(T(1160, 506, '0', 46, BLUE, 700))
    o.append(T(1194, 504, '次模型调用：装配 + 51 条校验 4 毫秒', 16, T1, 700))
    o.append(T(1160, 542, '预处理 0.4 秒（264 字段）；校验不花模型往返，每个岗位才敢在会话内自跑', 13.5, T2))
    o.append(T(1160, 598, '落盘即缓存：算过的不重算，失败只重跑失败段', 13.5, T2))
    # 同一个架构的另一面
    o.append(L(216, 668, 1740, 668, LINE, 1))
    o.append(T(0, 673, '同一个架构，准确性的另一面', 13.5, T3, 700))
    for x, s in ((0, '质检岗读不到设计口径，才有独立的差分重算'),
                 (580, '产物过闸才算数，交接偏差查得出'),
                 (1160, '同输入必同结果，零静默放行')):
        o.append(R(x, 690, 30, 22, NAVY, rx=4))
        o.append(T(x + 15, 707, '准', 14, '#fff', 700, anchor='middle'))
        o.append(T(x + 42, 707, s, 14.5, NAVY, 700))
    o.append(T(0, 772, '图中时长为示意；实测数只有「闸口①少等 20 分钟」（基线 40 分钟，内网 2026-09）', 12.5, T3))
    o.append('</svg>')
    return section(4, '1.3 上下文工程·并行·脚本化', '1.3 · 设计开发段 / 上下文工程 · 并行 · 脚本化',
                   '上下文工程、计划驱动并行、脚本化：<span class="key">输入更小，等待更短，调用更少</span>',
                   '实测结果：设计岗输入视图 −82%，闸口①少等 20 分钟，校验与装配零模型调用（51 条校验 4 毫秒）',
                   '\n'.join(o))


SECTIONS = page1() + '\n' + page2() + '\n' + page3()


def main():
    html = DECK.read_text(encoding='utf-8')
    if BEGIN in html:
        i, j = html.index(BEGIN), html.index(END)
        new = html[:i] + BEGIN + '\n' + SECTIONS + html[j:]
    else:                                   # 首跑：接管脚手架的三个内容页骨架
        i = html.index('<!-- ═══ 内容页骨架')
        j = html.index('<section class="slide ending"')
        new = html[:i] + BEGIN + '\n' + SECTIONS + END + '\n\n' + html[j:]
    DECK.write_text(new, encoding='utf-8')
    print(f'已重写 3 个内容页 → {DECK.name}（{len(SECTIONS)} 字符）')


if __name__ == '__main__':
    main()
