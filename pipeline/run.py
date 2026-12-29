"""Railcar telematics in three layers: bronze (as received), silver (clean), gold (one row per car per day).

  python -m pipeline.run data
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window

SCHEMA = "message_id string, car_id string, sent_at timestamp, lat double, lon double, speed_mph double, bearing_temp_f double"
HOT = 170           # degrees F, daily average
STILL = 0.75        # share of messages with no movement that makes a day idle

# The contract: what each table must look like. Checked after every write.
CONTRACT = {
    "bronze_messages": {"key": None, "required": []},
    "silver_messages": {"key": ["message_id"], "required": ["message_id", "car_id", "sent_at", "speed_mph"]},
    "silver_rejected": {"key": None, "required": ["reason"]},
    "gold_car_day": {"key": ["car_id", "day"], "required": ["car_id", "day", "messages", "idle"]},
}


def bronze(raw):
    return raw.withColumn("loaded_from", F.col("_metadata.file_path"))


def silver(b):
    """Splits messages into clean and rejected. Every row ends up in exactly one of them."""
    first = Window.partitionBy("message_id").orderBy("sent_at")
    bad_gps = (F.col("lat") == 0) & (F.col("lon") == 0)
    marked = (b.withColumn("n", F.row_number().over(first))
              .withColumn("reason", F.when(F.col("message_id").isNull() | F.col("car_id").isNull(), "no car")
                          .when(F.col("n") > 1, "duplicate").when(F.col("sent_at").isNull(), "no time")
                          .when(F.col("speed_mph").isNull() | ~F.col("speed_mph").between(0, 100), "bad speed")).drop("n"))
    clean = (marked.where("reason is null").drop("reason")
             # One broken sensor should not throw away the rest of the message
             .withColumn("bearing_temp_f", F.when(F.col("bearing_temp_f").between(-60, 500), F.col("bearing_temp_f")))
             .withColumn("lat", F.when(~bad_gps, F.col("lat"))).withColumn("lon", F.when(F.col("lat").isNotNull(), F.col("lon"))))
    return clean, marked.where("reason is not null")


def gold(s):
    return (s.groupBy("car_id", F.to_date("sent_at").alias("day"))
            .agg(F.count("*").alias("messages"), F.round(F.avg("speed_mph"), 1).alias("avg_speed_mph"),
                 F.round(F.avg("bearing_temp_f"), 1).alias("avg_bearing_temp_f"),
                 (F.avg((F.col("speed_mph") == 0).cast("int")) >= STILL).alias("idle"))
            .withColumn("check_bearing", F.coalesce(F.col("avg_bearing_temp_f") > HOT, F.lit(False))))


def broken(name, df):
    """Ways a table breaks its contract."""
    c, out = CONTRACT[name], []
    missing = [x for x in c["required"] if x not in df.columns]
    if missing:
        return [f"{name}: missing columns {missing}"]
    if df.isEmpty():
        out.append(f"{name}: no rows") if name != "silver_rejected" else None
    for x in c["required"]:
        if n := df.where(F.col(x).isNull()).count():
            out.append(f"{name}.{x}: {n} empty")
    if c["key"] and (n := df.count() - df.select(*c["key"]).distinct().count()):
        out.append(f"{name}: {n} repeated keys")
    return out


def run(spark, root):
    root = Path(root)
    b = bronze(spark.read.schema(SCHEMA).json(str(root / "landing"))).cache()
    clean, rejected = silver(b)
    tables = {"bronze_messages": b, "silver_messages": clean.cache(), "silver_rejected": rejected.cache()}
    tables["gold_car_day"] = gold(tables["silver_messages"]).cache()
    problems = [p for n, t in tables.items() for p in broken(n, t)]
    counts = {n: t.count() for n, t in tables.items()}
    if counts["silver_messages"] + counts["silver_rejected"] != counts["bronze_messages"]:
        problems.append(f"Rows lost between bronze and silver: {counts}")
    if tables["gold_car_day"].agg(F.sum("messages")).first()[0] != counts["silver_messages"]:
        problems.append("Gold does not add up to silver")
    report = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rows": counts, "problems": problems,
              "rejected": {r["reason"]: r["count"] for r in rejected.groupBy("reason").count().collect()}}
    if not problems:                                       # bad data never replaces good data
        for n, t in tables.items():
            t.write.mode("overwrite").parquet(str(root / "tables" / n))
    for t in tables.values():
        t.unpersist()                                      # or the next run in this session would see the old data
    with open(root / "runs.jsonl", "a") as f:
        f.write(json.dumps(report) + "\n")
    return report


def session():
    return (SparkSession.builder.master("local[2]").appName("railcars").config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4").config("spark.sql.session.timeZone", "UTC").getOrCreate())


if __name__ == "__main__":
    r = run(session(), sys.argv[1] if len(sys.argv) > 1 else "data")
    print(json.dumps(r, indent=1))
    sys.exit(bool(r["problems"]))
