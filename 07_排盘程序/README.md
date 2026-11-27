# 四柱排盘台

本地运行的子平排盘引擎与网页工具。计算层和解释层分离：计算层只按明确规则产生四柱、派生项、大运、流年和计算留痕，不自动合成"唯一用神"、不判断现实人生；解释层在 Y先生 2026-11-26 明确授权下可产出标注为「按古籍口径的推论、非事实、不可证伪」的断语，**须显式开启**（见 [断语层说明.md](断语层说明.md)）。

## 当前完成状态

- 四柱：公历／农历及闰月输入、立春／农历新年换年、节气／农历月换月、午夜／子初换日。
- 时间：IANA 时区、历史夏令时、民用时间／真太阳时；保存 UTC、北京时间、计算时间及完整修正值。
- 派生：藏干、十神、纳音、十二长生、旬空、胎元、胎息、命宫、身宫、合冲刑害破、三合三会、禄神羊刃；常用神煞（天乙、文昌、驿马、桃花、华盖、将星、劫煞、亡神、金舆、魁罡、空亡）；候选层：格局（附成／败／救应规则命中）、调候、病药、从化（均带章节与行号引文）。
- 大运：传统顺逆及反向规则、四种起运换算、十步大运、起止日期与交运时刻；逐步列大运十神、藏干、纳音、日主地势、与原局四柱的合冲刑害、常用神煞。
- 流年：按立春或农历新年年界逐年列出干支、十神、藏干、纳音、虚岁、所属大运步，以及流年与原局／大运的合冲刑害；只列结构，不判吉凶。默认当前十年，可指定起止年份。
- 验证：双库四柱与节气互校、起运大运互校、流年年界与交运重叠校验、Meeus 独立真太阳时算例、43 项边界测试、古籍命例回归、大运扩展字段与格局成败救应回归。
- 网页：本地服务、规则并排对照、候选盘、提示、数据复制／下载、打印样式、“查原文”古籍检索面板、同源逐字异文、候选格局／调候／病药／从化卡片、大运表（十神／藏干／纳音／关系／神煞）与流年逐年表、八段解读面板、会话历史恢复。
- 已接入：古籍检索层（`08_检索库`，繁简归一、章节切分、BM25、流派／版本族过滤、行号引用）；派生规则层（格局候选、格局成败救应、调候候选、病药粗判、从化候补、常用神煞）；大运与流年层；AI 输入包（八段式提示词）；解释层 MVP（`mock` 八段结构稿、引用回查、`POST /api/interpret`）。
- 本轮已接入：小运／流月／流日、岁运引动／位置轻重／合化成败、多轮追问与人工评分、网页「API 接口设置」与 OpenAI 兼容模型链路；细粒度与判断层已进八段推理。解释层默认 `auto`：无凭据用 `mock`，有凭据可走真实模型。**真实模型已用 DeepSeek 完成联调并逐段对照验收**，`mock` 仍不是命理结论。
- 本轮已接入复核层（判断层第二期，第十一轮增第五块）：六亲星结构（三套口径并列）、四套取用体系并列与交叉冲突、药是否得力、**救应得力程度分级**（得力／半得力／救应被伤／原局无此救应）、岁运引动复核优先级；已进 `derived.reading.review`、AI 输入包第 3／7 节与尾部保留区。详见 [判断层第二期_复核层说明.md](判断层第二期_复核层说明.md)。
- 本轮新增自动最终裁定：`derived.reading.adjudication` 按当前规则集自动给出格局、救应、合化、病药和体系优先序的最终标签，保留原始候选、冲突、置信度、理由和书证；程序裁定不改四柱，不冒充跨流派共识。
- 本轮已接入断语层（Y先生 2026-11-26 授权，v0.3.0）：按古籍口径的**九主题**（婚姻、事业、财运、健康、子女、父母、性情、格局、岁运）推论与年／月／日应期候补，**男命财为妻／女命官杀为夫两套规则集**、多流派口径并列，每条挂可回查引文并标 `fact=false` / `falsifiable=false` / `decision_basis=false`；**默认关闭**，`payload.verdict.enabled=true` 或网页高级规则区开关开启。详见 [断语层说明.md](断语层说明.md)。
- 本轮已把**断语开关＋断语面板＋复核层面板接进网页**（`renderVerdict`／`renderReview`，含流日窗口表、救应得力块和自动最终裁定，版本号 `20261127a`）。
- 本轮已把**出生地城市库扩到全国全量**：省／地级／县级 3255 个行政区驻地坐标，网页下拉支持简称与同名消歧（见「城市坐标」节）。
- 当前边界：流月／小运／流日的各家异说仍保留所采用口径；自动最终裁定是当前规则集的确定性结果，不是所有流派的统一真理；应期到年／月／日仍是规则窗口，流日只登记冲刑引动不作日级事件直断；命例对照样本库已建，人工评分样本仍需持续积累。
- 本轮判断层补全的规则、字段与验收记录：见 [判断层补全说明.md](判断层补全说明.md)；规则表见 [格局成败救应规则表.md](格局成败救应规则表.md)。

排盘结果用于传统文化研习和自我反思，不构成现实决策依据。

## 快速启动

### 使用已建好的环境

当前机器的虚拟环境位于同步目录之外：

```text
D:\Caches\ziping-paipan\venv
```

在 Git Bash 中执行：

```bash
cd "/d/Google同步云盘/钰的云端硬盘/子平术(四柱推命)/07_排盘程序"
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" web/server.py
```

浏览器打开：

```text
http://127.0.0.1:8765/
```

服务只监听 `127.0.0.1`，出生信息只在浏览器与本机之间传输。按 `Ctrl+C` 停止。可用 `--port 9000` 改端口，或用 `--no-browser` 禁止自动打开浏览器。

### 双击启动（推荐）

项目根目录（`子平术(四柱推命)`）放了一键启动器，不打开终端也能起服务：

