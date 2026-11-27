# 古籍检索库（08）

把 01–05 目录里的 29 部子平古籍做成可检索的本地索引：繁简归一 → 章节切分 → BM25 → 行号级引用。输入一个排盘结果，它能给出“哪本书、哪一卷、哪一行”的依据清单；它不判断格局，也不替你合成“唯一用神”。

01–05 另有 1 份 1937 年序跋转录（《穷通宝鉴评注》徐序、余序），属**版本研究材料，不是古籍条文**，按版本纪律不进正文检索索引：现代转录文字若混进语料，可能被解释层误当“原文依据”引用。它在 `registry.py::NON_INDEXED` 显式声明；`build.py --check` 会审计 01–05 每个 Markdown 是否「已登记」或「已声明排除」，新增语料不会静默漏掉。

## 一、它解决什么

- 225 万字符进不了模型上下文，必须先检索、再引用。
- 同一本书有多个本子（子平真诠 3 本、滴天髓 2 个注本系统、珞琭子 4 本），不能互作独立旁证，检索层必须标版本族并只出首选本。
- 引用要能回查：每条结果带书名、卷次、章节路径、行号区间，可直接在原 Markdown 里核对。

## 二、快速使用

### 重建索引

```bash
cd "08_检索库"
PYTHONIOENCODING=utf-8 "D:/Caches/ziping-paipan/venv/Scripts/python.exe" build.py
```

约 7 秒，写入 `index/chunks.jsonl.gz` 与 `index/meta.json`。索引不落 pickle，进程内构建（首次查询约 2–3 秒）。

新增语料后先跑 `python build.py --check`：它校验登记表文件齐全，并确保 01–05 每个 Markdown 都已登记或在 `NON_INDEXED` 声明排除；有漏项直接返回非零，不会静默建出一个缺书的索引。

### 命令行

```bash
python cli.py search "伤官见官" --top 5 --show
python cli.py search "夹禄" --school gufa --show
python cli.py search "正月庚金" --include-charts --show
python cli.py cite "ziping_zhenquan_pingzhu#0001"
python cli.py facets
```

`search` 支持 `--top/--school/--book/--family/--segment/--include-charts/--include-variants/--variant-diff/--show/--width`。`--variant-diff` 会对同一 `dedup_key` 的同源片段做字符级异文对齐。

### Python

```python
import context, retriever

r = retriever.get_retriever()
res = r.search("月令用神", top_k=5, schools=["geju"])
ctx = context.build_context(cast_payload, per_query=3, max_passages=24)
md = context.to_markdown(ctx)
```

- `res` 字段：`query / normalized / tokens / expansions / candidate_count / hits`；命中项含 `citation / line_start / line_end / text / text_sim / role / role_label / variants / school_labels`。启用异文后增加 `variant_collation`，含相似度、差异位置、首选本片段与各同源版本片段。
- `ctx` 字段：`rules / input / pillars / warnings / facts / plan / groups / passages / empty_queries / engine_versions`。

### 网页（已挂在 07）

启动 `07_排盘程序/web/server.py` 后，排盘结果工具栏多一个“查原文”：

- “按本盘生成依据”：自动生成 15 组左右的检索式，按流派分组列出原文。
- 检索框：直接查条文，可限定流派。
- 勾选“显示同源逐字异文”：对同一 `dedup_key` 的版本按章节和字符相似度对齐，显示增删改字及对应行号。
- “显示简体转写”：仅影响显示，引用行号仍对应原书原文。
- 接口：`GET /api/facets`、`POST /api/search`、`GET /api/variants`、`POST /api/context`（见 `07_排盘程序/README.md`）。

## 三、数据口径

- **版本族**：`registry.py` 为每本书填 `dedup_key`，同键视为同一版本族的副本。检索默认同族只保留首选本，并在结果里注明“同族另有 N 本”。
- **角色**：`primary` 首选本 / `original` 无注原文 / `compare` 对校本 / `abridged` 节本 / `separate` 独立注本。
- **流派**：`geju` 子平格局·月令用神、`wangshuai` 旺衰扶抑·日元强弱、`tiaohou` 调候·寒暖燥湿、`bingyao` 病药·通关·中和、`gufa` 古法禄命·纳音神煞、`xingming` 五星星命·七政四余、`jichu` 五行基础理论。一本书可挂多个流派。
- **段落**：`正文 / 原文 / 徐注 / 表格 / 命例 / 代码`。命例盘式与代码块默认不参与检索，`include_charts` 可召回。

## 四、切分规则

三类排版分别处理：

1. 有 Markdown 标题的书（渊海子平、滴天髓阐微、子平真诠评注）：按标题层级成节，`#` 定卷、`##` 定章。
2. 节名独立成短行的书（三命通会、神峰通考、五行精纪、演禽通纂）：短行 + 空行 + 体量阈值判定为标题；卷次用正则 `卷X` 识别。
3. 节名紧贴正文的书（张果星宗、命理探源）：短行即视为标题，全角缩进行视为新段。

参数：目标 520 字、上限 900 字、下限 140 字；超长段落按 `。！？；` 再按 `，、：` 断句，单段上限 700 字。假标题闸门拒绝含括号书名号、干支密度 ≥60%、含“撰/著”、含“时日月年”的短行；文前提要、目录、抓取注记会被剪除。

命例块（天干 ≥3 且地支 ≥3，或出现四连干支）标为 `chart`，子平真诠评注识别出 379 个。

