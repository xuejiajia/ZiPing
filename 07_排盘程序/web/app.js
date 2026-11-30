(() => {
  "use strict";

  const byId = (id) => document.getElementById(id);
  const state = { config: null, cities: [], primary: null, comparison: null, payload: null, aiInput: null, interpretation: null, loreMarkdown: "", loreContext: null, loreHits: null, sessionId: null, modelConfig: null, followups: [] };
  const positions = ["年", "月", "日", "时"];
  const positionNames = { "年": "年柱", "月": "月柱", "日": "日柱", "时": "时柱" };
  const ruleKeys = ["year_boundary", "month_boundary", "day_boundary", "hour_policy", "direction_rule", "start_age_rule"];
  const selectIds = {
    year_boundary: "year-boundary",
    month_boundary: "month-boundary",
    day_boundary: "day-boundary",
    hour_policy: "hour-policy",
    direction_rule: "direction-rule",
    start_age_rule: "start-age-rule",
  };
  const elements = ["木", "火", "土", "金", "水"];
  const timezoneLabels = {
    "Asia/Shanghai": "北京时间",
    "Asia/Chongqing": "重庆时间",
    "Asia/Harbin": "哈尔滨时间",
    "Asia/Urumqi": "乌鲁木齐时间",
    "Asia/Hong_Kong": "香港时间",
    "Asia/Macau": "澳门时间",
    "Asia/Taipei": "台北时间",
    "UTC": "世界标准时间",
  };
  const ruleSetLabels = {
    ziping_reference: "子平参考规则",
    alternative_comparison: "对照规则",
  };
  const ruleKeyLabels = {
    year_boundary: "年界",
    month_boundary: "月界",
    day_boundary: "日界",
    hour_policy: "时辰来源",
    direction_rule: "大运顺逆",
    start_age_rule: "起运换算",
    input_calendar: "历法",
    true_solar_time_enabled: "真太阳时",
  };
  const scopeLabels = {
    exact: "本版按月单列",
    combined: "合论·数月同条",
    inline: "原文夹注",
    missing: "本版未收",
  };

  function zhText(value) {
    let text = String(value === undefined || value === null ? "" : value);
    const exact = {
      "apparent_minus_mean": "视太阳时减平均太阳时",
      "DefaultChildLimitProvider": "默认起运换算",
      "days_div_3_year": "三天折一年",
      "china95": "按天数折年（九五年口径）",
      "lunar_sect1": "按天数加时辰折年",
      "lunar_sect2": "按天数加时辰折年（另一口径）",
      "tyme4py": "本地历法引擎",
      "lunar-python": "互校引擎",
      "astral": "均时差引擎",
      "mock": "结构稿",
      "openai": "外部模型",
      "OpenAI": "外部模型",
      "JSON": "数据",
      "json": "数据",
      "AI": "智能",
      "warning": "提示",
      "warnings": "提示",
      "scope": "取用范围",
      "start_date": "起始日",
      "end_date": "结束日",
      "start_time_local": "交运时刻",
      "start_time_beijing": "北京时间交节时刻",
      "Failed to fetch": "无法连接本地服务",
      "NetworkError when attempting to fetch resource.": "无法连接本地服务",
      "Request failed": "请求失败",
      "timeout": "连接超时",
    };
    text = text.replace(/UTC\+8/g, "北京时间")
      .replace(/UTC/g, "世界标准时间")
      .replace(/IANA\s*时区/g, "时区")
      .replace(/\bL(\d+)-(\d+)\b/g, "第$1–$2行")
      .replace(/\bL(\d+)\b/g, "第$1行")
      .replace(/scope=exact/g, "取用范围：本版按月单列")
      .replace(/scope=combined/g, "取用范围：合论·数月同条")
      .replace(/scope=inline/g, "取用范围：原文夹注")
      .replace(/scope=missing/g, "取用范围：本版未收")
      .replace(/ziping_reference/g, "子平参考规则")
      .replace(/alternative_comparison/g, "对照规则")
      .replace(/NOAA[^，。；\n]*/g, "本地天文算法")
      .replace(/astral\s+\d+(?:\.\d+)*/g, "均时差引擎")
      .replace(/\btyme4py\b/g, "本地历法引擎")
      .replace(/\blunar-python\b/g, "互校引擎")
      .replace(/\bastral\b/g, "均时差引擎")
      .replace(/\bDefaultChildLimitProvider\b/g, "默认起运换算")
      .replace(/\bdays_div_3_year\b/g, "三天折一年")
      .replace(/\bchina95\b/g, "按天数折年（九五年口径）")
      .replace(/\blunar_sect1\b/g, "按天数加时辰折年")
      .replace(/\blunar_sect2\b/g, "按天数加时辰折年（另一口径）")
      .replace(/\bapparent_minus_mean\b/g, "视太阳时减平均太阳时")
      .replace(/start_time_beijing/g, "北京时间交节时刻")
      .replace(/start_time_local/g, "交运时刻")
      .replace(/start_date/g, "起始日")
      .replace(/end_date/g, "结束日")
      .replace(/\bwarning\b/g, "提示")
      .replace(/\bwarnings\b/g, "提示")
      .replace(/\bscope\b/g, "取用范围")
      .replace(/\bAI\b/g, "智能")
      .replace(/\bJSON\b/g, "数据")
      .replace(/\bmock\b/g, "结构稿")
      .replace(/\bopenai\b/g, "外部模型")
      .replace(/\bOpenAI\b/g, "外部模型")
      .replace(/(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}(?::\d{2})?)/g, "$1 $2");
    for (const [word, label] of Object.entries(exact)) {
      text = text.split(word).join(label);
    }
    for (const [iana, label] of Object.entries(timezoneLabels)) {
      text = text.split(iana).join(label);
    }
    return text;
  }

  function errorText(error) {
    const mapped = zhText(error && error.message ? error.message : "请求失败");
    return /[A-Za-z]/.test(mapped) ? "请求失败，请检查本地服务是否运行" : mapped;
  }

  function formatTimezone(value) {
    return timezoneLabels[value] || "自定义时区";
  }

  function formatOffset(value) {
    const raw = String(value || "");
    const match = raw.match(/^(-?)(\d+):(\d+):(\d+)$/);
    if (!match) return zhText(raw);
    const sign = match[1] || "+";
    return `${sign}${String(Math.abs(Number(match[2]))).padStart(2, "0")}:${match[3]}`;
  }

  function formatRuleSet(value) {
    return ruleSetLabels[value] || "已选规则";
  }

  function formatRuleKey(value) {
    return ruleKeyLabels[value] || "其他规则";
  }

  function formatCitation(value) {
    return zhText(value);
  }

  function formatLocation(latitude, longitude) {
    const lat = Number(latitude);
    const lon = Number(longitude);
    const latText = `${Math.abs(lat).toFixed(4)}°${lat < 0 ? "南纬" : "北纬"}`;
    const lonText = `${Math.abs(lon).toFixed(4)}°${lon < 0 ? "西经" : "东经"}`;
    return `${latText}，${lonText}`;
  }

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined && text !== null) element.textContent = zhText(text);
    return element;
  }

  function add(parent, ...children) {
    for (const child of children) {
      if (child === null || child === undefined || child === false) continue;
      parent.append(child);
    }
    return parent;
  }

  function replace(parent, ...children) {
    parent.replaceChildren(...children.filter((child) => child !== null && child !== undefined && child !== false));
  }

  function showError(message) {
    const box = byId("error-box");
    replace(box, node("strong", null, "排盘未完成"), node("div", null, zhText(message)));
    box.hidden = false;
    box.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function clearError() {
    byId("error-box").hidden = true;
    replace(byId("error-box"));
  }

  function setStatus(message, busy = false) {
    const status = byId("form-status");
    status.textContent = zhText(message);
    status.classList.toggle("busy", busy);
    byId("cast-button").disabled = busy;
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      const textarea = node("textarea");
      textarea.value = text;
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.append(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
      return true;
    }
  }

  function populateRuleSelects() {
    for (const key of ruleKeys) {
      const select = byId(selectIds[key]);
      for (const value of state.config.options[key]) {
        const option = node("option", null, state.config.labels[value] || value);
        option.value = value;
        select.append(option);
      }
    }
  }

  function applyRuleSet(ruleSetId) {
    const rules = state.config.rule_sets[ruleSetId];
    byId("rule-set").value = ruleSetId;
    for (const key of ruleKeys) byId(selectIds[key]).value = rules[key];
    byId("rule-note").textContent = rules.notes || "使用所选规则集。已修改的选项会随本次请求单独覆盖。";
  }

  function updateLocationReadout() {
    const name = byId("city-name").value.trim() || "自定义地点";
    const lat = byId("latitude").value;
    const lon = byId("longitude").value;
    const latText = Number(lat) < 0 ? `${Math.abs(Number(lat)).toFixed(4)}°南纬` : `${Number(lat).toFixed(4)}°北纬`;
    const lonText = Number(lon) < 0 ? `${Math.abs(Number(lon)).toFixed(4)}°西经` : `${Number(lon).toFixed(4)}°东经`;
    byId("location-readout").textContent = lat && lon
      ? `${name} · ${latText}，${lonText}` : name;
  }

  function stripPlaceSuffix(text) {
    return (text || "")
      .replace(/[（(].*?[)）]/g, "")
      .replace(/(特别行政区|维吾尔自治区|壮族自治区|回族自治区|自治区|自治州|地区|林区|省|市|县|区|盟|旗)$/, "");
  }

  function matchCity(query) {
    const q = (query || "").trim();
    if (!q) return null;
    const list = state.cities;
    const exact = list.filter((item) => item.display === q);
    if (exact.length === 1) return exact[0];
    const byName = list.filter((item) => item.name === q);
    if (byName.length === 1) return byName[0];
    const key = stripPlaceSuffix(q);
    if (key) {
      const byStrip = list.filter((item) => stripPlaceSuffix(item.name) === key);
      if (byStrip.length === 1) return byStrip[0];
    }
    const partial = list.filter((item) => item.display.includes(q) || item.name.includes(q));
    if (partial.length === 1) return partial[0];
    return null;
  }

  function countCityMatches(query) {
    const q = (query || "").trim();
    if (!q) return 0;
    return state.cities.filter(
      (item) => item.display.includes(q) || item.name.includes(q)
    ).length;
  }

  function fillCity(name, announce = true) {
    const city = matchCity(name);
    if (!city) return false;
    byId("city-name").value = city.display;
    byId("latitude").value = city.latitude;
    byId("longitude").value = city.longitude;
    byId("timezone").value = city.timezone;
    byId("city-hint").textContent =
      `${city.label} · 行政区驻地近似坐标 ${city.latitude}, ${city.longitude}`;
    updateLocationReadout();
    if (announce) setStatus(`已填入${city.display}坐标`);
    return true;
  }

  function initConfig(config) {
    state.config = config;
    state.cities = config.cities;
    populateRuleSelects();
    const fragment = document.createDocumentFragment();
    for (const city of state.cities) {
      const option = node("option");
      option.value = city.display || city.name;
      option.label = city.label || city.province;
      fragment.append(option);
    }
    byId("city-list").append(fragment);
    for (const id of Object.keys(config.rule_sets)) {
      const option = node("option", null, formatRuleSet(id));
      option.value = id;
      byId("rule-set").append(option);
    }
    applyRuleSet(config.default_rule_set);
    updateLocationReadout();
  }

  function buildPayload() {
    const date = byId("birth-date").value;
    const time = byId("birth-time").value || "00:00:00";
    const calendar = document.querySelector('input[name="calendar"]:checked').value;
    const birth = {
      local_datetime: `${date}T${time}`,
      calendar,
      timezone: byId("timezone").value.trim(),
      location: {
        name: byId("city-name").value.trim() || "自定义地点",
        latitude: Number(byId("latitude").value),
        longitude: Number(byId("longitude").value),
      },
      gender: byId("gender").value,
    };
    if (calendar === "traditional_lunar" && byId("leap-month").checked) birth.is_leap_month = true;
    const overrides = Object.fromEntries(ruleKeys.map((key) => [key, byId(selectIds[key]).value]));
    const liunianStart = byId("liunian-start").value.trim();
    const liunianEnd = byId("liunian-end").value.trim();
    const liunian = {};
    if (liunianStart) liunian.start_year = Number(liunianStart);
    if (liunianEnd) liunian.end_year = Number(liunianEnd);
    const payload = {
      birth,
      rules: { rule_set_id: byId("rule-set").value, overrides },
      requested_outputs: ["pillars", "hidden_stems", "ten_gods", "relations", "na_yin", "luck", "liunian"],
    };
    if (Object.keys(liunian).length) payload.liunian = liunian;
    const fine = {};
    if (byId("fine-xiaoyun").checked) fine.xiaoyun = true;
    if (byId("fine-liuyue").checked) {
      const y = byId("liuyue-year").value.trim();
      fine.liuyue = {
        year: y ? Number(y) : new Date().getFullYear(),
        months: Number(byId("liuyue-months").value) || 12,
      };
    }
    if (byId("fine-liuri").checked) {
      const d = byId("liuri-start").value.trim();
      fine.liuri = { days: Number(byId("liuri-days").value) || 30 };
      if (d) fine.liuri.start_date = d;
    }
    if (Object.keys(fine).length) payload.fine_time = fine;
    if (byId("verdict-enabled").checked) payload.verdict = { enabled: true };
    return payload;
  }

  async function requestCast(payload) {
    const response = await fetch("/api/cast", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `请求失败（${response.status}）`);
    return data;
  }

  function renderWarnings(warnings) {
    const stack = node("div", "warning-stack");
    for (const warning of warnings || []) {
      const item = node("div", "warning-item");
      add(item, node("span", null, warning.message));
      stack.append(item);
    }
    return stack;
  }

  function chip(text, accent = false) {
    return node("span", `chip${accent ? " accent" : ""}`, text);
  }

  function renderPillar(detail) {
    const card = node("article", "pillar-card");
    add(card, node("div", "pillar-position", detail.position));
    const gz = node("div", "pillar-ganzhi", detail.ganzhi);
    card.append(gz);
    const stemChips = node("div", "chip-row");
    add(stemChips, chip(detail.stem.name, true), chip(detail.stem.ten_star),
      chip(`${detail.stem.element} · ${detail.stem.yin_yang}`));
    card.append(stemChips);
    const branchChips = node("div", "chip-row");
    add(branchChips, chip(detail.branch.name), chip(`${detail.branch.element} · ${detail.branch.yin_yang}`),
      chip(detail.branch.terrain));
    card.append(branchChips);
    card.append(node("div", "hidden-title", "藏干"));
    const hidden = node("div", "hidden-list");
    for (const item of detail.branch.hidden_stems) {
      hidden.append(node("span", "hidden-item", `${item.name}·${item.role} ${item.ten_star}`));
    }
    card.append(hidden, node("div", "pillar-meta", `纳音 ${detail.nayin}`));
    return card;
  }

  function overviewItem(label, value) {
    const item = node("div", "overview-item");
    add(item, node("span", null, label), node("strong", null, value));
    return item;
  }

  function kvList(entries) {
    const list = node("dl", "kv-list");
    for (const [label, value] of entries) {
      if (value === undefined || value === null || value === "") continue;
      add(list, node("dt", null, label), node("dd", null,
        typeof value === "object" ? "详见下载数据" : value));
    }
    return list;
  }

  function renderTimePanel(result) {
    const panel = node("section", "subpanel");
    panel.append(node("h4", null, "时间标准化与节气"));
    const time = result.normalized_time;
    const entries = [
      ["当地输入", time.input_local_time], ["世界标准时间", time.normalized_utc_time],
      ["北京时间", time.beijing_time], ["计算时间", time.calculation_local_time],
      ["时区", formatTimezone(time.timezone)], ["时区偏移", formatOffset(time.utc_offset)],
    ];
    const tst = time.true_solar_time_detail;
    if (tst) {
      entries.push(["出生地经度", tst.longitude], ["标准经线", tst.standard_meridian_degrees],
        ["经度修正", `${tst.longitude_correction_minutes} 分`],
        ["均时差", `${tst.equation_of_time_minutes} 分`],
        ["总修正", `${tst.total_correction_minutes} 分`]);
    }
    panel.append(kvList(entries));
    const terms = node("div", "candidate-list");
    for (const key of ["prev_jie", "next_jie"]) {
      const term = result.solar_terms[key];
      if (!term) continue;
      terms.append(node("div", "candidate-item",
        `${key === "prev_jie" ? "前一节" : "后一节"} ${term.name} · ${term.beijing_time}（${term.minutes_from_birth} 分钟）`));
    }
    panel.append(node("h4", "hidden-title", "节气交接"), terms);
    return panel;
  }

  function renderDerivedPanel(result) {
    const derived = result.derived;
    const panel = node("section", "subpanel");
    panel.append(node("h4", null, "干支关系与神煞"));
    if (derived.relations.length) {
      const tags = node("div", "tag-list");
      for (const relation of derived.relations) {
        const tag = node("span", "tag", `${relation.type} ${relation.members}（${relation.positions.join("")}）`);
        tag.title = relation.note || "";
        tags.append(tag);
      }
      panel.append(tags);
    } else {
      panel.append(node("p", "empty-note", "四柱间未检出本层登记的合冲刑害破。"));
    }
    panel.append(node("h4", "hidden-title", "神煞"));
    const shensha = node("div", "tag-list");
    for (const item of derived.shensha || []) {
      const tag = node("span", `tag${item.present ? " accent" : ""}`,
        `${item.name}${item.present ? ` · ${item.positions.join("")}` : " · 不显"}`);
      tag.title = item.detail;
      shensha.append(tag);
    }
    panel.append(shensha);
    const counts = node("table", "element-table");
    const head = node("thead");
    const headRow = node("tr");
    add(headRow, node("th", null, "五行"), node("th", null, "明面"), node("th", null, "含藏干"));
    head.append(headRow);
    const body = node("tbody");
    for (const element of elements) {
      const row = node("tr");
      add(row, node("td", null, element), node("td", null, derived.element_count.surface[element] || 0),
        node("td", null, derived.element_count.including_hidden[element] || 0));
      body.append(row);
    }
    counts.append(head, body);
    panel.append(node("h4", "hidden-title", "五行字数统计"), counts,
      node("p", "field-hint", derived.element_count.note));
    return panel;
  }

  function renderLuck(result) {
    const section = node("section", "subpanel luck-panel");
    const luck = result.luck;
    if (!luck) {
      add(section, node("h4", null, "大运"), node("p", "empty-note", "性别未指定，未计算依赖传统顺逆规则的大运。"));
      return section;
    }
    const header = node("div", "luck-header");
    add(header, node("div"), node("span", "badge", luck.direction));
    header.firstChild.append(node("h4", null, "大运"),
      node("p", null, `${luck.direction_basis}　逐步列十神、藏干、纳音、与原局关系、常用神煞；只列结构，不判吉凶。`));
    section.append(header);
    const summary = node("div", "luck-summary");
    add(summary,
      overviewItem("起运时间", luck.start_time_local),
      overviewItem("起运间隔", luck.interval_readable),
      overviewItem("所取节气", `${luck.term_used} · ${luck.term_used_beijing_time}`),
      overviewItem("换算规则", luck.start_age_rule));
    section.append(summary);
    const scroll = node("div", "table-scroll");
    const table = node("table", "data-table luck-detail-table");
    const thead = node("thead");
    const head = node("tr");
    for (const label of ["步", "大运", "十神", "藏干", "纳音", "虚岁", "起始日", "与原局关系", "常用神煞"]) head.append(node("th", null, label));
    thead.append(head);
    const tbody = node("tbody");
    for (const step of luck.steps) {
      const row = node("tr");
      const hidden = (step.hidden_stems || [])
        .map((item) => `${item.name}（${item.ten_star}）`).join("·") || "—";
      const shensha = (step.shensha || []).map((item) => item.name).join("、") || "—";
      const relationCell = node("td", "luck-relations", relationText(step.relations));
      relationCell.title = relationTitle(step.relations);
      const shenshaCell = node("td", null, shensha);
      shenshaCell.title = (step.shensha || []).map((item) => `${item.name}：${item.detail}`).join("\n") || "未见本层登记的常用神煞。";
      const startCell = node("td", null, step.start_date);
      startCell.title = `交运：${step.start_time_local}；止运：${step.end_date}`;
      add(row, node("td", null, String(step.index).padStart(2, "0")),
        node("td", "table-ganzhi", step.ganzhi), node("td", null, step.ten_star || "—"),
        node("td", "luck-hidden", hidden), node("td", null, step.nayin || "—"),
        node("td", null, `${step.start_age}–${step.end_age}`), startCell,
        relationCell, shenshaCell);
      tbody.append(row);
    }
    add(table, thead, tbody);
    scroll.append(table);
    section.append(scroll, node("p", "field-hint",
      `${luck.age_convention}。${luck.date_convention}　神煞只列日干、年支/日支三合与日旬空亡起例的常用项，不单独断吉凶。`));
    return section;
  }

  function relationText(items) {
    if (!items || !items.length) return "—";
    return items.map((item) => {
      const positions = (item.positions || []).join("·");
      return `${item.type} ${item.members}（${positions}）`;
    }).join("；");
  }

  function relationTitle(items) {
    if (!items || !items.length) return "未检出本层登记的合冲刑害。";
    return items.map((item) => {
      const positions = (item.positions || []).join("·");
      return `${item.type} ${item.members}（${positions}）${item.note ? `：${item.note}` : ""}`;
    }).join("\n");
  }

  function renderLiunian(result) {
    const liunian = result.liunian;
    if (!liunian || !(liunian.rows || []).length) return null;
    const section = node("section", "subpanel liunian-panel");
    const header = node("div", "luck-header");
    add(header, node("div"), node("span", "badge", liunian.boundary_label || "立春"));
    header.firstChild.append(node("h4", null, "流年"),
      node("p", null, `逐年列干支、十神、藏干、所属大运与合冲刑害；只列结构，不判吉凶。`));
    section.append(header);
    const scope = liunian.source === "requested" ? "指定范围" : "默认当前十年";
    const summary = node("div", "luck-summary");
    add(summary,
      overviewItem("流年范围", `${liunian.start_year}–${liunian.end_year}（${scope}）`),
      overviewItem("换年规则", liunian.boundary_label || "立春"),
      overviewItem("虚岁口径", "流年公历年 − 出生公历年 + 1"),
      overviewItem("逐年数", `${liunian.count} 年`));
    section.append(summary);

    const scroll = node("div", "table-scroll");
    const table = node("table", "data-table liunian-table");
    const thead = node("thead");
    const head = node("tr");
    for (const label of ["年", "干支", "虚岁", "十神", "藏干", "大运", "关系（原局 / 大运）"]) {
      head.append(node("th", null, label));
    }
    thead.append(head);
    const tbody = node("tbody");
    const relationLine = (label, text) => {
      const line = node("p", "relation-line");
      add(line, node("span", "relation-label", label), node("span", null, text));
      return line;
    };
    for (const row of liunian.rows) {
      const hidden = (row.branch.hidden_stems || [])
        .map((h) => `${h.name}（${h.role}·${h.ten_star}）`).join("、");
      const luckText = (row.luck_steps || []).length
        ? row.luck_steps.map((step) => `第${step.index}步 ${step.ganzhi}`).join(" / ")
        : row.luck_status;
      const luckCellText = row.luck_status === "交运年" ? `${luckText} · 交运` : luckText;
      const luckRelations = (row.relations.luck || []).length
        ? row.relations.luck.map((group) =>
          `第${group.index}步 ${group.ganzhi}：${relationText(group.items)}`).join(" / ")
        : "—";
      const yearCell = node("div", "liunian-year");
      add(yearCell, node("strong", null, String(row.year)),
        node("span", "liunian-boundary", row.start_date.slice(5)));
      const relationCell = node("div", "liunian-relations");
      add(relationCell,
        relationLine("原局", relationText(row.relations.natal)),
        relationLine("大运", luckRelations));
      const yearTd = node("td");
      yearTd.append(yearCell);
      const relationTd = node("td", "liunian-rel");
      relationTd.append(relationCell);
      const tr = node("tr");
      add(tr,
        yearTd,
        node("td", "table-ganzhi", row.ganzhi),
        node("td", null, String(row.age)),
        node("td", null, `${row.stem.name} · ${row.stem.ten_star}`),
        node("td", "liunian-hidden", hidden || "—"),
        node("td", "liunian-luck", luckCellText),
        relationTd);
      tr.children[0].title = `${row.start_date} → ${row.end_date}\n${row.start_time_beijing} 至 ${row.end_time_beijing}`;
      tr.children[5].title = row.luck_note || "";
      tr.children[6].title = [
        `原局：${relationTitle(row.relations.natal)}`,
        ...(row.relations.luck || []).length
          ? row.relations.luck.map((group) => `大运 第${group.index}步 ${group.ganzhi}：\n${relationTitle(group.items)}`)
          : ["大运：本年未落入大运步。"],
      ].join("\n\n");
      tbody.append(tr);
    }
    add(table, thead, tbody);
    scroll.append(table);
    section.append(scroll,
      node("p", "field-hint", `${liunian.age_convention}。${liunian.date_convention} ${liunian.luck_convention}`));
    return section;
  }

  function renderCandidates(result) {
    if (!result.candidates || !result.candidates.length) return null;
    const section = node("section", "subpanel");
    section.append(node("h4", null, "候选盘"));
    const list = node("div", "candidate-list");
    for (const candidate of result.candidates) {
      const changed = candidate.changed_rule.day_boundary;
      list.append(node("div", "candidate-item",
        `${changed === "midnight" ? "00:00 换日" : "23:00 换日"}：`
        + positions.map((position) => candidate.pillars[position]).join(" ")));
    }
    section.append(list);
    return section;
  }

  function renderRules(result) {
    const rules = result.rules;
    const panel = node("section", "subpanel");
    panel.append(node("h4", null, "本次规则"));
    const selected = ruleKeys.map((key) => [formatRuleKey(key), rules.labels[key] || rules[key]]);
    panel.append(kvList([["规则集", `${formatRuleSet(rules.rule_set_id)} · 版本 ${rules.version}`], ...selected,
      ["起运实现", "默认起运换算"],
      ["历法引擎", `本地历法引擎 ${result.engine_versions.tyme4py}`],
      ["互校库", `互校引擎 ${result.engine_versions["lunar-python"]}`],
      ["均时差库", `均时差引擎 ${result.engine_versions.astral}`]]));
    return panel;
  }

  function renderResult(result, title, primary) {
    const card = node("article", "result-card");
    const header = node("div", "result-title-row");
    const titleBox = node("div");
    add(titleBox, node("h3", null, title), node("p", null,
      `${zhText(result.normalized_time.input_local_time)} · ${result.input.birth.location.name}`));
    const badge = node("span", "badge", `${formatRuleSet(result.rules.rule_set_id)} · 版本 ${result.rules.version}`);
    add(header, titleBox, badge);
    card.append(header);
    if (result.warnings.length) card.append(renderWarnings(result.warnings));

    const pillars = node("div", "pillar-grid");
    for (const detail of result.derived.pillar_details) pillars.append(renderPillar(detail));
    card.append(pillars);

    const derived = result.derived;
    const overview = node("div", "overview-grid");
    add(overview,
      overviewItem("日主", `${derived.day_master.name} · ${derived.day_master.element}${derived.day_master.yin_yang}`),
      overviewItem("日旬", derived.xun.day),
      overviewItem("日空亡", derived.kong_wang.day.join("、")),
      overviewItem("胎元 / 胎息", `${derived.fetal_origin} / ${derived.fetal_breath}`),
      overviewItem("命宫", derived.own_sign),
      overviewItem("身宫", derived.body_sign),
      overviewItem("年旬", derived.xun.year),
      overviewItem("年空亡", derived.kong_wang.year.join("、")));
    card.append(overview);
    const readingPanel = renderReading(result);
    if (readingPanel) card.append(readingPanel);
    const judgementPanel = renderJudgement(result);
    if (judgementPanel) card.append(judgementPanel);
    const reviewPanel = renderReview(result);
    if (reviewPanel) card.append(reviewPanel);
    const verdictPanel = renderVerdict(result);
    if (verdictPanel) card.append(verdictPanel);
    if (primary) card.append(renderAIInput(result));

    const columns = node("div", "result-columns");
    add(columns, renderTimePanel(result), renderDerivedPanel(result));
    card.append(columns, renderLuck(result));
    const liunianPanel = renderLiunian(result);
    if (liunianPanel) card.append(liunianPanel);
    const timelinePanel = renderTimeline(result);
    if (timelinePanel) card.append(timelinePanel);
    const candidates = renderCandidates(result);
    if (candidates) card.append(candidates);
    const ruleColumns = node("div", "result-columns");
    add(ruleColumns, renderRules(result), renderTimePanelNotes(result));
    card.append(ruleColumns);
    card.append(node("p", "field-hint", "完整数据请用上方“下载数据”按钮导出；页面只展示中文摘要。"));
    if (primary) card.dataset.primary = "true";
    return card;
  }

  function renderReading(result) {
    const reading = result.derived && result.derived.reading;
    if (!reading || !reading.available) return null;
    const pattern = reading.pattern;
    const climate = reading.climate;
    const panel = node("section", "subpanel reading-panel");
    panel.append(node("h4", null, "候选格局、调候、病药与从化"));
    panel.append(node("p", "reading-lede",
      `${pattern.month_name}（${pattern.month_branch}月）· 日主 ${pattern.day_stem}　只列候选与依据，不作定论`));

    const group = node("div", "reading-group");
    group.append(node("span", "reading-label", "格局候选"));
    for (const item of pattern.candidates) {
      const block = node("div", "reading-item" + (item.rank === 1 ? " primary" : ""));
      const head = node("div", "reading-item-head");
      add(head, node("b", null, item.ge), node("span", null, item.status));
      const judge = item.judgement;
      if (judge && judge.available) {
        const cls = judge.status === "成格" ? " judge-ok"
          : judge.status.startsWith("成中") ? " judge-mix"
          : judge.status === "破格" ? " judge-bad" : " judge-warn";
        head.append(node("span", "judge-badge" + cls, judge.status));
      }
      add(block, head, node("p", "reading-basis", item.basis));
      if (judge && judge.available) {
        const detail = node("details", "reading-citation");
        add(detail, node("summary", null, `成败救应：${judge.status}`));
        add(detail, node("p", null, judge.basis));
        for (const [layer, label] of [["cheng_hits", "成"], ["bai_hits", "败"], ["jiu_hits", "救应"]]) {
          if (!(judge[layer] || []).length) continue;
          add(detail, node("p", null,
            `${label}：${judge[layer].map((hit) => `${hit.label}（${hit.check}）`).join("；")}`));
        }
        add(detail, node("p", "reading-note", judge.confidence));
        add(block, detail);
      }
      for (const citation of item.citations) {
        const cite = node("details", "reading-citation");
        add(cite, node("summary", null, citation.citation), node("p", null, citation.quote));
        add(block, cite);
      }
      add(group, block);
    }
    panel.append(group);

    const climateGroup = node("div", "reading-group");
    climateGroup.append(node("span", "reading-label", "调候候选"));
    if (climate.available) {
      const chips = node("div", "reading-chips");
      const chipLine = (label, stems, className) => {
        if (!stems.length) return;
        const line = node("div", "chip-line");
        add(line, node("span", "chip-prefix", label));
        for (const stem of stems) {
          const suffix = className === "chip-avoid" ? "" : `（${climate.stem_gods[stem]}）`;
          add(line, node("span", className, `${stem}${suffix}`));
        }
        add(chips, line);
      };
      chipLine("主用", climate.primary, "chip-climate primary");
      chipLine("又及", climate.secondary, "chip-climate");
      chipLine("忌", climate.avoid, "chip-avoid");
      add(climateGroup, chips);
      const scopeText = climate.scope === "exact" ? "本版按月单列"
        : climate.scope === "combined" ? "合论·数月同条"
        : climate.scope === "inline" ? "原文夹注" : "季节总论";
      const covered = (climate.months_covered && climate.months_covered.length)
        ? `（${climate.months_covered.map(b => b + "月").join("、")}）` : "";
      add(climateGroup, node("p", "reading-basis", `${scopeText}${covered} · ${climate.citation}`));
      if (climate.note && (climate.reviewed || climate.scope === "combined")) {
        add(climateGroup, node("p", "reading-note", climate.note));
      }
      if (climate.quote) {
        const cite = node("details", "reading-citation");
        add(cite, node("summary", null, "查看引文"), node("p", null, climate.quote));
        add(climateGroup, cite);
      }
    } else {
      add(climateGroup, node("p", "reading-basis",
        (climate.note || "本版未收此条。") + (climate.citation ? `（参 ${climate.citation}）` : "")));
    }
    panel.append(climateGroup);

    const bingyaoPanel = renderBingyao(reading);
    if (bingyaoPanel) panel.append(bingyaoPanel);

    const conghuaPanel = renderConghua(reading);
    if (conghuaPanel) panel.append(conghuaPanel);
    else if (reading.conghua && reading.conghua.available) {
      panel.append(node("p", "reading-basis", "从化：" + (reading.conghua.basis || "未见明确结构。")));
    }

    if ((reading.notes || []).length) {
      const noteList = node("ul", "reading-notes");
      for (const text of reading.notes) add(noteList, node("li", null, text));
      panel.append(noteList);
    }
    return panel;
  }

  function confidenceText(value) {
    return { high: "高", medium: "中", low: "低" }[value] || value || "未标";
  }

  function renderInterpretation(data) {
    const panel = node("div", "interpret-result");
    const coverage = data.coverage || {};
    const meta = node("div", "interpret-meta");
    add(meta,
      chip(data.provider === "mock" ? "本地结构稿" : "外部模型稿",
        data.provider === "mock"),
      chip(`八段 · ${coverage.evidence || 0} 条书证`),
      chip(`未回查 ${coverage.unsupported || 0} 条`,
        (coverage.unsupported || 0) > 0));
    panel.append(meta);
    panel.append(node("p", "reading-lede", data.disclaimer || "本稿是结构占位稿，不构成命理结论。"));

    for (const section of data.sections || []) {
      const article = node("article", "interpret-section");
      const head = node("div", "interpret-head");
      add(head, node("h5", null, `${section.number}. ${section.title}`),
        node("span", `interpret-confidence ${section.confidence || ""}`,
          `置信：${confidenceText(section.confidence)}`));
      article.append(head);
      article.append(node("p", "interpret-summary", section.summary));
      if (data.session_id) article.append(renderRatingControl(data.session_id, section.number));
      if ((section.evidence || []).length) {
        const evidence = node("div", "interpret-evidence");
        evidence.append(node("p", "reading-note", `书证 ${section.evidence.length} 条`));
        for (const item of section.evidence) {
          const row = node("details", "interpret-citation");
          row.append(node("summary", null, formatCitation(item.citation || item.chunk_id)));
          row.append(node("p", null, item.quote || "（原文见所列章节与行号）"));
          if (item.supported === false) row.append(node("p", "interpret-unsupported", "未能在输入包回查"));
          evidence.append(row);
        }
        article.append(evidence);
      }
      if ((section.disputes || []).length) {
        const disputes = node("ul", "interpret-notes");
        for (const text of section.disputes) add(disputes, node("li", null, text));
        article.append(disputes);
      }
      if ((section.caveats || []).length) {
        const caveats = node("ul", "interpret-notes");
        for (const text of section.caveats) add(caveats, node("li", null, text));
        article.append(caveats);
      }
      panel.append(article);
    }

    if ((data.warnings || []).length) {
      const warnings = node("div", "interpret-warnings");
      warnings.append(node("p", "reading-note", "提示"));
      for (const text of data.warnings) warnings.append(node("p", "field-hint", text));
      panel.append(warnings);
    }
    return panel;
  }

  function renderAIInput(result) {
    const panel = node("section", "subpanel reading-panel ai-input-panel");
    panel.dataset.aiInput = "true";
    panel.append(node("h4", null, "智能解读输入包"));
    panel.append(node("p", "reading-lede",
      "把本盘的排盘结果、派生候选与古籍检索段落组装成八段式提示词；程序不生成命理结论。"));

    let current = null;
    const status = node("p", "form-status", "尚未生成");
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    const generate = node("button", "button primary small", "生成输入包");
    generate.type = "button";
    const copy = node("button", "button ghost small", "复制提示词");
    copy.type = "button";
    copy.disabled = true;
    const download = node("button", "button ghost small", "下载数据");
    download.type = "button";
    download.disabled = true;
    const actions = node("div", "ai-input-actions");
    add(actions, generate, copy, download);
    const output = node("div", "ai-input-output");

    const provider = node("select", "ai-provider-select");
    provider.id = "ai-provider";
    provider.append(node("option", null, "自动（按本机配置）"));
    provider.lastChild.value = "auto";
    provider.append(node("option", null, "本地结构稿"));
    provider.lastChild.value = "mock";
    provider.append(node("option", null, "外部模型稿"));
    provider.lastChild.value = "openai";
    provider.value = "auto";
    const providerLabel = node("label", "ai-provider-label", "解释器");
    providerLabel.htmlFor = "ai-provider";
    providerLabel.append(provider);
    const interpret = node("button", "button primary small", "生成解读");
    interpret.type = "button";
    interpret.disabled = true;
    const interpretStatus = node("p", "form-status", "先生成输入包，再生成八段解读。");
    interpretStatus.setAttribute("role", "status");
    interpretStatus.setAttribute("aria-live", "polite");
    const interpretOutput = node("div", "interpret-output");
    const interpretActions = node("div", "ai-input-actions interpret-actions");
    add(interpretActions, providerLabel, interpret);
    const followupPanel = buildFollowupPanel(provider);
    add(panel, actions, status, output, node("div", "interpret-divider"),
      interpretActions, interpretStatus, interpretOutput, followupPanel);

    function show(data) {
      state.aiInput = data;
      current = data;
      generate.disabled = false;
      copy.disabled = false;
      download.disabled = false;
      interpret.disabled = false;
      state.interpretation = null;
      state.sessionId = null;
      state.followups = [];
      followupPanel.setSession(null);
      replace(interpretOutput);
      interpretStatus.textContent = "输入包已更新，可选择解释器生成八段解读。";
      interpretStatus.classList.remove("busy");
      const coverage = data.coverage || {};
      const meta = node("div", "ai-input-meta");
      add(meta, chip("八段式"), chip(`${coverage.passages || 0} 条书证`),
        chip(`${coverage.groups || 0} 组检索`), chip(`${coverage.empty_queries || 0} 个空检索式`));
      const details = node("details", "json-details");
      details.append(node("summary", null, "查看八段提示词"));
      details.append(node("pre", "json-view ai-prompt", data.prompt));
      const notes = node("div");
      if (data.retrieval && data.retrieval.available === false) {
        notes.append(node("p", "field-hint", data.retrieval.warning || "检索库不可用，本包不含原文段落。"));
      }
      add(notes, node("p", "field-hint",
        "提示词含原文引用和取用约束；实际解读由外部解释层完成，本页不冒充结论。"));
      replace(output, meta, notes, details);
      const counts = `八段 · ${coverage.passages || 0} 条书证 · ${coverage.groups || 0} 组检索`;
      status.textContent = `已生成：${counts}`;
      status.classList.remove("busy");
    }

    generate.addEventListener("click", async () => {
      if (!state.payload) {
        status.textContent = "请先完成排盘，再组装输入包。";
        return;
      }
      generate.disabled = true;
      status.textContent = "正在组装排盘、派生候选与古籍段落…";
      status.classList.add("busy");
      try {
        const response = await fetch("/api/ai-input", {
          method: "POST",
          headers: { "Content-Type": "application/json", "Accept": "application/json" },
          body: JSON.stringify({ payload: state.payload, per_query: 3, max_passages: 18 }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `请求失败（${response.status}）`);
        show(data);
      } catch (error) {
        current = null;
        state.aiInput = null;
        copy.disabled = true;
        download.disabled = true;
        status.textContent = `生成失败：${errorText(error)}`;
        status.classList.remove("busy");
        generate.disabled = false;
      }
    });

    interpret.addEventListener("click", async () => {
      if (!state.payload || !current) {
        interpretStatus.textContent = "请先生成输入包。";
        return;
      }
      interpret.disabled = true;
      interpretStatus.textContent = provider.value === "mock"
        ? "正在生成八段结构稿…" : "正在调用模型；可能需要十几秒…";
      interpretStatus.classList.add("busy");
      try {
        const response = await fetch("/api/interpret", {
          method: "POST",
          headers: { "Content-Type": "application/json", "Accept": "application/json" },
          body: JSON.stringify({
            payload: state.payload,
            provider: provider.value,
            per_query: 3,
            max_passages: 18,
          }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `请求失败（${response.status}）`);
        state.interpretation = data;
        state.sessionId = data.session_id || null;
        state.followups = [];
        replace(interpretOutput, renderInterpretation(data));
        followupPanel.setSession(state.sessionId);
        const coverage = data.coverage || {};
        interpretStatus.textContent = data.provider === "mock"
          ? `已生成结构稿：八段 · ${coverage.evidence || 0} 条书证 · 未回查 ${coverage.unsupported || 0} 条`
          : `模型稿完成：八段 · ${coverage.evidence || 0} 条书证 · 未回查 ${coverage.unsupported || 0} 条`;
        interpretStatus.classList.remove("busy");
      } catch (error) {
        state.interpretation = null;
        replace(interpretOutput);
        interpretStatus.textContent = `解读失败：${errorText(error)}`;
        interpretStatus.classList.remove("busy");
      } finally {
        interpret.disabled = false;
      }
    });

    copy.addEventListener("click", async () => {
      if (!current) return;
      await copyText(current.prompt);
      copy.textContent = "已复制";
      setTimeout(() => { copy.textContent = "复制提示词"; }, 1800);
    });

    download.addEventListener("click", () => {
      if (!current) return;
      const blob = new Blob([JSON.stringify(current, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = node("a");
      link.href = url;
      link.download = `智能解读输入_${result.pillars["年"]}${result.pillars["月"]}${result.pillars["日"]}.数据`;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 0);
    });

    return panel;
  }

  function renderConghua(reading) {
    const conghua = reading.conghua;
    if (!conghua || !conghua.available || !conghua.triggered) return null;
    const panel = node("section", "subpanel reading-panel conghua-panel");
    panel.append(node("h4", null, "从格、专旺与化气"));

    if (conghua.follow) {
      const item = conghua.follow;
      const block = node("div", "reading-item primary");
      const head = node("div", "reading-item-head");
      add(head, node("b", null, `从格：${item.type}`), node("span", null, item.grade));
      add(block, head, node("p", "reading-basis", item.basis));
      for (const reason of item.reasons || []) add(block, node("p", "reading-note", reason));
      for (const blocker of item.blockers || []) add(block, node("p", "reading-note", "须复核：" + blocker));
      panel.append(block);
    }

    if (conghua.special) {
      const item = conghua.special;
      const block = node("div", "reading-item primary");
      const head = node("div", "reading-item-head");
      add(head, node("b", null, `专旺：${item.name}`), node("span", null, item.grade));
      add(block, head, node("p", "reading-basis", item.basis));
      for (const reason of item.reasons || []) add(block, node("p", "reading-note", reason));
      panel.append(block);
    }

    const activeTransforms = (conghua.transformations || []).filter(
      (item) => item.grade !== "合而不化");
    for (const item of activeTransforms) {
      const block = node("div", "reading-item");
      const head = node("div", "reading-item-head");
      add(head, node("b", null, `化气：${item.pair}化${item.target}`),
        node("span", null, item.grade));
      add(block, head, node("p", "reading-basis",
        `${item.month_branch}月${item.month_support ? "得时" : "失令"} · 日主${item.day_rooted ? "有根" : "无根"} · 化神 ${item.target_count} 位`));
      for (const reason of item.reasons || []) add(block, node("p", "reading-note", reason));
      panel.append(block);
    }

    if ((conghua.citations || []).length) {
      const cite = node("details", "reading-citation");
      add(cite, node("summary", null, `查看从化引文（${conghua.citations.length} 条）`));
      for (const citation of conghua.citations) {
        add(cite, node("p", null, `${citation.citation}：${citation.quote}`));
      }
      panel.append(cite);
    }

    for (const note of conghua.notes || []) {
      panel.append(node("p", "reading-basis", note));
    }
    if ((conghua.caveats || []).length) {
      const caveat = node("details", "reading-citation");
      add(caveat, node("summary", null, "从化使用禁例"));
      for (const item of conghua.caveats) {
        const refs = (item.citations || []).map((citation) => citation.citation).join("；");
        add(caveat, node("p", null, item.text + (refs ? `（参 ${refs}）` : "")));
      }
      panel.append(caveat);
    }
    return panel;
  }

  function renderBingyao(reading) {
    const bingyao = reading.bingyao;
    if (!bingyao || !bingyao.available) return null;
    const strength = reading.strength || {};
    const pct = (value) => `${Math.round((value || 0) * 100)}%`;
    const facts = strength.facts || {};
    const panel = node("section", "subpanel reading-panel bingyao-panel");
    panel.append(node("h4", null, "病药提示"));
    const strengthLine = [
      `日主${strength.verdict || "未判"}`,
      `扶助 ${pct(strength.support_ratio)}`,
      facts.deling ? "得令" : "失令",
      (facts.roots || []).length ? "有根" : "无根",
      `透干帮身 ${(facts.helpers || []).length} 位`,
    ].join(" · ");
    panel.append(node("p", "reading-strength", strengthLine));

    if (!bingyao.applicable) {
      panel.append(node("p", "reading-basis", bingyao.reason || "本盘暂不立病药。"));
    } else {
      const disease = bingyao.disease || {};
      const block = node("div", "reading-item primary");
      const head = node("div", "reading-item-head");
      add(head, node("b", null, `病：${disease.label || ""}`),
        node("span", null, `${disease.group} ${pct(disease.share)}`));
      add(block, head);
      for (const med of bingyao.medicines || []) {
        const row = node("div", "reading-med");
        const medHead = node("div", "reading-med-head");
        add(medHead, node("b", null, `药：${med.label}（${med.direction}）`),
          node("span", null, med.status));
        add(row, medHead, node("p", "reading-basis", med.basis));
        if ((med.visible || []).length) {
          add(row, node("p", "reading-med-stems",
            "透干：" + med.visible.map((v) => `${v.stem}（${v.position}）`).join("、")));
        }
        if ((med.hidden || []).length) {
          add(row, node("p", "reading-med-stems",
            "藏支：" + med.hidden.map((h) => `${h.stem}（${h.branch}·${h.role}）`).join("、")));
        }
        add(block, row);
      }
      panel.append(block);
      if (bingyao.basis) panel.append(node("p", "reading-basis", bingyao.basis));
      if ((bingyao.citations || []).length) {
        const cite = node("details", "reading-citation");
        add(cite, node("summary", null, `查看病药引文（${bingyao.citations.length} 条）`));
        for (const citation of bingyao.citations) {
          add(cite, node("p", null, `${citation.citation}：${citation.quote}`));
        }
        panel.append(cite);
      }
      for (const note of bingyao.notes || []) {
        panel.append(node("p", "reading-basis", note));
      }
    }

    if ((bingyao.caveats || []).length) {
      const caveat = node("details", "reading-citation");
      add(caveat, node("summary", null, "病药使用禁例"));
      for (const item of bingyao.caveats) {
        const refs = (item.citations || []).map((citation) => citation.citation).join("；");
        add(caveat, node("p", null, item.text + (refs ? `（参 ${refs}）` : "")));
      }
      panel.append(caveat);
    }
    return panel;
  }

  function renderTimePanelNotes(result) {
    const panel = node("section", "subpanel");
    panel.append(node("h4", null, "计算说明"));
    const notes = [];
    if (result.normalized_time.true_solar_time_detail) {
      const tst = result.normalized_time.true_solar_time_detail;
      notes.push(["经度基准", tst.standard_meridian_source],
        ["均时差符号", tst.eot_sign_convention], ["均时差算法", tst.eot_algorithm]);
    }
    notes.push(["两条时间线", "日柱/时柱用当地计算时间；年柱/月柱与起运用 UTC+8 比较节气绝对时刻。"],
      ["日柱锚点", result.rules.engine.day_pillar_anchor.note]);
    panel.append(kvList(notes));
    return panel;
  }

  function compareValue(primaryValue, comparisonValue, formatter = (value) => value) {
    const item = node("div");
    const values = node("div", "compare-values");
    const same = primaryValue === comparisonValue;
    add(values, node("b", null, formatter(primaryValue)), node("span", "arrow", same ? "＝" : "→"),
      node("b", null, formatter(comparisonValue)));
    return values;
  }

  function renderComparison(primary, comparison) {
    const card = node("article", "result-card comparison-card");
    const header = node("div", "result-title-row");
    add(header, node("div"), node("span", "badge", "规则对照"));
    header.firstChild.append(node("h3", null, "另一规则的结果"),
      node("p", null, `${formatRuleSet(primary.rules.rule_set_id)} → ${formatRuleSet(comparison.rules.rule_set_id)}`));
    card.append(header);
    const grid = node("div", "compare-grid");
    for (const position of positions) {
      const item = node("div", "compare-item");
      add(item, node("span", null, positionNames[position]), node("strong", null, comparison.pillars[position]),
        compareValue(primary.pillars[position], comparison.pillars[position]));
      grid.append(item);
    }
    card.append(grid);
    const differences = node("div", "candidate-list");
    for (const key of ruleKeys) {
      if (primary.rules[key] !== comparison.rules[key]) {
        differences.append(node("div", "candidate-item", `${formatRuleKey(key)}：${primary.rules.labels[key]} → ${comparison.rules.labels[key]}`));
      }
    }
    if (primary.luck && comparison.luck) {
      differences.append(node("div", "candidate-item",
        `大运：${primary.luck.direction} / ${primary.luck.start_time_beijing} → `
        + `${comparison.luck.direction} / ${comparison.luck.start_time_beijing}`));
    }
    card.append(node("h4", "hidden-title", "规则与起运差异"), differences);
    card.append(node("p", "field-hint", "对照盘完整数据请用上方下载按钮导出。"));
    return card;
  }

  function updateExport() {
    const data = { primary: state.primary, comparison: state.comparison || undefined };
    byId("download-json").onclick = () => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = node("a");
      link.href = url;
      link.download = `四柱排盘_${state.primary.pillars["年"]}${state.primary.pillars["月"]}${state.primary.pillars["日"]}.数据`;
      document.body.append(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    };
    byId("copy-json").onclick = async () => {
      const text = JSON.stringify(data, null, 2);
      try {
        await navigator.clipboard.writeText(text);
        byId("copy-json").textContent = "已复制";
      } catch {
        const textarea = node("textarea");
        textarea.value = text;
        textarea.style.position = "fixed";
        textarea.style.opacity = "0";
        document.body.append(textarea);
        textarea.select();
        document.execCommand("copy");
        textarea.remove();
        byId("copy-json").textContent = "已复制";
      }
      setTimeout(() => { byId("copy-json").textContent = "复制数据"; }, 1800);
    };
  }

  async function handleSubmit(event) {
    event.preventDefault();
    clearError();
    const typedCity = byId("city-name").value.trim();
    if (typedCity && (!byId("latitude").value || !byId("longitude").value)) {
      if (!fillCity(typedCity, false)) {
        const hits = countCityMatches(typedCity);
        if (hits > 1) {
          showError(`“${typedCity}”有 ${hits} 个同名或相近地点，请从下拉列表选定具体一项。`);
          return;
        }
      }
    }
    const payload = buildPayload();
    const lat = payload.birth.location.latitude;
    const lon = payload.birth.location.longitude;
    if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) {
      showError("纬度须在 ±90 之间，经度须在 ±180 之间。");
      return;
    }
    setStatus("正在计算…", true);
    try {
      const comparisonPayload = structuredClone(payload);
      comparisonPayload.rules = {
        rule_set_id: payload.rules.rule_set_id === "alternative_comparison"
          ? "ziping_reference" : "alternative_comparison",
        overrides: {},
      };
      const jobs = [requestCast(payload)];
      if (byId("compare").checked) jobs.push(requestCast(comparisonPayload));
      const results = await Promise.all(jobs);
      state.payload = payload;
      state.aiInput = null;
      state.interpretation = null;
      state.primary = results[0];
      state.comparison = results[1] || null;
      replace(byId("primary-result"), renderResult(state.primary, "主命盘", true));
      replace(byId("comparison-result"), state.comparison
        ? renderComparison(state.primary, state.comparison) : null);
      byId("results").hidden = false;
      byId("result-title").textContent = `${payload.birth.location.name} · ${state.primary.pillars["年"]}年`;
      updateExport();
      setStatus(state.comparison ? "主盘与对照盘已完成" : "排盘完成");
      byId("results").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      showError(errorText(error));
      setStatus("等待修正输入");
    } finally {
      byId("cast-button").disabled = false;
    }
  }

  function loadExample() {
    byId("birth-date").value = "1990-02-04";
    byId("birth-time").value = "23:30:00";
    byId("gender").value = "male";
    document.querySelector('input[name="calendar"][value="gregorian"]').checked = true;
    byId("leap-month").checked = false;
    byId("leap-month").closest(".lunar-only").hidden = true;
    fillCity("上海", false);
    applyRuleSet("ziping_reference");
    byId("compare").checked = false;
    setStatus("示例已载入，点击开始排盘");
  }

  // ---------- 古籍检索（检索层 08_检索库） ----------
  function loreStatus(message, busy = false) {
    const el = byId("lore-status");
    el.textContent = zhText(message);
    el.classList.toggle("busy", busy);
  }

  function hitCard(hit) {
    const card = node("article", "lore-hit");
    const cite = node("div", "lore-cite");
    const chapter = [hit.volume, hit.chapter].filter(Boolean).join("·");
    const loc = hit.line_end !== hit.line_start
      ? `第${hit.line_start}–${hit.line_end}行` : `第${hit.line_start}行`;
    add(cite, node("span", "lore-book", `《${hit.book}》`));
    if (chapter) add(cite, node("span", "lore-chapter", `·${chapter}`));
    if (hit.segment && hit.segment !== "正文") add(cite, node("span", "lore-seg", `（${hit.segment}）`));
    add(cite, node("span", "lore-loc", `·${loc}`));
    if (hit.role_label) add(cite, node("span", "lore-role", hit.role_label));
    add(card, cite);
    const meta = [
      (hit.school_labels || []).join("／"),
      `短语命中 ${hit.phrase_hits}`,
      hit.variants ? `同族另有 ${hit.variants} 本` : "",
    ].filter(Boolean).join("　");
    if (meta) add(card, node("p", "lore-meta",
      byId("lore-simplified").checked ? `简体转写　${meta}` : meta));
    const raw = byId("lore-simplified").checked ? (hit.text_sim || hit.text) : hit.text;
    const text = (raw || "").trim();
    if (text.length > 170) {
      add(card, node("p", "lore-text", `${text.slice(0, 170)}……`));
      const details = node("details", "lore-details");
      add(details, node("summary", null, "展开全文"), node("p", null, text));
      add(card, details);
    } else {
      add(card, node("p", "lore-text", text));
    }
    const collation = hit.variant_collation;
    if (collation && collation.available) {
      const details = node("details", "variant-collation");
      details.append(node("summary", null, `同源逐字异文 · ${collation.variant_count} 本`));
      details.append(node("p", "field-hint", collation.note || ""));
      for (const variant of collation.variants || []) {
        const block = node("div", "variant-block");
        block.append(node("strong", null,
          `《${variant.book}》 · 相似度 ${Math.round((variant.similarity || 0) * 100)}% · 差异 ${variant.change_count || 0} 处`));
        block.append(node("p", "field-hint", `L${variant.line_start}-${variant.line_end} · ${variant.role_label || variant.role || ""}`));
        const table = node("table", "data-table variant-table");
        table.append(simpleTableHeaders(["类型", "首选本", "对校本"]));
        const body = node("tbody");
        for (const change of (variant.changes || []).slice(0, 30)) {
          const tr = node("tr");
          [change.op, change.base || "∅", change.variant || "∅"].forEach((value) => {
            const td = node("td");
            td.textContent = String(value);
            tr.append(td);
          });
          body.append(tr);
        }
        table.append(body);
        block.append(scrollWrap(table));
        details.append(block);
      }
      card.append(details);
    }
    return card;
  }

  function simpleTableHeaders(labels) {
    const head = node("thead");
    const row = node("tr");
    for (const label of labels) row.append(node("th", null, label));
    head.append(row);
    return head;
  }

  function renderLoreContext(ctx) {
    const wrap = node("div", "lore-context");
    const facts = ctx.facts || {};
    add(wrap, node("p", "lore-lede",
      `日主 ${facts.day_master || "-"}　月令 ${facts.month_branch || "-"}（${facts.month_name || ""}）`
      + `　月令本气 ${facts.month_main_god || "-"}　年柱纳音 ${facts.year_nayin || "-"}`));
    for (const group of ctx.groups || []) {
      const block = node("section", "lore-group");
      add(block, node("h3", null, `${group.school_label}　「${group.query}」`));
      if (group.why) add(block, node("p", "lore-why", group.why));
      for (const hit of group.hits || []) add(block, hitCard(hit));
      add(wrap, block);
    }
    if ((ctx.empty_queries || []).length) {
      const block = node("section", "lore-group empty");
      add(block, node("h3", null, "未检到依据的检索式"));
      for (const item of ctx.empty_queries) {
        add(block, node("p", "lore-why", `「${item.query}」：${item.why}`));
      }
      add(wrap, block);
    }
    return wrap;
  }

  async function loadLoreFacets() {
    try {
      const response = await fetch("/api/facets");
      if (!response.ok) return;
      const data = await response.json();
      const select = byId("lore-school");
      for (const school of data.schools || []) {
        const option = node("option", null, school.label);
        option.value = school.id;
        select.append(option);
      }
    } catch {
      /* 检索库缺失时保持“全部流派” */
    }
  }

  function renderSearchResult(data) {
    const wrap = node("div", "lore-context");
    add(wrap, node("p", "lore-lede",
      `「${data.query}」　候选 ${data.candidate_count} 条　分词 ${(data.tokens || []).join(" ")}`));
    if ((data.expansions || []).length) {
      add(wrap, node("p", "field-hint", `补充召回：${data.expansions.join("、")}`));
    }
    if (!data.hits.length) {
      add(wrap, node("p", "lore-why", "没有匹配的条文；可换用书中原词，例如「月令用神」「调候」「纳音」。"));
    }
    for (const hit of data.hits) add(wrap, hitCard(hit));
    replace(byId("lore-results"), wrap);
    const unique = new Set(data.hits.map((hit) => hit.chunk_id)).size;
    loreStatus(`命中 ${data.hits.length} 条（去重 ${unique} 篇）`);
  }

  async function loreSearch(query, school) {
    loreStatus("检索中…", true);
    try {
      const response = await fetch("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ q: query, top: 8, schools: school ? [school] : null,
          include_variant_diff: byId("lore-variant-diff").checked }),
      });
      const data = await response.json();
      if (!response.ok) {
        loreStatus(data.error || "检索失败");
        return;
      }
      state.loreHits = data;
      state.loreContext = null;
      renderSearchResult(data);
    } catch (error) {
      loreStatus(`检索失败：${errorText(error)}`);
    }
  }

  async function loreContext() {
    if (!state.payload) {
      loreStatus("请先完成排盘，再按本盘生成依据");
      return;
    }
    loreStatus("正在按盘面生成检索式…", true);
    try {
      const response = await fetch("/api/context", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(state.payload),
      });
      const data = await response.json();
      if (!response.ok) {
        loreStatus(data.error || "生成失败");
        return;
      }
      state.loreMarkdown = data.markdown || "";
      state.loreContext = data;
      state.loreHits = null;
      replace(byId("lore-results"), renderLoreContext(data));
      const unique = new Set((data.passages || []).map((hit) => hit.chunk_id)).size;
      loreStatus(`已汇总 ${(data.passages || []).length} 条原文（去重 ${unique} 篇），覆盖 ${(data.groups || []).length} 组检索式`);
    } catch (error) {
      loreStatus(`生成失败：${errorText(error)}`);
    }
  }

  async function copyLore() {
    const text = state.loreMarkdown || "尚未生成依据。请先点「按本盘生成依据」。";
    try {
      await navigator.clipboard.writeText(text);
      byId("lore-copy").textContent = "已复制";
    } catch {
      const textarea = node("textarea");
      textarea.value = text;
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.append(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
      byId("lore-copy").textContent = "已复制";
    }
    setTimeout(() => { byId("lore-copy").textContent = "复制上下文"; }, 1800);
  }

  function openLore() {
    byId("lore").hidden = false;
    if (!byId("lore-status").textContent) {
      loreStatus(state.payload ? "可点「按本盘生成依据」，或直接检索条文" : "先完成排盘，再按本盘生成依据");
    }
    byId("lore").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function bindEvents() {
    byId("chart-form").addEventListener("submit", handleSubmit);
    byId("load-example").addEventListener("click", loadExample);
    byId("city-name").addEventListener("change", () => {
      if (!fillCity(byId("city-name").value.trim())) {
        const hits = countCityMatches(byId("city-name").value.trim());
        byId("latitude").value = "";
        byId("longitude").value = "";
        byId("timezone").value = "Asia/Shanghai";
        byId("city-hint").textContent = hits > 1
          ? `有 ${hits} 个同名或相近地点，已清空原坐标；请从下拉列表选定具体一项。`
          : "未匹配内置行政区，已清空原坐标；请手填出生地经度，城市名可保留自定义名称。";
        updateLocationReadout();
      }
    });
    for (const id of ["latitude", "longitude", "city-name"]) byId(id).addEventListener("input", updateLocationReadout);
    byId("rule-set").addEventListener("change", () => applyRuleSet(byId("rule-set").value));
    for (const key of ruleKeys) {
      byId(selectIds[key]).addEventListener("change", () => {
        byId("rule-note").textContent = "高级规则已覆盖规则集默认值；本次结果会回显最终值。";
      });
    }
    document.querySelectorAll('input[name="calendar"]').forEach((radio) => {
      radio.addEventListener("change", () => {
        const lunar = radio.value === "traditional_lunar";
        byId("leap-month").closest(".lunar-only").hidden = !lunar;
      });
    });
    initApiSettings();
    initSessionHistory();
    initCaseBank();
    byId("print-result").addEventListener("click", () => window.print());
    byId("lore-open").addEventListener("click", openLore);
    byId("lore-close").addEventListener("click", () => { byId("lore").hidden = true; });
    byId("lore-context").addEventListener("click", loreContext);
    byId("lore-copy").addEventListener("click", copyLore);
    byId("lore-simplified").addEventListener("change", () => {
      if (state.loreContext) replace(byId("lore-results"), renderLoreContext(state.loreContext));
      else if (state.loreHits) renderSearchResult(state.loreHits);
    });
    byId("lore-variant-diff").addEventListener("change", () => {
      const query = byId("lore-query").value.trim();
      if (query) loreSearch(query, byId("lore-school").value);
    });
    byId("lore-search").addEventListener("submit", (event) => {
      event.preventDefault();
      const query = byId("lore-query").value.trim();
      if (!query) {
        loreStatus("请输入检索词");
        return;
      }
      loreSearch(query, byId("lore-school").value);
    });
  }

  async function init() {
    bindEvents();
    try {
      const response = await fetch("/api/config");
      if (!response.ok) throw new Error("无法读取本地配置");
      initConfig(await response.json());
      setStatus("配置已载入");
      loadLoreFacets();
    } catch (error) {
      showError(`${errorText(error)}。请确认本地排盘服务已启动。`);
      setStatus("配置加载失败");
    }
  }

  // ---------- 人工评分 / 多轮追问 ----------

  function renderRatingControl(sessionId, section) {
    const row = node("div", "rating-row");
    row.append(node("span", "rating-label", "人工评分"));
    const note = node("input", "rating-note");
    note.type = "text";
    note.placeholder = "备注（可选）";
    note.maxLength = 200;
    const status = node("span", "rating-status", "");
    const stars = [];
    for (let score = 1; score <= 5; score++) {
      const btn = node("button", "rating-star", String(score));
      btn.type = "button";
      btn.title = `${score} 分`;
      btn.addEventListener("click", async () => {
        status.textContent = "提交中…";
        try {
          const response = await fetch("/api/rating", {
            method: "POST",
            headers: { "Content-Type": "application/json", "Accept": "application/json" },
            body: JSON.stringify({ session_id: sessionId, section, score, note: note.value.trim() }),
          });
          const data = await response.json();
          if (!response.ok) throw new Error(data.error || "评分失败");
          status.textContent = `已评 ${score} 分 · 本会话均值 ${data.average === null ? "—" : data.average}`;
          stars.forEach((b, i) => b.classList.toggle("active", i < score));
        } catch (error) {
          status.textContent = `评分失败：${error.message}`;
        }
      });
      stars.push(btn);
      row.append(btn);
    }
    row.append(note, status);
    return row;
  }

  function buildFollowupPanel(providerSelect) {
    const panel = node("section", "followup-panel");
    panel.append(node("h5", null, "多轮追问"));
    panel.append(node("p", "field-hint",
      "基于本会话的八段稿与输入包原文；引用必须回查，未回查会标红。会话与评分只存本机用户目录。"));
    const input = node("textarea", "followup-input");
    input.rows = 2;
    input.maxLength = 500;
    input.placeholder = "例如：第 3 段的格局候选为什么不能当定论？";
    const counter = node("span", "char-counter", "0 / 500");
    input.addEventListener("input", () => {
      counter.textContent = `${input.value.length} / ${input.maxLength}`;
      counter.classList.toggle("near-limit", input.value.length >= input.maxLength * 0.85);
    });
    const button = node("button", "button ghost small", "提交追问");
    button.type = "button";
    button.disabled = true;
    const status = node("p", "form-status", "先生成解读，才能追问。");
    status.setAttribute("role", "status");
    const log = node("div", "followup-log");
    const actions = node("div", "ai-input-actions");
    add(actions, button);
    add(panel, input, counter, actions, status, log);
    let sid = null;

    panel.setSession = (id) => {
      sid = id;
      button.disabled = !id;
      status.textContent = id ? "会话已就绪，可继续追问。" : "先生成解读，才能追问。";
      if (!id) replace(log);
    };

    panel.setTurns = (turns) => {
      replace(log);
      for (const turn of turns || []) {
        const item = node("article", "followup-item");
        add(item, node("p", "followup-q", `问：${turn.question || ""}`),
          node("p", "followup-a", turn.answer || ""),
          node("p", "field-hint", `${turn.at || ""} · 已从本机会话恢复`));
        log.append(item);
      }
    };

    button.addEventListener("click", async () => {
      const question = input.value.trim();
      if (!sid) { status.textContent = "请先生成解读。"; return; }
      if (!question) { status.textContent = "请输入追问内容。"; return; }
      button.disabled = true;
      status.textContent = "正在生成追问回答…";
      try {
        const response = await fetch("/api/followup", {
          method: "POST",
          headers: { "Content-Type": "application/json", "Accept": "application/json" },
          body: JSON.stringify({ session_id: sid, question, provider: providerSelect.value }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "追问失败");
        const item = node("article", "followup-item");
        const q = node("p", "followup-q", `问：${question}`);
        const a = node("p", "followup-a", data.answer);
        add(item, q, a);
        const cites = data.citations || [];
        if (cites.length) {
          const box = node("div", "interpret-evidence");
          for (const c of cites) {
            const d = node("details", "interpret-citation");
            d.append(node("summary", null, formatCitation(c.citation || c.chunk_id)));
            const p = node("p");
            p.textContent = c.quote || "（原文见所列章节与行号）";
            d.append(p);
            if (c.supported === false) d.append(node("p", "interpret-unsupported", "未能在输入包回查"));
            box.append(d);
          }
          item.append(box);
        }
        const meta = node("p", "field-hint",
          `${data.is_mock ? "本地结构稿" : "外部模型稿"} · 书证 ${cites.length} 条 · 第 ${data.turns || 1} 轮`);
        item.append(meta);
        log.append(item);
        state.followups.push({ question, answer: data.answer });
        input.value = "";
        status.textContent = "已回复。可继续追问，历史只保存在本机。";
      } catch (error) {
        status.textContent = `追问失败：${error.message}`;
      } finally {
        button.disabled = !sid;
      }
    });
    panel.restore = (inputData, interpretationData, turns) => {
      if (inputData) show(inputData);
      current = inputData || current;
      state.aiInput = current;
      if (interpretationData) {
        state.interpretation = interpretationData;
        state.sessionId = interpretationData.session_id || null;
        replace(interpretOutput, renderInterpretation(interpretationData));
        followupPanel.setSession(state.sessionId);
        followupPanel.setTurns(turns || []);
        interpretStatus.textContent = "已恢复本机会话，可继续追问。";
      }
    };
    return panel;
  }

  // ---------- 判断层补细 ----------

  function scrollWrap(table) {
    const wrap = node("div", "table-scroll");
    wrap.append(table);
    return wrap;
  }

  function citationBox(items) {
    const box = node("div", "interpret-evidence");
    for (const c of items || []) {
      const d = node("details", "interpret-citation");
      d.append(node("summary", null, formatCitation(c.citation || c.chunk_id)));
      const p = node("p");
      p.textContent = c.quote || "（原文见所列章节与行号）";
      d.append(p);
      box.append(d);
    }
    return box;
  }

  function renderJudgement(result) {
    const j = result.derived && result.derived.reading && result.derived.reading.judgement;
    if (!j || !j.available) return null;
    const panel = node("section", "subpanel reading-panel judgement-panel");
    panel.append(node("h4", null, "判断层补细：岁运引动 · 位置轻重 · 合化成败"));
    panel.append(node("p", "reading-lede",
      "保留原始规则命中，并在下方给出当前规则集的自动最终裁定。"));

    const final = result.derived.reading.adjudication || {};
    if (final.available) {
      const block = node("details", "judgement-block adjudication-block");
      block.open = true;
      const pattern = final.pattern || {};
      const systems = final.system_priority || {};
      const rescue = final.rescue || {};
      const medicine = final.medicine || {};
      const hehuaFinal = final.hehua || {};
      block.append(node("summary", null, "自动最终裁定"));
      block.append(node("p", "field-hint", (final.boundary || {}).note || ""));
      block.append(simpleTable(
        ["项目", "程序裁定", "置信度", "依据"],
        [
          ["格局", pattern.status || "—", pattern.confidence || "—", pattern.basis || "—"],
          ["救应", rescue.label || "—", rescue.confidence || "—", rescue.reason || "—"],
          ["取用优先", systems.selected_name || "无可选体系",
            systems.confidence || "—",
            `取 ${((systems.selected_stems || []).join("、") || "—")}；体系冲突 ${systems.conflict_count || 0} 条`],
          ["病药", medicine.label || medicine.status || "—", medicine.confidence || "—",
            medicine.reason || "—"],
          ["合化", hehuaFinal.overall || "—", hehuaFinal.confidence || "—",
            hehuaFinal.convention || "—"],
        ]));
      panel.append(block);
    }

    const activation = j.activation || {};
    const act = node("details", "judgement-block");
    act.open = true;
    act.append(node("summary", null, `岁运引动 · ${activation.count || 0} 条`));
    act.append(node("p", "field-hint", activation.convention || ""));
    const rows = (activation.items || []).slice(0, 20);
    if (rows.length) {
      const table = node("table", "data-table judgement-table");
      const head = node("thead");
      const hr = node("tr");
      for (const label of ["层级", "干支", "关系", "涉及", "说明"]) hr.append(node("th", null, label));
      head.append(hr);
      table.append(head);
      const body = node("tbody");
      for (const item of rows) {
        const tr = node("tr");
        const ref = item.ref || {};
        const refText = item.level === "大运" ? `第 ${ref.step} 步` :
          (item.level === "流年" ? `${ref.year} 年` : `${ref.year} 年 × ${ref.luck || "—"}`);
        const values = [refText, item.ganzhi, item.relation,
          (item.positions || []).join("、"), item.effect];
        for (const value of values) {
          const td = node("td");
          td.textContent = String(value || "—");
          tr.append(td);
        }
        body.append(tr);
      }
      table.append(body);
      act.append(scrollWrap(table));
      if ((activation.items || []).length > rows.length) {
        act.append(node("p", "field-hint", `仅显示前 ${rows.length} 条，共 ${activation.items.length} 条；完整数据请下载。`));
      }
      if ((activation.citations || []).length) act.append(citationBox(activation.citations));
    } else {
      act.append(node("p", "field-hint", "本盘未命中触及月令或格局用神的岁运关系。"));
    }
    act.append(node("p", "field-hint", activation.note || ""));
    panel.append(act);

    const position = j.position || {};
    const pos = node("details", "judgement-block");
    pos.append(node("summary", null, `位置轻重 · ${position.count || 0} 条`));
    pos.append(node("p", "field-hint", position.convention || ""));
    for (const item of position.items || []) {
      const block = node("div", "reading-item");
      const head = node("div", "reading-item-head");
      add(head, node("strong", null, `${item.aspect} · ${item.weight || "—"}`),
        node("span", "badge", (item.positions || []).join("、") || "—"));
      block.append(head);
      const obs = node("p"); obs.textContent = item.observation || "";
      const why = node("p", "field-hint", item.reason || "");
      add(block, obs, why);
      if ((item.citations || []).length) block.append(citationBox(item.citations));
      pos.append(block);
    }
    pos.append(node("p", "field-hint", position.note || ""));
    panel.append(pos);

    const hehua = j.hehua || {};
    const hh = node("details", "judgement-block");
    hh.append(node("summary", null, `合化成败 · ${hehua.count || 0} 条`));
    hh.append(node("p", "field-hint", hehua.convention || ""));
    if (!(hehua.items || []).length) {
      hh.append(node("p", "field-hint", "本盘原局未见天干五合。"));
    }
    for (const item of hehua.items || []) {
      const block = node("div", "reading-item");
      const head = node("div", "reading-item-head");
      add(head, node("strong", null, `${item.pair} 合化${item.element}`),
        node("span", "badge", item.verdict));
      block.append(head);
      const why = node("p"); why.textContent = item.reason || "";
      const cond = item.conditions || {};
      const detail = node("p", "field-hint",
        `月令得时：${cond.month_supports ? "是" : "否"}；化神透干：${(cond.visible_stems || []).join("、") || "无"}；` +
        `争合：${(cond.jealous_stems || []).join("、") || "无"}；伤化：${(cond.harm_stems || []).join("、") || "无"}`);
      add(block, why, detail);
      if ((item.citations || []).length) block.append(citationBox(item.citations));
      hh.append(block);
    }
    hh.append(node("p", "field-hint", hehua.note || ""));
    panel.append(hh);
    for (const note of j.notes || []) panel.append(node("p", "field-hint", note));
    return panel;
  }

  // ---------- 复核层（结构登记，非断语） ----------

  function renderReview(result) {
    const rv = result.derived && result.derived.reading && result.derived.reading.review;
    if (!rv || !rv.available) return null;
    const panel = node("section", "subpanel reading-panel review-panel");
    panel.append(node("h4", null, "复核层：六亲星 · 喜忌并列 · 药得力 · 救应得力 · 引动优先级"));
    panel.append(node("p", "reading-lede",
      rv.convention || "结构登记与自动裁定并列展示；不同流派冲突仍保留。"));

    const kin = rv.kin || {};
    const kinBlock = node("details", "judgement-block");
    kinBlock.open = true;
    const genderWord = kin.gender === "female" ? "女命" : kin.gender === "male" ? "男命" : "性别未指定";
    kinBlock.append(node("summary", null, `六亲星配属 · ${genderWord}（三套口径并列）`));
    if (kin.available) {
      const rows = [];
      for (const v of kin.variants || []) for (const r of v.roles || []) {
        rows.push([v.name, r.role, (r.stems || []).join("、"), r.grade,
          r.share != null ? Math.round(r.share * 100) + "%" : "—"]);
      }
      kinBlock.append(simpleTable(["口径", "六亲", "天干", "透藏", "占比"], rows));
    } else {
      kinBlock.append(node("p", "field-hint", kin.reason || "性别未指定，不猜配六亲。"));
    }
    panel.append(kinBlock);

    const pref = rv.preference || {};
    const prefBlock = node("details", "judgement-block");
    prefBlock.append(node("summary", null,
      `取用体系并列 · ${(pref.systems || []).length} 套（冲突 ${pref.conflict_count || 0}）`));
    prefBlock.append(simpleTable(["体系", "取用干", "忌干"],
      (pref.systems || []).map(s => [s.name, (s.take_stems || []).join("、") || "—",
        (s.avoid_stems || []).join("、") || "—"])));
    if ((pref.conflicts || []).length) {
      prefBlock.append(node("p", "field-hint", "交叉冲突（两说并列，不合并）："));
      const ul = node("ul", "conflict-list");
      for (const c of pref.conflicts) ul.append(node("li", null, c.detail || ""));
      prefBlock.append(ul);
    }
    prefBlock.append(node("p", "field-hint", pref.same_name_note || ""));
    panel.append(prefBlock);

    const med = rv.medicine || {};
    const medBlock = node("details", "judgement-block");
    medBlock.append(node("summary", null, `药得力登记 · ${med.overall || med.reason || "病药不立"}`));
    if (med.available && (med.items || []).length) {
      medBlock.append(simpleTable(["药", "原局", "被合", "被冲刑", "岁运带来"],
        med.items.map(m => [m.label || m.god, m.status || "—",
          (m.combined || []).map(x => x.type).join("、") || "无",
          (m.disturbed || []).map(x => x.type).join("、") || "无",
          m.suiyun_total ? `${m.suiyun_total} 处` : "未见"])));
      medBlock.append(node("p", "field-hint",
        "「药名对上」不等于「药已得力」；是否得力须看成败救应、位置轻重，本层只登记位置关系。"));
    } else {
      medBlock.append(node("p", "field-hint", med.reason || ""));
    }
    panel.append(medBlock);

    const res = rv.rescue || {};
    const resBlock = node("details", "judgement-block");
    resBlock.append(node("summary", null,
      `救应得力程度 · ${res.overall || "—"}（${res.pattern || "—"} ${res.pattern_status || ""}）`));
    if (res.available && (res.items || []).length) {
      resBlock.append(simpleTable(["救应条", "类型", "救应神", "得力分级", "依据"],
        res.items.map(it => [it.label || it.rule, it.kind || "—",
          (it.gods || []).join("、") || "合／会合", it.grade || "—", it.reason || ""])));
    } else {
      resBlock.append(node("p", "field-hint", res.overall || "未命中救应条。"));
    }
    resBlock.append(node("p", "field-hint", res.convention || ""));
    panel.append(resBlock);

    const act = rv.activation_review || {};
    const actBlock = node("details", "judgement-block");
    actBlock.append(node("summary", null, `岁运引动复核优先级 · ${act.total || 0} 条（非应期）`));
    if ((act.items || []).length) {
      actBlock.append(simpleTable(["优先级", "干支", "关系", "触及", "复核理由"],
        act.items.map(a => ["P" + a.priority, a.ganzhi, a.relation,
          (a.positions || []).join("、"), a.priority_reason || ""])));
    } else {
      actBlock.append(node("p", "field-hint", "无引动登记。"));
    }
    actBlock.append(node("p", "field-hint", act.convention || ""));
    panel.append(actBlock);

    for (const note of rv.notes || []) panel.append(node("p", "field-hint", note));
    return panel;
  }

  // ---------- 断语层（解释层推论，非事实） ----------

  function verdictRule(r, hit) {
    const block = node("div", "reading-item verdict-rule" + (hit ? "" : " verdict-rule-miss"));
    const head = node("div", "reading-item-head");
    const tone = r.tone || "";
    const toneCls = tone.indexOf("不利") >= 0 ? "badge badge-bad"
      : tone.indexOf("有利") >= 0 ? "badge badge-good" : "badge";
    add(head, node("code", null, r.id || ""), node("span", toneCls, tone),
      node("span", "muted", `${r.topic || ""}${r.school ? " · " + r.school : ""}`));
    block.append(head);
    const p = node("p");
    p.textContent = r.claim || "";
    block.append(p);
    if (hit && (r.citations || []).length) block.append(citationBox(r.citations));
    if ((r.duanyu || []).length) {
      const dy = node("details", "reading-citation");
      add(dy, node("summary", null, `语料出处（断语库）· ${r.duanyu.length}`));
      for (const d of r.duanyu) {
        add(dy, node("p", null, `${d.id}　${d.text || ""}　——${d.source || ""}`));
      }
      block.append(dy);
    }
    return block;
  }

  function renderVerdict(result) {
    const v = result.derived && result.derived.reading && result.derived.reading.verdict;
    if (!v || !v.enabled) return null;
    const panel = node("section", "subpanel reading-panel verdict-panel");
    panel.append(node("h4", null, "断语层：古籍规则推论（非事实）"));
    if (!v.available) {
      panel.append(node("p", "field-hint", v.reason || "断语层不可用。"));
      return panel;
    }
    panel.append(node("p", "reading-lede", v.scope || ""));
    panel.append(node("p", "field-hint",
      `口径 ${v.adopted_variant || ""} · ${v.gender_ruleset === "female" ? "女命（官杀为夫）" : "男命（财为妻）"}`
      + ` · 版本 ${v.version || ""} · 非事实、不可证伪、不作现实决策依据`));
    const dy = v.duanyu;
    if (dy && dy.available) {
      panel.append(node("p", "field-hint",
        `语料出处：09_断语库 v${dy.version || "?"}（${dy.entry_count || 0} 条，关联规则 ${dy.linked_rules || 0} 条）`
        + " · 不采信条目不进入输出，待核条目只列书名"));
    } else if (dy && dy.reason) {
      panel.append(node("p", "field-hint", dy.reason));
    }

    const concl = node("div", "verdict-conclusions");
    const k = node("p");
    k.append(node("strong", null, "婚姻／六亲："), document.createTextNode(v.kin_conclusion || ""));
    const f = node("p");
    f.append(node("strong", null, "岁运趋势："), document.createTextNode(v.fortune_conclusion || ""));
    add(concl, k, f);
    panel.append(concl);

    const topics = node("details", "judgement-block");
    topics.open = true;
    topics.append(node("summary", null, `各主题推论 · ${(v.topics || []).length}`));
    const tlist = node("div", "verdict-topics");
    for (const t of v.topics || []) {
      const item = node("div", "verdict-topic");
      const head = node("div", "verdict-topic-head");
      add(head, node("strong", null, t.topic), node("span", "badge", `${t.count || 0} 条`));
      item.append(head);
      const p = node("p");
      p.textContent = t.conclusion || "";
      item.append(p);
      tlist.append(item);
    }
    topics.append(tlist);
    panel.append(topics);

    const timing = v.timing || {};
    const tblock = node("details", "judgement-block");
    tblock.open = true;
    tblock.append(node("summary", null,
      `应期候补 · ${timing.count || 0} 年${timing.month_count ? ` ＋ ${timing.month_count} 月` : ""}${timing.day_count ? ` ＋ ${timing.day_count} 日` : ""}（非预测）`));
    tblock.append(node("p", "field-hint", timing.conclusion || ""));
    if ((timing.candidates || []).length) {
      tblock.append(simpleTable(["年份", "干支", "大运", "关系", "触及", "优先级"],
        timing.candidates.map(c => [c.year, c.ganzhi, c.luck || "—", c.relation,
          (c.positions || []).join("、"), "P" + c.priority])));
    }
    if ((timing.months || []).length) {
      tblock.append(node("p", "field-hint", "流月复核窗口："));
      tblock.append(simpleTable(["干支", "起止", "关系", "成员"],
        timing.months.map(m => [m.ganzhi, `${m.start_date}~${m.end_date}`, m.relation, m.members])));
    }
    if ((timing.days || []).length) {
      tblock.append(node("p", "field-hint",
        "流日复核窗口（最高粒度，只登记冲刑引动，不作日级事件预测）："));
      tblock.append(simpleTable(["日期", "干支", "十神", "关系", "成员"],
        timing.days.map(d => [d.date, d.ganzhi, d.ten_star || "—", d.relation, d.members])));
    }
    panel.append(tblock);

    const matched = node("details", "judgement-block");
    matched.append(node("summary", null, `命中条文 · ${(v.matched || []).length}（含不采信登记）`));
    for (const r of v.matched || []) matched.append(verdictRule(r, true));
    panel.append(matched);

    const missed = node("details", "judgement-block");
    missed.append(node("summary", null, `未命中条文 · ${(v.not_matched || []).length}（登记防套公式）`));
    for (const r of v.not_matched || []) missed.append(verdictRule(r, false));
    panel.append(missed);

    panel.append(node("p", "field-hint",
      "边界：非事实、不可证伪、不作现实决策依据；健康非医学诊断、性情非心理评估；含价值评判的字眼不采信。"));
    return panel;
  }

  // ---------- 细时间粒度 ----------

  function simpleTable(headers, rows) {
    const table = node("table", "data-table fine-table");
    const head = node("thead");
    const hr = node("tr");
    for (const label of headers) hr.append(node("th", null, label));
    head.append(hr);
    table.append(head);
    const body = node("tbody");
    for (const row of rows) {
      const tr = node("tr");
      for (const value of row) {
        const td = node("td");
        td.textContent = String(value === undefined || value === null ? "—" : value);
        tr.append(td);
      }
      body.append(tr);
    }
    table.append(body);
    return scrollWrap(table);
  }

  function renderTimeline(result) {
    const t = result.timeline;
    if (!t || !Object.values(t.enabled || {}).some(Boolean)) return null;
    const panel = node("section", "subpanel timeline-panel");
    panel.append(node("h4", null, "细时间粒度：小运 · 流月 · 流日"));
    panel.append(node("p", "reading-lede",
      "只列干支、十神与起止时间，不判吉凶；各家起法有异，口径见各表说明。"));

    const xy = t.xiaoyun || {};
    if (t.enabled.xiaoyun) {
      const block = node("details", "judgement-block");
      block.open = true;
      block.append(node("summary", null, `小运 · ${xy.available ? xy.count + " 步" : "不可用"}`));
      if (xy.available) {
        block.append(node("p", "field-hint", `${xy.convention} 当前 ${xy.direction}，起运虚岁 ${xy.start_age}。`));
        block.append(simpleTable(["虚岁", "干支", "十神", "纳音", "起始日", "结束日"],
          (xy.rows || []).map(r => [r.age, r.ganzhi, r.ten_star, r.nayin, r.start_date, r.end_date])));
        block.append(node("p", "field-hint", xy.note || ""));
      } else {
        block.append(node("p", "field-hint", xy.reason || "未启用"));
      }
      panel.append(block);
    }

    const ly = t.liuyue || {};
    if (t.enabled.liuyue) {
      const block = node("details", "judgement-block");
      block.append(node("summary", null, `流月 · ${ly.available ? ly.count + " 月" : "不可用"}`));
      if (ly.available) {
        block.append(node("p", "field-hint",
          `${ly.convention} 年界 ${ly.boundary_label}；${ly.note || ""}`));
        block.append(simpleTable(["序", "节", "干支", "十神", "起始日", "结束日", "与原局关系"],
          (ly.rows || []).map(r => [r.index, r.term, r.ganzhi, r.ten_star,
            r.start_date, r.end_date, (r.relations || []).map(x => x.type).join("、") || "—"])));
      } else {
        block.append(node("p", "field-hint", ly.reason || "未启用"));
      }
      panel.append(block);
    }

    const lr = t.liuri || {};
    if (t.enabled.liuri) {
      const block = node("details", "judgement-block");
      block.append(node("summary", null, `流日 · ${lr.available ? lr.count + " 天" : "不可用"}`));
      if (lr.available) {
        block.append(node("p", "field-hint",
          `${lr.convention} 日界 ${lr.day_boundary}，时区 ${lr.timezone || "—"}；${lr.note || ""}`));
        block.append(simpleTable(["日期", "干支", "十神", "纳音", "所属流年", "起始时刻"],
          (lr.rows || []).slice(0, 60).map(r => [r.date, r.ganzhi, r.ten_star,
            r.nayin, r.year_ganzhi, r.start_time_local])));
      } else {
        block.append(node("p", "field-hint", lr.reason || "未启用"));
      }
      panel.append(block);
    }
    panel.append(node("p", "field-hint", t.note || ""));
    return panel;
  }

  // ---------- API 接口设置 ----------

  function initApiSettings() {
    const status = byId("api-status");
    const detail = byId("api-detail");
    const badge = byId("api-state");
    const storage = byId("api-storage");
    const base = byId("api-base-url");
    const model = byId("api-model");
    const key = byId("api-key");
    const timeout = byId("api-timeout");
    const jsonHeaders = { "Content-Type": "application/json", "Accept": "application/json" };

    const setStatus = (text, busy) => {
      status.textContent = text;
      status.classList.toggle("busy", !!busy);
    };
    const collect = () => ({
      base_url: base.value.trim(), model: model.value.trim(),
      api_key: key.value.trim(), timeout: Number(timeout.value) || 30,
    });

    async function refresh() {
      try {
        const response = await fetch("/api/model-config");
        const cfg = await response.json();
        state.modelConfig = cfg;
        base.value = cfg.base_url || "";
        model.value = cfg.model || "";
        key.value = "";
        key.placeholder = cfg.api_key_masked
          ? `已保存 ${cfg.api_key_masked}（留空沿用）` : "留空则沿用已保存的密钥";
        storage.textContent = cfg.storage_path || "—";
        badge.textContent = cfg.configured
          ? (cfg.source === "env" ? "已配置（环境变量）" : "已配置（本机）") : "未配置";
        detail.textContent = cfg.configured
          ? `当前：${cfg.base_url} · ${cfg.model} · ${cfg.api_key_masked}`
          : "未配置凭据时，解释器选「自动」会退回本地结构稿，不会发起外部请求。";
      } catch (error) {
        badge.textContent = "读取失败";
        detail.textContent = `无法读取本机配置：${error.message}`;
      }
    }

    async function call(path, body, okText) {
      setStatus("处理中…", true);
      try {
        const response = await fetch(path, {
          method: "POST", headers: jsonHeaders, body: JSON.stringify(body),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "请求失败");
        await refresh();
        setStatus(okText);
        return data;
      } catch (error) {
        setStatus(`失败：${error.message}`);
        return null;
      }
    }

    byId("api-save").addEventListener("click", () =>
      call("/api/model-config", collect(), "已保存到本机用户目录。"));

    byId("api-test").addEventListener("click", async () => {
      setStatus("正在测试连接…", true);
      try {
        const response = await fetch("/api/model-config/test", {
          method: "POST", headers: jsonHeaders, body: JSON.stringify({ config: collect() }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "测试失败");
        setStatus(data.ok
          ? `连接成功 · 延迟 ${data.latency_ms} ms · ${data.model}`
          : `接口可达但响应异常：${data.detail}`);
      } catch (error) {
        setStatus(`测试失败：${error.message}`);
      }
    });

    byId("api-clear").addEventListener("click", () =>
      call("/api/model-config", { action: "clear" }, "已清除本机凭据；环境变量配置不受影响。"));

    refresh();
  }

  // ---------- 本机会话历史 ----------

  function fillFormFromPayload(payload) {
    const birth = (payload || {}).birth || {};
    const rules = (payload || {}).rules || {};
    const local = String(birth.local_datetime || "");
    if (local.length >= 16) {
      byId("birth-date").value = local.slice(0, 10);
      byId("birth-time").value = local.slice(11, 19) || "00:00:00";
    }
    const calendar = birth.calendar === "traditional_lunar" ? "traditional_lunar" : "gregorian";
    const radio = document.querySelector(`input[name="calendar"][value="${calendar}"]`);
    if (radio) radio.checked = true;
    byId("leap-month").checked = Boolean(birth.is_leap_month);
    byId("leap-month").closest(".lunar-only").hidden = calendar !== "traditional_lunar";
    byId("gender").value = birth.gender || "unknown";
    byId("timezone").value = birth.timezone || "Asia/Shanghai";
    const location = birth.location || {};
    byId("city-name").value = location.name || "";
    byId("latitude").value = location.latitude ?? "";
    byId("longitude").value = location.longitude ?? "";
    const ruleSet = typeof rules === "string" ? rules : (rules.rule_set_id || "ziping_reference");
    applyRuleSet(ruleSet);
    for (const key of ruleKeys) {
      const value = typeof rules === "object" && rules.overrides ? rules.overrides[key] : null;
      if (value && byId(selectIds[key])) byId(selectIds[key]).value = value;
    }
    const liunian = payload.liunian || {};
    byId("liunian-start").value = liunian.start_year || "";
    byId("liunian-end").value = liunian.end_year || "";
    const fine = payload.fine_time || {};
    byId("fine-xiaoyun").checked = Boolean(fine.xiaoyun);
    byId("fine-liuyue").checked = Boolean(fine.liuyue);
    byId("fine-liuri").checked = Boolean(fine.liuri);
    if (fine.liuyue) {
      byId("liuyue-year").value = fine.liuyue.year || "";
      byId("liuyue-months").value = fine.liuyue.months || 12;
    }
    if (fine.liuri) {
      byId("liuri-start").value = fine.liuri.start_date || "";
      byId("liuri-days").value = fine.liuri.days || 30;
    }
    byId("verdict-enabled").checked = Boolean((payload.verdict || {}).enabled);
    updateLocationReadout();
  }

  function renderSessionList(data) {
    const list = byId("sessions-list");
    replace(list);
    const items = data.items || [];
    if (!items.length) {
      list.append(node("p", "field-hint", "还没有已保存的本机会话。生成八段解读后会自动保存。"));
      return;
    }
    for (const item of items) {
      const row = node("article", "session-row");
      const info = node("div", "session-row-info");
      add(info, node("strong", null, item.label || item.session_id),
        node("span", "field-hint", `${item.updated_at || item.created_at || ""} · 追问 ${item.turns || 0} 轮 · 评分 ${item.ratings || 0} 条`));
      const actions = node("div", "session-row-actions");
      const restore = node("button", "button ghost small", "恢复");
      restore.type = "button";
      restore.addEventListener("click", () => restoreSession(item.session_id));
      const remove = node("button", "button ghost small", "删除");
      remove.type = "button";
      remove.addEventListener("click", () => deleteSession(item.session_id));
      add(actions, restore, remove);
      add(row, info, actions);
      list.append(row);
    }
  }

  async function refreshSessions(message = "") {
    const status = byId("sessions-status");
    if (message) status.textContent = message;
    try {
      const response = await fetch("/api/sessions");
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "读取会话失败");
      renderSessionList(data);
      status.textContent = `${data.count || 0} 个本机会话`;
    } catch (error) {
      status.textContent = `读取会话失败：${errorText(error)}`;
    }
  }

  async function restoreSession(sessionId) {
    const status = byId("sessions-status");
    status.textContent = "正在恢复会话…";
    try {
      const response = await fetch(`/api/session?id=${encodeURIComponent(sessionId)}&full=1`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "恢复失败");
      if (!data.chart_result || !data.payload) throw new Error("该会话缺少可恢复的排盘快照，请重新生成解读");
      fillFormFromPayload(data.payload);
      state.payload = data.payload;
      state.primary = data.chart_result;
      state.comparison = null;
      state.aiInput = data.ai_input || null;
      state.interpretation = data.interpretation || null;
      state.sessionId = data.session_id;
      state.followups = data.turns || [];
      replace(byId("primary-result"), renderResult(state.primary, "已恢复主命盘", true));
      replace(byId("comparison-result"));
      byId("results").hidden = false;
      byId("result-title").textContent = `${data.payload.birth.location.name} · ${state.primary.pillars["年"]}年`;
      updateExport();
      const aiPanel = byId("primary-result").querySelector("[data-ai-input='true']");
      if (aiPanel && typeof aiPanel.restore === "function") {
        aiPanel.restore(data.ai_input, data.interpretation, data.turns || []);
      }
      status.textContent = "会话已恢复，可继续追问或重新排盘。";
      byId("results").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
      status.textContent = `恢复失败：${errorText(error)}`;
    }
  }

  async function deleteSession(sessionId) {
    const status = byId("sessions-status");
    try {
      const response = await fetch("/api/session-delete", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "删除失败");
      if (state.sessionId === sessionId) state.sessionId = null;
      renderSessionList(data);
      status.textContent = "会话已删除。";
    } catch (error) {
      status.textContent = `删除失败：${errorText(error)}`;
    }
  }

  function initSessionHistory() {
    byId("sessions-refresh").addEventListener("click", () => refreshSessions());
    byId("sessions-clear").addEventListener("click", async () => {
      const status = byId("sessions-status");
      status.textContent = "正在清空会话…";
      try {
        const response = await fetch("/api/session-clear", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({}),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "清空失败");
        if (state.sessionId) state.sessionId = null;
        renderSessionList(data);
        status.textContent = "会话历史已清空。";
      } catch (error) {
        status.textContent = `清空失败：${errorText(error)}`;
      }
    });
    refreshSessions();
  }

  // ---------- 命例对照样本库 / 人工评分基准 ----------

  function initCaseBank() {
    const badge = byId("case-bank-badge");
    const summaryBox = byId("case-bank-summary");
    const rubricBox = byId("case-rubric");
    const select = byId("case-sample");
    const filter = byId("case-filter");
    const card = byId("case-sample-card");
    const status = byId("case-status");
    const jsonHeaders = { "Content-Type": "application/json", "Accept": "application/json" };
    let bank = null;

    const setStatus = (text) => { status.textContent = text; };

    function renderSummary() {
      const c = bank.coverage;
      const rs = bank.rating_summary || {};
      const chips = [
        chip(`总命例 ${c.total_cases}`), chip(`入样 ${c.sample_count}`),
        chip(`校勘项 ${c.errata_items} 处 / ${c.errata_cases} 例`),
        chip(`干净 ${c.clean_cases}`), chip(`行号可回查 ${c.source_ref_readable}/${c.sample_count}`),
      ];
      const line = node("p", "field-hint",
        `已评 ${rs.count || 0} 项 / ${rs.rated_samples || 0} 个样本；全库均值 ${rs.average === null || rs.average === undefined ? "—" : rs.average}`);
      replace(summaryBox, node("div", "case-chips", ""), line);
      const box = summaryBox.firstChild;
      for (const item of chips) box.append(item);
    }

    function renderRubric() {
      const table = node("table", "data-table case-table responsive-table");
      const head = node("thead");
      const hr = node("tr");
      for (const label of ["维度", "1 分", "3 分", "5 分"]) hr.append(node("th", null, label));
      head.append(hr);
      table.append(head);
      const body = node("tbody");
      const rubricLabels = ["维度", "1 分", "3 分", "5 分"];
      for (const r of bank.rubric || []) {
        const tr = node("tr");
        [r.name, r.anchors["1"], r.anchors["3"], r.anchors["5"]].forEach((value, i) => {
          const td = node("td");
          td.setAttribute("data-label", rubricLabels[i]);
          td.textContent = String(value || "—");
          tr.append(td);
        });
        body.append(tr);
      }
      table.append(body);
      replace(rubricBox, scrollWrap(table));
    }

    function fillSelect() {
      const mode = filter.value;
      const list = (bank.samples_brief || []).filter((item) =>
        mode === "all" || (mode === "errata" ? item.status === "已知校勘项" : item.status === "干净"));
      replace(select);
      for (const item of list) {
        const opt = node("option", null,
          `${item.id} · ${item.status}${item.errata_count ? `（${item.errata_count} 处）` : ""}`);
        opt.value = item.id;
        select.append(opt);
      }
      if (list.length) loadSample(list[0].id);
      else replace(card, node("p", "field-hint", "该筛选下无样本。"));
    }

    async function loadSample(id) {
      setStatus("载入样本…");
      try {
        const response = await fetch(`/api/case-bank/sample?id=${encodeURIComponent(id)}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "载入失败");
        renderCard(data);
        setStatus("样本已载入；可逐维评分。");
      } catch (error) {
        setStatus(`载入失败：${error.message}`);
      }
    }

    function dimensionRow(sampleId, item, rubric, rated) {
      const row = node("div", "case-dim-row");
      const head = node("div", "case-dim-head");
      add(head, node("strong", null, rubric ? rubric.name : item.dimension),
        node("span", "badge", item.dimension));
      row.append(head);
      row.append(node("p", "field-hint", item.question));
      const note = node("input", "rating-note");
      note.type = "text";
      note.placeholder = "备注（可选）";
      note.maxLength = 200;
      const state = node("span", "rating-status", rated ? `已评 ${rated} 分` : "");
      const stars = [];
      for (let score = 1; score <= 5; score++) {
        const button = node("button", "rating-star", String(score));
        button.type = "button";
        button.classList.toggle("active", score <= (rated || 0));
        button.addEventListener("click", async () => {
          state.textContent = "提交中…";
          try {
            const response = await fetch("/api/case-rating", {
              method: "POST", headers: jsonHeaders,
              body: JSON.stringify({ sample_id: sampleId, dimension: item.dimension,
                                    score, note: note.value.trim() }),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "评分失败");
            state.textContent = `已评 ${score} 分 · 全库均值 ${data.average === null ? "—" : data.average}`;
            stars.forEach((b, i) => b.classList.toggle("active", i < score));
            bank.rating_summary = data;
            renderSummary();
          } catch (error) {
            state.textContent = `评分失败：${error.message}`;
          }
        });
        stars.push(button);
        row.append(button);
      }
      row.append(note, state);
      return row;
    }

    function renderCard(data) {
      const box = node("article", "case-sample");
      const head = node("div", "case-card-head");
      add(head, node("h4", null, data.id),
        chip(data.status, data.status === "已知校勘项"),
        chip(`${data.source} · L${data.line}`));
      box.append(head);

      box.append(node("p", "case-label", "四柱（底本照录）"));
      box.append(node("p", "case-ganzhi", (data.pillars || []).join("  ")));
      box.append(node("p", "case-label", `大运 ${data.luck_sequence.length} 步（底本照录）`));
      box.append(node("p", "case-ganzhi small", (data.luck_sequence || []).join("  ")));

      if ((data.errata || []).length) {
        box.append(node("p", "case-label", "已定谳校勘项"));
        const table = node("table", "data-table case-table responsive-table");
        const errataLabels = ["编号", "类型", "底本", "校改", "置信", "引用处理"];
        const h = node("thead");
        const hr = node("tr");
        for (const label of errataLabels) hr.append(node("th", null, label));
        h.append(hr);
        table.append(h);
        const body = node("tbody");
        for (const item of data.errata) {
          const tr = node("tr");
          [item.no, item.kind, item.book_text, item.expected,
           item.confidence, item.action].forEach((value, i) => {
            const td = node("td");
            td.setAttribute("data-label", errataLabels[i]);
            td.textContent = String(value || "—");
            tr.append(td);
          });
          body.append(tr);
        }
        table.append(body);
        box.append(scrollWrap(table));
      } else {
        box.append(node("p", "field-hint", "本命例无已定谳差异（干净样本）。"));
      }

      const ref = data.source_ref || {};
      box.append(node("p", "case-label", "原文回查"));
      const refp = node("p", "field-hint", "");
      refp.textContent = `${ref.path || "—"} · L${ref.line}　${ref.quote || ""}`;
      box.append(refp);

      box.append(node("p", "case-label", "五维核对与评分"));
      const rated = (data.ratings && data.ratings.by_dimension) || {};
      const rubricMap = {};
      for (const r of data.rubric || []) rubricMap[r.dimension] = r;
      for (const item of data.checklist || []) {
        box.append(dimensionRow(data.id, item, rubricMap[item.dimension], rated[item.dimension]));
      }
      replace(card, box);
    }

    (async () => {
      try {
        const response = await fetch("/api/case-bank");
        bank = await response.json();
        if (!response.ok) throw new Error(bank.error || "载入失败");
        badge.textContent = `${bank.coverage.total_cases} 命例 / ${bank.coverage.sample_count} 样本`;
        renderSummary();
        renderRubric();
        fillSelect();
        setStatus("样本库已载入。命例无出生日期，不能排盘；本面板只作校勘与评分基准。");
      } catch (error) {
        badge.textContent = "不可用";
        setStatus(`样本库载入失败：${error.message}`);
      }
    })();

    select.addEventListener("change", () => { if (select.value) loadSample(select.value); });
    filter.addEventListener("change", fillSelect);
  }

  init();
})();

/* 页头快捷入口：先展开页尾「设置与评分基准」，再跳到对应面板 */
(() => {
  const appendix = document.getElementById("appendix");
  if (!appendix) return;
  document.querySelectorAll(".header-links a").forEach((link) => {
    link.addEventListener("click", () => { appendix.open = true; });
  });
})();