- `排盘台.html`：外层入口页，双击后自动检测本机服务并跳转到 `http://127.0.0.1:8765/`；服务没启动时会提示先运行 `启动排盘台.cmd`，不会白屏。
- `启动排盘台.cmd`：后台起服务并自动打开 `http://127.0.0.1:8765/`；已在运行则只打开页面，不会重复启动。
- `停止排盘台.cmd`：停掉后台服务，释放端口。
- 底层脚本 `paipan-launcher.ps1`，可传 `-Port 9000` 换端口、`-NoBrowser` 不自动开浏览器。

服务在后台独立运行，关掉启动时的窗口不会停；输出写到 `07_排盘程序\logs\server-日期.out.log` 与 `.err.log`。启动失败时窗口会保留并打印错误，按任意键关闭。

### 重建环境

```bash
python -m venv "D:/Caches/ziping-paipan/venv"
"D:/Caches/ziping-paipan/venv/Scripts/python.exe" -m pip install -r requirements.txt
```

依赖版本固定在 `requirements.txt`：`tyme4py 1.5.1`、`lunar-python 1.4.9`、`astral 3.2`、`zhconv 1.4.3`。其中 `zhconv` 由 `08_检索库` 的繁简归一使用，已列入同一依赖清单，重建环境后检索层不会缺包。

## 规则集

- `ziping_reference`：立春换年、节气换月、00:00 换日、民用时间、`days_div_3_year`。
- `alternative_comparison`：农历新年换年、农历月换月、23:00 换日、真太阳时、`lunar_sect1`，用于并排比较，不覆盖主结果。

网页“高级规则”可覆盖年界、月界、日界、时辰来源、大运顺逆和起运换算。最终规则会回显在结果与 JSON 中。

### 两条时间线

- 当地计算时间：决定日柱、时柱和农历日期。
- UTC+8 北京时间：与节气绝对时刻比较，决定节气月、起运间隔等。

历史夏令时不能直接拿拨快后的钟表读数与节气比较。真太阳时的标准经线由出生时刻实际 UTC 偏移 × 15 推导，不写死为东经 120 度。

## Python 调用

```python
from engine import cast

payload = {
    "birth": {
        "local_datetime": "1990-02-04T23:30:00",
        "calendar": "gregorian",
        "timezone": "Asia/Shanghai",
        "location": {"name": "上海", "latitude": 31.2304, "longitude": 121.4737},
        "gender": "male",
    },
    "rules": "ziping_reference",
}

result = cast(payload)
print(result["pillars"])
# {'年': '庚午', '月': '戊寅', '日': '庚子', '时': '丙子'}
```

规则也可写成：

```json
{
  "rule_set_id": "ziping_reference",
  "overrides": {
    "day_boundary": "zi_start",
    "hour_policy": "true_solar_time",
    "start_age_rule": "lunar_sect2"
  }
}
```

输入输出契约见 `schema/`。输出的 `pillars` 固定使用中文键：`年`、`月`、`日`、`时`。

## 古籍检索（查原文）

网页工具栏的“查原文”连接 `../08_检索库`。服务启动时若该目录缺失，排盘仍可用，检索接口返回 503 并说明原因。**改动检索层代码后要重启 `web/server.py`**：索引在进程内构建，旧进程不会自动加载新模块。

- “按本盘生成依据”：把当前排盘结果交给 `context.build_context()`，按流派列出约 15 组检索式命中的原文，带书名、卷次、章节与行号。
- 检索框：直接查条文，下拉可限定 7 个流派之一。
- 勾选“显示同源逐字异文”：对同一 `dedup_key` 的候选版本按章节和字符相似度对齐，显示增删改字和对应行号。
- “显示简体转写”：只切换显示，引用行号仍对应原书原文。
- “复制上下文”：复制服务端生成的 Markdown，可直接交给解释层。

接口：

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/facets` | 流派（含片段数）、版本族、段落分布 |
| `POST /api/search` | `{q, top, schools, families, books, segments, include_charts, include_variant_diff}` |
| `GET /api/variants` | `chunk_id`；返回同源版本字符级异文对齐结果 |
| `POST /api/context` | 排盘 payload，可加 `per_query`、`max_passages`，返回分组命中与 `markdown` |
| `POST /api/ai-input` | 排盘 payload 或 `{payload,...}`；组装八段提示词、派生候选与书证，返回 `prompt`、`coverage` |

`/api/search` 同时支持 GET，参数同名（`charts=1` 表示含命例）。空查询返回 400，检索库不可用返回 503。

## 派生层：候选格局、调候、病药与从化

`/api/cast` 的 `derived.reading` 是**候选层**，不是断语：只从原文抽出“这个月令、这个日主，书中提到了哪些格、哪些调候用干、哪些病药关系、哪些从化候补”，供解释层参考。设计说明第 7 节要求“按流派说明依据”，这一层补的是格局、调候、病药、从化四类可结构化的原文依据。

数据来自 `../08_检索库` 的片段，由三个脚本生成，可重跑：

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" tools/build_derived_data.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" tools/build_bingyao_data.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" tools/build_conghua_data.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" tools/build_pattern_rules.py
```

产物：

| 文件 | 内容 |
| --- | --- |
| `data/格局.json` | 8 正格（正官/七杀/正财/偏财/正印/偏印/食神/伤官）挂《子平真诠评注》对应章节；另收阳刃、建禄月劫、杂气、论用神、用神变化、外格 6 章作特殊依据 |
| `data/调候.json` | 120 个「月支\|日主」键，取自《穷通宝鉴》：`exact` 101（按月单列）、`combined` 15（合论·数月同条）、`inline` 2（原文夹注）、`missing` 2（本版无单列） |
| `data/病药.json` | 病类（比劫/印/财/官杀/食伤）→ 药类映射；引《命理探源》《神峰通考》《子平真诠评注》《渊海子平》《滴天髓阐微》《三命通会》，每条带行号与禁例 |
| `data/从化.json` | 从财/从官杀/从儿/从势 4 类从格，曲直/炎上/稼穑/从革/润下 5 类专旺，甲己/乙庚/丙辛/丁壬/戊癸 5 组化气；引《滴天髓阐微》《子平真诠评注》《命理探源》《神峰通考》《三命通会》，附真假化与破格禁例 |
| `data/格局成败.json` | 《子平真诠评注》第 9 章“论用神成败救应”的条件化：8 组格（正官、七杀、财、印、食神、伤官、阳刃、建禄月劫）分列成、败、救应规则；候选格子项输出 `judgement` |

