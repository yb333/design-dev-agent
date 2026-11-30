# AGENTS.md — 设计开发 Agent 工作指南

> 新会话先读这个文件 + `CLAUDE.md`（全局认知）+ `skills/new-pipe/SKILL.md`（新建编排剧本，唯一源）+ `docs/integration-contract.md`（总控对接契约）。
> 本文件聚焦**当前实际结构**和**容易踩坑的约定**。CLAUDE.md / README.md 部分内容滞后于实际代码，以本文件为准。

---

## 这是什么

数据交付全流程（DDLC）中游段：一个 agent 连续完成「粗设计 → 细设计 → 编码 → UT」。输入 RS（需求 spec），输出 TS 制品包（ts.json/ts.md）+ 四件套制品（DDL/术加 ETL/LTS 调度/DQ）。

三条红线：语义判断不自主（人定）/ 推生产不自主（人推）/ 重写不自主（只精确修改）。

---

## 当前实际结构（以此为准）

```
skills/
├── dws-design/          # 设计 skill（designer agent 用）
│   ├── scripts/         # assemble_ts.py(渲染器已下沉shared/render_md保名re-export) assemble_ts_opt.py(opt侧用;★baseline_design段2026-11-04[designer存量设计还原必填拦空→装配v2.design→ts.md完整]+ts.md渲染失败fail loud[旧WARN被长流程吞致md缺位漂到闸口,内网实报];★change_log变更记录2026-11-05[--change-request追加固定表格行:需求编号=version/上线日期·责任人留空人补,跨轮累积,render_md渲染章节];new_joins条件键=join_on[YAML裸on键解析成布尔True——模板自检测试实报雷]) explore.py check_field.py(字段查证,designer自有入口) pick_targets.py(字段清单取料,designer自有入口)
│   ├── assets/          # ts-template.json design-decisions-template.yaml（运行时模板——内网 agent 仅可达装好的 skill，必须随 skill 走）
│   └── references/      # incremental-playbook.md complexity-playbook.md
├── dws-coding/          # 编码 skill（coder agent 用）
│   ├── scripts/         # check_sql.py slice_ts.py pick_fields.py（reorder_select 已退役 2026-11-06：写路径统一按名投影包裹,投影序与 INSERT 对齐无关——平台实证同款）（视图=F表配套镜像非规则，is_view_step 概念已清除）
│   └── assets/          # etl-templates.md（coder 运行时模板；config 案例三件已挪 docs/templates/examples/）
├── dws-dq/              # DQ 检查设计与实现 skill（★dws-dq-producer 专用，2026-09-14 DQ 拆分：一体产 dq.json+SQL，断言式翻译/对比式独立重算；工具=pick_dq_context/assemble_dq）
│   ├── scripts/         # pick_dq_context.py(producer 自有入口,对齐 check_field/slice_ts 模式:三件套取料——RS需求+目标结构+mapping确定性闭包+存疑显式标记+--query/--field深挖服务) assemble_dq.py(★DQ校验渲染器=唯一校验入口:producer直产dq.json——校验[N_DQ1/4/5/9/10:RS对照+declined甄别/引用对账禁tmp/幻觉列/SQL风格项(schema前缀·业务键输出列·SELECT*,2026-09-15吸收check_sql --dq)]+补全+ts.md DQ表格追加渲染[含declined建议不做段],评审只看ts.md;schema_cache缺省自动定位_internal/。2026-09-21 归位自 new-pipe——producer 岗位工具写完即跑,engineer 收卷对账不过时兜底重跑)
│   └── assets/          # dq-template.json(dq.json 最薄形态唯一源,落盘前必读)
├── new-pipe/            # ★ 新建编排剧本 skill（dws-engineer 加载执行：预处理→设计→DQ并行→闸口①→编码→UT→闸口②→制品）
│   └── scripts/         # check_env.py(步骤0环境探针:指纹/文件/python/依赖对账,两剧本共用/opt跨引用) precheck.py gate_summary.py(决策填值器已下沉 shared)
                         #   dispatch_plan.py(执行计划含dq行——读ts.meta.dq_required[装配自rs_input],2026-09-22:DQ内容拆分后在计划中隐形致按清单发起漏4c) assemble_export.py(含LTS制品生成,2026-09重写;跨集群depTaskId直读config dep_task_ids表;dq任务行被动适配读dq.json) ut_precheck.py(6a预检:EXPLAIN全量+计划两门槛+describe列序对账+DQ兜底[RS有需求但dq.json缺失fail loud]) ut_execute.py(DQ段读dq.json,旧ts.dq_rules兼容) ut_diagnose.py(类型诊断,ut_execute用)
                         #   diagnose_fanout.py(关联发散定位,UT回路6b:按声明条件逐表查键唯一+实锤+filter承重墙+驱动表自检)
├── opt-pipe/            # ★ 优化编排剧本 skill（dws-engineer 加载执行：基线→增量设计→围栏→SQL围栏→UT→制品patch→归档）
│   ├── scripts/         # preprocess_opt.py(步骤1:v3变更记录驱动;--rs可选2026-11-04对齐新建无RS模式[_no_rs_mode标记+warn,版本锚定主源本就在mapping变更页签];★2026-11-04实报三修:变更记录解析保留原形[数据值不预归一,比较点双侧lower——修change_request小写别名与SQL大写漂移]+alias展示对齐SQL落笔权威[align_alias_case]+backfill预处理派生derive_backfill[F表规则全truncate_table→自动no——回刷问题域为空不再走designer推翻默认+闸口确认];全量mapping解析/静态检查已收敛shared单点2026-10-22;★designer输入面预计算2026-10-23批1[认知链]:baseline_view=decisions语言地图[锚点/规则拓扑/语义空位▢——adopt有值/逆向空位由数据存在性呈现]+build_alias_map别名对照[SQL实际别名=落笔权威,designer禁读SQL原文]+build_placement_hints落位预判[直挂/穿中间表/新来源三态→change_request.placement_hints]) precheck_opt.py(步骤1b优化预检:只检新增子集) gate_summary_opt.py(闸口①'材料确定性产出) fence_check.py sql_fence.py(fence库;标识符大小写归一2026-11-04:normalize_identifiers双侧同一变换[oracle折非引号标识符,引号保持]+投影键/JOIN键/声明集lower——入册准则违例修) sql_fence_check.py ut_opt.py(★2026-10-26统一UT重构:opt编排壳[★UT结构序列2026-11-11定序:回退→CREATE新表[apply_new_table_creates——此前首次CREATE无执行路径]→ALTER→I视图重建[rebuild_i_view——实报镜像不重建UT全绿但视图缺新列]→EXPLAIN/写路径;围栏时效+★回退步骤2026-11-04问题4/5:两段职责2026-11-05定调[运行时TRUNCATE空表起步(UT语义,非交付件)+执行rollback_*.sql纯DDL逆(列级/新表DROP)]先回变更前状态再ALTER,逐句容忍首次+档案零回退;ALTER逐句判定+EXPLAIN单侧+★列存在性对账2026-11-04问题7层1:describe列⊆表结构拦幻觉列,表有列SQL不产差集披露,序不比对——逆向档tables序[物理序]与SQL投影序独立来源常态错位;写路径列清单=describe实际输出序column_order],写路径/资产检查run_ut_check全集[主键审计豁免移除——UT是资产质量门]/DQ全走共享内核;merge族幂等第二遍;双跑对比退役[ROI拍板:SQL围栏AST级更严+主键全集替代,纵深代价已知];参数替换三执行点接线2026-10-23补漏[EXPLAIN/写路径/DQ全过substitute_params——重构时opt侧漏接裸跑;平台变量{constants,值}来源标记解析单点run_ut._platform_default]) dq_impact.py(★DQ影响分析:变更字段∩锚定/变更来源∩compare_sources→重做清单,确定性集合运算,步骤3.5)
                         #   assemble_ddl_opt.py(★DDL一步产2026-11-11合并[变更执行件+档案物料--archive-outdir一次原子产出——两动作事务型,此前assemble_ddl另跑一遍致'跑了两次DDL'编排困惑;新表CREATE进build执行件——此前只有回退DROP首次CREATE无执行路径];产ALTER变更单+I视图重建+★ddl_rollback/回退脚本=纯DDL逆2026-11-05定调[TRUNCATE移出交付件归ut_opt运行时执行;存量表DROP COLUMN/MODIFY旧类型,新表DROP;覆盖面=alter表∪全部规则目标表;build现场件档案零回退]) audit_ingest.py(★入料审核门:契约进门验[我方权威schema v2.1]/资产对账/变更冲突前移三选一路由/台账对账两向/mapping页签解析失败独立路由;**v2唯一——v1 facts审核分支已随一波换彻底退役2026-11-04,遇asset_facts fail loud**) assemble_ts_baseline.py(审核后建档=**ts草稿逐字copy零解析**[★草稿dq段剥出archive/dq.json 2026-11-11 R2——平台制品零翻译投影,rule_number=身份键,dq_impact由此接通无RS亦走变更驱动][_archive_ts_draft:守门+契约进门验+ts.json草稿原样/_reverse随档单文件自足/etl=query_sql逐字/★首档ts.md成对2026-11-04:shared/render_md降级渲染,design段占位待首轮优化还原];**v1 facts组装路径已退役2026-11-04一波换彻底**,遇asset_facts fail loud指引) artifact_patcher.py baseline_contract.py(契约校验库,支持1.0-1.2) diagnose_fanout_opt.py(关联发散定位+**--placed闸口①'断言对照**2026-10-23批2:增量血缘路径规则[落位∪中间表产出∪口径修改所在]maker断言·checker实证,断言键alias/table双认,其余存量冻结不测)
│   └── schemas/         # ts_draft_v2.schema.json+ts_draft_v2.example.json+ts_sample_forward.json(★v2 草稿契约交付包四件套——权威在我方,逆向侧 vendor[方向反转];完整结构权威=ts-template.json;正向全貌靶=真装配产出 golden 守护[逆向侧点名要的];含 _reverse 段/物理属性恢复槽位/evidence 旁证封闭集[分布键禁入];test_ts_draft_contract 守契约+样例+正向样本确定性[三 hash seed 验证])
└── design-dev-shared/   # ★ 公共设施：共用入口 + 公共库（纯代码库无 SKILL.md——路径锚点职能已由 new-pipe/opt-pipe 的 Base directory 承接，install 单独拷）
    └── scripts/         # ★ 共用入口（>1 消费者才留这，2026-09 按消费者归位定调）：
                         #   preprocess.py(两剧本共用;probe产出根锚定2026-11-05定稿[锚=用户启动目录cwd无条件,ddlc_abs绝对路径传全程;嵌套锚定守卫:cwd在交付树内确定性上溯——相对路径随cwd漂移实报];★全仓唯一实现三件2026-10-22:clean_excel_column列名归一/parse_mapping_sheets全量两页签解析/check_mapping_static静态检查——precheck与preprocess_opt同一实现同一语义) sql_clean.py(★平台SQL解析预处理链vendor拷贝2026-10-22:权威在analyzer仓engine[版本8d41a04],剔注释/DWS特有语法/占位符量化,oracle方言——sql_fence围栏parse门票;指纹联锁test_vendor_sync盯漂移,修复改彼侧再re-vendor) check_db.py(两剧本共用) assemble_ddl.py(new-pipe直调+opt侧assemble_ddl_opt import其generate_ddl/generate_i_view库函数;--skip-rollback已退役2026-11-11[opt档案物料并入assemble_ddl_opt --archive-outdir一步产,参数无消费者随一波换彻底删除]) resolve_appid.py(查appid,被preprocess/assemble_export import)
                         #   ★ 公共库（被多方 import）：
                         #   dws_db.py(连库) config_paths.py(★config路径集中) run_ut.py(UT函数库,无main,含dq_filename/load_dq_rules[dq.json优先,旧ts.dq_rules兜底];★UT写路径内核2026-10-26统一UT:execute_write_path[预处理+wrap_write真形态+r.success判定分流——opt契约误解病灶根治位]+verify_merge_idempotent[merge族幂等第二遍:WHEN MATCHED覆盖+重跑安全镜像]+无条件MERGE fail loud[旧1=1静默兜底退役];★INSERT列清单双权威2026-11-04问题7层1:column_order[opt=SELECT实际输出序describe实测,存在性对照结构源拦幻觉列]/缺省=新建结构源序语义不变) type_compat.py(类型兼容) render_md.py(★ts.md人读投影渲染器,2026-11-04自assemble_ts下沉——三消费者dws-design/assemble_ts[_opt]+opt-pipe/assemble_ts_baseline[首档md];形态容错:逆向/v2草稿无design段降级渲染占位+business_key表级回退+字段数/字段逻辑回退三桶+design.baseline_design[opt designer存量设计还原]渲染)
                         #   sql_parse.py(SQL文本解析原语) dws_standards.py(审计字段标准常量) ts_compat.py(ts结构兼容:分桶原语+旧结构升级) schema_query.py(字段查询能力层:check_field/pick_fields内核)
                         #   lts_task_paths.py(调度任务路径解析,2026-09-14自assemble_ts抽出——assemble_ts[f/view/init]+assemble_dq[dq]两消费者)
                         #   eval_workbench.py(★评估清单草稿生成器,2026-09-17:纯rs_input确定性派生,预填表单/slot-filling——双消费者preprocess[view评估清单段]+explore[--eval内部重拉],同源必然一致)
                         #   ★ 预检/计划检测原语（2026-09-04 下沉，new-pipe 与 opt-pipe 共用——precheck/ut_precheck re-export 同名零破坏）：
                         #   risk_checks.py(类型风险检测/决策骨架校验/值域探测/键值采样) schema_cache.py(表结构缓存设施;★键契约=cache_key单点2026-11-10[文件/内存跨界一律走cache_key/load_cache_tables禁handcraft拼键;save兜底tuple键自动转+写失败stderr留痕——实报tuple键裸塞json炸被吞致opt侧静默不落盘+消费点全哑火])
                         #   explain_check.py(执行计划两门槛解析) fill_type_risk_decision.py fill_join_risk_decision.py(决策填充共用入口)
                         #   archive_writer.py(档案两动作:new-pipe 收尾 adopt 交付建档/opt advance 收口推进——2026-09-07 双消费者归位;advance 前置清_internal+ddl_rollback 2026-11-05[档案零回退不变量机器化——副产/误拷拦在进档前])
                         #   ★ 分层铁律：shared 只 import shared + 标准库/三方库，绝不 import 任何 skill 目录；
                         #     skill 脚本（design/coding/new-pipe/opt-pipe）只能 import 自己目录 + shared，pipe 之间不互 import（test_layering AST 守护）
├── dws-distill/         # ★ 存量设计蒸馏（维护者离线工具，不在交付流程内；2026-11-27 建，2026-11-30 改为 AI 逐资产阅读）：AI 读每个资产的加工代码写"资产卡"（脚本调度无界面 run：并发/进度/续跑）→ 汇总归纳"现网怎么拆、为什么"；脚本管数 AI 管意思。另留脚本统计版 census 作对照。方法见 docs/distill-design.md
│   ├── SKILL.md         # 定位/人怎么跑/阅读员与小结员/查询与校验/产物与出网纪律/消费键
│   ├── distill.bat      # 双击入口（菜单：出资产卡·出试点小结·看进度，问输入输出目录；随 skill 全局安装）
│   ├── assets/          # asset-card-template.json（资产卡模板=卡片结构唯一源）
│   ├── references/      # reader-guide.md（阅读员读法——试点期主要调的提示词）
│   └── scripts/         # distill.py(CLI 入口+--ask 菜单：read/status/digest/mask/summarize/peek/check/card/census/show) distill_read.py(出卡调度：并发·进度·续跑·超时重试·锁+任务书+跨资产索引+试点导出) distill_peek.py(查询工具：overview/rule/fields/comments/guide/template，超长分段) distill_card.py(资产卡：校验·渲染·遮名) distill_model.py(资产模型：规则序列/规则之间/字段/注释) distill_features.py(发现校验草稿+逐步骤/逐资产特征+种子词典 v0) distill_report.py(脚本统计版：假设对表/规律分级/分半检验/泄漏扫描)
agents/                  # dws-engineer.md(编排:身份+权限+契约参数+铁律) dws-designer.md dws-coder.md dws-dq-producer.md(★DQ翻译者+独立实现者,2026-09-14拆分)（subagent 定义：身份+权限+skill指针+工具清单；逆向不设岗——资产事实包生成=零AI确定性通道，engineer 直调逆向入口，v1.7 定调 2026-10-14）
commands/new-pipe.md     # 薄壳入口（frontmatter agent: dws-engineer + 一行加载 new-pipe skill——人手工 /new-pipe 用；生产走 Task 直连）
commands/opt-pipe.md     # 薄壳入口（同上，加载 opt-pipe skill）
commands/distill.md      # 薄壳入口（人手工 /distill 用：加载 dws-distill skill，参数原样透传；不指定 agent，当前会话直接跑）
commands/distill-read.md # 薄壳入口（阅读员：由 distill.py read 逐资产经无界面 run 调起，非交互、不设专门 agent；指令在输出目录的任务书里）
commands/distill-summarize.md  # 薄壳入口（小结员：由 distill.py summarize 经无界面 run 调起，读遮名卡片写小结；非交互）
skills/dws-design-opt/   # 优化设计 skill（薄：读 baseline_view+change_request→增量 decisions→assemble_ts_opt）
skills/dws-coding-opt/   # 优化编码 skill（薄：以 baseline SQL 为底稿加列，老列不动）
# archives/ 已退役（2026-09 目录定调）——档案=ddlc_design_dev/archive/ 单目录当前态（入 git 白名单，演进史=git 提交历史）
install.py               # 装 skill/agent/command 到 ~/.config/opencode/
eval-suite/              # 评测套件（v1 + v2，独立工程；eval.sh/eval.bat 交互式菜单入口）
tests/                   # pytest（conftest.py 把七个 scripts 目录加进 sys.path：design/coding/dq/shared/new-pipe/opt-pipe/distill）
10_project_deliver/      # 运行时产出（gitignore，本地重跑覆盖）
docs/                    # architecture/specs/templates/output 示例 + tool-registry.md(★ 工具注册表)
```