## 五、检索算法

- 中文二元组切词 + 繁简/异体归一（`zhconv` + 139 条异体映射，如 眞→真、隂→阴）。
- BM25：`k1=1.2`、`b=0.75`，书名与章节标题权重 ×3。
- 短语加分：查询原串在正文出现，每命中一次 +6，最多计 3 次。
- 覆盖率修正：`score = base * (0.55 + 0.45 * coverage)`，覆盖率低于 0.55 的组合会被压下去。
- 过滤：流派 / 版本族 / 单书 / 段落类型 / 是否含命例；同族去重后按分数截断，保留 `score >= max*0.18` 的候选。

## 六、排盘到上下文

`build_context(payload)` 只从盘面事实出发，不判断格局：

- 取日主、月令、月令本气十神、年柱纳音、十神分布、合冲刑害。
- 生成检索式：月令用神、十神格局名、调候（“正月庚金”式）、旺衰（得时得地得势/身强身弱）、病药、通关、纳音、具体关系（三合/六害）等。
- 每条检索式标流派与“为什么要查”，逐条检索后按流派分组，附 `passages` 总表与 `empty_queries`。
- `to_markdown()` 输出可直接交给解释层的 Markdown，正文按 600 字截断，文末附三条使用约束（同族不得互作旁证、“用神”各书含义不同、检索式只是提问方向）。

下游还有 07 的派生层：`07_排盘程序/tools/build_derived_data.py` 直接读本库的 chunks，抽《穷通宝鉴》的「月支×日主」调候判语与《子平真诠评注》的取格章节，产物是 `07_排盘程序/data/调候.json`、`格局.json`；`build_bingyao_data.py` 从《命理探源》《神峰通考》《渊海子平》《滴天髓阐微》《三命通会》等书截取病药句读，产物是 `data/病药.json`；`build_conghua_data.py` 从《滴天髓阐微》《子平真诠评注》《命理探源》《神峰通考》《三命通会》截取从格、专旺、化气与禁例，产物是 `data/从化.json`。这些数据的行号与 `chunk_id` 都指向本库。**重建索引或改动切分规则后，要重跑这三个脚本**，否则派生数据里的引用会失效；重跑后再跑 `07_排盘程序/verify/derived_check.py` 回查。

本库的 `context.build_context()` 还被 07 的 AI 输入包直接消费：`engine/ai_input.py` 把排盘结果、派生候选与本库按盘面检索出的原文段落组装成八段式提示词，经 `POST /api/ai-input` 输出。检索结果只是材料，AI 层不得据此合成唯一用神。排盘结果新增的 `liunian` 只作为结构摘要进入第 2 段，检索库本身不计算流年。

## 七、验收与性能

`tests/test_retrieval.py --report` 共 14 项，全部通过，报告在 `verify/验收报告.md`。下列数字为 2026-11-25 重建索引后的口径，与 `index/meta.json` 一致（此前 README 里 6952 / 1,644,710 / 6534 是旧值）：

- 索引 6955 片段 / 295,191 词元 / 1,644,772 条倒排 / 平均 297.5 词元。
- 6 组繁简互查前五名完全一致。
- 8 条定点查询命中书名与章节。
- 7 个流派过滤无越界。
- 子平真诠三本合并 1 条并标注副本 2。
- 命例默认排除，`include_charts` 可召回。
- 6537 个正文/表格片段行号全部可回查。
- 01–05 共 30 个 Markdown：29 本登记 + 1 份声明排除，语料覆盖审计无漏项。
- 10 条查询平均约 10 ms 量级（逐次略有波动，最新值以验收报告为准）。

## 八、已知限制

- 穷通宝鉴不用“调候”一词（用“寒暖燥湿”）；查询侧现在自动补充“寒暖燥湿／调候用神”等术语，并在结果中回显补召回词。
- 从格／化气类术语分散（从化、从象、从财、从杀、从势、专旺、化气）；查询侧现在自动扩展这些古籍术语，仍保留原查询排序。
- 三命通会等四库本繁体无标点，需开“简体转写”辅助阅读；转写仅供阅读，引用以原文为准。
- 同族默认仍只做去重与首选本标注；勾选异文或使用 `--variant-diff` 时才做字符级校勘。校勘只报告文本差异，不自动裁定哪一字为正本。
- 命例盘式默认不检索；需要时显式开启。
- 序跋、抓取注记等非正文材料不进索引；版本线索查根目录 `底本补录报告.md`、`书目总览.md` 与 `06_按流派分类/00_流派总览.md`。

## 九、文件清单

| 文件 | 职责 |
| --- | --- |
| `registry.py` | 29 部书的元数据、版本族、流派、角色；`NON_INDEXED` 声明排除材料，`audit_coverage()` 做目录覆盖审计 |
| `normalize.py` | 繁简与异体归一、二元组切词 |
| `chunker.py` | 三类排版切分、假标题治理、命例识别、文前剪除 |
| `indexer.py` | BM25 索引构建与 gz 落盘 |
| `retriever.py` | 检索、过滤、同族去重、引用格式 |
| `context.py` | 排盘结果 → 检索式 → 带引用的上下文与 Markdown |
| `build.py` | 全量重建入口 |
| `cli.py` | `search / cite / facets` 命令行 |
| `tests/test_retrieval.py` | 14 项验收（含语料目录覆盖审计） |
| `verify/验收报告.md` | 最近一次验收结果 |
