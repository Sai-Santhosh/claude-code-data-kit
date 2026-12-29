"""Makes up a month of railcar sensor messages, with the faults real ones have. Nothing here is real data."""
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path


def messages(cars=40, days=30, seed=7):
    r = random.Random(seed)
    out, start = [], datetime(2026, 6, 1)
    for c in range(cars):
        lat, lon, moving = r.uniform(30, 42), r.uniform(-105, -80), True
        for h in range(0, days * 24, 2):
            if r.random() < 0.06:
                moving = not moving
            speed = max(0.0, r.gauss(38, 9)) if moving else 0.0
            lat, lon = lat + speed / 4000 * r.uniform(-1, 1), lon + speed / 4000 * r.uniform(-1, 1)
            hot = c % 13 == 0 and h > 20 * 24
            m = {"message_id": f"{c}-{h}", "car_id": f"TRNX{1000 + c}", "sent_at": (start + timedelta(hours=h)).isoformat(),
                 "lat": round(lat, 5), "lon": round(lon, 5), "speed_mph": round(speed, 1), "bearing_temp_f": round(r.gauss(190 if hot else 110, 8), 1)}
            x = r.random()
            if x < 0.01:
                m["lat"], m["lon"] = 0.0, 0.0             # lost GPS
            elif x < 0.015:
                m["bearing_temp_f"] = -999.0              # broken sensor
            elif x < 0.02:
                m["car_id"] = None
            out.append(m)
            if r.random() < 0.02:
                out.append(dict(m))                        # sent twice
    r.shuffle(out)
    return out


def write(root, **k):
    p = Path(root) / "landing"
    p.mkdir(parents=True, exist_ok=True)
    (p / "2026-06.jsonl").write_text("\n".join(json.dumps(m) for m in messages(**k)))


if __name__ == "__main__":
    write(sys.argv[1] if len(sys.argv) > 1 else "data")