### agent 索引

> agent 定义 = 岗位（身份+权限+skill 指针+工具清单）；工作流权威在各自的 SKILL.md，工具详情在 `docs/tool-registry.md`。agent.md 不复述工作流（避免双写漂移）。

| agent | 职责 | skill | 能调的工具（详见 tool-registry.md） | 能写 |
|-------|------|-------|----------------------------------|------|
| **dws-engineer** | 设计开发段**编排+质检**：契约参数→加载剧本→调管线脚本→起 designer/producer/coder→跑确定性验证产事实→按分流表路由问题→守闸口（判断=分流不定罪，定罪归闸口人） | new-pipe / opt-pipe（按模式路由） | check_env（步骤0探针）；管线脚本经 bash python 调（不属 agent 工具） | `ddlc_design_dev/**`（含 opt/ 优化现场与 archive/ 档案） |
| **dws-designer** | 设计判断（纯主线，无 DQ），产 design_decisions.yaml | dws-design / dws-design-opt（按任务路由） | assemble_ts（组装）/ assemble_ts_opt（opt 组装）/ explore（评估层唯一动作 --eval：草稿随 view 预置→stdin 答案合并→存在性+唯一性流水线→评估结果随回复上报）/ check_field（引用确认器）/ pick_targets（字段清单取料） | `_internal/design_decisions.yaml` |
| **dws-dq-producer** | ★DQ 翻译者+独立实现者（2026-09-14 拆分）：断言式翻译+对比式独立重算，**直接产 dq.json+SQL**（两跳并一跳 2026-09-15，无 decisions 中间产物）；身份级纪律=输入隔离（不读 design_logic/ETL SQL）/歧义不拍板标注上交/检查成本自约束 | dws-dq | pick_dq_context（三件套取料+--query/--field 深挖）/ assemble_dq（唯一校验入口——写完即跑，2026-09-15 合并 check_sql --dq） | `dq/*.sql`、`build/dq.json` |
| **dws-coder** | 单规则加工 SELECT（DQ 已拆归 producer） | dws-coding / dws-coding-opt（按任务路由） | slice_ts / pick_fields / check_sql（投影重排已退役 2026-11-06：写路径按名投影包裹序无关） | `etl/*.sql` |

> ★ **上报路由统一（2026-09-15 定调+复调）**：子 agent（designer/coder/producer）的问题一律**上报调用方 engineer**——两通道：回复内结构化上报（常态；阻塞=首行 ⚠ 标记后结束会话，question 已 deny：源码级查证其机制只会直连人/子会话调用挂死，两种都坏）/结构化产物字段（歧义/declined 随材料上交）。engineer=**第一响应人**（上报处理协议四步：核实→诊断方向→影响评估→路由，永不裸转发——身份层定调+方法手册 new-pipe/references/report-triage.md，opt 跨引）：表内确定性技术回路直接恢复会话修（不问人），语义/表外带四件套（实测事实+根因方向+影响+选项）给人，人答案经 engineer 回子 agent。engineer 不代答语义决策（红线 L3 归闸口人）。

> ★ 管线脚本（preprocess / precheck / gate_summary / assemble_* / ut_* / check_db 等）**调用方都是剧本（new-pipe / opt-pipe SKILL 编排）**，不是 agent——**2026-09 按消费者归位定调**：单一消费者的管线脚本住自己 pipe 的 scripts（precheck/ut_*→new-pipe，fence/ut_opt→opt-pipe），多于一个消费者的共用入口+公共库住 `design-dev-shared/scripts`（preprocess/check_db/assemble_ddl + dws_db/run_ut/sql_parse 等）。权限层两个 agent 都是 `python *` 全放行 + skill 白名单，真正约束 agent 行为的是 **SKILL.md 工作指引**，不是权限。

> 注：`dws-run.py` 在根目录但已不是核心入口，编排走 dws-engineer（剧本 skills/new-pipe/SKILL.md，入口 Task 直连或 /new-pipe 薄壳）；根目录另有 `sync_to_team.py/.sh/.bat` + `SYNC-GUIDE.md`（本仓→内网仓同步工具，用户手工操作，与 pipe 无关）。

---

## 产出目录约定（★ 关键，常被搞错）

所有产出在 `10_project_deliver/{appid}/{schema}/{资产名}/ddlc_design_dev/build/` 下（建造工作区，2026-09-07 目录定调：流程中位置不漂移，闸口②确认后 adopt 提取本源件生成 `../archive/` 档案+MANIFEST，build/ 剩余定格建造现场；appid/schema 两层按 schema 从 schema_apps.json 查；resolve_appid.py 查 appid）。**对外产出 vs 过程产物严格分开放**：

```
ddlc_design_dev/
├── build/               ← 建造工作区（new-pipe 流程中的一切产出）
│   ├── ts.json / ts.md      ← 对外（主线设计；ts.md 含 DQ 章节追加渲染；确认后进档案）
│   ├── dq.json              ← 对外（DQ 元数据唯一源：模式/锚定声明/比对来源/歧义/waived+dq 调度任务；无 DQ 需求则无此文件）
│   ├── etl/                 ← 对外（coder 的 SELECT，R0001.sql）
│   ├── ddl/                 ← 对外（脚本生成的建表 DDL）
│   ├── dq/                  ← 对外（DQ 检查 SQL）
│   ├── ut_report.md         ← 对外（UT 报告，给人看）
│   ├── export/              ← 对外（平台制品包 xlsx，UT 通过后才生成）
│   └── _internal/           ← ★ 过程产物（验证完就没用，不对外）
├── archive/             ← 资产档案（闸口②确认后 adopt 生成；见「优化场景」节）
└── opt_{YYYYMM}/        ← 优化现场（有优化时才有）
    ├── rs_input.json              # 预处理产出（完整，给脚本读）
    ├── rs_input_view.json         # 预处理产出（compact 紧凑视图，给 designer 读）
    ├── design_decisions.yaml      # designer 的设计决策
    ├── ut_precheck_result.json    # UT 预检结果（步骤6a 写，6b 读）
    ├── ut_report.txt              # 执行器内部报告
    ├── ut_sql/                    # UT 执行的实际 SQL 落地（每规则一个文件，debug 用）
    └── diagnose/                  # 数据质量诊断的临时产物
```

**易错点**：
- **产出根=用户启动目录（probe cwd）无条件，产出路径一律绝对**（probe 输出 `ddlc_abs`；2026-11-05 实报与修正定稿：skill 全局安装、用户在任意文件夹启动 opencode 该文件夹即根——无仓指纹概念，首版误加 .git/skills 指纹校验已删；相对路径随 cwd 漂移是实报根因；嵌套锚定守卫：cwd 自身/祖先叫 10_project_deliver=确定性上溯到树外再锚）。
- `ut_precheck_result.json` 放 `_internal/`，**不是** ts.json 同级。ut_precheck.py 默认写这、ut_execute.py 默认读这，且读不到会 **fail loud（退出码2）**，不再静默返回空导致全跳过。
- 临时分析脚本/中间结果统一放 `_internal/diagnose/`，后续提炼成标准脚本。
- 代码默认路径用 `ts_path.parent / "_internal" / "..."`，不要硬编码到 `ts_path.parent` 根下。

---

## 核心流程（new-pipe 剧本步骤，skills/new-pipe/SKILL.md）

1. **预处理**：preprocess.py 转 rs_input.json（完整，给脚本读；含 schedule.incremental_tables 解析自 RS 增量表段）+ rs_input_view.json（compact 紧凑视图，给 designer 读，省 70%）→ precheck.py 校验输入完整性 + **连库校验字段类型**（pg_catalog UNION ALL 批量查，24h schema 缓存；**已核结论携带 2026-09-17**：DB 校验真实跑完且全过的表标 `_db_verified` 回写 rs_input+view tables 段渲染 `precheck已核`——designer 见标记直接当结论不重查，只补预检没做的[键唯一性实测/语义合理性]）
   - **`--rs` 可选（无RS模式）**：无 RS 时 mapping 独立驱动核心链路，schedule 用默认值兜底（全量调度/T+1/无增量/无DQ），rs_input 加 `_no_rs_mode` 标记。precheck 给 warn 不阻断。90% 场景建议有 RS（调度/增量/DQ 信息更完整）。
2. **设计**：调 dws-designer 按**评估层+五层决策骨架**（SKILL.md §2）思考 → 产 design_decisions.yaml → assemble_ts.py 组装 ts.json + ts.md（主线无 DQ）
   - **评估层+五层骨架**（2026-09-17 画像矛盾消解定稿：强制的是"问题有结论"不是"工具跑几遍"——矛盾根源=6992f04 工具药方[推荐起手]与"工具是服务"打架，评估层把强制点从工具挪到问题）：评估层（第0层之前，需求合理性三问强制闭合——源表粒度/每条 join_condition 键唯一性有据/输入存疑处置；产出=事实底座落 join_safety.reason+疑点清单统一上报；**实测不唯一=疑点，含"与主表关联后当前不发散、设计不受影响"情形**——不影响设计≠无风险）→ 第0层锚点（粒度+主键强制闭合）→ 第1层字段血缘（场景横切）→ 第2层加工路径（step_type/target_role）→ 第3层时间属性（增量逐表对账）→ 第4层工程保障（分布键/调度；①键唯一性=消费评估层事实底座做设计结论）。每层有闭合条件，assemble_ts 校验兜底（没过 fail-loud，报错带 `[第X层]` 导航标识）。
   - **TS 校验契约**（assemble_ts.py `run_all_validations`，~38 条）：存量 C7-C13 保留 + 新增 N1-N27。分级：硬阻断（结构不可能对，exit 1）/ 软阻断+豁免（默认拦，填 exemptions 放行，闸口①可见）/ warn。报错按五层分组。
   - **多步骤数据流模型**：每个 rule 有 step_type（full/aggregate/incremental_extract/merge）+ target_role（intermediate/target），多步骤间用 produces_for/reads 声明依赖（表名引用 target_table/reads 一律带 schema 如 dws.tmp_x——2026-08-31 定调消形态分叉，N12b warn 抓漏，代码兼容短名）。**中间表≠聚合**（target_role=intermediate 按"产出供谁消费"定义，可以是 aggregate/full/incremental_extract 任意 step_type）。complexity-playbook §四 是 step_type 决策权威，incremental-playbook 是增量设计权威。
   - **增量防臆想**（攻"只做主表"+攻"全量心智装增量"）：assemble_ts 硬校验 N14（标了增量但完全没增量处理；旧版"source 涉驱动表"析取恒为真已删）+ N28（增量资产至少两个规则——增量取数 + 终态增量更新，单规则直灌不被支持）+ N_INIT2（终态规则禁 truncate_table，**锚在 RS 增量声明上**——designer 忘标增量段按全量设计一样被拦）+ N15/N16。累积共建场景（多来源写同一中间表）标 `build_mode: accumulate`，配 dedup_strategy。
   - designer 评估取证=一次 `explore --eval`（2026-09-17 整体化：草稿随 view「评估清单」段预置[预填表单/slot-filling 模式，生成器 shared/eval_workbench 双消费者与 --eval 同源]；stdin 只给 ? 行答案按别名合并，预填行零誊写；填对→事实行/填错→存在性闸拦[疑点]/未答→自动进疑点/免实测行→事实行自动生成——每条路必然落到结果单，无路可飘；argv 内联 JSON 已退役——PS 剥双引号+'N' 字面量与定界符同形，stdin 逐字透传引号免疫）；check_field 收窄为引用确认器（写口径确认引用字段+类型兜底）。
