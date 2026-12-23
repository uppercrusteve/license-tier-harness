#!/usr/bin/env python3
"""harness — 用夹具给 tier.py 打分。改判据跑一遍就知道有没有回归。

每个案例给两样分：档位对不对、该档的义务有没有列出来。
分数 = 命中权重 / 总权重。低于阈值退出 1。
"""

from __future__ import annotations

import argparse
import json
import sys

import tier


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data.get("cases"), list) or not data["cases"]:
        raise ValueError("夹具里要有非空 cases 数组")
    return data


def run(path: str, threshold: float | None = None) -> dict:
    data = load(path)
    thr = float(threshold if threshold is not None else data.get("threshold", 0.9))
    rows, earned, total = [], 0.0, 0.0

    for case in data["cases"]:
        w = float(case.get("weight", 1))
        total += w
        got = tier.assess(case.get("license"), case.get("repo"))
        checks = []
        if got["tier"] == case["expect_tier"]:
            earned += w
            checks.append(("tier", True, w))
        else:
            checks.append(
                (f"tier want {case['expect_tier']} got {got['tier']}", False, w)
            )
        for needle in case.get("expect_obligations", []):
            joined = " ".join(got["obligations"])
            hit = needle in joined
            if hit:
                earned += w
            total += w
            checks.append((f"义务「{needle}」", hit, w))
        rows.append(
            {
                "id": case.get("id") or case.get("repo"),
                "tier": got["tier"],
                "checks": [{"what": c, "ok": ok, "weight": ww} for c, ok, ww in checks],
            }
        )

    score = 0.0 if total == 0 else round(earned / total, 4)
    return {
        "score": score,
        "threshold": thr,
        "passed": score >= thr,
        "cases": len(rows),
        "rows": rows,
    }


def render(rep: dict) -> str:
    lines = []
    for row in rep["rows"]:
        bad = [c for c in row["checks"] if not c["ok"]]
        mark = "ok  " if not bad else "FAIL"
        lines.append(f"[{mark}] {row['id']} → {row['tier']}")
        for c in bad:
            lines.append(f"        {c['what']} (w={c['weight']})")
    lines.append(
        f"--- score={rep['score']} threshold={rep['threshold']} "
        f"cases={rep['cases']} {'PASS' if rep['passed'] else 'FAIL'}"
    )
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harness", description="许可判据回归评测")
    ap.add_argument("fixture", nargs="?", default="fixtures/inventory.json")
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rep = run(args.fixture, args.threshold)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.json else render(rep))
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