判定口径：

- 格局候选按月令藏干的十神加权：本气 3、中气 2、余气 1，透干 +2；四库月未透的本气压到 0.2，优先看透出的杂气。同格去重后按权重取前 3。
- 比肩本气且月支为日干禄位才叫建禄；劫财本气且阳干居刃位才叫阳刃，其余为月劫。四库月的本气比劫不直接作建禄/月劫，留给透干定夺。
- 调候表先按原书行结构解析章节（行号即真实行号），再做**句式抽取**（“先/次/为尊/忌”等）定位用干，并经人工逐条复核（脚本内 `REVIEWED` 覆盖层，本次 78 键）以原文判语校正次序与多抽字。`combined` 为本书合论体例（如己土三夏/三秋/三冬、丁火八九月、戊土正二月/十一二月），数月共用一条原文，`months_covered` 标明所辖月支；`missing` 键不跨书补，页面显示“本版无单列”并附同季总论旁证，不冒充本条单列。
- 两套取用体系（月令用神 / 寒暖燥湿）不合并、不合成“唯一用神”；候选格的成、败、救应按 `data/格局成败.json` 命中，位置轻重与会合变化仍须解释层复核，断语以引文为准。
- 病药先做**旺衰粗判**：按十神权重（月令藏干加倍）计扶助占比，辅以得令、得地、得势，给出偏强/偏弱/接近中和；再按十神占比最高者定病类，按 `data/病药.json` 列药类。药只列原局透干与藏干，原局无药标“须岁运”。出现从格、专旺候补时，病药不立。
- 病药是**推导层**：病类→药类映射由本层按占比推导，所引原文只说明病药取用法与个别对应（如“杀重喜印”“财多身弱喜比劫”），不是每条都原文直断。
- 从化是**候补层**：从格看日主无根、印不透根、财官食伤一边倒；从儿单列顺局，不按身弱；专旺看支全（或近全）与官杀不显；化气看日干五合、月令得时、无争合妒合与闲神伤化。只标“成格/假化/疑化”，不改写四柱，也不据此合成用神。

### 格局成败救应

`data/格局成败.json` 把《子平真诠评注》第 9 章的成、败、带忌、救应四层条件化，覆盖正官、七杀、财、印、食神、伤官、阳刃、建禄月劫 8 组（建禄/月劫合组，正财/偏财合组，正印/偏印合组）。每个候选格输出 `judgement`：

- `status`：成格 / 成中有败 / 成中有败（见救应） / 败中有成 / 破格 / 待核 / 救应条件见，成格条件未全。
- `cheng_hits` / `bai_hits` / `jiu_hits`：命中的规则条目，带 `id`、条件、盘面核对与原文引文。
- 只按显性十神、透藏、旺衰粗判与四柱刑冲合会；未计位置轻重、会合变化、岁运。`status` 是规则命中，不是吉凶断语。
- 人工可读表见 `格局成败救应规则表.md`；重建用 `tools/build_pattern_rules.py`。

网页在格局候选卡片上显示成败救应徽标，可展开查看命中的成、败、救应条目。

网页在排盘结果“概述”下方显示“候选格局、调候、病药与从化”卡片：每条格局带依据与可展开的引文，调候用干按主用/又及/忌分组，缺条显示说明；下方“病药提示”显示旺衰素材、病类、药类与原局有无，附病药引文与禁例；触发从化时再显示“从格、专旺与化气”分组。

校验（120 个「日干×月支」组合全网格 + 6 个古典从化例，含引用回查）：

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/derived_check.py --report
```

报告写到 `verify/reports/派生层校验报告.md`。当前结果：120 组合无空候选、引用无越界且引文均落在所引行；调候 exact 101 / combined 15 / inline 2 / missing 2；旺衰粗判偏强 30 / 偏弱 62 / 接近中和 28；病药成立 88 例、不立 32 例（其中 14 例因从化候补先行抑制）；从化触发 14 例（从儿 2、炎上 2、假化 10）、未触发 106 例；古典从化例 6/6 命中；从化四项口径验收 5/5 PASS；240 条格局候选均带成败救应 judgement（成格 62、成中有败 34、成中有败见救应 104、败中有成 28、待核 3、救应条件见 9）。

从化四项口径已于 2026-11-25 按 **A 档**验收：接受现状，不改引擎行为与阈值，只补固定探针和回归断言。四项分别是：从儿不按身弱（有根仍可候补）；从煞带比劫／藏印仍作候补但保留 blockers；专旺支未全只作“疑似（支未全）”；官杀超过 8% 不作专旺候补。明细见 `verify/reports/从化口径验收.md`。

已知限制：用干以人工复核（`REVIEWED`）为准、其余由句式抽取定位，`primary/secondary` 只是候选，断语以引文为准；仅丑|乙、丑|丁 2 键在本版《穷通宝鉴》中确无单列（各附同季总论旁证）。病药与从化都是十神占比粗判，未计刑冲合会、调候、岁运；格局成败救应只做规则命中，未计位置轻重与会合变化。从格、专旺、化气只列候补，不能把卡片当定论。

## 大运与流年

大运由 `engine/paipan.py::_luck` 生成：顺逆、起运换算、十步干支、起止虚岁、起止日期与交运时刻都在输出里，网页以大运表展示。每一步另列：

- `ten_star`：大运天干对日主的十神。
- `hidden_stems`：大运地支藏干，含本气/中气/余气与各自十神。
- `nayin`：大运干支纳音。
- `terrain`：日主在大运地支的十二长生（地势）。
- `relations`：大运与原局四柱的合、冲、刑、害、破、三合、三会；只登记形法关系，不判成化。
- `shensha`：日干起例（天乙、文昌、金舆）、年支/日支三合起例（驿马、桃花、华盖、将星、劫煞、亡神）与日旬空亡；只列命中项，不单独断吉凶。

神煞固定表在 `engine/shensha.py`，只收常用、可复核项；阴刃、天德、月德等各家取法不一或须兼看月令，本层不列。

流年由 `engine/liunian.py` 接在大运之后：

- 按所选年界切年：默认立春，规则集为农历新年时改用正月初一。
- 每年输出流年干支、十神、藏干、纳音、虚岁、起止日期与精确切换时刻（表格悬停可见，JSON 完整返回）。
- 标出该年重叠的大运步；交运年列出涉及的运步，精确交运时刻仍以大运表为准。
- 登记流年与原局、大运的合冲刑害、三合、三会、三刑、自刑；只作形法关系，不判吉凶、不论成化。
- 默认返回当前公历年起的 10 年；可在网页“高级规则”填写流年起始年／结束年，或直接传 `{"liunian":{"start_year":2026,"end_year":2035}}`。一次最多 50 年，流年不得早于出生年。

校验：

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/liunian_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/luck_check.py
```