3. **闸口①**：gate_summary.py 出摘要（**只等主线材料**——DQ 不门闸口①，2026-09-15 复调：方案 V 曾前移 DQ 塞人审窗口，人审快于 DQ 时被完成时间门住 +20min 实测），人确认主线设计
4. **DDL**：assemble_ddl.py 从 ts.json 生成建表/视图 DDL
5. **编码段三路并行**（闸口①确认后同消息发起）：逐规则调 dws-coder 产 ETL SELECT（slice_ts 切片）+ **dws-dq-producer 直接产 dq.json+SQL**（RS dq_requirements 非空才起；两跳并一跳）——**producer 写完即跑 assemble_dq 校验补全修到全绿才交卷**（文件在位/引用对账/禁 tmp/幻觉列+ts.md DQ 表格追加渲染），**engineer 收卷四数对账复核不重跑**（2026-09-21 定调：验证声明不重验确定性结论——同脚本跑两遍结果必然相同，与 designer×gate_summary 同构；四数=SQL 文件数/断言对比式条数/歧义数/declined 数 vs 磁盘事实+ts.md DQ 章节在位，对不上才恢复会话）——DQ 时间被 coder 链吸收
7. **UT**（需数据库）：check_db.py 探活 → 6a ut_precheck（回退+DDL+SELECT预检，秒级；含 DQ 兜底——RS 有需求但 dq.json 缺失 fail loud）→ 6b ut_execute（INSERT+UT检查+DQ 段读 dq.json，分钟级）
8. **执行回路**（★ 三类分流，见下）
9. **闸口②**：人确认编码质量（DQ 结果判读：ALERT 三选一/对比式 0 行双义）

### RS vs mapping 职责边界（输入来源归属）

rs_input.json 的信息来自两个输入，职责分明：

**必须从 RS 来的**（mapping 没有）：目标表 schema.table（L1.1）、调度方案/频率/SLA（L07）、增量识别方式+驱动表+增量字段（L07增量表段）、初始化时间范围、湖表调度上游任务、DQ 规则（L06，**完全跟随 RS**：有需求 designer 翻译产 dq_rules、没有不产，取消标准三项系统兜底）、数据探索量级/空值率（L01）、粒度/owner。

**mapping 就够的**（RS 不需要）：源表清单（实体级）、字段映射全部（属性级：源/目标字段名+类型+中文名、映射规则、映射表达式、备注、场景分组）、目标表中文名。**占 rs_input 体积 90%+**。

**两边都有的**：目标表 schema/table（mapping 实体级 + RS L1.1），build_rs_input 的 validate_target_table 做分级校验（都缺=阻断，单边缺/不一致=告警）。

> **源表别名列的语义定调（2026-10-22 两轮内网反馈合并）——「空=提示缺失，填了=显式登记必须自洽」**：加工字段的来源登记为空 → warn（真实来源以映射表达式引用为准，装配时口径引用补全兜底）；填了（单值/多值/限定符形态）就必须**配对自洽且每个别名在实体级找得到**，任何不自洽 → error（多别名×字段数不配/限定符悬空/混合形态=格式错或登记错绑）。两种合法形态：位置配对（`a;b` × `x;emp`）或字段格自带限定符（`a.x;b.emp`，限定符优先、别名格忽略）。直接复制字段=唯一单对（格=权威，多对/悬空/空 error）。拆解原语单点=`split_source_pairs`（design-dev-shared/preprocess.py，check_mapping_static 校验/装配 source_fields/precheck 查库索引/opt add_field 详情四消费方）；多值拆分=`ExcelMappingParser.split_multi_values`（分号全半角）。

> **★ 全量 mapping 的解析与静态检查=全仓唯一实现（2026-10-22 定调，opt read_full_mapping 退役收敛）**：opt 相对主链路的合法增量只有变更记录维度（读变更页签/批次/改名合成/变更匹配/基线对账），mapping 全量两页签的读取、列名归一、列完整性校验、静态检查（别名校验分级/表别名重复/表级一致/中文列名/模糊术语）与主链路是**同一份代码**——`parse_mapping_sheets` + `check_mapping_static` + `clean_excel_column`（皆 design-dev-shared/preprocess.py）。阻断语义零重定义：缺标准列阻断（主链路 column_missing 即阻断）、静态 error 照拦——opt 与主链路的合法差异只在**连库检查范围**（precheck_opt 只检新增子集，围栏+双跑兜底），不在语义。列名归一含大小写/全角/尾部`*`（「源表Schema」命中「源表schema」）。

> RS 不稳定的风险集中在元数据段（schema/调度/增量），不影响字段映射主体（mapping 提供，稳定）。预处理对 RS 解析失败有精确报告（段缺失/段在但解析失败/核心字段丢）。

---

---

## UT 失败回路（★ 关键，三类分流）

UT 失败**不要一律回 coder**。按失败项类型分流：

| 类型 | 识别 | 去向 |
|------|------|------|
| **SQL 问题** | INSERT 报错含 COLUMN/TYPE/SYNTAX/DOES NOT EXIST | coder 改语法（**恢复该规则旧会话**，不新开）|
| **DQ 段 FAIL/MISSING** | DQ SQL 执行报错或文件缺失 | 恢复 **dws-dq-producer** 会话修（只重跑 UT 的 DQ 段，限 3 轮）|
| **数据质量问题** | UT 检查 FAIL：主键重复 / 空值 / 行数异常 | **退回 designer**（绝不给 coder）|
| **DQ 告警** | UT 报告 DQ 段 ALERT（非 0 行违规，带样例）；对比式 0 行（通过/失效双义） | **闸口② 人判零自动回路**，三选一：回改→producer / 人定口径或取消→producer 照译 / 数据真脏豁免→dq.json 标 waived+理由 |
| **环境问题** | 连接/权限/源表不存在/超时 | 闸口②报告给人 |

**数据质量问题为什么不能给 coder**：coder 拿到"主键重复"会用 ROW_NUMBER 去重，掩盖根因（关联发散/关联键选错），反而丢数据。根因在设计层。

**退回 designer 时带"精简依据包"**（够判断即可，别堆数据）：
1. 失败项 + 样例数据（UT 报告现摘；run_ut_check 已加 LIMIT 捕获重复键5个/空值行3行）；主键重复类先跑 `diagnose_fanout`（new-pipe/scripts，逐表按声明条件查键唯一性+实锤+filter 承重墙+驱动表自检——链式无需增量测试，全局键唯一=不可能放大），结论进 6b 问人材料
2. coder 实际跑的 SELECT 文件路径
3. designer 当初声明的 join_safety + business_key（从 ts.json 摘该规则段）

designer 判断：关联该收敛→改 joins/join_safety；主键标错→改 business_key；源表本身多对一→标"需业务确认"。**改完必须回闸口①人确认**，确认后才恢复 coder 旧会话按新设计改 SELECT。每规则限 3 轮。

---

## 质检与分流（engineer 质检者角色，2026-09-02 定调）

> 架构定调：**独立性来自 maker=LLM / checker=确定性脚本**（比双 LLM 检查者强），不加独立检查者 agent；engineer=编排者+质检事实生产者+规则分流者（四层判断模型：L0 脚本检查→L1 脚本定位→L2 engineer 按表分流→L3 闸口人定罪）。设计变更必回闸口①，不私下循环。

> **过程可视原则**（2026-09-02 用户定调）：所有检查/定位产物**落盘可回溯**——报告与原文（含执行计划全文）一律留 `_internal/diagnose/` 等过程目录，stdout 只出结论；好坏都留，方便人回溯找问题。

**质检点总表**（产物 × 检查 × 时机——加检查先查这张表找位置）：

| 交接点 | 检查 | 工具 | 时机 | 判读 |
|---|---|---|---|---|
| 输入→流程 | 完整性/类型/值域/关联键类型 | precheck | 1b | 人决策（exit 2 决策类阻断） |
| designer→ts | 设计结构闭合 ~40 条 | assemble_ts | 组装时 | 脚本定罪，硬阻断 |
| designer→闸口① | 任务目标对照 | gate_summary | 闸口①前 | 人判材料 |
| designer→闸口① | **关联质量**：逐表键唯一性（主判据——通过一句话，不唯一才展开：条件原文+输入声明对照[宁缺勿错]+**join_safety 断言对照**[证伪最高优先/已知接受不重复弹]+重复组差异列+命中）+ 整体试算严重性（膨胀/丢行/空关联率；全通过却膨胀=矛盾信号贴条件原文）——只反馈事实不猜收敛。与 designer 评估层自查构成断言-实证闭环（maker 断言 join_key_unique，闸口①实测） | diagnose_fanout --all | 闸口①前 | 披露不阻断（人判归属与收敛） |
| coder→SQL | 静态（字段覆盖/引用/口径对账/FROM 别名[2026-10-19：FROM/JOIN 表引用必须显式声明别名——表名当限定符 DB 能跑但团队不允许；字段存在性核对绑定=ts 声明 ∪ SQL 实际 FROM 绑定，自创别名不丢核对]） | check_sql | 每规则写完 | error 硬阻断 / 提示级 |
| coder→UT | 执行可跑性（EXPLAIN ANALYZE 全量真实执行一次[替代采样 SELECT]+顶层实际行数 0 行告警）+ **执行计划两门槛**（不下推=官方判据 Data Node Scan/_REMOTE_TABLE_QUERY_ / STREAM 算子数≤50——同一计划文本，含 actual 值落盘可回溯；字段级 NULL 归 6b 空值检查）+ **列覆盖对账**（`SELECT * FROM (…) LIMIT 0` describe 实际输出列 vs ts 结构源字段——缺列 FAIL 归 coder 漏写、多列披露幻觉嫌疑；序不比对[2026-11-06 按名投影包裹统一写路径——序机制族整体退役：INSERT 按名匹配序无关，平台实证]；describe 无列返回跳过披露） | ut_precheck 6a | INSERT 前 | 跑通/列覆盖=硬阻断（缺列 FAIL 归 coder）；计划门槛=披露不阻断（性能人判） |
| UT 装载后 | 数据质量实锤+DQ+发散深查 | ut_execute 6b + diagnose_fanout --rule + ut_diagnose | 6b | 实败按分流表路由 |
| 环境 | 指纹/关键文件/python/依赖（开关式） | check_env | 步骤0 | 硬阻断 |

**分流总表**（engineer 的 L2 判断唯一依据——表外默认上报人）：

