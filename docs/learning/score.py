"""仅评分 cases.csv 的单值题。输入手动提取的数值，永不执行待测 SQL。"""
import argparse
import csv
import sys
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from lab import warehouse

FIELDS = ["version", "run", "id", "status", "value", "note"]


def normalized(question, value):
    value = Decimal(str(value))
    if not value.is_finite():
        raise ValueError("金额或计数必须是有限数字")
    if "COUNT(" in question["sql"] or "SUM(o.order_quantity)" in question["sql"]:
        return value
    return value.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)


def grade(questions, records):
    groups = {}
    for row in records:
        key = row["version"].strip(), row["run"].strip()
        name, status = row["id"], row["status"]
        if not all(key) or name not in questions or status not in {"ok", "error", "timeout"}:
            raise ValueError(f"检查版本、轮次、题号、状态：{key} {name} {status}")
        group = groups.setdefault(key, {})
        if name in group:
            raise ValueError(f"记录重复：{key} {name}")
        if status == "ok":
            value = normalized(questions[name], row["value"])
            status = "correct" if value == questions[name]["expected"] else "wrong"
        group[name] = status
    if not groups:
        raise ValueError("没有待评分记录")
    for key, group in groups.items():
        missing = questions.keys() - group.keys()
        if missing:
            raise ValueError(f"{key} 缺题 {sorted(missing)}，失败请记 error 或 timeout")
        print("版本 / 轮次", *key)
        for split in ("dev", "holdout", "all"):
            ids = [i for i, q in questions.items() if split == "all" or q["split"] == split]
            correct = sum(group[i] == "correct" for i in ids)
            executed = sum(group[i] in {"correct", "wrong"} for i in ids)
            failed = [f"{i}={group[i]}" for i in ids if group[i] != "correct"]
            print(split, f"执行 {executed}/{len(ids)}，正确 {correct}/{len(ids)}", *failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, help="结果文件，省略时输出空白模板")
    args = parser.parse_args()
    with Path(__file__).with_name("cases.csv").open(encoding="utf-8-sig") as f:
        questions = {r["id"]: r for r in csv.DictReader(f)}
    if args.csv is None:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(FIELDS)
        for name in questions:
            writer.writerow(["baseline", "1", name, "", "", ""])
    else:
        with closing(warehouse()) as db:
            for q in questions.values():
                q["expected"] = normalized(q, db.execute(q["sql"]).fetchone()[0])
        with args.csv.open(encoding="utf-8-sig", newline="") as f:
            grade(questions, csv.DictReader(f))
