# 项目长期约定：子平术（四柱推命）资料库

## 定位与结构

古籍语料（01–05，29 部典籍去重 23 种 + 1 份 1937 序跋）→ 流派索引（06）→ 排盘引擎与网页（07）→ 古籍检索库（08）。计算层与解释层分离；计算层只按明确规则产出结构，不合成「唯一用神」、不判断现实人生。**2026-11-26 Y先生授权**：解释层可产出按古籍口径的推论（六亲／吉凶倾向／应期候补），但须显式开启、标 `fact=false` / `falsifiable=false` / `decision_basis=false`；计算层纪律不变。

- 五星星命、演禽（05）与四柱法是两套系统，不得混用语料。
- 版本族同源不作独立旁证；子平真诠三本、滴天髓两注本、珞琭子四注本各有首选本与角色。
- 沈孝瞻「用神」＝月令格局用神；徐乐吾「用神」＝日元扶抑平衡用神，同名异实。

## 不可动摇的纪律

1. 古籍原文照录不改；29 处命例讹字走 `07_排盘程序/verify/errata.json` 白名单，引用注明校改。
2. 引用必须能回查书名、卷次、章节路径、行号；未回查标 `supported=false`。
3. 现代转录的序跋、抓取注记不进正文检索索引（`08_检索库/registry.py::NON_INDEXED`）；新增语料必须登记或声明排除，`build.py --check` 会阻断漏项。
4. 不整本复制现代排印本的校注／白话，不绕过会员墙与付费墙，不用来源不明的扫本。
5. 改 `08_检索库` 切分规则或登记表 → 重建索引 → 重跑 07 的四个 `tools/build_*_data.py` → 跑一键验收，否则派生数据行号引用失效。
6. 模型凭据与会话只存用户目录 `~/.workbuddy/ziping/`，绝不写进项目／同步盘；网页只回显脱敏值，日志不记 Key。无凭据时解释层一律 mock，不联网。
7. 细时间粒度（`payload.fine_time`）默认全关；判断层补细（`derived.reading.judgement`）只标规则命中／候补，不改格局 status、不合成用神、不改写四柱。
8. `engine/session_store.py` 的锁必须可重入（RLock），否则会话接口自死锁。改网页代码后必须重启 `web/server.py`。
9. 真实模型链路：推理模型（deepseek-flash）首选 `thinking: {"type":"disabled"}`，否则正文为空；提示词末尾的「使用约束 + 可引用书证索引」不能被预算截断；模型必须原样复制 `chunk_id`，禁止用章节号自造，否则引用全部 `supported=false`。
10. `verify/model_compare.py` 会调用一次真实模型、产生费用，只显式运行，不进 `verify_all.py`；报告不含 Key、不含完整提示词。
11. 命例对照样本库：720 命例只有四柱与大运、无出生日期，**不能排盘、不能生成 AI 输入包**；只作校勘／引用／评分基准。样本库改动后重跑 `tools/build_case_bank.py` → `case_bank_check.py`；`case_probe.py --check` 免费、`--with-model` 收费。评分存 `~/.workbuddy/ziping/case_ratings.json`。
12. 前端纪律：任何表格必须包 `.table-scroll`，否则 `min-width:680px` 会把整页撑出横向滚动；窄屏表格用 `data-label` 卡片化。改 `web/{index.html,app.js,style.css}` 后必须同步升 `?v=YYYYMMDDx` 版本号，并用 Chrome CDP 390px 量 `scrollWidth == clientWidth`。
13. 复核层（`derived.reading.review`）：只补六亲星结构／喜忌并列／药得力／引动复核优先级，不改四柱、不改格局 status、不合成唯一用神、不判六亲吉凶、不判应期。六亲三套口径并列，`data/六亲.json` 只引用已入库语料（chunk_id 实查），不触发检索层重建；性别未指定时 `kin.available=False` 不猜；宫位框架 `evidence: null`。**改 `engine/ai_input.py` 的 coverage 或约束时，必须同步 `schema/AI输入包.schema.json`（`coverage.additionalProperties: false`）与模板**，否则验收失败。
14. 六亲定位先核性别：阳年男命顺排／阴年女命顺排。男命妻星为财，女命夫星为官杀；未核性别时不得把「正官透干」当姻缘话题入口。
15. 断语层（`derived.reading.verdict`，`payload.verdict.enabled`）：**默认关闭**，开启才产出；关闭时既有输出与提示词零变化。规则在 `data/断语规则.json`（8 条、13 条书证 chunk_id 实查），命中与不命中都登记；含价值评判的古法条文命中但不采信；女命／无性别返回不可用。措辞一律「按某口径古书会读作…」，不写必然、不写现实建议。改 `schema/排盘输入.schema.json` 时注意顶层 `additionalProperties: false`，`local_datetime` 必须用 `anyOf` 而非 `oneOf`。
16. 授权不等于解除其他纪律：古籍原文照录、引用回查、版本族、不合成唯一用神、不改四柱／大运／格局 status 全部保留。

## 环境与常用命令

- venv：`D:\Caches\ziping-paipan\venv`（同步目录外）；依赖固定在 `07_排盘程序/requirements.txt`（tyme4py 1.5.1 / lunar-python 1.4.9 / astral 3.2 / zhconv 1.4.3）。
- 启动网页：`cd 07_排盘程序 && PYTHONIOENCODING=utf-8 <venv>/python.exe web/server.py`，本机 `127.0.0.1:8765`。
- 一键验收：`cd 07_排盘程序 && <venv>/python.exe verify/verify_all.py`（`--with-web` 需先起服务），报告 `verify/reports/全量验收报告.md`；单项超时 420 秒，`cross_check.py` 双库互校需 280–350 秒，不要调回 300。
- 复核层单项：`cd 07_排盘程序 && <venv>/python.exe verify/review_check.py --report`（12 项，含该盘固定探针与书证回查）。
- 断语层单项：`cd 07_排盘程序 && <venv>/python.exe verify/verdict_check.py --report`（10 项，含开关、口径守卫、书证回查与输入 schema）。
- 检索层验收：`cd 08_检索库 && <venv>/python.exe tests/test_retrieval.py --report`（14 项）。

## 交付习惯

- 结论先行，文档用表格；统计数字必须与实测／`index/meta.json` 一致，改动后同步更新 README。
- 缺口分三类：可立即补齐／需外部输入／长期未竟；不把无法验证的功能写成已完成。
- 项目根目录文档：书目总览、命例校勘记、底本补录报告、未下载书目及原因、遗漏书目核查、项目缺口与补齐记录、README。
