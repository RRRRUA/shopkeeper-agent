"""离线课堂。用 python docs/learning/lab.py --help 查看入口。请作为独立进程运行。"""

import argparse
import ast
import asyncio
import csv
import json
import os
import re
import sqlite3
import sys
from contextlib import closing, nullcontext
from copy import deepcopy
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "conf/meta_config.yaml"
QUERY = "统计华北地区的销售总额"
JOIN = "FROM fact_order o JOIN dim_region r ON o.region_id=r.region_id"
NORTH = JOIN + " WHERE r.region_name='华北'"
GOOD = "SELECT SUM(o.order_amount) AS sales " + NORTH
BAD = GOOD.replace("order_amount", "missing_amount")
CASES = {"ok": GOOD, "wrong": GOOD.replace("order_amount", "order_quantity"),
         "repair": BAD, "fail": BAD}


def warehouse():
    """仅提取样例 INSERT 的数据字面量。跳过授权、删表等 MySQL 语句。"""
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    source = (ROOT / "docker/mysql/dw.sql").read_text(encoding="utf8")
    blocks = re.findall(r"INSERT INTO (\w+) \(([\w, ]+)\)\s+VALUES\s*([^;]+);", source)
    if len(blocks) != 5:
        raise ValueError("样例 SQL 格式已变化，请先核对导入逻辑")
    for name, fields, values in blocks:
        rows = ast.literal_eval("[" + values + "]")
        columns = [f.strip() for f in fields.split(",")]
        columns_with_types = [k + " " + {str: "TEXT", int: "INT", float: "REAL"}[type(v)]
                              for k, v in zip(columns, rows[0], strict=True)]
        db.execute(f"CREATE TABLE {name} ({','.join(columns_with_types)})")
        slots = ",".join("?" for _ in columns)
        db.executemany(f"INSERT INTO {name} VALUES ({slots})", rows)
    db.commit()
    db.execute("PRAGMA query_only=ON")
    return db


def rows(db, sql, args=()):
    return [dict(row) for row in db.execute(sql, args)]


def sales(db):
    print("每行一个地区，按金额降序")
    for row in rows(db, "SELECT region_name,COUNT(*) AS orders,SUM(order_quantity) AS units,"
                    "SUM(order_amount) AS sales,ROUND(AVG(order_amount),2) AS aov "
                    + JOIN + " GROUP BY region_name ORDER BY sales DESC"):
        print(row)
    print("华北按月")
    for row in rows(db, "SELECT date_id/100 AS ym,COUNT(*) AS orders,SUM(order_amount) AS sales "
                    + NORTH + " GROUP BY ym ORDER BY ym"):
        print(row)
    print("反例：把匹配的地区记录复制一遍")
    doubled = GOOD.replace("dim_region r", "(SELECT * FROM dim_region UNION ALL SELECT * FROM dim_region) r")
    print(rows(db, doubled))
    assert rows(db, GOOD)[0]["sales"] == 41099.5


def reference(db):
    """计算练习题参考值。每题都是单值查询，按 ID 顺序输出。"""
    with Path(__file__).with_name("cases.csv").open(encoding="utf-8-sig") as f:
        cases = list(csv.DictReader(f))
    for case in cases:
        value = db.execute(case["sql"]).fetchone()[0]
        print(case["id"], case["split"], case["question"], value)
    assert len({case["id"] for case in cases}) == len(cases) == 12


class DW:
    def __init__(self, db):
        self.db = db
        self.checks = []

    async def get_column_types(self, table):
        return {r["name"]: r["type"] for r in self.db.execute(f"PRAGMA table_info({table})")}

    async def get_column_values(self, table, column, limit=10):
        return [r[0] for r in self.db.execute(f"SELECT DISTINCT {column} FROM {table} LIMIT ?", (limit,))]

    async def get_db_info(self):
        return {"dialect": "sqlite", "version": sqlite3.sqlite_version}

    async def validate(self, sql):
        self.checks.append(sql)
        self.db.execute("EXPLAIN " + sql)

    async def run(self, sql):
        return rows(self.db, sql)