`liunian_check.py` 报告写到 `verify/reports/流年层校验报告.md`，覆盖立春／农历新年两种年界、无性别盘、默认范围、交运年、原局关系与 schema。`luck_check.py` 校验十步大运的十神、藏干、纳音、地势、关系与神煞字段，并抽验神煞表。

## 细时间粒度：小运、流月与流日

默认全部关闭，不改变既有排盘输出。网页「高级规则」勾选，或传 `payload.fine_time`：

```json
{
  "fine_time": {
    "xiaoyun": true,
    "liuyue": {"year": 2026, "months": 14},
    "liuri": {"start_date": "2026-02-04", "days": 30}
  }
}
```

| 层 | 采用口径 | 上限 |
|---|---|---|
| 小运 | 自时柱起，一岁一步，顺逆与大运一致；仅列起运前虚岁；性别未指定或大运未计算时不生成 | 12 步 |
| 流月 | 以「节」为月界（立春→惊蛰→清明…），月支自寅起，月干由所属流年年干五虎遁推出；跨年界即换年干 | 24 月 |
| 流日 | 日柱取当地公历日的农历日干支；日界按规则集 `midnight`（00:00）或 `zi_start`（23:00） | 90 天 |

三层都只列干支、十神、纳音、起止时刻与形法关系，**不判吉凶、不论成化、不改写四柱**。小运起法、流月换年、流日日界各家有异，各表 `convention` / `note` 已写明所用口径与差异。校验见 `verify/extension_check.py`。

## 判断层补细：岁运引动、位置轻重、合化成败

`derived.reading.judgement` 是**规则命中／候补层**，不是吉凶断语，也不改写格局 `status`、不合成唯一用神。

| 块 | 输入 | 输出 |
|---|---|---|
| 岁运引动 | 大运／流年与原局的合冲刑害，主候选格的用神天干与月支 | 触及月令或格局用神的关系，标层级、关系、涉及柱、判别说明与第 9 章引文；最多 40 条 |
| 位置轻重 | 四柱透干位置、财印／伤官见官是否相邻 | 粗权重（月 3.0、日 2.0、时 1.5、年 1.0）与位置观察，供解释层复核救应得力程度 |
| 合化成败 | 原局天干五合、月令五行、化神透藏与旺衰（旺／相／休囚）、争合妒合、闲神伤化、日干参与、合在月时、日主根苗劫印 | 真化候补／假化候补／合而不化，附六条件明细、成立条件清单与从化层引文（非定论、不改日主） |

引文沿用 `data/格局成败.json` 与 `data/从化.json` 的 `chunk_id` 与行号，可回查。网页在候选格局卡片下新增可展开的三块。

## 复核层（判断层第二期）：补「候选 → 结论」之间的中间量

`derived.reading.review` 由 `engine/review.py` 产出，**只给结构与并列冲突，不给断语**：

| 块 | 输入 | 输出 |
|---|---|---|
| `kin` 六亲星结构 | `data/六亲.json` 三套口径、性别、四柱透藏、十神权重、原局关系 | 各角色的十神／天干／透藏柱位／占比／形法关系／日支宫位提示；口径冲突 |
| `preference` 喜忌并列 | 格局、旺衰、调候、病药四套取用 | 四套取用与忌干并列、交叉冲突清单、同名异实说明；**不合成唯一用神** |
| `medicine` 药是否得力 | `bingyao.medicines`、原局关系、大运与流年 | 药干、rank 与取用条件、原局透／仅藏／须岁运、被合、被冲刑害破、岁运出现处（只登记） |
| `activation_review` 引动复核优先级 | `judgement.activation`、日支、六亲星天干 | 是否触及月令／日支／六亲星，按 P1–P5 排复核先后；**不是应期** |

- 六亲配属三套口径并列（《月谈赋》系、明清通行、《渊海子平》古法象类），不择一为定论；书证 `chunk_id` 与行号按 `08_检索库` 索引实查，见 `data/六亲.json`。
- 性别取 `luck.gender` → `input.birth.gender`；未指定时六亲块 `available=False` 并写明「不猜」，与大运顺逆口径一致。
- 宫位框架标注为解释层通用概念，`evidence: null`，不伪造古籍直证。
- `boundary` 五项硬标记：不合成唯一用神、不推断六亲吉凶、不判应期、不判吉凶、不改格局 `status`。四柱与格局状态实测未变。
- AI 输入包：第 3 段加指向、第 7 节加详细块、尾部保留区加精简块（长提示词按 9000 字截断后仍完整）；`coverage` 新增 `review_kin_roles` / `review_conflicts` / `review_medicine` / `review_activations`。
- 校验：`python verify/review_check.py --report`（14 项，含救应得力分级与合化成立条件分级），报告见 `verify/reports/复核层校验报告.md` 与 `盘面复核样例.md`。

## 自动最终裁定

`derived.reading.adjudication` 在 `judgement` 与 `review` 之后运行，采用确定性规则把候选收束为当前规则集下的程序最终结果：

