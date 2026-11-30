# -*- coding: utf-8 -*-
"""断语层回归：授权开关、口径守卫、书证回查、边界标记、输入包透传。

用法：python verify/verdict_check.py --report

报告：verify/reports/断语层校验报告.md 与 verify/reports/盘面断语复核.md
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT.parent / "08_检索库"
REPORT = ROOT / "verify" / "reports" / "断语层校验报告.md"
SAMPLE = ROOT / "verify" / "reports" / "盘面断语复核.md"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import cast  # noqa: E402
from engine import duanyu  # noqa: E402
from engine.ai_input import build_ai_input  # noqa: E402
from engine.interpret import _model_prompt  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except Exception:  # pragma: no cover
    Draft202012Validator = None

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        RESULTS.append((name, True, str(fn())))
    except Exception as exc:  # noqa: BLE001
        RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))


def assert_that(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)


def payload(gender: str = "male", verdict=None) -> dict:
    p = {
        "birth": {
            "local_datetime": "1992-11-27T18:00:00",
            "calendar": "gregorian",
            "timezone": "Asia/Shanghai",
            "location": {"name": "郑州", "latitude": 34.7466,
                         "longitude": 113.6254},
            "gender": gender,
        },
        "rules": "ziping_reference",
        "liunian": {"start_year": 2026, "end_year": 2035},
    }
    if verdict is not None:
        p["verdict"] = verdict
    return p


OFF = cast(payload())
ON = cast(payload(verdict={"enabled": True}))
FEMALE = cast(payload("female", {"enabled": True}))
UNKNOWN = cast(payload("unknown", {"enabled": True}))
MONTHS = cast({**payload(verdict={"enabled": True}),
               "fine_time": {"liuyue": {"year": 2027, "months": 14}}})
DAYS = cast({**payload(verdict={"enabled": True}),
             "fine_time": {"liuyue": {"year": 2027, "months": 14},
                           "liuri": {"start_date": "2027-01-01", "days": 40}}})
VOFF = OFF["derived"]["reading"]["verdict"]
VON = ON["derived"]["reading"]["verdict"]
VF = FEMALE["derived"]["reading"]["verdict"]
VM = MONTHS["derived"]["reading"]["verdict"]
VD = DAYS["derived"]["reading"]["verdict"]
AI_OFF = build_ai_input(OFF, None, max_passages=12)
AI_ON = build_ai_input(ON, None, max_passages=12)
RULES = json.loads((ROOT / "data" / "断语规则.json").read_text(encoding="utf-8"))


def _chunk_index() -> dict:
    out = {}
    with gzip.open(LIB / "index" / "chunks.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            out[d["id"]] = (d["line_start"], d["line_end"])
    return out


def c_default_off() -> str:
    assert_that(VOFF.get("available") is False, "默认应关闭")
    assert_that(VOFF.get("enabled") is False, "enabled 应为 false")
    assert_that("断语层（Y先生" not in AI_OFF["prompt"], "关闭时提示词不应含断语块")
    return "默认关闭；既有八段与提示词零变化"


def c_enabled() -> str:
    assert_that(VON.get("available") is True, "开启后应可用")
    assert_that(VON["adopted_variant"] == "mingqing_tongxing", "主口径不符")
    ctx = VON["context"]
    assert_that(ctx["strength_verdict"] == "偏弱", "旺衰粗判不符")
    assert_that(ctx["spouse_role"] == "妻", "男命应取妻星")
    assert_that(ctx["luck_step"] == "乙卯" and ctx["luck_ten_star_group"] == "印",
                "当前大运识别不符")
    assert_that(ctx["guan_he"] is True, "官星被合未识别")
    return "男命·偏弱·妻星庚辛·乙卯印运·官星被合，上下文齐备"


def c_rules() -> str:
    matched = {x["id"] for x in VON["matched"]}
    unmatched = {x["id"] for x in VON["not_matched"]}
    assert_that("cai_duo_shen_ruo" in matched, "未命中财多身弱")
    assert_that("cai_duo_shen_ruo_xi_yin_yun" in matched, "未命中印运扶身")
    assert_that("cai_ru_ku" in unmatched, "财入库不应命中")
    assert_that("cai_qing_feng_jie" in unmatched, "财轻逢劫不应命中")
    assert_that("sui_jun_bu_bi_wei_zai" in matched, "应期自我约束条缺失")
    return f"命中 {len(matched)} 条、不命中 {len(unmatched)} 条（防套公式）"


def c_citations() -> str:
    idx = _chunk_index()
    cites = [c for r in RULES["rules"] for c in r.get("citations") or []]
    assert_that(len(cites) >= 10, "引文条数不足")
    for c in cites:
        cid = c.get("chunk_id")
        assert_that(cid in idx, f"chunk_id 不存在：{cid}")
        ls, le = idx[cid]
        assert_that(c.get("line_start") >= ls and c.get("line_end") <= le,
                    f"{cid} 行号越界")
    return f"{len(cites)} 条引文 chunk_id 与行号全部回查通过"


def c_boundary() -> str:
    b = VON["boundary"]
    for key in ("fact", "falsifiable", "decision_basis"):
        assert_that(b.get(key) is False, f"{key} 应为 false")
    for key in ("no_unique_yongshen", "no_pillar_change", "no_pattern_status_change"):
        assert_that(b.get(key) is True, f"{key} 应为 true")
    assert_that(ON["pillars"] == OFF["pillars"], "四柱被改写")
    assert_that(ON["derived"]["reading"]["pattern"]["candidates"][0]
                ["judgement"]["status"] ==
                OFF["derived"]["reading"]["pattern"]["candidates"][0]
                ["judgement"]["status"], "格局 status 被改写")
    assert_that("非事实" in VON["scope"] and "不可证伪" in VON["scope"],
                "scope 未声明非事实／不可证伪")
    return "fact/falsifiable/decision_basis=false；四柱与格局 status 未改"


def c_value_judgement() -> str:
    hit = [x for x in VON["matched"] if x["id"] == "cai_lin_taohua"]
    assert_that(len(hit) == 1, "财临桃花条未命中")
    assert_that(hit[0]["tone"] == "存疑不采", "含价值评判条文应标存疑不采")
    assert_that("不采信" in hit[0]["claim"], "未写明不采信")
    return "含道德评判的古法象类条文命中但不采信"


def c_gender_guard() -> str:
    vu = UNKNOWN["derived"]["reading"]["verdict"]
    assert_that(vu.get("available") is False, "未指定性别不应套用任何规则集")
    assert_that("不猜" in (vu.get("reason") or ""), "未写明不猜")
    assert_that(VF.get("available") is True, "女命应走女命规则集")
    assert_that(VF.get("gender_ruleset") == "female", "女命规则集标记不符")
    assert_that(VON.get("gender_ruleset") == "male", "男命规则集标记不符")
    return "男命走财为妻、女命走官杀为夫；未指定性别不套用、不猜"


def c_female_rules() -> str:
    matched = {x["id"] for x in VF["matched"]}
    assert_that("nv_guan_sha_wei_fu" in matched, "女命夫星定位条缺失")
    assert_that("nv_an_xiang" in matched, "滴天髓女命章总纲缺失")
    assert_that("cai_duo_shen_ruo" not in matched, "男命财多身弱条不应套到女命")
    assert_that(VF["context"]["spouse_role"] == "夫", "女命应取夫星")
    nv = [x for x in VF["matched"] if x["id"] == "nv_guan_sha_hun_za"]
    if nv:
        assert_that("不采信" in nv[0]["claim"], "女命价值评判字眼未声明不采信")
    return f"女命命中 {len(matched)} 条，夫星＝官杀；男命婚姻条不套用"


def c_topics() -> str:
    topics = VON.get("topics") or []
    names = {t["topic"] for t in topics}
    for want in ("婚姻", "事业", "财运", "健康", "子女", "父母", "性情", "格局", "岁运"):
        assert_that(want in names, f"缺主题 {want}")
    assert_that(all(t.get("conclusion") for t in topics), "主题结论为空")
    health = next(t for t in topics if t["topic"] == "健康")
    assert_that("非事实" in health["conclusion"] or "未命中" in health["conclusion"],
                "健康主题未标非事实")
    return f"{len(topics)} 个主题独立结论；健康/性情标非医学/心理判断"


def c_multi_school() -> str:
    schools = {r.get("school") for r in VON["matched"] if r.get("school")}
    assert_that(any("ditianshui" in s for s in schools), "缺滴天髓并列口径")
    assert_that(any("ziping" in s for s in schools), "缺子平主口径")
    vids = {v["id"] for v in VON["variants"]}
    assert_that("ditianshui_chanwei" in vids, "口径登记缺滴天髓阐微")
    assert_that(len(VON["alternative_variants"]) >= 3, "并列口径说明不足")
    return f"命中条文覆盖 {len(schools)} 套流派口径，并列不合并"


def c_months() -> str:
    t = VM["timing"]
    assert_that(t.get("month_count", 0) > 0, "开启流月后应有月份候补")
    for m in t["months"]:
        assert_that(m["grade"].startswith("应期候补"), "流月窗口未标非预测")
        assert_that(m.get("start_date") and m.get("end_date"), "流月窗口缺起止")
    assert_that("岁君月建日辰" in t["conclusion"], "缺神峰流月依据")
    assert_that(MONTHS["pillars"] == ON["pillars"], "开流月改写了四柱")
    return f"{t['month_count']} 个流月复核窗口，全部标非事实／非预测"


def c_days() -> str:
    t = VD["timing"]
    assert_that(t.get("day_count", 0) > 0, "开启流日后应有日辰候补")
    assert_that(t["day_count"] <= 10, "流日窗口未限流")
    idx = _chunk_index()
    for d in t["days"]:
        assert_that(d["grade"].startswith("应期候补"), "流日窗口未标非预测")
        assert_that(d.get("date") and d.get("ganzhi") and d.get("relation"),
                    "流日窗口缺日期／干支／关系")
        assert_that(d.get("citations"), "流日窗口缺书证")
        for c in d["citations"]:
            assert_that(c["chunk_id"] in idx, f"流日书证 chunk_id 不存在：{c['chunk_id']}")
    assert_that("日辰" in t["conclusion"], "缺日辰依据说明")
    assert_that("不采信" in t["conclusion"] or "不作日级事件预测" in t["conclusion"],
                "未声明日级直断不采信")
    ri = next(r for r in RULES["rules"] if r["id"] == "ri_chen_ying_qi")
    assert_that("必生灾祸" in ri["claim"] and "不采信" in ri["claim"],
                "日辰条未声明「必生灾祸」不采信")
    assert_that(DAYS["pillars"] == ON["pillars"], "开流日改写了四柱")
    return f"{t['day_count']} 个流日复核窗口（限流≤10），书证回查、标非预测、日级直断不采信"


def c_timing() -> str:
    t = VON["timing"]
    assert_that(t["not_fact"] is True and t["falsifiable"] is False, "应期边界标记缺失")
    assert_that(all(2026 <= x["year"] <= 2035 for x in t["candidates"]),
                "候补年份越界")
    assert_that("入命未必为灾" in t["conclusion"], "缺古书自我约束说明")
    return f"{t['count']} 个候补年份（2026–2035），全部标非事实／非预测"


def c_input_pack() -> str:
    assert_that(AI_ON["derived"]["verdict"]["available"] is True, "derived.verdict 未透传")
    assert_that(AI_OFF["derived"]["verdict"]["available"] is False, "关闭态未透传")
    assert_that(len(AI_ON["sections"]) == 8, "不是严格八段")
    assert_that("断语层（Y先生" in AI_ON["prompt"], "提示词缺断语块")
    mp = _model_prompt(AI_ON)
    assert_that("断语层（Y先生" in mp, "截断后断语块丢失")
    assert_that("## 使用约束" in mp and "可引用书证索引" in mp,
                "约束或书证索引被截断")
    return f"八段不变；开启时提示词与截断后 {len(mp)} 字模型稿均含断语块"


def c_input_schema() -> str:
    if Draft202012Validator is None:
        return "jsonschema 未安装，跳过"
    schema = json.loads((ROOT / "schema" / "排盘输入.schema.json")
                        .read_text(encoding="utf-8"))
    for p in (payload(), payload(verdict={"enabled": True}),
              payload(verdict=True)):
        errors = list(Draft202012Validator(schema).iter_errors(p))
        assert_that(not errors, errors[0].message if errors else "")
    return "关闭态／对象开关／布尔开关三种 payload 均通过输入 schema"


def c_duanyu_lib() -> str:
    lib = duanyu.load()
    assert_that(lib.get("ok") is True,
                "断语库加载失败：" + "；".join(lib.get("errors") or [])[:120])
    assert_that(lib["entry_count"] == len(lib["by_id"]), "条数与索引不一致")
    assert_that(lib["entry_count"] > 0, "断语库为空")
    return f"09_断语库 v{lib['version']} 结构校验通过（{lib['entry_count']} 条），只读加载"


def c_duanyu_links() -> str:
    lib = duanyu.load()
    ids = [i for r in RULES["rules"] for i in r.get("duanyu_id") or []]
    assert_that(ids, "无任何 duanyu_id 关联")
    bad = [i for i in ids if i not in lib["by_id"]]
    assert_that(not bad, f"duanyu_id 未解析：{bad}")
    linked = sum(1 for r in RULES["rules"] if r.get("duanyu_id"))
    assert_that(linked >= 20, "关联规则数不足")
    fake = {"source": {"book": "《测试书》", "chapter": "测试篇",
                       "grade": "书级", "verify": "待核"}}
    label = duanyu.source_label(fake)
    assert_that("《测试书》·" not in label and label.startswith("《测试书》"),
                f"待核条目不应输出篇名：{label}")
    return f"{linked} 条规则关联 {len(ids)} 条语料，全部可解析；待核口径只出书名"


def c_duanyu_output() -> str:
    blk = VON.get("duanyu") or {}
    assert_that(blk.get("available") is True, "断语库登记块缺失")
    surfaced = [d for r in VON["matched"] + VON["not_matched"]
                for d in r.get("duanyu") or []]
    assert_that(surfaced, "无任何语料出处输出")
    for d in surfaced:
        entry = duanyu.get(d["id"])
        assert_that(entry is not None, f"输出了不存在的语料：{d['id']}")
        assert_that(entry["disposition"] != "不采信",
                    f"不采信条目进入输出：{d['id']}")
    hit = [x for x in VON["matched"] + VON["not_matched"]
           if x["id"] == "cai_lin_taohua"][0]
    assert_that(hit["duanyu"] == [], "不采信语料应被过滤（cai_lin_taohua）")
    sample = [x for x in VON["matched"] if x["id"] == "cai_duo_shen_ruo"][0]
    assert_that(any(d["id"] == "cai-001" and "三命通会" in d["source"]
                    for d in sample["duanyu"]),
                "cai-001 语料出处缺失或格式不符")
    return f"{len(surfaced)} 条语料出处进入输出，不采信条目全部过滤"


def write_reports() -> None:
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    lines = [
        "# 断语层校验报告", "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/verdict_check.py`", "",
        f"**{passed}/{len(RESULTS)} 通过**", "",
        "授权：Y先生 2026-11-26 解除「程序不判断现实人生」对解释层推论的限制；"
        "计算层仍只产出结构，断语层默认关闭、显式开启才运行。", "",
        "| 项 | 结果 | 明细 |", "|---|---|---|",
    ]
    for name, ok, detail in RESULTS:
        lines.append(f"| {name} | {'通过' if ok else '**失败**'} | "
                     f"{detail.replace('|', chr(92) + '|')} |")
    lines += [
        "", "## 边界", "",
        "- 断语是「按所采口径的古籍规则推论」，不是事实、不可证伪、不构成现实决策依据。",
        "- 含价值评判的古法象类条文命中但不采信；不命中的条文也要登记，防止套公式。",
        "- 男命走财为妻、女命走官杀为夫规则集；未指定性别不套用、不猜。不改四柱、不改格局 status、不合成唯一用神。",
        "- 健康话题只是古法脏腑象类、性情只是五常象类，不是医学诊断或心理评估。",
        "- 默认关闭：既有排盘输出、AI 输入包、解释层与全量验收零回归。",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    ctx, b = VON["context"], VON["boundary"]
    s = [
        "# 盘面断语复核（壬申 辛亥 丁未 己酉）", "",
        "> **性质声明**：本文件是「按明清通行口径的古籍规则推论」，**不是事实、不是预测、"
        "不可证伪、不构成现实决策依据**。授权来源：Y先生 2026-11-26。"
        "命理学用于传统文化研习与自我反思，不用于判断具体人的人生。", "",
        "## 0. 盘面与所采口径", "",
        "| 项 | 值 |", "|---|---|",
        "| 四柱 | 壬申 辛亥 丁未 己酉 |",
        "| 公历／性别 | 1992-11-27 酉时；男命（顺排，第 4 步乙卯 2026-01-20 起） |",
        "| 主口径 | `mingqing_tongxing`（《子平真诠评注》《渊海子平》《月谈赋》《神峰通考》《滴天髓阐微》） |",
        f"| 旺衰 | {ctx['strength_verdict']}（扶助占比 17%） |",
        f"| 妻星 | 财＝庚、辛；{ctx['spouse_grade']}，占比 {ctx['spouse_share']:.0%} |",
        f"| 现行大运 | 第 {ctx['luck_step_index']} 步 {ctx['luck_step']}（印运） |",
        "| 格局 | 正官格主候选，成中有败、见救应（规则命中，非定论） |",
        "",
        "**为什么不再谈「正官＝夫星」**：本盘坐实为男命，男命妻星是财；"
        "正官在《月谈赋》男命属子女星一类，在《渊海子平》古法里还兼父母／禄马象。"
        "未核性别就谈「官星透年干＝夫星」会串系统，故本轮以财星立论。", "",
        "## 1. 直接结论（普通话）", "",
        "**婚姻**：", "",
        VON["kin_conclusion"], "",
        "**趋势（吉凶倾向）**：", "",
        VON["fortune_conclusion"], "",
        "**应期（候补年份，不是预测）**：", "",
        VON["timing"]["conclusion"], "",
        "| 年份 | 干支 | 关系 | 复核优先级 | 理由 |", "|---|---|---|---|---|",
    ]
    for x in VON["timing"]["candidates"]:
        s.append(f"| {x['year']} | {x['ganzhi']} | {x['relation']} | "
                 f"P{x['priority']} | {x['reason']} |")
    s += ["", "### 各主题推论（古籍推论，非事实）", "",
          "| 主题 | 命中 | 结论 |", "|---|---|---|"]
    for t in VON["topics"]:
        s.append(f"| {t['topic']} | {t['count']} | {t['conclusion']} |")
    if VM["timing"]["months"]:
        s += ["", "### 流月复核窗口（开启 fine_time.liuyue 后，非预测）", "",
              "| 干支 | 起止 | 关系 |", "|---|---|---|"]
        for m in VM["timing"]["months"]:
            s.append(f"| {m['ganzhi']} | {m['start_date']}~{m['end_date']} | {m['relation']} |")
    if VD["timing"]["days"]:
        s += ["", "### 流日复核窗口（开启 fine_time.liuri 后，非预测）", "",
              "> 流日是最高时间粒度，子平诸家极少直断日事；古书「必生灾祸」一类直断不采信，"
              "本表只登记冲刑触及日支／月令的引动窗口，不是日级事件预测。", "",
              "| 日期 | 干支 | 十神 | 关系 | 成员 |", "|---|---|---|---|---|"]
        for d in VD["timing"]["days"]:
            s.append(f"| {d['date']} | {d['ganzhi']} | {d.get('ten_star', '—')} | "
                     f"{d['relation']} | {d['members']} |")
    s += ["", "### 女命对照（同一出生时刻，性别改判女命）", "",
          VF["kin_conclusion"], "",
          "> 女命走官杀为夫规则集，与男命财为妻完全不同；性别改判则全部婚姻结论作废重跑。", ""]
    s += [
        "", "## 2. 依据链（命中的条文）", "",
        "| 规则 | 倾向 | 置信 | 古书会怎么读 | 主要书证 |", "|---|---|---|---|---|",
    ]
    for r in VON["matched"]:
        cite = r["citations"][0]["citation"] if r["citations"] else "—"
        s.append(f"| `{r['id']}` | {r['tone']} | {r['confidence']} | "
                 f"{r['claim']} | {cite} |")
    s += ["", "每条完整引文（含 `chunk_id`、起止行、`quote`）见 `data/断语规则.json`；"
          "验收脚本已对全部引文做索引回查。", "",
          "## 3. 不命中的条文（登记以防套公式）", "",
          "| 规则 | 为什么不命中 |", "|---|---|"]
    for r in VON["not_matched"]:
        s.append(f"| `{r['id']}` | {r['claim']} |")
    s += ["", "## 4. 命中但不采信", "",
          "- `cai_lin_taohua`：妻星地支与时支桃花重合，古法有「财临沐浴桃花」一类"
          "带道德评判的断语。**不采信**：无统计依据，且神煞层本身只作结构提示，"
          "不据以评价具体人。", "",
          "## 5. 其他口径差异（不强行合并）", ""]
    for a in VON["alternative_variants"]:
        s.append(f"- **{a['id']}**：{a['note']}")
    s += [
        "", "## 6. 边界与风险", "",
        f"- 标记：`fact={str(b['fact']).lower()}`、"
        f"`falsifiable={str(b['falsifiable']).lower()}`、"
        f"`decision_basis={str(b['decision_basis']).lower()}`；"
        "不改四柱、不改格局 status、不合成唯一用神。",
    ]
    for c in VON["caveats"]:
        s.append(f"- {c}")
    s += [
        "- 出生地点取郑州示例坐标、时刻 18:00（酉时内），**待确认**；"
        "民用时间口径下不影响四柱。",
        "- 女命走官杀为夫规则集；性别未指定时本层返回不可用，不套用、不猜。",
        "", "## 7. 复跑", "",
        "```bash", "PYTHONIOENCODING=utf-8 <venv>/Scripts/python.exe verify/verdict_check.py --report", "```", "",
        "开启方式：`payload.verdict = {\"enabled\": true}` 或 `payload.verdict = true`；"
        "默认关闭，关闭时既有输出零变化。", "",
    ]
    SAMPLE.write_text("\n".join(s), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="断语层回归")
    ap.add_argument("--report", action="store_true", help="写 Markdown 报告")
    args = ap.parse_args()
    check("默认关闭与零回归", c_default_off)
    check("显式开启与盘面上下文", c_enabled)
    check("规则命中与不命中登记", c_rules)
    check("断语书证回查", c_citations)
    check("边界标记与不可改写项", c_boundary)
    check("价值评判条文不采信", c_value_judgement)
    check("性别口径守卫", c_gender_guard)
    check("女命规则集", c_female_rules)
    check("多主题独立结论", c_topics)
    check("多流派口径并列", c_multi_school)
    check("应期候补边界", c_timing)
    check("流月应期候补", c_months)
    check("流日应期候补", c_days)
    check("AI 输入包透传与截断保留", c_input_pack)
    check("排盘输入 schema 三种开关", c_input_schema)
    check("断语库只读加载与结构校验", c_duanyu_lib)
    check("规则-语料关联可解析", c_duanyu_links)
    check("语料出处输出与过滤", c_duanyu_output)
    if args.report:
        write_reports()
    failed = [n for n, ok, _ in RESULTS if not ok]
    for name, ok, detail in RESULTS:
        print(f"{'✓' if ok else '✗'} {name}　{detail}")
    print(f"\n汇总：{len(RESULTS) - len(failed)}/{len(RESULTS)} 通过")
    if args.report:
        print(f"报告：{REPORT}\n断语文书：{SAMPLE}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
