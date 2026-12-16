#!/usr/bin/env python3
"""校验并写入 Classic 工作流 Phase 0 的规模判定（size_class 与 decisions[] 审计记录）。"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


SIZE_ORDER = ("small", "medium", "large")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def load_rationale(raw: str) -> list:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        fail(f"--rationale must be valid JSON: {error}")
    if not isinstance(value, list) or not value:
        fail("--rationale must be a non-empty array of {name, measured, bucket} objects")
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            fail(f"--rationale[{index}] must be an object")
        for key in ("name", "measured"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                fail(f"--rationale[{index}].{key} must be a non-empty string")
        if item.get("bucket") not in SIZE_ORDER:
            fail(f"--rationale[{index}].bucket must be small, medium or large")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="校验并写入 Classic 工作流 Phase 0 的规模判定")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--size", choices=SIZE_ORDER, required=True)
    parser.add_argument(
        "--rationale", required=True,
        help="三维度判定依据的 JSON 数组 [{name, measured, bucket}]，最高档必须等于 --size",
    )
    parser.add_argument(
        "--rejudge", action="store_true",
        help="size_class 已判定且不同时重判（SOLO overflow 升级用）",
    )
    args = parser.parse_args()

    rationale = load_rationale(args.rationale)
    highest = SIZE_ORDER[max(SIZE_ORDER.index(item["bucket"]) for item in rationale)]
    if highest != args.size:
        fail(f"--size {args.size} does not match --rationale: highest bucket is {highest}")

    if not args.state.is_file():
        fail(f"state file not found: {args.state}")
    try:
        state = json.loads(args.state.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        fail(f"state file is not valid JSON: {error}")
    if not isinstance(state, dict):
        fail("state file must contain a JSON object")

    current = state.get("size_class")
    if current is not None and current != args.size and not args.rejudge:
        fail(f"size_class is already {current}; pass --rejudge to record a new judgement")
    decisions = state.setdefault("decisions", [])
    if not isinstance(decisions, list):
        fail("decisions must be an array")

    duplicate = any(
        isinstance(item, dict)
        and item.get("kind") == "phase0_size_judge"
        and item.get("size") == args.size
        and item.get("payload") == rationale
        for item in decisions
    )
    if duplicate:
        print(f"OK: phase0_size_judge already recorded; size_class={args.size}")
        return 0

    stamp = now()
    decisions.append({
        "kind": "phase0_size_judge",
        "size": args.size,
        "payload": rationale,
        "at": stamp,
    })
    state["size_class"] = args.size
    state["updated_at"] = stamp
    args.state.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"OK: size_class={args.size}; recorded phase0_size_judge with {len(rationale)} dimensions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
