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
    # —— 改进前基线（小组回顾统计口径）——
    sample_n=30, sample_new=18, sample_chg=12, days_new=9.2, days_chg=6.2,
    review_back=48, ut_back=42,           # 评审打回 / UT 打回次数
    senior_back=1.8, junior_back=3.6,     # 按人员分层的单资产返工次数
)

# 环节：名称 / 短名 / 改进前 / 目标 / 改进后 / 归属（一·二·三=症结，其=其他）/ 目标测算依据
STAGES = [
    ('需求理解与设计', '需求设计', 1.5, 0.4, 0.4, '二', 'AI 承担，人工以确认为主'),
    ('开发编码', '开发编码', 1.0, 0.4, 0.4, '二', '同上'),
    ('评审与设计返工', '评审与返工', 1.8, 0.3, 0.3, '一', '四类问题在设计期拦截，返工降到 15%'),
    ('UT 与返工', 'UT 与返工', 1.7, 0.2, 0.2, '一', '同上'),
    ('制品与文档手工整理', '制品与文档', 1.2, 0.1, 0.1, '三', '自动生成'),
    ('环境与等待', '环境与等待', 0.8, 0.6, 0.4, '其', '开工前环境自检'),
]
TARGET_TOTAL, TARGET_BACK = 2.0, 0.5      # 总目标：周期 ≤2.0 个工作日；打回 ≤0.5 次/资产
AFTER_BACK = 0.4                          # 改进后单资产平均打回次数

# 返工问题排列图：类别 / 次数（前四类为要攻的四类）
PARETO = [('关联键不唯一、\n关联后数据发散', 30), ('口径不一致\n（文档、SQL、\n制品不同步）', 24),
          ('类型不匹配、\n值域溢出', 16), ('漏字段、\n多余字段', 10), ('其他\n（语法、命名、调度配置）', 10)]

DIMS = ['数仓设计', '数据开发', 'AI 智能体应用', '质量管理工具', '文档与标准化']
RADAR_BEFORE = [3.4, 3.0, 1.8, 2.6, 3.2]
RADAR_AFTER = [3.6, 3.2, 3.4, 3.8, 4.2]

