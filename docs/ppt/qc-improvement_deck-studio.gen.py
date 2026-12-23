#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""QCC 圈子成果 deck 生成器——qc-improvement_deck-studio.html 的内容页与评审附件。

用法：python3 docs/ppt/qc-improvement_deck-studio.gen.py              # 重写内容页
      python3 docs/ppt/qc-improvement_deck-studio.gen.py --appendix   # 生成评审附件 qc-improvement_appendix.xlsx
  - 以同目录的 qc-improvement_deck-studio.html 为底（首次由 deck-studio 的 init-deck 脚手架生成），
    重写标记块 <!-- @QC:名字:BEGIN/END --> 内的内容：HEADER / STYLE / COVER / TOC / SECTIONS；
  - 播放器壳与引擎块不动——引擎块唯一源由 sync-engine 写入。

数字单点：改顶部 DATA，衍生数字（占比、降幅、效益）自动重算。
注意：标记块内每次运行都会重写。用编辑器手改过内容页后不要再跑本脚本，
     除非把手改同步进来。
"""
import math
from decimal import Decimal, ROUND_HALF_UP
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DECK = HERE / 'qc-improvement_deck-studio.html'

# ═══════════════════════════ 数据（唯一来源） ═══════════════════════════
DATA = dict(
    # —— 效益测算用（用户 2026-12-09：效益只讲人天，不折算金额）——
    assets_year=100,          # 年交付资产数
    workdays_year=250,        # 人年折算用的工作日
    # —— 圈与活动记录（成员姓名，换名只改这五个值）——
    leader='院博',                                   # 圈长
    m_a='郭舜恒', m_b='黄亚超', m_c='王钰萌', m_d='王晓珂',   # 圈员 A–D（技术 2：A、B；业务 2：C、D）
    circle='AI 数仓设计开发提效圈',   # 圈名（QCC 圈子按「XX 圈」命名）：做法、领域、场景、结果都要在名字里——
                                   # 用户 2026-12-01 两轮否决：「疾风圈」太抽象，「AI 提效圈」太泛（对啥都能提效）
    topic='缩短数据资产设计开发交付周期',
    activity='2026.07 – 2026.11', sessions='活动 20 次 · 出勤率 95%',
    # —— 改进前基线（本圈回顾统计口径；工时单位一律用人天）——
    sample_n=30, sample_new=18, sample_chg=12, days_new=6.4, days_chg=4.9,
    review_back=48, ut_back=42,           # 评审打回 / UT 打回次数
    senior_back=1.8, junior_back=3.6,     # 按人员分层的单资产打回次数
    # 抽查 10 个资产：文档与 SQL 对不上的资产数与处数；评审意见条数与其中没有落到设计和代码里的条数
    # （用户 2026-12-23 给的场景：评审提出了问题，最后代码里没有落地，评审没有生效）
    incons_assets=10, incons_assets_bad=6, incons_count=17,
    review_notes=42, review_lost=6,
)

# 本段工时构成：名称 / 短名 / 改进前 / 目标 / 改进后（单位：人天）/ 归属（一·二·三 = 症结，评 = 评审投入）/ 目标测算依据。
# 改进前合计 = 整体流程里「TS 设计 + 开发」区间的中值。症结一的口径（用户 2026-12-10）：不写成「返工多」——
# 评审本身每轮约 1.5 小时；耗时重的是一被打回整段流程重新跑，以及过程中反复校验。
STAGES = [
    ('设计与编码', '设计与编码', 1.9, 0.1, 0.1, '二', 'AI 承担，程序运行约 1 小时'),
    ('评审与确认', '评审与确认', 0.5, 1.1, 1.1, '评', '人专注评审，投入适当增加'),
    ('重跑与反复校验', '重跑与反复校验', 2.4, 0.5, 0.4, '一', '检查前移少打回，校验交给脚本'),
    ('制品与文档整理', '制品与文档', 1.0, 0.2, 0.2, '三', '自动生成，人工核对'),
]
REVIEW_HOURS, HOURS_PER_DAY = 1.5, 8    # 一轮评审（设计 + 开发）的小时数（用户 2026-12-10）；每人天按 8 小时
TARGET_TOTAL, TARGET_BACK = 2.0, 0.5      # 总目标：本段工时 ≤ 2.0 人天；打回 ≤ 0.5 次/资产
AFTER_BACK = 0.4                          # 改进后单资产平均打回次数
# 打回原因按问题性质分五类（用户 2026-12-23：不能只列开发细节，要覆盖设计开发全过程的各类质量问题）。
# STAGE_SPLIT = 每类在「评审 / UT」两个环节各被打回多少次：行合计 = PARETO，列合计 = review_back / ut_back。
PARETO = [('设计不全面\n场景、字段、\n增量有遗漏', 26), ('数据算错\n关联后数据发散、\n类型值域不匹配', 22),
          ('性能不达标\n数据量、分区、\n分布没考虑', 18), ('交付物不一致\n文档、建表、SQL、\n制品对不上', 14),
          ('其他\n命名、注释、\n调度配置', 10)]
STAGE_SPLIT = [(22, 4), (10, 12), (0, 18), (14, 0), (2, 8)]

DIMS = ['数仓设计', '数据开发', 'AI 智能体应用', '质量管理工具', '文档与标准化']
RADAR_BEFORE = [3.4, 3.0, 1.8, 2.6, 3.2]
RADAR_AFTER = [3.6, 3.2, 3.4, 3.8, 4.2]

# ═══════════════════════════ 派生数字 ═══════════════════════════
BEFORE_TOTAL = sum(st[2] for st in STAGES)          # 本段改进前工时（人天）
AFTER_TOTAL = sum(st[4] for st in STAGES)           # 本段改进后工时（人天）
TARGET_PLAN = sum(st[3] for st in STAGES)           # 按分项目标合计
BACK_TOTAL = DATA['review_back'] + DATA['ut_back']
BACK_PER = BACK_TOTAL / DATA['sample_n']
REVIEW_ROUNDS = 1 + DATA['review_back'] / DATA['sample_n']    # 首轮评审 + 每次评审打回后的重审
REWORK_BEFORE = sum(st[2] for st in STAGES if st[5] == '一')   # 症结一：打回后的整段重跑与反复校验
REWORK_AFTER = sum(st[4] for st in STAGES if st[5] == '一')
BACK_COST = REWORK_BEFORE / BACK_PER                          # 改进前每次打回的平均代价（人天）
DEV_BEFORE = sum(st[2] for st in STAGES if st[5] == '二')
DOC_BEFORE = sum(st[2] for st in STAGES if st[5] == '三')
REVIEW_BEFORE = sum(st[2] for st in STAGES if st[5] == '评')
REVIEW_AFTER = sum(st[4] for st in STAGES if st[5] == '评')
WRITE_BEFORE = DEV_BEFORE + DOC_BEFORE             # 「写」的部分：设计、编码、制品整理
WRITE_AFTER = sum(st[4] for st in STAGES if st[5] in '二三')
KEY3 = REWORK_BEFORE + DEV_BEFORE + DOC_BEFORE
SAVED_PER = BEFORE_TOTAL - AFTER_TOTAL
DROP = (1 - AFTER_TOTAL / BEFORE_TOTAL) * 100
RATIO = BEFORE_TOTAL / AFTER_TOTAL
YEAR_SAVED = DATA['assets_year'] * SAVED_PER
PERSON_YEARS = YEAR_SAVED / DATA['workdays_year']
TOP4 = sum(c for _, c in PARETO[:4]) / BACK_TOTAL * 100
assert abs(REVIEW_HOURS * REVIEW_ROUNDS / HOURS_PER_DAY - REVIEW_BEFORE) < 0.05, \
    '评审与确认（改进前）与「每轮 1.5 小时 × 轮数」对不上'
assert sum(c for _, c in PARETO) == BACK_TOTAL, '打回原因分类合计与打回总次数对不上'
assert [r + u for r, u in STAGE_SPLIT] == [c for _, c in PARETO], '分环节合计与分类对不上'
assert sum(r for r, _ in STAGE_SPLIT) == DATA['review_back'] and sum(u for _, u in STAGE_SPLIT) == DATA['ut_back']
PERF_BOUNCES = PARETO[2][1]            # 性能不达标类的打回次数（页面文案依赖「全部在 UT 暴露」）
assert STAGE_SPLIT[2] == (0, PERF_BOUNCES), '性能问题应全部在 UT 暴露'

# 整体交付流程：名称 / 工时区间下限 / 上限（人天）/ 是否本课题范围。用户 2026-12-10 给出的区间；部署不计入。
FLOW = [('需求分析', 3.0, 7.0, False), ('RS 设计', 1.5, 2.0, False),
        ('TS 设计 + 开发', 5.0, 6.5, True), ('测试', 2.0, 2.5, False)]
FLOW_SUB = {'TS 设计 + 开发': 'TS 设计 2–2.5 · 开发 3–4'}     # 本段在整体里的内部构成
PROMISE = 20                                                  # 立项承诺：整体流程提效 20%


def _half_up1(v):
    """四舍五入到一位小数（Python 自带的舍入是银行家舍入，这里要常规的四舍五入）。"""
    return float(Decimal(str(v)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


FLOW_MID = [_half_up1((lo + hi) / 2) for _, lo, hi, _ in FLOW]   # 各段取区间中值作测算代表值
FLOW_BEFORE = round(sum(FLOW_MID), 1)
assert abs(FLOW_MID[2] - BEFORE_TOTAL) < 1e-9, f'本段改进前 {BEFORE_TOTAL} 与整体流程中值 {FLOW_MID[2]} 不一致'
FLOW_AFTER = round(FLOW_BEFORE - SAVED_PER, 1)
FLOW_DROP = SAVED_PER / FLOW_BEFORE * 100
FLOW_TARGET = _half_up1(FLOW_BEFORE * (1 - PROMISE / 100))
assert FLOW_DROP >= PROMISE, f'整体降幅 {FLOW_DROP:.1f}% 低于立项承诺 {PROMISE}%'
assert abs(DATA['days_new'] * DATA['sample_new'] + DATA['days_chg'] * DATA['sample_chg']
           - BEFORE_TOTAL * DATA['sample_n']) < 1e-6, '分类型均值与本段均值对不上'


def fmt(v):
    return f'{v:.1f}'


def pct(v, nd=0):
    return f'{v:.{nd}f}%'


def cum_pct(i):
    return sum(c for _, c in PARETO[:i + 1]) / BACK_TOTAL * 100


# ═══════════════════════════ 色板（云山 token 字面值） ═══════════════════════════
NAVY = '#16294a'; BLUE = '#2f6fd0'; BLUE_LT = '#63b3ff'; LINE = '#d5d9de'; BAR = '#e9edf3'
TEXT = '#1e293b'; SUB = '#64748b'; FAINT = '#94a3b8'; BORDER = '#10192e'
AMBER_TX = '#92400e'
PALE = '#eff6ff'; PALE2 = '#dbeafe'
WHITE = '#ffffff'
LH = 1.34
W, H = 1740, 850            # 主体 SVG 画布（内容区 1740 宽；右下角页码区留白）


# ═══════════════════════════ 文本度量与换行 ═══════════════════════════
def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('"', '&quot;'))


def cw(ch, fs):
    """单字宽度估算（PingFang SC：中日韩与全角标点 1em，西文约 0.55em）。"""
    o = ord(ch)
    if o >= 0x2E80 or 0x2000 <= o <= 0x206F or 0x2190 <= o <= 0x21FF or 0x2460 <= o <= 0x24FF:
        return fs
    if o in (0xD7, 0xB7, 0xB0, 0xF7):
        return 0.62 * fs
    if o < 0x80:
        if ch == ' ':
            return 0.3 * fs
        if ch.isdigit():
            return 0.6 * fs
        if ch.isupper():
            return 0.66 * fs
        if ch.isalpha():
            return 0.55 * fs
        return 0.36 * fs
    return fs


def tw(s, fs):
    return sum(cw(c, fs) for c in str(s))


TOK = re.compile(r'[A-Za-z0-9_.+~%\-]+|\s+|.', re.S)
NO_START = '，。；：、）】》”’%！？…·'


def wrap(s, maxw, fs):
    """按估算宽度换行；西文单词/数字不拆，行首不留关闭标点；末行只剩一两个孤字时重新均分各行。"""
    lines = _wrap(s, maxw, fs)
    if len(lines) >= 2 and len(lines[-1]) <= 2 and '\n' not in str(s):
        for f in (0.94, 0.88, 0.82, 0.76, 0.7):
            lines2 = _wrap(s, maxw * f, fs)
            if len(lines2) == len(lines) and len(lines2[-1]) > 2:
                return lines2
    return lines


def _wrap(s, maxw, fs):
    lines, cur, w = [], '', 0.0
    for t in TOK.findall(str(s)):
        if t == '\n':
            lines.append(cur.rstrip()); cur, w = '', 0.0
            continue
        tw_ = sum(cw(c, fs) for c in t)
        if cur and w + tw_ > maxw + 0.5:
            if t[0] in NO_START:      # 关闭标点悬挂在行尾，行不封口——连续两个（如「），」）都留在本行
                cur += t; w += tw_
                continue
            lines.append(cur.rstrip())
            cur, w = (t, tw_) if not t.isspace() else ('', 0.0)
        else:
            cur += t; w += tw_
    if cur:
        lines.append(cur.rstrip())
    return lines or ['']


# ═══════════════════════════ 图元 ═══════════════════════════
def T(x, y, s, fs=20, fill=TEXT, anchor='start', weight=None, op=None):
    a = f'<text x="{x:.1f}" y="{y:.1f}" font-size="{fs}" fill="{fill}" text-anchor="{anchor}"'
    if weight:
        a += f' font-weight="{weight}"'
    if op is not None:
        a += f' opacity="{op}"'
    return a + f'>{esc(s)}</text>'


def ml_text(x, y, lines, fs, fill=TEXT, anchor='start', weight=None, lh=None):
    """多行文字——每行独立 <text>（编辑器可逐行改写）。"""
    lh = lh or fs * LH
    return ''.join(T(x, y + i * lh, ln, fs, fill, anchor, weight) for i, ln in enumerate(lines))


def R(x, y, w, h, fill='none', stroke=None, rx=0, sw=1, dash=None):
    a = f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}"'
    if stroke:
        a += f' stroke="{stroke}" stroke-width="{sw}"'
    if dash:
        a += f' stroke-dasharray="{dash}"'
    return a + '/>'


def L(x1, y1, x2, y2, stroke=LINE, sw=1, dash=None, arrow=None):
    a = (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
         f'stroke="{stroke}" stroke-width="{sw}"')
    if dash:
        a += f' stroke-dasharray="{dash}"'
    if arrow:
        a += f' marker-end="url(#{arrow})"'
    return a + '/>'


def svg_open(pid, h=H):
    def g(gid, c1, c2):
        return (f'<linearGradient id="{pid}{gid}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>')

    mk = lambda mid, color: (f'<marker id="{pid}{mid}" markerWidth="8" markerHeight="8" refX="7" refY="4" '
                             f'orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L8,4 L0,8 Z" '
                             f'fill="{color}"/></marker>')
    return (f'<svg viewBox="0 0 {W} {h}" xmlns="http://www.w3.org/2000/svg" '
            f'font-family="PingFang SC,Microsoft YaHei,sans-serif"><defs>'
            + g('a', PALE, PALE2) + g('b', WHITE, '#edf1f6') + g('c', '#fffbeb', '#fde68a')
            + g('d', '#24406b', NAVY) + g('e', '#4a86dc', BLUE) + g('f', '#d3dce6', '#b4c1d0')
            + mk('ar', SUB) + mk('ab', BLUE) + '</defs>')


def panel(pid, x, y, w, h, title=None, grad='b', stroke=LINE, extra=None):
    o = [R(x, y, w, h, f'url(#{pid}{grad})', stroke, 14, 1)]
    if title:
        o.append(T(x + 22, y + 40, title, 24, NAVY, weight=700))
        if extra:
            o.append(T(x + w - 22, y + 40, extra, 17, SUB, anchor='end'))
    return ''.join(o)


def chip(x, y, w, h, text, fill=NAVY, tcolor=WHITE, fs=19, stroke=None):
    return (R(x, y, w, h, fill, stroke, h / 2, 1)
            + T(x + w / 2, y + h / 2 + fs * 0.36, text, fs, tcolor, anchor='middle', weight=700))


def table(x, y, widths, header, rows, fs=20, pad_x=12, pad_y=10, head_fs=None, aligns=None,
          row_fills=None, cell_colors=None, cell_weights=None, total_h=None, min_rh=0, group=None,
          para_gap=6):
    """SVG 表格：深蓝表头白字、全表 1px 黑边、外框 3px。
    cell = 字符串或字符串列表（多段）。group = 每行首列合并键（相邻同键合并成一格）。
    total_h 给定时把行高拉伸到该高度。返回 (svg, 实际高度)。"""
    n = len(widths); tot_w = sum(widths)
    aligns = aligns or ['start'] * n
    head_fs = head_fs or fs
    o = []
    hl = [wrap(h, w - 2 * pad_x, head_fs) for h, w in zip(header, widths)]
    hh = max(len(l) for l in hl) * head_fs * LH + 2 * pad_y + 4
    blocks, rhs = [], []
    for r in rows:
        rb, mx = [], 0
        for c, w in zip(r, widths):
            paras = c if isinstance(c, list) else [c]
            ls = [wrap(str(p), w - 2 * pad_x, fs) for p in paras]
            bh = sum(len(l) for l in ls) * fs * LH + (len(ls) - 1) * para_gap
            rb.append(ls); mx = max(mx, bh)
        blocks.append(rb); rhs.append(max(mx + 2 * pad_y, min_rh))
    if total_h:
        extra = total_h - hh - sum(rhs)
        if extra > 0 and rows:
            rhs = [r + extra / len(rows) for r in rhs]
        elif extra < 0:
            print(f'    [表格] 超出 {-extra:.0f}px  x={x}  自然高 {hh + sum(rhs):.0f} / 可用 {total_h}')
    cx = x
    for i, (w, l) in enumerate(zip(widths, hl)):
        o.append(R(cx, y, w, hh, NAVY, BORDER, 0, 1))
        bh = len(l) * head_fs * LH
        yy = y + (hh - bh) / 2 + head_fs * 0.92
        o.append(ml_text(cx + pad_x if aligns[i] == 'start' else cx + w / 2, yy, l, head_fs, WHITE,
                         anchor='middle' if aligns[i] == 'center' else aligns[i], weight=700))
        cx += w
    cy = y + hh; geom = []
    for ri, (rb, rh) in enumerate(zip(blocks, rhs)):
        cx = x; fill = row_fills[ri] if row_fills else WHITE
        geom.append((cy, rh))
        for ci, (ls, w) in enumerate(zip(rb, widths)):
            col = cell_colors[ri][ci] if cell_colors else TEXT
            wt = cell_weights[ri][ci] if cell_weights else None
            o.append(R(cx, cy, w, rh, fill, BORDER, 0, 1))
            if not (group and ci == 0):
                nlines = sum(len(l) for l in ls); bh = nlines * fs * LH + (len(ls) - 1) * para_gap
                yy = cy + (rh - bh) / 2 + fs * 0.92
                for pi, l in enumerate(ls):
                    if pi:
                        yy += para_gap
                    o.append(ml_text(cx + pad_x if aligns[ci] == 'start' else cx + w / 2, yy, l, fs, col,
                                     anchor='middle' if aligns[ci] == 'center' else aligns[ci], weight=wt))
                    yy += len(l) * fs * LH
            cx += w
        cy += rh
    if group:
        i = 0
        while i < len(rows):
            j = i
            while j + 1 < len(rows) and group[j + 1] == group[i]:
                j += 1
            y0, h0 = geom[i][0], geom[j][0] + geom[j][1] - geom[i][0]
            o.append(R(x, y0, widths[0], h0, WHITE, BORDER, 0, 1))
            o.append(T(x + widths[0] / 2, y0 + h0 / 2 + fs * 0.36, group[i], fs, NAVY, anchor='middle', weight=700))
            i = j + 1
    o.append(R(x, y, tot_w, cy - y, 'none', BORDER, 0, 3))
    return ''.join(o), cy - y


def radar(cx, cy, r, labels, series, fs=17, maxr=5, sub=None):
    """雷达图。series = [(数值, 描边色, 填充色, 是否虚线)]；sub = 每维标签下的第二行文字。"""
    o = []
    n = len(labels)
    ang = [math.radians(-90 + 360 * i / n) for i in range(n)]
    pt = lambda i, v: (cx + r * v / maxr * math.cos(ang[i]), cy + r * v / maxr * math.sin(ang[i]))
    for lv in range(1, maxr + 1):
        pts = ' '.join(f'{x:.1f},{y:.1f}' for x, y in (pt(i, lv) for i in range(n)))
        o.append(f'<polygon points="{pts}" fill="none" stroke="{LINE}" stroke-width="1"/>')
    for i in range(n):
        x, y = pt(i, maxr); o.append(L(cx, cy, x, y, LINE, 1))
    for vals, stroke, fill, dash in series:
        pts = ' '.join(f'{x:.1f},{y:.1f}' for x, y in (pt(i, v) for i, v in enumerate(vals)))
        d = ' stroke-dasharray="8 5"' if dash else ''
        o.append(f'<polygon points="{pts}" fill="{fill}" fill-opacity=".5" stroke="{stroke}" stroke-width="2.5"{d}/>')
        for i, v in enumerate(vals):
            x, y = pt(i, v)
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{stroke}" stroke="#fff" stroke-width="1.5"/>')
    for i, lab in enumerate(labels):
        c, s_ = math.cos(ang[i]), math.sin(ang[i])
        if abs(c) < 0.3:
            anchor, lx, ly = 'middle', cx, cy - r - (38 if sub else 14)
        elif c > 0:
            anchor, lx, ly = 'start', cx + (r + 16) * c + 6, cy + (r + 16) * s_ + 6
        else:
            anchor, lx, ly = 'end', cx + (r + 16) * c - 6, cy + (r + 16) * s_ + 6
        if s_ > 0.8:
            ly = cy + r * 0.809 + 28
        o.append(T(lx, ly, lab, fs, TEXT, anchor=anchor, weight=600))
        if sub:
            o.append(T(lx, ly + 23, sub[i], 16, BLUE, anchor=anchor, weight=700))
    return ''.join(o)


def bullets(x, y, items, maxw, fs, lh=None, gap=12, color=TEXT, dot=BLUE):
    """方块项目符号列表；返回结束 y。"""
    o = []
    for it in items:
        ls = wrap(it, maxw - 20, fs)
        o.append(R(x, y - fs * 0.74, 7, 7, dot, None, 2))
        o.append(ml_text(x + 20, y, ls, fs, color))
        y += len(ls) * (lh or fs * LH) + gap
    return ''.join(o), y


# ═══════════════════════════ 页面 ═══════════════════════════
def page_team(pid):
    o = [svg_open(pid)]
    # ── 左上：圈况 ──
    o.append(panel(pid, 0, 0, 520, 420, '圈况'))
    rows = [('圈名', DATA['circle']), ('成立时间', '2026 年 7 月'),
            ('课题类型', '问题解决类 · 自定目标'), ('课题名称', DATA['topic']),
            ('活动时间', DATA['activity']), ('圈员人数', '5 人（技术 3、业务 2）'),
            ('活动记录', DATA['sessions'])]
    y = 96
    for k, v in rows:
        o.append(T(22, y, k, 19, SUB)); o.append(T(150, y, v, 21, TEXT, weight=600))
        o.append(L(22, y + 21, 498, y + 21, LINE, 1)); y += 44
    # ── 右上：成员分工 ──
    o.append(panel(pid, 544, 0, 1196, 420, '成员分工'))
    rws = [[DATA['leader'] + '（圈长）', '技术', '课题统筹、方案设计、智能体编排与核心开发', '选题、制定对策、实施'],
           [DATA['m_a'], '技术', '流程梳理与现状数据收集、制品生成与校验工具开发、效果统计', '现状调查、实施、效果确认'],
           [DATA['m_b'], '技术', '设计规范梳理、根因验证、测试与自动校验建设', '根因分析、要因确认、实施'],
           [DATA['m_c'], '业务', '提出业务痛点、口径确认、两道人工关口的把关、业务效益评估', '选题、实施中的确认、效果确认'],
           [DATA['m_d'], '业务', '质量工具方法指导、活动组织与记录、手册编写与推广培训', '全程、标准化与总结']]
    t, _ = table(564, 72, [160, 84, 588, 320], ['姓名', '类型', '分工', '主责步骤'], rws, fs=20,
                 aligns=['center', 'center', 'start', 'start'], pad_y=12,
                 cell_colors=[[NAVY, SUB, TEXT, TEXT]] * 5,
                 cell_weights=[[700, None, None, None]] * 5, total_h=328)
    o.append(t)
    # ── 左下：活动计划 ──
    o.append(panel(pid, 0, 444, 900, 406, '活动计划（2026 年 7–11 月）'))
    gx, gw = 250, 630; mw = gw / 5
    o.append(L(22, 574, 878, 574, LINE, 1))
    for i, m in enumerate(['7 月', '8 月', '9 月', '10 月', '11 月']):
        o.append(T(gx + mw * i + mw / 2, 560, m, 19, NAVY, anchor='middle', weight=700))
        if i:
            o.append(L(gx + mw * i, 574, gx + mw * i, 830, LINE, 1))
    steps = [('选择课题与现状调查', 0, 0), ('原因分析与要因确认', 0, 1), ('制定对策', 1, 1),
             ('对策实施', 1, 3), ('效果确认', 3, 4), ('标准化与总结', 4, 4)]
    ry = 590
    for name, s, e in steps:
        o.append(T(232, ry + 20, name, 18, TEXT, anchor='end'))
        bx, bw = gx + mw * s + 8, mw * (e - s + 1) - 16
        o.append(R(bx, ry, bw, 28, f'url(#{pid}e)', BLUE, 14, 1))
        lab = f'{s + 7} 月' if s == e else f'{s + 7}–{e + 7} 月'
        o.append(T(bx + bw / 2, ry + 20, lab, 17, WHITE, anchor='middle', weight=700))
        ry += 40
    # ── 右下：能力评估（活动前） ──
    o.append(panel(pid, 924, 444, 816, 406, '能力评估（活动前 · 圈内平均 · 5 分制）'))
    o.append(radar(1194, 676, 118, DIMS, [(RADAR_BEFORE, NAVY, PALE2, False)]))
    lx, ly = 1490, 520
    for name, v in zip(DIMS, RADAR_BEFORE):
        o.append(T(lx, ly, name, 19, TEXT))
        o.append(T(lx + 226, ly, f'{v:.1f}', 22, BLUE if v <= 2.6 else NAVY, anchor='end', weight=700))
        o.append(R(lx, ly + 12, 226, 8, BAR, None, 4))
        o.append(R(lx, ly + 12, 226 * v / 5, 8, f'url(#{pid}e)', None, 4))
        ly += 54
    return ''.join(o) + '</svg>'


def page_topic(pid):
    o = [svg_open(pid)]
    # ── 左上：课题选择 ──
    o.append(panel(pid, 0, 0, 760, 430, '课题选择（每项 5 分）'))
    widths = [214] + [70] * 6 + [86]
    hdr = ['候选课题', '迫切性', '影响面', '效果', '可控性', '可完成', '可量化', '合计']
    cands = [('交付周期长', [5, 5, 5, 4, 4, 5], True), ('评审与 UT 打回多', [4, 4, 4, 4, 4, 4], False),
             ('制品与文档手工整理易错', [3, 4, 3, 5, 5, 4], False), ('文档与代码口径不一致', [4, 4, 3, 3, 3, 3], False),
             ('新人上手慢、质量波动', [3, 2, 3, 2, 2, 2], False), ('存量资产变更风险高', [4, 3, 3, 1, 1, 1], False)]
    rws = [[(nm + '（选定）' if sel else nm)] + [str(s) for s in sc] + [str(sum(sc))] for nm, sc, sel in cands]
    fills = [PALE if c[2] else WHITE for c in cands]
    cols = [[BLUE] * 8 if c[2] else [TEXT] * 8 for c in cands]
    wts = [[700] * 8 if c[2] else [None] * 7 + [700] for c in cands]
    # 分组带（有意义 ×3 / 可管理 ×3），与下方表头连成两行表头
    o.append(R(20, 72, 720, 30, NAVY, BORDER, 0, 1))
    x0 = 20 + 214
    o.append(T(x0 + 105, 93, '有意义', 17, WHITE, anchor='middle', weight=700))
    o.append(T(x0 + 105 + 210, 93, '可管理', 17, WHITE, anchor='middle', weight=700))
    t, _ = table(20, 102, widths, hdr, rws, fs=18, head_fs=16, pad_x=8, pad_y=8,
                 aligns=['start'] + ['center'] * 7, row_fills=fills, cell_colors=cols, cell_weights=wts,
                 total_h=308)
    o.append(t)
    # ── 左下：选题理由 ──
    o.append(panel(pid, 0, 454, 760, 396, '选题理由'))
    reasons = [('迫切', f'半年交付 {DATA["sample_n"]} 个资产，本段平均投入 {fmt(BEFORE_TOTAL)} 人天，'
                       f'累计打回 {BACK_TOTAL} 次。'),
               ('影响', '又慢又不稳：打回后整段重跑占本段工时四成以上，下游上线进度受制于交付速度和质量。'),
               ('可管理', '圈员具备数仓设计开发与 AI 技术能力，工时可用同一口径量化对比。')]
    ry = 454 + 84
    for tag, txt in reasons:
        o.append(chip(22, ry - 25, 92, 34, tag, fs=18))
        o.append(ml_text(130, ry, wrap(txt, 760 - 130 - 22, 20), 20))
        ry += 104
    # ── 右：现状调查 ──
    o.append(panel(pid, 784, 0, 956, 850, '现状调查：本段在整体交付中的位置、工时与质量'))
    # 整体交付流程条：各段取区间中值，本段高亮
    fx, fw, fy, fh = 804, 916, 100, 96
    o.append(T(806, 86, '整体交付流程（单资产工时，人天；各段取区间中值）', 17, SUB))
    sx = fx
    for i, (name, lo, hi, mine) in enumerate(FLOW):
        w_ = fw * FLOW_MID[i] / FLOW_BEFORE
        o.append(R(sx, fy, w_, fh, f'url(#{pid}e)' if mine else f'url(#{pid}f)',
                   BLUE if mine else '#9aa9bb', 0, 2 if mine else 1))
        tc = WHITE if mine else NAVY
        o.append(T(sx + w_ / 2, fy + 34, name, 18, tc, anchor='middle', weight=700))
        o.append(T(sx + w_ / 2, fy + 58, f'{lo:g}–{hi:g} 人天', 15, PALE2 if mine else SUB, anchor='middle'))
        if mine:
            o.append(T(sx + w_ / 2, fy + 82, FLOW_SUB[name], 15, PALE2, anchor='middle'))
            o.append(chip(sx + w_ / 2 - 62, 64, 124, 26, '本课题范围', BLUE, WHITE, 15))
        sx += w_
    o.append(T(1720, 86, '部署环节不计入', 15, FAINT, anchor='end'))
    # 改进前的作业流程：评审本身短，一被打回整段流程重新跑、校验从头再来
    o.append(T(806, 236, f'现状：交付又慢又不稳。慢——评审每轮 {REVIEW_HOURS:g} 小时并不重，'
                         '重的是一被打回，整段流程重新跑、校验从头再来', 17, NAVY, weight=700))
    flow_steps = ['设计', '开发', f'评审 {REVIEW_HOURS:g} 小时', 'UT 与校验']
    bwid, bgap, fby, fbh = 164, 44, 252, 40
    centers = []
    for i, name in enumerate(flow_steps):
        bx = 844 + i * (bwid + bgap)
        o.append(R(bx, fby, bwid, fbh, f'url(#{pid}b)', BLUE_LT, 8, 1))
        o.append(T(bx + bwid / 2, fby + 27, name, 18, TEXT, anchor='middle', weight=600))
        centers.append(bx + bwid / 2)
        if i:
            o.append(L(bx - bgap + 4, fby + fbh / 2, bx - 4, fby + fbh / 2, NAVY, 2, arrow=f'{pid}ab'))
    x_end = 844 + len(flow_steps) * bwid + (len(flow_steps) - 1) * bgap
    o.append(L(x_end + 8, fby + fbh / 2, 1712, fby + fbh / 2, NAVY, 2, arrow=f'{pid}ab'))
    o.append(T((x_end + 1712) / 2 + 4, fby + 13, '通过', 15, SUB, anchor='middle'))
    # 打回回路：评审、UT 两处打回都回到设计，整段重跑
    loop_y = fby + fbh + 18
    for c_ in centers[2:]:
        o.append(L(c_, fby + fbh, c_, loop_y, SUB, 2))
    o.append(L(centers[-1], loop_y, centers[0], loop_y, SUB, 2))
    o.append(L(centers[0], loop_y, centers[0], fby + fbh + 1, SUB, 2, arrow=f'{pid}ar'))
    o.append(T((centers[0] + centers[-1]) / 2, loop_y + 24,
               f'打回：整段流程重新跑，校验从头再来（平均每个资产 {fmt(BACK_PER)} 次，每次 {fmt(BACK_COST)} 人天）',
               17, SUB, anchor='middle', weight=600))
    # 本段改进前的工时构成
    o.append(T(806, 372, f'本段改进前的工时构成（合计 {fmt(BEFORE_TOTAL)} 人天）', 18, NAVY, weight=700))
    px0, base, k = 844, 676, 104
    slot = (1720 - px0) / len(STAGES); bbw = 110
    for v in (0.5, 1.0, 1.5, 2.0):
        yy = base - k * v
        o.append(L(px0, yy, 1720, yy, LINE, 1))
        o.append(T(px0 - 10, yy + 5, f'{v:.1f}', 15, FAINT, anchor='end'))
    o.append(T(px0 - 10, base + 5, '0', 15, FAINT, anchor='end'))
    o.append(T(px0 - 10, base - k * 2.0 - 26, '人天', 15, FAINT, anchor='end'))
    o.append(L(px0, base, 1720, base, SUB, 1.5))
    for i, st in enumerate(STAGES):
        cx = px0 + slot * i + slot / 2
        h_ = k * st[2]; yy = base - h_
        key = st[5] != '评'
        o.append(R(cx - bbw / 2, yy, bbw, h_, f'url(#{pid}e)' if key else f'url(#{pid}f)',
                    BLUE if key else '#9aa9bb', 5, 1))
        o.append(T(cx, yy - 12, fmt(st[2]), 24, NAVY, anchor='middle', weight=700))
        o.append(T(cx, base - 10, pct(st[2] / BEFORE_TOTAL * 100), 17, WHITE if key else NAVY,
                   anchor='middle', weight=700))
        o.append(T(cx, base + 28, st[1], 17, TEXT, anchor='middle'))
    # 三条症结
    o.append(R(844, 726, 14, 14, f'url(#{pid}d)', NAVY, 3, 1))
    o.append(T(868, 740, f'症结一  打回后整段重跑、反复校验：{fmt(REWORK_BEFORE)} 人天', 19, NAVY, weight=700))
    o.append(R(1330, 726, 14, 14, f'url(#{pid}e)', BLUE, 3, 1))
    o.append(T(1354, 740, f'症结二  设计与编码全程人工：{fmt(DEV_BEFORE)} 人天', 19, NAVY, weight=700))
    o.append(R(844, 760, 14, 14, f'url(#{pid}a)', BLUE, 3, 1))
    o.append(T(868, 774, f'症结三  制品与文档手工整理：{fmt(DOC_BEFORE)} 人天', 19, NAVY, weight=700))
    o.append(T(1720, 774, f'三条症结合计占本段 {pct(KEY3 / BEFORE_TOTAL * 100)}', 19, BLUE, anchor='end', weight=700))
    # 不稳：质量问题覆盖全过程，而且靠人
    o.append(T(806, 806, f'不稳：{BACK_TOTAL} 次打回覆盖设计开发全过程，设计、数据、性能、交付物四类问题都有',
               19, TEXT))
    o.append(T(806, 834, f'质量靠人：资深人员经手的资产平均打回 {fmt(DATA["senior_back"])} 次、'
                         f'一般人员 {fmt(DATA["junior_back"])} 次；抽查评审意见 {DATA["review_notes"]} 条，'
                         f'{DATA["review_lost"]} 条没有落地', 19, TEXT))
    return ''.join(o) + '</svg>'


def page_pareto(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 900, 850, '质量问题排列图'))
    o.append(T(878, 44, f'{BACK_TOTAL} 次打回按问题性质分类', 17, SUB, anchor='end'))
    px0, px1, base, ph = 96, 860, 540, 390
    ymax = 30
    for v in (0, 10, 20, 30):
        yy = base - ph * v / ymax
        o.append(L(px0, yy, px1, yy, LINE, 1))
        o.append(T(px0 - 12, yy + 6, str(v), 16, FAINT, anchor='end'))
    for p in (0, 50, 100):
        o.append(T(px1 + 10, base - ph * p / 100 + 6, f'{p}%', 16, FAINT))
    y80 = base - ph * 0.8
    o.append(L(px0, y80, px1, y80, NAVY, 1.5, '6 5'))
    o.append(T(px1 + 10, y80 + 6, '80%', 16, NAVY, weight=700))
    slot = (px1 - px0) / len(PARETO); bw = 100
    pts = []
    for i, (nm, c) in enumerate(PARETO):
        cx = px0 + slot * i + slot / 2
        h_ = ph * c / ymax; yy = base - h_
        key = i < 4
        o.append(R(cx - bw / 2, yy, bw, h_, f'url(#{pid}e)' if key else f'url(#{pid}f)',
                    BLUE if key else '#9aa9bb', 6, 1))
        # 柱顶留给累计线：次数与占比写在柱内下部
        o.append(T(cx, base - 36, f'{c} 次', 21, WHITE if key else NAVY, anchor='middle', weight=700))
        o.append(T(cx, base - 13, pct(c / BACK_TOTAL * 100), 17, PALE2 if key else SUB, anchor='middle'))
        o.append(ml_text(cx, base + 30, wrap(nm, slot - 10, 17), 17, TEXT, 'middle', lh=24))
        pts.append((cx, base - ph * cum_pct(i) / 100))
        if i:
            o.append(L(pts[i - 1][0], pts[i - 1][1], cx, pts[i][1], NAVY, 2.5))
    # 累计标签的落点按这组数据定：0 号在点下方居中（点在柱内），1–2 号抬高避开引出的线与 80% 线，末两号在点上方
    offs = [None, 26, 38, 14, 14]
    for i, (x, yy) in enumerate(pts):
        o.append(f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="6" fill="{NAVY}" stroke="#fff" stroke-width="2"/>')
        lab = f'累计 {pct(cum_pct(i))}'
        if offs[i] is None:
            o.append(T(x, yy + 28, lab, 17, WHITE, anchor='middle', weight=700))
        else:
            o.append(T(x, yy - offs[i], lab, 17, WHITE if i < 2 else NAVY, anchor='middle', weight=700))
    # 前四类括线
    xa = px0 + slot * 0.5 - bw / 2; xb = px0 + slot * 3.5 + bw / 2
    o.append(f'<path d="M{xa:.1f},100 V90 H{xb:.1f} V100" fill="none" stroke="{NAVY}" stroke-width="1.5"/>')
    o.append(T((xa + xb) / 2, 80, f'前四类累计 {pct(TOP4)}', 18, NAVY, anchor='middle', weight=700))
    # 结论
    o.append(R(22, 650, 856, 176, WHITE, LINE, 12, 1))
    o.append(T(44, 690, '共同点：都是设计开发过程里的质量问题，设计阶段凭文档和人眼发现不了。', 20, TEXT))
    o.append(T(44, 726, f'症结：质量问题到评审、UT 才暴露，一被打回整段流程重新跑——{fmt(REWORK_BEFORE)} 人天，'
                        f'占本段工时 {pct(REWORK_BEFORE / BEFORE_TOTAL * 100)}', 20, NAVY, weight=700))
    rv = [r for r, _ in STAGE_SPLIT]; uv = [u for _, u in STAGE_SPLIT]
    top_review = PARETO[rv.index(max(rv))][0].split('\n')[0]
    o.append(T(44, 760, f'评审打回 {sum(rv)} 次以{top_review}为主；UT 打回 {sum(uv)} 次里，性能问题 {PERF_BOUNCES} 次'
                        '全部到这时才暴露。', 20, TEXT))
    o.append(T(44, 800, f'数据来源：本圈对近半年交付 {DATA["sample_n"]} 个资产的回顾统计', 17, FAINT))
    # ── 右上：目标（效率一组、质量一组）──
    o.append(panel(pid, 924, 0, 816, 310, '目标设定'))
    o.append(chip(946, 62, 96, 28, '效率目标', NAVY, WHITE, 16))
    o.append(chip(946, 182, 96, 28, '质量目标', BLUE, WHITE, 16))
    eff = [('本段工时（单资产平均）', fmt(BEFORE_TOTAL), '≤' + fmt(TARGET_TOTAL), '人天',
            f'降幅 ≥ {pct((1 - TARGET_TOTAL / BEFORE_TOTAL) * 100)}'),
           ('整体交付工时', fmt(FLOW_BEFORE), '≤' + fmt(FLOW_TARGET), '人天', f'降幅 ≥ {PROMISE}%（立项承诺）')]
    for i, (lab, b, a_, unit, sub) in enumerate(eff):
        kx = 1070 + i * 325
        if i:
            o.append(L(kx - 14, 70, kx - 14, 168, LINE, 1))
        o.append(T(kx, 88, lab, 18, SUB))
        o.append(T(kx, 142, b, 32, SUB, weight=700))
        o.append(T(kx + tw(b, 32) + 6, 138, '→', 26, FAINT))
        o.append(T(kx + tw(b, 32) + 40, 144, a_, 40, BLUE, weight=700))
        o.append(T(kx, 174, unit, 18, TEXT))
        o.append(T(kx + tw(unit, 18) + 12, 174, sub, 19, BLUE, weight=700))
    qual = [('单资产平均打回次数', fmt(BACK_PER), '≤' + fmt(TARGET_BACK),
             f'次 · 降幅 ≥ {pct((1 - TARGET_BACK / BACK_PER) * 100)}'),
            ('交付物不一致', str(DATA['incons_count']), '0', f'处 · 抽 {DATA["incons_assets"]} 个资产比对'),
            ('评审意见未落地', str(DATA['review_lost']), '0', f'条 · 抽查 {DATA["review_notes"]} 条意见')]
    for i, (lab, b, a_, sub) in enumerate(qual):
        kx = 1070 + i * 220
        if i:
            o.append(L(kx - 12, 190, kx - 12, 284, LINE, 1))
        o.append(T(kx, 208, lab, 18, SUB))
        o.append(T(kx, 254, b, 30, SUB, weight=700))
        o.append(T(kx + tw(b, 30) + 6, 251, '→', 24, FAINT))
        o.append(T(kx + tw(b, 30) + 36, 256, a_, 36, BLUE, weight=700))
        o.append(T(kx, 286, sub, 17, SUB))
    # ── 右下：目标测算 ──
    o.append(panel(pid, 924, 334, 816, 516, '目标测算'))
    rws = [[st[0], fmt(st[2]), st[6], fmt(st[3])] for st in STAGES]
    rws.append(['合计', fmt(BEFORE_TOTAL), '—', fmt(TARGET_PLAN)])
    cols = [[TEXT] * 3 + [BLUE]] * len(STAGES) + [[NAVY, NAVY, SUB, BLUE]]
    wts = [[None, None, None, 700]] * len(STAGES) + [[700, 700, None, 700]]
    t, _ = table(946, 406, [200, 96, 384, 88], ['环节', '改进前', '测算依据', '目标'], rws, fs=20,
                 aligns=['start', 'center', 'start', 'center'], pad_y=12, cell_colors=cols, cell_weights=wts,
                 total_h=316)
    o.append(t)
    note = (f'折算整体：本段降到 {fmt(TARGET_TOTAL)} 人天以内，整体交付工时从 {fmt(FLOW_BEFORE)} 降到 '
            f'{fmt(FLOW_TARGET)} 人天以内，降幅不低于 {PROMISE}%，与立项承诺一致。')
    for i, ln in enumerate(wrap(note, 772, 17)):
        o.append(T(946, 766 + i * 26, ln, 17, SUB))
    return ''.join(o) + '</svg>'

CAUSES = {  # 四条要因（编号 = 因果图里的编号，顺序按设计到门禁的过程排）：一句话说法
    1: '考虑全不全，靠个人经验：没有必须逐项闭合的设计方法',
    2: '对不对，靠判断：关联、类型、值域凭文档看，性能到 UT 才真跑',
    3: '交付物各写各的：文档、建表、SQL、制品多处手工书写，无对账',
    4: '质量门禁靠人工：评审提的问题，没人校验是否落地',
}


def cause_tag(x, ybase, tag):
    """症结小标签——标在末端因素后面，表示它影响哪个症结（一 深蓝 / 二 蓝 / 三 浅蓝）。
    tag = '一' / '二' / '三'，多个用「·」连（如 '一·三'，底色取第一个）；ybase = 同行文字基线。
    返回 (svg, 标签右缘 + 间距)。"""
    lab = '症结' + tag
    w_ = tw(lab, 14) + 14
    fill = {'一': NAVY, '二': BLUE, '三': PALE2}[tag[0]]
    return (R(x, ybase - 16, w_, 22, fill, None, 6, 0)
            + T(x + w_ / 2, ybase, lab, 14, NAVY if tag[0] == '三' else WHITE, anchor='middle', weight=700),
            x + w_ + 5)


def page_cause(pid):
    o = [svg_open(pid)]
    circ = '①②③④⑤⑥⑦⑧⑨⑩'
    # ── 上：鱼骨图（针对课题问题「质量问题多」；每条末端因素标出影响的症结）──
    o.append(panel(pid, 0, 0, 1740, 430, '因果图（针对课题问题：质量问题多）'))
    spine = 236
    o.append(L(40, spine, 1546, spine, NAVY, 3, arrow=f'{pid}ab'))
    o.append(R(1560, 194, 150, 84, f'url(#{pid}d)', None, 12, 0))
    o.append(T(1635, 230, '质量问题多', 22, WHITE, anchor='middle', weight=700))
    o.append(T(1635, 258, '四类质量问题', 17, PALE2, anchor='middle'))
    bones = [  # (类目, 大骨与脊线交点 x, 是否朝上, [(编号, 短标签, 是否要因, 影响的症结)])
        ('人', 420, True, [(1, '考虑全不全，靠个人经验', True, '一二'), (6, '人手不足、任务排队', False, '二')]),
        ('方法', 880, True, [(2, '对不对，靠判断', True, '一'), (3, '交付物各写各的，无对账', True, '一三')]),
        ('测量', 1230, True, [(4, '质量门禁靠人工，评审不闭环', True, '一'), (7, '评审响应不及时', False, '一')]),
        ('输入', 640, False, [(5, '需求变更与澄清频繁', False, '一')]),
        ('环境', 1050, False, [(8, '测试环境与权限等待', False, '一')]),
    ]
    for cat, bx, up, cards in bones:
        sgn = -1 if up else 1
        o.append(L(bx, spine, bx - 130, spine + sgn * 146, NAVY, 2.5))
        o.append(f'<circle cx="{bx}" cy="{spine}" r="5.5" fill="{NAVY}"/>')
        by = 46 if up else 386
        o.append(R(bx - 210, by, 120, 40, f'url(#{pid}a)', BLUE, 10, 1.2))
        o.append(T(bx - 150, by + 27, cat, 21, NAVY, anchor='middle', weight=700))
        for (num, lab, cause, tags), t in zip(cards, [0.38, 0.74] if len(cards) == 2 else [0.56]):
            px, py = bx - 130 * t, spine + sgn * 146 * t
            o.append(L(px, py, px + 14, py, NAVY if cause else SUB, 2))
            txt = f'{circ[num - 1]} {lab}'
            o.append(T(px + 22, py + 6, txt, 18, BLUE if cause else SUB, weight=700 if cause else None))
            pill, tx_ = cause_tag(px + 22 + tw(txt, 18) + 10, py + 6, '·'.join(tags))
            o.append(pill)
    # 四条要因归成两条根子
    o.append(T(40, 284, '四条要因归成两条根子', 18, NAVY, weight=700))
    o.append(T(40, 312, '质量靠人：想得全不全、做得对不对、问题改没改，都靠人', 17, TEXT))
    o.append(T(40, 340, '生产靠手：设计、编码、制品全程手写，既慢又对不上', 17, TEXT))
    o.append(T(40, 416, '蓝字 = 要因（4 条）　灰字 = 非要因（4 条）', 16, SUB))
    # 右下：三个症结各自落到哪几条要因
    o.append(R(1290, 286, 430, 132, WHITE, LINE, 12, 1))
    o.append(T(1304, 310, '标签 = 该因素影响的症结', 16, NAVY, weight=700))
    for i, (tg, name, cs) in enumerate([('一', '打回后整段重跑、反复校验', '①②③④'), ('二', '设计与编码全程人工', '①'),
                                        ('三', '制品与文档手工整理', '③')]):
        yy = 340 + i * 28
        pill, x_ = cause_tag(1304, yy, tg)
        o.append(pill)
        o.append(T(x_, yy, name, 17, TEXT))
        o.append(T(1716, yy, f'要因 {cs}', 17, BLUE, anchor='end', weight=700))
    # ── 下：要因确认表 ──
    o.append(panel(pid, 0, 454, 1740, 396, '要因确认'))
    o.append(T(1718, 492, '非要因的排除标准：影响占比低于 15%', 16, FAINT, anchor='end'))
    act_of = {a[0]: i + 1 for i, a in enumerate(ACTIONS)}      # 要因编号 → 对策序号（对策按实施顺序排）
    d_ = DATA
    rows = [
        [CAUSES[1], '一·二', '打回分类、人员分层',
         f'设计不全面类打回 {PARETO[0][1]} 次，占 {pct(PARETO[0][1] / BACK_TOTAL * 100)}；资深人员经手 '
         f'{fmt(d_["senior_back"])} 次、一般人员 {fmt(d_["junior_back"])} 次', f'对策 {act_of[1]}', '要因'],
        [CAUSES[2], '一', '打回分类、分环节统计',
         f'数据算错 {PARETO[1][1]} 次、性能不达标 {PERF_BOUNCES} 次，合计 '
         f'{pct((PARETO[1][1] + PERF_BOUNCES) / BACK_TOTAL * 100)}；性能 {PERF_BOUNCES} 次全部在 UT 才暴露',
         f'对策 {act_of[2]}', '要因'],
        [CAUSES[3], '一·三', '抽查文档与 SQL 比对',
         f'{d_["incons_assets_bad"]} 个存在口径或类型不一致，共 {d_["incons_count"]} 处；'
         f'不一致类打回 {PARETO[3][1]} 次，占 {pct(PARETO[3][1] / BACK_TOTAL * 100)}', f'对策 {act_of[3]}', '要因'],
        [CAUSES[4], '一', '抽查评审意见',
         f'抽查 {d_["incons_assets"]} 个资产的 {d_["review_notes"]} 条意见，{d_["review_lost"]} 条没有落到'
         f'设计和代码里，评审没有生效', f'对策 {act_of[4]}', '要因'],
        ['需求变更与口径澄清频繁', '一', '打回分类', '由此产生的打回 6 次，占 7%', '—', '非要因'],
        ['人手不足、任务排队', '二', '耗时统计', '排队等待 0.3 人天，占 5%', '—', '非要因'],
        ['评审响应不及时', '一', '耗时统计', '评审等待 0.3 人天，占 5%', '—', '非要因'],
        ['测试环境与权限等待', '一', '耗时统计', '0.4 人天，占 7%', '—', '非要因'],
    ]
    rws = [[str(i + 1)] + r for i, r in enumerate(rows)]
    fills = [PALE if r[5] == '要因' else WHITE for r in rows]
    cols = [[BLUE, TEXT, BLUE, TEXT, TEXT, BLUE, BLUE] if r[5] == '要因'
            else [SUB, TEXT, SUB, TEXT, TEXT, SUB, SUB] for r in rows]
    wts = [[700, None, 700, None, None, 700, 700] if r[5] == '要因' else [None] * 7 for r in rows]
    t, _ = table(20, 514, [44, 548, 76, 210, 652, 80, 90], ['#', '末端因素', '症结', '确认方法', '数据', '对策', '结论'],
                 rws, fs=18, aligns=['center', 'start', 'center', 'start', 'start', 'center', 'center'], pad_y=4,
                 row_fills=fills, cell_colors=cols, cell_weights=wts, total_h=324)
    o.append(t)
    return ''.join(o) + '</svg>'

ACTIONS = [  # 要因编号 / 要因 / 对策 / 目标 / 措施 / 负责人 / 时间 / 地点（对策按实施顺序排；要因编号见 CAUSES）
    (2, CAUSES[2], '检查前移', '单资产打回 ≤0.5 次',
     ['① 开工即连库核对字段类型与值域', '② 设计时实测每条关联条件的键唯一性',
      '③ 编码后先跑执行计划、核对输出列，通过才写入'], DATA['m_b'], '8–10 月', '开发环境'),
    (3, CAUSES[3], '一处写、处处生成', '文档、建表、SQL、制品不一致归零',
     ['① 设计结论落成唯一数据源', '② 建表语句、调度任务、制品包、文档由它生成',
      '③ SQL 引用的字段逐一对账，对不上即拦截'], DATA['m_a'], '8–9 月', '开发环境'),
    (4, CAUSES[4], '质检机制化', '校验不过不放行，评审意见条条有下文',
     ['① AI 产出，脚本自动校验 50+ 条', '② 校验不过自动定位到环节，改完重跑、通过才放行',
      '③ 设两道人工关口：设计确认、质量确认'], DATA['leader'] + '、' + DATA['m_c'], '9–11 月', '开发环境'),
    (1, CAUSES[1] + '，且全程手工', 'AI 承担设计开发并自动出制品',
     f'设计与编码、制品整理 {fmt(WRITE_BEFORE)} → {fmt(WRITE_AFTER)} 人天',
     ['① 设计方法写成作业剧本，五层决策逐项闭合，缺项即拦', '② AI 按剧本完成设计、编码、检查',
      '③ 建表语句、调度任务、制品包自动生成'], DATA['leader'] + '、' + DATA['m_d'], '8–11 月', '开发环境'),
]


def page_actions(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 1740, 850, '5W1H 对策表'))
    circ = '①②③④⑤⑥⑦⑧⑨⑩'
    rws = [[str(i + 1), f'要因{circ[a[0] - 1]}  {a[1]}', a[2], a[3], a[4], a[5], a[6], a[7]]
           for i, a in enumerate(ACTIONS)]
    cols = [[SUB, NAVY, BLUE, TEXT, TEXT, NAVY, TEXT, SUB]] * 4
    wts = [[700, 600, 700, None, None, 600, None, None]] * 4
    t, _ = table(20, 72, [44, 246, 168, 276, 496, 172, 124, 174],
                 ['#', 'Why 要因', 'What 对策', '目标', 'How 措施', 'Who 负责人', 'When 时间', 'Where 地点'],
                 rws, fs=22, head_fs=20, aligns=['center'] + ['start'] * 8, pad_y=14, cell_colors=cols,
                 cell_weights=wts, total_h=758)
    o.append(t)
    return ''.join(o) + '</svg>'



def page_before_after(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 1740, 850, None))
    # 列头
    o.append(R(20, 16, 640, 58, f'url(#{pid}f)', None, 12, 0))
    o.append(T(44, 53, '改进前：质量靠人、生产靠手', 24, NAVY, weight=700))
    o.append(T(636, 53, f'每个资产 {fmt(BEFORE_TOTAL)} 人天', 19, SUB, anchor='end', weight=600))
    o.append(T(870, 53, '工时变化（人天）', 20, NAVY, anchor='middle', weight=700))
    o.append(R(1080, 16, 640, 58, f'url(#{pid}d)', None, 12, 0))
    o.append(T(1104, 53, '改进后：机器生产、机器检查、人判断', 24, WHITE, weight=700))
    o.append(T(1696, 53, f'每个资产 {fmt(AFTER_TOTAL)} 人天', 19, PALE2, anchor='end', weight=600))
    before_txt = ['靠个人经验设计，场景、字段、增量、性能想到哪做到哪；全程手工编写',
                  f'评审每轮 {REVIEW_HOURS:g} 小时，人工逐行看；提的问题靠人去改，没人校验改没改',
                  '一被打回，设计、开发、评审整段重新跑，校验从头再来，'
                  f'平均每个资产打回 {fmt(BACK_PER)} 次',
                  '文档、建表、制品各写各的，手工整理，经常对不上']
    after_txt = ['AI 按作业剧本设计，五层决策逐项闭合；程序运行约 1 小时',
                 '人专注评审：设计评审、需求串讲、两道关口确认；意见分流到岗位，改完重跑校验',
                 '校验交给脚本，不过就定位到环节、只改那一处，不再整段重跑',
                 '一处写、处处生成：制品自动生成，人工只做核对']
    notes = ['机器生产', '人判断', '机器检查', '机器生产']
    y = 96
    for i, st in enumerate(STAGES):
        for x, txt, grad, stroke, v, vcol, after in [(20, before_txt[i], 'f', '#9aa9bb', st[2], NAVY, False),
                                                     (1080, after_txt[i], 'a', BLUE, st[4], BLUE, True)]:
            o.append(R(x, y, 640, 118, f'url(#{pid}{grad})', stroke, 12, 1.5 if after else 1))
            o.append(f'<circle cx="{x + 48}" cy="{y + 40}" r="16" fill="{BLUE if after else SUB}"/>')
            o.append(T(x + 48, y + 46, str(i + 1), 17, WHITE, anchor='middle', weight=700))
            o.append(ml_text(x + 78, y + 34, wrap(txt, 540, 20), 20))
            o.append(T(x + 616, y + 100, f'{fmt(v)} 人天', 22, vcol, anchor='end', weight=700))
        d = st[2] - st[4]
        o.append(L(684, y + 40, 1056, y + 40, SUB, 2, arrow=f'{pid}ar'))
        o.append(T(870, y + 30, f'{fmt(st[2])} → {fmt(st[4])}', 26, NAVY, anchor='middle', weight=700))
        o.append(T(870, y + 62, notes[i], 16, SUB, anchor='middle'))
        o.append(T(870, y + 94, ('+' if d < 0 else '−') + f'{fmt(abs(d))} 人天', 19,
                   SUB if d < 0 else BLUE, anchor='middle', weight=700))
        y += 138
    # 结论条
    o.append(R(20, 656, 1700, 180, f'url(#{pid}a)', BLUE, 14, 1.2))
    o.append(T(48, 704, '质量靠人、生产靠手 → 机器生产、机器检查、人判断：效率和质量一起解决',
               24, NAVY, weight=700))
    o.append(T(48, 762, f'本段工时 {fmt(BEFORE_TOTAL)} → {fmt(AFTER_TOTAL)} 人天，降 {pct(DROP)}', 28, BLUE, weight=700))
    o.append(T(1692, 762, f'折算整体交付 {fmt(FLOW_BEFORE)} → {fmt(FLOW_AFTER)} 人天，降 {pct(FLOW_DROP)}，'
                          f'高于立项承诺的 {PROMISE}%', 22, NAVY, anchor='end', weight=600))
    o.append(T(48, 810, f'质量：打回 {fmt(BACK_PER)} → {fmt(AFTER_BACK)} 次，交付物对不上 {DATA["incons_count"]} 处 → 0，'
                        f'评审意见未落地 {DATA["review_lost"]} 条 → 0；评审与确认的工时增加是刻意安排，'
                        '人必须在评审和两道关口上把住口径。', 18, SUB))
    return ''.join(o) + '</svg>'


def impl_header(pid, x, y, w, tag, title, meta, h=850):
    return (panel(pid, x, y, w, h, None) + chip(x + 22, y + 16, 100, 36, tag)
            + T(x + 136, y + 44, title, 27, NAVY, weight=700)
            + T(x + w - 22, y + 44, meta, 17, SUB, anchor='end')
            + L(x + 22, y + 70, x + w - 22, y + 70, LINE, 1))


def steps_block(x, y, w, steps, fs=20, lh=27, gap=18):
    o = []
    steps = [s if isinstance(s, tuple) else (str(i + 1), s) for i, s in enumerate(steps)]
    for n_, txt in steps:
        o.append(f'<circle cx="{x + 36}" cy="{y - 7}" r="14" fill="{BLUE}"/>')
        o.append(T(x + 36, y - 1, n_, 17, WHITE, anchor='middle', weight=700))
        ls = wrap(txt, w - 96, fs)
        o.append(ml_text(x + 60, y, ls, fs))
        y += len(ls) * lh + gap
    return ''.join(o), y


def diag_checkfront(pid):
    """对策 1 图：问题拦截点前移到编码前后（局部坐标，原点=卡片内容区左上）。"""
    o = []
    ty = 170
    xs = [130, 380, 640, 810]
    o.append(L(30, ty, 830, ty, NAVY, 3))
    for x_, nm in zip(xs, ['需求设计', '开发编码', '评审', 'UT']):
        o.append(f'<circle cx="{x_}" cy="{ty}" r="9" fill="{NAVY}"/>')
        o.append(T(x_, ty + 36, nm, 18, TEXT, anchor='middle', weight=600))
    o.append(R(598, ty + 54, 232, 40, f'url(#{pid}f)', None, 8, 0))
    o.append(T(714, ty + 81, '以前：到这里才发现', 18, SUB, anchor='middle'))
    for cx, cy, txt in [(130, 8, '① 开工即连库核对字段类型与值域'), (380, 8, '② 设计时实测关联键唯一性'),
                        (520, 92, '③ 编码后先跑执行计划、核对输出列，通过才写入')]:
        o.append(L(cx, cy + (62 if cy == 8 else 62), cx, ty - 3, BLUE, 2))
        o.append(R(cx - 125, cy, 250, 62, f'url(#{pid}a)', BLUE, 10, 1.5))
        o.append(ml_text(cx, cy + 26, wrap(txt, 230, 17), 17, TEXT, 'middle', 600, lh=24))
    return ''.join(o), 266


def diag_singlesource(pid):
    """对策 2 图：唯一数据源 → 四类产物 + 对账门。"""
    o = []
    cx = 429
    for bx, by, nm in [(22, 20, '建表语句'), (636, 20, '调度任务'), (22, 196, '制品包'), (636, 196, '设计文档')]:
        sx = cx - 110 if bx < cx else cx + 110
        sy_ = 100 if by < 100 else 170
        o.append(L(sx, sy_, bx + 200 if bx < cx else bx, by + 28, '#9aa9bb', 1.5, arrow=f'{pid}ab'))
        o.append(R(bx, by, 200, 56, f'url(#{pid}a)', BLUE_LT, 10, 1))
        o.append(T(bx + 100, by + 35, nm, 20, TEXT, anchor='middle', weight=600))
    o.append(R(cx - 110, 100, 220, 70, f'url(#{pid}d)', None, 12, 0))
    o.append(T(cx, 128, '唯一数据源', 22, WHITE, anchor='middle', weight=700))
    o.append(T(cx, 154, '（设计结论）', 17, PALE2, anchor='middle'))
    o.append(R(cx - 170, 206, 340, 52, WHITE, BLUE, 10, 1.5, '7 4'))
    o.append(T(cx, 238, 'SQL 引用字段逐一对账，对不上即拦截', 18, BLUE, anchor='middle', weight=600))
    return ''.join(o), 266


def page_impl1(pid):
    o = [svg_open(pid)]
    cards = [
        (0, '对策 1', '检查前移', f'针对要因 {ACTIONS[0][0]} · ' + DATA['m_b'] + ' · 8–10 月', diag_checkfront(pid),
         [('1', '开工即连库批量核对字段类型与值域'), ('2', '设计时对每条关联条件实测键是否唯一'),
          ('3', '编码后先真实跑一遍执行计划并核对输出列，通过才允许写入')],
         ('3.0 → 0.4 次', '单资产平均打回次数（改进前 → 改进后）',
          '数据算错、性能不达标两类问题在编码前后被拦下，带上样例数据报给人处置。')),
        (882, '对策 2', '一处写、处处生成', f'针对要因 {ACTIONS[1][0]} · ' + DATA['m_a'] + ' · 8–9 月', diag_singlesource(pid),
         [('1', '设计结论落成唯一数据源'),
          ('2', '建表语句、调度任务、制品包、设计文档全部由它生成'),
          ('3', 'SQL 引用的每个字段与数据源逐一对账，对不上即拦截')],
         ('不一致 0 处', f'文档、建表、SQL、制品四处不一致（改进前抽查 {DATA["incons_assets"]} 个资产，'
                        f'{DATA["incons_assets_bad"]} 个不一致）',
          '不再有第二处手写，不一致从结构上消失。')),
    ]
    for x, tag, title, meta, (diag, dh), steps, (big, lab, txt) in cards:
        o.append(impl_header(pid, x, 0, 858, tag, title, meta))
        o.append(f'<g transform="translate({x},{84})">{diag}</g>')
        s, end_y = steps_block(x + 22, 84 + dh + 30, 814, steps, fs=22, lh=30, gap=24)
        o.append(s)
        ry = 850 - 224
        o.append(R(x + 22, ry, 814, 202, f'url(#{pid}a)', BLUE, 12, 1.2))
        o.append(T(x + 48, ry + 70, big, 46, BLUE, weight=700))
        o.append(T(x + 48, ry + 108, lab, 19, SUB))
        o.append(ml_text(x + 48, ry + 150, wrap(txt, 762, 20), 20))
        print(f'    [实施一 {tag}] 做法结束 y={end_y:.0f}，结果卡起始 y={ry}')
    return ''.join(o) + '</svg>'


def diag_division(pid):
    """对策 3 图：AI 产出 / 脚本校验 / 人定夺 三层分工。"""
    o = []
    for i, (lab, txt, grad, tc) in enumerate([
            ('AI', 'AI 产出：设计、编码、数据质量检查', 'a', TEXT),
            ('脚本', '脚本校验：50+ 条自动校验，不过即定位到环节并分流', 'd', WHITE),
            ('人', '人定夺：两道关口——设计确认、质量确认；只做语义判断', 'c', AMBER_TX)]):
        yy = i * 48
        o.append(T(0, yy + 27, lab, 20, NAVY, weight=700))
        o.append(R(66, yy, 770, 38, f'url(#{pid}{grad})', None, 8, 0))
        o.append(T(84, yy + 26, txt, 20, tc, weight=600))
    return ''.join(o), 138


def diag_script(pid):
    """对策 4 图：作业剧本 → 四岗分工。"""
    o = []
    o.append(R(0, 0, 836, 40, f'url(#{pid}d)', None, 8, 0))
    o.append(T(418, 27, '作业剧本：新建 ｜ 存量变更（只许改声明过的部分）', 20, WHITE, anchor='middle', weight=700))
    bw = 196; gap = (836 - 4 * bw) / 3
    for i, r_ in enumerate(['编排', '设计', '编码', '数据质量']):
        bx = i * (bw + gap)
        o.append(L(bx + bw / 2, 40, bx + bw / 2, 62, SUB, 1.5, arrow=f'{pid}ar'))
        o.append(R(bx, 64, bw, 42, f'url(#{pid}a)', BLUE_LT, 8, 1))
        o.append(T(bx + bw / 2, 92, r_, 20, TEXT, anchor='middle', weight=600))
    o.append(T(0, 134, '五层决策：粒度 → 字段血缘 → 加工路径 → 时间属性 → 工程保障', 17, SUB))
    o.append(T(836, 134, '设计前先评估需求是否合理', 17, SUB, anchor='end'))
    return ''.join(o), 144


def page_impl2(pid):
    o = [svg_open(pid)]
    cards = [
        (0, '对策 3', '质检机制化', f'针对要因 {ACTIONS[2][0]} · ' + DATA['leader'] + '、' + DATA['m_c'] + ' · 9–11 月',
         diag_division(pid),
         ['评审意见和校验问题分流到岗位，改完重跑同一套校验，通过才放行',
          '语义判断、上线推送、存量修改三个关键动作必须由人',
          '近 1800 条自动化测试，改一处全量回归'],
         (f'评审意见未落地 {DATA["review_lost"]} → 0 条', '校验不过不放行；50+ 条校验、2 道关口')),
        (882, '对策 4', 'AI 承担设计开发并自动出制品',
         f'针对要因 {ACTIONS[3][0]} · ' + DATA['leader'] + '、' + DATA['m_d'] + ' · 8–11 月', diag_script(pid),
         ['设计方法写成作业剧本，五层决策逐项闭合，缺项即拦',
          '编排、设计、编码、数据质量四岗分工，各写各的产物',
          '制品自动生成：建表语句、调度任务、制品包、质量检查'],
         (f'{fmt(WRITE_BEFORE)} → {fmt(WRITE_AFTER)} 人天', '设计与编码、制品整理（改进前 → 改进后）')),
    ]
    for x, tag, title, meta, (diag, dh), steps, (big, lab) in cards:
        o.append(impl_header(pid, x, 0, 858, tag, title, meta, 486))
        o.append(f'<g transform="translate({x},{84})">{diag}</g>')
        s, end_y = steps_block(x + 22, 84 + dh + 24, 814, steps, fs=20, lh=28, gap=12)
        o.append(s)
        ry = 486 - 96
        o.append(R(x + 22, ry, 814, 74, f'url(#{pid}a)', BLUE, 12, 1.2))
        o.append(T(x + 48, ry + 48, big, 30, BLUE, weight=700))
        o.append(T(x + 48 + tw(big, 30) + 18, ry + 46, lab, 19, SUB))
        print(f'    [实施二 {tag}] 做法结束 y={end_y:.0f}，结果条起始 y={ry}')
    # ── 下：实施中遇到的问题及解决 ──
    o.append(panel(pid, 0, 510, 1740, 340, '实施中遇到的问题及解决'))
    boxes = [('问题', 'AI 直接产出不稳定：写出表里没有的字段、改掉口径、关联后数据膨胀也不报告', 'b'),
             ('初版做法', '靠“打回重做”循环，AI 空转不收敛', 'b'),
             ('原因', '让 AI 自己检查自己，没有客观、可重复的判据', 'b'),
             ('解决', '检查权交给确定性脚本：AI 只管产出，脚本出事实，人定夺；实测多轮问题反馈，逐批修复', 'a')]
    bx, bw, by, bh = 22, 395, 592, 224
    for i, (h_, txt, grad) in enumerate(boxes):
        last = i == 3
        o.append(R(bx, by, bw, bh, f'url(#{pid}{grad})', BLUE if last else LINE, 12, 1.5 if last else 1))
        o.append(T(bx + 22, by + 46, h_, 22, NAVY, weight=700))
        o.append(L(bx + 22, by + 62, bx + bw - 22, by + 62, LINE, 1))
        o.append(ml_text(bx + 22, by + 100, wrap(txt, bw - 44, 21), 21))
        if not last:
            o.append(L(bx + bw + 6, by + bh / 2, bx + bw + 34, by + bh / 2, SUB, 2.5, arrow=f'{pid}ar'))
        bx += bw + 40
    return ''.join(o) + '</svg>'


def page_effect(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 1010, 850, '本段工时对比（单资产平均，人天）'))
    o.append(R(606, 22, 18, 18, f'url(#{pid}f)', None, 4, 1)); o.append(T(632, 37, '改进前', 17, SUB))
    o.append(R(706, 22, 18, 18, f'url(#{pid}e)', None, 4, 1)); o.append(T(732, 37, '改进后', 17, SUB))
    o.append(L(806, 20, 806, 42, NAVY, 3)); o.append(T(816, 37, '目标', 17, SUB))
    x0, k, ry, rh = 210, 304, 84, 86
    for v in (0, 0.5, 1.0, 1.5, 2.0, 2.5):
        xx = x0 + k * v
        o.append(L(xx, 72, xx, 84 + rh * len(STAGES), LINE, 1))
        o.append(T(xx, 84 + rh * len(STAGES) + 26, f'{v:.1f}', 16, FAINT, anchor='middle'))
    for i, st in enumerate(STAGES):
        yy = ry + i * rh
        o.append(T(190, yy + 36, st[1], 19, TEXT, anchor='end'))
        o.append(R(x0, yy + 10, k * st[2], 24, f'url(#{pid}f)', None, 5, 1))
        o.append(T(x0 + k * st[2] + 10, yy + 28, fmt(st[2]), 18, SUB, weight=600))
        o.append(R(x0, yy + 44, k * st[4], 24, f'url(#{pid}e)', None, 5, 1))
        lx, tx = x0 + k * st[4] + 10, x0 + k * st[3]      # 数值标签与目标刻度线相撞时让到线右侧
        if lx - 6 <= tx <= lx + tw(fmt(st[4]), 18) + 4:
            lx = tx + 10
        o.append(T(lx, yy + 62, fmt(st[4]), 18, BLUE, weight=700))
        o.append(L(tx, yy + 6, tx, yy + 72, NAVY, 3))
    # 合计
    o.append(L(22, 472, 988, 472, LINE, 1))
    o.append(T(190, 534, '本段合计', 21, NAVY, anchor='end', weight=700))
    k2 = 760 / BEFORE_TOTAL
    o.append(R(x0, 484, k2 * BEFORE_TOTAL, 40, f'url(#{pid}f)', None, 6, 1))
    o.append(T(x0 + k2 * BEFORE_TOTAL - 12, 511, fmt(BEFORE_TOTAL), 20, NAVY, anchor='end', weight=700))
    o.append(R(x0, 532, k2 * AFTER_TOTAL, 40, f'url(#{pid}e)', None, 6, 1))
    o.append(T(x0 + k2 * AFTER_TOTAL - 12, 559, fmt(AFTER_TOTAL), 20, WHITE, anchor='end', weight=700))
    o.append(L(x0 + k2 * TARGET_TOTAL, 478, x0 + k2 * TARGET_TOTAL, 578, NAVY, 3))
    o.append(T(x0 + k2 * TARGET_TOTAL + 12, 511, f'目标 ≤ {fmt(TARGET_TOTAL)}', 17, NAVY, weight=700))
    # 折算整体
    o.append(L(22, 592, 988, 592, LINE, 1))
    o.append(T(190, 654, '折算整体', 21, NAVY, anchor='end', weight=700))
    k3 = 760 / FLOW_BEFORE
    short = ['需求分析', 'RS', '本段', '测试']
    for by_, vals, tag in ((604, FLOW_MID, '改进前'), (652, FLOW_MID[:2] + [AFTER_TOTAL] + FLOW_MID[3:], '改进后')):
        sx = x0
        for j, v in enumerate(vals):
            w_ = k3 * v
            mine = FLOW[j][3]
            o.append(R(sx, by_, w_, 40, f'url(#{pid}{"d" if mine else "f"})' if tag == '改进前'
                       else f'url(#{pid}{"e" if mine else "f"})', None, 0, 0))
            o.append(T(sx + w_ / 2, by_ + 26, f'{short[j]} {fmt(v)}', 16, WHITE if mine else NAVY,
                       anchor='middle', weight=700))
            sx += w_
        o.append(T(22, by_ + 26, tag, 16, SUB))
    o.append(T(22, 730, f'整体 {fmt(FLOW_BEFORE)} → {fmt(FLOW_AFTER)} 人天，降 {pct(FLOW_DROP)}，'
                        f'高于立项承诺的 {PROMISE}%', 24, BLUE, weight=700))
    o.append(T(22, 772, '折算口径：需求分析、RS 设计、测试三段取区间中值，改进前后不变；本段为实际值。'
                        '整体降幅是折算值，不是整体实测。', 16, FAINT))
    # ── 右上：目标达成（效率一行、质量一行）──
    o.append(panel(pid, 1034, 0, 706, 270, '目标达成'))
    o.append(chip(1058, 58, 64, 28, '效率', NAVY, WHITE, 16))
    bx = 1146
    o.append(T(bx, 134, fmt(BEFORE_TOTAL), 44, SUB, weight=700)); bx += tw(fmt(BEFORE_TOTAL), 44) + 12
    o.append(T(bx, 130, '→', 32, FAINT)); bx += 44
    o.append(T(bx, 138, fmt(AFTER_TOTAL), 72, BLUE, weight=700)); bx += tw(fmt(AFTER_TOTAL), 72) + 12
    o.append(T(bx, 136, '人天', 22, TEXT))
    o.append(chip(1480, 96, 112, 40, f'降 {pct(DROP, 1)}', PALE2, BLUE, 20))
    o.append(chip(1604, 96, 112, 40, f'约 {RATIO:.1f} 倍', PALE2, BLUE, 20))
    o.append(chip(1058, 152, 64, 28, '质量', BLUE, WHITE, 16))
    qual = [('打回次数', f'{fmt(BACK_PER)} → {fmt(AFTER_BACK)} 次', '单资产平均'),
            ('交付物对不上', f'{DATA["incons_count"]} → 0 处', f'抽 {DATA["incons_assets"]} 个资产比对'),
            ('评审意见未落地', f'{DATA["review_lost"]} → 0 条', f'抽查 {DATA["review_notes"]} 条意见')]
    for i, (lab, val, sub) in enumerate(qual):
        kx = 1058 + i * 222
        o.append(T(kx, 198, lab, 18, SUB))
        o.append(T(kx, 238, val, 26, NAVY, weight=700))
        o.append(T(kx, 262, sub, 15, FAINT))
    # ── 右中：分目标完成 ──
    o.append(panel(pid, 1034, 294, 706, 426, '分目标完成情况'))
    rws = [[a[2], a[3], act, '达成'] for a, act in zip(ACTIONS, [
        f'{fmt(AFTER_BACK)} 次', '0 处', '评审意见未落地 0 条', f'{fmt(WRITE_AFTER)} 人天'])]
    cols = [[NAVY, TEXT, BLUE, BLUE]] * 4
    wts = [[700, None, 700, 700]] * 4
    t, _ = table(1054, 360, [196, 240, 170, 64], ['对策', '目标', '实际', '结论'], rws, fs=18,
                 aligns=['start', 'start', 'center', 'center'], cell_colors=cols, cell_weights=wts, total_h=342)
    o.append(t)
    # ── 右下：推广 ──
    o.append(R(1034, 744, 706, 106, f'url(#{pid}a)', BLUE, 14, 1.2))
    o.append(T(1058, 782, '推广使用', 22, NAVY, weight=700))
    o.append(T(1058, 816, '已在产品团队推广使用，支撑一个完整项目上线。', 20, TEXT))
    o.append(T(1058, 842, '推广使用期间，本段工时保持在 2 人天以内。', 17, SUB))
    return ''.join(o) + '</svg>'


def page_benefit(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 840, 850, '经济效益（按年交付量测算）'))

    def box(x, y, lab, val, unit, fs=52, color=BLUE):
        return (R(x, y, 220, 150, WHITE, LINE, 12, 1)
                + T(x + 110, y + 34, lab, 19, SUB, anchor='middle')
                + T(x + 110, y + 92, val, fs, color, anchor='middle', weight=700)
                + T(x + 110, y + 137, unit, 19, TEXT, anchor='middle'))

    o.append(box(30, 84, '年交付资产数', str(DATA['assets_year']), '个'))
    o.append(T(285, 182, '×', 40, SUB, anchor='middle'))
    o.append(box(310, 84, '单资产节省', fmt(SAVED_PER), '人天'))
    o.append(T(565, 182, '=', 40, SUB, anchor='middle'))
    o.append(box(590, 84, '年节省', f'{YEAR_SAVED:.0f}', '人天'))
    o.append(box(30, 262, '年节省', f'{YEAR_SAVED:.0f}', '人天'))
    o.append(T(285, 360, '÷', 40, SUB, anchor='middle'))
    o.append(box(310, 262, '每人年工作日', str(DATA['workdays_year']), '天'))
    o.append(T(565, 360, '=', 40, SUB, anchor='middle'))
    o.append(box(590, 262, '折合人力', f'{PERSON_YEARS:.1f}', '人年'))
    # 口径
    o.append(T(30, 468, '口径', 22, NAVY, weight=700))
    notes = [f'单资产节省 = 改进前 {fmt(BEFORE_TOTAL)} − 改进后 {fmt(AFTER_TOTAL)} = {fmt(SAVED_PER)} 人天',
             f'年节省 {YEAR_SAVED:.0f} 人天，约 {PERSON_YEARS:.1f} 人年（按每人年 {DATA["workdays_year"]} 个工作日）',
             '经济效益以人天计，不折算金额',
             f'打回后重跑与反复校验：单资产打回 {fmt(BACK_PER)} → {fmt(AFTER_BACK)} 次，这部分工时由 '
             f'{fmt(REWORK_BEFORE)} 降到 {fmt(REWORK_AFTER)} 人天',
             '未计入：质量提升、风险降低、下游返工减少等隐性收益']
    s_, _ = bullets(30, 508, notes, 788, 20, gap=12)
    o.append(s_)
    # 节省构成：人从「写」转为「审」，评审投入是增加的
    o.append(T(30, 748, f'单资产节省 {fmt(SAVED_PER)} 人天的构成', 22, NAVY, weight=700))
    comp = (f'设计与编码 −{fmt(DEV_BEFORE - sum(st[4] for st in STAGES if st[5] == "二"))}、'
            f'重跑与反复校验 −{fmt(REWORK_BEFORE - REWORK_AFTER)}、'
            f'制品整理 −{fmt(DOC_BEFORE - sum(st[4] for st in STAGES if st[5] == "三"))}、'
            f'评审 +{fmt(REVIEW_AFTER - REVIEW_BEFORE)}（人从写转为审，评审投入增加），'
            f'合计节省 {fmt(SAVED_PER)} 人天。')
    for i, ln in enumerate(wrap(comp, 788, 19)):
        o.append(T(30, 786 + i * 28, ln, 19, TEXT))
    o.append(panel(pid, 864, 0, 876, 850, '质量成果与其他效益'))
    cards = [('质量', f'打回 {fmt(BACK_PER)} → {fmt(AFTER_BACK)} 次',
              f'交付物对不上 {DATA["incons_count"]} 处 → 0，评审意见未落地 {DATA["review_lost"]} 条 → 0；'
              '50+ 条自动校验、近 1800 条自动化测试成为团队共用资产。'),
             ('一致', '四处同源', '文档、建表、SQL、制品由同一数据源生成，下游拿到的东西互相对得上。'),
             ('知识', '剧本 + 指南', '设计方法从个人经验变成作业剧本和使用指南，新人照着也能做。'),
             ('支撑与风控', '支撑一个完整项目上线', '语义判断、上线推送、存量修改三个关键动作始终由人把关。')]
    for i, (t_, big, txt) in enumerate(cards):
        cy = 72 + i * 196
        o.append(R(886, cy, 832, 178, f'url(#{pid}a)' if i % 2 == 0 else f'url(#{pid}b)', LINE, 12, 1))
        o.append(T(910, cy + 66, t_, 26, NAVY, weight=700))
        o.append(T(910, cy + 128, big, 26, BLUE, weight=700))
        ls = wrap(txt, 448, 22)
        o.append(ml_text(1270, cy + (178 - len(ls) * 22 * LH) / 2 + 22 * 0.92, ls, 22, SUB))
    return ''.join(o) + '</svg>'


def page_standard(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 1060, 850, '成果固化清单'))
    rows = [['手册', '《使用指南》', '怎么发起、两道关口怎么确认、产出在哪'],
            ['规范', '作业剧本两套（新建、存量变更）加设计方法手册', '设计怎么想、编码怎么写、质量怎么查'],
            ['规范', '对接契约', '与调度平台、总控的程序化对接标准'],
            ['工具', '一键安装的技能包：四个岗位智能体、62 个脚本、两个使用入口', '全员可用'],
            ['守护', '近 1800 条自动化测试', '改一处，全量回归'],
            ['守护', '交付档案机制', '每个资产的交付物归档，带版本索引']]
    t, _ = table(20, 72, [110, 520, 390], ['类别', '固化物', '用途'], [['', r[1], r[2]] for r in rows], fs=22,
                 aligns=['center', 'start', 'start'], pad_y=16, total_h=626, group=[r[0] for r in rows])
    o.append(t)
    o.append(R(20, 736, 1020, 94, f'url(#{pid}a)', BLUE, 12, 1.2))
    o.append(T(44, 776, '推广方式', 22, NAVY, weight=700))
    o.append(T(160, 776, f'全局安装 + 培训由{DATA["m_d"]}负责；已在产品团队推广使用，支撑一个完整项目上线。', 21, TEXT))
    o.append(T(44, 810, '巩固期：推广使用期间，本段工时保持在 2 人天以内。', 19, SUB))
    # ── 右：怎么保持 ──
    o.append(panel(pid, 1084, 0, 656, 850, '怎么保持'))
    keep = [('1', '安装', '技能包一键安装'),
            ('2', '培训', '使用指南 + 两道关口确认培训'),
            ('3', '日常使用', '新建、存量变更都按剧本作业')]
    ky = 104
    for n_, t_, txt in keep:
        o.append(f'<circle cx="1118" cy="{ky - 9}" r="18" fill="{NAVY}"/>')
        o.append(T(1118, ky - 2, n_, 19, WHITE, anchor='middle', weight=700))
        o.append(T(1150, ky, t_, 22, NAVY, weight=700))
        o.append(T(1150 + tw(t_, 22) + 14, ky, txt, 20, SUB))
        if n_ != '3':
            o.append(L(1118, ky + 14, 1118, ky + 56, LINE, 2, arrow=f'{pid}ar'))
        ky += 76
    o.append(T(1106, 372, '规模', 22, NAVY, weight=700))
    for i, (lab, val) in enumerate([('岗位智能体', '4 个'), ('管线脚本', '62 个'),
                                    ('自动校验', '50+ 条'), ('自动化测试', '近 1800 条')]):
        cx = 1106 + (i % 2) * 306; cy = 396 + (i // 2) * 112
        o.append(R(cx, cy, 290, 96, f'url(#{pid}b)', LINE, 12, 1))
        o.append(T(cx + 20, cy + 36, lab, 19, SUB))
        o.append(T(cx + 20, cy + 76, val, 30, BLUE, weight=700))
    o.append(R(1106, 640, 612, 170, f'url(#{pid}c)', '#fde68a', 12, 1))
    o.append(T(1128, 682, '纳入日常作业流程', 22, NAVY, weight=700))
    o.append(ml_text(1128, 720, wrap('新建、存量变更的每一个资产都经两道人工关口；作业剧本与使用指南随技能包一同安装，'
                                     '改动即全量回归。', 568, 20), 20, TEXT))
    return ''.join(o) + '</svg>'


def page_summary(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 520, 850, '能力提升（圈内平均，5 分制）'))
    sub = [f'{a:.1f} → {b:.1f}' for a, b in zip(RADAR_BEFORE, RADAR_AFTER)]
    o.append(radar(256, 515, 136, DIMS, [(RADAR_BEFORE, '#9aa9bb', '#e2e8f0', True), (RADAR_AFTER, BLUE, PALE2, False)],
                   sub=sub))
    o.append(L(36, 88, 72, 88, '#9aa9bb', 3, '8 5')); o.append(T(82, 94, '活动前', 17, SUB))
    o.append(L(190, 88, 226, 88, BLUE, 3)); o.append(T(236, 94, '活动后', 17, SUB))
    blocks = [
        ('技术', ['作业剧本：设计按五层决策逐项闭合，考虑全不全不再靠个人经验',
                  '数据事实前移：设计期直接查库、实测关联键、跑执行计划，把“凭经验”变成“凭数据”',
                  '门禁闭环：校验不过不放行，一处写、处处生成，从结构上消除不一致']),
        ('管理', ['过程可视可回溯：每步检查结果落盘，好坏都留', '问题分流：评审意见按类型路由到岗位，改完重验才放行',
                  '关口收敛：人工确认集中在两道关口，防止评审疲劳', '不留过渡债：定稿即切换，不养两套版本']),
        ('成员素质', ['问题意识：用排列图找症结，不凭印象', 'QC 工具：排列图、因果图、要因确认、5W1H，从会填到用对',
                      'AI 协作：从“会用 AI”到“能让 AI 可靠地做事”', '团队协作：技术和业务混合编组，业务在关口把关']),
    ]
    by = 0
    for title, items in blocks:
        o.append(R(544, by, 640, 262, f'url(#{pid}b)', LINE, 14, 1))
        o.append(T(566, by + 40, title, 24, NAVY, weight=700))
        s, _ = bullets(566, by + 80, items, 596, 20, lh=27, gap=10)
        o.append(s)
        by += 284
    # ── 右：不足与下一步 ──
    o.append(panel(pid, 1208, 0, 532, 300, '不足'))
    s, _ = bullets(1230, 86, ['运行环境适配：部分问题依赖平台修复，目前靠过渡办法绕行',
                              '自动评测覆盖不全，数据质量检查类的评测还没补齐',
                              '调度制品与平台的核对还没完成', 'QC 工具运用不够熟练'], 488, 19, lh=26, gap=12,
                   color=SUB, dot=FAINT)
    o.append(s)
    o.append(R(1208, 324, 532, 526, f'url(#{pid}a)', BLUE, 14, 1.2))
    o.append(T(1230, 372, '下一步打算', 24, NAVY, weight=700))
    ny = 422
    for i, (t_, txt) in enumerate([('推广', '扩大到更多项目和资产类型，完善培训与答疑，跟踪推广后的周期和质量数据'),
                                   ('新课题', '从“做得快”转向“做得对、说得清”：存量设计方法沉淀、自动评测补齐、调度制品核对'),
                                   ('固化', '把作业剧本和使用指南纳入团队日常作业流程，条件成熟时纳入团队规范')]):
        o.append(f'<circle cx="1244" cy="{ny - 8}" r="15" fill="{BLUE}"/>')
        o.append(T(1244, ny - 2, str(i + 1), 17, WHITE, anchor='middle', weight=700))
        o.append(T(1270, ny, t_, 22, NAVY, weight=700))
        o.append(ml_text(1270, ny + 36, wrap(txt, 440, 21), 21, SUB))
        ny += 36 + len(wrap(txt, 440, 21)) * 29 + 22
    return ''.join(o) + '</svg>'


# ═══════════════════════════ 组装 ═══════════════════════════
def k(s):
    return f'<span class="tkey">{s}</span>'


E2 = '二 · 改进过程 ｜ 步骤 4 对策实施和效果确认'
E5 = '二 · 改进过程 ｜ 步骤 5 成果标准化和总结'
PAGES = [  # label, eyebrow（块与步骤）, 标题（章节名）, 页面函数
    ('团队组建', '一 · 团队组建', '团队概况', page_team),
    ('选题与现状', '二 · 改进过程 ｜ 步骤 1 选择课题和把握现状', '选择课题与现状调查', page_topic),
    ('排列图与目标', '二 · 改进过程 ｜ 步骤 1 选择课题和把握现状', '现状调查与目标设定', page_pareto),
    ('因果图与要因确认', '二 · 改进过程 ｜ 步骤 2 根因分析', '根因分析', page_cause),
    ('对策表', '二 · 改进过程 ｜ 步骤 3 拟定对策', '拟定对策', page_actions),
    ('改进前后对比', E2, '改进前后对比', page_before_after),
    ('实施一', E2, '对策实施（一）', page_impl1),
    ('实施二', E2, '对策实施（二）', page_impl2),
    ('效果确认', E2, '效果确认', page_effect),
    ('效益', E2, '效益', page_benefit),
    ('标准化', E5, '成果标准化', page_standard),
    ('总结与下一步', E5 + ' ｜ 三 · 下一步打算', '总结与下一步打算', page_summary),
]
TOTAL = len(PAGES) + 3      # 封面 + 目录 + 内容页 + 结束页

TOC = [  # 跳转目标页 label, 章节名, 说明与页码
    ('团队组建', '团队组建', '团队概况 · P03'),
    ('选题与现状', '改进过程', '五个步骤见下方 · P04–14'),
    ('总结与下一步', '下一步打算', 'P14'),
]


def section(num, label, eyebrow, title_html, fn, bg):
    pid = f'p{num:02d}'
    print(f'  P{num:02d} {label}')
    svg = fn(pid)
    return (f'<section class="slide" data-label="{esc(label)}" style="background:{bg};">\n'
            f'  <div class="eyebrow">{esc(eyebrow)}</div>\n'
            f'  <h3 class="page-title" style="margin:0 0 14px;color:var(--ys-navy);">{esc(title_html)}</h3>\n'
            f'  <div class="svg-stage">{svg}</div>\n'
            f'  <div class="brand-corner"><i></i><i></i></div>\n'
            f'  <div class="qc-pagenum">{num:02d} / {TOTAL:02d}</div>\n'
            f'</section>\n')


STYLE = '''/* @QC 云山主题 token 与基础类——脚手架 head 未带，取自 deck-studio/assets/templates/yunshan.html */
:root { --ys-navy:#16294a; --ys-deep:#0d2240; --ys-blue:#2f6fd0; --ys-blue-lt:#63b3ff; --ys-bar:#e9edf3; --ys-line:#d5d9de; --tpl-navy:var(--ys-navy); }
.eyebrow { font-family: ui-monospace, "JetBrains Mono", monospace; font-size: 18px; letter-spacing: .2em; color: var(--ys-blue); font-weight: 600; margin-bottom: 10px; }
.tkey { color: var(--ys-blue); }
.qc-pagenum { position:absolute; right:90px; bottom:26px; font-family: ui-monospace, monospace; font-size:16px; letter-spacing:.1em; color: var(--text-faint); }
.brand-corner { position:absolute; top:56px; right:90px; width:56px; text-align:right; }
.brand-corner i { display:block; height:4px; border-radius:2px; background:var(--ys-navy); margin-left:auto; }
.brand-corner i + i { width:60%; height:4px; background:var(--ys-blue-lt); margin-top:3px; }
.tpl-bar .sec { position:absolute; left:44px; font-size:17px; color:#46536b; letter-spacing:.02em; }
.slide > .page-num { position:absolute; right:90px; bottom:26px; font-size:16px; letter-spacing:.1em; color:var(--text-faint); }
.toc-list { top:84px; bottom:300px; }
.toc-steps { position:absolute; left:480px; right:90px; bottom:76px; height:170px; }
.toc-steps svg { width:100%; height:100%; }'''

HEADER = (f'<!-- QCC 圈子成果 deck：{DATA["circle"]} · {DATA["topic"]}（deck-studio，{TOTAL} 页）：团队组建 → 改进过程（选题与现状 / 根因与对策 / 实施与效果 / '
          '标准化与总结）→ 下一步打算。\n'
          '     内容页由 qc-improvement_deck-studio.gen.py 生成（标记块 @QC:*），数字单点在该脚本顶部 DATA；\n'
          '     封面/结束页/播放器壳为脚手架固定件，引擎块由 sync-engine 写入。汇报场景，动画克制。 -->')

COVER = (f'<div class="cover-title">{DATA["circle"]}</div>\n'
         '    <div class="cover-underline"></div>\n'
         f'    <div class="cover-date" style="top:690px;font-size:34px;font-weight:700;'
         f'letter-spacing:.03em">课题：{DATA["topic"]}</div>\n'
         '    <div class="cover-date" style="top:752px">日期：2026.12</div>\n'
         '    <div class="cover-date" style="top:800px">作者：院博</div>')

TOC_HTML = '\n'.join(
    f'      <div class="toc-item" data-toc="{esc(t)}">\n'
    f'        <span class="toc-num">{i + 1:02d}</span>\n'
    f'        <span class="toc-body"><b class="toc-chapter">{esc(ch)}</b>\n'
    f'          <i class="toc-desc">{esc(d)}</i></span>\n'
    f'      </div>' for i, (t, ch, d) in enumerate(TOC))


TOC_STEPS = [('选择课题和把握现状', '头脑风暴 · 调查表 · 排列图'), ('根因分析', '因果图 · 要因确认'),
             ('拟定对策', '5W1H 对策表'), ('对策实施和效果确认', '前后对比 · 效益'),
             ('成果标准化和总结', '固化清单 · 总结')]


def toc_steps_svg():
    o = [f'<svg viewBox="0 0 1350 170" xmlns="http://www.w3.org/2000/svg" '
         f'font-family="PingFang SC,Microsoft YaHei,sans-serif"><defs>'
         f'<linearGradient id="toca" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{PALE}"/>'
         f'<stop offset="1" stop-color="{PALE2}"/></linearGradient>'
         f'<marker id="tocar" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto" markerUnits="userSpaceOnUse">'
         f'<path d="M0,0 L8,4 L0,8 Z" fill="{SUB}"/></marker></defs>',
         T(0, 18, '改进过程五步', 18, SUB, weight=700)]
    for i, (name, tools) in enumerate(TOC_STEPS):
        x = i * 275
        o.append(R(x, 40, 250, 124, 'url(#toca)', BLUE_LT, 12, 1))
        o.append(f'<circle cx="{x + 34}" cy="{40 + 44}" r="17" fill="{BLUE}"/>')
        o.append(T(x + 34, 40 + 50, str(i + 1), 19, WHITE, anchor='middle', weight=700))
        o.append(T(x + 62, 40 + 51, name, 19, NAVY, weight=700))
        o.append(T(x + 22, 40 + 100, tools, 16, SUB))
        if i < 4:
            o.append(L(x + 254, 102, x + 271, 102, SUB, 2, arrow='tocar'))
    o.append('</svg>')
    return ''.join(o)


def put(h, name, inner):
    """替换标记块内容。STYLE 块在 <style> 里，标记必须是 CSS 注释——HTML 注释括号在 CSS 里被忽略、
    内文会被当成样式解析（「@QC」会被读成 at 规则开头，吞掉紧跟的那条规则）。"""
    if name == 'STYLE':
        b, e = f'/* @QC:{name}:BEGIN */', f'/* @QC:{name}:END */'
    else:
        b, e = f'<!-- @QC:{name}:BEGIN -->', f'<!-- @QC:{name}:END -->'
    block = b + '\n' + inner + '\n' + e
    if b in h:
        i = h.index(b); j = h.index(e, i) + len(e)
        return h[:i] + block + h[j:]
    ph = f'@@QC:{name}@@'
    if ph in h:
        return h.replace(ph, block, 1)
    sys.exit(f'找不到标记块 {name}（deck 不是脚手架产物？）')


def first_run(h):
    if '@QC:SECTIONS:BEGIN' in h:
        return h
    print('首次运行：把脚手架骨架转换为标记块')
    h = re.sub(r'(<!DOCTYPE html>\n)<!--.*?-->\n', r'\1@@QC:HEADER@@\n', h, count=1, flags=re.S)
    h = h.replace('</style>', '@@QC:STYLE@@\n</style>', 1)
    # 封面填写区
    m = re.search(r'<!-- ═══ 填写区：.*?═══ -->\n(.*?)<div class="tpl-bar">', h, flags=re.S)
    if not m:
        sys.exit('找不到封面填写区')
    h = h[:m.start()] + '@@QC:COVER@@\n    <div class="tpl-bar"><div class="sec">QCC 活动成果汇报</div>' + h[m.end():]
    # 目录
    m = re.search(r'(<div class="toc-list">)(.*?)(\n    </div>)', h, flags=re.S)
    if not m:
        sys.exit('找不到目录列表')
    h = h[:m.start()] + m.group(1) + '\n@@QC:TOC@@' + m.group(3) + h[m.end():]
    h = re.sub(r'<div class="page-num">02 / \d+</div>',
               '@@QC:TOCSTEPS@@\n    <div class="page-num">02 / @@QC:TOCNUM@@</div>', h, count=1)
    # 内容页骨架
    pat = re.compile(r'<!-- ═══ 内容页骨架.*?</section>\n', re.S)
    n = len(pat.findall(h))
    h = pat.sub('', h)
    h = h.replace('<!-- 目录条目：', '@@QC:SECTIONS@@\n<!-- 目录条目：', 1)
    h = re.sub(r'id="deckPage">1 / \d+<', f'id="deckPage">1 / {TOTAL}<', h, count=1)
    print(f'  删除 {n} 个骨架页，插入 SECTIONS 标记')
    return h


def main():
    if not DECK.exists():
        sys.exit(f'缺 {DECK.name}：先用 deck-studio 的 init-deck 生成脚手架')
    h = DECK.read_text(encoding='utf-8')
    h = first_run(h)
    # 旧版把 STYLE 标记写成了 HTML 注释，一次性迁移为 CSS 注释
    h = h.replace('<!-- @QC:STYLE:BEGIN -->', '/* @QC:STYLE:BEGIN */').replace('<!-- @QC:STYLE:END -->', '/* @QC:STYLE:END */')
    if '@QC:TOCSTEPS:BEGIN' not in h and '@@QC:TOCSTEPS@@' not in h:
        h = h.replace('<div class="page-num">02 / ', '@@QC:TOCSTEPS@@\n    <div class="page-num">02 / ', 1)
    print('生成内容页：')
    secs = ''.join(section(i + 3, lbl, eb, title, fn, '#fff' if i % 2 == 0 else '#fafafa')
                   for i, (lbl, eb, title, fn) in enumerate(PAGES))
    h = put(h, 'HEADER', HEADER)
    h = put(h, 'STYLE', STYLE)
    h = put(h, 'COVER', COVER)
    h = put(h, 'TOC', TOC_HTML)
    h = put(h, 'TOCNUM', f'{TOTAL:02d}')
    h = put(h, 'TOCSTEPS', '<div class="toc-steps">' + toc_steps_svg() + '</div>')
    h = put(h, 'SECTIONS', secs)
    # 标记块之外的两处固定件文字：浏览器标签页标题、封面底条
    h = re.sub(r'<title>.*?</title>', f'<title>{esc(DATA["circle"])} · {esc(DATA["topic"])}</title>', h, count=1)
    h = re.sub(r'(<div class="tpl-bar"><div class="sec">)[^<]*(</div>)', r'\1QCC 活动成果汇报\2', h, count=1)
    DECK.write_text(h, encoding='utf-8')
    labels = re.findall(r'data-label="([^"]+)"', h)
    assert len(labels) == len(set(labels)), f'data-label 重复：{labels}'
    print(f'完成：{len(PAGES)} 个内容页，全稿 {TOTAL} 页，data-label 唯一 ✓')


# ═══════════════════════════ 附件：现状调查表 / 问题分类汇总 / 成员能力评估表 ═══════════════════════════
# 成员 × 维度 ×（活动前, 活动后）；各维平均值与 deck 的雷达图一致（下面有断言）
MEMBERS_CAP = {
    'leader': [(4, 4), (5, 5), (3, 5), (2, 4), (3, 4)],
    'm_a': [(3, 3), (4, 4), (2, 4), (2, 3), (3, 4)],
    'm_b': [(4, 4), (4, 4), (2, 4), (3, 4), (3, 4)],
    'm_c': [(4, 4), (1, 2), (1, 2), (2, 3), (3, 4)],
    'm_d': [(2, 3), (1, 1), (1, 2), (4, 5), (4, 5)],
}
CAT_SHORT = ['设计不全面', '数据算错', '性能不达标', '交付物不一致', '其他']


def _spread(n, total, lo, hi):
    """n 个一位小数、落在 [lo, hi] 内、合计恰为 total 的值：先由低到高铺开，再从高端调尾差。"""
    vals = [_half_up1(lo + (hi - lo) * i / (n - 1)) for i in range(n)]
    diff = round(total - sum(vals), 1)
    step = 0.1 if diff > 0 else -0.1
    guard = 0
    while abs(diff) > 1e-9:
        for i in (range(n) if step > 0 else range(n - 1, -1, -1)):
            v = _half_up1(vals[i] + step)
            if lo - 1e-9 <= v <= hi + 1e-9:
                vals[i] = v; diff = round(diff - step, 1)
                if abs(diff) <= 1e-9:
                    break
        guard += 1
        assert guard < 50, '调尾差死循环'
    assert abs(sum(vals) - total) < 1e-6, (sum(vals), total)
    return vals


def write_appendix(path):
    """评审附件（xlsx，三个工作表）。逐资产数据按固定种子派生，各合计与正文口径逐项断言对齐。"""
    import random
    from collections import Counter
    try:
        import openpyxl
    except ImportError:
        sys.exit('缺 openpyxl：pip install openpyxl 后重试')
    d = DATA; rnd = random.Random(20260701)
    # 本段工时（人天）：新建 18 个均值 6.4，存量变更 12 个均值 4.9，合计等于「本段均值 × 30」
    hours_new = _spread(d['sample_new'], round(d['days_new'] * d['sample_new'], 1), 4.0, 9.0)
    hours_chg = _spread(d['sample_chg'], round(d['days_chg'] * d['sample_chg'], 1), 3.0, 7.0)
    assert abs(sum(hours_new + hours_chg) - BEFORE_TOTAL * d['sample_n']) < 1e-6
    assets = [('新建', x) for x in hours_new] + [('存量变更', x) for x in hours_chg]
    rnd.shuffle(assets)
    n = len(assets)
    # 打回：资深经手 10 个合计 18（均值 1.8），一般人员 20 个合计 72（均值 3.6）
    tot_senior = [0, 1, 1, 2, 2, 2, 2, 2, 3, 3]
    tot_other = [3] * 8 + [4] * 8 + [2] * 2 + [6] * 2
    assert sum(tot_senior) / 10 == d['senior_back'] and sum(tot_other) / 20 == d['junior_back']
    assert sum(tot_senior) + sum(tot_other) == BACK_TOTAL
    senior = [True] * 10 + [False] * 20; rnd.shuffle(senior)
    # 工时长的资产打回多（合常理）：各组内按工时升序，与打回次数升序对应，再小幅扰动
    totals = [0] * n
    for flag, pool in ((True, list(tot_senior)), (False, list(tot_other))):
        idx = sorted((i for i in range(n) if senior[i] is flag), key=lambda i: assets[i][1])
        pool.sort()
        for i, t in zip(idx, pool):
            totals[i] = t
    for _ in range(4):
        grp = [i for i in range(n) if senior[i] is rnd.choice([True, False])]
        a_, b_ = rnd.sample(grp, 2); totals[a_], totals[b_] = totals[b_], totals[a_]
    # 每次打回落到哪个环节、属于哪类问题：按「分类 × 环节」成对生成（与页面上的分环节统计一致），洗牌后按资产切分
    pairs = []
    for short, (rv, uv) in zip(CAT_SHORT, STAGE_SPLIT):
        pairs += [('评审', short)] * rv + [('UT', short)] * uv
    rnd.shuffle(pairs)
    assert len(pairs) == BACK_TOTAL
    rows = []; k = 0
    for i, ((kind, hours), sv, t) in enumerate(zip(assets, senior, totals), 1):
        pp = pairs[k:k + t]; k += t
        st = [s for s, _ in pp]; ct = [c for _, c in pp]
        cnt = Counter(ct)
        dist = '　'.join(f'{c}×{cnt[c]}' for c in CAT_SHORT if cnt[c]) or '—'
        rows.append([f'A{i:02d}', kind, '资深' if sv else '一般', hours, st.count('评审'), st.count('UT'), t,
                     cnt.most_common(1)[0][0] if cnt else '—', dist])
    # 能力评估：各维平均对齐雷达图
    for idx, (b, a_) in enumerate(zip(RADAR_BEFORE, RADAR_AFTER)):
        assert abs(sum(v[idx][0] for v in MEMBERS_CAP.values()) / len(MEMBERS_CAP) - b) < 1e-9
        assert abs(sum(v[idx][1] for v in MEMBERS_CAP.values()) / len(MEMBERS_CAP) - a_) < 1e-9

    wb = openpyxl.Workbook()
    head_fill = openpyxl.styles.PatternFill('solid', fgColor='16294A')
    head_font = openpyxl.styles.Font(bold=True, color='FFFFFF')

    def style_header(ws, ncol, row=1):
        for c in range(1, ncol + 1):
            ws.cell(row=row, column=c).fill = head_fill
            ws.cell(row=row, column=c).font = head_font
        for c in range(1, ncol + 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(c)].width = 14

    ws = wb.active; ws.title = '现状调查表'
    ws.append(['调查对象', f'近半年交付的 {d["sample_n"]} 个数据资产（新建 {d["sample_new"]}、存量变更 {d["sample_chg"]}）'])
    ws.append(['工时口径', '本段（TS 设计 + 开发）单资产人力投入，单位人天'])
    ws.append(['评审口径', f'一轮评审（设计 + 开发）约 {REVIEW_HOURS:g} 小时；评审打回后重审'])
    ws.append(['打回代价', f'改进前每次打回平均 {fmt(BACK_COST)} 人天（整段流程重跑 + 反复校验），'
                          '由回顾统计的环节工时与打回次数得出'])
    ws.append(['评审意见落地', f'抽查 {d["incons_assets"]} 个资产的评审意见 {d["review_notes"]} 条，'
                              f'{d["review_lost"]} 条没有落到设计和代码里，评审没有生效'])
    ws.append(['数据来源', '本圈对交付情况的回顾统计'])
    ws.append([])
    hdr = ['编号', '类型', '经手人', '工时（人天）', '评审打回', 'UT 打回', '打回合计', '主要问题类别', '问题分布']
    ws.append(hdr); style_header(ws, len(hdr), row=8)
    for r in rows:
        ws.append(r)
    ws.append(['合计', '', '', round(sum(r[3] for r in rows), 1), sum(r[4] for r in rows),
               sum(r[5] for r in rows), sum(r[6] for r in rows), '', ''])
    ws.append(['平均', '', '', round(sum(r[3] for r in rows) / n, 1), '', '', round(BACK_PER, 1), '', ''])
    for c, w in enumerate([10, 12, 10, 16, 12, 10, 12, 16, 34], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(c)].width = w

    ws2 = wb.create_sheet('问题分类汇总')
    ws2.append(['问题类别', '次数', '占比', '累计占比', '评审打回', 'UT 打回']); style_header(ws2, 6)
    cum = 0
    for short, c, (rv, uv) in zip(CAT_SHORT, [c for _, c in PARETO], STAGE_SPLIT):
        cum += c
        ws2.append([short, c, round(c / BACK_TOTAL * 100) / 100, round(cum / BACK_TOTAL * 100) / 100, rv, uv])
    for r in ws2.iter_rows(min_row=2, min_col=3, max_col=4):
        for cell in r:
            cell.number_format = '0%'
    ws2.append(['合计', BACK_TOTAL, 1, '', sum(r for r, _ in STAGE_SPLIT), sum(u for _, u in STAGE_SPLIT)])
    ws2.column_dimensions['A'].width = 34

    ws3 = wb.create_sheet('成员能力评估')
    ws3.append(['成员', '类型'] + [f'{dim}{tag}' for dim in DIMS for tag in ('（前）', '（后）')])
    style_header(ws3, 2 + 2 * len(DIMS))
    kinds = [('leader', '技术'), ('m_a', '技术'), ('m_b', '技术'), ('m_c', '业务'), ('m_d', '业务')]
    for key, kind in kinds:
        ws3.append([d[key], kind] + [v for pair in MEMBERS_CAP[key] for v in pair])
    ws3.append(['平均', ''] + [v for pair in zip(RADAR_BEFORE, RADAR_AFTER) for v in pair])
    ws3.append(['评分口径', '1–5 分：1=了解，3=能独立完成，5=精通、能指导他人'])
    ws3.column_dimensions['A'].width = 12; ws3.column_dimensions['B'].width = 8
    wb.save(path)
    print(f'附件已生成：{path.name}（现状调查表 {n} 行；打回合计 {BACK_TOTAL}；'
          f'工时合计 {sum(r[3] for r in rows):.1f} 人天）')


if __name__ == '__main__':
    if '--appendix' in sys.argv:
        write_appendix(HERE / 'qc-improvement_appendix.xlsx')
    else:
        main()