| 问题类型 | 确定性路由（不问人） | 根因/语义时的归宿 |
|---|---|---|
| SQL 语法类（COLUMN/TYPE/SYNTAX/DOES NOT EXIST；DQ FAIL/MISSING） | 恢复 coder 旧会话修复 | — |
| 设计期关联疑点（designer 评估层上报带疑似方向——评估结果=事实行+疑点清单） | **③a 从表键发散**：R1 套路 `diagnose_fanout --edge`（2026-09-20 重写：参数从 --eval 落盘 eval_result.json 派生[表/键/限定零手抄]，对唯一重复键集 EXISTS 探测[无 OR 枚举]，存在性闸拦参数错，stdout 结论+全量落盘；主表疑点自动拒→③b）/ **③b 主表粒度线发散**：无边可试算，材料直接带选项 | 人选项三态（**选择题形态，reason 由 engineer 标准化代笔；自由文本=按内容自由决策**）：修源端（退 BA——修数据/修口径/**定收敛口径**，2026-09-21 定调收敛决策归源端设计侧不自主发明）/ 采纳已声明条件（mapping 有依据漏采纳，试算验证后补进 join）/ **知情接受**（试算证明当前不影响主表粒度，零改动——裁决回写 join_safety `unique=false+reason` 留痕，闸口①已知接受不重复弹）；Task 带 task_id 恢复 designer 会话，只带裁决不带分析；③b 选项=补键[复合]/退BA修数据；终局实证=闸口① diagnose_fanout --all |
| 类型风险（跨大类转换） | — | 1b 问人（转换/不加/返源端） |
| 关联键类型跨大类 | — | 1b 问人（转换/改关联键/接受） |
| 值域溢出（numeric overflow/value too long） | — | 按 1b 值域菜单：源输入→**BA** 改模型；过程决策→**SE** 拍板 |
| UT 数据质量（主键重复/空值/行数） | 先 diagnose_fanout 定位，事实进问题 | 6b 四选一问人（源表数据问题=退 BA 修输入重跑 1a，大概率项） |
| DQ ALERT（非 0 行） | — | 闸口②人判（方向反→coder/阈值→designer/数据脏→人） |
| 环境（连库/权限/缺表/超时） | 停 + 报告修复指引 | 人 |
| 关联键不唯一（闸口①检出） | 声明对照（**宁缺勿错**：归一后一致=可断言输入侧退 BA；不等=只报文本差异人核**不定罪设计**——BA 声明自由文本有写法变体；自设=设计判断） | **退 BA 修源端输入（现实中大概率：一对多/脏/声明不符——改后重跑 1a）**；SE 拍板设计侧收敛——工具不猜 |
| 声明条件独立执行失败（隐式转换类） | 事实披露（字面量与列类型不符） | 设计修正→闸口① |
| **表外一切** | — | **默认上报人** |

## 连库（dws_db.py）

`skills/design-dev-shared/scripts/dws_db.py`——设计开发 agent 各 skill 共享。

- **配置**：`~/.config/opencode/_references/rules/dws-design-dev/db-sources.json`（config 统一放 rules/dws-design-dev/，与其他项目隔离；install 不覆盖已有的；从 `docs/templates/examples/db-sources.example.json` 拷——config 案例四件 2026-09-21 挪出 skill：维护者向零运行时引用，留在 skill 只会进注入清单诱惑 agent 读）。所有 config 路径集中由 `design-dev-shared/scripts/config_paths.py` 解析（`config_dir()` + `db_sources_path()` 等）——改基址只动这一处。
- **账号分 role**：`admin`（DDL 建表删表）/ `etl`（SELECT/INSERT 数据读写）。每数据源必配这两个 role。
- **按 schema 选源**：`schema_mapping` 映射 schema→数据源名，找不到回退 default。
- **高层入口**：`create_executor_for_schema(schema, role="etl", config_path="")`——调用方只传 schema+role，不碰配置。低层用 `create_executor(config_path, source, role)`。
- **statement_timeout**：连接建立时按 `security.timeout` 设一次，复用连接都带超时，防 agent kill 进程留僵尸查询。
- **sample_blocks 已退役（2026-09-03）**：采样试跑机制下线——6a 预检 EXPLAIN ANALYZE 已全量真实执行 SELECT（SELECT 侧错误在那拦），INSERT 侧值域错误由 precheck 值域探测+溢出路由兜底，采样闸门残余价值（小概率窗口早一个 pass 发现）不值机制复杂度。`resolve_sample_blocks`/`inject_tablesample` 已删；config 旧字段保留无害不读。

**各 skill 脚本目录（design/coding/new-pipe/opt-pipe）都靠相对路径推算 design-dev-shared**（标准 bootstrap，搬动/新增脚本勿漏——曾漏过 slice_ts）：
```python
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "design-dev-shared" / "scripts"))
```

---

## 编码约定

- **运行时提示零废话**：commands / SKILL.md / agent.md 是给 agent 消费的运行时提示——每个字要么改变行为（指令/条件/枚举/路由/边界），要么删；"为什么"的解释、口语注解、重复强调一律不进，知识归 AGENTS.md / tool-registry（维护者文档）。写的时候自问：删掉这句 agent 会做错吗？不会就是废话。
- **类型风险判定唯一源 = type_compat.py**（三档：方向性安全放行 / 安全方向仅长度紧→常规档 / 其余问人），pipe 只按脚本分组提问不承载判定；判定口径变更只改 type_compat 一处。**安全处理的边界定调（2026-08-31）**：它守的是"转换动作"——防个别脏值炸批（失败模式从崩溃变为可检测降级：非法值置 NULL 被 DQ 抓），**不兜数值值域**——数值整数位溢出无合法降级，处理菜单唯一源在 new-pipe 步骤 1b「值域溢出处理菜单」；**字符收窄例外：加安全处理=截取，单位跟目标类型长度语义走**——表达式**写死唯一源 type_compat.char_trunc_expr**（DWS 官方口径 2026-09-02 查证：varchar/varchar2=字节→SUBSTRB，nvarchar/nvarchar2/nchar=字符→SUBSTR；曾两轮口径镜像互反，以官方文档+此函数为准。尾部丢失由 precheck [截断披露] warn 在闸口①披露，业务不可接受才退 BA 改长度）（预检 error 与 UT 报错共用），**分角色二选一**：源输入问题（mapping 定窄）→ **BA** 改模型；设计/实现决策（不改业务需求，置空/截断取舍）→ **SE 拍板**（2026-09-01 角色定调：源输入归 BA、过程决策归 SE）→ designer 显式口径。**值域探测（precheck `_check_value_range`）**：pg_stats 统计信息版（零成本读 catalog）——数值统计上界整数位 > 目标 precision-scale → error（**带证据值**：统计上界原值+两侧整数位；文案点名与类型风险决策无关，防"加安全处理"误覆盖预期）；字符 avg_width 超目标长度 → warn 披露（闸口①确认业务可接受截取，或退 BA 改长度——与截取守卫口径闭环）；无库/无统计 → warn（UT 兜底：值域类报错 numeric overflow / value too long 分流按 1b 菜单，禁回 coder）。
- **脚本归位章程（2026-09-01 定调）**：**消费单元 = 拥有自己 scripts 目录的 skill**（薄指针 skill 如 dws-design-opt/dws-coding-opt 不是单元——opt 设计对设计知识复用 90% 故薄指针共池，opt 管线对 new-pipe 脚本复用少故各自成单元；复用深度决定单元划分）。脚本住其消费单元的 scripts 目录；**被 ≥2 个目录单元 import/调用的进 design-dev-shared**（跨 agent 是自然子集；engineer 的跨剧本共用入口 preprocess/check_db/assemble_ddl/resolve_appid 即此——曾议"挂 new-pipe 主 skill"未采纳：中立位置免跨 pipe import）。骑墙错位（如 fill_* 曾住角色目录但消费者是剧本）由 tree_sync+registry 对账防回归。
- **改工具同步注册表**：加/改/删任何脚本（skills/*/scripts 下的 .py），必须同步更新 `docs/tool-registry.md`（含"读 ts[rules/init]"列——init 下游物化的进度表）。agent 行为/工作流改动同步各自 SKILL.md（唯一源），agent.md 只管角色+权限+指针，不复述工作流（防双写漂移）。
- **★ 用户面变更同步使用指南（2026-11-05 定调）**：使用者可见的任何变化——契约参数（键/必填/语义）、交互点（停等时机/选项/材料文件）、产出物清单/目录、发起命令形态——必须同步 `docs/user-guide.md`（使用者唯一文档，sync 到内网仓根 `使用指南-设计开发段.md`；与 tool-registry 同款约定：没挂同步的文档必漂）。**参数表双源**：契约参数在 user-guide（人用）与 `docs/integration-contract.md`（总控程序化对接）各有一份，改参数两处同改。指南内部实现细节不写（用户视角=看见什么/做什么选择），维护者细节归本文件。
- **★ 工具是服务，不是枷锁**：agent 的辅助工具（explore / schema_query / pick_fields 等）是"遇到不确定时拿来用"的服务——SKILL 引导一律写"不确定 X 时可调 Y 确认"，**不写成"做 X 前必须先 Y"的强制前置步骤**（枷锁式引导会让 agent 每次机械跑一遍工具，丢掉自己的判断）。区分两类：command 调的管线脚本（preprocess / assemble_ts / ut_* 等）是**流程节点**，按步骤必跑；agent 内的辅助工具是**按需服务**，agent 自己判断要不要用。
- **★ 跨角色工具按"角色面"实现（2026-09-18 定调）**：横跨多角色的工具（explore=designer 评估+engineer 定向验证）对每个角色必须**面自足**（角色在自己的面内能干完全部活，不伸手——面不自足角色必越界找工具，check_field 曾被滥用即此）且**面隔离**（文档/--help/产出/报错不越面曝光——**命名即曝光**：designer 看见"关联试算/膨胀"类字样就会去用，喂养"不影响→不报"的压制路径）。分界：**事实级检查可双用户共用**（单表唯一性/存在性——客观无立场），**结论级/影响级只进 engineer 域工具**（diagnose）不进 explore；诊断类产物落 _internal/diagnose/ **永不回写 view/rs_input**（designer 输入面零结论级内容——输入决定认知）；答案回传只带裁决不带分析。隔离单向：执行岗只见自己的面，编排岗可见全貌（岗位定义非违规）。
- **内网魔改版 deny 下压毒害子代工具（2026-08-31 用户实测破案，权限设计铁律）**：内网 codeagent（基于 1.2.27 魔改）会把**父 agent 定义的 deny 规则传导给子代工具集**——engineer 的 write `"*": deny`（白名单式兜底）曾使其调起的 designer/coder 直接丢 write 工具，删 deny 即恢复（子代权限按各自定义框定）。原版只下压会话层 deny（agent 层 deny 不进下压链）故本机同版本正常。**铁律：会起子代的 agent（当前=engineer）权限必须 allow-only——deny 一条不写**，自身行为约束靠身份+剧本；designer/coder 的 deny 保留（不起子代，无毒害对象）。兜底标准写法（write 恢复前的过渡/异常通道，三要素）：单引号 here-string + `[IO.File]::WriteAllText(path, $c, UTF8Encoding($false))` + 结束标记 `'@` 顶行首独占一行。**黑名单（实证坑）**：Out-File/Set-Content 的 utf8（BOM）、`echo >`（中文乱码）、双引号 here-string `@"`（`${}` 被插值吞）。读 skill 引用：read 工具优先，被拒即 fallback bash `Get-Content -Encoding UTF8 '<绝对路径>'`（环境自适应，不预设 bug 边界）。**skill 工具本身被拒/缺失**（2026-09-01 实证：designer 退化成 Read 兜底加载，能跑但丢 base directory 注入）：已定成规定动作——Read 该 skill 目录 SKILL.md 全文继续，不停流程（条款在 designer.md/coder.md，平台修复后随过渡规范退役）；契约部署前提第4条清单已补 `skill/read`。**读不到禁止凭理解自编替代**（实证：designer 读不到 decisions 模板就手写 yaml，被 assemble_ts 反复拦截空转）——decisions 落盘前必须先读到模板（格式唯一源）。标准在 dws-coder.md/dws-designer.md；失败上报禁换变体试错。
- **声明对照全量化 + 6a 可见性（2026-09-03 内网实测）**：①**所有关联都做声明对照**（通过行带标签 `｜声明:一致/△漏条件(n项,人核)/△自创/自然语言(跳过)/中间表(正常)/输入未声明(自设)`——不只发散的）；两个宁缺勿错 guard：自然语言声明不可解析跳过（`_decl_parseable`）、中间表特判。②ut_precheck 可见性：回退成功/失败分色+汇总（容忍只对首次）；计划检查成功也打结论行（静默通过像"检查没了"）。〔注：同期"ANALYZE 议过不采纳/采样形态打印"两项已被后续定调推翻——EXPLAIN ANALYZE 全量真实执行已采纳（7f6fec4）、采样机制整体退役（7fd26a2），以最新条目为准〕
- **MCP 禁用**（2026-09-03，内网实证 designer 拿用户自配 DB MCP 做"连通性测试"——数据源/权限与本流程无关，调用必得错误结论）：①**根因已拆**——explore 补 --rs 设计期锚点（循环依赖破解，designer 对 MCP 的"需求"消失）②提示词正向能力框架（"你的全部 DB 能力=explore/check_field，工具背后已就绪"）+ 明确禁令（不属于本流程/必得错误结论/不做连通性尝试）③permission `"mcp_*": deny` 三 agent 全配（含 engineer 下压子代——尽力层：#3756 拦得住执行拦不住"看见并尝试"，内网魔改还可能不生效，无害保留）④**部署面**：集成契约部署前提——调用环境不向本链暴露 MCP server（见 integration-contract）。⚠️ agent frontmatter 的 `tools:` 块（官方注册层剥除）**内网魔改版不支持，且首版插在 permission 块中间曾致 designer/coder 无法识别——已回退不再用**；SKILL"连库"字眼是工具行为描述非邀请源，不清洗。
- **禁 `python -c` 内联执行**（2026-09-02 定调，eval 纪律抓违规）：内联代码不落盘不可回溯（撞过程可视）、是"不 author 脚本/禁自编"的漏洞形态、跨平台引号换行中文转义雷区最重。临时计算走 bash 原生工具；必须 python 的写 `_internal/diagnose/` 临时 .py 再执行（落盘可回溯，重复出现提炼标准脚本）。bash -c 不禁（shell 单行管道是常态）。
- **禁止 glob 通配匹配文件**（CLAUDE.md 红线）：文件名由生成脚本命名规则确定，查找用确定的文件名拼接（如 `f"create_table_{table}.sql"`）。命名约定变了就改查找代码，不靠通配兜底。
- **测试不连库**：用 Python dict/fake executor 构造数据，`tests/conftest.py` 把三个 scripts 目录加进 sys.path。数据工厂：`make_rs_input`/`make_design_decisions`/`make_ts_json`（基础）+ `make_incremental_rs_input`/`make_incremental_decisions`/`make_accumulate_decisions`（增量/累积共建场景）。`make_design_decisions` 默认产出能通过全部新校验的合法 decisions，测试通过传参注入坏值。
- **审计字段=每张产出表的强制标准列（2026-09-15 定调）**："兜底"只是补全动作的描述——输入缺就补齐到标准格式，"有没有"不容商量。补全唯一点=build_tables（每表补齐，含中间表；此前仅目标表补+DDL 自带追加+桶每规则补 → 三处列数分裂[ts 7/DDL 12/SELECT 11]内网实证）；assemble_ddl 纯投影零补全（tables 是 DDL 唯一源，generate_ddl 入口 normalize 读入即标准态）；assign 桶每规则补（SELECT 输出面）；N_AUDIT_TABLE 门禁防未来漂。**标准列集封闭**（STANDARD_AUDIT_NAMES 4 列，mapping 非标准名列一律业务字段）。存量=底层标准化非资产变更：normalize_ts 读入补齐（fence/audit_full_ddl 两侧对称 diff 零）；opt 物理补齐以原始 baseline tables 为基准自动进 ALTER 变更单（不占 change 声明不算围栏越界），历史行 del_flag 按标准默认、批次列 NULL 合理。
- **business_key 表级化（2026-09-15 决策 A）**：主键=业务主键（DDL 无 primary key 约束），统一用 business_key——`tables.{表}.business_key`（designer 显式声明，中间表粒度≠F 表时必写）缺省继承全局 design.business_key；UT 主键唯一性检查**按表取自己的键**（此前全局键查所有表，中间表粒度不同必误报/漏报）；N_BK_TABLE 拦声明字段不在表内；normalize 补继承值（存量读入即标准态）。
- **join_safety 关联级化（2026-09-15 决策 B）**：条目加 `alias` 键与 joins 一一对应——**关联是一等分析单位**（同表多关联[不同键/条件]各自一条声明：不同键不同限定不同唯一性结论；按表名索引会互相覆盖丢失声明）。老条目无 alias 按表名兜底，同表多条目无 alias=N_JOIN3 拦（无法区分=要求补）；诊断/整体试算/断言对照全按 alias 索引。
- **诊断脚本纪律（2026-09-15）**：降级废除（join filter 就是防发散的——无条件查出的"不唯一"是伪信号；条件查询失败=诊断发现，报错原文+分类提示，不下唯一性结论）；报错分类提示（语法/列不存在/函数/类型不匹配/权限——分清输入问题还是环境问题）；parse_join_pairs 支持函数包裹（upper(a.x)=upper(b.y)）；fail-soft 终层（内部缺陷 exit 0 + 崩溃日志留盘——辅助工具永不崩盘成卡点）。
- **★ 标识符比较一律双侧小写归一（2026-11-04 用户定调入册——大小写问题反复出现：read_full_mapping「源表Schema」列头/unmarked_new_field 大写风暴等）**：mapping/变更记录/baseline ts 三方的**标识符**（列头已由 clean_excel_column 归一；**数据值**——字段名/别名/分组/key）在任何比较点**双侧 `.strip().lower()`** 后再比——mapping 数据值不预归一（保留原形可读），归一只发生在比较点；集合侧（target_fields/declared/keys）建集合时归一，行值侧在比较表达式归一，报错文案保留原形。新增任何标识符比较先自问"大写形态进来会怎样"——会用例锁（回归样板 TestCaseNormalization）。违例实案：baseline_facts.target_fields 漏归一（field_types/logics 同款已归一——集合成员归一做全或做无，做一半=埋雷）。
- **★ 架构演进一波换彻底（2026-11-04 用户定调，禁双版本过渡期）**：演进定稿即切换，**禁止"双支持期/双版本路由/过渡兼容层"长期共存**——那是把迁移风险换成永久维护债（双路径×双测试面×心智负担）。跨仓演进走**波次原子切换**：两侧同波同步，切换提交**同时删掉旧路径**（旧契约 vendor/旧分支/旧校验器同提交退场）；"两侧异步更新窗口"不成立——本体系单人双仓+双源同步，切换时点完全可控。数据的历史形态（旧档案）不是契约双版本：读取兼容层（如 ts_compat 内存升级）是读数据，保留合法。违例实案：v1/v2 契约"双支持期"（2026-10-28 批3 引入，2026-11-04 定性为债并钉退场——彼侧 v2.1 波次落地同波删除 v1 全路径：audit 的 v1 分支/建档 v1 路径/asset_facts.schema.json vendor/baseline_contract v1 校验）。
- **★ SQL 注释一律 `/* */` 块注释，禁 `--` 行注释（2026-11-10 用户定调入册——团队规范）**：权威检查=check_no_line_comment（shared/sql_parse，check_sql §3.1 ETL 全量+assemble_dq DQ 规范项两消费者）。约束面=我们产出/示例的**一切 SQL 文本**：运行时提示（SKILL/agent/模板里的示例）、生成器产出的交付 SQL（DDL/回退/DQ）、文档示例、测试夹具（与真实产出同构）——**自家材料不得教 agent 写会被自家检查器拦的形态**（实案：dws-coding-opt 变更注释规约教 `-- [YYYYMM]`，同文件上游编码规范又写 `/* */`，coder 照写必被 check_sql 打回空转一轮）。变更注释格式锚 `/* [YYYYMM 类型] 简述 */`。围栏不受影响：sql_clean 对两种注释都剥后才比对。
- **★ schema_cache 键契约=cache_key 单点（2026-11-10 实报收口——cache 的 dict 键两个方言致三连故障）**：`_fetch_tables_schema_batch` 返回 **tuple 键**（内存形态），cache **文件**是 JSON 字符串键 `"schema.table"`——转换责任曾散落各调用点（new-pipe 内联适配了，opt 侧漏抄），实报三连：precheck_opt tuple 键裸塞 → json.dumps 炸被 `except: pass` 吞 → 静默不落盘；读回字符串键用 tuple 查永远 miss；assemble_ts_opt 消费点 tuple 查字符串 → N38 等价/JOIN 类型比对全静默哑火。收口：**跨文件边界（存/取）一律走 `cache_key(schema, table)`（双侧 strip+lower）/`load_cache_tables(path)`（shared/schema_cache.py），调用方禁 handcraft 拼键**；`_save_schema_cache` 兜底 tuple 键自动转+写失败 stderr WARN 留痕（不阻断但不再无声）；opt 侧内存态统一字符串键；缺表语义对齐 new-pipe（缺表不当命中→连库补缺，表不存在=空 dict 进缓存下轮命中不重查）；cache 落位=`--outdir`/decisions 同目录原样（**脚本不自行拼 `_internal`**——SKILL 传 `--outdir {build}/_internal` 且 decisions 也在 _internal/，脚本再拼即双拼[2026-11-11 回炉]；explore --eval/check_field 的 schema_query 双候选定位自然命中）。
- **Python snake_case**，提交规范 `feat/fix/refactor/docs: 描述`。
- **designer 只改设计不改 SQL**；coder 只接 SQL 语法类问题。职责边界在 agent permission 白名单里硬约束。
- **rs_input 双文件**：`rs_input.json`（field_mappings 行对象列表，**脚本域**：assemble_ts/precheck 读、check_field/pick_targets 参数用路径）+ `rs_input_view.json`（compact 分块紧凑视图，**designer 唯一人读输入**——rs_input.json 不 Read，缺信息 question 报 view 改进反馈；2026-09-01 收口：此前四层文本都带"回查原文"许可+view 缺 source_type/schedule/场景，模型必然回读原文）。同一次 preprocess 产出（view 是 build_compact 从 input 派生），天然一致。**view 定调：给模型用——紧凑靠去噪去重，不丢消费者要的信息**（实证补齐四处：direct 行 stype 源类型/processed sources 五元组带源类型+note 备注/schedule 段（此前 AGENTS 误记已有，实际从没进 view——designer 填 decisions.schedule 曾无输入）/scenes 场景分组清单+pick_targets 取字段）。view 的段：增量横幅/tables（**带 `precheck已核` 标记——已核表 designer 不重查，2026-09-17**）/direct/processed/target/**explore（RS L01 数据探索——量级/空值率；缺失也标注"未提供"）**/null_in_scene/join_type_risk/**schedule**/**scenes**/**评估清单（2026-09-17 整体化：评估层工作单随 view 预置——预填表单，`?` 行填空后一次 --eval）**；processed 条目带**『决策』标记**（类型风险已人定回写的字段——勿推翻方向，译守卫式转换口径）。
- **口径引用骨架（引用门禁 LG，三段对账）**：事件本质——mapping 加工逻辑是人话，输入侧只尽力而为；designer 是唯一语义推理环节（**未限定字段的表归属是他的判断，脚本只做确定性的事不猜**）；交卷后产出必须 100% 可结构化解析（引用一律 `别名.字段` 两段——三段式 x.y.z 硬拦，表引用 schema.table 只在 coder 的 FROM/JOIN 位置；限定形态提取是确定性动作），**引用门禁（LG）三查一道门**：N36 格式（hard，未限定标识符纯语法零漏报）/N38 存在（hard，限定引用查 schema_cache/tmp；无库降 warn）/ N37 完整（warn，与原文提取对差——尽力而为增益）。链路：preprocess 提取原文引用存顶层 `_logic_refs`（尽力而为，脚本专用不进 view）+ view refs 中性提示（限定引用原样+未限定词，多表同名是事实，归属不猜）→ 门禁 → assemble_ts 按引用集补全字段血缘（direct 串/processed.refs，**表归属从 source_tables 解析**）→ check_sql 对账 processed.logic 引用 ⊆ SQL 引用 → gate_summary `--rs` 差异表（机器验"没变的"人审"变的"）。coder 永不接触原文。N30 管 joins/filter/join_safety 的引用存在性（关联声明域）。
- **design_logic 形态 = SQL 表达式 +（全角括号口径说明）**（2026-08 定调，防翻译漂移——实证：del_flag 口径被转述后 coder 加空串条件语义反转）：原文是表达式→designer 审查后**原样保留**+理解句（方言不管，DWS 兼容 nvl/decode，不兼容 UT 暴露归 coder 机械转写）；原文是人话→designer 翻译成表达式+歧义决策记录（拿不准标"需业务确认"）；禁用裸"空"字（写 NULL 或空串）；宁可带假设标注的表达式，绝不退回纯人话。**说明一律放全角括号（）内、表达式只用半角**——N36 剥全角段后检查（说明里提到的字段名不误拦；结构规则封闭，SQL 表达式不可能含全角括号）。**落盘单行归一**（`normalize_logic_line`，装配侧单点，引号串保护）——designer YAML 块标量的换行不进 ts.json，消费者零加工。coder **表达式直搬禁改口径**（机械转写允许/疑义上报），check_sql 表达式口径对账兜底（case when 归一化包含匹配，不匹配**归提示级不阻断**——方言机械转写属合法，闸口②人核；check_sql 输出分级 error/提示两档，退出码只由真问题定）。
- **ts 多步骤数据流模型**：rule 有 step_type（full 单规则直灌/装配/非聚合中间加工 / aggregate 聚合产出 / incremental_extract 增量取数到 tmp / merge 合并 tmp 到目标）+ target_role（intermediate/target）。中间表和目标表可有同名字段（按 (表,字段) 查重，不按全局）。多步骤依赖用 produces_for/reads 声明（与 data_flow.dependencies 互补），assemble_ts 校验依赖闭合（N9-N12：produces_for 非空、reads 非空、双向对账 N10b、依赖顺序 N10c、循环检测 N10d）。简单全量走 full 老路不受影响。**中间表≠聚合**，step_type 决策权威是 complexity-playbook §四。
- **ts 两视图分界 + rules.fields 三桶**（2026-08-27 重构，229d718）：唯一分界=「这个键回答『表是什么』还是『规则怎么产』」。`tables` 纯表元数据——字段三键（名/类型/注释）+物理属性+build_mode，**DDL 唯一源**，加工语义全迁出。`rules.fields` 三桶（coder 唯一消费源）：**processed**（target+logic+refs，designer 显式口径强制进此桶，不受 rs_input 分类影响）/ **assign**（target+value，审计3条每规则自动补，业务赋值同构）/ **direct**（一行一串 `alias.col [AS target]`，串即完整血缘；**同名也写 AS**——产物按消费者零加工形态交付）。桶名即分类，无 transform_type 细分。ts 已无 field_logics/source_refs/tables 三语义键/`_global.audit_fields`（decisions 输入接口不变，装配展开成桶）；旧 ts 由 `ts_compat.normalize_ts` 内存升级（幂等），slice/check_sql/export/fence/opt 读旧结构全走此路。check_sql 字段覆盖=三桶并集。
- **累积共建模式**（多来源写同一中间表，常见于去重/union 场景）：中间表标 `tables.{表}.build_mode: accumulate`，同表字段可重叠（C9 在 accumulate 模式放行）。排重策略由 designer 定（rule 级 `dedup_strategy`：key/priority/reason），coder 翻译成 SQL。详见 incremental-playbook §三/§四。
- **TS 校验契约分级**（assemble_ts.py）：硬阻断（N1-N4 锚点 / N5 加工字段必写 logic / N6-N12 路径 / N14-N15 增量 / **N28 增量资产≥2规则（单规则直灌不被支持）** / N18-N21 工程 / **N30 joins 条件/filter/join_safety 引用存在性 + 三段式引用硬拦（存在性查 vs schema_cache/tmp ∪ 设计产物字段声明集——专抓 rn=1 开窗残留，无 cache 降 warn；三段式是纯语法不受 cache 门控；加工字段口径引用归 LG/N38；**2026-09-11 设计产物字段三形态通道**：rs_input 域外过程字段[开窗序号 rn 等]声明后放行——形态1 拆 tmp=field_targets 加列+tables.{tmp}.fields 声明类型[过程列只进中间表，目标表仍禁]；形态2/3 规则内=joins.derived_fields 声明[WITH/内联文法归 coder]；未声明照拦+报错文案两分支：mapping 有取最新语义→补声明通道，语义真空→闸口①退回问源端）** / **N_JOIN2 自设关联键类型比对（cache 门控全量：裸等值对两侧类型查 schema_cache/tmp 类型，type_compat.join_key_pair_risky 判跨大类，cast 声明/内联 cast/N_JOIN1 检出对与豁免放行——补 N_JOIN1 只管 mapping 声明域的空档；无类型跳过不猜）** / **N31 别名一规则一表（rs_input 别名与 reads tmp 别名冲突即拦）** / N22 参数 / N25 design_approach / **N35 赋值翻译闸（赋值+非标准字面量+无 designer 翻译→拦；标准审计字段豁免、值按模板归一。错标识别后置到 designer 之后——输入层判不了自然语言，"处理过没有"是过程问题可判；preprocess 不改字段类型，如实反映输入）** / **N36 引用门禁·格式（design_logic 未限定英文标识符即拦 + 三段式 x.y.z 即拦——纯语法零漏报不依赖登记处；三段式两两配对提取恰好取到(表名)漏掉字段本身，存在性校验看不见它，coder 直搬后 DWS 不认，故 N36/N30/N_DQ5 三处共用 find_three_part_refs 前置硬拦；剥全角括号说明段/引号串/`${}`，噪音词/函数/SQL类型词/单字母豁免，已登记自建/派生字段[tables.fields+joins.derived_fields 声明集]裸引用豁免——归属已知非猜测；中文提字段机器不可见=语义边界归闸口①）** / **N38 引用门禁·存在（design_logic 限定引用查 schema_cache/tmp ∪ 别名派生集——无 cache 降单条 warn；derived_fields 定义表达式自身同口径过 N36/N38——防 partition by 键拼错晚到 UT 才炸）** / **N_DQ5 violation_condition 引用存在性（跨表级 DQ 合法引用资产内任何表——比对来源表/目标表数据量的子查询含 schema.table 是常态：schema.table 形态查资产表名集合（rs_input 就有，无 cache 也拦）；别名.字段查全域=目标表字段∪cache 源表字段（无 cache 降 warn 不硬拦——宁放过，源表字段查不到）；三段式 schema.table.field 硬拦——跨表子查询的表引用是 FROM 位两段 schema.table，三段式无合法场景）** / **N_INIT2 增量目标禁 truncate（锚 RS 增量声明，不依赖规则自标）** / N_INIT1 init 规则禁手填 load_mode / N_INIT_MODE·N_INIT_GROUP 合法值）/ 软阻断（N16-N17 增量合并，填 exemptions 放行）/ warn（N23-N24/N27/**N29 design_logic 与 mapping 原文完全一致（=表达式保留但缺口径说明句，或人话未翻译；两边归一后比较）**/**N32 joins 引用别名无表绑定**/**N12b target_table/reads 缺 schema 前缀（表名统一带 schema 消形态分叉；代码兼容短名照常装配，warn 只提示形态）**/**N33 tmp 命名不合规范（目标表主体+_tmp+序号）**/**N34 孤儿 field_logics（写了口径但字段不在 targets，防静默丢）**/**N37 引用门禁·完整（mapping 原文引用集 `_logic_refs` vs design_logic 引用集对差——尽力而为增益，门禁不依赖它；designer 多出的不报，幻觉由 N38 拦）**/**N_DQ4 dq_rules 缺 violation_condition（存量兼容软引导）**/N_INIT3 delta机器残留/N_INIT4 init口径空）。分层：L0-L4/LC/LA/LD/**LI(初始化设计)**/**LG(引用门禁——加工字段引用 格式/存在/完整 三查一道门，designer 交卷后产出必须 100% 可结构化解析）**/**LD 含 N_DQ4/N_DQ5（DQ 版 design_logic：violation_condition 表达式 coder WHERE 直搬）**。完整契约见 assemble_ts.py 的 `run_all_validations` + `ValidationResult`。
- **写入配置（load_mode + write_condition）**：coder 只写 SELECT，写入动作（INSERT/MERGE/PARTITION/DELETE）由平台配置 + run_ut 拼接。rule 有 write_condition（对应平台 delete_condition）：merge_into/update 填 ON 条件如 `T.id=T1.id`（T=目标表别名 T1=源）；truncate_partition 填分区名如 `P_1001`；delete 填删除 WHERE；truncate_table/no_delete 留空。**统一 designer 填不做推导**（assemble_ts 校验非空+非中文）。run_ut 的 wrap_write 按 load_mode 拼：非 merge 走 INSERT，merge_into/update 拼 MERGE INTO...USING...ON...WHEN MATCHED/NOT MATCHED。**写路径=按名投影包裹（2026-11-06 统一改造，术加平台实证同款，新建/优化同一形态）**：`INSERT INTO t (清单) SELECT 清单 FROM (原SELECT) _src`——清单=结构源序∩规则产出列，与外层投影同源书写配对按构造对齐；外层**按名**引用内层输出——**内层序无关**（reorder_select/列序检查/6a 序对账全机制退役——序从来不是本质需求，是"清单从结构源派生"实现选择的副产品；平台按名匹配实证）、**内层多列自然丢弃**（存量「查出来不写」合法形态能跑；产出列不在结构源不再 raise——按名过滤）、**缺列 DB 当场报错**（漏写兜底）。部分来源规则只产子集：未产出列 INSERT 缺省 NULL（**coder 禁 NULL AS x 凑全列**——纯冗余）；**merge_into/update 的 SET 只 SET 产出列=保留其余列旧值**（全列 SET+NULL 补位会把本规则不负责的列清成 NULL，是 bug 不是惯例）。MERGE 同款包裹（USING 按名投影子查询）；清单空 ValueError fail-visible。assemble_export 的删除模式从 load_mode 映射（不再硬编码"1"）。
- **init 双管道模型**（★ 增量资产的核心结构）：init 和增量是**同一目标表的两个写入管道**——增量管道（`rules`）日常跑（load_mode=merge_into/no_delete/...），init 管道（`init` 段）首次全量装载（load_mode 恒为 truncate_table 先删全插）。一个 rule 一个 load_mode 装不下两者，故 init 单独成段。**增量目标规则禁用 truncate_table**（N_INIT2 硬阻断，全删全插会清空历史）。两种 mode：**derive**（增量无 delta 机器，init 从增量+init_filter 派生，designer 不写 init 规则）/ **explicit**（增量有 delta 机器，init 独立设计，designer 写 core_from+joins，装配器按 7 不变量补 target/load_mode/field_targets）。group_mode：inline（同组 p_flag）/ separate（独立规则组）。装配器 `build_init_section` 幂等（main 校验阶段也调）。详见 incremental-playbook §八。本轮做设计侧（ts.json init 段 + 装配器 + LI 校验 + ts.md），下游物化（execution_tasks/SQL/调度）后续 chunk。

## 开发命令

```bash
pip install -r requirements.txt
python3 -m pytest tests/ -v          # 全量测试（当前 465 个）
python3 -m pytest tests/test_assemble_ts.py::TestLayer3Incremental -v  # 跑某层校验
python install.py                    # 全局安装 skill/agent/command 到 ~/.config/opencode/
```

> 本环境 `python` 不可用，用 `python3`。

## 关键文档

- `skills/new-pipe/SKILL.md`——★ 新建编排剧本唯一源（改流程先读这个；`commands/new-pipe.md` 是薄壳入口）
- `agents/dws-engineer.md`——★ 编排 agent 岗位定义（身份/权限/契约参数/铁律）
- `docs/integration-contract.md`——★ 总控对接契约（调用方式/参数/部署前提）
- `docs/user-guide.md`——★ 使用者指南（分段交付现实下的用户入口文档；sync 到内网仓根 `使用指南-设计开发段.md`；改用户面必同步，见编码约定）
- `skills/dws-design/SKILL.md`——★ **评估层+五层决策骨架**（designer 思考主线，改设计流程先读这个）
- `skills/dws-design/references/incremental-playbook.md`——增量设计全集（数据流/累积共建/排重/初始化/豁免）
- `skills/dws-design/references/complexity-playbook.md`——复杂度评估 + CTE/物化决策 + step_type 决策树
- `skills/dws-design/SKILL.md` §2 第4层——分布键/分区/依赖类型等**常驻决策标准**（2026-09-21 自 physical-playbook 内联——每次都用的薄标准进本体注入即得，条件触发的厚方法论才留 references 路由）
- `skills/dws-design/assets/ts-template.json`——ts.json 权威结构定义
- `skills/dws-design/assets/design-decisions-template.yaml`——designer 产出格式（含 build_mode/dedup_strategy/data_volume/exemptions）
- `docs/architecture/architecture.md`——架构（环境/四区/决策记录）
- `eval-suite/idle-task-prompt.md`——闲时任务（常规巡检：健康回归/文档-代码一致性/死代码扫描/覆盖缺口 + 当期专项插槽）

## 已知滞后项

`CLAUDE.md` 仍描述旧的 `dws-pipeline-*` 9-skill 结构，与实际不符。实际是 `dws-design` + `dws-coding` + `dws-dq` + `new-pipe` + `opt-pipe` + `dws-design-opt` + `dws-coding-opt` + `design-dev-shared`（公共设施）+ `dws-distill`（存量设计蒸馏，维护者离线工具）+ 三个 agent + 五个薄壳 command。改该文件时以本 AGENTS.md 和实际代码为准。（README.md 已于 2026-11-05 换薄门面：只留定位+三链接——使用者→user-guide、维护者→AGENTS、总控对接→integration-contract。）

> CLAUDE.md 的"全局认知/架构共识/历史推理"部分仍有参考价值，但涉及**当前实际结构、设计流程、校验契约**的内容以本 AGENTS.md 为准（CLAUDE.md 不再同步细节改动）。

### 本轮改造（设计思维重构 + TS 校验契约补强，2026-08）

design-guide.md 已从 335 行大杂烩拆分为：design-guide（物理决策，70行；09-21 更名 physical-playbook 后同日内联 SKILL 第4层退役）+ incremental-playbook（增量全集）+ complexity-playbook（复杂度/物化/step_type）。SKILL.md 的 9 步操作清单已重构为**五层决策骨架**。assemble_ts.py 新增 `run_all_validations`（~38 条校验，五层分组）+ `ValidationResult`（分层报错）+ 软阻断豁免机制。design_decisions 模板补 `build_mode`/`dedup_strategy`/`data_volume`/`exemptions`。preprocess.py 内嵌的死代码 precheck 副本已删除。测试 419→465。

### init 双管道模型改造（2026-08，设计侧 + 下游物化 已全通）

修掉增量场景的致命 bug：增量目标 load_mode=truncate_table 导致每次增量全删全插。根因是一个 rule 一个 load_mode 装不下 init/增量两种写入。改为**双管道模型**：增量管道（`rules`，load_mode=merge 等）+ init 管道（`init` 段，load_mode 恒 truncate_table）。

- **设计侧**：新增 LI 层校验（N_INIT1/2/3/4 + mode/group_mode 合法值）+ `build_init_section` 装配器（7 不变量补全 + core_from 抄口径，幂等）。两种 mode：derive（无 delta 机器，克隆增量物化 init.rules）/ explicit（有 delta 机器，designer 写 core_from+joins，装配器补不变量）。group_mode：inline（同组 P_FLAG 选跑）/ separate（独立规则组+独立任务）。ts.md §8 不再按 load_mode 藏增量规则 + 新增初始化设计段。
- **下游物化**：slice_ts 查 ts.init.rules + derive 切片带 clone_source（源 SQL+filter/init_filter，coder 适配写 INIT.sql，**不**用脚本派生——code 归 coder）；assemble_export 合并 init 规则发执行行（inline P_FLAG 运行条件 / separate init 任务 + 计数）；assemble_ts tasks["init"]（separate）+ P_FLAG 注入（inline）；ut_precheck/ut_execute **init 阶段先建基线→增量阶段后 merge**（符合现实部署顺序，prev_failed 跨阶段级联）。
- incremental-playbook §八 重写（双管道/derive-explicit/坍缩逻辑/装配器）。测试 +21（设计侧）+10（下游）。669 过 2 skip。
- 非破坏：无 init 的资产全程不受影响（slice/export/ut 都 `if init_rules`）。

### DQ 拆分：producer 独立岗位 + 方案 V 并行时序（2026-09-14，用户多轮拍板定稿）

上节（2026-08 RS 驱动）的"DQ 归 designer 翻译、coder 产 SQL"机制整体退役，被本节取代。动因：designer 会话认知切换压力（构造 vs 验收两种思维互扰）；DQ 与主线加工逻辑独立（单向依赖：DQ←目标表结构+business_key）；对比式 DQ（目标vs来源行一致/字段逻辑复核）本质=独立重算，需 AI 推理设计+实现一体完成（"脚本直产 SQL"提案被真实场景否决）。

- **角色**：`dws-dq-producer`（新薄 agent，命名否决史：designer 重名/qc=团队代码检视/缩写）+ dws-dq skill 改造（从 coder 侧迁来）。岗位本质=翻译者+独立实现者，审计独立性灵魂=不信任被检对象自述、独立取证。**四种隔离**支撑独立：干净会话（防自检锚定）/身份聚焦（三纪律身份级：输入隔离·歧义不拍板·检查成本自约束）/输入契约错开（同原料两套理解=mapping 歧义探测器）/回路隔离（FAIL 回短会话分钟级）。
- **两模式**：断言式（RS 人话→violation_condition 翻译）/ 对比式（独立重算比对，设计开发一体——写 SQL 即设计动作，装配是秒级脚本≠开发段）。**输入隔离铁律：不读 design_logic/ETL SQL**；DQ 引用域=源表+目标表**禁 tmp**（tmp 是被检实现的一部分）；检查成本设计期自约束（聚合比对优先/时间窗——随调度每天跑）。
- **时序（2026-09-15 复调，替代方案 V）：闸口①后与 coder 同消息并行**——方案 V（塞闸口①人审窗口审完整设计）实测人审快于 DQ 时闸口①被 DQ 完成时间门住（+20min/40min 基线）；DQ 修复成本分钟级（短会话改一条 SQL+只重跑 DQ 段），不值得最贵的审前位。DQ 设计材料（对比式口径/歧义/declined）归闸口②与执行结果同屏——审口径时直接看跑出来的数字，producer 独立理解与 designer 口径并排=歧义探测器的价值保留。producer 起调用确认后的 ts（结构已冻结）。
- **产物边界（角色=产物域）**：ts.json 无 DQ（闸口①后冻结）/ **dq.json 唯一源**（producer 直接产最薄 rules，assemble_dq 校验补全；mode/ambiguities/waived+dq 调度任务）/ etl 归 coder / dq/*.sql 归 producer。**ts.md 保留 DQ 章节**（团队无 dq 文档定义、习惯是 ts 里章节——"文档形态守旧、数据所有权革新"），assemble_dq **追加式渲染**（主线章节字节不动，**评审就看这张表**——独立评审材料 dq_gate_summary 已砍）；独立 dq.md 否决；团队硬界面零变化（制品包/调度任务/ts.md 长相全不变，团队无需感知 dq.json）。
- **producer 输入三件套**（pick_dq_context.py）：确定性闭包切片（RS 需求文本→目标字段种子→沿 transform_detail 引用展开传递依赖）+ 存疑显式标记（人话逻辑机器圈不动→标注交付，不静默缺失）+ 按需查询服务（--query/--field 检索 mapping 原文段）——不全量读（漏圈静默+上下文稀释）不纯切片（人话引用尽力而为）。
- **校验渲染**（assemble_dq.py，2026-09-15 两跳并一跳精简：producer 直产 dq.json，无 decisions 中间产物）：N_DQ1-3（RS 对照）+N_DQ4（violation_condition 必填+mode 值合法）+N_DQ5（引用对账+三段式+**禁 tmp**）+N_DQ9-10（SQL 文件在位/**producer 落盘纯 {rule_id}.sql，装配器 rename 标准装饰名+回写真值**——2026-09-21 通道收口：文件名=rule_id+rule_name 纯函数，信息已在 dq.json=机器派生，LLM 手算清洗必错/SQL 文本对账：三段式+**目标别名列 ⊆ 目标表字段拦幻觉列**+FROM ⊆ 源表∪目标表拦 tmp+**output_form 分级**[row 缺省=行级查业务键输出列/set=集合级（数量一致性/聚合对比）天然无业务键不查——2026-09-21 修三族模板与业务键硬校验的矛盾，producer 曾被迫自删规则砸序号]）+补全（idx/sql_file/mode 缺省/meta）+ts.md 表格渲染。**producer 无删除权**（已定号条目取消唯一通道=declined 申报人拍板；契约矛盾 ⚠ 上报；删除后空号合法永不重编）。**归属（2026-09-21 消漂移）：producer 写完即跑修到全绿才交卷（唯一校验入口）+ engineer 收卷四数对账轻复核**——旧「engineer 跑」是两跳时代遗产（agent.md 角色边界残留句已清），按任务 prompt>身份层>SKILL 杠杆 4c prompt 已带自校指令。**锚定声明/compare_sources 暂缓**（用户定调：opt DQ 变更低频精简优先——dq_impact 影响分析走 violation_condition/SQL 粗提兜底，opt 实遇再迭代；N_DQ6-8 契约随声明退役）。
- **验证只两层**（EXPLAIN 预检层被否决——DQ 检查性能无拦停意义，慢也得有；语法错 6b 炸了只重跑 DQ 段分钟级）：L1 静态（assemble_dq，producer 会话内写完即跑——check_sql --dq 已并入 N_DQ10）+6b 真跑（run_dq_checks 换读 load_dq_rules：dq.json 优先/旧 ts.dq_rules 兜底）。
- **失败回路**：FAIL/MISSING 恢复 producer 修（限 3 轮，只重跑 DQ 段）；**ALERT 零自动回路**（防 LLM 空转迭代语义问题——它改不出"通过"只会空转，方案在人手里），攒齐进闸口②一次人判三选一（回改/人定口径或取消[producer 照译不自己想]/豁免[dq.json 标 waived+理由]）；**对比式 0 行双义提示**（口径一致通过/口径写错恒等失效——UT 区分不了，闸口②人审口径）。DQ 全生命周期人触点=闸口①+②各一次，无新增停等。
- **范围收敛（用户砍需求防过度设计）**：DQ 制品（xlsx）**不做**——export/LTS 仅数据源被动适配（dq 任务行从 ts.tasks.dq 改读 dq.json.tasks，制品形态零变化）；豁免=dq.json 标记不携带下游；N_DQ1 兜底只挂 6a 一道（RS 有需求但 dq.json 缺失→fail loud）。
- **迁移与兼容**：旧 ts.json 的 dq_rules 键原地无害（load_dq_rules 兜底读），archive 旧档 advance 自然换代；DQ 为空的资产 producer 不起调、ts.md 无 DQ 章节——全程零变化非破坏。view 删 dq 段（designer 输入再减一块）；slice_ts --dq 退役（DQ 切片入口=pick_dq_context）；dispatch_plan 删 dq 字段（DQ 不在编码段）。
- **opt 补环（块三待落地）**：影响分析（change_request 变更字段∩baseline dq.json 锚定→重做清单，确定性集合运算，进闸口①'材料）→ producer 重做受影响条目（同在闸口①'前完成，与 new-pipe 对称）→ 围栏管 DQ 变更恰好 → **ut_opt 加 DQ 段**（重做条目真跑——原为缺环）。

### DQ RS 驱动改造（2026-08）〔已被 2026-09-14 DQ 拆分取代，留档〕

DQ 产出从"designer 随机决定"改为"**完全跟随 RS**"，消除"一次有一次没有"的不稳定。核心：
- **DQ 100% 跟随 RS**：`rs_input.dq_requirements` 非空 → designer 翻译产 `dq_rules`；为空 → `dq_rules` 留空。
- **designer 是翻译者**（不是搬运工，类比 field_logics 写 design_logic）：scope/check_type/rule_name 跟 RS 一致，**violation_condition 写违规条件的 SQL 表达式**（检查对象=目标 F 表，如 `t.order_amount IS NULL`——DQ 版 design_logic，coder WHERE 直搬不再翻译自然语言），rule_desc 写口径说明（阈值来历/告警级/方向备注）。
- **取消"标准三项"系统兜底**（主键唯一/审计非空/记录数不再无条件产）。
- assemble_ts 的 LD 层校验：N_DQ1（硬阻断，RS 有 DQ 但 dq_rules 空）/ N_DQ2（warn，条数偏少）/ N_DQ3（warn，RS 无但自加）/ **N_DQ4（warn，缺 violation_condition——存量兼容软引导）/ N_DQ5（硬，violation_condition 引用目标表没有的字段）**。
- DQ 调度任务条件化（dq_rules 空不建 tasks["dq"]）；coder 条件化调用（dq_rules 空不调）。
- preprocess build_compact 加 `dq` 段（designer 读 view 就看到 RS 的 DQ 需求）。
- assemble_dq.py 已退役删除（2026-08）：eval-suite 改走 coder 生成 DQ（对齐生产 4c），两路 DQ 产出统一，无脚本兜底。
- **DQ 工具契约（2026-08-28）**：slice_ts --dq 附**资产级 source_tables 并集**（跨表检查用 schema 全名）；check_sql 加 **--dq 模式**（括号/无 SELECT */行注释/表引用 ⊆ 检查对象+资产源表/schema 前缀/输出列含 business_key）——dws-dq SKILL 原"不跑 check_sql"已改；**输出列契约定死：业务键 + 违规字段本身（输出值不是字段名清单，列名=字段名）**；DQ 模板进 dws-dq 自己的 SKILL（DQ 知识跟 skill 走，不进 etl-templates）。
- **语义契约 + UT 执行验证（2026-08）**：DQ SELECT = **违规行探测器**——0 行=通过，非 0 行=告警；阈值/比例逻辑全收 WHERE/HAVING，工具只判行数。designer 的 rule_desc **必须写明违规方向**（防译反，例："违规=order_amount IS NULL"）；coder 输出业务键+违规值列、文件名用切片 `--dq` 各条附的 `_file`（`dq_{NN}_{清洗check_type}.sql`——唯一键是 dq_rules 数组序号，check_type 是检查类型不是规则身份会重名；清洗消自由文本非法字符/空格；run_ut.dq_filename 单点，UT 与切片同源派生，coder 不自拼名）。ut_execute 尾部内嵌 DQ 阶段（`run_dq_checks`：dq_rules 非空且数据完整才执行；COUNT 包裹判行数，告警才 LIMIT 采样）——三分结果：FAIL/MISSING 回 coder（SQL 类）；**ALERT（非 0 行）阻断出口（exit 1）**，闸口② 人判（SQL 方向反→coder / 阈值口径不合理→designer / 数据真脏→人定）；中间阈值结果依赖数据分布，人工确认预期。UT 零结果证明"SQL 可执行+当前数据不告警"，不证明阈值绝对合理。

### 工程治理：工具注册表 + agent 瘦身 + legacy 清理（2026-08）

- **工具注册表**（`docs/tool-registry.md`）：全管线脚本按**调用方**分组（command / designer / coder / imported），澄清"脚本住哪个 skill 目录 ≠ 谁调它"（preprocess/precheck 等住在 dws-design 但由 command 调）。含"读 ts[rules/init]"列——init 下游物化的进度表。编码约定加一条：**改/加脚本必须同步 tool-registry.md**（防漂移，之前 AGENTS.md 结构树已漏 pick_fields）。
- **agent 瘦身**：dws-designer.md（197→85 行）/ dws-coder.md（112→65 行）——把抄 SKILL.md 的工作流/工具用法削回指针（coder.md 自认"与 SKILL §2.4 保持一致 改动要同步"的双写消除），只留身份+权限+角色独有行为+工具清单。分层定型：tool-registry（工具WHAT）+ agent.md（岗位）+ SKILL.md（工作流唯一源）。agent.md 独有的关联决策（倒推 JOIN / INNER-LEFT）迁进 SKILL §2 第2层。
- **legacy 清理**：删 sql_validator.py / validate_ddl.py / verify_files.py（全仓查引用，零生产引用、零/孤儿测试）。assemble_dq.py / run_ut legacy main() 的整改原挂闲时任务六，**已完成（2026-08）**：assemble_dq.py 删除（eval-suite 改走 coder 生成 DQ，对齐生产 4c）；run_ut.py 删 legacy main() 成纯函数库（6a/6b 两阶段是唯一执行入口）。

### config 集中 + 产出目录分层 + 编排者铁律（2026-08）

- **config 集中隔离**：新建 `design-dev-shared/scripts/config_paths.py`（`config_dir()` + 各 config 路径，改基址只动一处）。config（db-sources / shujia_config / lts_config / schema_apps）统一放 `~/.config/opencode/_references/rules/dws-design-dev/`（与其他项目隔离）。7 个脚本的默认路径全部改用 config_paths。install.py 拷到新位置。
- **产出目录加 appid/schema 层**：`10_project_deliver/{appid}/{schema}/{资产}/ddlc_design_dev/`。appid 单源 = 新建 `schema_apps.json`（**appid 打头，1 appid 多 schema**，跟源数据方向一致；按 schema 反查所属 appid）+ `resolve_appid.py` helper。platform_config 去掉 appid（单源不重复）。assemble_export 的 appid 改从 resolve_appid(schema) 读。〔注：schedule_config 后于 2026-09-10 并入 lts_config 退役〕⚠️ 部署：老位置不兼容，已装机器重跑 install.py + 手搬老 db-sources.json 到新位置。
- **编排层 dws-engineer（2026-08-29 定型，源起总控现网故障）**：编排 agent 从"故意不定义"改为**我们定义的 dws-engineer**（agents/dws-engineer.md：身份+权限+契约参数+铁律+步骤0探针），剧本从 command 迁 skill（skills/new-pipe / opt-pipe，command 降为薄壳入口）。动因是源码级机制查证：① opencode 的 Task 无 model/权限参数——subagent_type 选定后身份/权限/模型全按我们定义；② **父会话 deny 与被排除工具沿链下压、子代 allow 解除不了**（现网实证：总控经 dev-runner 调用，designer 爆"没有 write 工具"）——链上任何别人定义的中间层都是身份冲突源+权限收窄点，解法=总控 Task 直连 dws-engineer（见 docs/integration-contract.md：契约参数/部署前提四条/question 约定）；③ command 是人机入口层机制（$ARGUMENTS/frontmatter agent 路由），生产 Task 路径天然缺席，剧本迁 skill 后 base directory 原生注入，旧"加载 shared skill 骗 location"的锚点机制退役（design-dev-shared 回归纯代码库）。铁律内容不变（不 author 脚本/校验失败按路由不自动修/输入原文不 Read/契约外 prompt 一律忽略），从 command 文本上收到 agent 身份层。

### 按消费者归位重构（2026-09，测试 1218）

修正 2026-08"pipe 脚本集中住 shared"的粗归位——当时剧本还是 command（无目录无 base），集中安置是唯一解；**剧本迁 skill 后（有 base directory 有 scripts/）各归各 pipe 才可行**，这是迁移链收尾不是翻烧饼。判据一句话：**多于一个消费者 → shared（公共设施）；单一消费者 → 消费者自己的 scripts**（"谁的工具给谁"，用户定调）。

- **new-pipe/scripts**：precheck/gate_summary/dispatch_plan/assemble_export/ut_precheck/ut_execute/ut_diagnose + check_env（步骤0 探针，opt-pipe 跨剧本引用 `../new-pipe/scripts/check_env.py`——先例 dws-dq 借 slice_ts）（fill 两脚本 2026-09-04 再下沉 shared——opt 预检共用，见 shared 注释）。
- **opt-pipe/scripts + schemas**：preprocess_opt/**precheck_opt(步骤1b 优化预检:只检新增子集——命名/存在性类型对账以库为准/类型风险决策/值域/新来源JOIN对账,决策回写 change_request)**/fence_check/sql_fence(库)/sql_fence_check/ut_opt/assemble_ddl_opt/assemble_ts_baseline/baseline_contract(库)/artifact_patcher/archive_writer + baseline_v1.schema.json（伴生数据随脚本走）。
- **shared 瘦身为真公共设施**：共用入口（preprocess 两剧本共用 / check_db 两剧本共用 / assemble_ddl 被 new-pipe 直调+opt 侧 assemble_ddl_opt import / resolve_appid 被 preprocess·assemble_export import）+ 公共库（dws_db/config_paths/run_ut/sql_parse/dws_standards/ts_compat/type_compat/schema_query）。
- **步骤0 双写收敛**：删 engineer.md 步骤0 段（曾带"skill 加载前就要 skill base"的时序死结），改"开工第一动作=加载剧本"——探针+工具面自检唯一源在剧本 SKILL 步骤0（opt-pipe 本轮补上）。
- **依赖防线补口（同轮，实证案例驱动）**：check_env 步骤0 补**运行时依赖逐包对账**（requirements.txt vs 当前解释器——openpyxl 3.1.2+新 pandas 在 pd.ExcelFile 即炸、被 preprocess 吞成"mapping 无法加载"才暴露；`>=3.1.5` 是 pandas 引擎硬下限**不是可放宽项**）；install 删自建 venv 死件（装检对象曾是 venv、运行时真身无人对账）改对 find_python 解释器便利安装 + 拷 requirements.txt 进 **config 目录**（与其他 config 同目录，config_paths.requirements_path 唯一定位，check_env 读它；仓布局 fallback 仓根）；preprocess 加载失败把 load_error 诊断（原始异常全文）并入 RuntimeError 不再吞。**部署边界定调（2026-09-01 用户拍板）**：install.py=维护者自测安装器不上内网；内网生产仓不携带 requirements.txt（环境依赖由部署侧统一管）——check_env 依赖对账改**开关式**（config 目录放清单才查，没放静默跳过零输出——内网默认不查零消耗，想开启放文件即开）；我们的内容一律在内部仓 `.opencode/` 子目录下，**不在内部仓根暴露**（sync 曾短暂把根文件加进同步范围，已撤回）。
- 12 个搬动脚本加标准 bootstrap（`parent.parent.parent/"design-dev-shared"/"scripts"`）；**test_layering 扩规**：shared 禁上翻任何 skill 目录 + pipe 脚本禁跨 pipe/跨角色 import（AST 含 lazy）；conftest sys.path 五目录。

### 待讨论 / 闲时

- **config 三合一终态（2026-09-10）**：`platform_config` 退役拆两半——`shujia_config.json`（名实相符只含术加内容 shujia_tenants）+ `lts_config.json`；`schedule_config`（任务路径）随后**并入 lts_config 退役**——用户定调：LTS 配置都是平台上已存在的事实（同域），设计期（assemble_ts 盖章任务路径进 ts.tasks 后冻结，闸口①人可见）与导出期（assemble_export 现读 consts）只是消费时机不同，且 schema 维度只写一遍。lts_config 结构：default/schema_mappings 平铺层（project_name/task_group + init/dq 任务种类子键[两维度嵌套，修复旧 override 不分 schema 缺陷] + cluster_local/db_name[导出期键，两消费者键不重叠；V_GROUP_CODE 规则组编码是资产级——出厂 GR_{表名} 占位符与 RULE sheet 同款，内网取码脚本一次回填两处，init 任务用 GR_{表名}_init]）+ 全局 dep_task_ids（缺键跳过该依赖行不阻断）。datasource_type 纯常量归代码。旧 ts.json 的 project/task_group 兜底删除——缺字段标"待配置"。历史：2026-08 收敛为单块 shujia_tenants；schema_mappings/default 同步退役（project_cn/business_owner 是租户属性进 shujia_tenants[appid]，租户块合并是任意键覆盖故代码零改动；schema 级覆盖能力代码保留，真出现同 appid 不同 schema 差异再启用）。
- **闲时任务六**（assemble_dq 退役 + run_ut 去 legacy）**已完成 2026-08**：assemble_dq.py 已删（eval-suite 改走 coder 生成 DQ）；run_ut.py 删 main() 成纯函数库。
- **函数库下沉消依赖环（2026-08）**：闲时任务四挪了 pipe 入口但库留在 skill 目录，造成 shared↔design / shared↔coding 两个依赖环（lazy import + 3-目录 sys.path bootstrap 掩盖）。修复：run_ut / ut_diagnose / type_compat 整文件下沉 shared；STANDARD_AUDIT_TEMPLATE 抽出 `dws_standards.py`；SQL 解析原语抽出 `sql_parse.py`（check_sql 反向 import 保旧名）；删全部跨目录 bootstrap；顺手删零引用的 `lib/dws_preprocessor.py`。**分层铁律入册 + `tests/test_layering.py` AST 守护**（含函数内 lazy import——上翻正是靠它藏的）。测试 730→732。

---

## 优化场景（opt-pipe，2026-08 建成新增字段 add_field，后扩类型/口径修改）

存量资产精确变更交付。设计全集见 `docs/specs/opt/00-08` + 总览 `docs/architecture/opt-架构设计.md`；测试指引见 `docs/specs/opt/11-测试指引.md`。要点：

- **★ 目录模型终态（2026-09-07 与架构师定调；新建=特殊优化场景，两场景目录统一）**：资产标识 = mapping 声明的目标表（铆定 I 视图；只存 F 即 F 名）。三目录：`archive/` = **资产档案·可信基线**（git 合入对象：ts.json/ts.md/etl/{rule}.sql/dq//**ddl**（完整可用资产形态——重建环境一目录全搞定，ts 落位同产保一致）/**export**（制品包——patch 链底本）/decisions.yaml/MANIFEST.md 版本索引）；`build/` = **增量现场**（新建=全部产出[={deliver}]/优化=变更产出；开工清场只留最新、不进 git）；`archive_tmp/` = **临时档案**（仅优化：档案副本起步，过程维护进度态全量[ts/DDL/新 SQL/patched 落位]，最终确认后**三步全量替换**上位，中止留存=保存进度）。git = 独立回溯备份通道（提交由人管理）。新建收尾 adopt（build **复制**本源件建档+MANIFEST——build 保留完整交付现场）；优化收口 advance（全量替换+MANIFEST 追加；确认前档案零改动=天然回归点）。baseline = archive/ 本体直读。
- **入口两段式（2026-09-07；v1 入料路径已退役 2026-11-04 一波换彻底）**：①`archive/ts.json` 存在→直接当 baseline（new-pipe 建的档或历次 advance 推进过）；②无档→收 **ts 草稿**（`facts --format ts_draft` 产物；audit_ingest 审核→assemble_ts_baseline 逐字建档；遇 asset_facts json 一律 fail loud 指引转 v2）。边界：有档又交 json=线上被外力改过→问人后覆盖重入料。**不验真输入**（默认准确，压力给供方）。
- **输入（v3 变更记录页签格式 2026-10-14；分拣器 2026-09-01 退役——契约参数直传）**：全量 mapping（实体级/属性级当前态 + 「变更记录」页签：八列结构化[序号/时间/页签/变更key=分组|源表别名或分组|目标字段名/变更列，特殊值`资产字段`=整行新增/变更类型 MODIFY|ADD|DELETE/变更前/变更后]，历史批次累积按时间 YYYYMM 区分）+ RS（口径材料：DQ/调度/回刷意向职责不变，表格加"变更记录"列区分本次；变更事实主源在 mapping）都是契约参数 `--mapping/--rs` 文件路径直传 preprocess_opt（内网命名无关键词约定，脚本不猜输入）；版本锚点 = 页签最新批次时间归一 YYYYMM；改名=先删后加两行（DELETE.变更后=ADD.key 严格证据合成）。资产一致性校验按 **I/F 镜像归一**比基名（mapping 写 I 视图、baseline 记 F 表是同一资产）。**变更类型支持面（2026-10-22 扩类型/口径修改，内网第一案例综合场景）**：属性级整行 ADD（新增字段，可来自新表）+ 实体级整行 ADD（新增来源表声明→new_sources 段，与字段引用两向联动 warn）+ 属性级 MODIFY·目标字段类型（类型修改→modify_type_fields 段，三方对账[变更前≈baseline/变更后≈mapping 当前态，types_compatible 归一比——单点在 shared/type_compat]；precheck_opt 方向决策 assess_type_risk 唯一源——扩容放行/收窄·跨大类 TYPE_MODIFY_RISK_PENDING 人三选；申报字段豁免 field_type_drift）+ **属性级 MODIFY·映射表达式（口径修改 modify_logic——字段含义纠偏/逻辑重写。对账分级[变更后≈当前态 error/变更前≈baseline 宽松 warn——baseline 存翻译态]；designer decisions.modify_logics 翻新口径（N36/N38 引用门禁），落点脚本自动定位（processed logic 替换/direct→processed 迁移）；fence 桶恰好性[声明字段 logic 许变+桶归属许迁，**未声明口径被改=越界——logic 内容比对为口径修改新增守门**；direct 串进桶索引（补既有盲区）]；sql_fence 白名单放行不比对内容[内容锚=design_logic+闸口①'人审]；UT 双跑豁免；gate 新旧口径并排+**回刷意向人定**（同列新旧含义混置，重算与否业务拍板不自动））**。**类型修改全链**：assemble_ddl_opt 产 `ALTER TABLE ... MODIFY` 变更单；切片 declared_modify_types+cast 包裹硬约束（内层原文不动）；sql_fence cast AST 判定（剥别名 Cast 节点+内层归一==baseline+类型匹配，`::` 短写法同）；ut_opt MINUS 豁免+新类型空值抽查（ALTER 转换失败脏值落 NULL=事故信号）；patcher TargetFields 类型单元格；dq_impact 变更字段集并入（类型+口径）；gate 类型修改段（决策标记并排）。其余变更类型（映射规则列 MODIFY/DELETE/rename/列级 ADD）识别+存在性事实报告待扩展。
- **步骤 1b 优化预检（precheck_opt，2026-09-04 补齐——对齐 new-pipe 1b）**：只检新增子集——命名规范/源字段连库存在性+类型对账（**以库为准**回填）/类型风险决策（人三选，回写 change_request『decision』标记：原始输入='直接复制'勿推翻）/值域探测（整数位溢出退 BA）/新来源 JOIN 键对账（转换/改关联键/接受）。检测原语复用 shared（risk_checks/schema_cache，2026-09-04 搬体留名下沉，new-pipe re-export 零破坏）。无库降 warn。
- **设计侧校验补齐（2026-09-04；N38 等价 2026-10-23 缺 a 补）**：assemble_ts_opt 补引用门禁（N36 等价：三段式/未限定硬拦 + **N38 等价：新口径限定引用查存在——源表查 schema_cache[precheck_opt 拉新源∪baseline 全部源表，"来源表结构没拿到"的实况是 cache 有但此面没人查]/ts 表查结构声明集，解析域含 decisions 自带 new_joins，幻觉列硬拦、无 cache 源表侧宁放过）+ 新 JOIN 键类型比对（N_JOIN2 等价：schema_cache 门控，跨大类须内联 cast）+ 断言三空硬拦（批2）。闸口①'材料 = gate_summary_opt 确定性产出（逐字段落位表/新 JOIN/决策标记/回刷——不 AI 摘要），分场景模板含退 BA 一等选项。**信息底座对齐定调（2026-10-23）**：opt 与 new-pipe 的合法差异只有检查范围=增量子集；信息底座（cache 覆盖）应相同——precheck_opt 的 schema_cache 拉取范围已含新源∪baseline 全部源表，缺的只是消费面（N38 此补/ut_opt describe 列序对账补齐/explore 批量模式 --ts 锚点当 opt 引用确认器挂 SKILL）。
- **★ 断言对齐新建（2026-10-23 批2，用户拍板"断言逻辑与新建一致——要新 JOIN 就得有依据，不能只是声明"）**：①取证通道——preprocess_opt 产切片评估上下文 `_internal/eval_context.json`（最小 rs_input 形态只含新来源表，探针引擎 explore/eval_workbench **零改动**，切片=确定性适配器）+ 工作单预填进 change_request.eval_worksheet（新源 join_condition 预解析，`?` 行=键唯一性实测位），designer 一次 `explore --rs eval_context.json --eval` 实测数字直贴 join_safety.reason；②组装器断言三空硬拦——strategy 空/join_key_unique 缺结论/**reason 空（断言必须有依据句）**，连不上库=reason 标「未实测」+输入依据不阻断（宁放过同新建）；③闸口①'断言对照——`diagnose_fanout_opt --placed`（围栏后、闸口材料前）：只测**增量血缘路径规则**（新字段落位∪中间表产出∪口径修改所在——新 JOIN+增量路径存量 JOIN **按需点亮**，其余存量冻结不测），证伪→回 designer 限 3 轮；与新建"评估层 --eval+闸口① diagnose --all"断言-实证闭环同构。
- **UT 增强（2026-09-04）**：ut_opt 每规则 EXPLAIN ANALYZE 真实执行+计划两门槛落盘（复用 explain_check）+ 新列空值检查实现（全 NULL=疑似新 JOIN 关联不上）+ 失败分流表（SQL→coder/对比 FAIL→先跑 diagnose_fanout_opt 产证据再人定根因/提示级→闸口②'）。
- **两级声明 + 三段审计**：change_request（业务说了什么，preprocess_opt 产）+ ts.change 段（落位，designer 声明、assemble_ts_opt 组装）→ fence_check（ts 级围栏，恰好等于双向）→ sql_fence_check（SQL 级围栏，**闸门单点在 pipe**）。回路铁律：产物变→围栏重跑→才进 UT。
- **★ designer 输入面=认知链（2026-10-23 批1 定稿——五轮架构讨论收敛：材料/判断/装配三层，两链在 merge 汇合）**：权威链锚 ts（archive=已交付记录，围栏基准/底稿/DDL 投影）；**认知链用 decisions 语言**——baseline_view=decisions 语言地图（锚点[粒度/主键]·规则拓扑[源/JOIN·safety/读中间表]·别名对照[SQL 实际别名=落笔权威]·语义空位 ▢ 标注；**adopt 档判断位有值=真意图随档可见，逆向档空位——由数据存在性自然呈现，渲染器不分叉**）；确定性判断位预计算（build_alias_map 别名对照/build_placement_hints 落位预判三态→change_request.placement_hints）；逐字段血缘 dump 退役（territory——变更涉及字段的存量条目已内联 change_request modify 段）。**SKILL 输入契约禁读 territory**：archive/ts.json、archive/etl/*.sql、全量 mapping、全量 RS 一律不 Read（与新建「rs_input.json 不 Read」同构——128K 压缩根因=territory 泄漏非输入天然大，实测守纪律输入 ~13K token）。
- **★ 体检报告与披露分级（2026-10-27 批1 定稿——用户拍板"报告要全，但不必全修才能走"）**：①跨脚本短路修复——preprocess_opt 阻断时 change_request **仍落盘**（`_blocked_errors` 随件内联），precheck_opt 降级跑独立项并聚合《输入体检报告》（`build/_internal/input_health_report.md`：三层分组[必须修（含上游阻断并入）/待决策（PENDING 归并）/带病可继续（披露）]+增量段[▲新增/✓消失 vs `ddlc/last_input_health.md`——preprocess 清场前抢救的上轮报告]）——修输入循环从最多 4 次降到 1 次；②`_blocked` 残次 change_request 不得进设计（precheck exit 2+SKILL 铁律双保险）；③**新检查默认披露级**规则——升阻断必须论证"影响本次变更"（P1 三缺口 G1 变更记录↔当前态全变更类型对账[DELETE 行仍在/未支持列变更后≠当前态]/G2 台账缺页反向[baseline 有台账无且无 DELETE 行]/G3 DDL 列↔ETL 投影列差[渲染进 view 披露段]全部按披露级落地）；④带病确认挂闸口①'第四问（仅 ▲新增/恶化才弹——防确认疲劳，与"已知接受不重复弹"同构）。
- **存量语义不补**（主键/粒度/关联安全留空+豁免——SQL 围栏+UT 全量质检兜底）；新 JOIN 必须 join_safety（opt-playbook）。
- **步骤顺序（2026-09-01 修正）**：DDL 变更单（assemble_ddl_opt）**先于 UT**——ut_opt 依赖 ALTER 应用新列，变更单缺失 fail loud（exit 2 流程顺序错，不再静默跳过错分 coder）。
- **UT = ut_opt.py**（独立入口零触碰 ut_precheck/ut_execute，双跑对比 2026-10-26 退役——SQL 围栏 AST 级更严+主键全集替代）：结构序列（回退→CREATE 新表→ALTER→I 视图重建）+ EXPLAIN 单侧真跑（计划两门槛）+ 写路径按名投影包裹 + 资产检查 run_ut_check 全集（主键审计豁免已移除——UT 是资产质量门）+ 新列空值抽查（全 NULL=新 JOIN 关联不上信号）+ DQ 段全部条目。
- **制品 = 严格 patch**：assemble_ddl_opt（ALTER 变更单+回退脚本+差异审计）+ artifact_patcher（xlsx 交付副本+patch 说明，存量声明漂移不碰；`--source`=**目录唯一形态**一般 {arc}/export/——扫内 xlsx 术加包 patch/非术加跳过披露/全非术加 fail loud，yml 代码仓通道已退役 2026-11-04）；ts 不是制品再生源（原则8）。assemble_ts_opt 补产 ts.md（档案 ts.json/ts.md 成对）。
- **opt 新 SQL 落盘名 = {rule_code}.sql 与档案同名**（一个规则一个文件，新 SQL 即该规则当前版；advance 同名覆盖推进）。
- **DQ 补环（2026-09-14，随 DQ 拆分落地）**：步骤 3.5 影响分析（dq_impact.py，变更字段∩锚定/变更来源∩compare_sources 确定性集合运算→重做清单进闸口①'材料）→ producer 只重做受影响条目（decisions 全量交卷：重写清单内+原样抄清单外；SQL 落 build/dq 同名覆盖，装配 `assemble_dq --dq-dir {build}/dq --no-rs-contract` 产 arc_tmp 的 dq.json/ts.md DQ 章节）→ 围栏后 cp 入 arc_tmp → **ut_opt 尾部 DQ 段自动真跑**（对比/INSERT 全过后；ALERT 阻断出口归闸口②'）→ advance 时 dq.json/dq 随 arc_tmp 全量替换自然进档案。baseline 旧形态（dq_rules 在 ts 里）dq_impact 粗提锚定兜底、ut_opt 兜底读。
- **对存量零接触**：opt 脚本全住 opt-pipe/scripts（assemble_ts_opt 在 dws-design）+ slice_ts 加法扩展 --baseline-sql；assemble_ts/ut_*/assemble_ddl 本体未动。
