#!/usr/bin/env python3
import csv
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def fail(msg):
    errors.append(msg)
    print(f"[FAIL] {msg}")


skill_md = os.path.join(ROOT, "SKILL.md")
if not os.path.isfile(skill_md):
    fail("缺少 SKILL.md")
    sys.exit(1)

text = open(skill_md, encoding="utf-8").read()
m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
name = None
if not m:
    fail("SKILL.md 缺少 YAML frontmatter")
else:
    fm = m.group(1)
    name_m = re.search(r"^name:\s*(\S+)\s*$", fm, re.M)
    desc_m = re.search(r"^description:\s*(.+)$", fm, re.M)
    name = name_m.group(1) if name_m else None
    if not name:
        fail("frontmatter 缺少 name 字段")
    elif not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        fail(f"name 含非法字符：{name}")
    if not desc_m or len(desc_m.group(1).strip()) < 20:
        fail("description 缺失或过短（<20字符）")
    allowed = {"name", "description", "license", "allowed-tools", "metadata"}
    for line in fm.splitlines():
        if line and not line.startswith((" ", "-")):
            key = line.split(":")[0].strip()
            if key and key not in allowed:
                fail(f"frontmatter 顶层字段不在白名单内：{key}（兼容性说明请放 metadata）")

if name and os.path.basename(ROOT) != name:
    fail(f"目录名 {os.path.basename(ROOT)} 与 frontmatter name {name} 不一致")

md_files = []
for dirpath, _dirs, files in os.walk(ROOT):
    if ".git" in dirpath:
        continue
    for f in files:
        if f.endswith(".md"):
            md_files.append(os.path.join(dirpath, f))

for path in md_files:
    content = open(path, encoding="utf-8").read()
    for link in re.findall(r"\]\(([^)]+)\)", content):
        if link.startswith(("http://", "https://", "#", "mailto:")):
            continue
        target = os.path.normpath(os.path.join(os.path.dirname(path), link.split("#")[0]))
        if not os.path.exists(target):
            fail(f"{os.path.relpath(path, ROOT)}: 死链 -> {link}")


def md_cells(line):
    return len(re.split(r"(?<!\\)\|", line.strip().strip("|")))


for path in md_files:
    lines = open(path, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("|"):
            block, start = [], i
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) >= 1:
                ncol = md_cells(block[0])
                if len(block) < 2 or not re.fullmatch(r"[|\-:\s]+", block[1].strip()):
                    fail(f"{os.path.relpath(path, ROOT)} 第{start+1}行：表格缺少分隔行")
                else:
                    for j, row in enumerate(block):
                        if md_cells(row) != ncol:
                            fail(f"{os.path.relpath(path, ROOT)} 第{start+1+j}行：表格列数 {md_cells(row)} 与表头 {ncol} 不一致")
        else:
            i += 1

spec_path = os.path.join(ROOT, "references", "signal-spec.md")
registry, ruleset_versions = set(), set()
if os.path.isfile(spec_path):
    spec = open(spec_path, encoding="utf-8").read()
    registry = set(re.findall(r"^###\s+([a-z_0-9]+_v\d+\.\d+)\s", spec, re.M))
    ruleset_versions = set(re.findall(r"^\|\s*(v\d+\.\d+)", spec, re.M))
    if not registry:
        fail("signal-spec.md 中未找到任何注册规则（### xxx_v1.0）")
    if not ruleset_versions:
        fail("signal-spec.md 版本变更记录中未找到 ruleset_version（如 v1.0）")
else:
    fail("缺少 references/signal-spec.md")

EXPECTED_HEADER = ["signal_id", "signal_type", "trigger_instrument", "target_instrument",
                   "market", "target_session_date", "trigger_time", "data_as_of", "source",
                   "rule_version", "ruleset_version", "direction", "trigger_evidence",
                   "entry_level", "horizon_end", "evaluated_at", "evaluation_source",
                   "outcome_evidence", "result", "invalid_reason"]
DIRECTIONS = {"上行", "下行"}
RESULTS = {"", "pending", "兑现", "部分兑现", "未兑现", "invalid"}
ISO_RE = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}"