| 项 | 自动裁定 |
|---|---|
| 格局 | 结合原始成／败／救应状态与救应力度，输出成格、成中有败、破格或待核的最终标签 |
| 救应 | 按得令、透藏、受克、被合去与混合命中，输出得力、半得力、无力、原局无救应或有得有伤 |
| 合化 | 按月令、化神、日干参与、月时位置、争合妒合、闲神伤化和日主根苗劫印逐组合裁定真化、假化或合而不化 |
| 体系优先 | 按规则集优先序选择主导取用体系，同时保留其他体系和冲突清单 |
| 病药／岁运 | 给出药得力、受扰、半得力、须岁运等结构标签；岁运关系自动归类为扰动格局、解冲候补、引动相关星位或背景关系 |

程序最终裁定只表示「当前规则集＋当前已收录规则」下的确定性结果，不改四柱，不修改原始 `judgement.status`，不声称消除跨流派分歧，也不构成现实决策依据。校验：`python verify/adjudication_check.py`。

## 断语层（授权后新增，默认关闭）

Y先生 2026-11-26 授权解除「程序不判断现实人生」对**解释层推论**的限制。实现为独立一层，不是把计算层改成判词机：

| 项 | 内容 |
|---|---|
| 开关 | `payload.verdict = {"enabled": true}` 或 `payload.verdict = true`；默认关闭，关闭时既有输出与提示词零变化 |
| 输出 | `derived.reading.verdict`：九主题独立结论（`topics`）、婚姻／趋势结论、年／月／日应期候补、命中／不命中条文、口径差异、caveats |
| 口径 | 主口径 `mingqing_tongxing`；规则按性别过滤——男命财为妻／女命官杀为夫；滴天髓阐微等口径并列不合并；未指定性别返回「不可用、不套用、不猜」 |
| 依据 | `data/断语规则.json` **34 条规则、68 条书证**，全部带 `chunk_id` 与行号并做索引回查；不命中条文也登记，防套公式；含价值评判字眼（主贱、欺夫等）不采信 |
| 标记 | `fact=false`、`falsifiable=false`、`decision_basis=false`；健康非医学诊断、性情非心理评估；不改四柱、不改格局 `status`、不合成唯一用神 |
| 输入包 | 仅开启时在尾部保留区加「断语层」块（各主题摘要＋流月／流日窗口）；命中引文优先入书证索引并以结构化 `evidence_index` 暴露供回查同步；开启时提示词预算 9000→11000 防截断；八段结构不变 |
| 网页 | 高级规则区「启用古籍规则断语」开关；`renderVerdict`（结论／主题／年月日应期／条文＋书证，含流日窗口表）与 `renderReview` 面板；表格走 `.table-scroll` |
| 应期粒度 | 年候补恒列；流月须开 `fine_time.liuyue`、流日须开 `fine_time.liuri`；流日用 `relations.detect` 自推冲刑、限流≤10，「必生灾祸」古法直断不采信，不作日级事件预测 |
| 验收 | `python verify/verdict_check.py --report`（**15 项**）、`verify/cdp_narrow.py --report`（390px 量测）、`verify/model_compare.py --verdict`（断语开启态真实模型对照，产生费用）；报告 `断语层校验报告.md`、`盘面断语复核.md`、`网页窄屏量测报告.md`、`真实模型对照报告.md` |

**性质声明**：断语是「按所采口径，古书会读作……」的推论，不是事实、不是预测、不可证伪、不构成现实决策依据。含价值评判的古法象类条文命中但不采信。完整授权范围与边界见 [断语层说明.md](断语层说明.md)。

## AI 输入包（解释层入口）

`POST /api/ai-input` 把三样东西组装成一个可复核的 AI 输入包：排盘引擎的结构化结果、`derived.reading` 的候选与依据、`08_检索库` 按盘面生成的原文段落。它**不生成命理结论**，也不调用模型。

- 输入：直接给排盘 payload，或 `{payload, per_query, max_passages, max_luck_steps}`；`per_query` 1–8，`max_passages` 1–30，`max_luck_steps` 1–12。
- 输出：`sections` / `outline`（严格八段，标题取自 `templates/AI分析输出模板.md`）、`prompt`（含原文附录与使用约束）、`coverage`（段数、书证数、检索组数、空检索式、流年数）、`retrieval`、`source_manifest`。
- 流年摘要：`coverage.liunian_years` 与第 2 段逐年行，取自排盘结果的 `liunian`；AI 只复述，不自行改算。
- 大运摘要：第 2 段逐步列十神、藏干、纳音、地势、与原局关系、常用神煞，与网页大运表同源（`_luck()` 全字段透传，不再只留干支与年龄）；第 1 段写明性别，供核对顺逆。
- 提示词约束：只复述四柱；候选不当定论；“用神”不跨书合并；同族不作独立旁证；引用必须带书名、章节、行号；无据处不得补写古文。
- 网页在候选卡片下新增“AI 解读输入包”：点“生成输入包”后显示八段、书证数与检索组数，可展开提示词、复制提示词或下载 JSON。
- 不依赖模型：解释层若不可用，排盘与派生层仍可单独工作。

校验：

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/ai_check.py --report
```

报告写到 `verify/reports/AI输入包校验报告.md`，样例提示词写到 `verify/reports/AI输入包样例.md`。当前 3 个样例（普通盘、从势盘、专旺疑似盘）均为 0 异常；校验样例各含 12 条书证、15–18 组检索、10 个流年，网页默认 `max_passages=18`。无检索库时明确标注“检索库未连接”。已知限制：提示词约 1.1–1.6 万字（随 `max_passages` 变化），原文附录受上限控制；检索命中仍可能偏宽，解释层必须按引用回查后再下判断。

### 细粒度与判断层进入八段推理

`_prompt()` 第 2 段追加小运／流月／流日摘要，第 3 段追加岁运引动／位置轻重／合化成败素材，第 8 段与使用约束同步加纪律条款；`coverage` 新增 6 个计数（`xiaoyun_steps` / `liuyue_months` / `liuri_days` / `activation_hits` / `position_hits` / `hehua_hits`），`templates/AI分析输出模板.md` 与 `schema/AI输入包.schema.json` 同步。

**可引用书证索引**：附录每条原文标 `[chunk_id=… L…-L…]`，提示词末尾另列检索段落与派生引文的完整 ID 表。模型必须原样复制 ID，不得拿章节号自造——否则引用回查标 `supported=false`。长输入按 9000 字预算截断：头部按 `## 3.` 边界动态取 3000–4500 字，保证第 1–2 段（四柱、大运逐步结构、流年表）整段保留；其余留给尾部，「使用约束 + 书证索引」不会被切掉。`verify/ai_check.py` 对这两头都有断言。