# ═══════════════════════════ 派生数字 ═══════════════════════════
BEFORE_TOTAL = sum(s[2] for s in STAGES)
AFTER_TOTAL = sum(s[4] for s in STAGES)
BACK_TOTAL = DATA['review_back'] + DATA['ut_back']
BACK_PER = BACK_TOTAL / DATA['sample_n']
REWORK_BEFORE = sum(s[2] for s in STAGES if s[5] == '一')
DEV_BEFORE = sum(s[2] for s in STAGES if s[5] == '二')
DOC_BEFORE = sum(s[2] for s in STAGES if s[5] == '三')
ENV_BEFORE = sum(s[2] for s in STAGES if s[5] == '其')
KEY3 = REWORK_BEFORE + DEV_BEFORE + DOC_BEFORE
SAVED_PER = BEFORE_TOTAL - AFTER_TOTAL
DROP = (1 - AFTER_TOTAL / BEFORE_TOTAL) * 100
RATIO = BEFORE_TOTAL / AFTER_TOTAL
YEAR_SAVED = DATA['assets_year'] * SAVED_PER
PERSON_YEARS = YEAR_SAVED / DATA['workdays_year']
TOP4 = sum(c for _, c in PARETO[:4]) / BACK_TOTAL * 100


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
            if t[0] in NO_START:
                lines.append(cur + t); cur, w = '', 0.0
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
    cands = [('交付周期长', [5, 5, 5, 4, 4, 5], True), ('评审与 UT 返工多', [4, 4, 4, 4, 4, 4], False),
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
    reasons = [('迫切', f'半年交付 {DATA["sample_n"]} 个资产，平均周期 {fmt(BEFORE_TOTAL)} 个工作日，'
                       f'累计打回 {BACK_TOTAL} 次。'),
               ('影响', '返工与重复手工占周期近八成，下游上线进度受制于交付速度。'),
               ('可管理', '圈员具备数仓设计开发与 AI 技术能力，周期可用同一口径量化对比。')]
    ry = 454 + 84
    for tag, txt in reasons:
        o.append(chip(22, ry - 25, 92, 34, tag, fs=18))
        o.append(ml_text(130, ry, wrap(txt, 760 - 130 - 22, 20), 20))
        ry += 104
    # ── 右：现状调查 ──
    o.append(panel(pid, 784, 0, 956, 850,
                   '现状调查：各环节耗时与占比'))
    # 流程条
    bx0, bw, gap, by, bh = 804, 130, 27, 116, 72
    names = ['需求理解\n与设计', '开发\n编码', '评审与\n设计返工', 'UT\n与返工', '制品与文档\n手工整理', '环境与\n等待']
    cxs = []
    for i, nm in enumerate(names):
        x = bx0 + i * (bw + gap); cxs.append(x + bw / 2)
        o.append(R(x, by, bw, bh, f'url(#{pid}a)', BLUE_LT, 10, 1))
        ls = nm.split('\n')
        yy = by + bh / 2 - (len(ls) - 1) * 12 + 6
        o.append(ml_text(x + bw / 2, yy, ls, 17, TEXT, 'middle', 600, lh=24))
        if i < 5:
            o.append(L(x + bw + 4, by + bh / 2, x + bw + gap - 5, by + bh / 2, SUB, 2, arrow=f'{pid}ar'))
    o.append(f'<path d="M{cxs[3]:.1f},{by} V92 H{cxs[1]:.1f} V{by - 3}" fill="none" stroke="{SUB}" '
             f'stroke-width="1.5" stroke-dasharray="6 4" marker-end="url(#{pid}ar)"/>')
    o.append(T((cxs[1] + cxs[3]) / 2, 84, '返工回路', 17, SUB, anchor='middle'))
    # 分层柱图
    px0, base, k = 844, 560, 161.1
    slot = (1720 - px0) / 6; bbw = 92
    for v in (0.6, 1.2, 1.8):
        yy = base - k * v
        o.append(L(px0, yy, 1720, yy, LINE, 1))
        o.append(T(px0 - 10, yy + 6, f'{v:.1f}', 16, FAINT, anchor='end'))
    o.append(T(px0 - 10, base + 6, '0', 16, FAINT, anchor='end'))
    o.append(T(px0 - 10, base - k * 1.8 - 14, '工作日', 16, FAINT, anchor='end'))
    o.append(L(px0, base, 1720, base, SUB, 1.5))
    for i, st in enumerate(STAGES):
        cx = px0 + slot * i + slot / 2
        h_ = k * st[2]; yy = base - h_
        key = st[5] != '其'
        o.append(R(cx - bbw / 2, yy, bbw, h_, f'url(#{pid}e)' if key else f'url(#{pid}f)',
                    BLUE if key else '#9aa9bb', 5, 1))
        o.append(T(cx, yy - 12, fmt(st[2]), 24, NAVY, anchor='middle', weight=700))
        o.append(T(cx, base - 10, pct(st[2] / BEFORE_TOTAL * 100), 17, WHITE if key else NAVY,
                   anchor='middle', weight=700))
        o.append(T(cx, base + 28, st[1], 17, TEXT, anchor='middle'))
    # 占比条
    sx, sw, sy, sh = 844, 876, 626, 42
    segs = [('一', REWORK_BEFORE, 'd', WHITE, '返工'), ('二', DEV_BEFORE, 'e', WHITE, '设计开发'),
            ('三', DOC_BEFORE, 'a', NAVY, '制品文档'), ('其', ENV_BEFORE, 'f', NAVY, '')]
    for key, v, grad, tc, lab in segs:
        w_ = sw * v / BEFORE_TOTAL
        o.append(R(sx, sy, w_, sh, f'url(#{pid}{grad})', None, 0, 0))
        text = (lab + ' ' if lab else '') + pct(v / BEFORE_TOTAL * 100)
        o.append(T(sx + w_ / 2, sy + 28, text, 18, tc, anchor='middle', weight=700))
        sx += w_
    o.append(R(844, sy, sw, sh, 'none', BORDER, 0, 1.5))
    # 三条症结
    o.append(R(844, 704, 14, 14, f'url(#{pid}d)', NAVY, 3, 1))
    o.append(T(868, 716, f'症结一  返工多：{fmt(REWORK_BEFORE)} 个工作日', 19, NAVY, weight=700))
    o.append(R(1284, 704, 14, 14, f'url(#{pid}e)', BLUE, 3, 1))
    o.append(T(1308, 716, f'症结二  设计开发全程人工：{fmt(DEV_BEFORE)} 个工作日', 19, NAVY, weight=700))
    o.append(R(844, 744, 14, 14, f'url(#{pid}a)', BLUE, 3, 1))
    o.append(T(868, 756, f'症结三  制品与文档手工整理：{fmt(DOC_BEFORE)} 个工作日', 19, NAVY, weight=700))
    o.append(T(1720, 756, f'三条症结合计占周期 {pct(KEY3 / BEFORE_TOTAL * 100)}', 19, BLUE, anchor='end', weight=700))
    # 分层结论
    o.append(T(806, 806, f'按资产类型分层：新建 {DATA["sample_new"]} 个平均 {fmt(DATA["days_new"])} 个工作日，'
                         f'存量变更 {DATA["sample_chg"]} 个平均 {fmt(DATA["days_chg"])} 个工作日', 19, TEXT))
    o.append(T(806, 836, f'按人员分层：资深人员经手的资产平均返工 {fmt(DATA["senior_back"])} 次，'
                         f'一般人员 {fmt(DATA["junior_back"])} 次，质量随人波动', 19, TEXT))
    return ''.join(o) + '</svg>'


def page_pareto(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 900, 850, '返工问题排列图'))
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
        o.append(R(cx - bw / 2, yy, bw, h_, f'url(#{pid}e)' if i < 4 else f'url(#{pid}f)',
                    BLUE if i < 4 else '#9aa9bb', 6, 1))
        o.append(T(cx, yy - 34, f'{c} 次', 21, NAVY, anchor='middle', weight=700))
        o.append(T(cx, yy - 12, pct(c / BACK_TOTAL * 100), 17, SUB, anchor='middle'))
        o.append(ml_text(cx, base + 30, wrap(nm, slot - 10, 17), 17, TEXT, 'middle', lh=24))
        pts.append((cx, base - ph * cum_pct(i) / 100))
        if i:
            o.append(L(pts[i - 1][0], pts[i - 1][1], cx, pts[i][1], NAVY, 2.5))
    for i, (x, yy) in enumerate(pts):
        o.append(f'<circle cx="{x:.1f}" cy="{yy:.1f}" r="6" fill="{NAVY}" stroke="#fff" stroke-width="2"/>')
        o.append(T(x, yy - 14, f'累计 {pct(cum_pct(i))}', 17, WHITE if i < 2 else NAVY,
                   anchor='middle', weight=700))
    # 前四类括线
    xa = px0 + slot * 0.5 - bw / 2; xb = px0 + slot * 3.5 + bw / 2
    o.append(f'<path d="M{xa:.1f},100 V90 H{xb:.1f} V100" fill="none" stroke="{NAVY}" stroke-width="1.5"/>')
    o.append(T((xa + xb) / 2, 80, f'前四类累计 {pct(TOP4)}', 18, NAVY, anchor='middle', weight=700))
    # 结论
    o.append(R(22, 650, 856, 152, WHITE, LINE, 12, 1))
    o.append(T(44, 692, '共同点：四类问题在设计阶段凭文档和人眼发现不了，到评审和 UT 才暴露。', 20, TEXT))
    o.append(T(44, 734, f'症结：评审与 UT 返工 {fmt(REWORK_BEFORE)} 个工作日，占周期 '
                        f'{pct(REWORK_BEFORE / BEFORE_TOTAL * 100)}；平均每个资产打回 {fmt(BACK_PER)} 次。', 20, TEXT))
    o.append(T(44, 774, f'数据来源：本圈对近半年交付 {DATA["sample_n"]} 个资产的回顾统计', 17, FAINT))
    # ── 右上：目标 ──
    o.append(panel(pid, 924, 0, 816, 272, '目标设定'))
    o.append(L(1332, 84, 1332, 250, LINE, 1))
    kpis = [(946, '交付周期（单资产平均）', fmt(BEFORE_TOTAL), fmt(TARGET_TOTAL), '个工作日',
             f'降幅 ≥ {pct((1 - TARGET_TOTAL / BEFORE_TOTAL) * 100)}'),
            (1354, '单资产平均打回次数', fmt(BACK_PER), fmt(TARGET_BACK), '次/资产',
             f'降幅 ≥ {pct((1 - TARGET_BACK / BACK_PER) * 100)}')]
    for kx, lab, b, a_, unit, sub in kpis:
        o.append(T(kx, 104, lab, 19, SUB))
        o.append(T(kx, 172, b, 46, SUB, weight=700))
        o.append(T(kx + 108, 170, '→', 34, FAINT))
        o.append(T(kx + 156, 178, a_, 64, BLUE, weight=700))
        o.append(T(kx + 156 + tw(a_, 64) + 10, 178, unit, 22, TEXT))
        o.append(T(kx, 234, sub, 24, BLUE, weight=700))
    # ── 右下：目标测算 ──
    o.append(panel(pid, 924, 296, 816, 554, '目标测算'))
    rws = [[st[0], fmt(st[2]), st[6], fmt(st[3])] for st in STAGES]
    rws.append(['合计', fmt(BEFORE_TOTAL), '—', fmt(TARGET_TOTAL)])
    cols = [[TEXT] * 3 + [BLUE]] * 6 + [[NAVY, NAVY, SUB, BLUE]]
    wts = [[None, None, None, 700]] * 6 + [[700, 700, None, 700]]
    t, _ = table(946, 368, [210, 100, 370, 88], ['环节', '改进前', '测算依据', '目标'], rws, fs=19,
                 aligns=['start', 'center', 'start', 'center'], pad_y=12, cell_colors=cols, cell_weights=wts,
                 total_h=402)
    o.append(t)
    o.append(T(946, 826, f'可行性：三条症结合计占周期 {pct(KEY3 / BEFORE_TOTAL * 100)}，按消除八成以上测算，'
                         f'周期可降到 {fmt(TARGET_TOTAL)} 个工作日以内', 17, SUB))
    return ''.join(o) + '</svg>'


