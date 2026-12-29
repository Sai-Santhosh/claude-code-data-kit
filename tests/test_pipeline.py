from datetime import datetime

import pytest

from pipeline import run as p
from pipeline.sample import write


@pytest.fixture(scope="session")
def spark():
    return p.session()


def rows(spark, *r):
    base = dict(message_id="1", car_id="A", sent_at=datetime(2026, 6, 1, 1), lat=35.0, lon=-90.0, speed_mph=0.0, bearing_temp_f=100.0)
    return spark.createDataFrame([tuple({**base, **x}.values()) for x in r], p.SCHEMA)


def test_bad_rows_are_kept_with_a_reason(spark):
    clean, bad = p.silver(rows(spark, {}, {}, {"message_id": "2", "car_id": None}, {"message_id": "3", "speed_mph": 900.0}, {"message_id": "4", "sent_at": None}))
    assert [r.message_id for r in clean.collect()] == ["1"]
    assert sorted(r.reason for r in bad.collect()) == ["bad speed", "duplicate", "no car", "no time"]


def test_one_broken_sensor_does_not_lose_the_message(spark):
    r = {x.message_id: x for x in p.silver(rows(spark, {"bearing_temp_f": -999.0}, {"message_id": "2", "lat": 0.0, "lon": 0.0}))[0].collect()}
    assert r["1"].bearing_temp_f is None and r["1"].lat == 35.0
    assert r["2"].lat is None and r["2"].lon is None and r["2"].bearing_temp_f == 100.0


def test_gold_matches_a_day_worked_out_by_hand(spark):
    d = rows(spark, {"bearing_temp_f": 180.0}, {"message_id": "2", "bearing_temp_f": 170.0}, {"message_id": "3", "bearing_temp_f": None},
             {"message_id": "4", "speed_mph": 40.0, "bearing_temp_f": None}, {"message_id": "5", "car_id": "B", "bearing_temp_f": None, "speed_mph": 10.0})
    g = {r.car_id: r for r in p.gold(d).collect()}
    assert (g["A"].messages, g["A"].avg_speed_mph, g["A"].avg_bearing_temp_f, g["A"].idle, g["A"].check_bearing) == (4, 10.0, 175.0, True, True)
    assert g["B"].idle is False and g["B"].check_bearing is False


def test_contract_catches_repeats_and_empties(spark):
    assert p.broken("silver_messages", rows(spark, {}, {"car_id": None})) == ["silver_messages.car_id: 1 empty", "silver_messages: 1 repeated keys"]


def test_full_run_adds_up_and_bad_data_replaces_nothing(spark, tmp_path):
    write(tmp_path, cars=14, days=25)
    r = p.run(spark, tmp_path)
    assert r["problems"] == [] and r["rows"]["silver_messages"] + r["rows"]["silver_rejected"] == r["rows"]["bronze_messages"]
    hot = spark.read.parquet(str(tmp_path / "tables/gold_car_day")).where("check_bearing").select("car_id").distinct().collect()
    assert sorted(x.car_id for x in hot) == ["TRNX1000", "TRNX1013"]
    (tmp_path / "landing/2026-06.jsonl").write_text("not json")
    assert p.run(spark, tmp_path)["problems"]
    assert spark.read.parquet(str(tmp_path / "tables/silver_messages")).count() == r["rows"]["silver_messages"]
