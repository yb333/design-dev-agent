#!/usr/bin/env python3
"""contest-segment deck 内容页生成器：重写 deck 内三个内容 section（CS:SECTIONS 标记块）。

用法：python3 docs/ppt/contest-segment_deck-studio.gen.py
改文字、坐标、数字一律走本文件；固定件（引擎 / 壳 / 样式标记块）不碰。
每行文字独立 <text>（不用 tspan 多段定位），deck 内按 E 可逐行改。
页面文案与数字口径见同目录 contest-segment_deck-studio.plan.md。
"""
from pathlib import Path

DECK = Path(__file__).with_name('contest-segment_deck-studio.html')
BEGIN = '<!-- CS:SECTIONS:BEGIN -->'
END = '<!-- CS:SECTIONS:END -->'
W, H = 1040, 489           # SVG 画布（1920 舞台内约 1.67 倍呈现：7.2 ≈ 12px）
TOTAL = 5                  # deck 总页数（封面 + 3 + 结束页），页码用

# ── 色板（与项目总纲 deck 同族：蓝三层 + 琥珀仅表人闸口 + 红仅表失败/反模式）──
NAVY, BLUE, BLUE2, MID, SKY = '#1e3a8a', '#2563eb', '#1d4ed8', '#3b82f6', '#93c5fd'
CHIP_BG, CHIP_STROKE, CHIP_TEXT = '#eff6ff', '#bfdbfe', '#1e3a8a'
GATE_BG, GATE_STROKE, GATE_TEXT = '#fffbeb', '#f59e0b', '#92400e'
RED_BG, RED_STROKE, RED_TEXT, RED = '#fef2f2', '#fecaca', '#991b1b', '#b91c1c'
GRAY_BG, LINE = '#f8fafc', '#e2e8f0'
T1, T2, T3, T4 = '#1e293b', '#475569', '#64748b', '#94a3b8'


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def T(x, y, s, size=8, fill=T1, weight=None, anchor='start', mono=False):
    """一行文字。anchor 只用 start / middle / end。"""
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    w = f' font-weight="{weight}"' if weight else ''
    f = ' font-family="ui-monospace,Menlo,Consolas,monospace"' if mono else ''
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{fill}"{w}{a}{f}>'
            f'{esc(s)}</text>')


def R(x, y, w, h, fill='#fff', stroke='none', sw=1, rx=6, dash=None, op=None):
    s = f' stroke="{stroke}" stroke-width="{sw:g}"' if stroke != 'none' else ''
    d = f' stroke-dasharray="{dash}"' if dash else ''
    o = f' opacity="{op:g}"' if op is not None else ''
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" '
            f'fill="{fill}"{s}{d}{o}/>')


def L(x1, y1, x2, y2, stroke=T4, sw=1.2, marker=None, dash=None):
    m = f' marker-end="url(#{marker})"' if marker else ''
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return (f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{stroke}" '
            f'stroke-width="{sw:g}"{m}{d}/>')


def DIAMOND(cx, cy, r, fill, stroke='none'):
    return (f'<polygon points="{cx:g},{cy - r:g} {cx + r:g},{cy:g} {cx:g},{cy + r:g} '
            f'{cx - r:g},{cy:g}" fill="{fill}" stroke="{stroke}"/>')


def svg_open(pid):
    defs = (
        f'<marker id="{pid}-ag" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">'
        f'<polygon points="0 0,7 3.5,0 7" fill="{T4}"/></marker>'
        f'<marker id="{pid}-ab" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">'
        f'<polygon points="0 0,7 3.5,0 7" fill="{BLUE2}"/></marker>'
        f'<marker id="{pid}-ar" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">'
        f'<polygon points="0 0,7 3.5,0 7" fill="{RED}"/></marker>'
        f'<linearGradient id="{pid}-role" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{BLUE}"/><stop offset="100%" stop-color="{NAVY}"/></linearGradient>')
    return (f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMinYMin meet" '
            f'xmlns="http://www.w3.org/2000/svg" '
            f'font-family="PingFang SC,Microsoft YaHei,sans-serif" '
            f'style="display:block;width:100%;height:100%;"><defs>{defs}</defs>')


def section(num, label, eyebrow, title, claim, svg):
    return (f'<section class="slide" data-label="{label}">\n'
            f'  <div class="eyebrow">{eyebrow}</div>\n'
            f'  <h3 class="title">{title}</h3>\n'
            f'  <p class="claim">{claim}</p>\n'
            f'  <div class="body-area" style="margin-top:14px">\n    {svg}\n  </div>\n'
            f'  <div class="page-num">{num:02d} / {TOTAL}</div>\n</section>\n')