### 真实模型链路（已用 DeepSeek 联调）

- 推理型模型（`deepseek-flash`）会把输出预算全花在 `reasoning_content` 上：`max_tokens=4096` 时正文为空。现首选 `thinking: {"type":"disabled"}`；不认识该参数的接口自动降级（去参数 + 16384 预算 → 4096）。
- 提示词不再塞完整 JSON Schema（3 KB），改用精简输出契约；服务端仍用 `schema/解释输出.schema.json` 做硬校验，并用括号配对提取 JSON，容忍代码围栏与前后说明文字。
- 模型请求超时自动放宽到至少 90 秒；面板默认 120 秒。「测试连接」现在验证**正文非空**，不只是接口可达。
- 对照报告：`verify/model_compare.py --report [--fine-time] [--verdict]`，逐段比对 mock 稿与真实模型稿，检查中文、八段、引用回查与「唯一用神」纪律；`--verdict` 另验断语开启态（提示词含断语块／各主题／流月流日窗口／日辰书证／非事实约束，模型稿不得写成必然事实）。**会产生模型费用，默认不纳入 `verify_all.py`**。

## 解释层 MVP

`POST /api/interpret` 在服务端先复用 `/api/ai-input` 的组装流程，再把输入包转成八段结构化解读稿。输出契约是 `schema/解释输出.schema.json`；解释器在 `engine/interpret.py`。

- 默认 `provider=mock`：不调用外部模型，生成确定性的八段结构稿；每段有 `number`、`title`、`summary`、`confidence`、`evidence`、`disputes`、`caveats`。
- 顶层 `citations` 汇总每段书证；每条含 `section`、`citation`、`chunk_id`、起止行、`quote`、`supported`。
- `coverage` 记录八段数、书证数、未回查数、提示词字数、检索可用性与流年数；`source_manifest` 保留原输入包来源。
- 引用回查：mock 只从输入包的检索段落或派生引文取书证；未回查的引用会被标 `supported=false` 并计入 `coverage.unsupported`。
- 真实模型：设置 `ZIPING_INTERPRET_PROVIDER=openai`（或请求里传 `provider=openai`）、`ZIPING_MODEL_BASE_URL`、`ZIPING_MODEL_API_KEY`、`ZIPING_MODEL_NAME`；接口按 OpenAI 兼容 `/chat/completions` 调用。模型返回的引用同样回查，不直接当证据。
- 网页在 AI 输入包下增加“生成解读”按钮和解释器下拉：`mock` 为本地结构稿，`openai` 需环境变量；八段逐段展示，书证可按书名／章节／行号展开，未回查会标红。
- mock 不是命理结论；它只复述排盘、候选与原文，不能替代解释层复核。

