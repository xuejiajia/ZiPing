# -*- coding: utf-8 -*-
"""Chrome CDP 窄屏量测：390px 下断语/复核面板渲染后无页面级横向溢出。

依赖：venv 内 websocket-client（pip install websocket-client）；本机 Chrome。
须先启动 web/server.py（默认 127.0.0.1:8765）。

用法：python verify/cdp_narrow.py [--base-url http://127.0.0.1:8765] [--report]
报告：verify/reports/网页窄屏量测报告.md
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import websocket

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "verify" / "reports" / "网页窄屏量测报告.md"
CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    str(Path.home() / "AppData/Local/Google/Chrome/Application/chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
FILL = r"""
(() => {
  const set = (id, v) => { const e = document.getElementById(id); if (e) e.value = v; };
  set('birth-date', '1992-11-27'); set('birth-time', '18:00:00');
  set('gender', 'male'); set('city-name', '郑州');
  set('latitude', '34.7466'); set('longitude', '113.6254');
  set('liunian-start', '2026'); set('liunian-end', '2035');
  set('liuyue-year', '2027'); set('liuyue-months', '14');
  set('liuri-start', '2027-01-01'); set('liuri-days', '40');
  const ck = (id, v) => { const e = document.getElementById(id); if (e) e.checked = v; };
  ck('verdict-enabled', true); ck('fine-liuyue', true); ck('fine-liuri', true);
  document.getElementById('chart-form').requestSubmit();
  return 'submitted';
})()
"""
MEASURE = r"""
(() => {
  const de = document.documentElement;
  const bad = [];
  document.querySelectorAll('.verdict-panel *, .review-panel *').forEach(e => {
    const ox = getComputedStyle(e).overflowX;
    if (e.scrollWidth > e.clientWidth + 1 && ox !== 'auto' && ox !== 'scroll' && e.clientWidth > 0) {
      bad.push((e.className || e.tagName) + ':' + e.scrollWidth + '>' + e.clientWidth);
    }
  });
  return JSON.stringify({
    scrollWidth: de.scrollWidth, innerWidth: window.innerWidth,
    verdictPanel: !!document.querySelector('.verdict-panel'),
    reviewPanel: !!document.querySelector('.review-panel'),
    verdictTopics: document.querySelectorAll('.verdict-topic').length,
    verdictRules: document.querySelectorAll('.verdict-rule').length,
    tableScrolls: document.querySelectorAll('.verdict-panel .table-scroll, .review-panel .table-scroll').length,
    dayTable: Array.from(document.querySelectorAll('.verdict-panel table')).some(t => (t.querySelector('th') || {}).textContent && t.querySelector('th').textContent.includes('日期')),
    rescueBlock: Array.from(document.querySelectorAll('.review-panel summary')).some(s => s.textContent.includes('救应得力')),
    overflowElems: bad.slice(0, 8)
  });
})()
"""


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.id = 0

    def send(self, method, params=None):
        self.id += 1
        self.ws.send(json.dumps({"id": self.id, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def eval(self, expression):
        r = self.send("Runtime.evaluate",
                      {"expression": expression, "returnByValue": True, "awaitPromise": True})
        return r.get("result", {}).get("value")

    def close(self):
        self.ws.close()


def measure(base_url: str, port: int) -> dict:
    chrome = next((p for p in CHROME_CANDIDATES if Path(p).exists()), None)
    if not chrome:
        raise RuntimeError("未找到 Chrome/Edge")
    tmp = ROOT / "verify" / ".cdp-profile"
    tmp.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([
        chrome, "--headless=new", f"--remote-debugging-port={port}",
        f"--user-data-dir={tmp}", "--no-first-run", "--no-default-browser-check",
        "--disable-gpu", "--hide-scrollbars", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(40):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=3) as r:
                    targets = json.loads(r.read())
                pages = [t for t in targets if t.get("type") == "page"]
                if pages:
                    ws_url = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                continue
        if not ws_url:
            raise RuntimeError("未拿到 CDP page target")
        c = CDP(ws_url)
        c.send("Page.enable")
        c.send("Runtime.enable")
        c.send("Emulation.setDeviceMetricsOverride",
               {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
        c.send("Page.navigate", {"url": base_url + "/"})
        time.sleep(2.0)
        c.eval(FILL)
        rendered = False
        for _ in range(30):
            time.sleep(0.5)
            if c.eval("!!document.querySelector('.verdict-panel')"):
                rendered = True
                break
        m390 = json.loads(c.eval(MEASURE))
        c.send("Emulation.setDeviceMetricsOverride",
               {"width": 1280, "height": 900, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.6)
        m1280 = json.loads(c.eval(MEASURE))
        c.close()
        return {"rendered": rendered, "m390": m390, "m1280": m1280, "chrome": chrome}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def main() -> None:
    ap = argparse.ArgumentParser(description="CDP 窄屏量测")
    ap.add_argument("--base-url", default="http://127.0.0.1:8765")
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    data = measure(args.base_url, args.port)
    m = data["m390"]
    passed = (data["rendered"] and m["scrollWidth"] <= 390 and m["verdictPanel"]
              and m["reviewPanel"] and m["verdictTopics"] == 9 and m["dayTable"]
              and m["rescueBlock"] and not m["overflowElems"])
    print("390px:", json.dumps(m, ensure_ascii=False))
    print("1280px scrollWidth:", data["m1280"]["scrollWidth"])
    print("RESULT:", "PASS" if passed else "FAIL")
    if args.report:
        lines = [
            "# 网页窄屏量测报告", "",
            f"生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}　脚本：`verify/cdp_narrow.py`", "",
            f"浏览器：{data['chrome']}　服务：{args.base_url}", "",
            f"**{'通过' if passed else '失败'}**：390px 视口下断语层＋复核层渲染后无页面级横向溢出。", "",
            "| 指标 | 390px | 1280px |", "|---|---|---|",
            f"| document.scrollWidth | {m['scrollWidth']} | {data['m1280']['scrollWidth']} |",
            f"| 断语面板 | {'有' if m['verdictPanel'] else '无'} | {'有' if data['m1280']['verdictPanel'] else '无'} |",
            f"| 复核面板 | {'有' if m['reviewPanel'] else '无'} | {'有' if data['m1280']['reviewPanel'] else '无'} |",
            f"| 主题数 | {m['verdictTopics']} | {data['m1280']['verdictTopics']} |",
            f"| 条文卡片 | {m['verdictRules']} | {data['m1280']['verdictRules']} |",
            f"| .table-scroll 包裹 | {m['tableScrolls']} | {data['m1280']['tableScrolls']} |",
            f"| 流日窗口表 | {'有' if m['dayTable'] else '无'} | {'有' if data['m1280']['dayTable'] else '无'} |",
            f"| 救应得力块 | {'有' if m['rescueBlock'] else '无'} | {'有' if data['m1280']['rescueBlock'] else '无'} |",
            f"| 溢出元素 | {len(m['overflowElems'])} | {len(data['m1280']['overflowElems'])} |",
            "", "## 方法", "",
            "- Chrome headless=new + CDP，Emulation.setDeviceMetricsOverride 设 390×844（mobile）。",
            "- 填入示例盘（1992-11-27 酉时·郑州·男命），开启断语层、流月与流日（2027-01-01 起 40 天），提交排盘。",
            "- 量测 document.documentElement.scrollWidth 是否 ≤390，并扫描断语/复核面板内非滚动容器的溢出元素。",
            "- 表格一律由 simpleTable→scrollWrap 包进 .table-scroll（overflow-x:auto），不致页面级溢出。",
            "", "## 复跑", "",
            "```bash", "PYTHONIOENCODING=utf-8 <venv>/Scripts/python.exe verify/cdp_narrow.py --report", "```", "",
            "须先启动 `web/server.py`；venv 需 `websocket-client`。", "",
        ]
        REPORT.write_text("\n".join(lines), encoding="utf-8")
        print("报告：", REPORT)
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()