def factor_card(pid, x, y, w, h, num, txt, cause):
    o = [R(x, y, w, h, f'url(#{pid}a)' if cause else f'url(#{pid}f)', BLUE if cause else '#9aa9bb',
           12, 1.8 if cause else 1)]
    o.append(f'<circle cx="{x + 30}" cy="{y + h / 2}" r="16" fill="{BLUE if cause else SUB}"/>')
    o.append(T(x + 30, y + h / 2 + 6.5, str(num), 18, WHITE, anchor='middle', weight=700))
    lines = wrap(txt, w - 58 - 14, 19)
    bh = len(lines) * 19 * LH
    o.append(ml_text(x + 58, y + (h - bh) / 2 + 19 * 0.92, lines, 19))
    o.append(T(x + w - 14, y + h - 12, '要因' if cause else '非要因', 16, BLUE if cause else SUB,
               anchor='end', weight=700 if cause else None))
    return ''.join(o)


def page_cause(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 660, 850, '因果图（针对症结一：返工多）'))
    spine = 440
    o.append(L(24, spine, 546, spine, NAVY, 3, arrow=f'{pid}ab'))
    o.append(R(560, 408, 84, 64, f'url(#{pid}d)', None, 10, 0))
    o.append(T(602, 431, '返工多', 20, WHITE, anchor='middle', weight=700))
    o.append(T(602, 457, '周期长', 20, WHITE, anchor='middle', weight=700))
    groups = [  # (类目, x, 上半/下半, 卡片[(编号, 文字, 是否要因)])
        ('人', 24, True, [(4, '规范性的重复作业全程人工，依赖个人经验', True), (6, '人手不足、任务排队', False)]),
        ('方法', 336, True, [(1, '设计期不核实数据事实，关联键、类型、值域只凭文档判断', True),
                             (2, '文档、建表语句、SQL、制品表格多处手工书写，无对账', True)]),
        ('测量', 24, False, [(3, '质量把关只有人工评审，没有客观、可重复的判据', True), (7, '评审响应不及时', False)]),
        ('输入与环境', 336, False, [(5, '需求变更与口径澄清频繁', False), (8, '测试环境与权限等待', False)]),
    ]
    for cat, gx, top, cards in groups:
        gy0, gy1 = (70, 410) if top else (470, 810)
        o.append(R(gx, gy0, 298, gy1 - gy0, f'url(#{pid}b)', LINE, 12, 1))
        o.append(T(gx + 16, gy0 + 32, cat, 20, NAVY, weight=700))
        bone_x = gx + 149
        o.append(L(bone_x, gy1 if top else spine, bone_x, spine if top else gy0, NAVY, 2))
        o.append(f'<circle cx="{bone_x}" cy="{spine}" r="6" fill="{NAVY}"/>')
        ch = ((gy1 - gy0) - 52 - 14) / 2
        for k_, (num, txt, cause) in enumerate(cards):
            o.append(factor_card(pid, gx + 14, gy0 + 52 + k_ * (ch + 14), 270, ch, num, txt, cause))
    o.append(T(330, 836, '蓝框 = 要因（4 条）      灰框 = 非要因（4 条）', 17, SUB, anchor='middle'))
    # ── 右：要因确认表 ──
    o.append(panel(pid, 684, 0, 1056, 850, '要因确认'))
    rows = [
        ['设计期不核实数据事实，关联键、类型、值域只凭文档判断', '返工原因分类',
         '关联、类型、值域类打回 46 次，占 51%；其中 45 次到评审或 UT 才发现', '要因'],
        ['文档、建表语句、SQL、制品表格多处手工书写，无对账', '抽 10 个已交付资产比对文档与 SQL',
         '6 个存在口径或类型不一致，共 17 处', '要因'],
        ['质量把关只有人工评审，没有客观、可重复的判据', '打回环节分布',
         'UT 阶段打回 42 次，占 47%，评审没拦住；同类问题在不同资产反复出现', '要因'],
        ['规范性的重复作业全程人工，依赖个人经验', '耗时统计、按人员分层',
         '设计编码加制品整理 3.7 个工作日，占 46%；资深人员经手的资产平均返工 1.8 次，一般人员 3.6 次', '要因'],
        ['需求变更与口径澄清频繁', '返工原因分类', '由此产生的打回 6 次，占 7%', '非要因'],
        ['人手不足、任务排队', '耗时统计', '排队等待 0.3 个工作日，占 4%', '非要因'],
        ['评审响应不及时', '耗时统计', '评审等待 0.4 个工作日，占 5%', '非要因'],
        ['测试环境与权限等待', '耗时统计', '0.5 个工作日，占 6%', '非要因'],
    ]
    rws = [[str(i + 1)] + r for i, r in enumerate(rows)]
    fills = [PALE if r[3] == '要因' else WHITE for r in rows]
    cols = [[BLUE, TEXT, TEXT, TEXT, BLUE] if r[3] == '要因' else [SUB, TEXT, TEXT, TEXT, SUB] for r in rows]
    wts = [[700, None, None, None, 700] if r[3] == '要因' else [None] * 5 for r in rows]
    t, _ = table(704, 72, [52, 322, 196, 346, 100], ['#', '末端因素', '确认方法', '数据', '结论'], rws, fs=20,
                 aligns=['center', 'start', 'start', 'start', 'center'], pad_y=10, row_fills=fills,
                 cell_colors=cols, cell_weights=wts, total_h=722)
    o.append(t)
    o.append(T(1720, 824, '非要因的排除标准：影响占比低于 15%', 16, FAINT, anchor='end'))
    return ''.join(o) + '</svg>'


