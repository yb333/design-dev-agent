#!/usr/bin/env python3
"""contest-segment deck 内容页生成器：重写 deck 内的内容 section（CS:SECTIONS 标记块）。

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
P1_VERSION = 'new'         # 第一页用哪一版：'new' = 新画（编排岗 / 回路 / 主线 / 脚本底座四层）；'old' = 之前的四层图（画法原样保留）
LOOP_VERSION = 'new'       # 回路页用哪一版：'new' = 新画（后向校验）；'old' = 之前的版本（画法原样保留）
P4_VERSION = 'new'         # 性能页用哪一版：'new' = 新画（闭包切片 / 按计划并行 / 脚本代劳）；'old' = 之前的版本（画法原样保留）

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
# 第 1 页 · 旧版四层图（P1_VERSION = 'old' 时启用）——2026-12-04 新画泳道图后原样保留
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
    o.append(T(96, 31, '唯一编排点：跑工具 · 起岗位 · 分流 · 守确认点', 15, '#fff'))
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

    chip(310, 420, '精简输入')
    o.append(L(420, 114, 446, 114, T4, 1.6, f'{pid}-an'))
    chip(454, 628, '设计决策 · TS')
    o.append(L(628, 114, 642, 114, T4, 1.6))
    gate(668, '设计确认', '由人确认')
    o.append(L(694, 114, 706, 114, T4, 1.6))
    chip(714, 884, '加工 SQL')
    chip(930, 1160, 'DQ 规则 SQL')
    o.append(P('M704 114 V70 H916 V114 H920', T4, 1.6, f'{pid}-an'))      # 分叉：DQ 与编码并行
    o.append(T(810, 62, '并行', 12.5, T3, anchor='middle'))
    chip(1200, 1340, 'UT 报告')
    o.append(P('M820 140 V158 H1188 V118', T4, 1.6))                       # 汇合
    o.append(L(1160, 114, 1192, 114, T4, 1.6, f'{pid}-an'))
    o.append(L(1340, 114, 1346, 114, T4, 1.6))
    gate(1370, '交付确认', '由人确认')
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

    strip(150, 634, '预处理 · 预检 · 设计检查（51 条）· 关联实测', '结构闭合 · 引用存在 · 关联安全 ｜ 只管形式，不管方案')
    strip(714, 884, '切片 · SQL 检查', '字段覆盖 · 表达式对账')
    strip(930, 1160, '切片 · DQ 检查', '需求对照 · 幻觉列')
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

    role(392, 242, '设计岗', '读精简输入', '写设计决策', '每个关联写一句结论：关联键是否唯一')
    role(799, 95, '编码岗 × N', '读单规则切片', '写加工 SQL', '每条规则起一个 · 表达式直搬')
    role(1050, 135, 'DQ 岗', '只读需求相关切片', '独立写 DQ 规则 SQL', '不读设计与加工 SQL，不复核别人的产出')
    o.append(T(1470, 424, 'UT 与制品阶段没有模型岗：纯工具执行', 13, T3, anchor='middle'))

    # ── 失败处置：诊断全自动，人只做一次选择 ──
    o.append(T(34, 606, '回路', 16, RED, 700))
    o.append(T(34, 630, '中断之后怎么办', 12.5, T3))
    xd = 1300                                             # UT 工具条内：失败从这里出发
    # 诊断框：报告落盘 → 工具定位 → 按根因分流，全自动（展开见「诊断脚本化」页）
    o.append(R(760, 540, 496, 128, '#f6f8fb', NAVY, 1.4, 10))
    o.append(T(776, 568, '诊断 · 全自动', 16, NAVY, 700))
    o.append(T(776, 596, '① 报告落盘：结构化，带样例', 13.5, T2, 700))
    o.append(T(776, 622, '② 工具定位：逐表查键唯一性，指出哪张表贡献了重复', 13.5, T2, 700))
    o.append(T(776, 648, '③ 按根因分流：SQL 类回原岗 ｜ 数据类进人 ｜ 告警到交付确认', 13.5, T2, 700))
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
    o.append(T(1242, 443, '交付确认时由人判', 12.5, T2, anchor='middle'))
    # 诊断框 → 人（只做选择）→ 带答案回设计岗
    o.append(P('M760 604 H392 V504', RED, 3.2, f'{pid}-ar'))
    o.append(HUMAN(620, 604, 20, 14))
    o.append(T(648, 596, '人 · 只做选择', 13.5, AMBER_DK, 700))
    o.append(T(700, 620, '带根因与选项', 13, RED, 700, anchor='middle'))
    o.append(T(620, 640, '决策单：事实 · 根因 · 选项', 12.5, T3, anchor='middle'))
    o.append(T(496, 592, '答案带回原会话', 13, RED, 700, anchor='middle'))
    o.append(T(416, 552, '恢复原会话重验', 13.5, RED, 700))
    o.append(T(416, 572, '改了设计重过设计确认', 13.5, RED, 700))
    # 禁走：数据类不回编码岗
    o.append(L(720, 604, 720, 504, T3, 1.4, f'{pid}-ag', '5 4'))
    o.append(BAN(720, 554))
    o.append(T(704, 668, '数据问题禁回编码岗', 14, RED, 700, anchor='end'))
    o.append(T(704, 690, '否则模型会把「做对」换成「过检」', 12.5, T2, anchor='end'))
    o.append(T(704, 710, '去重消症状 · 置空打补丁 · 改字段类型', 12.5, T2, anchor='end'))
    # 图例
    lx, ly = 1332, 636
    o.append(L(lx, ly, lx + 46, ly, RED, 3))
    o.append(T(lx + 58, ly + 5, '必须经人裁决的回路（数据类）', 13, T2))
    o.append(L(lx, ly + 30, lx + 46, ly + 30, RED, 1.6, dash='6 4'))
    o.append(T(lx + 58, ly + 35, '原岗可自修的回路（SQL 报错类）', 13, T2))
    o.append(BAN(lx + 23, ly + 60, 8))
    o.append(T(lx + 58, ly + 65, '禁止的捷径', 13, T2))
    o.append('</svg>')

    capabilities = (
        '<div style="display:flex;gap:30px;margin-top:8px;font-size:14.5px;line-height:1.5;white-space:nowrap">'
        '<span style="color:var(--ys-navy);font-weight:700">回路的成果</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">自诊断</b>　报错带层级导航，关联实测指出哪张表贡献了重复</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">自修复</b>　SQL 报错类恢复原会话修，最多 3 轮；修不好带证据交人</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">修根因</b>　数据类禁回编码岗，由人定根因后答案带回原会话</span>'
        '<span style="color:var(--text-sub)"><b style="color:var(--ys-navy)">改不了检查标准</b>　写权限只到自己的产物；改了设计必回设计确认</span>'
        '</div>')
    svg = '\n'.join(o)
    return section(2, '1.1 架构与规程', '1.1 · 设计开发段 / 架构与规程',
                   '多 agent 协作架构：<span class="key">模型生成、脚本校验、人做裁决，出错走回路</span>',
                   '生成、校验、裁决三权分立；任何中断走同一条回路——工具定位根因，能自修的回原岗，该人裁决的，定完答案带回原会话',
                   svg + capabilities)


# ══════════════════════════════════════════════════════════════════
# 第 1 页 · 多 agent 协作架构：标题=通过三件事分开解决了大模型无法自证正确；下面是架构图
# 四层：编排岗（调度）→ 回路（出错之后怎么走）→ 交付主线（模型岗写、人确认）→ 脚本底座
# （检查、实测、定位、装配都是脚本，托着上面每一步）。主线上下折返：产物下去给脚本查，查完再上去，
# 没有一步是模型自己查自己。展开点只标与架构直接相关的两个（产出可验证、出错走回路），同样式、不带编号；
# 性能是整体性的，不在总图上标。最右深蓝块是效果。图高 790，铺满版心。
# ══════════════════════════════════════════════════════════════════
def page1_new():
    pid = 'pn'
    o = [svg_open(pid, 790)]

    def pill(x, y, s):
        """展开点标签：同样式，标在各自的位置上。"""
        o.append(R(x, y, 160, 40, BLUE, rx=20))
        o.append(T(x + 80, y + 27, s, 17, '#fff', 700, anchor='middle'))

    def gate(cx, name):
        o.append(HUMAN(cx, 402, 24, 16))
        o.append(T(cx, 356, name, 16, AMBER_DK, 700, anchor='middle'))

    def sbox(x0, w, name, sub):
        o.append(R(x0, 576, w, 76, '#fff', TOOL_BD, 1.2, 8))
        o.append(T(x0 + w / 2, 610, name, 17, NAVY, 700, anchor='middle'))
        o.append(T(x0 + w / 2, 634, sub, 14, T3, anchor='middle'))

    # ── 顶层：编排岗 ──
    o.append(R(0, 20, 1340, 72, '#f6f8fb', NAVY, 1.4, 10))
    o.append(R(0, 20, 130, 72, NAVY, rx=10))
    o.append(R(65, 20, 65, 72, NAVY, rx=0))
    o.append(T(62, 65, '编排岗', 19, '#fff', 700, anchor='middle'))
    o.append(T(154, 65, '按剧本调度：起岗位 · 跑脚本 · 守确认点 · 出错了按根因分流', 16, T1))
    o.append(T(1320, 65, '自己不写产物', 14.5, T3, anchor='end'))

    # ── 回路：出错之后怎么走 ──
    o.append(R(0, 124, 1340, 124, '#f6f7f9', rx=10))
    pill(24, 166, '出错走回路')
    o.append(T(212, 196, '任何一步出错 → 脚本自动定位根因 → 技术问题回原岗自动修 ｜ 业务问题带根因交人 → 定完接着跑', 18, T1))
    o.append(L(1230, 288, 1230, 252, T3, 1.6, f'{pid}-ag', '6 4'))
    o.append(T(1222, 274, '出错', 13.5, T3, anchor='end'))
    o.append(L(1284, 250, 1284, 286, T3, 1.8, f'{pid}-ag'))
    o.append(T(1292, 274, '接着跑', 13.5, T3))

    # ── 交付主线：模型岗写，人确认 ──
    o.append(R(0, 294, 1340, 218, SPINE_BG, rx=10))
    o.append(T(16, 342, '交付主线', 18, NAVY, 700))
    for y, line, c, size in ((370, '模型岗只写自己的产物，', T2, 14), (390, '改不了检查标准', T2, 14),
                             (412, '人只做裁决', T2, 14), (438, '面对检查，模型会改到「能过」', T3, 13)):
        o.append(T(16, y, line, size, c))
    pill(375, 306, '产出可验证')
    o.append(R(200, 364, 140, 76, '#fff', '#b9c5d6', 1.2, 8))
    o.append(T(270, 409, '需求 · 映射', 17, NAVY, 700, anchor='middle'))
    o.append(R(375, 364, 160, 76, NAVY, rx=8))
    o.append(T(455, 397, '设计岗', 17, '#fff', 700, anchor='middle'))
    o.append(T(455, 421, '写设计', 14, '#dce7f8', anchor='middle'))
    gate(615, '设计确认')
    o.append(R(680, 364, 210, 76, NAVY, rx=8))
    o.append(T(785, 397, '编码岗 ∥ DQ 岗', 17, '#fff', 700, anchor='middle'))
    o.append(T(785, 421, '写加工 SQL ｜ 写 DQ 规则', 14, '#dce7f8', anchor='middle'))
    gate(965, '交付确认')
    o.append(R(1035, 364, 150, 76, '#fff', '#b9c5d6', 1.2, 8))
    o.append(T(1110, 409, '制品包', 17, NAVY, 700, anchor='middle'))
    o.append(L(641, 402, 676, 402, T4, 1.8, f'{pid}-ag'))                    # 设计确认 → 编码岗、DQ 岗
    o.append(L(1185, 402, 1374, 402, T4, 1.8, f'{pid}-ag'))                  # 制品包 → 效果

    # ── 主线上下折返：产物下去给脚本查，查完再上去 ──
    o.append(L(270, 440, 270, 572, T4, 1.8, f'{pid}-ag'))                    # 需求 → 精简输入
    o.append(L(410, 576, 410, 444, T4, 1.8, f'{pid}-ag'))                    # 精简输入 → 设计岗
    o.append(L(470, 440, 470, 572, T4, 1.8, f'{pid}-ag'))                    # 设计 → 设计检查
    o.append(T(478, 536, '设计', 13.5, T2))
    o.append(P('M600 614 H615 V430', T4, 1.8, f'{pid}-ag'))                  # 检查结果 → 设计确认
    o.append(T(625, 536, '检查结果', 13.5, T2))
    o.append(L(740, 440, 740, 572, T4, 1.8, f'{pid}-ag'))                    # 加工 SQL、DQ 规则 → 检查
    o.append(T(748, 536, '加工 SQL · DQ 规则', 13.5, T2))
    o.append(P('M890 614 H965 V430', T4, 1.8, f'{pid}-ag'))                  # UT 报告 → 交付确认
    o.append(T(975, 536, 'UT 报告', 13.5, T2))
    o.append(P('M989 402 H1012 V470 H1115 V572', T4, 1.8, f'{pid}-ag'))      # 交付确认 → 制品装配
    o.append(L(1160, 576, 1160, 444, T4, 1.8, f'{pid}-ag'))                  # 制品装配 → 制品包

    # ── 脚本底座 ──
    o.append(R(0, 550, 1340, 166, TOOL_BG, rx=10))
    o.append(T(16, 598, '脚本', 18, NAVY, 700))
    for y, line, c, size in ((626, '检查、实测、定位、装配', T2, 14), (646, '全是脚本，不是模型', T2, 14),
                             (672, '模型的输出是采样出来的，', T3, 13), (692, '当不了尺子', T3, 13)):
        o.append(T(16, y, line, size, c))
    sbox(200, 170, '精简输入', '脚本预处理')
    sbox(400, 200, '设计检查 · 实测', '按规则查 · 到库里数')
    sbox(685, 205, 'SQL·DQ 检查 · UT', '按规则查 · 真实跑一遍')
    sbox(1035, 165, '制品装配', '脚本出包')
    o.append(T(0, 754, '岗位之间只传产物，不传上下文', 15.5, BLUE, 700))
    o.append(T(282, 754, '模型查不了自己，检查者不能读到生成者的思路', 13.5, T3))

    # ── 效果 ──
    o.append(R(1380, 20, 360, 696, NAVY, rx=12))
    o.append(T(1560, 150, '效果', 18, '#9fc0f0', 700, anchor='middle'))
    o.append(T(1560, 210, '准确率', 28, '#fff', 700, anchor='middle'))
    o.append(T(1560, 340, '80.5%', 68, '#8fa6cc', 700, anchor='middle'))
    o.append(T(1560, 420, '↓', 36, '#9fc0f0', 700, anchor='middle'))
    o.append(T(1560, 585, '93.4%', 96, '#fff', 700, anchor='middle'))
    o.append(T(1560, 650, '+12.9 个百分点', 21, '#dce7f8', anchor='middle'))
    o.append('</svg>')
    return section(2, '1.1 架构', '1.1 · 设计开发段 / 架构',
                   '通过“模型生成、脚本检查、人裁决”三件事分开，<span class="key">解决了大模型无法自证正确的问题</span>',
                   '大模型写得出“像对的”，证明不了“是对的”——判断对错的标准不在模型里，'
                   '只能放在它外面，而且要放在它够不着的地方',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 3 页（新画）· 出错走回路（后向校验）：标题=出错后往回验声明：找到根因和下一步动作
# 技术点：设计里的每条判断都是一条声明。前向校验（上一页）在交接时逐条查声明；
# 后向校验（这一页）在出错时往回找被破坏的那条——被破坏的声明既指出根因，也指出该谁修。
# 上：回路一条；中：链路从左到右是产物来的方向，红色箭头从右往左是校验走的方向；
#     四个节点各写出自己的声明，三个检验 = 一致性（求差 / 对账）与前置条件（数键），每个检验下挂着不成立时的动作；
#     右下红块解剖一个例子（数字示意）；下：怎么办的两条出路。图高 790，铺满版心。旧版留在 page_loop（LOOP_VERSION = 'old'）。
# ══════════════════════════════════════════════════════════════════
def page_loop_new():
    pid = 'pl'
    o = [svg_open(pid, 790)]

    # ── 上：回路 ──
    o.append(R(0, 20, 1740, 150, SPINE_BG, rx=10))
    o.append(T(16, 48, '出错走回路', 18, NAVY, 700))
    o.append(T(150, 48, '每一圈都带进新东西：脚本给出的事实、定位到的环、人的决定', 14, T3))

    def lnode(x0, name, sub, fill='#fff', stroke=LINE, c1=NAVY, c2=T3):
        o.append(R(x0, 64, 306, 58, fill, stroke, 1.2, 8))
        o.append(T(x0 + 153, 88, name, 17, c1, 700, anchor='middle'))
        o.append(T(x0 + 153, 110, sub, 13.5, c2, anchor='middle'))

    lnode(16, '出错', 'UT 报错 · 校验不过 · 岗位上报')
    lnode(366, '往回验声明', '从出错的地方往回，逐条验设计里的声明', TOOL_BG, BLUE, NAVY, T2)
    lnode(716, '定位到环', '不成立的那条声明，就是根因')
    lnode(1066, '按环执行动作', '技术问题回原岗修 ｜ 业务问题交人')
    lnode(1416, '重验 · 接着跑', '只重跑失败的那一段', NAVY, NAVY, '#fff', '#dce7f8')
    for x in (322, 672, 1022, 1372):
        o.append(L(x, 93, x + 40, 93, T4, 1.8, f'{pid}-an'))
    o.append(P('M1569 122 V134 H169 V128', NAVY, 1.6, f'{pid}-an'))
    o.append(T(869, 158, '重验不过再进一圈，最多 3 轮；修不好带着证据停，不空转', 13.5, T3, 700, anchor='middle'))

    # ── 中：后向校验——往回找被破坏的声明 ──
    o.append(T(0, 198, '后向校验：往回找被破坏的声明', 18, NAVY, 700))
    o.append(T(350, 198, '上一页前向校验，交接时逐条查声明；这一页后向校验，出错后往回找被破坏的声明', 14, T3))
    o.append(L(1700, 232, 76, 232, RED, 2.4))
    o.append(L(100, 218, 76, 232, RED, 2.4))
    o.append(L(100, 246, 76, 232, RED, 2.4))
    o.append(T(1700, 220, '出错：UT 的后置条件被破坏（主键重复），往回找', 15, RED, 700, anchor='end'))
    o.append(T(116, 220, '哪条声明不成立，根因就在哪、责任就在哪', 14, T3))

    def cnode(x0, name, sub):
        o.append(R(x0, 262, 330, 76, '#fff', NAVY, 1.4, 8))
        o.append(T(x0 + 165, 294, name, 18, NAVY, 700, anchor='middle'))
        o.append(T(x0 + 165, 320, sub, 14, T2, anchor='middle'))

    cnode(0, '需求声明', '声明：客户号关联；删除的记录不算')
    cnode(470, '设计', '声明：两条条件都采纳；假设客户号唯一')
    cnode(940, '加工 SQL', '声明：口径照搬设计')
    cnode(1410, '真实数据', '库里实际的行')

    def lens(cx, kind, how, bad=False):
        col = RED if bad else BLUE
        o.append(L(cx - 70, 300, cx - 28, 300, T4, 1.8))
        o.append(L(cx + 28, 300, cx + 70, 300, T4, 1.8, f'{pid}-an'))
        o.append(f'<circle cx="{cx}" cy="300" r="26" fill="#fff" stroke="{col}" stroke-width="2"/>')
        o.append(T(cx, 305, how, 13.5, col, 700, anchor='middle'))
        o.append(T(cx, 256, kind, 15, col, 700, anchor='middle'))

    lens(400, '一致性：条件', '求差')
    lens(870, '一致性：口径', '对账')
    lens(1340, '前置条件', '数键', bad=True)

    # 每个检验怎么做，成立时说明什么
    for cx, a, b, c in ((400, '设计采纳的条件对需求声明的条件，求差：漏了哪条、多了哪条', '一致 → 问题不在设计', BLUE),
                        (870, 'SQL 的口径对设计写的口径，归一化后逐个对账', '一致 → 问题不在实现', BLUE),
                        (1340, '按声明条件逐表数键，看重复的行差在哪几列', '不成立 → 根因在数据', RED)):
        o.append(T(cx, 370, a, 14.5, T2, anchor='middle'))
        o.append(T(cx, 396, b, 15, c, 700, anchor='middle'))

    # 不成立时的动作
    for cx, x0, title, sub, c in ((400, 210, '不成立 → 设计岗改', '改完重过设计确认', NAVY),
                                  (870, 680, '不成立 → 编码岗改', '对照设计改口径', NAVY),
                                  (1340, 1150, '不成立 → 交人定', '数据问题不交给模型改；带根因、证据、选项交人', AMBER_DK)):
        o.append(R(x0, 410, 380, 66, '#fff', LINE, 1.4, 8))
        o.append(T(cx, 437, title, 17, c, 700, anchor='middle'))
        o.append(T(cx, 462, sub, 14, T3, anchor='middle'))

    # 第四种情况 + 解剖一个例子
    o.append(R(0, 490, 900, 100, '#fff', LINE, 1.4, 8))
    o.append(T(24, 520, '声明都成立、结果仍然不对', 17, NAVY, 700))
    o.append(T(24, 549, '问题在实现的细节，比如漏了分组、漏了过滤条件', 15, T2))
    o.append(T(24, 577, '→ 编码岗对照设计自查', 15, BLUE, 700))
    o.append(R(940, 490, 800, 130, '#fdf3f2', RED, 1.6, 8))
    o.append(T(1716, 512, '数字为示意', 13, T3, anchor='end'))
    o.append(T(964, 520, '例：UT 报主键重复，1,004 行（应为 1,000 行）', 15.5, RED, 700))
    o.append(T(964, 548, '假设：客户号在删除标识为 N 时唯一（设计里的声明）', 15, T1))
    o.append(T(964, 576, '数键：订单表唯一；客户表有 3 个客户号重复，重复的行差在地区码', 15, T1))
    o.append(T(964, 604, '分型：同一个客户有多个版本，不是撞键 → 交人定怎么收敛', 15, NAVY, 700))

    # ── 下：怎么办 ──
    o.append(T(0, 640, '怎么办：两类问题，两条出路', 18, NAVY, 700))
    o.append(T(290, 640, '数据问题不交给模型改：它会去重、置空，改到能过为止', 14, T3))
    o.append(T(0, 676, '技术问题：回原岗自动修', 17, BLUE, 700))
    o.append(T(0, 706, 'SQL 报错、实现与设计不一致——恢复原会话改，最多 3 轮，重验后接着跑，不进人', 15, T2))
    o.append(T(0, 734, '例：SQL 报列不存在 → 定位到规则与列 → 编码岗改 → 重验通过', 14, T3))
    o.append(T(880, 676, '业务问题：带着根因交人', 17, AMBER_DK, 700))
    o.append(T(880, 706, '口径、数据这类要人定的——交根因、证据、可选的处理方式，不替人定口径', 15, T2))
    o.append(T(880, 734, '可选：修源端 ｜ 补采纳已声明的条件 ｜ 知情接受并留痕', 14, T1))
    o.append(T(880, 762, '人选完，答案带回原会话，只重跑失败的那一段', 15, NAVY, 700))
    o.append('</svg>')
    return section(4, '1.3 出错走回路', '1.3 · 设计开发段 / 出错走回路',
                   '出错后往回验声明：<span class="key">找到根因和下一步动作</span>',
                   '出错后系统必须答上三问——错在哪、为什么、怎么办；能闭环的自动闭环，闭不了环的也把根因和处理方式给到位',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 3 页 · 回路（旧版，LOOP_VERSION = 'old' 时启用；深水区：逐环对照定位）
# 三行：回路（任何中断走同一条）→ 深水区（链上三个对照，被证伪的那一环红字）→ 怎么办（两条出路）
# ══════════════════════════════════════════════════════════════════
def page_loop():
    pid = 'pl'
    o = [svg_open(pid, 800)]

    def node(x0, x1, name, sub, fill='#f6f8fb', stroke=LINE, c1=NAVY, c2=T3):
        o.append(R(x0, 40, x1 - x0, 52, fill, stroke, 1.2, 8))
        cx = (x0 + x1) / 2
        o.append(T(cx, 62, name, 15, c1, 700, anchor='middle'))
        o.append(T(cx, 82, sub, 12, c2, anchor='middle'))

    # ── 第一行：回路 ──
    o.append(T(0, 22, '回路', 18, NAVY, 700))
    o.append(T(60, 22, '任何中断都走同一条回路；每一圈都带进新信息：事实、根因，或人的决定', 14, T2))
    node(0, 250, '中断', '校验不过 · 上报 · UT 失败 · 告警')
    o.append(L(250, 66, 282, 66, T4, 1.8, f'{pid}-an'))
    node(288, 550, '出事实', '脚本检查：规则、类别、样例')
    o.append(L(550, 66, 582, 66, T4, 1.8, f'{pid}-an'))
    node(588, 918, '定位与根因', '错在哪 · 为什么：深水区靠逐环对照', TOOL_BG, BLUE)
    o.append(L(918, 66, 950, 66, T4, 1.8, f'{pid}-an'))
    node(956, 1196, '分流', '看问题出在哪一环，决定谁来修')
    o.append(L(1196, 66, 1228, 66, T4, 1.8, f'{pid}-an'))
    node(1234, 1504, '修复 或 人决', '回原岗自修 ｜ 人选后带答案回来')
    o.append(L(1504, 66, 1536, 66, T4, 1.8, f'{pid}-an'))
    node(1542, 1740, '重验 · 续跑', '只重跑失败段', NAVY, NAVY, '#fff', '#dce7f8')
    o.append(P('M1641 96 V112 H125 V98', NAVY, 1.6, f'{pid}-an'))
    o.append(T(883, 128, '重验不过再进一圈，最多 3 轮；修不好带着证据停', 12.5, T3, anchor='middle'))

    # ── 第二行：深水区——定位靠沿链路对照 ──
    o.append(T(0, 186, '深水区：定位靠逐环对照', 20, NAVY, 700))
    o.append(T(300, 186, '相邻两环做对照：前后两环的写法做比对，设计与数据之间做实验', 14, T3))
    o.append(T(0, 300, '浅水区', 14.5, NAVY, 700))
    o.append(T(0, 322, '校验报错自带定位，', 13, T2))
    o.append(T(0, 342, '原岗秒级修完。', 13, T2))
    o.append(T(0, 386, '深水区', 14.5, RED, 700))
    o.append(T(0, 408, '报错只说症状（主键重复），', 13, T2))
    o.append(T(0, 428, '根因散在链上四处，', 13, T2))
    o.append(T(0, 448, '要对照才定位得到。', 13, T2))

    def cnode(x0, x1, name, sub):
        o.append(R(x0, 270, x1 - x0, 56, '#fff', NAVY, 1.4, 8))
        o.append(T((x0 + x1) / 2, 294, name, 15.5, NAVY, 700, anchor='middle'))
        o.append(T((x0 + x1) / 2, 315, sub, 12.5, T2, anchor='middle'))

    def lens(cx, n, kind, bad=False):
        col = RED if bad else BLUE
        o.append(f'<circle cx="{cx}" cy="298" r="17" fill="#fff" stroke="{col}" stroke-width="2"/>')
        o.append(T(cx, 304, n, 15, col, 700, anchor='middle'))
        o.append(T(cx, 260, kind, 13, col, 700, anchor='middle'))

    cnode(260, 500, '需求声明', 'BA 写的关联条件')
    o.append(L(500, 298, 640, 298, T4, 1.8))
    lens(570, '①', '比对')
    cnode(640, 880, '设计', '设计岗的条件与关联结论')
    o.append(L(880, 298, 1020, 298, T4, 1.8))
    lens(950, '②', '比对')
    cnode(1020, 1260, '加工 SQL', '编码岗的口径')
    o.append(L(1260, 298, 1400, 298, T4, 1.8))
    lens(1330, '③', '实验', bad=True)
    cnode(1400, 1740, '真实数据', '源表与目标表')
    o.append(T(570, 368, '设计条件 = 需求声明', 14, NAVY, 700, anchor='middle'))
    o.append(T(570, 392, '一致 → 问题不在设计', 14, BLUE, 700, anchor='middle'))
    o.append(T(950, 368, 'SQL 口径 = 设计口径', 14, NAVY, 700, anchor='middle'))
    o.append(T(950, 392, '一致 → 问题不在实现', 14, BLUE, 700, anchor='middle'))
    o.append(T(570, 420, '比的是条件集合：设计采纳的 vs 需求声明的', 12.5, T3, anchor='middle'))
    o.append(T(950, 420, '比的是口径表达式：SQL 里的 vs 设计写的', 12.5, T3, anchor='middle'))
    o.append(R(1130, 348, 610, 126, '#fdf3f2', RED, 1.6, 8))
    o.append(T(1146, 378, "✗「客户号在 del_flag = 'N' 下唯一」被证伪", 15, RED, 700))
    o.append(T(1146, 404, '证据：3 个重复键 · 差异列 = 地区码 · 当前命中 4 行 · 膨胀 0.4%', 13.5, T1))
    o.append(T(1146, 434, '错在哪：对照 ③，这条声明', 14.5, NAVY, 700))
    o.append(T(1146, 460, '为什么：需求与设计一致，假设却在数据里不成立 → 根因在源数据', 14.5, NAVY, 700))

    # ── 第三行：怎么办——按故障侧分两条出路 ──
    o.append(T(0, 524, '怎么办：按问题出在哪一环，分两条出路', 20, NAVY, 700))
    o.append(T(400, 524, '人选完，系统带着答案接着跑完', 14, T3))
    o.append(T(0, 560, '能闭环的：回原岗自修', 17, BLUE, 700))
    o.append(T(0, 588, '实现与设计不一致、SQL 报错类——恢复原会话修，最多 3 轮，重验后续跑', 14, T2))
    o.append(R(0, 610, 800, 70, '#fff', BLUE, 1.4, 8))
    o.append(T(16, 636, '例：SQL 报列不存在 → 报错分类定位到规则与列', 13.5, T1))
    o.append(T(16, 660, '→ 恢复编码岗会话改 → 重验通过 → 接着跑', 13.5, T1))
    o.append(T(0, 716, '止损：3 轮修不好，带着定位证据停，不空转', 14, T2))
    o.append(T(860, 560, '闭不了环的：带着根因交人', 17, AMBER_DK, 700))
    o.append(T(860, 588, '做不到：根因是业务判断，数据回答不了（客户号该怎么收敛）', 14, T2))
    o.append(T(860, 614, '不该做：出于安全，不授权模型改数据、改检查标准、推生产', 14, T2))
    o.append(T(860, 640, '交的三样：根因 · 证据 · 可选的处理方式（谁来修、改哪一层；不替人定口径）', 14, T1, 700))
    o.append(R(860, 662, 880, 84, '#fff', AMBER, 1.6, 8))
    o.append(T(876, 690, '决策单（三选一）：修源端 ｜ 补采纳已声明条件 ｜ 知情接受并留痕', 14, T1))
    o.append(T(876, 722, '人选「修源端」→ 答案带回设计岗 → 改完重过设计确认 → 只重跑失败的那一段', 14.5, NAVY, 700))
    o.append('</svg>')
    return section(4, '1.3 回路', '1.3 · 设计开发段 / 回路',
                   '出错后自动定位根因：<span class="key">技术问题自动修，业务问题交人定，定完接着跑</span>',
                   '回路的核心：执行出错后必须回答三问——错在哪、为什么、怎么办；能闭环的自动闭环，闭不了环的也把根因和处理方式给到位',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 2 页 · 结构化、规范检查、真实数据验证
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
    head(0, '1', '结构化', '让判断写在外面：设计岗的产出是结构化声明')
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
    for y0, name in ((290, '引用'), (398, '口径'), (506, '关联结论')):
        o.append(T(16, y0 + 42, name, 15, BLUE, 700))
    o.append(T(84, 334, 'c.del_flag', 18, NAVY, 700, mono=True))
    o.append(T(84, 368, '订单表、客户表都有 del_flag：归属必须写明，一律「别名.字段」', 13.5, T3))
    o.append(T(84, 442, "nvl(c.del_flag,'N')='N'", 17, BLUE, 700, mono=True))
    o.append(T(324, 442, '（删除标识为空或为 N 有效）', 12.5, T3))
    o.append(T(84, 476, '半角 = 可执行的表达式，全角 = 解释', 13.5, T2))
    o.append(T(488, 476, '编码岗直搬表达式', 13.5, T2, anchor='end'))
    o.append(T(84, 550, 'c.cust_id 唯一', 17, NAVY, 700))
    o.append(T(84, 584, '关联 o ⋈ c 的结论：关联键是否唯一；每个关联一条', 13.5, T3))
    chevron(530)

    # ── 2 判定 ──
    head(560, '2', '规范检查', '封闭规则 + 真实库：脚本查，不靠模型')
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
    o.append(T(566, 630, '同一把尺子量三行：引用查存在 ｜ 口径做表达式对账 ｜ 关联结论查条目齐全', 13, T3))
    chevron(1110)

    # ── 3 实证 ──
    head(1140, '3', '真实数据验证', '脚本查不了的，拿声明到真实数据上做实验')
    # 声明 · 实测
    o.append(T(1140, 108, '声明 · 实测', 16.5, NAVY, 700))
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
    # 独立重算比对
    o.append(T(1470, 108, '独立重算比对', 16.5, NAVY, 700))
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
    o.append(T(1176, 518, '脚本能查的查完，剩下的语义判断交人（设计确认 · 交付确认）', 15.5, AMBER_DK, 700))
    o.append(T(1176, 546, 'DQ 岗是探测器不是裁判：非零行是告警，不是结论', 13, T2))

    # ── 底部：点睛 + 证据（降为脚注级）──
    o.append(L(0, 640, 1740, 640, LINE, 1))
    o.append(T(0, 682, '点睛', 13.5, BLUE, 700))
    o.append(T(48, 682, '写路径按名投影', 15.5, NAVY, 700))
    o.append(T(0, 718, 'INSERT INTO t (清单) SELECT 清单 FROM (原 SELECT) _src', 17, BLUE, 700, mono=True))
    o.append(T(0, 752, '列清单与投影同源书写、按名对齐，与 SELECT 内层顺序无关：列错位从「检测」变成「不可能」', 14, T2))
    o.append(T(0, 780, '模板示例直喂检查器：模板不能与检查器漂移', 13, T3))
    o.append(T(1150, 682, '51 条设计检查，报错带层级导航；1777 条测试守护', 15.5, NAVY, 700))
    o.append(T(1150, 712, '校验是岗位的工作台工具：写、跑、按报错修，会话内秒级反馈', 14, T2))
    o.append(T(1150, 740, '成本近零：装配 + 51 条校验 4 毫秒', 13.5, T3))
    o.append('</svg>')
    return section(3, '1.2 产出可验证', '1.2 · 设计开发段 / 产出可验证',
                   '产出结构化、脚本规范检查、真实数据验证：<span class="key">让模型的产出可验证</span>',
                   '模型的语义产出本来脚本查不了——分三步变成脚本查得了、可以拿数据验的形态',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 4 页（新画）· 性能：标题=模型只做判断，其余交给脚本：交付更快，模型调用更少
# 三个装置各带一个同样式的小标题：闭包切片（种子 → 沿引用逐层往外带 → 带不出新的为止，带不动的标存疑）/
# 按计划并行（执行计划 + 时间轴，焦点数字「少等 20 分钟」）/ 脚本代劳（0 次模型调用）。
# 图高 790，铺满版心。旧版留在 page3（P4_VERSION = 'old'）。
# ══════════════════════════════════════════════════════════════════
def page3_new():
    pid = 'q4'
    o = [svg_open(pid, 790)]

    def wlab(cx, cy, s, size, color):
        """画在灰格底上的小标签：先垫一块底色，字才看得清。"""
        w = size * sum(1 if ord(ch) > 127 else 0.56 for ch in s) + 12
        o.append(R(cx - w / 2, cy - size - 5, w, size + 11, '#f6f7f9', rx=4))
        o.append(T(cx, cy, s, size, color, 700, anchor='middle'))

    # ── 一、闭包切片：沿引用算，不靠检索、不靠摘要 ──
    o.append(T(0, 24, '闭包切片：沿引用算，不靠检索、不靠摘要', 18, NAVY, 700))
    o.append(T(430, 24, '以 DQ 岗为例：需求里提到的字段当种子，沿引用一层层往外带，带不出新的为止', 14, T3))
    o.append(R(0, 40, 900, 246, '#f6f7f9', rx=10))
    for j in range(6):                                  # 整份字段映射：灰格都没被引用到
        for k in range(24):
            o.append(R(10 + 36 * k, 50 + 36 * j, 28, 28, '#e4e8ee', rx=4))
    o.append(T(14, 280, '整份字段映射：两百多个字段，灰格都没被引用到', 13.5, T3))
    wlab(145, 136, '种子：需求里提到的字段', 13.5, NAVY)
    o.append(R(60, 146, 170, 56, NAVY, rx=8))
    o.append(T(145, 180, '订单金额', 17, '#fff', 700, anchor='middle'))
    for x0, y0, w, name, layer in ((300, 80, 190, '原价 × 数量', '第一层'), (560, 80, 190, '单价、数量', '第二层'),
                                   (300, 194, 130, '折扣', None), (560, 188, 190, '客户折扣率', None)):
        o.append(R(x0, y0, w, 54, '#fff', BLUE, 1.6, 8))
        o.append(T(x0 + w / 2, y0 + 34, name, 17, NAVY, 700, anchor='middle'))
        if layer:
            wlab(x0 + w / 2, 70, layer, 12.5, T3)
    # 引用：从种子往外，一层层带
    o.append(P('M230 174 H260 V108 H292', BLUE, 2, f'{pid}-ab'))
    o.append(P('M260 174 V221 H292', BLUE, 2, f'{pid}-ab'))
    o.append(L(490, 108, 552, 108, BLUE, 2, f'{pid}-ab'))
    o.append(L(430, 221, 552, 221, BLUE, 2, f'{pid}-ab'))
    wlab(283, 160, '引用', 13, BLUE)
    wlab(521, 100, '引用', 13, BLUE)
    wlab(491, 213, '引用', 13, BLUE)
    # 边界：引用解析不出来的，标存疑
    o.append(P('M365 248 V269 H552', AMBER, 1.6, f'{pid}-ag', '6 4'))
    o.append(R(560, 254, 290, 30, '#fff', AMBER, 1.6, 8, '6 4'))
    o.append(T(705, 275, '地区规则调整（人话）→ 标「存疑」', 13.5, AMBER_DK, 700, anchor='middle'))
    # 切出来的是什么
    o.append(L(755, 166, 952, 166, NAVY, 2.2, f'{pid}-an'))
    o.append(R(960, 50, 330, 210, '#fff', NAVY, 1.4, 8))
    o.append(T(980, 82, '切片：只有被引用到的这几行', 16, NAVY, 700))
    for y, line, c in ((116, '订单金额 ← 原价 × 数量', T1), (148, '原价 ← 单价 × 数量', T1),
                       (180, '折扣 ← 客户折扣率', T1), (212, '存疑：地区规则调整（带不动，标出来）', AMBER_DK)):
        o.append(T(980, y, line, 14.5, c))
    o.append(T(980, 246, '其余字段不进上下文', 14, T3))
    o.append(R(1330, 50, 410, 226, '#fff', NAVY, 1.6, 10))
    o.append(T(1535, 82, '设计岗的输入', 17, T2, anchor='middle'))
    o.append(T(1535, 162, '−82%', 64, NAVY, 700, anchor='middle'))
    o.append(T(1535, 204, '精简输入：133KB → 24KB', 17, T2, anchor='middle'))
    o.append(T(1535, 234, '脚本算，不让模型写摘要', 14, T1, 700, anchor='middle'))
    o.append(T(1535, 260, '同一份源，每次切出来一模一样', 13.5, T3, anchor='middle'))
    o.append(T(0, 312, '三种岗位三种切片，都由脚本从同一份产物里切：设计岗读精简输入，编码岗一条规则一个切片，DQ 岗读需求闭包', 14, T3))

    # ── 二、按计划并行：并行是从设计里算出来的 ──
    o.append(T(0, 342, '按计划并行：并行不是临场决定的，是从设计里算出来的', 18, NAVY, 700))
    o.append(T(520, 342, '规则按依赖分组：组内并行、组间串行；有 DQ 需求才起 DQ 岗', 14, T3))

    def pbox(x0, x1, y, name, tool=False):
        fill, stroke = (TOOL_BG, TOOL_BD) if tool else ('#fff', NAVY)
        o.append(R(x0, y, x1 - x0, 46, fill, stroke, 1.4, 8))
        o.append(T((x0 + x1) / 2, y + 30, name, 16, NAVY, 700, anchor='middle'))

    pbox(0, 170, 384, '① 设计岗')
    o.append(L(170, 407, 205, 407, T4, 1.8, f'{pid}-an'))
    pbox(210, 480, 384, '② 设计检查 · 实测', tool=True)
    o.append(L(480, 407, 515, 407, T4, 1.8, f'{pid}-an'))
    o.append(HUMAN(547, 407, 22, 15))
    o.append(T(547, 368, '设计确认', 14, AMBER_DK, 700, anchor='middle'))
    o.append(L(571, 407, 598, 407, T4, 1.8, f'{pid}-an'))
    o.append(L(606, 364, 606, 450, NAVY, 5))                               # 分叉
    o.append(L(606, 381, 622, 381, T4, 1.8, f'{pid}-an'))
    o.append(L(606, 433, 622, 433, T4, 1.8, f'{pid}-an'))
    pbox(626, 946, 358, '③ 编码岗 · 规则组 1：R1 ∥ R2 ∥ R3')
    o.append(L(946, 381, 976, 381, T4, 1.8, f'{pid}-an'))
    pbox(986, 1276, 358, '规则组 2：R4 ∥ R5')
    pbox(626, 1276, 410, 'DQ 岗：有 DQ 需求才起；没有需求，计划里明示跳过')
    o.append(L(1276, 381, 1284, 381, T4, 1.8))
    o.append(L(1276, 433, 1284, 433, T4, 1.8))
    o.append(L(1288, 364, 1288, 450, NAVY, 5))                             # 汇合
    o.append(L(1288, 407, 1318, 407, T4, 1.8, f'{pid}-an'))
    pbox(1324, 1474, 384, '④ UT', tool=True)
    o.append(L(1474, 407, 1505, 407, T4, 1.8, f'{pid}-an'))
    o.append(HUMAN(1537, 407, 22, 15))
    o.append(T(1537, 368, '交付确认', 14, AMBER_DK, 700, anchor='middle'))
    o.append(L(1561, 407, 1585, 407, T4, 1.8, f'{pid}-an'))
    pbox(1590, 1740, 384, '⑤ 制品装配', tool=True)

    # 时间轴：改造前 / 按计划执行
    X0, S = 250, 12.5                                                      # 横轴：1 分钟 = 12.5px
    MUTED, MUTED_DQ, MUTED_UT = '#8a9ab0', '#b4c9ea', '#e3e8ee'

    def tm(m):
        return X0 + S * m

    def bar(x0, x1, y, h, name, fill, stroke='none', color='#fff', size=16):
        o.append(R(x0, y, x1 - x0, h, fill, stroke, 1.2, 6))
        o.append(T((x0 + x1) / 2, y + h / 2 + size * 0.36, name, size, color, 700, anchor='middle'))

    def gate(cx, cy, name, ly):
        o.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="18" fill="{AMBER_BG}" stroke="{AMBER}" stroke-width="2"/>')
        o.append(T(cx, ly, name, 14, AMBER_DK, 700, anchor='middle'))

    o.append(R(tm(40), 466, tm(60) - tm(40), 200, BLUE, op=0.10))          # 省下的那一段
    o.append(T(0, 500, '改造前', 17, T2, 700))
    o.append(T(0, 522, 'DQ 排在设计确认之前', 13, T3))
    bar(tm(0), tm(40), 484, 46, '设计岗', MUTED)
    bar(tm(40), tm(60), 484, 46, 'DQ 岗', MUTED_DQ, color=NAVY)
    gate(tm(60), 507, '设计确认', 478)
    bar(tm(60), tm(78), 484, 46, '编码岗', MUTED)
    bar(tm(78), tm(86), 484, 46, 'UT', MUTED_UT, TOOL_BD, T2, 14)
    gate(tm(86), 507, '交付确认', 478)
    o.append(T(0, 614, '按计划执行', 17, BLUE, 700))
    bar(tm(0), tm(40), 578, 60, '设计岗', NAVY)
    gate(tm(40), 608, '设计确认', 656)
    bar(780, 940, 574, 30, '规则组 1', NAVY, size=13.5)
    o.append(L(940, 589, 966, 589, T4, 1.6, f'{pid}-an'))
    bar(970, 1090, 574, 30, '规则组 2', NAVY, size=13.5)
    bar(780, 1090, 610, 30, 'DQ 岗', BLUE, size=13.5)
    bar(1090, 1200, 578, 60, 'UT', TOOL_BG, TOOL_BD, NAVY, 15)
    gate(1200, 608, '交付确认', 656)
    o.append(L(1004, 556, 1414, 556, BLUE, 2, f'{pid}-ab'))
    o.append(R(1420, 476, 320, 180, NAVY, rx=12))
    o.append(T(1580, 546, '少等 20 分钟', 40, '#fff', 700, anchor='middle'))
    o.append(T(1580, 586, '到设计确认 · 实测', 15, '#dce7f8', anchor='middle'))
    o.append(T(1580, 626, '基线 40 分钟', 14, '#9fc0f0', anchor='middle'))

    # ── 三、脚本代劳：确定性的事不叫模型 ──
    o.append(T(0, 692, '脚本代劳：确定性的事不叫模型', 18, NAVY, 700))
    o.append(T(340, 692, '检查、装配、切片、出包全是脚本，不花模型调用', 14, T3))
    o.append(R(0, 702, 1740, 56, TOOL_BG, TOOL_BD, 1.2, 6))
    o.append(T(16, 737, '0 次模型调用', 17, BLUE, 700))
    for cx, txt in ((330, '预处理 · 预检 · 输入压缩'), (680, '设计检查 51 条 · 关联实测 · 建表 DDL'),
                    (1160, '切片 · SQL 检查 · DQ 检查'), (1500, 'UT · 制品装配')):
        o.append(T(cx, 737, txt, 14, NAVY, 700, anchor='middle'))
    o.append(T(0, 782, '检查与装配 4 毫秒，预处理 0.4 秒；算过的不重算，失败只重跑失败的那一段。时间轴时长为示意', 14, T2))
    o.append('</svg>')
    return section(5, '1.4 性能', '1.4 · 设计开发段 / 性能',
                   '模型只做判断，其余交给脚本：<span class="key">交付更快，模型调用更少</span>',
                   '模型是整条链路里最慢、最贵的一步；快不快只看三件事：调用多少次，每次喂多少，能不能同时跑',
                   '\n'.join(o))


# ══════════════════════════════════════════════════════════════════
# 第 4 页 · 性能（旧版，P4_VERSION = 'old' 时启用；输入压缩、执行计划并行、脚本化）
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
    o.append(T(304, 26, '人的确认', 13, T2))

    # ── 执行计划：按执行序的串并行图（串行=箭头，并行=分叉 / 汇合）──
    o.append(T(96, 74, '执行计划', 19, NAVY, 700))
    o.append(T(198, 74, '工具从设计派生，按计划发起', 13.5, T3))
    pbox(96, 216, 112, '① 设计岗')
    o.append(L(216, 134, 240, 134, T4, 1.8, f'{pid}-an'))
    pbox(246, 426, 112, '② 设计检查 · 关联实测', tool=True)
    o.append(L(426, 134, 450, 134, T4, 1.8, f'{pid}-an'))
    gate(464, 134, '设计确认', 104)
    o.append(L(478, 134, 512, 134, T4, 1.8, f'{pid}-an'))
    o.append(L(520, 90, 520, 178, NAVY, 5))                             # 分叉
    o.append(T(528, 76, '同批并行发起', 12.5, BLUE, 700))
    o.append(L(520, 106, 528, 106, T4, 1.8, f'{pid}-an'))
    pbox(536, 826, 84, '③ 编码岗 · 规则组 1', 'R1 ∥ R2 ∥ R3　组内并行')
    o.append(L(826, 106, 850, 106, T4, 1.8, f'{pid}-an'))
    o.append(T(838, 76, '一组做完再做下一组', 12.5, T3, 700, anchor='middle'))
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
    gate(1298, 134, '交付确认', 104)
    o.append(L(1312, 134, 1346, 134, T4, 1.8, f'{pid}-an'))
    pbox(1352, 1502, 112, '⑤ 制品装配', tool=True)

    # ── 改造前（参照，灰调）：没有执行计划，DQ 排在设计确认之前 ──
    o.append(T(0, 262, '改造前', 18, T2, 700))
    o.append(T(0, 286, 'DQ 排在设计确认之前', 12.5, T3))
    bar(tm(0), tm(40), 240, 44, '设计岗', MUTED, size=14)
    bar(tm(40), tm(60), 240, 44, 'DQ 岗', MUTED_DQ, color=NAVY, size=14)
    gate(tm(60), 262, '设计确认', 231)
    bar(tm(60), tm(78), 240, 44, '编码岗', MUTED, size=14)
    bar(tm(78), tm(86), 240, 44, 'UT', MUTED_UT, TOOL_BD, T2, 13)
    gate(tm(86), 262, '交付确认', 231)

    # ── 装置一：上下文工程——原始输入经脚本投影压细后喂给设计岗 ──
    o.append(T(96, 322, '输入压缩', 20, NAVY, 700))
    o.append(T(96, 344, '脚本派生，不是模型摘要', 13.5, T3))
    o.append(T(96, 366, '推：常用输入由脚本预先派生；拉：9 个岗位工具按需取料', 13, T2))
    o.append(T(96, 386, '闭包切片 · 预填表单 · 零参数派生 · 输出即用', 12.5, T3))
    o.append(R(96, 398, 204, 80, '#f1f3f6', T4, 1.4, 8, '6 4'))
    o.append(T(198, 433, '需求 + 字段映射', 14, T2, 700, anchor='middle'))
    o.append(T(198, 461, '133KB', 18, NAVY, 700, anchor='middle'))
    o.append(L(300, 398, 372, 435, BLUE, 1.8))
    o.append(L(300, 478, 372, 441, BLUE, 1.8))
    o.append(R(384, 438, 116, 12, BLUE, rx=3))
    o.append(T(442, 425, '精简输入 24KB', 13, BLUE, 700, anchor='middle'))
    o.append(T(512, 433, '−82%', 26, BLUE, 700))
    o.append(L(500, 444, 634, 444, T4, 1.6, f'{pid}-an'))
    o.append(T(0, 444, '按计划执行', 18, BLUE, 700))

    # ── 装置二：计划驱动并行——按上面的计划执行，焦点数字 ──
    o.append(R(tm(40), 228, tm(60) - tm(40), 262, BLUE, op=0.10))
    o.append(P(f'M{tm(40) + 4:g} 306 V316 H{tm(60) - 4:g} V306', BLUE, 2.2))
    o.append(T(1240, 356, '少等 20 分钟', 34, BLUE, 700, anchor='middle'))
    o.append(T(1240, 384, '按执行计划并行 · 实测', 13.5, BLUE, 700, anchor='middle'))
    bar(tm(0), tm(40), 396, 82, '设计岗', NAVY)
    gate(tm(40), 437, '设计确认', 390)
    bar(1120, 1290, 396, 38, '组 1：R1 ∥ R2 ∥ R3', NAVY, size=13)
    o.append(L(1290, 415, 1312, 415, T4, 1.6, f'{pid}-an'))
    bar(1316, 1440, 396, 38, '组 2：R4 ∥ R5', NAVY, size=13)
    bar(1120, 1440, 438, 40, 'DQ 岗 · 与编码同批发起', BLUE, size=13)
    bar(1440, 1536, 396, 82, 'UT', TOOL_BG, TOOL_BD, NAVY, 15)
    gate(1536, 437, '交付确认', 390)

    # ── 装置三：脚本化——整条流水线下面铺一层确定性脚本 ──
    o.append(T(0, 540, '脚本化', 18, NAVY, 700))
    o.append(R(96, 512, tm(86) - 96, 44, TOOL_BG, TOOL_BD, 1.2, 6))
    o.append(T(112, 540, '0 次模型调用', 13.5, BLUE, 700))
    for cx, s in ((358, '预处理 · 预检（输入压缩）'), (880, '设计检查 51 条 · 关联实测 · 建表 DDL'),
                  (1262, '切片 · SQL 检查 · DQ 检查'), (1468, 'UT 两阶段'), (1600, '制品装配')):
        o.append(T(cx, 540, s, 13, NAVY, 700, anchor='middle'))
    o.append(T(96, 592, '确定性步骤全交给脚本：装配 + 51 条校验 4 毫秒，预处理 0.4 秒', 13.5, T2))
    o.append(T(96, 616, '落盘即缓存：算过的不重算，失败只重跑失败段', 13.5, T2))

    # 同一个架构的另一面
    o.append(L(216, 680, 1740, 680, LINE, 1))
    o.append(T(0, 685, '同一个架构，准确性的另一面', 13.5, T3, 700))
    for x, s in ((96, 'DQ 岗读不到设计口径，才有独立的重算'),
                 (700, '产物过了检查才算数，交接偏差查得出'),
                 (1240, '同输入必同结果，零静默放行')):
        o.append(R(x, 698, 30, 22, NAVY, rx=4))
        o.append(T(x + 15, 715, '准', 14, '#fff', 700, anchor='middle'))
        o.append(T(x + 42, 715, s, 14.5, NAVY, 700))
    o.append(T(0, 772, '时间轴时长为示意；实测数：设计确认少等 20 分钟（基线 40 分钟）、输入 −82%、校验与预处理耗时', 12.5, T3))
    o.append('</svg>')
    return section(5, '1.4 性能', '1.4 · 设计开发段 / 输入压缩 · 并行 · 脚本化',
                   '用脚本压缩上下文、动态生成执行计划：<span class="key">交付更快，模型调用更少</span>',
                   '实测结果：设计岗输入 −82%，设计确认少等 20 分钟，校验与装配零模型调用（51 条校验 4 毫秒）',
                   '\n'.join(o))


SECTIONS = ((page1_new() if P1_VERSION == 'new' else page1()) + '\n' + page2() + '\n'
            + (page_loop_new() if LOOP_VERSION == 'new' else page_loop()) + '\n'
            + (page3_new() if P4_VERSION == 'new' else page3()))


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
    print(f'已重写 4 个内容页 → {DECK.name}（第一页 {P1_VERSION} / 回路 {LOOP_VERSION} / 性能 {P4_VERSION}）')


if __name__ == '__main__':
    main()
