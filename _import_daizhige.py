import os, time, shutil

SRC = os.environ.get("DAIZHIGE_SRC", r"D:\Caches\temp\ziping_src\dzg\易藏\术数")
ROOT = os.path.dirname(os.path.abspath(__file__))
DATE = time.strftime("%Y-%m-%d")

ITEMS = [
    ("02_源头古法", "月谈赋.txt", "月谈赋", "古代子平命理赋文",
     "直接论四柱格局、用神、财官印食及岁运；作者与成书年代有版本差异。"),
    ("05_星命旁支", "星命溯源.txt", "星命溯源（四库全书本）", "清·四库全书本，星命学著作",
     "属五星星命推命，与四柱子平法相邻但不是四柱核心文本。"),
    ("05_星命旁支", "星命总括.txt", "星命总括（四库全书本）", "清·四库全书本，星命学著作",
     "属五星星命推命，与四柱子平法相邻但不是四柱核心文本。"),
    ("01_核心经典", "子平真诠评注.txt", "子平真诠（沈孝瞻原文·四十八章）", "清·沈孝瞻撰，乾隆四十一年胡焜倬序本",
     "底本文件名为「评注」，但正文不含徐乐吾注文，实为沈孝瞻原文。"
     "已用各章特征首句校验，四十八章正文完整；唯中间各章标题在底本数字化时丢失，"
     "仅存卷首目录与首尾两处标题，阅读时请对照目录定位。"),
    ("02_源头古法", "兰台妙选.txt", "兰台妙选", "旧题鬼谷子撰，李虚中注（纳音取象）", ""),
    ("02_源头古法", "玉照神应真经.txt", "玉照神应真经（徐子平注）", "旧题晋·郭璞撰，徐子平注",
     "与四库本《玉照定真经》同源而异注，此本署徐子平注，可互校。"),
    ("02_源头古法", "珞琭子赋注.txt", "珞琭子赋注（四库本·昙莹注）", "宋·释昙莹注，含四库提要",
     "四库提要考辨王廷光、李仝、释昙莹、徐子平四家注本源流，史料价值高。"),
    ("02_源头古法", "徐氏珞琭子赋注.txt", "徐氏珞琭子赋注（徐子平注·节本）", "宋·徐子平注",
     "仅约三千字，为节本／残本，非全帙。"),
    ("02_源头古法", "五行大义.txt", "五行大义（隋·萧吉）", "隋·萧吉撰",
     "非命书，乃五行理论总汇，子平术旺衰生克之理源。"),
    ("03_明清要籍", "命理正宗.txt", "命理正宗（张神峰·短篇）", "明·张楠（张神峰）",
     "仅一千三百余字，属提纲式短篇，非《神峰通考》全书，可与本目录《神峰通考》对读。"),
    ("04_民国", "命理探源.txt", "命理探源（袁树珊）", "民国·袁树珊撰，八卷",
     "入门与考据兼具。袁树珊（1881—1952），著作已过著作权保护期。"),
]


def main():
    for folder, src, name, author, note in ITEMS:
        p = os.path.join(SRC, src)
        if not os.path.exists(p):
            print("MISSING", src, flush=True)
            continue
        t = open(p, encoding="utf-8").read().replace("\r\n", "\n")
        t = "\n".join(x.rstrip() for x in t.split("\n"))
        outdir = os.path.join(ROOT, folder)
        os.makedirs(outdir, exist_ok=True)
        head = "# %s\n\n%s\n\n" % (name, author)
        head += "> 底本来源：殆知阁古代文献语料库 github.com/garychowcmu/daizhigev20（公有领域古籍）\n"
        head += "> 原路径：`易藏/术数/%s`　抓取日期：%s　字数：约 %d\n" % (src, DATE, len(t))
        if note:
            head += "\n**底本说明**：%s\n" % note
        head += "\n---\n\n"
        dst = os.path.join(outdir, name + ".md")
        with open(dst, "w", encoding="utf-8") as f:
            f.write(head + t.strip() + "\n")
        print("saved %-46s %7d bytes" % (name, os.path.getsize(dst)), flush=True)


if __name__ == "__main__":
    main()