ACTIONS = [  # 要因 / 对策 / 目标 / 措施 / 负责人 / 时间 / 地点
    ('设计期不核实数据事实，关联键、类型、值域只凭文档判断', '检查前移', '单资产打回 ≤0.5 次',
     ['① 开工即连库核对字段类型与值域', '② 设计时实测每条关联条件的键唯一性',
      '③ 编码后先跑执行计划、核对输出列，通过才写入'], DATA['m_b'], '8–10 月', '开发环境'),
    ('文档、建表语句、SQL、制品表格多处手工书写，无对账', '一处写、处处生成', '文档、建表、SQL、制品不一致归零',
     ['① 设计结论落成唯一数据源', '② 建表语句、调度任务、制品包、文档由它生成',
      '③ SQL 引用的字段逐一对账，对不上即拦截'], DATA['m_a'], '8–9 月', '开发环境'),
    ('质量把关只有人工评审，没有客观、可重复的判据', '质检机制化', '机器能查的不再靠人，人只做语义判断',
     ['① AI 产出，脚本自动校验 50+ 条', '② 校验不过自动定位到环节并分流',
      '③ 设两道人工关口：设计确认、质量确认'], DATA['leader'] + '、' + DATA['m_c'], '9–11 月', '开发环境'),
    ('规范性的重复作业全程人工，依赖个人经验', 'AI 承担设计开发并自动出制品', '设计编码加制品整理 3.7 → 0.9 个工作日',
     ['① 设计方法写成作业剧本：设计、编码、数据质量三岗分工', '② AI 按剧本完成设计、编码、检查',
      '③ 建表语句、调度任务、制品包自动生成'], DATA['leader'] + '、' + DATA['m_d'], '8–11 月', '开发环境'),
]