校验：

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/interpret_check.py --report
```

报告写到 `verify/reports/解释层校验报告.md`，覆盖 3 个样例的 schema、八段标题、引用回查、unsupported 与无检索库降级。当前 3 个样例 0 异常；真实模型已用 DeepSeek 完成联调与逐段对照（见 `verify/reports/真实模型对照报告.md`），但 mock 仍只是结构稿，不能当模型稿或命理结论。

## API 接口设置（本机凭据）

网页「API 接口设置」面板可填 Base URL、模型名、API Key、超时，提供「保存设置／测试连接／清除本机凭据」。

- 存储：`~/.workbuddy/ziping/model.local.json`（Windows 为 `C:\Users\<用户>\.workbuddy\ziping\`），在项目／同步盘之外；写入后尽力设为 0600。
- 长提示词（1.1–1.7 万字）会显著拖慢推理型模型：面板默认超时 120 秒，服务端对模型请求保底 90 秒；首选 `thinking: {"type":"disabled"}` 关闭思考以加速，接口不认识该参数时自动降级。
- 网页只显示脱敏值；服务端不回显完整 Key、不写日志；请求只从本机发往你填写的接口。
- 优先级：请求内显式配置 > 本机配置 > 环境变量（`ZIPING_MODEL_BASE_URL` / `ZIPING_MODEL_API_KEY` / `ZIPING_MODEL_NAME`）> `mock`。
- 解释器下拉：`auto`（有凭据走模型，否则本地结构稿）、`mock`（绝不联网）、`openai`（缺凭据返回 503，不静默降级）。
- 「测试连接」发一次最小 `chat/completions` 请求（`max_tokens=8`），只报可达性与延迟，不生成解读；错误详情中的 Key 会被替换，不会外泄。
- 模型稿与 `mock` 稿一样做引用回查：不在输入包证据集合中的引用标 `supported=false` 并计入 `coverage.unsupported`。

## 多轮追问与人工评分

`/api/interpret` 成功后返回 `session_id`。会话存 `~/.workbuddy/ziping/sessions.json`，保存本机历史恢复所需的排盘快照、AI 输入包、八段稿、已知书证、追问轮次与评分，不上传出生信息。

| 接口 | 说明 |
| --- | --- |
| `GET /api/model-config` | 脱敏配置状态与存储路径 |
| `POST /api/model-config` | 保存；`{action:"clear"}` 清除本机凭据（环境变量不受影响） |
| `POST /api/model-config/test` | 连通性测试，返回延迟与模型名 |
| `GET /api/session?id=...` / `GET /api/session?id=...&full=1` / `GET /api/sessions` | 单个会话摘要／完整恢复快照／会话列表 |
| `POST /api/followup` | `{session_id, question, provider}`；引用回查到会话已知书证，未回查标红 |
| `POST /api/rating` | `{session_id, section, score, note}`；1–8 段、1–5 分，同段覆盖 |
| `GET /api/ratings?id=...` | 评分明细与均值 |
| `POST /api/session-clear` | 清理指定会话或全部会话 |
| `POST /api/session-delete` | 删除指定会话 |

评分只用于复核解释层质量，不参与排盘计算、不改写八段内容。上限 100 个会话／20 轮追问／64 条评分。网页「会话历史」面板支持恢复、删除、清空和继续追问；追问框显示实时字数（500 字上限）。

## 命例对照样本库（解释层评分基准）

`data/命例对照样本库.json` 由 `tools/build_case_bank.py` 从 `verify/命例集.json`（720 条）与 `verify/errata.json`（29 条）确定性构建：

| 项 | 数量 |
|---|---|
| 总命例 | 720（滴天髓阐微 507 / 子平真诠评注 213） |
| 入样 | 51：含校勘项 27（覆盖 29 处差异）＋ 干净 24 |
| 原文行号可回查 | 51/51 |
| 干净样本分层 | 子平真诠评注 有／无大运派生行各 8、滴天髓阐微 无大运派生行 8 |

**硬约束**：古籍命例只有四柱与大运，没有出生日期／时刻／地点，**不能排盘、不能生成 AI 输入包**。样本库只作校勘事实、引用回查与解释层质量评分基准，不产出命理结论、不合成唯一用神。命例盘式默认不进 `08_检索库` 正文索引，回查以原 Markdown 真实行号为准。

五维评分 rubric（每维 1／3／5 分锚点）：`pillars` 四柱照录与校改标注、`luck` 大运序列与已知差异分级、`citations` 引用可回查、`boundary` 候选与断语边界、`versions` 版本族纪律。每条样本带 5 条可判定核对点。

- 构建：`python tools/build_case_bank.py`（`--check` 只校验）
- 验收：`python verify/case_bank_check.py --report`（6 项，纳入一键验收）
- 引用纪律探针：`python verify/case_probe.py --check --report`（不调用模型，纳入一键验收）；`--with-model 3` 显式调用真实模型 3 次、产生少量费用，报告写 `verify/reports/命例引用纪律探针报告.md`
- 评分存储：`~/.workbuddy/ziping/case_ratings.json`，按 (样本, 维度) 覆盖；与八段解读评分分开
- 接口：`GET /api/case-bank`、`GET /api/case-bank/sample?id=...`、`POST /api/case-rating`、`GET /api/case-ratings`、`POST /api/case-rating-clear`
- 网页：「命例对照样本库」面板可筛样本、查看四柱／大运／校勘表／原文行号、按维度打分

## 显示适配

- 新增表格（判断层补细、细时间粒度、样本库校勘表、rubric）统一包 `.table-scroll`；`.data-table` 的 680px 最小宽度改为按表类分别设定，`body { overflow-x: clip }` 作兜底，任何表格都不会把整页撑出横向滚动。
- 窄屏（≤640px）：校勘表与 rubric 表用 `data-label` 变成逐项卡片，无需横向滚动；备注输入框、评分按钮、chips 自动换行；`.page-shell` 用明确的 `calc(100% - 28px)`。
- 桌面：备注输入框限宽 260px，与 1–5 分按钮同行，五维评分区不再各占一整行；长路径／长引文统一 `overflow-wrap: anywhere`。
- 实测（Chrome DevTools Protocol，390px 视口）：修复前 `clientWidth=390 / scrollWidth=1133`，溢出元素是未包裹的 `case-table`；修复后 **`scrollWidth=390`、溢出元素 0 个**。断语／复核面板接入后复测仍 390、溢出 0（`verify/cdp_narrow.py --report`）。
- 静态资源版本号 `20261126d`；改前端文件后刷新浏览器即可（服务端静态文件每次请求都重读），不需要重启排盘服务；改引擎（review／judgement／ai_input）须重启服务；`config/城市经度.json` 带 mtime 缓存，改完下次请求自动重载。

## 验证

**推荐一键全量验收**：等价于下面全部单项命令，另加检索库登记表／语料覆盖审计与前端语法检查，结果写入 `verify/reports/全量验收报告.md`；任何一项失败返回退出码 1。

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/verify_all.py
```

网页 HTTP 冒烟默认不跑（需先按「快速启动」启动服务）：加 `--with-web`，必要时配 `--base-url http://127.0.0.1:9000`。该测试含检索、上下文、流年表、AI 输入包与解释层接口，需 `08_检索库` 在位。

`verify/model_compare.py` 需网页服务已启动（默认 `http://127.0.0.1:8767`，可传 `--base-url`），会调用**一次真实模型**、产生少量费用，因此不纳入一键验收；报告写 `verify/reports/真实模型对照报告.md`。

单项命令（手工排查时用）：

```bash
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/validate.py --strict --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/cross_check.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/derived_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/liunian_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/luck_check.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/pattern_check.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/ai_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/review_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/adjudication_check.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/verdict_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/cdp_narrow.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/interpret_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/extension_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/case_bank_check.py --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/case_probe.py --check --report
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/session_check.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" ../08_检索库/tests/test_variants.py
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/model_compare.py --report --fine-time
PYTHONIOENCODING=utf-8 "/d/Caches/ziping-paipan/venv/Scripts/python.exe" verify/model_compare.py --report --verdict
node --check web/app.js
```

报告位于 `verify/reports/`：