# ══════════════════════════════════════════════════════════════════
# 第 1 页 · agent team 的架构与协作规程
# ══════════════════════════════════════════════════════════════════
def page1():
    o = []
    cols = [84 + i * 190 for i in range(5)]          # 五个阶段的左边界
    cxc = [c + 91 for c in cols]                     # 中心：175 365 555 745 935
    xb = cxc[3]

    # ── 回环总线：失败自 UT 出发，按根因回到不同环节 ──
    o.append(L(xb, 7, xb + 10, 7, RED, 1.3))
    o.append(R(xb + 10, 1, 100, 12, RED_BG, RED_STROKE, rx=6))
    o.append(T(xb + 60, 9.6, 'UT / 校验失败', 7.2, RED_TEXT, 700, 'middle'))
    o.append(L(xb, 13, xb, 43, RED, 1.3, marker='p1-ar'))
    for y, xe, label in (
            (19, cxc[2], '语法类 · 质检 SQL 报错：恢复原会话，增量修'),
            (29, cxc[1], '数据、值域、类型类：工具定位 → 人定根因 → 带答案回对应岗位，改设计回闸口①'),
            (39, cxc[0], '输入类：退源端修改需求与映射后重跑')):
        o.append(L(xb, y, xe, y, RED, 1.3, marker='p1-ar'))
        o.append(T(xe + 6, y - 2.2, label, 7.2, RED_TEXT))

    # ── 泳道底与分隔 ──
    o.append(R(0, 142, 1040, 74, fill=GRAY_BG))
    o.append(L(0, 140, 1040, 140, LINE, 1))
    o.append(L(0, 216, 1040, 216, LINE, 1))

    # ── 阶段标题 + 两道人闸口 ──
    for x, n in zip(cxc, ('① 预处理 · 预检', '② 设计', '③ 编码 ∥ 质检', '④ 真库 UT', '⑤ 制品')):
        o.append(T(x, 58.5, n, 8.6, T1, 700, 'middle'))
    for gx, gl in ((460, '闸口① 设计确认'), (840, '闸口② 交付确认')):
        o.append(L(gx, 66, gx, 262, GATE_STROKE, 1.2, dash='4 3'))
        o.append(R(gx - 38, 50, 76, 13.5, GATE_BG, GATE_STROKE, 1.2, rx=6.75))
        o.append(T(gx, 59.8, gl, 7.4, GATE_TEXT, 700, 'middle'))

    # ── 泳道名（左侧竖标）──
    for y1, y2, name, sub in ((66, 140, '模型岗', '只做语义判断'),
                              (142, 216, '工具层', '全是确定性脚本'),
                              (218, 264, '产物', '结构化交接')):
        yc = (y1 + y2) / 2
        o.append(R(72, y1 + 2, 3, y2 - y1 - 4, BLUE, rx=1.5))
        o.append(T(66, yc + 1, name, 9.6, T1, 700, 'end'))
        o.append(T(66, yc + 12, sub, 7.2, T3, anchor='end'))

    # ── 泳道一：模型岗 ──
    ry, rh = 74, 60
    for c in cols:                                    # 岗位 → 工具 → 产物 的竖向细连线
        o.append(L(c + 91, ry + rh, c + 91, 148, LINE, 1, dash='2 2'))
        o.append(L(c + 91, 206, c + 91, 224, LINE, 1, dash='2 2'))

    def ghost(c, line2):
        x = c + 8
        o.append(R(x, ry, 166, rh, '#fff', LINE, 1, rx=8, dash='4 2'))
        o.append(T(x + 83, ry + 25, '无模型岗', 8.6, T2, 700, 'middle'))
        o.append(T(x + 83, ry + 39, line2, 7.3, T3, anchor='middle'))

    def role(c, line2):
        x = c + 8
        o.append(R(x, ry, 166, rh, f'url(#p1-role)', NAVY, 1.4, rx=8))
        o.append(T(x + 83, ry + 18, line2[0], 9.8, '#fff', 700, 'middle'))
        o.append(T(x + 83, ry + 33, line2[1], 7.3, '#dbeafe', anchor='middle'))
        o.append(T(x + 83, ry + 46, line2[2], 7.3, '#dbeafe', anchor='middle'))

    ghost(cols[0], '编排岗直接调脚本')
    role(cols[1], ('设计岗', '读紧凑视图，写设计决策', '每个关联带一条安全结论'))
    for x, lines in ((cols[2] + 8, ('编码岗 × N', '每条规则一个', '读切片，写加工 SQL', 6.8)),
                     (cols[2] + 94, ('质检岗', '读需求闭包切片', '写质检 SQL，独立重算', 6.6))):
        o.append(R(x, ry, 80, rh, 'url(#p1-role)', NAVY, 1.4, rx=8))
        o.append(T(x + 40, ry + 18, lines[0], 8.6, '#fff', 700, 'middle'))
        o.append(T(x + 40, ry + 33, lines[1], 7.0, '#dbeafe', anchor='middle'))
        o.append(T(x + 40, ry + 46, lines[2], lines[3], '#dbeafe', anchor='middle'))
    ghost(cols[3], '根因由人裁决')
    ghost(cols[4], '装配即交付件')

    # ── 泳道二：工具层 ──
    def chip(x, w):
        o.append(R(x, 148, w, 58, CHIP_BG, CHIP_STROKE, rx=6))

    chip(cols[0] + 8, 166)
    x = cols[0] + 16
    o.append(T(x, 162, '预处理 · 预检', 8.6, CHIP_TEXT, 700))
    o.append(T(x, 175, '连库核字段类型、值域', 7.3, T2))
    o.append(T(x, 187, '表结构批量读一次，缓存 24 小时', 7.2, T3))
    o.append(R(x, 193.5, 4.5, 4.5, GATE_STROKE, rx=2.25))
    o.append(T(x + 7.5, 198.2, '类型 / 关联键风险 → 人决策', 7.2, GATE_TEXT))

    chip(cols[1] + 8, 166)
    x = cols[1] + 16
    o.append(T(x, 162, '装配校验 51 条 · 关联实测', 8.6, CHIP_TEXT, 700))
    o.append(T(x, 175.5, 'explore · check_field · pick_targets', 6.5, T3, mono=True))
    o.append(T(x, 187.5, 'assemble_ts', 6.5, T3, mono=True))
    o.append(T(x, 199.5, '设计岗会话内自跑，秒级反馈', 7.2, T2))

    chip(cols[2] + 8, 80)
    x = cols[2] + 16
    o.append(T(x, 162, '切片 · 静态检查', 7.8, CHIP_TEXT, 700))
    for yy, s in ((175, 'slice_ts'), (186.5, 'pick_fields'), (198, 'check_sql')):
        o.append(T(x, yy, s, 6.5, T3, mono=True))

    chip(cols[2] + 94, 80)
    x = cols[2] + 102
    o.append(T(x, 162, '质检校验', 7.8, CHIP_TEXT, 700))
    o.append(T(x, 175, 'pick_dq_context', 6.1, T3, mono=True))
    o.append(T(x, 186.5, 'assemble_dq', 6.5, T3, mono=True))
    o.append(T(x, 198, '禁碰中间表', 7.0, RED_TEXT))

    chip(cols[3] + 8, 166)
    x = cols[3] + 16
    o.append(T(x, 162, 'UT 两阶段', 8.6, CHIP_TEXT, 700))
    o.append(T(x, 175, '预检（秒级）：全量真跑、计划门槛', 7.2, T2))
    o.append(T(x, 187, '执行（分钟级）：灌数、主键、空值', 7.2, T2))
    o.append(T(x, 199, '并执行质检 SQL，不过不出制品', 7.2, T2))

    chip(cols[4] + 8, 166)
    x = cols[4] + 16
    o.append(T(x, 162, '制品装配', 8.6, CHIP_TEXT, 700))
    o.append(T(x, 175, '平台包 · 调度包', 7.3, T2))
    o.append(T(x, 187, 'UT 通过才生成', 7.2, T3))
    o.append(T(x, 199, '确认后建档', 7.2, T3))

    # ── 泳道三：产物（结构化交接）──
    arts = ('需求 + 字段映射 → 紧凑视图', '设计决策 → TS', '加工 SQL ｜ 质检 SQL', 'UT 报告', '制品包')
    for c, a in zip(cols, arts):
        o.append(R(c + 8, 224, 166, 28, '#fff', LINE, 1, rx=5))
        o.append(T(c + 91, 241, a, 7.5, T1, anchor='middle'))
    for i in range(4):
        o.append(L(cols[i] + 174, 238, cols[i + 1] + 7, 238, T4, 1.2, marker='p1-ag'))
    for gx in (460, 840):                             # 产物必须过闸
        o.append(DIAMOND(gx, 238, 4.5, GATE_STROKE, '#fff'))

    # ── 失败处置规程 ──
    o.append(L(0, 268, 1040, 268, LINE, 1))
    o.append(T(0, 285, '失败处置规程', 10.2, T1, 700))
    o.append(T(72, 285, '先由工具定位，再按根因决定谁有资格修', 7.6, T3))
    steps = (('1', '结构化上报', '子代理无提问权'), ('2', '工具核实与定位', '声明对照定归属'),
             ('3', '影响实证', '试算膨胀与丢行'), ('4', '分流', '按根因类别'),
             ('5', '带答案回环', '恢复原会话'), ('6', '重验', '不过再来，≤3 轮'))
    for i, (n, t, s) in enumerate(steps):
        x = i * 96
        o.append(R(x, 294, 88, 36, '#fff', LINE, rx=6))
        o.append(T(x + 7, 306, n, 7.2, BLUE2, 700, mono=True))
        o.append(T(x + 16, 306, t, 7.8, T1, 700))
        o.append(T(x + 7, 321, s, 7.0, T3))
        if i < 5:
            o.append(L(x + 88, 312, x + 95, 312, T4, 1.2, marker='p1-ag'))

    o.append(R(0, 340, 568, 64, RED_BG, RED_STROKE, rx=8))
    o.append(T(8, 354, '实证 · 模型在报错压力下会把「做对」换成「过检」，三类反模式禁回编码岗',
               7.6, RED_TEXT, 700))
    for i, (h, s) in enumerate((('主键重复 → 加 ROW_NUMBER 取一行', '去重消症状：报错没了，数据丢了'),
                                ('值域溢出 → 置空或截断', '打补丁：掩盖根因，留给生产'),
                                ('类型报错 → 改字段类型', '过关：问题推到下游'))):
        x = 8 + i * 186
        o.append(R(x, 360, 180, 38, '#fff', RED_STROKE, rx=6))
        o.append(T(x + 8, 374, h, 7.2, RED_TEXT, 700))
        o.append(T(x + 8, 388, s, 7.0, T2))

    o.append(T(604, 285, '四条协作规程', 10.2, T1, 700))
    rules = (('按认知立场设岗', '生成岗不自查自己的设计，有疑点即停上报', '诊断归编排岗和工具，裁决归人'),
             ('修复资格按根因分层', '语法类让模型修；数据、值域、类型类禁回编码岗', '质检告警不走自动回路，攒到闸口②由人判'),
             ('生成者够不着判据', '岗位写权限等于产物域', '编码岗改不了设计、主键、校验标准'),
             ('带答案回环', '恢复原岗位会话，只带裁决不带分析', '改完必重验，最多 3 轮；改设计回闸口①'))
    for i, (t, a, b) in enumerate(rules):
        x, y = 604 + (i % 2) * 220, 294 + (i // 2) * 58
        o.append(R(x, y, 212, 52, '#fff', LINE, rx=8))
        o.append(R(x, y, 3.5, 52, BLUE, rx=1.75))
        o.append(T(x + 11, y + 14, t, 8.6, NAVY, 700))
        o.append(T(x + 11, y + 28, a, 7.2, T2))
        o.append(T(x + 11, y + 41, b, 7.2, T2))

    # ── 设计原则 + 证据 ──
    o.append(L(0, 408, 1040, 408, LINE, 1))
    princ = (('三权分立', ('生成是模型岗，校验是确定性工具，', '裁决是人。校验者不是另一个模型：',
                       '同输入必同结果，生成者收买不了。')),
             ('产物即接口', ('岗位之间只经结构化产物交接，不传', '上下文。每个产物都能被工具校验，',
                        '交接处的偏差查得出来。')),
             ('只管形式，不管方案', ('门禁约束产出的形式与完整性，不押', '设计方案；合法偏离可豁免，闸口可见。', '')))
    for i, (t, lines) in enumerate(princ):
        x = i * 232
        o.append(R(x, 412, 222, 77, GRAY_BG, LINE, rx=8))
        o.append(T(x + 11, 425, f'原则 {i + 1}', 6.8, T4, mono=True))
        o.append(T(x + 11, 440, t, 9.8, T1, 700))
        for j, s in enumerate(lines):
            if s:
                o.append(T(x + 11, 454 + j * 12, s, 7.3, T2))
    kpis = (('≤ 3 轮', '每条规则的修复轮次上限'), ('失败段', '只重跑失败的那一段'),
            ('4 类', '模型岗位：编排 · 设计 · 编码 · 质检'), ('9 个', '岗位工具：取料取证 6，校验装配 3'))
    for i, (big, s) in enumerate(kpis):
        x, y = 704 + (i % 2) * 172, 412 + (i // 2) * 40.5
        o.append(R(x, y, 164, 36.5, '#fff', LINE, rx=8))
        o.append(T(x + 11, y + 19, big, 15, BLUE2, 800))
        o.append(T(x + 11, y + 31, s, 7.0, T3))
    return svg_open('p1') + '\n'.join(o) + '</svg>'


# ══════════════════════════════════════════════════════════════════
# 第 2 页 · 外化、判定、实证
# ══════════════════════════════════════════════════════════════════
def page2():
    o = []
    # ── 顶部转化条 ──
    segs = (('模型的语义产出', '天然不可判定', GRAY_BG, LINE, T1, T3),
            ('① 外化', '让判断写在外面', BLUE2, 'none', '#fff', '#dbeafe'),
            ('② 判定', '封闭规则 + 真实库', BLUE2, 'none', '#fff', '#dbeafe'),
            ('③ 实证', '拿声明做实验', BLUE2, 'none', '#fff', '#dbeafe'),
            ('剩下的交人', '两道闸口：设计确认 · 交付确认', GATE_BG, GATE_STROKE, GATE_TEXT, GATE_TEXT))
    for i, (a, b, bg, st, c1, c2) in enumerate(segs):
        x = i * 211
        o.append(R(x, 2, 196, 30, bg, st, 1.2, rx=6))
        o.append(T(x + 10, 15, a, 8.8, c1, 700))
        o.append(T(x + 10, 27, b, 7.3, c2))
        if i < 4:
            o.append(L(x + 196, 17, x + 210, 17, T4, 1.3, marker='p2-ag'))

    xs = [0, 351, 702]
    heads = (('① 外化 · 让判断写在外面', '语义判断看不见'),
             ('② 判定 · 封闭规则 + 真实库', '开放集合必有漏'),
             ('③ 实证 · 拿声明做实验', '判定不了的怎么办'))
    for x, (h, s) in zip(xs, heads):
        o.append(R(x, 46, 338, 24, 'url(#p2-role)', NAVY, 1.2, rx=6))
        o.append(T(x + 12, 62, h, 9.6, '#fff', 700))
        o.append(T(x + 326, 61.5, s, 7.0, '#dbeafe', anchor='end'))

    def card(x, y, h, title, bg='#fff', st=LINE, tc=NAVY):
        o.append(R(x, y, 338, h, bg, st, rx=8))
        o.append(T(x + 12, y + 15, title, 8.6, tc, 700))

    def cap(x, y, lines, size=7.3, fill=T2, step=12):
        for j, s in enumerate(lines):
            o.append(T(x + 12, y + j * step, s, size, fill))

    # ── 第一列：外化 ──
    x = xs[0]
    card(x, 76, 104, '引用一律「别名.字段」')
    o.append(R(x + 12, 99, 118, 18, '#f1f5f9', rx=4))
    o.append(T(x + 71, 111.5, 't.order_id', 9.5, BLUE2, 700, 'middle', mono=True))
    o.append(T(x + 12, 129, 't → 表的别名　order_id → 字段', 7.0, T3))
    o.append(T(x + 140, 109.5, '✗ 裸写 order_id：归属靠猜', 7.2, RED_TEXT, 700))
    o.append(T(x + 140, 122, '✓ 写时必须想清楚字段归谁', 7.2, BLUE2, 700))
    cap(x, 148, ('写的时候就必须把字段归属想清楚。', '归属错误从一个看不见的步骤，', '变成一个可检的记号。'))

    card(x, 186, 116, '口径 = 半角表达式 + 全角说明')
    o.append(R(x + 12, 207, 176, 18, '#f1f5f9', rx=4))
    o.append(T(x + 20, 219.5, "nvl(t.del_flag, 'N') = 'N'", 8.2, BLUE2, 700, mono=True))
    o.append(T(x + 196, 219.5, '← 可执行，可对账', 7.0, BLUE2, 700))
    o.append(R(x + 12, 230, 190, 18, '#f1f5f9', rx=4))
    o.append(T(x + 20, 242.5, '（删除标识为空或为 N 的记录有效）', 7.5, T3))
    o.append(T(x + 210, 242.5, '← 解释，不参与检查', 7.0, T3))
    cap(x, 264, ('表达式里不可能出现全角括号，', '可执行的部分和解释的话能按字符类别分开。', '编码岗直搬不改口径，静态检查做对账。'))

    card(x, 308, 84, '每个关联一条安全结论，一一对应')
    o.append(R(x + 12, 327, 150, 15, '#f1f5f9', rx=4))
    o.append(T(x + 20, 338, 'orders o　→　结论 ✓', 7.4, T1))
    o.append(R(x + 12, 343, 150, 15, '#f1f5f9', rx=4))
    o.append(T(x + 20, 354, 'cust c　　→　结论 ✓', 7.4, T1))
    o.append(T(x + 172, 338, 'joins 集合 = join_safety 集合', 7.0, NAVY, 700))
    o.append(T(x + 172, 352, '缺一条：装配不过', 7.2, RED_TEXT, 700))
    cap(x, 373, ('有没有结论，一个集合等式就能查；', '结论成不成立，留给第三步实证。'), 7.3, T2, 12)

    # ── 第二列：判定 ──
    x = xs[1]
    card(x, 76, 124, '结构规则封闭：按语法硬拦')
    for yy, tok, res, col, note in ((103, 'a.x', '✓ 两段式', BLUE2, '放行'),
                                    (119, 'x', '✗ 未限定', RED_TEXT, '硬拦'),
                                    (135, 's.t.x', '✗ 三段式', RED_TEXT, '硬拦')):
        o.append(R(x + 12, yy - 11, 52, 15, '#f1f5f9', rx=4))
        o.append(T(x + 38, yy, tok, 8.4, T1, 700, 'middle', mono=True))
        o.append(L(x + 64, yy - 3, x + 76, yy - 3, T4, 1, marker='p2-ag'))
        o.append(T(x + 172, yy, res, 7.6, col, 700))
        o.append(T(x + 236, yy, note, 7.0, T3))
    o.append(R(x + 78, 98, 88, 42, CHIP_BG, CHIP_STROKE, rx=6))
    o.append(T(x + 122, 116, '语法判定', 8.0, CHIP_TEXT, 700, 'middle'))
    o.append(T(x + 122, 130, '不依赖登记表', 6.8, T3, 'middle'))
    for yy in (100, 116, 132):                         # 判定盒 → 结果
        o.append(L(x + 166, yy + 3, x + 170, yy + 3, T4, 1))
    cap(x, 162, ('零漏报：纯语法判定，不需要知道字段清单。', '白名单枚举开放集合，必有漏；', '封闭的结构规则才完备。'))

    card(x, 206, 104, '真值来源是真实库')
    o.append(R(x + 12, 226, 46, 17, GRAY_BG, LINE, rx=4))
    o.append(T(x + 35, 238, '引用', 7.6, T1, 700, 'middle'))
    o.append(L(x + 58, 234.5, x + 70, 234.5, T4, 1.2, marker='p2-ab'))
    o.append(R(x + 72, 226, 150, 17, CHIP_BG, CHIP_STROKE, rx=4))
    o.append(T(x + 147, 238, '库里的表结构 ∪ 设计声明集', 7.2, CHIP_TEXT, 700, 'middle'))
    o.append(L(x + 222, 234.5, x + 234, 234.5, T4, 1.2, marker='p2-ab'))
    o.append(T(x + 238, 238, '存在性', 7.6, NAVY, 700))
    o.append(T(x + 12, 259, '全量字段预取，缓存 24 小时', 6.9, T3))
    o.append(R(x + 72, 262, 128, 16, '#dbeafe', rx=4))
    o.append(T(x + 136, 273, '✓ 存在：放行', 7.2, NAVY, 700, 'middle'))
    o.append(R(x + 206, 262, 128, 16, RED_BG, RED_STROKE, rx=4))
    o.append(T(x + 270, 273, '✗ 不存在：拦下', 7.2, RED_TEXT, 700, 'middle'))
    cap(x, 292, ('幻觉和过期的引用一并拦；', '查不到库时降为告警，不硬拦。'), 7.3, T2, 12)

    card(x, 316, 76, '堵过一个洞', GATE_BG, GATE_STROKE, GATE_TEXT)
    cap(x, 347, ('三段式两两配着取，恰好取到表名、', '漏掉字段本身——存在性校验看不见它。',
                 '现在三处检查共用同一套前置硬拦。'), 7.3, T2, 13)

    # ── 第三列：实证 ──
    x = xs[2]
    card(x, 76, 164, '断言-实证：拿声明做实验')
    o.append(R(x + 12, 98, 314, 20, GRAY_BG, LINE, rx=5))
    o.append(T(x + 20, 111.5, '声明：orders o 的 order_id 唯一（附依据句）', 7.3, T1))
    o.append(L(x + 169, 118, x + 169, 126, BLUE2, 1.2, marker='p2-ab'))
    o.append(R(x + 12, 128, 314, 40, CHIP_BG, CHIP_STROKE, rx=5))
    o.append(T(x + 20, 141, '真实库 · 按声明条件精确计数，不做采样', 7.3, CHIP_TEXT, 700))
    o.append(T(x + 20, 153, '逐表归因：哪张表贡献了重复', 7.0, T2))
    o.append(T(x + 20, 164, '整体试算：膨胀 · 丢行 · 空关联率', 7.0, T2))
    o.append(L(x + 169, 168, x + 169, 176, BLUE2, 1.2, marker='p2-ab'))
    o.append(R(x + 12, 178, 314, 20, RED_BG, RED_STROKE, rx=5))
    o.append(T(x + 20, 191.5, '声明唯一 · 实测不唯一 = 证伪 → 进闸口材料', 7.3, RED_TEXT, 700))
    cap(x, 212, ('诊断查询用键集交集、不用 JOIN，自身不会发散。', '只反馈事实，不猜收敛方式，判断归人。'), 7.2, T2, 12)

    card(x, 246, 146, '差分质检：两套独立理解互检')
    o.append(R(x + 12, 264, 84, 30, GRAY_BG, LINE, rx=5))
    o.append(T(x + 54, 277, '原始需求', 7.4, T1, 700, 'middle'))
    o.append(T(x + 54, 288, '+ 字段映射', 7.0, T3, 'middle'))
    o.append(L(x + 96, 272, x + 109, 272, T4, 1.2, marker='p2-ab'))
    o.append(R(x + 110, 264, 56, 16, BLUE2, rx=4))
    o.append(T(x + 138, 275.5, '设计岗', 7.2, '#fff', 700, 'middle'))
    o.append(L(x + 166, 272, x + 173, 272, T4, 1, marker='p2-ab'))
    o.append(R(x + 174, 264, 56, 16, BLUE2, rx=4))
    o.append(T(x + 202, 275.5, '编码岗', 7.2, '#fff', 700, 'middle'))
    o.append(T(x + 238, 275.5, '→ 加工 SQL', 7.2, T1, 700))
    o.append(L(x + 96, 279, x + 109, 295, T4, 1.2, marker='p2-ab'))
    o.append(R(x + 110, 287, 120, 16, CHIP_BG, CHIP_STROKE, rx=4))
    o.append(T(x + 170, 298.5, '质检岗 · 独立重算', 7.2, CHIP_TEXT, 700, 'middle'))
    o.append(T(x + 238, 298.5, '→ 质检 SQL', 7.2, T1, 700))
    o.append(T(x + 110, 312, '禁读设计口径与加工 SQL · 禁碰中间表', 6.9, RED_TEXT, 700))
    o.append(R(x + 110, 318, 224, 18, '#fff', LINE, rx=4))
    o.append(T(x + 222, 330.5, '两路在真实数据上比对', 7.4, NAVY, 700, 'middle'))
    o.append(T(x + 110, 350, '不一致 = 需求歧义或缺陷', 7.7, RED_TEXT, 700))
    cap(x, 368, ('同原料、两套理解，分歧处就是问题。', '质检岗是探测器不是裁判：告警由人在闸口②判。'),
        7.0, T3, 11)

    # ── 底部：点睛 + 证据 ──
    o.append(L(0, 398, 1040, 398, LINE, 1))
    o.append(R(0, 402, 608, 87, '#fff', LINE, rx=8))
    o.append(T(12, 417, '构造性消解 · 写路径按名投影', 8.6, NAVY, 700))
    o.append(R(12, 424, 330, 34, '#f1f5f9', rx=5))
    o.append(T(20, 437, 'INSERT INTO t (列清单)', 8.0, BLUE2, 700, mono=True))
    o.append(T(20, 451, 'SELECT 列清单 FROM (原 SELECT) _src', 8.0, BLUE2, 700, mono=True))
    cap(342, 437, ('列按位置对齐的错位，', '从「检测」变成「不可能」；', '整族校序机制随之删除。'), 7.4, T2, 12)
    o.append(T(12, 481, '外层按名引用内层输出，内层顺序无关；多列自然丢弃，缺列由数据库当场报错。', 7.0, T3))
    for i, (big, lab, subs) in enumerate((('51 条', '装配校验', ('报错带层级导航', '岗位会话内自跑，秒级反馈')),
                                          ('1777 条', '自动化测试', ('守护校验器自身', '')),
                                          ('模板自检', '模板直喂校验器', ('模板不能与校验器漂移', '')))):
        x = 620 + i * 140
        o.append(R(x, 402, 132, 87, GRAY_BG, LINE, rx=8))
        o.append(T(x + 11, 430, big, 17, BLUE2, 800))
        o.append(T(x + 11, 446, lab, 7.6, T1, 700))
        for j, s in enumerate(subs):
            if s:
                o.append(T(x + 11, 459 + j * 11, s, 6.9, T3))
    return svg_open('p2') + '\n'.join(o) + '</svg>'


# ══════════════════════════════════════════════════════════════════
# 第 3 页 · 同一个架构为什么快
# ══════════════════════════════════════════════════════════════════
def page3():
    o = []
    # ── 左：上下文工程 ──
    o.append(T(0, 11, '上下文工程：投影加取料', 10.2, T1, 700))
    o.append(T(424, 11, '模型不持有资料，只持有当前任务', 7.4, BLUE2, 700, 'end'))
    o.append(R(112, 20, 200, 26, '#fff', NAVY, 1.4, rx=6))
    o.append(T(212, 32, '单一事实源', 8.6, NAVY, 700, 'middle'))
    o.append(T(212, 43, 'rs_input.json · ts.json', 6.6, T3, 'middle', mono=True))
    proj = ('设计岗 · 紧凑视图', '编码岗 · 规则切片', '质检岗 · 引用闭包切片')
    roles = ('设计岗', '编码岗 × N', '质检岗')
    tools = (('explore · check_field', 'pick_targets', 'assemble_ts'),
             ('slice_ts', 'pick_fields', 'check_sql'),
             ('pick_dq_context', 'assemble_dq'))
    for i in range(3):
        cx = 72 + i * 140
        o.append(L(212, 46, cx, 65, T4, 1.2, marker='p3-ab'))
        o.append(R(cx - 64, 66, 128, 20, CHIP_BG, CHIP_STROKE, rx=5))
        o.append(T(cx, 79.5, proj[i], 7.4, CHIP_TEXT, 700, 'middle'))
        o.append(L(cx, 86, cx, 93, T4, 1.2, marker='p3-ab'))
        o.append(R(cx - 64, 94, 128, 22, 'url(#p3-role)', NAVY, 1.2, rx=6))
        o.append(T(cx, 108.5, roles[i], 8.8, '#fff', 700, 'middle'))
        o.append(L(cx, 116, cx, 133, T4, 1.2, marker='p3-ab'))
        o.append(R(cx - 64, 134, 128, 50, '#fff', LINE, rx=6))
        for j, s in enumerate(tools[i]):
            o.append(T(cx - 58, 147 + j * 11, s, 6.5, T1, mono=True))
    o.append(T(322, 33, '推 · 脚本确定性派生', 7.0, T3))
    o.append(T(322, 44, '不是模型摘要', 7.0, T3))
    o.append(T(224, 128, '拉 · 按需取料（9 个岗位工具）', 7.0, T3))

    points = (('闭包切片', ('沿字段映射的引用逐层展开，隐性依赖显式化；', '圈不动的行显式标「存疑」，不静默缺失')),
              ('预填表单', ('评估清单由脚本预生成，模型只填问号行', '')),
              ('零参数派生', ('参数从已有产物派生，模型不手填，没有参数错漏', '')),
              ('输出即用', ('查出的字段行可直接粘贴；回传只带一句话摘要，全文落盘', '')))
    ys = (200, 226, 244, 262)
    for (lead, (a, b)), y in zip(points, ys):
        o.append(T(0, y, lead, 7.8, NAVY, 700))
        o.append(T(40, y, a, 7.2, T2))
        if b:
            o.append(T(40, y + 12, b, 7.2, T2))

    for i, (big, lab, lines) in enumerate((('82%', '视图压缩', ('264 字段：133 KB → 24 KB', '压缩靠去噪去重，不是模型摘要',
                                                     '三种视图出自同一份事实源')),
                                           ('≈13K', 'token · 设计岗输入', ('与资产规模解耦', '一次泄漏是 128K', '守输入纪律时的实测')))):
        x = i * 214
        o.append(R(x, 288, 210, 100, GRAY_BG, LINE, rx=8))
        o.append(T(x + 12, 288 + 34, big, 21, BLUE2, 800))
        o.append(T(x + (78 if i else 70), 288 + 33, lab, 8.6, T1, 700))
        for j, s in enumerate(lines):
            o.append(T(x + 12, 288 + 52 + j * 14, s, 7.2, T2 if j == 0 else T3))
    o.append(L(430, 0, 430, 392, LINE, 1))

    # ── 右上：计划驱动并行 ──
    o.append(T(442, 11, '计划驱动并行：分组写在设计里', 10.2, T1, 700))
    o.append(T(1040, 11, '并行不是编排器临场决定', 7.4, T3, anchor='end'))
    flow = (('数据流依赖 + 调度分组', '设计产物'), ('装配校验：闭合、无环', '不过不出 TS'),
            ('执行计划：工具派生', '确定性，不靠猜'), ('组内并行，组间串行', '没需求不起岗'))
    for i, (a, b) in enumerate(flow):
        x = 442 + i * 150
        o.append(R(x, 20, 136, 24, '#fff', LINE, rx=5))
        o.append(T(x + 7, 30.5, a, 7.1, T1, 700))
        o.append(T(x + 7, 40.5, b, 6.6, T3))
        if i < 3:
            o.append(L(x + 136, 32, x + 149, 32, T4, 1.2, marker='p3-ag'))
    o.append(T(1028, 62, '甘特为示意；实测数只有 20 分钟', 6.8, T4, anchor='end'))

    def bar(x0, x1, y, h, lab, kind):
        if kind == 'ddl':
            o.append(R(x0, y, x1 - x0, h, '#dbeafe', rx=4))
            o.append(T((x0 + x1) / 2, y + h / 2 + 2.7, lab, 7.0, NAVY, 700, 'middle'))
        elif kind == 'code':
            o.append(R(x0, y, x1 - x0, h, CHIP_BG, CHIP_STROKE, rx=4))
            o.append(T((x0 + x1) / 2, y + h / 2 + 2.7, lab, 7.0, CHIP_TEXT, 700, 'middle'))
        else:
            o.append(R(x0, y, x1 - x0, h, BLUE2, rx=4))
            o.append(T((x0 + x1) / 2, y + h / 2 + 2.7, lab, 7.0, '#fff', 700, 'middle'))

    o.append(T(442, 97, '串行', 7.8, T1, 700))
    o.append(T(442, 146, '并行', 7.8, T1, 700))
    for x0, lab, kind in ((500, 'DDL', 'ddl'), (608, '编码 ①', 'code'), (716, '编码 ②', 'code'),
                          (824, '编码 ③', 'code'), (932, '质检', 'dq')):
        bar(x0, x0 + 100 if x0 < 932 else 1028, 82, 22, lab, kind)
    bar(500, 600, 122, 22, 'DDL', 'ddl')
    bar(608, 760, 118, 12, '编码 × N', 'code')
    bar(608, 760, 136, 12, '质检', 'dq')
    o.append(R(764, 114, 264, 40, GATE_BG, rx=5))
    o.append(T(896, 131, '闸口①少等 20 分钟', 9.4, GATE_TEXT, 800, 'middle'))
    o.append(T(896, 146, '内网实测：质检与编码并行', 6.8, GATE_TEXT, 'middle'))
    o.append(L(760, 110, 760, 158, RED, 1.2, dash='3 2'))
    o.append(L(500, 172, 1028, 172, T4, 1, marker='p3-ag'))
    o.append(T(1028, 183, '时间', 6.8, T3, anchor='end'))
    o.append(T(500, 183, '同一起点', 6.8, T3))

    # ── 右下：校验是工具 ──
    o.append(L(0, 198, 1040, 198, LINE, 1))
    o.append(T(442, 215, '校验是工具，确定性步骤零模型调用', 10.2, T1, 700))
    for i, (big, lab, sub) in enumerate((('4 ms', '装配 + 51 条校验', '304 字段 · 本地实测'),
                                         ('0.4 s', '预处理（解析 + 视图派生）', '264 字段 · 本地实测'))):
        x = 442 + i * 208
        o.append(R(x, 224, 200, 76, GRAY_BG, LINE, rx=8))
        o.append(T(x + 12, 224 + 34, big, 22, BLUE2, 800))
        o.append(T(x + 12, 224 + 52, lab, 7.6, T1, 700))
        o.append(T(x + 12, 224 + 66, sub, 6.9, T3))
    o.append(R(862, 224, 166, 76, '#fff', LINE, rx=8))
    o.append(T(870, 238, '落盘即缓存', 8.2, NAVY, 700))
    o.append(T(870, 252, '算过的不重算', 7.2, T2))
    o.append(T(870, 264, '失败的不全跑', 7.2, T2))
    for j, s in enumerate(('表结构批量读一次，缓存 24 小时', '预检结果交给执行段；质检报错只重跑质检段',
                           '失败恢复原岗位会话，只重跑失败的那条规则', '原命令重发幂等；环境修复后从失败点续跑')):
        o.append(T(442, 322 + j * 16, f'· {s}', 7.3, T2))
    o.append(T(442, 388, '校验器是岗位的工作台工具：会话内自跑，秒级反馈，报错带层级导航。', 7.3, BLUE2, 700))

    # ── 底部：同一个架构的两面 ──
    o.append(L(0, 398, 1040, 398, LINE, 1))
    cx, cw = (0, 208, 608), (200, 392, 432)
    hy, rh = 402, 23                      # 402 + 18 + 3×23 = 489，正好贴到画布底
    for i, h in enumerate(('架构原则 · 同一个架构的两面', '准 · 可验证', '快 · 低成本')):
        o.append(R(cx[i], hy, cw[i], 18, BLUE2, rx=0))
        o.append(T(cx[i] + 10, hy + 12.5, h, 7.8, '#fff', 700))
    rows = (('岗位隔离', '生成岗不自查自己的设计；输入面不含结论级内容', '每个模型只看最小充分的上下文，与资产规模解耦'),
            ('产物即接口', '每个产物都能被工具校验，交接处的偏差查得出', '岗位可并行；执行计划从产物确定性派生'),
            ('校验是工具', '同输入必同结果，可复现，生成者收买不了', '毫秒级完成，不花模型调用'))
    for r, (a, b, c) in enumerate(rows):
        y = hy + 18 + r * rh
        for i, s in enumerate((a, b, c)):
            o.append(R(cx[i], y, cw[i], rh, '#fff' if i else GRAY_BG, LINE, 1, rx=0))
            o.append(T(cx[i] + 10, y + 15, s, 7.8 if i == 0 else 7.3, T1 if i == 0 else T2,
                       700 if i == 0 else None))
    return svg_open('p3') + '\n'.join(o) + '</svg>'


SECTIONS = (
    section(2, '1.1 架构与规程', '1.1 · 设计开发段 / AGENT TEAM',
            '生成、校验、裁决三权分立，<span class="key">失败按规程回环到根因</span>',
            '承接上游的需求与字段映射，交付可测试的数据资产给下游。', page1())
    + section(3, '1.2 外化判定实证', '1.2 · 设计开发段 / VERIFIABLE',
              '模型的语义产出不可判定，分三步变成<span class="key">可判定、可实验</span>的形态',
              '校验者是确定性工具，不是另一个模型；三个岗位在会话内自跑校验，秒级反馈。', page2())
    + section(4, '1.3 架构为什么快', '1.3 · 设计开发段 / EFFICIENCY',
              '准和快，是<span class="key">同一个架构的两面</span>',
              '岗位隔离让每个模型只看最小充分的上下文；产物即接口让岗位能并行；校验是工具，所以不花模型调用。',
              page3()))


def main():
    html = DECK.read_text(encoding='utf-8')
    if BEGIN in html:
        i, j = html.index(BEGIN), html.index(END)
        new = html[:i] + BEGIN + '\n' + SECTIONS + html[j:]
    else:                                              # 首跑：接管脚手架的三个内容页
        i = html.index('<section class="slide" data-label="1.1')
        j = html.index('<section class="slide ending"')
        new = html[:i] + BEGIN + '\n' + SECTIONS + END + '\n\n' + html[j:]
    DECK.write_text(new, encoding='utf-8')
    print(f'已重写 3 个内容页 → {DECK.name}（{len(SECTIONS)} 字符）')


if __name__ == '__main__':
    main()