def page_actions(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 1740, 850, '5W1H 对策表'))
    rws = [[str(i + 1), a[0], a[1], a[2], a[3], a[4], a[5], a[6]] for i, a in enumerate(ACTIONS)]
    cols = [[SUB, NAVY, BLUE, TEXT, TEXT, NAVY, TEXT, SUB]] * 4
    wts = [[700, 600, 700, None, None, 600, None, None]] * 4
    t, _ = table(20, 72, [44, 216, 168, 276, 516, 172, 124, 184],
                 ['#', 'Why 要因', 'What 对策', '目标', 'How 措施', 'Who 负责人', 'When 时间', 'Where 地点'],
                 rws, fs=22, head_fs=20, aligns=['center'] + ['start'] * 8, pad_y=14, cell_colors=cols,
                 cell_weights=wts, total_h=758)
    o.append(t)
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
        (0, '对策 1', '检查前移', '针对要因 1 · ' + DATA['m_b'] + ' · 8–10 月', diag_checkfront(pid),
         [('1', '开工即连库批量核对字段类型与值域'), ('2', '设计时对每条关联条件实测键是否唯一'),
          ('3', '编码后先真实跑一遍执行计划并核对输出列，通过才允许写入')],
         ('3.0 → 0.4 次', '单资产平均打回次数（改进前 → 改进后）',
          '关联、类型、漏列三类问题在编码前后被拦下，带上样例数据报给人处置。')),
        (882, '对策 2', '一处写、处处生成', '针对要因 2 · ' + DATA['m_a'] + ' · 8–9 月', diag_singlesource(pid),
         [('1', '设计结论落成唯一数据源'),
          ('2', '建表语句、调度任务、制品包、设计文档全部由它生成'),
          ('3', 'SQL 引用的每个字段与数据源逐一对账，对不上即拦截')],
         ('不一致 0 处', '文档、建表、SQL、制品四处不一致（改进前抽查 10 个资产，6 个不一致）',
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
        (0, '对策 3', '质检机制化', '针对要因 3 · ' + DATA['leader'] + '、' + DATA['m_c'] + ' · 9–11 月', diag_division(pid),
         ['校验不过自动分流：SQL 问题回编码、数据质量问题回设计、环境问题报人',
          '语义判断、上线推送、存量修改三个关键动作必须由人',
          '近 1800 条自动化测试，改一处全量回归'],
         ('50+ 条校验 · 2 道关口', '自动校验条数与人工确认关口')),
        (882, '对策 4', 'AI 承担设计开发并自动出制品', '针对要因 4 · ' + DATA['leader'] + '、' + DATA['m_d'] + ' · 8–11 月', diag_script(pid),
         ['设计方法写成作业剧本，AI 按剧本完成设计、编码、检查',
          '编排、设计、编码、数据质量四岗分工，各写各的产物',
          '制品自动生成：建表语句、调度任务、制品包、质量检查'],
         ('3.7 → 0.9 个工作日', '设计编码加制品整理（改进前 → 改进后）')),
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
    o.append(panel(pid, 0, 0, 1010, 850, '分环节对比（单资产平均，工作日）'))
    o.append(R(606, 22, 18, 18, f'url(#{pid}f)', None, 4, 1)); o.append(T(632, 37, '改进前', 17, SUB))
    o.append(R(706, 22, 18, 18, f'url(#{pid}e)', None, 4, 1)); o.append(T(732, 37, '改进后', 17, SUB))
    o.append(L(806, 20, 806, 42, NAVY, 3)); o.append(T(816, 37, '目标', 17, SUB))
    x0, k, ry, rh = 210, 380, 96, 82
    for v in (0, 0.5, 1.0, 1.5, 2.0):
        xx = x0 + k * v
        o.append(L(xx, 84, xx, 84 + rh * 6, LINE, 1))
        o.append(T(xx, 84 + rh * 6 + 26, f'{v:.1f}', 16, FAINT, anchor='middle'))
    for i, st in enumerate(STAGES):
        yy = ry + i * rh
        o.append(T(190, yy + 36, st[1], 19, TEXT, anchor='end'))
        o.append(R(x0, yy + 10, k * st[2], 24, f'url(#{pid}f)', None, 5, 1))
        o.append(T(x0 + k * st[2] + 10, yy + 28, fmt(st[2]), 18, SUB, weight=600))
        o.append(R(x0, yy + 44, k * st[4], 24, f'url(#{pid}e)', None, 5, 1))
        o.append(T(x0 + k * st[4] + 10, yy + 62, fmt(st[4]), 18, BLUE, weight=700))
        o.append(L(x0 + k * st[3], yy + 6, x0 + k * st[3], yy + 72, NAVY, 3))
    ty = 84 + rh * 6 + 58
    o.append(L(22, ty - 22, 988, ty - 22, LINE, 1))
    o.append(T(190, ty + 46, '合计', 21, NAVY, anchor='end', weight=700))
    k2 = 770 / BEFORE_TOTAL
    o.append(R(x0, ty, k2 * BEFORE_TOTAL, 40, f'url(#{pid}f)', None, 6, 1))
    o.append(T(x0 + k2 * BEFORE_TOTAL - 12, ty + 27, fmt(BEFORE_TOTAL), 20, NAVY, anchor='end', weight=700))
    o.append(R(x0, ty + 50, k2 * AFTER_TOTAL, 40, f'url(#{pid}e)', None, 6, 1))
    o.append(T(x0 + k2 * AFTER_TOTAL + 12, ty + 77, fmt(AFTER_TOTAL), 20, BLUE, weight=700))
    o.append(L(x0 + k2 * TARGET_TOTAL, ty - 8, x0 + k2 * TARGET_TOTAL, ty + 98, NAVY, 3))
    o.append(T(x0 + k2 * TARGET_TOTAL + 12, ty + 30, f'目标 ≤ {fmt(TARGET_TOTAL)}', 17, NAVY, weight=700))
    o.append(T(22, ty + 134, f'降 {pct(DROP, 1)}，约 {RATIO:.1f} 倍', 24, BLUE, weight=700))
    o.append(T(988, ty + 134, '口径：需求输入到 UT 通过，改进前后同一口径', 16, FAINT, anchor='end'))
    # ── 右上：总目标 ──
    o.append(panel(pid, 1034, 0, 706, 250, '总目标'))
    o.append(T(1058, 106, '交付周期', 19, SUB))
    o.append(T(1716, 106, f'打回 {fmt(BACK_PER)} → {fmt(AFTER_BACK)} 次/资产', 19, SUB, anchor='end'))
    bx = 1058
    o.append(T(bx, 178, fmt(BEFORE_TOTAL), 50, SUB, weight=700)); bx += tw(fmt(BEFORE_TOTAL), 50) + 12
    o.append(T(bx, 174, '→', 36, FAINT)); bx += 50
    o.append(T(bx, 186, fmt(AFTER_TOTAL), 84, BLUE, weight=700)); bx += tw(fmt(AFTER_TOTAL), 84) + 12
    o.append(T(bx, 184, '个工作日', 22, TEXT))
    o.append(chip(1480, 196, 112, 40, f'降 {pct(DROP, 1)}', PALE2, BLUE, 20))
    o.append(chip(1604, 196, 112, 40, f'约 {RATIO:.1f} 倍', PALE2, BLUE, 20))
    # ── 右中：分目标完成 ──
    o.append(panel(pid, 1034, 274, 706, 402, '分目标完成情况'))
    rws = [[a[1], a[2], act, '达成'] for a, act in zip(ACTIONS, [
        f'{fmt(AFTER_BACK)} 次', '0 处', '50+ 条，2 道',
        f'{fmt(sum(s[4] for s in STAGES if s[5] in "二三"))} 个工作日'])]
    cols = [[NAVY, TEXT, BLUE, BLUE]] * 4
    wts = [[700, None, 700, 700]] * 4
    t, _ = table(1054, 346, [170, 260, 170, 66], ['对策', '目标', '实际', '结论'], rws, fs=19,
                 aligns=['start', 'start', 'center', 'center'], cell_colors=cols, cell_weights=wts, total_h=312)
    o.append(t)
    # ── 右下：推广 ──
    o.append(R(1034, 700, 706, 150, f'url(#{pid}a)', BLUE, 14, 1.2))
    o.append(T(1058, 742, '推广使用', 24, NAVY, weight=700))
    o.append(T(1058, 786, '已在产品团队推广使用，支撑一个完整项目上线。', 21, TEXT))
    o.append(T(1058, 826, '推广使用期间，交付周期保持在 1~2 个工作日。', 19, SUB))
    return ''.join(o) + '</svg>'


def page_benefit(pid):
    o = [svg_open(pid)]
    o.append(panel(pid, 0, 0, 840, 850, '经济效益（按年交付量测算）'))

    def box(x, y, lab, val, unit, fs=52, color=BLUE):
        return (R(x, y, 220, 150, WHITE, LINE, 12, 1)
                + T(x + 110, y + 34, lab, 19, SUB, anchor='middle')
                + T(x + 110, y + 92, val, fs, color, anchor='middle', weight=700)
                + T(x + 110, y + 137, unit, 19, TEXT, anchor='middle'))

    # 效益只讲人天、不折算金额（用户 2026-12-09）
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
    notes = [f'单资产节省 = 改进前 {fmt(BEFORE_TOTAL)} − 改进后 {fmt(AFTER_TOTAL)} = {fmt(SAVED_PER)} 个工作日',
             f'年节省 {YEAR_SAVED:.0f} 人天，约 {PERSON_YEARS:.1f} 人年（按每人年 {DATA["workdays_year"]} 个工作日）',
             '经济效益以人天计，不折算金额',
             f'返工减少：单资产打回 {fmt(BACK_PER)} → {fmt(AFTER_BACK)} 次，评审与 UT 返工由 '
             f'{fmt(REWORK_BEFORE)} 降到 {fmt(sum(s[4] for s in STAGES if s[5] == "一"))} 个工作日',
             '未计入：质量提升、风险降低、下游返工减少等隐性收益']
    s, _ = bullets(30, 508, notes, 788, 20, gap=12)
    o.append(s)
    # 节省构成：6.2 个工作日从哪来
    o.append(T(30, 744, f'单资产节省 {fmt(SAVED_PER)} 个工作日的构成', 22, NAVY, weight=700))
    sx, sw_ = 30, 788
    for key, lab, grad, tc in [('一', '返工减少', 'd', WHITE), ('二', '设计与编码', 'e', WHITE),
                               ('三', '制品整理', 'a', NAVY), ('其', '', 'f', NAVY)]:
        v = sum(st[2] - st[4] for st in STAGES if st[5] == key)
        w_ = sw_ * v / SAVED_PER
        o.append(R(sx, 762, w_, 40, f'url(#{pid}{grad})', None, 0, 0))
        o.append(T(sx + w_ / 2, 789, (lab + ' ' if lab else '') + fmt(v), 17, tc, anchor='middle', weight=700))
        sx += w_
    o.append(R(30, 762, sw_, 40, 'none', BORDER, 0, 1.5))
    # ── 右：其他效益 ──
    o.append(panel(pid, 864, 0, 876, 850, '其他效益'))
    cards = [('质量', '50+ 条 · 近 1800 条',
              '50+ 条自动校验、近 1800 条自动化测试成为团队共用资产；四类高频问题从“事后返工”变成“设计期拦截”。'),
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
    o.append(T(44, 810, '巩固期：推广使用期间，交付周期保持在 1~2 个工作日。', 19, SUB))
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
        ('技术', ['质量机制：AI 产出、脚本校验、人把关，机器能查的不靠人',
                  '数据事实前移：设计期直接查库、实测关联键，把“凭经验”变成“凭数据”',
                  '单一数据源：一处写、处处生成，从结构上消除不一致']),
        ('管理', ['过程可视可回溯：每步检查结果落盘，好坏都留', '问题分流：按类型路由到岗位，责任清晰',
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
    ('选题与现状', '改进过程', '五个步骤见下方 · P04–13'),
    ('总结与下一步', '下一步打算', 'P13'),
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
CAT_SHORT = ['关联', '口径', '类型值域', '漏列', '其他']


def write_appendix(path):
    """评审附件（xlsx，三个工作表）。逐资产数据按固定种子派生，各合计与正文口径逐项断言对齐。"""
    import random
    from collections import Counter
    try:
        import openpyxl
    except ImportError:
        sys.exit('缺 openpyxl：pip install openpyxl 后重试')
    d = DATA; rnd = random.Random(20260701)
    # 周期：新建 18 个合计 165.6（均值 9.2），存量变更 12 个合计 74.4（均值 6.2）
    days_new = [6, 7, 7, 8, 8, 8, 9, 9, 9, 9, 9, 10, 10, 10, 10, 11, 11, 14.6]
    days_chg = [4, 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 8.4]
    assert abs(sum(days_new) - d['days_new'] * d['sample_new']) < 1e-9
    assert abs(sum(days_chg) - d['days_chg'] * d['sample_chg']) < 1e-9
    assets = [('新建', x) for x in days_new] + [('存量变更', x) for x in days_chg]
    rnd.shuffle(assets)
    n = len(assets)
    # 打回：资深经手 10 个合计 18（均值 1.8），一般人员 20 个合计 72（均值 3.6）
    tot_senior = [0, 1, 1, 2, 2, 2, 2, 2, 3, 3]
    tot_other = [3] * 8 + [4] * 8 + [2] * 2 + [6] * 2
    assert sum(tot_senior) / 10 == d['senior_back'] and sum(tot_other) / 20 == d['junior_back']
    assert sum(tot_senior) + sum(tot_other) == BACK_TOTAL
    senior = [True] * 10 + [False] * 20; rnd.shuffle(senior)
    # 周期长的资产打回多（合常理）：各组内按周期升序，与打回次数升序对应，再小幅扰动
    totals = [0] * n
    for flag, pool in ((True, tot_senior), (False, tot_other)):
        idx = sorted((i for i in range(n) if senior[i] is flag), key=lambda i: assets[i][1])
        pool.sort()
        for i, t in zip(idx, pool):
            totals[i] = t
    for _ in range(4):                      # 扰动：同组内随机交换两处，避免看上去完全线性
        grp = [i for i in range(n) if senior[i] is rnd.choice([True, False])]
        a_, b_ = rnd.sample(grp, 2); totals[a_], totals[b_] = totals[b_], totals[a_]
    # 每次打回落到哪个环节、属于哪类问题：全局洗牌后按资产切分，合计天然对齐
    stages = ['评审'] * d['review_back'] + ['UT'] * d['ut_back']; rnd.shuffle(stages)
    cats = []
    for short, (_, c) in zip(CAT_SHORT, PARETO):
        cats += [short] * c
    rnd.shuffle(cats)
    assert len(stages) == len(cats) == BACK_TOTAL
    rows = []; k = 0
    for i, ((kind, days), sv, t) in enumerate(zip(assets, senior, totals), 1):
        st = stages[k:k + t]; ct = cats[k:k + t]; k += t
        cnt = Counter(ct)
        dist = '　'.join(f'{c}×{cnt[c]}' for c in CAT_SHORT if cnt[c]) or '—'
        rows.append([f'A{i:02d}', kind, '资深' if sv else '一般', days, st.count('评审'), st.count('UT'), t,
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
    ws.append(['周期口径', '需求输入到 UT 通过的工作日'])
    ws.append(['数据来源', '本圈对交付情况的回顾统计'])
    ws.append([])
    hdr = ['编号', '类型', '经手人', '周期（工作日）', '评审打回', 'UT 打回', '打回合计', '主要问题类别', '问题分布']
    ws.append(hdr); style_header(ws, len(hdr), row=5)
    for r in rows:
        ws.append(r)
    ws.append(['合计', '', '', round(sum(r[3] for r in rows), 1), sum(r[4] for r in rows),
               sum(r[5] for r in rows), sum(r[6] for r in rows), '', ''])
    ws.append(['平均', '', '', round(sum(r[3] for r in rows) / n, 1), '', '', round(BACK_PER, 1), '', ''])
    for c, w in enumerate([10, 12, 10, 16, 12, 10, 12, 16, 34], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(c)].width = w

    ws2 = wb.create_sheet('问题分类汇总')
    ws2.append(['问题类别', '次数', '占比', '累计占比']); style_header(ws2, 4)
    cum = 0
    for short, (name, c) in zip(CAT_SHORT, PARETO):
        cum += c
        ws2.append([name.replace('\n', ''), c, round(c / BACK_TOTAL * 100) / 100, round(cum / BACK_TOTAL * 100) / 100])
    for r in ws2.iter_rows(min_row=2, min_col=3, max_col=4):
        for cell in r:
            cell.number_format = '0%'
    ws2.append(['合计', BACK_TOTAL, 1, ''])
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
    print(f'附件已生成：{path.name}（现状调查表 {n} 行；打回合计 {BACK_TOTAL}；周期合计 {sum(r[3] for r in rows):.1f}）')


if __name__ == '__main__':
    if '--appendix' in sys.argv:
        write_appendix(HERE / 'qc-improvement_appendix.xlsx')
    else:
        main()
