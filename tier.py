#!/usr/bin/env python3
"""tier — 把 license 字符串判成三档复用策略，并给出该档的义务清单。

档位是**策略**不是法律意见：A 可搬代码，B 可搬但必须隔离成独立文件，C 只重写思路。
unknown / 空 / noassertion 一律按 C，宁可多写一遍，也不留许可尾巴。
"""

from __future__ import annotations

import json
import re
import sys

TIERS = {"A": 0, "B": 1, "C": 2}
TIER_LABEL = {
    "A": "copy-ok",
    "B": "isolate-copy",
    "C": "rewrite-only",
}

PERMISSIVE = {
    "mit",
    "apache-2.0",
    "bsd-2-clause",
    "bsd-3-clause",
    "isc",
    "0bsd",
    "unlicense",
    "cc0-1.0",
    "wtfpl",
}
WEAK = {"mpl-2.0", "epl-2.0", "lgpl-2.1", "lgpl-3.0", "cpl-1.0"}
STRONG = {"gpl-2.0", "gpl-3.0", "agpl-3.0", "sspl-1.0", "busl-1.1", "osl-3.0"}

ALIASES = {
    "mit license": "mit",
    "the mit license": "mit",
    "apache 2.0": "apache-2.0",
    "apache-2": "apache-2.0",
    "apache2": "apache-2.0",
    "asl-2.0": "apache-2.0",
    "bsd": "bsd-3-clause",
    "bsd-2": "bsd-2-clause",
    "bsd-3": "bsd-3-clause",
    "gpl": "gpl-3.0",
    "gplv2": "gpl-2.0",
    "gplv3": "gpl-3.0",
    "gpl-2": "gpl-2.0",
    "gpl-3": "gpl-3.0",
    "agpl": "agpl-3.0",
    "lgpl": "lgpl-3.0",
    "mpl": "mpl-2.0",
    "epl": "epl-2.0",
    "public domain": "unlicense",
    "cc0": "cc0-1.0",
}

UNKNOWN_WORDS = {
    "",
    "unknown",
    "none",
    "noassertion",
    "n/a",
    "na",
    "see readme",
    "see license",
    "other",
    "custom",
    "proprietary",
}

OBLIGATIONS = {
    "A": ["保留版权声明与许可全文", "列出被改动过的文件"],
    "B": ["上游文件单独存放不混写", "公开对上游文件的改动", "保留原许可与版权声明"],
    "C": [
        "只重写思路，不复制代码",
        "在 upstream.md 写明 owner/repo 与 license",
        "发布前人工复核",
    ],
}


def normalize(license_str) -> str:
    """归一化到 SPDX 风格的小写短名。拿不准就返 unknown。"""
    if license_str is None:
        return "unknown"
    s = str(license_str).strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"-(only|or-later)$", "", s)
    if s in UNKNOWN_WORDS:
        return "unknown"
    return ALIASES.get(s, s)


def _single_tier(name: str) -> str:
    if name in PERMISSIVE:
        return "A"
    if name in WEAK:
        return "B"
    return "C"


def _strip_outer_parens(s: str) -> str:
    s = s.strip()
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        balanced = True
        for i, ch in enumerate(s):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and i != len(s) - 1:
                    balanced = False
                    break
            if depth == 0 and i < len(s) - 1:
                balanced = False
                break
        if not balanced:
            break
        s = s[1:-1].strip()
    return s


def _split_top(s: str, op: str):
    """按顶层（括号外）的 op 切分。op 取 'or' / 'and'。返回 None 表示没有。"""
    marks = (" or ", "||") if op == "or" else (" and ", "&&")
    parts, depth, start, i = [], 0, 0, 0
    while i < len(s):
        ch = s[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            rest = s[i:].lower()
            hit = next((m for m in marks if rest.startswith(m)), None)
            if hit:
                parts.append(s[start:i])
                i += len(hit)
                start = i
                continue
        i += 1
    if not parts:
        return None
    parts.append(s[start:])
    return [p.strip() for p in parts]


def _eval(expr: str):
    """递归求值：or 取最宽、and 取最严，括号改变结合。"""
    expr = _strip_outer_parens(expr)
    if not expr:
        return "C", ["unknown"], None
    ors = _split_top(expr, "or")
    if ors:
        done = [_eval(p) for p in ors]
        best = min(done, key=lambda e: TIERS[e[0]])
        return best[0], sum((e[1] for e in done), []), "or"
    ands = _split_top(expr, "and")
    if ands:
        done = [_eval(p) for p in ands]
        worst = max(done, key=lambda e: TIERS[e[0]])
        return worst[0], sum((e[1] for e in done), []), "and"
    name = normalize(expr)
    return _single_tier(name), [name], None


def assess(license_str, origin: str | None = None) -> dict:
    """返回 {tier, label, copy_allowed, obligations, reason, parts}。"""
    raw = license_str
    with_exc = bool(re.search(r"\bwith\b", str(raw or ""), re.I))
    base = re.split(r"\s+with\s+", str(raw or ""), maxsplit=1, flags=re.I)[0]
    tier, normed, op = _eval(base)

    if op == "or":
        why = f"{' OR '.join(normed)} 里取最宽的一支"
    elif op == "and":
        why = f"{' AND '.join(normed)} 里取最严的一支"
    else:
        why = f"{normed[0]} 判 {TIERS_LABEL_ONLY(tier)}"

    if tier == "C" and normed[0] == "unknown":
        why = "license 缺失或无法识别，按最保守档处理"
    if with_exc:
        why += "；带 WITH exception，exception 不升档，先按基许可算"

    ob = list(OBLIGATIONS[tier])
    if tier == "A" and "apache-2.0" in normed:
        ob.append("保留 NOTICE 文件")
    if tier == "C" and "unknown" in normed:
        ob.append("向上游作者确认许可，确认后回填")

    return {
        "origin": origin or "",
        "license": raw,
        "normalized": normed if op else normed[0],
        "operator": op,
        "tier": tier,
        "label": TIER_LABEL[tier],
        "copy_allowed": tier == "A",
        "obligations": ob,
        "reason": why,
    }


def TIERS_LABEL_ONLY(tier: str) -> str:
    return {"A": "可搬", "B": "隔离后可搬", "C": "只可重写"}[tier]


def plan(items, default_tier: str = "C") -> dict:
    """items: [{'repo':..., 'license':...}] → 整体计划。"""
    results, worst = [], default_tier
    for it in items:
        r = assess(it.get("license"), it.get("repo") or it.get("name"))
        results.append(r)
        if TIERS[r["tier"]] > TIERS[worst]:
            worst = r["tier"]
    counts = {t: sum(1 for r in results if r["tier"] == t) for t in TIERS}
    return {
        "items": results,
        "counts": counts,
        "worst_tier": worst,
        "verdict": "ok" if counts["C"] == 0 else "review",
    }


def main(argv=None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="tier", description="license 复用到哪一档")
    ap.add_argument("license")
    ap.add_argument("--origin", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    r = assess(args.license, args.origin)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(
            f"[{r['tier']}:{r['label']}] {r['origin'] or r['license']} — {r['reason']}"
        )
        for o in r["obligations"]:
            print(f"  · {o}")
    return 0 if r["tier"] == "A" else 1 if r["tier"] == "B" else 2


if __name__ == "__main__":
    sys.exit(main())
