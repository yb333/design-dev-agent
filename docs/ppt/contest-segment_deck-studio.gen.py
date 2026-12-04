#!/usr/bin/env python3
"""contest-segment deck 内容页生成器：重写 deck 内四个内容 section（CS:SECTIONS 标记块）。

用法：python3 docs/ppt/contest-segment_deck-studio.gen.py
版式：云山模板；每页一张主图作焦点（viewBox 与像素 1:1），辅助信息是图上的标注。
改文字、坐标、数字一律走本文件；封面与结束页在标记块外，直接改 deck。
每行文字独立 <text>，deck 内按 E 可逐行改。页面文案与数字口径见同目录 .plan.md。
"""
from pathlib import Path

DECK = Path(__file__).with_name('contest-segment_deck-studio.html')
BEGIN = '<!-- CS:SECTIONS:BEGIN -->'
END = '<!-- CS:SECTIONS:END -->'
TOTAL = 6                  # deck 总页数（封面 + 4 内容页 + 结束页），页码用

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
    # 外框用四条线画：导出检查的遮挡启发式会把占页 60% 以上的矩形（哪怕无填充）标成整页级形状
    for x1, y1, x2, y2 in ((1, 1, 1739, 1), (1739, 1, 1739, 759), (1739, 759, 1, 759), (1, 759, 1, 1)):
        o.append(L(x1, y1, x2, y2, '#cfd8e3', 1.2))
    o.append(R(0, 0, 670, 48, NAVY, rx=0))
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
    chip(930, 1160, 'DQ 规则 SQL')
    o.append(P('M704 114 V70 H916 V114 H920', T4, 1.6, f'{pid}-an'))      # 分叉：质检与编码并行
    o.append(T(810, 62, '并行', 12.5, T3, anchor='middle'))
    chip(1200, 1340, 'UT 报告')
    o.append(P('M820 140 V158 H1188 V118', T4, 1.6))                       # 汇合
    o.append(L(1160, 114, 1192, 114, T4, 1.6, f'{pid}-an'))
    o.append(L(1340, 114, 1346, 114, T4, 1.6))
    gate(1370, '闸口②', '交付确认')
    chip(1400, 1510, '制品包')
    o.append(L(1396, 114, 1400, 114, T4, 1.6))
    o.append(L(1510, 114, 1700, 114, T4, 1.6, f'{pid}-an'))
    o.append(T(1605, 80, '下游：可测试的数据资产', 12.5, T3, anchor='middle'))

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
    strip(930, 1160, '闭包切片 · DQ 规则校验', '需求对照 · 幻觉列')
    strip(1200, 1340, 'UT 两阶段', '预检 + 执行')
    strip(1400, 1510, '制品装配', '')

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
    role(1050, 135, 'DQ 岗', '只读需求闭包切片', '独立写 DQ 规则 SQL', '不读设计与加工 SQL，不复核别人的产出')
    o.append(T(1470, 424, 'UT 与制品阶段没有模型岗：纯工具执行', 13, T3, anchor='middle'))

    # ── 失败处置：诊断全自动，人只做一次选择 ──
    o.append(T(34, 606, '失败处置', 16, RED, 700))
    o.append(T(34, 630, '回环到根因', 12.5, T3))
    xd = 1300                                             # UT 工具条内：失败从这里出发
    # 诊断框：报告落盘 → 工具定位 → 按根因分流，全自动（展开见「诊断脚本化」页）
    o.append(R(760, 540, 496, 128, '#f6f8fb', NAVY, 1.4, 10))
    o.append(T(776, 568, '诊断 · 全自动', 16, NAVY, 700))
    o.append(T(776, 596, '① 报告落盘：结构化，带样例', 13.5, T2, 700))
    o.append(T(776, 622, '② 工具定位：逐表查键唯一性，指出哪张表贡献了重复', 13.5, T2, 700))
    o.append(T(776, 648, '③ 按根因分流：SQL 类回原岗 ｜ 数据类进人 ｜ 告警到闸口②', 13.5, T2, 700))
    # UT → 诊断框
    o.append(P(f'M{xd} 284 V604 H1264', RED, 3.2, f'{pid}-ar'))
    o.append(T(xd + 24, 335, 'UT 报告落盘，带样例', 13, T2, 700))
    # 诊断框 → 原岗自修（SQL 报错类，不进人）
    o.append(L(990, 540, 990, 524, RED, 1.6, dash='6 4'))
    o.append(L(870, 524, 1110, 524, RED, 1.6, dash='6 4'))
    o.append(L(870, 524, 870, 504, RED, 1.6, f'{pid}-ar', '6 4'))
    o.append(L(1110, 524, 1110, 504, RED, 1.6, f'{pid}-ar', '6 4'))
    o.append(T(990, 512, 'SQL 报错类 → 自修复', 13, RED, 700, anchor='middle'))
    # 禁走：告警不回 DQ 岗
    o.append(L(xd, 452, 1199, 452, T3, 1.4, f'{pid}-ag', '5 4'))
    o.append(BAN(1247, 452))
    o.append(T(1242, 426, '告警不自动回修', 12.5, T2, 700, anchor='middle'))
    o.append(T(1242, 443, '攒到闸口② 人判', 12.5, T2, anchor='middle'))
    # 诊断框 → 人（只做选择）→ 带答案回设计岗
    o.append(P('M760 604 H392 V504', RED, 3.2, f'{pid}-ar'))
    o.append(HUMAN(620, 604, 20, 14))
    o.append(T(648, 596, '人 · 只做选择', 13.5, AMBER_DK, 700))
    o.append(T(700, 620, '带根因与选项', 13, RED, 700, anchor='middle'))
    o.append(T(620, 640, '决策单：事实 · 根因 · 选项', 12.5, T3, anchor='middle'))
    o.append(T(496, 592, '带答案回环', 13, RED, 700, anchor='middle'))
    o.append(T(416, 552, '恢复原会话重验', 13.5, RED, 700))
    o.append(T(416, 572, '改了设计回闸口①', 13.5, RED, 700))
    # 禁走：数据类不回编码岗
    o.append(L(720, 604, 720, 504, T3, 1.4, f'{pid}-ag', '5 4'))
    o.append(BAN(720, 554))
    o.append(T(704, 668, '数据问题禁回编码岗', 14, RED, 700, anchor='end'))
    o.append(T(704, 690, '否则模型会把「做对」换成「过检」', 12.5, T2, anchor='end'))
    o.append(T(704, 710, '去重消症状 · 置空打补丁 · 改字段类型', 12.5, T2, anchor='end'))
    # 图例
    lx, ly = 1332, 636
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
# 第 2 页 · 诊断脚本化、按根因分流
# 焦点：一条失败往下过三层筛（脚本检查 → 脚本定位 → 按根因分流），右侧用同一个例子走到底
# ══════════════════════════════════════════════════════════════════
def page_diag():
    pid = 'pd'
    o = [svg_open(pid, 800)]
    B0, BW = 1030, 710                                    # 右侧：同一条失败在每一层的走向
    TX = B0 + 694                                         # 右对齐锚点

    def trace(y, h, border=TOOL_BD):
        o.append(R(B0, y, BW, h, '#fff', border, 1.2, 8))

    def badge(cy, n):
        o.append(f'<circle cx="36" cy="{cy}" r="18" fill="{NAVY}"/>')
        o.append(T(36, cy + 7, str(n), 18, '#fff', 700, anchor='middle'))

    # 进入
    o.append(R(0, 0, 430, 44, NAVY, rx=8))
    o.append(T(20, 29, 'UT 失败：目标表主键重复', 17, '#fff', 700))
    trace(0, 44, LINE)
    o.append(T(B0 + 16, 28, '规则 R0003 · 检查项「主键唯一」· 重复键 5 个', 14, T1, 700))
    o.append(L(215, 48, 215, 64, T4, 1.8, f'{pid}-an'))
    o.append(L(B0 + 355, 48, B0 + 355, 64, T4, 1.8, f'{pid}-an'))

    # ① 脚本检查
    o.append(R(0, 70, 980, 100, '#f6f8fb', rx=10))
    badge(104, 1)
    o.append(T(70, 100, '脚本检查', 20, NAVY, 700))
    o.append(T(960, 100, '产出：结构化事实', 13.5, BLUE, 700, anchor='end'))
    o.append(T(70, 130, '校验器与 UT 把报错变成事实：哪条规则、哪一类失败、带样例', 14.5, T2))
    o.append(T(70, 152, '报错分类、类型诊断、关联怀疑，都由脚本先做一遍', 13, T3))
    trace(70, 100)
    o.append(T(B0 + 16, 100, '规则 R0003 ｜ 主键重复 ｜ 重复键 5 个', 14.5, NAVY, 700))
    o.append(T(B0 + 16, 128, '样例：C0042 ×3　C0044 ×2　C0077 ×2 …', 14, T1))
    o.append(T(B0 + 16, 152, '空值 0 行 ｜ 行数 1,004（来源 1,000）', 13, T3))
    o.append(L(215, 172, 215, 198, T4, 1.8, f'{pid}-an'))
    o.append(L(B0 + 355, 172, B0 + 355, 198, T4, 1.8, f'{pid}-an'))

    # ② 脚本定位（核心）
    o.append(R(0, 202, 980, 228, TOOL_BG, TOOL_BD, 1.4, 10))
    badge(238, 2)
    o.append(T(70, 234, '脚本定位', 20, NAVY, 700))
    o.append(T(196, 234, '拿设计岗的声明当假设，逐条在真实库上验', 14.5, T2))
    o.append(T(960, 234, '产出：根因结论 + 证据', 13.5, BLUE, 700, anchor='end'))
    for (x, y), name, desc in [((70, 272), '逐表查键唯一性', '按声明条件精确计数，哪张表贡献了重复'),
                               ((70, 316), '重复组差异列', '重复的行差在哪个字段'),
                               ((70, 360), '过滤条件是否承重', '过滤条件本来能不能挡掉重复'),
                               ((520, 272), '驱动表自检', '主表自身的粒度对不对'),
                               ((520, 316), '关联不上率', '每条关联的未命中比例与样例键'),
                               ((520, 360), '整体试算', '膨胀、丢行、空关联率')]:
        o.append(T(x, y, name, 15, NAVY, 700))
        o.append(T(x, y + 21, desc, 13, T2))
    o.append(T(70, 406, '全部遵守声明条件执行；结论与证据落盘，可回溯', 13, T3))
    trace(202, 228)
    o.append(T(B0 + 16, 232, '假设 1 · 订单表 o 的订单号唯一', 14.5, NAVY, 700))
    o.append(T(TX, 232, '成立', 14.5, BLUE, 700, anchor='end'))
    o.append(T(B0 + 16, 266, '假设 2 · 客户表 c 的客户号唯一', 14.5, NAVY, 700))
    o.append(T(TX, 266, '不成立：3 个重复键', 14.5, RED, 700, anchor='end'))
    o.append(T(B0 + 16, 300, '差异列：地区码——同一客户号对应多个地区', 14, T1))
    o.append(T(B0 + 16, 328, '过滤条件 del_flag：不承重，加上它仍然重复', 14, T1))
    o.append(T(B0 + 16, 356, '整体试算：膨胀 0.4%，丢行 0，空关联 0', 14, T1))
    o.append(L(B0 + 16, 374, TX, 374, LINE, 1))
    o.append(T(B0 + 16, 406, '根因：客户表 c 的客户号不唯一（源表粒度）', 16, RED, 700))
    o.append(L(215, 432, 215, 458, T4, 1.8, f'{pid}-an'))
    o.append(L(B0 + 355, 432, B0 + 355, 458, T4, 1.8, f'{pid}-an'))

    # ③ 按根因分流
    o.append(R(0, 462, 980, 138, '#f6f8fb', rx=10))
    badge(498, 3)
    o.append(T(70, 490, '按根因分流', 20, NAVY, 700))
    o.append(T(230, 490, '查表路由，不靠人判断，也不替人猜收敛', 14.5, T2))
    for y, name, to, tag in [(526, 'SQL 报错类', '回原岗自修，最多 3 轮', '不进人'),
                             (556, '数据与语义类', '带着根因与选项进人', ''),
                             (586, 'DQ 告警 ｜ 环境问题', '闸口② 人判 ｜ 停报', '')]:
        o.append(T(70, y, name, 15, NAVY, 700))
        o.append(L(270, y - 5, 306, y - 5, T4, 1.6, f'{pid}-ag'))
        o.append(T(318, y, to, 14, T2))
        if tag:
            o.append(T(960, y, tag, 14.5, BLUE, 700, anchor='end'))
    trace(462, 138)
    o.append(T(B0 + 16, 496, '数据类 → 进人', 15.5, NAVY, 700))
    o.append(T(B0 + 16, 528, '技术类（语法、类型、列不存在）在这一层就回原岗修掉：', 13.5, T3))
    o.append(T(B0 + 16, 550, '报错分类 → 定位到规则与列 → 恢复原会话改 → 重验', 13.5, T3))
    o.append(T(B0 + 16, 582, 'SQL 报错类与 DQ 的 SQL 错误都走这条，最多 3 轮，不进人', 13.5, BLUE, 700))
    o.append(L(215, 602, 215, 628, RED, 3.2, f'{pid}-ar'))
    o.append(T(232, 622, '只有这一类往下走', 13, RED, 700))
    o.append(L(B0 + 355, 602, B0 + 355, 628, T4, 1.8, f'{pid}-an'))

    # ④ 人裁决：只做选择
    o.append(HUMAN(36, 668, 18, 14))
    o.append(T(70, 662, '人裁决', 20, AMBER_DK, 700))
    o.append(T(170, 662, '只做选择：拿到的是一页决策单，不是一个报错', 14.5, T2))
    o.append(T(70, 700, '决策单 = 实测事实 + 根因方向 + 影响 + 选项；不查、不改、不分析', 15, T1, 700))
    o.append(T(70, 730, '答案带回原岗位会话（只带裁决，不带分析）→ 重验；改了设计必回闸口①', 14, T2))
    o.append(T(70, 758, '3 轮修不好也在这里停：带着定位证据交人，不空转', 13, T3))
    o.append(R(B0, 632, BW, 128, '#fff', AMBER, 1.8, 8))
    o.append(T(B0 + 16, 660, '决策单（三选一）', 15, AMBER_DK, 700))
    o.append(T(B0 + 16, 690, '① 修源端：客户表按客户号收敛', 14, T1))
    o.append(T(B0 + 16, 714, '② 补采纳已声明条件　③ 知情接受并留痕', 14, T1))
    o.append(T(B0 + 16, 746, '人选 ① → 带回设计岗：客户表先按客户号收敛，再关联', 14.5, NAVY, 700))
    o.append(T(0, 792, '边界：语义类只能定位到「两边不一致」，定不了谁对——这正是交给人选的那一类', 12.5, T3))
    o.append('</svg>')
    return section(3, '1.2 诊断脚本化', '1.2 · 设计开发段 / 诊断脚本化 · 按根因分流',
                   '诊断脚本化、按根因分流：<span class="key">根因自动定位，人只做决策</span>',
                   '声明即假设：设计岗写下的每条安全结论都是可检验的假设，失败时逐条检验——哪条不成立，根因就在哪',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 3 页 · 外化、判定、实证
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
    o.append(T(1470, 108, '差分比对', 16.5, NAVY, 700))
    o.append(R(1470, 126, 176, 58, NAVY, rx=8))
    o.append(T(1558, 151, '主链路', 15, '#fff', 700, anchor='middle'))
    o.append(T(1558, 172, '设计 → 编码', 12.5, '#dce7f8', anchor='middle'))
    o.append(R(1470, 224, 176, 58, '#fff', BLUE, 1.4, 8))
    o.append(T(1558, 259, 'DQ 岗 · 独立重算', 15, BLUE, 700, anchor='middle'))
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
    o.append(T(1176, 546, 'DQ 岗是探测器不是裁判：非零行是告警，不是结论', 13, T2))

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
    return section(4, '1.3 外化判定实证', '1.3 · 设计开发段 / 外化·判定·实证',
                   '外化、判定、实证：<span class="key">让模型的产出可验证</span>',
                   '模型的语义产出本来不可判定——分三步变成可判定、可实验的形态',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 4 页 · 上下文工程、计划驱动并行、脚本化
# 焦点：一张时间轴（改造前 / 现行），三个省时点标在它起作用的位置
# ══════════════════════════════════════════════════════════════════
def page3():
    pid = 'p3'
    o = [svg_open(pid, 790)]
    X0, S = 640, 12.0                                   # 横轴：1 分钟 = 12px

    def tm(m):
        return X0 + S * m

    MUTED, MUTED_DQ, MUTED_UT = '#8a9ab0', '#b4c9ea', '#e3e8ee'

    def bar(x0, x1, y, h, name, fill, stroke='none', color='#fff', size=16):
        o.append(R(x0, y, x1 - x0, h, fill, stroke, 1.2, 6))
        o.append(T((x0 + x1) / 2, y + h / 2 + size * 0.36, name, size, color, 700, anchor='middle'))

    def gate(cx, cy, name, ly):
        o.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="13" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="2"/>')
        o.append(T(cx, ly, name, 13, AMBER_DK, 700, anchor='middle'))

    def pbox(x0, x1, y, name, sub=None, tool=False):
        """执行计划里的一个步骤框。"""
        fill, stroke = (TOOL_BG, TOOL_BD) if tool else ('#fff', NAVY)
        o.append(R(x0, y, x1 - x0, 44, fill, stroke, 1.4, 8))
        if sub:
            o.append(T((x0 + x1) / 2, y + 19, name, 14.5, NAVY, 700, anchor='middle'))
            o.append(T((x0 + x1) / 2, y + 37, sub, 12.5, T2, anchor='middle'))
        else:
            o.append(T((x0 + x1) / 2, y + 28, name, 14.5, NAVY, 700, anchor='middle'))

    # 图例
    o.append(R(96, 14, 22, 14, NAVY, rx=3))
    o.append(T(126, 26, '模型岗', 13, T2))
    o.append(R(192, 14, 22, 14, TOOL_BG, TOOL_BD, 1, 3))
    o.append(T(222, 26, '脚本', 13, T2))
    o.append(f'<circle cx="288" cy="21" r="9" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="1.6"/>')
    o.append(T(304, 26, '人闸口', 13, T2))

    # ── 执行计划：按执行序的串并行图（串行=箭头，并行=分叉 / 汇合）──
    o.append(T(96, 74, '执行计划', 19, NAVY, 700))
    o.append(T(198, 74, '工具从设计派生，按计划发起', 13.5, T3))
    pbox(96, 216, 112, '① 设计岗')
    o.append(L(216, 134, 240, 134, T4, 1.8, f'{pid}-an'))
    pbox(246, 426, 112, '② 装配校验 · 关联实测', tool=True)
    o.append(L(426, 134, 450, 134, T4, 1.8, f'{pid}-an'))
    gate(464, 134, '闸口①', 104)
    o.append(L(478, 134, 512, 134, T4, 1.8, f'{pid}-an'))
    o.append(L(520, 90, 520, 178, NAVY, 5))                             # 分叉
    o.append(T(528, 76, '同批并行发起', 12.5, BLUE, 700))
    o.append(L(520, 106, 528, 106, T4, 1.8, f'{pid}-an'))
    pbox(536, 826, 84, '③ 编码岗 · 规则组 1', 'R1 ∥ R2 ∥ R3　组内并行')
    o.append(L(826, 106, 850, 106, T4, 1.8, f'{pid}-an'))
    o.append(T(838, 76, '组间串行', 12.5, T3, 700, anchor='middle'))
    pbox(856, 1046, 84, '规则组 2', 'R4 ∥ R5')
    o.append(L(1046, 106, 1080, 106, T4, 1.8, f'{pid}-an'))
    o.append(L(520, 162, 528, 162, T4, 1.8, f'{pid}-an'))
    pbox(536, 826, 140, 'DQ 岗', '有 DQ 需求才起')
    o.append(L(826, 162, 1080, 162, T4, 1.8))
    o.append(T(840, 182, '无 DQ 需求：计划里明示跳过', 12.5, T3))
    o.append(L(1088, 90, 1088, 178, NAVY, 5))                           # 汇合
    o.append(L(1088, 134, 1114, 134, T4, 1.8, f'{pid}-an'))
    pbox(1120, 1260, 112, '④ UT 两阶段', tool=True)
    o.append(L(1260, 134, 1284, 134, T4, 1.8, f'{pid}-an'))
    gate(1298, 134, '闸口②', 104)
    o.append(L(1312, 134, 1346, 134, T4, 1.8, f'{pid}-an'))
    pbox(1352, 1502, 112, '⑤ 制品装配', tool=True)

    # ── 改造前（参照，灰调）：没有执行计划，DQ 排在设计确认之前 ──
    o.append(T(0, 262, '改造前', 18, T2, 700))
    o.append(T(0, 286, 'DQ 排在设计确认之前', 12.5, T3))
    bar(tm(0), tm(40), 240, 44, '设计岗', MUTED, size=14)
    bar(tm(40), tm(60), 240, 44, 'DQ 岗', MUTED_DQ, color=NAVY, size=14)
    gate(tm(60), 262, '闸口①', 231)
    bar(tm(60), tm(78), 240, 44, '编码岗', MUTED, size=14)
    bar(tm(78), tm(86), 240, 44, 'UT', MUTED_UT, TOOL_BD, T2, 13)
    gate(tm(86), 262, '闸口②', 231)

    # ── 装置一：上下文工程——原始输入经脚本投影压细后喂给设计岗 ──
    o.append(T(96, 322, '上下文工程', 20, NAVY, 700))
    o.append(T(96, 344, '脚本投影，不是模型摘要', 13.5, T3))
    o.append(T(96, 366, '推：常用输入由脚本预先投影；拉：9 个岗位工具按需取料', 13, T2))
    o.append(T(96, 386, '闭包切片 · 预填表单 · 零参数派生 · 输出即用', 12.5, T3))
    o.append(R(96, 398, 204, 80, '#f1f3f6', T4, 1.4, 8, '6 4'))
    o.append(T(198, 433, '需求 + 字段映射', 14, T2, 700, anchor='middle'))
    o.append(T(198, 461, '133KB', 18, NAVY, 700, anchor='middle'))
    o.append(L(300, 398, 372, 435, BLUE, 1.8))
    o.append(L(300, 478, 372, 441, BLUE, 1.8))
    o.append(R(384, 438, 116, 12, BLUE, rx=3))
    o.append(T(442, 425, '紧凑视图 24KB', 13, BLUE, 700, anchor='middle'))
    o.append(T(512, 433, '−82%', 26, BLUE, 700))
    o.append(L(500, 444, 634, 444, T4, 1.6, f'{pid}-an'))
    o.append(T(0, 444, '按计划执行', 18, BLUE, 700))

    # ── 装置二：计划驱动并行——按上面的计划执行，焦点数字 ──
    o.append(R(tm(40), 228, tm(60) - tm(40), 262, BLUE, op=0.10))
    o.append(P(f'M{tm(40) + 4:g} 306 V316 H{tm(60) - 4:g} V306', BLUE, 2.2))
    o.append(T(1240, 356, '少等 20 分钟', 34, BLUE, 700, anchor='middle'))
    o.append(T(1240, 384, '计划驱动并行 · 实测', 13.5, BLUE, 700, anchor='middle'))
    bar(tm(0), tm(40), 396, 82, '设计岗', NAVY)
    gate(tm(40), 437, '闸口①', 390)
    bar(1120, 1290, 396, 38, '组 1：R1 ∥ R2 ∥ R3', NAVY, size=13)
    o.append(L(1290, 415, 1312, 415, T4, 1.6, f'{pid}-an'))
    bar(1316, 1440, 396, 38, '组 2：R4 ∥ R5', NAVY, size=13)
    bar(1120, 1440, 438, 40, 'DQ 岗 · 与编码同批发起', BLUE, size=13)
    bar(1440, 1536, 396, 82, 'UT', TOOL_BG, TOOL_BD, NAVY, 15)
    gate(1536, 437, '闸口②', 390)

    # ── 装置三：脚本化——整条流水线下面铺一层确定性脚本 ──
    o.append(T(0, 540, '脚本化', 18, NAVY, 700))
    o.append(R(96, 512, tm(86) - 96, 44, TOOL_BG, TOOL_BD, 1.2, 6))
    o.append(T(112, 540, '0 次模型调用', 13.5, BLUE, 700))
    for cx, s in ((358, '预处理 · 预检（投影）'), (880, '装配校验 51 条 · 关联实测 · 建表 DDL'),
                  (1262, '切片 · 静态检查 · DQ 校验'), (1468, 'UT 两阶段'), (1600, '制品装配')):
        o.append(T(cx, 540, s, 13, NAVY, 700, anchor='middle'))
    o.append(T(96, 592, '确定性步骤全交给脚本：装配 + 51 条校验 4 毫秒，预处理 0.4 秒', 13.5, T2))
    o.append(T(96, 616, '落盘即缓存：算过的不重算，失败只重跑失败段', 13.5, T2))

    # 同一个架构的另一面
    o.append(L(216, 680, 1740, 680, LINE, 1))
    o.append(T(0, 685, '同一个架构，准确性的另一面', 13.5, T3, 700))
    for x, s in ((96, 'DQ 岗读不到设计口径，才有独立的差分重算'),
                 (700, '产物过闸才算数，交接偏差查得出'),
                 (1240, '同输入必同结果，零静默放行')):
        o.append(R(x, 698, 30, 22, NAVY, rx=4))
        o.append(T(x + 15, 715, '准', 14, '#fff', 700, anchor='middle'))
        o.append(T(x + 42, 715, s, 14.5, NAVY, 700))
    o.append(T(0, 772, '时间轴时长为示意；实测数：闸口①少等 20 分钟（基线 40 分钟）、视图 −82%、校验与预处理耗时', 12.5, T3))
    o.append('</svg>')
    return section(5, '1.4 上下文工程·并行·脚本化', '1.4 · 设计开发段 / 上下文工程 · 并行 · 脚本化',
                   '上下文工程、计划驱动并行、脚本化：<span class="key">输入更小，等待更短，调用更少</span>',
                   '实测结果：设计岗输入视图 −82%，闸口①少等 20 分钟，校验与装配零模型调用（51 条校验 4 毫秒）',
                   '\n'.join(o))


SECTIONS = page1() + '\n' + page_diag() + '\n' + page2() + '\n' + page3()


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
    print(f'已重写 4 个内容页 → {DECK.name}（{len(SECTIONS)} 字符）')


if __name__ == '__main__':
    main()