class Meta:
    """替代 MySQL。只存对象，不模拟事务隔离、约束、回滚或磁盘持久化。"""
    def __init__(self):
        self.session = SimpleNamespace(begin=nullcontext)
        self.tables, self.columns, self.metrics, self.links = {}, {}, {}, []

    def save_table_infos(self, items):
        self.tables.update((x.id, x) for x in items)

    def save_column_infos(self, items):
        self.columns.update((x.id, x) for x in items)

    def save_metric_infos(self, items):
        self.metrics.update((x.id, x) for x in items)

    def save_column_metrics(self, items):
        self.links.extend(items)

    async def get_column_info_by_id(self, key):
        return deepcopy(self.columns.get(key))

    async def get_table_info_by_id(self, key):
        return self.tables.get(key)

    async def get_key_columns_by_table_id(self, key):
        return [c for c in self.columns.values()
                if c.table_id == key and c.role in ("primary_key", "foreign_key")]


class Echo:
    """回显文本以便观察；完全不计算向量。"""
    async def aembed_documents(self, texts):
        return texts

    async def aembed_query(self, text):
        return text


class Index:
    def __init__(self, kind, meta):
        self.kind, self.meta = kind, meta
        self.points, self.values = [], {}
        self.calls = []

    async def ensure_collection(self):
        pass

    async def ensure_index(self):
        pass

    async def upsert(self, ids, texts, payloads):
        self.points.extend(zip(ids, texts, payloads, strict=True))

    async def index(self, items):
        self.values.update((x.id, x) for x in items)

    async def search(self, keyword):
        # 固定输入使实验可重复。刻意遗漏地区列和所有键。
        self.calls.append(keyword)
        if self.kind == "value" and keyword == "华北":
            return [self.values["dim_region.region_name.华北"]]
        if self.kind == "column" and keyword in ("销售额", "收入"):
            c = self.meta.columns["fact_order.order_amount"]
            return [deepcopy(c)]
        if self.kind == "metric" and keyword == "GMV":
            return [self.meta.metrics["GMV"]]
        return []


async def build(db):
    from app.services.meta_knowledge_service import MetaKnowledgeService
    meta = Meta()
    deps = dict(meta_mysql_repository=meta, dw_mysql_repository=DW(db),
                column_qdrant_repository=Index("column", meta),
                metric_qdrant_repository=Index("metric", meta),
                value_es_repository=Index("value", meta), embedding_client=Echo())
    await MetaKnowledgeService(**deps).build(CONFIG)
    counts = (len(meta.tables), len(meta.columns), len(meta.metrics), len(meta.links),
              len(deps["column_qdrant_repository"].points),
              len(deps["metric_qdrant_repository"].points), len(deps["value_es_repository"].values))
    print("表 / 列 / 指标 / 关联 / 字段点 / 指标点 / 取值对象", counts)
    return deps


def inspect_meta(deps):
    from app.repositories.mysql.meta.mappers.column_info_mapper import ColumnInfoMapper
    key = "dim_region.region_name"
    col = deps["meta_mysql_repository"].columns[key]
    model = ColumnInfoMapper.to_model(col)
    print(col)
    print("Mapper 往返", type(model).__name__, ColumnInfoMapper.to_entity(model) == col)
    print("向量化前的文本", [text for _, text, obj in deps["column_qdrant_repository"].points
                              if obj["id"] == key])
    print(deps["value_es_repository"].values[key + ".华北"])
    assert ColumnInfoMapper.to_entity(model) == col


async def merge(deps):
    from app.agent.nodes.merge_retrieved_info import merge_retrieved_info
    meta = deps["meta_mysql_repository"]
    value = deps["value_es_repository"].values["dim_region.region_name.华北"]
    runtime = SimpleNamespace(context=deps, stream_writer=lambda event: None)
    for metric_name, direct in [("GMV", False), ("AOV", False), ("AOV", True)]:
        state = dict(retrieved_column_infos=[meta.columns["fact_order.order_amount"]] if direct else [],
                     retrieved_metric_infos=[meta.metrics[metric_name]], retrieved_value_infos=[value])
        result = await merge_retrieved_info(state, runtime)
        print(metric_name, "直接召回金额列", direct)
        for t in result["table_infos"]:
            print(" ", t["name"], [c["name"] for c in t["columns"]])


