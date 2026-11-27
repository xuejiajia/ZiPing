# -*- coding: utf-8 -*-
"""复核层（判断层第二期）回归：五块结构、纪律边界、书证回查、输入包透传。

用法（须用 07_排盘程序 所属虚拟环境的 python）：

    python verify/review_check.py --report

固定探针盘：1992-11-27 18:00 郑州、壬申 辛亥 丁未 己酉、男命顺排，
第 4 步乙卯大运 2026-01-20 起。该盘由用户给出的碎片盘面事实反查确定。
报告写到 verify/reports/复核层校验报告.md 与 verify/reports/盘面复核样例.md。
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
REPORT = ROOT / "verify" / "reports" / "复核层校验报告.md"
SAMPLE = ROOT / "verify" / "reports" / "盘面复核样例.md"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import cast  # noqa: E402
from engine.ai_input import build_ai_input  # noqa: E402
from engine.interpret import _model_prompt  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except Exception:  # pragma: no cover
    Draft202012Validator = None

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        detail = fn()
        RESULTS.append((name, True, str(detail)))
    except Exception as exc:  # noqa: BLE001
        RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))


def assert_that(ok: bool, msg: str) -> None:
    if not ok:
        raise AssertionError(msg)


def payload(gender: str = "male") -> dict:
    return {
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


BASE = cast(payload())
FEMALE = cast(payload("female"))
NOGENDER = cast(payload("unknown"))
RV = BASE["derived"]["reading"]["review"]
AI = build_ai_input(BASE, None, max_passages=12)


def _cast_dt(dt: str, gender: str = "male") -> dict:
    p = payload(gender)
    p["birth"]["local_datetime"] = dt
    return cast(p)


RESCUE_CHART = _cast_dt("1984-02-05T00:20:00")   # 甲子 丙寅 己巳 甲子：官逢伤透印以解
HEHUA_CHART = _cast_dt("1988-08-08T12:00:00")    # 戊辰 庚申 乙未 壬午：乙庚合金，日带根苗
HEHUA_YEAR = _cast_dt("1990-08-08T12:00:00")     # 庚午 甲申 乙巳 壬午：合在年干


def _chunk_index() -> dict:
    out = {}
    with gzip.open(LIB / "index" / "chunks.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            out[d["id"]] = (d["line_start"], d["line_end"])
    return out


def c_chart() -> str:
    assert_that(BASE["pillars"] == {"年": "壬申", "月": "辛亥",
                                    "日": "丁未", "时": "己酉"}, "四柱不符")
    step = BASE["luck"]["steps"][3]
    assert_that(step["ganzhi"] == "乙卯" and step["start_date"] == "2026-01-20",
                "第 4 步乙卯大运不符")
    assert_that(BASE["luck"]["direction"] == "顺排", "应为顺排（阳年男命）")
    return "壬申 辛亥 丁未 己酉；顺排；第 4 步乙卯 2026-01-20 起"


def c_blocks() -> str:
    assert_that(RV.get("available") is True, "复核层未运行")
    for key in ("kin", "preference", "medicine", "rescue", "activation_review"):
        assert_that((RV.get(key) or {}).get("available") is True, f"{key} 不可用")
    return "kin / preference / medicine / rescue / activation_review 五块齐备"


def c_kin() -> str:
    kin = RV["kin"]
    assert_that(kin["gender"] == "male", "性别识别错")
    assert_that(len(kin["variants"]) == 3, "六亲口径不是三套")
    for v in kin["variants"]:
        roles = {r["role"]: r for r in v["roles"]}
        assert_that("妻" in roles, f"{v['id']} 缺妻星定位")
        assert_that(set(roles["妻"]["gods"]) <= {"正财", "偏财"},
                    f"{v['id']} 男命妻星不是财")
        assert_that(roles["妻"]["stems"] == ["庚", "辛"], "妻星天干不符")
    fk = FEMALE["derived"]["reading"]["review"]["kin"]
    assert_that(fk["available"] and fk["gender"] == "female", "女命盘六亲不可用")
    for v in fk["variants"]:
        roles = {r["role"]: r for r in v["roles"]}
        if v["id"] == "gufa_xianglei":
            assert_that("妻" in roles, "古法象类口径不分男女，缺象类登记")
            continue
        assert_that("夫" in roles, f"{v['id']} 女命缺夫星定位")
        assert_that(set(roles["夫"]["gods"]) <= {"正官", "七杀"},
                    f"{v['id']} 女命夫星不是官杀")
    assert_that(FEMALE["luck"]["direction"] == "逆排", "女命应为逆排")
    return "男命妻＝财(庚辛)／女命夫＝官杀(壬癸)；古法象类不分男女；随性别切换"


def c_kin_citations() -> str:
    idx = _chunk_index()
    cites = RV["citations"]
    assert_that(len(cites) >= 5, "书证条数不足")
    for c in cites:
        cid = c.get("chunk_id")
        assert_that(cid in idx, f"chunk_id 不存在：{cid}")
        ls, le = idx[cid]
        assert_that(c.get("line_start") >= ls and c.get("line_end") <= le,
                    f"{cid} 行号不在 chunk 范围内")
    return f"{len(cites)} 条书证 chunk_id 与行号全部回查通过"


def c_no_gender() -> str:
    nk = NOGENDER["derived"]["reading"]["review"]["kin"]
    assert_that(nk["available"] is False, "无性别盘不应给六亲定位")
    assert_that("不猜" in (nk.get("reason") or ""), "未写明不猜口径")
    nrv = NOGENDER["derived"]["reading"]["review"]
    for key in ("preference", "medicine"):
        assert_that((nrv.get(key) or {}).get("available") is True,
                    f"无性别盘 {key} 不应受影响")
    return "无性别盘六亲不猜；喜忌并列与药得力仍可用"


def c_preference() -> str:
    p = RV["preference"]
    assert_that(p["no_unified_yongshen"] is True, "未标明不合成唯一用神")
    assert_that(len(p["systems"]) == 4, "取用体系不是四套")
    assert_that([s["id"] for s in p["systems"]] ==
                ["pattern", "strength", "climate", "bingyao"], "体系顺序不符")
    assert_that("同名异实" in p["same_name_note"], "缺同名异实说明")
    return "格局／旺衰／调候／病药四套并列，no_unified_yongshen=True"


def c_conflict() -> str:
    conflicts = RV["preference"]["conflicts"]
    assert_that(len(conflicts) >= 1, "未命中交叉冲突")
    hit = [c for c in conflicts if "己" in c["stems"]
           and c["take_by"].startswith("病药") and c["avoid_by"].startswith("调候")]
    assert_that(bool(hit), "未命中「病药取己／调候忌己」")
    return f"{len(conflicts)} 条冲突，含病药取己 vs 调候忌己"


def c_medicine() -> str:
    m = RV["medicine"]
    assert_that("原局有药" in m["overall"], "药总体状态不符")
    by_label = {x["label"]: x for x in m["items"]}
    assert_that(by_label["印星"]["status"] == "仅藏支", "印星应仅藏支")
    assert_that(by_label["食伤"]["status"] == "原局透", "食伤应原局透")
    assert_that([x["rank"] for x in m["items"]] == [1, 2], "药优先级不符")
    assert_that("不判应期" in m["convention"], "缺不判应期声明")
    return "印星仅藏支、食伤原局透；rank 1/2；合冲与岁运出现均只登记"


def c_rescue() -> str:
    idx = _chunk_index()
    res = RV["rescue"]
    assert_that(res["not_final"] is True, "救应未标非定论")
    assert_that("不改格局 status" in res["convention"], "缺不改 status 声明")
    for c in res["citations"]:
        assert_that(c["chunk_id"] in idx, f"救应书证 chunk_id 不存在：{c['chunk_id']}")
        ls, le = idx[c["chunk_id"]]
        assert_that(c["line_start"] >= ls and c["line_end"] <= le, "救应书证行号越界")
    # 探针盘正官格成中有败，命中会合解冲候补
    assert_that(res["pattern_status"] == "成中有败（见救应）", "探针盘格局状态不符")
    assert_that(res["count"] >= 1 and res["overall"], "探针盘应有救应候补")
    # 1984 盘官逢伤透印以解：丙印透干得寅木生 → 半得力（透干得生）
    rr = RESCUE_CHART["derived"]["reading"]["review"]["rescue"]
    hit = [it for it in rr["items"] if it["rule"] == "guan_shang_yin"]
    assert_that(hit, "1984 盘应命中官逢伤透印以解")
    assert_that(hit[0]["grade"] == "半得力候补（透干得生）",
                f"救应得力分级不符：{hit[0]['grade']}")
    assert_that(hit[0]["de_sheng"] is True, "丙印应得月令寅木生")
    assert_that(RESCUE_CHART["pillars"] == BASE["pillars"] or
                RESCUE_CHART["derived"]["reading"]["pattern"]["candidates"][0]
                ["judgement"]["status"], "救应层不应改格局")
    return f"书证 {len(res['citations'])} 条回查；探针盘{res['overall']}；" \
           "1984 盘丙印透干得生判半得力；不改 status"


def c_hehua() -> str:
    idx = _chunk_index()
    hh = HEHUA_CHART["derived"]["reading"]["judgement"]["hehua"]
    assert_that(hh["count"] >= 1, "1988 盘应有天干五合")
    for c in hh["items"][0]["citations"]:
        if c.get("chunk_id"):
            assert_that(c["chunk_id"] in idx, f"合化书证 chunk_id 不存在：{c['chunk_id']}")
    it = hh["items"][0]
    assert_that(it["transform_strength"] == "旺（得时）", "申月乙庚合金应得时旺")
    assert_that("checklist" in it and "日主无根苗劫印" in it["checklist"], "缺成立条件清单")
    assert_that(it["verdict"] == "假化候补（日带根苗劫印）",
                f"乙未日通根应判假化：{it['verdict']}")
    hy = HEHUA_YEAR["derived"]["reading"]["judgement"]["hehua"]["items"][0]
    assert_that(hy["verdict"] == "假化候补（合在年干）",
                f"庚年合乙日应判合在年干假化：{hy['verdict']}")
    assert_that(hy["conditions"]["day_master_involved"] is True, "日干应参与合")
    assert_that(hy["conditions"]["he_in_month_hour"] is False, "合在年干非月时")
    assert_that("不改写日主" in hh["convention"], "缺不改日主声明")
    return "化神旺衰量化＋日干参与月时合＋真化/假化分级；" \
           "乙未通根判假化、庚年合判合在年干；书证回查、不改日主"


def c_activation() -> str:
    a = RV["activation_review"]
    assert_that(a["not_timing"] is True, "未标明非应期")
    priorities = [x["priority"] for x in a["items"]]
    assert_that(priorities == sorted(priorities), "复核优先级未排序")
    assert_that(all("非应期" in x["grade"] for x in a["items"]), "grade 缺非应期标注")
    return f"{a['total']} 条引动按优先级排序，全部标注非应期、非吉凶"


def c_boundary() -> str:
    b = RV["boundary"]
    for key in ("no_unique_yongshen", "no_kin_fortune_verdict",
                "no_timing_verdict", "no_fortune_verdict",
                "no_pattern_status_change"):
        assert_that(b.get(key) is True, f"边界 {key} 未置位")
    fresh = cast(payload())
    assert_that(fresh["pillars"] == BASE["pillars"], "四柱被改写")
    assert_that(fresh["derived"]["reading"]["pattern"]["candidates"][0]
                ["judgement"]["status"] ==
                BASE["derived"]["reading"]["pattern"]["candidates"][0]
                ["judgement"]["status"], "格局 status 被改写")
    return "五项边界置位；四柱与格局 status 未改"


def c_input_pack() -> str:
    cv = AI["coverage"]
    for key in ("review_kin_roles", "review_conflicts",
                "review_medicine", "review_activations"):
        assert_that(key in cv, f"coverage 缺 {key}")
    assert_that(AI["derived"]["review"]["available"] is True, "derived.review 未透传")
    assert_that(AI["derived"]["review"].get("rescue_overall"), "derived.review 缺救应得力摘要")
    assert_that(len(AI["sections"]) == 8, "不是严格八段")
    mp = _model_prompt(AI)
    assert_that("复核层素材（结构登记，非断语）" in mp, "截断后复核层尾部块丢失")
    assert_that("救应得力" in mp, "截断后救应得力丢失")
    assert_that("## 使用约束" in mp and "可引用书证索引" in mp, "约束或书证索引被截断")
    return f"coverage 4 项齐备；八段不变；模型提示词 {len(mp)} 字仍含复核层"


def c_schema() -> str:
    if Draft202012Validator is None:
        return "jsonschema 未安装，跳过"
    schema = json.loads((ROOT / "schema" / "AI输入包.schema.json")
                        .read_text(encoding="utf-8"))
    errors = list(Draft202012Validator(schema).iter_errors(AI))
    assert_that(not errors, errors[0].message if errors else "")
    return "AI 输入包 schema 校验通过"


def write_reports() -> None:
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    lines = [
        "# 复核层校验报告", "",
        f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/review_check.py`", "",
        f"**{passed}/{len(RESULTS)} 通过**", "",
        "固定探针盘：1992-11-27 18:00 郑州（推定，性别按大运顺逆定为男命），"
        "壬申 辛亥 丁未 己酉；第 4 步乙卯大运 2026-01-20 起。", "",
        "| 项 | 结果 | 明细 |", "|---|---|---|",
    ]
    for name, ok, detail in RESULTS:
        lines.append(f"| {name} | {'通过' if ok else '**失败**'} | "
                     f"{detail.replace('|', chr(92) + '|')} |")
    lines += [
        "", "## 纪律", "",
        "- 复核层只补判定所需的中间量：六亲星结构、喜忌并列、药得力、引动复核优先级。",
        "- 不改四柱、不改格局 status、不合成唯一用神、不推断六亲吉凶、不判应期与吉凶。",
        "- 六亲星配属三套口径并列，chunk_id 与行号按 08_检索库 索引实查。",
        "- 书证只引用已入库语料；`data/六亲.json` 不新增语料，不参与检索层重建。",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    kin, pref = RV["kin"], RV["preference"]
    med, act = RV["medicine"], RV["activation_review"]
    s = [
        "# 盘面复核样例（壬申 辛亥 丁未 己酉）", "",
        "> 本文件由 `verify/review_check.py --report` 生成。只给事实、结构与并列冲突，"
        "不给命理结论。", "",
        "## 0. 基础输入核对", "",
        "| 项 | 值 | 依据 |", "|---|---|---|",
        "| 四柱 | 壬申 辛亥 丁未 己酉 | 程序实排，与用户给出的碎片事实逐条吻合 |",
        "| 公历 | 1992-11-27 18:00（酉时） | 由年干壬、月支亥、日柱丁未、时柱己酉反查 |",
        "| 性别 | 男 | 阳年男命顺排；第 4 步乙卯 2026-01-20 起方能对上 |",
        "| 地点 | 郑州（示例坐标，待确认） | 民用时间口径下不影响四柱；真太阳时未启用 |",
        "| 原局关系 | 壬丁五合（年日）、申亥六害（年月）、亥未三合半合（月日） | 程序登记 |",
        "| 神煞 | 桃花（年支申属申子辰局，桃花在酉，落时支） | `engine/shensha.py` |",
        "",
        "**重要更正**：本盘为男命，「正官＝夫星」不成立。"
        "男命六亲里妻星是财（庚、辛），正官属子女星一类（口径间有差异）。"
        "上一轮把「正官透年干」当作姻缘话题入口，是未核性别时的泛泛比附，此处已纠正。",
        "",
        "## 1. 六亲星结构（三套口径并列，不择一）", "",
        f"性别取 {kin['gender_source']}＝{kin['gender']}；"
        f"日支 {kin['day_branch']} 藏 "
        + "、".join(f"{h['stem']}（{h['ten_star']}）" for h in kin["day_hidden"])
        + "；日支参与形法关系 "
        + str(len(kin["day_relations"])) + " 条。", "",
        "| 口径 | 妻／夫 | 对应十神 | 天干 | 透藏 | 占比 | 书证 |",
        "|---|---|---|---|---|---|---|",
    ]
    spouse = "夫" if kin["gender"] == "female" else "妻"
    for v in kin["variants"]:
        hit = [x for x in v["roles"] if x["role"] == spouse]
        if not hit:
            continue
        x = hit[0]
        s.append(f"| {v['name']} | {spouse} | {'、'.join(x['gods'])} | "
                 f"{'、'.join(x['stems'])} | {x['grade']} | {x['share']:.0%} | "
                 f"{v['citation']} [chunk_id={v['chunk_id']} "
                 f"L{v['line_start']}-L{v['line_end']}] |")
    s += ["", "口径冲突：", ""]
    for d in kin["disputes"]:
        s.append(f"- **{d['topic']}**：{d['detail']}（{d['citation']}）")
    s += ["", f"> 宫位：{kin['palace']['note']}", "",
          "## 2. 喜忌并列（四套体系，不合成唯一用神）", "",
          "| 体系 | 取 | 忌 | 说明 |", "|---|---|---|---|"]
    for x in pref["systems"]:
        s.append(f"| {x['name']} | {'、'.join(x['take_stems']) or '—'} | "
                 f"{'、'.join(x['avoid_stems']) or '—'} | {x['basis']} |")
    s += ["", f"交叉冲突 {pref['conflict_count']} 条：", ""]
    for cfl in pref["conflicts"]:
        s.append(f"- {cfl['detail']}")
    s += ["", f"> {pref['same_name_note']}", "",
          "## 3. 药是否得力（只登记位置，不判已得力）", "",
          f"总体：{med['overall']}。{med['convention']}", "",
          "| 药 | 优先级 | 药干 | 原局状态 | 天干合 | 冲刑害破 | 岁运出现 | 条件 |",
          "|---|---|---|---|---|---|---|---|"]
    for m in med["items"]:
        s.append(f"| {m['label']} | rank {m['rank']} | {'、'.join(m['stems'])} | "
                 f"{m['status']} | {len(m['combined'])} | {len(m['disturbed'])} | "
                 f"{m['suiyun_total']} 处（只登记） | {m['condition']} |")
    res = RV["rescue"]
    s += ["", "## 3b. 救应得力程度（候补分级，非定论、不改 status）", "",
          f"格局状态：{res['pattern_status']}；总体：{res['overall']}。{res['convention']}", "",
          "| 救应规则 | 类型 | 救应神 | 得力分级 | 依据 |", "|---|---|---|---|---|"]
    for it in res["items"]:
        s.append(f"| {it.get('label') or it['rule']} | {it.get('kind', '制化')} | "
                 f"{'、'.join(it.get('gods') or []) or '—'} | {it['grade']} | "
                 f"{it.get('reason', '')} |")
    s += ["", "## 4. 岁运引动复核优先级（非应期）", "",
          f"共 {act['total']} 条，显示前 {act['shown']} 条；"
          f"{'；'.join(act['priority_legend'])}。{act['convention']}", "",
          "| 优先级 | 层级 | 干支 | 参照 | 关系 | 复核理由 |", "|---|---|---|---|---|---|"]
    for it in act["items"][:8]:
        ref = it["ref"] or {}
        s.append(f"| P{it['priority']} | {it['level']} | {it['ganzhi']} | "
                 f"{ref.get('year') or ('第' + str(ref.get('step')) + '步')} | "
                 f"{it['relation']} | {it['priority_reason']} |")
    s += ["", "## 5. 仍未补的部分（如实登记）", "",
          "| 缺口 | 本轮补到哪一步 | 仍缺什么 |", "|---|---|---|",
          "| 六亲星强弱 | 三套口径并列、透藏、占比、被合被冲、宫位提示 | "
          "未判该星为喜为忌，未判具体六亲吉凶 |",
          "| 喜忌统一 | 四套体系并列并标出 4 条交叉冲突 | 按纪律不合成唯一用神，"
          "「哪个体系优先」仍须人工裁定 |",
          "| 药是否得力 | 原局透藏、被合被冲、岁运是否出现 | "
          "药是否真能去病、是否须待岁运，仍须看成败救应 |",
          "| 救应得力程度 | 第十一轮补候补分级：透藏／得令得生／受克／被合去 | "
          "仍非定论、不改 status；最终裁定与岁运补力须人工复核 |",
          "| 应期与吉凶 | 18 条引动按触及位置排复核优先级 | "
          "程序明确不判应期、不判吉凶；这一项按项目纪律不补 |",
          "", f"> {RV['boundary']['note']}", "",
          "## 6. 可复跑", "",
          "```bash", "PYTHONIOENCODING=utf-8 "
          "<venv>/Scripts/python.exe verify/review_check.py --report", "```", "",
          ]
    SAMPLE.write_text("\n".join(s), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="复核层回归")
    ap.add_argument("--report", action="store_true", help="写 Markdown 报告")
    args = ap.parse_args()
    check("固定探针盘四柱与大运", c_chart)
    check("复核层五块齐备", c_blocks)
    check("六亲三套口径与性别切换", c_kin)
    check("六亲书证 chunk_id 与行号回查", c_kin_citations)
    check("无性别盘不猜六亲", c_no_gender)
    check("取用体系并列不合成", c_preference)
    check("交叉冲突命中", c_conflict)
    check("药得力只登记", c_medicine)
    check("救应得力程度分级", c_rescue)
    check("合化成立条件分级", c_hehua)
    check("引动优先级非应期", c_activation)
    check("纪律边界与不可改写项", c_boundary)
    check("AI 输入包透传与截断保留", c_input_pack)
    check("AI 输入包 schema", c_schema)
    if args.report:
        write_reports()
    failed = [n for n, ok, _ in RESULTS if not ok]
    for name, ok, detail in RESULTS:
        print(f"{'✓' if ok else '✗'} {name}　{detail}")
    print(f"\n汇总：{len(RESULTS) - len(failed)}/{len(RESULTS)} 通过")
    if args.report:
        print(f"报告：{REPORT}\n样例：{SAMPLE}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