for rel in ("assets/signal-log-template.csv", "examples/sample-signal-log.csv"):
    p = os.path.join(ROOT, rel)
    if not os.path.isfile(p):
        fail(f"缺少 {rel}")
        continue
    rows = list(csv.reader(open(p, encoding="utf-8")))
    if not rows:
        fail(f"{rel} 为空")
        continue
    if rows[0] != EXPECTED_HEADER:
        fail(f"{rel} 表头与规范不一致：{rows[0]}")
        continue
    seen_ids = set()
    for i, row in enumerate(rows[1:], start=2):
        if len(row) != len(EXPECTED_HEADER):
            fail(f"{rel} 第{i}行字段数 {len(row)} ≠ {len(EXPECTED_HEADER)}")
            continue
        d = dict(zip(EXPECTED_HEADER, row))
        sid_m = re.fullmatch(r"SIG-(\d{12})-([a-z_0-9]+)-(\d{2})", d["signal_id"])
        if not sid_m:
            fail(f"{rel} 第{i}行 signal_id 格式错误：{d['signal_id']}（须为 SIG-YYYYMMDDHHMM-规则前缀-NN）")
        else:
            if d["signal_id"] in seen_ids:
                fail(f"{rel} 第{i}行 signal_id 重复：{d['signal_id']}")
            seen_ids.add(d["signal_id"])
            ts = sid_m.group(1)
            expect_prefix = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}T{ts[8:10]}:{ts[10:12]}"
            if not d["trigger_time"].startswith(expect_prefix):
                fail(f"{rel} 第{i}行 signal_id 时间戳与 trigger_time {d['trigger_time']} 不一致")
            if sid_m.group(2) != d["rule_version"].rsplit("_v", 1)[0]:
                fail(f"{rel} 第{i}行 signal_id 规则前缀 {sid_m.group(2)} 与 rule_version {d['rule_version']} 不对应")
        if d["signal_type"] != d["rule_version"].rsplit("_v", 1)[0]:
            fail(f"{rel} 第{i}行 signal_type 与 rule_version 不对应：{d['signal_type']} vs {d['rule_version']}")
        for tf in ("trigger_time", "horizon_end"):
            if d[tf] and not re.fullmatch(ISO_RE, d[tf]):
                fail(f"{rel} 第{i}行 {tf} 须为含秒与 UTC offset 的完整 ISO 8601：{d[tf]}")
        if d["target_session_date"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d["target_session_date"]):
            fail(f"{rel} 第{i}行 target_session_date 格式错误：{d['target_session_date']}")
        if d["rule_version"] not in registry:
            fail(f"{rel} 第{i}行 rule_version 未注册：{d['rule_version']}")
        if d["ruleset_version"] not in ruleset_versions:
            fail(f"{rel} 第{i}行 ruleset_version 未在变更记录登记：{d['ruleset_version']}")
        if d["direction"] not in DIRECTIONS:
            fail(f"{rel} 第{i}行 direction 非法：{d['direction']}（须为 上行/下行）")
        if d["result"] not in RESULTS:
            fail(f"{rel} 第{i}行 result 非法：{d['result']}")
        if not d["trigger_evidence"].strip():
            fail(f"{rel} 第{i}行 trigger_evidence 为空")
        if d["result"] in {"兑现", "部分兑现", "未兑现"}:
            for f_ in ("evaluated_at", "evaluation_source", "outcome_evidence"):
                if not d[f_].strip():
                    fail(f"{rel} 第{i}行 已结算信号缺少 {f_}")
        elif d["result"] == "invalid":
            if not d["invalid_reason"].strip():
                fail(f"{rel} 第{i}行 invalid 信号缺少 invalid_reason")
        elif d["result"] == "pending":
            for f_ in ("evaluated_at", "evaluation_source", "outcome_evidence"):
                if d[f_].strip():
                    fail(f"{rel} 第{i}行 pending 信号的 {f_} 应为空")

RULE_WORKFLOW = {
    "breakout": ["references/intraday.md"],
    "funding_ease": ["references/intraday.md"],
    "inst_flow": ["references/intraday.md"],
    "intraday_reversal": ["references/intraday.md"],
    "futures_lead": ["references/intraday.md"],
    "primary_issue": ["references/intraday.md"],
    "overnight_ust": ["references/pre-market.md"],
    "fx_shock": ["references/intraday.md", "references/pre-market.md"],
}
doc_cache = {}
for rv in sorted(registry):
    prefix = rv.rsplit("_v", 1)[0]
    targets = RULE_WORKFLOW.get(prefix, ["references/intraday.md", "references/pre-market.md"])
    found = False
    for t in targets:
        tp = os.path.join(ROOT, t)
        if os.path.isfile(tp):
            if t not in doc_cache:
                doc_cache[t] = open(tp, encoding="utf-8").read()
            if rv in doc_cache[t]:
                found = True
                break
    if not found:
        fail(f"注册规则 {rv} 未出现在其所属工作流文档 {targets} 中（引擎-注册表未闭合）")

if errors:
    print(f"\n共 {len(errors)} 个问题")
    sys.exit(1)
print(f"全部校验通过（注册规则 {len(registry)} 条，按工作流映射闭合）")