def fixed_model(case):
    """每个需要模型的节点单独替换，避免依赖并行完成顺序。"""
    from langchain_core.runnables import RunnableLambda
    answers = {
        "recall_column": ["销售额", "收入"], "recall_value": ["华北"], "recall_metric": ["GMV"],
        "filter_table": {"fact_order": ["order_amount", "region_id", "order_quantity"],
                         "dim_region": ["region_name", "region_id"]},
        "filter_metric": ["GMV"], "generate_sql": CASES[case],
        "correct_sql": BAD if case == "fail" else GOOD,
    }
    for name, answer in answers.items():
        text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        module = import_module("app.agent.nodes." + name)
        module.llm = RunnableLambda(lambda prompt, output=text: output)


async def trace(deps, case):
    from app.agent.graph import graph
    checks = deps["dw_mysql_repository"].checks
    checks.clear()
    fixed_model(case)
    # 深复制每一步的摘要，避免后续原地裁剪改变观察到的历史。
    names = []
    async for mode, data in graph.astream({"query": QUERY}, context=deps,
                                           stream_mode=["updates", "custom"]):
        if mode == "custom":
            if data["type"] == "result":
                print("result", data["data"])
            continue
        for name, update in data.items():
            names.append(name)
            summary = {}
            for key, value in (update or {}).items():
                if key.startswith("retrieved_"):
                    value = [v.id for v in value]
                if key == "table_infos":
                    value = {t["name"]: [c["name"] for c in t["columns"]] for t in value}
                if key == "metric_infos":
                    value = [m["name"] for m in value]
                summary[key] = value
            print(name, summary)
    print("实际经过的节点数", len(names), "本次校验次数", len(checks))
    assert len(names) == (12 if case == "repair" else 11)
    assert checks == [CASES[case]]
    assert names.count("correct_sql") == int(case == "repair")


def http(deps, case):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.routers.query_router import get_query_service, query_router
    from app.services.query_service import QueryService
    fixed_model(case)
    app = FastAPI()
    app.include_router(query_router)
    app.dependency_overrides[get_query_service] = lambda: QueryService(**deps)
    with TestClient(app) as client:
        invalid = client.post("/api/query", json={})
        print("缺 query", invalid.status_code, invalid.json()["detail"][0]["loc"])
        response = client.post("/api/query", json={"query": QUERY})
        print(response.status_code, response.headers["content-type"])
        print(response.text.strip())
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        assert invalid.status_code == 422 and response.status_code == 200
        assert len(deps["dw_mysql_repository"].checks) == 1
        assert any(e.get("step") == "校正SQL" for e in events) == (case in ("repair", "fail"))
        if case == "fail":
            assert events[-1]["type"] == "error" and "missing_amount" in events[-1]["message"]
        else:
            assert events[-1]["data"][0]["sales"] == (82 if case == "wrong" else 41099.5)


def classroom(db, mode):
    # 仅限本脚本进程。阻断真实模型的导入，禁用外部追踪与文件日志。
    sys.path.insert(0, str(ROOT))
    for key in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2"):
        os.environ[key] = "false"
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    from app.conf.app_config import app_config
    app_config.logging.file.enable = False
    app_config.logging.console.enable = False
    with patch.dict(sys.modules, {"app.agent.llm": SimpleNamespace(llm=None)}):
        deps = asyncio.run(build(db))
        if mode in ("meta", "all"):
            inspect_meta(deps)
        if mode in ("merge", "all"):
            asyncio.run(merge(deps))
        if mode in ("trace", "all"):
            for case in ("ok", "repair"):
                print("\nTRACE", case)
                asyncio.run(trace(deps, case))
        if mode in ("http", "all"):
            for case in CASES:
                deps["dw_mysql_repository"].checks.clear()
                print("\nHTTP", case)
                http(deps, case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["sales", "meta", "merge", "trace", "http", "reference", "all"])
    mode = parser.parse_args().mode
    print("离线实验 | SQLite 内存库 | 模型回答与检索命中固定 | 无真实服务评测")
    with closing(warehouse()) as db:
        if mode in ("sales", "all"):
            sales(db)
        if mode in ("reference", "all"):
            reference(db)
        if mode not in ("sales", "reference"):
            classroom(db, mode)