- `全量验收报告.md`：`verify/verify_all.py` 的一键验收汇总，含每项退出码、耗时与失败输出。
- `命例校验报告.md`：古籍命例的遁法、十神、藏干、地势和大运校验。29 处差异已逐条定谳，见根目录 [命例校勘记.md](../命例校勘记.md) 与 `verify/errata.json`。`validate.py` 已接入该白名单：29 处降级为「已知校勘项」，报告单列「新增不一致」；`--strict` 下只有新增项或白名单漂移才会失败。
- `双库互校报告.md`：四柱、节气、起运与大运互校，以及真太阳时独立算法对照。
- `边界测试报告.md`：43 项边界测试结果。
- `派生层校验报告.md`：120 组合的格局、调候、病药、从化回归，含从化四项口径验收表。
- `从化口径验收.md`：四项口径的五张固定探针盘、当前实际与 A 档裁决。
- `流年层校验报告.md`：立春／农历新年年界、交运重叠、默认范围与 schema。
- `AI输入包校验报告.md`：八段结构、书证引用与无检索库降级。
- `AI输入包样例.md`：`2024-02-06 北京` 的完整八段提示词样例。
- `复核层校验报告.md`：`verify/review_check.py` 输出，五块结构、性别切换、书证回查、冲突命中、救应得力分级、合化成立条件分级、纪律边界与输入包透传 14 项。
- `盘面复核样例.md`：固定探针盘（壬申 辛亥 丁未 己酉）的六亲结构、喜忌并列、药得力与引动优先级实测表，另列仍未补的四项。
- `断语层校验报告.md`：`verify/verdict_check.py` 输出，默认关闭零回归、男命／女命规则集、多主题、多流派并列、流月应期、流日应期、书证回查、边界标记、价值评判不采信、性别守卫、输入包透传与输入 schema **15 项**。
- `盘面断语复核.md`：该盘男命（财为妻）与女命（官杀为夫）对照的九主题结论、年月日应期候补，含命中与不命中条文、依据链、其他口径差异与风险声明。
- `网页窄屏量测报告.md`：`verify/cdp_narrow.py` 输出，390px 视口断语／复核面板渲染、9 主题、25 条文卡片、滚动表与溢出元素量测。
- `解释层校验报告.md`：解释层 schema、八段标题、引用回查、unsupported 与无检索库降级。
- `扩展功能校验报告.md`：细时间粒度、判断层补细、模型配置脱敏、OpenAI 兼容链路（进程内 mock 服务）、追问与评分；`--with-server` 时另测 7 个新 HTTP 接口。
- `真实模型对照报告.md`：`verify/model_compare.py` 输出，mock 稿与真实模型稿逐段对照、引用回查与细粒度进入八段的复核；`--verdict` 时另含断语开启态复核（断语块／各主题／流月流日窗口／日辰书证／非事实约束探针）与未回查引用明细。**只在显式运行该脚本时生成。**
- `命例对照样本库验收报告.md`：`verify/case_bank_check.py` 输出，结构／校勘覆盖／行号回查／可复现性 6 项。
- `命例引用纪律探针报告.md`：`verify/case_probe.py` 输出；默认只记探针题覆盖，`--with-model N` 时附真实模型回答的纪律检查。
- `tests/边界测试清单.md`：人工复核清单。

## 城市坐标

`config/城市经度.json`（schema 2.0）收录全国省级 34、地级 382、县级 2839 共 **3255 个行政区驻地近似坐标**，用于快速填表和真太阳时计算，不是测绘数据。网页「出生地」下拉可按省／市／县区名检索，不带「市」的简称也能匹配（如「郑州」「义乌」「巩义」）；同名地点在括号内标上级（如「鼓楼区（江苏南京）」「朝阳区（北京）」），多义输入会清空原坐标并要求从下拉选定，避免误用。数据由 `tools/build_cities.py` 从阿里云 DataV.GeoAtlas 行政区划边界生成（`--offline` 读 `config/行政区划_原始.json` 缓存重建）；台湾市县与港澳各区按驻地坐标补充。县以下乡镇或高精度需求请手填经度；启用真太阳时但缺少经度会直接报错，不静默退回民用时间。

## 文件结构

```text
07_排盘程序/
├─ README.md
├─ 设计说明.md
├─ 规则差异与选择.md
├─ 判断层补全说明.md
├─ 判断层第二期_复核层说明.md
├─ 断语层说明.md
├─ 格局成败救应规则表.md
├─ requirements.txt
├─ config/
│  ├─ rules.ziping_reference.json
│  ├─ rules.alternative_comparison.json
│  ├─ 城市经度.json
│  └─ 行政区划_原始.json
├─ data/
│  ├─ 格局.json
│  ├─ 格局成败.json
│  ├─ 调候.json
│  ├─ 病药.json
│  ├─ 从化.json
│  ├─ 命例对照样本库.json
│  ├─ 六亲.json
│  └─ 断语规则.json
├─ schema/
│  ├─ 排盘输入.schema.json
│  ├─ 排盘输出.schema.json
│  ├─ AI输入包.schema.json
│  ├─ 解释输出.schema.json
│  └─ 追问输出.schema.json
├─ engine/
│  ├─ paipan.py
│  ├─ rules.py
│  ├─ relations.py
│  ├─ shensha.py
│  ├─ derived.py
│  ├─ pattern_judge.py
│  ├─ liunian.py
│  ├─ ai_input.py
│  ├─ interpret.py
│  ├─ timeline.py
│  ├─ judgement.py
│  ├─ model_config.py
│  ├─ session_store.py
│  ├─ case_ratings.py
│  ├─ true_solar_time.py
│  ├─ review.py
│  └─ verdict.py
├─ tools/
│  ├─ build_derived_data.py
│  ├─ build_bingyao_data.py
│  ├─ build_conghua_data.py
│  ├─ build_pattern_rules.py
│  ├─ build_cities.py
│  └─ build_case_bank.py
├─ web/
│  ├─ server.py
│  ├─ index.html
│  ├─ style.css
│  └─ app.js
├─ verify/
│  ├─ verify_all.py
│  ├─ extension_check.py
│  ├─ model_compare.py
│  ├─ case_bank_check.py
│  ├─ case_probe.py
│  ├─ validate.py
│  ├─ cross_check.py
│  ├─ web_smoke.py
│  ├─ derived_check.py
│  ├─ liunian_check.py
│  ├─ luck_check.py
│  ├─ pattern_check.py
│  ├─ ai_check.py
│  ├─ review_check.py
│  ├─ verdict_check.py
│  ├─ cdp_narrow.py
│  ├─ interpret_check.py
│  ├─ 命例集.json
│  ├─ errata.json
│  └─ reports/
├─ tests/
│  └─ 边界测试清单.md
└─ templates/
   ├─ 排盘输入示例.json
   └─ AI分析输出模板.md
```
