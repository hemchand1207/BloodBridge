"""Versioned JSON records. Each commit succeeds or fails as a whole."""

import json
import sqlite3
from contextlib import closing


class Conflict(Exception):
    pass


def record(kind, key, **fields):
    return dict(kind=kind, id=key, rev=0, **fields)


def encode(row):
    return json.dumps(dict(row, rev=row["rev"] + 1))


class Local:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS records(kind TEXT,id TEXT,v INTEGER,body TEXT,PRIMARY KEY(kind,id))"
            )

    def list(self, kind, key=None):
        query, args = "SELECT body FROM records WHERE kind=?", [kind]
        if key is not None:
            query += " AND id=?"
            args.append(key)
        with closing(sqlite3.connect(self.path)) as db:
            return [json.loads(r[0]) for r in db.execute(query, args)]

    def get(self, kind, key):
        return next(iter(self.list(kind, key)), None)

    def commit(self, *rows):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for row in rows:
                key = row["kind"], row["id"]
                old = db.execute(
                    "SELECT v FROM records WHERE kind=? AND id=?", key
                ).fetchone()
                if (old or (0,))[0] != row["rev"]:
                    raise Conflict
                db.execute(
                    "INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                    (*key, row["rev"] + 1, encode(row)),
                )


class Dynamo:
    def __init__(self, table, region):
        import boto3

        self.client = boto3.client("dynamodb", region_name=region)
        self.table = table

    def get(self, kind, key):
        item = self.client.get_item(
            TableName=self.table,
            ConsistentRead=True,
            Key={"pk": {"S": kind}, "sk": {"S": key}},
        ).get("Item")
        return json.loads(item["body"]["S"]) if item else None

    def list(self, kind):
        params = dict(
            TableName=self.table,
            ConsistentRead=True,
            KeyConditionExpression="pk = :k",
            ExpressionAttributeValues={":k": {"S": kind}},
        )
        pages = self.client.get_paginator("query").paginate(**params)
        return [json.loads(i["body"]["S"]) for page in pages for i in page["Items"]]

    def commit(self, *rows):
        ops = []
        for row in rows:
            item = {
                "pk": {"S": row["kind"]},
                "sk": {"S": row["id"]},
                "v": {"N": str(row["rev"] + 1)},
                "body": {"S": encode(row)},
            }
            put = dict(
                TableName=self.table,
                Item=item,
                ConditionExpression="attribute_not_exists(pk)",
            )
            if row["rev"]:
                put.update(
                    ConditionExpression="v = :prev",
                    ExpressionAttributeValues={":prev": {"N": str(row["rev"])}},
                )
            ops.append({"Put": put})
        try:
            self.client.transact_write_items(TransactItems=ops)
        except self.client.exceptions.TransactionCanceledException as exc:
            if any(
                i.get("Code") in ("ConditionalCheckFailed", "TransactionConflict")
                for i in exc.response.get("CancellationReasons", [])
            ):
                raise Conflict from exc
            raise
