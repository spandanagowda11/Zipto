"""Exhaustive raw data audit for Zippto Night Owl v1.1 (uses only Python stdlib)."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
OUT_JSON = Path(__file__).resolve().parents[1] / "data" / "processed" / "raw_audit.json"


def load_csv(name: str) -> tuple[list[str], list[dict[str, str]]]:
    with (RAW_DIR / name).open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def main() -> None:
    report: dict = {}

    # Load dimension tables
    _, customers = load_csv("customers.csv")
    _, stores = load_csv("stores.csv")
    _, riders = load_csv("riders.csv")
    _, exp = load_csv("experiment_assignment.csv")
    _, cost_rider = load_csv("cost_rider_by_hour.csv")
    cost_sheet = json.loads((RAW_DIR / "cost_sheet.json").read_text(encoding="utf-8"))

    cust_ids = {r["customer_id"] for r in customers}
    store_map = {r["store_id"]: r for r in stores}
    rider_map = {r["rider_id"]: r for r in riders}
    exp_map = {r["customer_id"]: r for r in exp}

    report["dimensions"] = {
        "customers_rows": len(customers),
        "customers_unique_ids": len(cust_ids),
        "customers_cities": dict(Counter(r["city"] for r in customers)),
        "customers_signup_min": min(r["signup_date"] for r in customers),
        "customers_signup_max": max(r["signup_date"] for r in customers),
        "stores_rows": len(stores),
        "stores_unique_ids": len(store_map),
        "stores_night_enabled_by_city": {
            c: {
                "enabled": sum(1 for r in stores if r["city"] == c and r["night_enabled"] == "True"),
                "disabled": sum(1 for r in stores if r["city"] == c and r["night_enabled"] == "False"),
            }
            for c in sorted({r["city"] for r in stores})
        },
        "riders_rows": len(riders),
        "riders_unique_ids": len(rider_map),
        "riders_by_city": dict(Counter(r["city"] for r in riders)),
        "experiment_rows": len(exp),
        "experiment_unique_ids": len(exp_map),
        "experiment_groups": dict(Counter(r["experiment_group"] for r in exp)),
        "experiment_assigned_at": dict(Counter(r["assigned_at"] for r in exp)),
        "customers_without_exp": len(cust_ids - set(exp_map)),
        "exp_without_customers": len(set(exp_map) - cust_ids),
        "cost_sheet": cost_sheet,
        "cost_rider_rows": len(cost_rider),
    }

    # Load orders
    order_fields, orders = load_csv("orders.csv")
    report["orders_raw_rows"] = len(orders)
    report["orders_columns"] = order_fields

    # Track issues
    full_row_counter = Counter(tuple(r[k] for k in order_fields) for r in orders)
    exact_dup_extra_rows = sum(c - 1 for c in full_row_counter.values() if c > 1)
    exact_dup_groups = sum(1 for c in full_row_counter.values() if c > 1)

    oid_counter = Counter(r["order_id"] for r in orders)
    oid_dup_extra_rows = sum(c - 1 for c in oid_counter.values() if c > 1)
    oid_dup_ids = [oid for oid, c in oid_counter.items() if c > 1]

    # Check if any duplicate order_id has differing columns!
    oid_rows = defaultdict(list)
    for r in orders:
        if oid_counter[r["order_id"]] > 1:
            oid_rows[r["order_id"]].append(r)

    non_exact_oid_dups = []
    for oid, rows in oid_rows.items():
        uniq = {tuple(x[k] for k in order_fields) for x in rows}
        if len(uniq) > 1:
            non_exact_oid_dups.append((oid, len(rows), len(uniq)))

    # Field profiling
    city_counts = Counter(r["city"] for r in orders)
    source_counts = Counter(r["source_system"] for r in orders)
    status_counts = Counter(r["status"] for r in orders)
    is_test_counts = Counter(r["is_test"] for r in orders)
    promo_counts = Counter(r["promo_code"] for r in orders)
    promised_counts = Counter(r["promised_minutes"] for r in orders)
    deliv_fee_counts = Counter(r["delivery_fee"] for r in orders)
    null_counts = {k: sum(1 for r in orders if r[k] == "" or r[k] is None) for k in order_fields}

    # Timestamp formats & UTC vs IST
    ts_patterns = Counter()
    source_x_tz = Counter()
    for r in orders:
        ts = r["created_at"]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", ts):
            pat = "ISO_UTC_Z"
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", ts):
            pat = "SPACE_NAIVE"
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+05:30", ts):
            pat = "ISO_IST"
        else:
            pat = f"OTHER:{ts[:25]}"
        ts_patterns[pat] += 1
        source_x_tz[(r["source_system"], pat)] += 1

    # Numeric edge cases
    neg_gmv_by_status = Counter()
    zero_gmv_by_status = Counter()
    disc_gt_gmv = 0
    neg_disc = 0
    neg_fee = 0
    neg_deliv_min = 0
    zero_deliv_min = 0
    high_deliv_min = 0
    delivered_missing_min = 0
    refund_id_suffix_mismatch = 0
    orphan_cust = 0
    orphan_store = 0
    orphan_rider = 0
    city_vs_store_mismatch_raw = 0
    city_vs_store_mismatch_norm = 0
    city_vs_cust_mismatch_norm = 0
    city_vs_rider_mismatch_norm = 0

    norm_map = {
        "bengaluru": "Bengaluru",
        "bangalore": "Bengaluru",
        "blr": "Bengaluru",
        "mumbai": "Mumbai",
        "bombay": "Mumbai",
        "mum": "Mumbai",
        "gurugram": "Gurugram",
        "gurgaon": "Gurugram",
        "ggn": "Gurugram",
        "hyderabad": "Hyderabad",
        "hyd": "Hyderabad",
    }

    def norm_city(s: str) -> str:
        k = s.strip().lower()
        return norm_map.get(k, f"UNMAPPED:{s!r}")

    test_cust_ids = set()
    test_by_status = Counter()
    test_oid_prefixes = Counter()
    dup_by_status = Counter()
    for oid, rows in oid_rows.items():
        dup_by_status[rows[0]["status"]] += len(rows) - 1

    # Track refund linkage
    delivered_base_ids = set()
    all_non_refund_base_ids = set()
    refund_rows = []
    non_delivered_statuses = defaultdict(list)

    # Check suspicious customer_id patterns (e.g., TEST, C999, etc.)
    weird_cust_ids = Counter()
    weird_store_ids = Counter()
    weird_rider_ids = Counter()
    weird_order_ids = Counter()

    # Check date range after IST conversion
    ist_dates = []
    raw_hours_utc_z = Counter()
    ist_hours_utc_z = Counter()
    ist_hours_naive = Counter()
    raw_tz_mismatch_night_flag = 0
    utc_z_promised_vs_raw_hr = Counter()
    utc_z_promised_vs_ist_hr = Counter()
    naive_promised_vs_hr = Counter()
    night_on_disabled_store = 0
    night_on_disabled_store_post_launch = 0
    night_pre_launch = 0
    launch_dt = datetime(2026, 9, 28, 0, 0, 0)

    unmapped_cities = Counter()
    for r in orders:
        oid = r["order_id"]
        st = r["status"]
        gmv = float(r["gmv"])
        disc = float(r["discount"])
        fee = float(r["delivery_fee"])
        pm = int(r["promised_minutes"])
        dm_raw = r["delivered_minutes"]
        is_t = r["is_test"]

        nc = norm_city(r["city"])
        if nc.startswith("UNMAPPED:"):
            unmapped_cities[r["city"]] += 1

        if not re.fullmatch(r"C\d{6}", r["customer_id"]):
            weird_cust_ids[r["customer_id"]] += 1
        if r["customer_id"] not in cust_ids:
            orphan_cust += 1
        if r["store_id"] not in store_map:
            orphan_store += 1
            weird_store_ids[r["store_id"]] += 1
        if r["rider_id"] not in rider_map:
            orphan_rider += 1
            weird_rider_ids[r["rider_id"]] += 1

        if r["store_id"] in store_map:
            sc = store_map[r["store_id"]]["city"]
            if r["city"] != sc:
                city_vs_store_mismatch_raw += 1
            if nc != sc:
                city_vs_store_mismatch_norm += 1
        if r["customer_id"] in cust_ids:
            pass
        if r["rider_id"] in rider_map and nc != rider_map[r["rider_id"]]["city"]:
            city_vs_rider_mismatch_norm += 1

        if is_t == "True":
            test_cust_ids.add(r["customer_id"])
            test_by_status[st] += 1
            test_oid_prefixes[oid[:4]] += 1
        elif "TEST" in oid.upper() or "TEST" in r["customer_id"].upper():
            weird_order_ids[oid] += 1

        if gmv < 0:
            neg_gmv_by_status[st] += 1
        elif gmv == 0:
            zero_gmv_by_status[st] += 1
        if disc > gmv and gmv > 0:
            disc_gt_gmv += 1
        if disc < 0:
            neg_disc += 1
        if fee < 0:
            neg_fee += 1
        if dm_raw == "":
            if st == "DELIVERED":
                delivered_missing_min += 1
        else:
            dm = float(dm_raw)
            if dm < 0:
                neg_deliv_min += 1
            elif dm == 0:
                zero_deliv_min += 1
            elif dm > 60:
                high_deliv_min += 1

        if st == "REFUNDED":
            refund_rows.append(r)
            if not oid.endswith("-R"):
                refund_id_suffix_mismatch += 1
        else:
            all_non_refund_base_ids.add(oid)
            if st == "DELIVERED":
                delivered_base_ids.add(oid)
            else:
                non_delivered_statuses[st].append(r)

        ts = r["created_at"]
        if ts.endswith("Z"):
            dt_utc = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
            dt_ist = dt_utc + timedelta(hours=5, minutes=30)
            raw_hours_utc_z[dt_utc.hour] += 1
            ist_hours_utc_z[dt_ist.hour] += 1
            if (dt_utc.hour < 4) != (dt_ist.hour < 4):
                raw_tz_mismatch_night_flag += 1
            if st == "DELIVERED" and dt_ist >= launch_dt:
                utc_z_promised_vs_raw_hr[(dt_utc.hour < 4, pm)] += 1
                utc_z_promised_vs_ist_hr[(dt_ist.hour < 4, pm)] += 1
        else:
            dt_ist = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            ist_hours_naive[dt_ist.hour] += 1
            if st == "DELIVERED" and dt_ist >= launch_dt:
                naive_promised_vs_hr[(dt_ist.hour < 4, pm)] += 1

        ist_dates.append(dt_ist)
        if st == "DELIVERED" and dt_ist.hour < 4:
            if dt_ist < launch_dt:
                night_pre_launch += 1
            if r["store_id"] in store_map and store_map[r["store_id"]]["night_enabled"] != "True":
                night_on_disabled_store += 1
                if dt_ist >= launch_dt:
                    night_on_disabled_store_post_launch += 1

    # Check refund base IDs
    refund_base_ids = [r["order_id"][:-2] if r["order_id"].endswith("-R") else r["order_id"] for r in refund_rows]
    refund_orphan_vs_all = sum(1 for b in refund_base_ids if b not in all_non_refund_base_ids)
    refund_orphan_vs_deliv = sum(1 for b in refund_base_ids if b not in delivered_base_ids)
    refund_dup_base = sum(c - 1 for c in Counter(refund_base_ids).values() if c > 1)
    refund_unique_base = len(set(refund_base_ids))

    # Compare refund GMV with original order GMV
    orig_map = {}
    for r in orders:
        if r["status"] == "DELIVERED":
            orig_map[r["order_id"]] = float(r["gmv"])
    full_refund_match = 0
    partial_refund = 0
    over_refund = 0
    refund_test = sum(1 for r in refund_rows if r["is_test"] == "True")
    refund_on_test_orig = 0
    test_oids = {r["order_id"] for r in orders if r["is_test"] == "True"}
    for r in refund_rows:
        b = r["order_id"][:-2] if r["order_id"].endswith("-R") else r["order_id"]
        if b in test_oids:
            refund_on_test_orig += 1
        if b in orig_map:
            rg = -float(r["gmv"])
            og = orig_map[b]
            if abs(rg - og) < 0.02:
                full_refund_match += 1
            elif rg < og:
                partial_refund += 1
            else:
                over_refund += 1

    # Deduplicated refund check
    seen_oids = set()
    dedup_rows = []
    for r in orders:
        if r["order_id"] not in seen_oids:
            seen_oids.add(r["order_id"])
            dedup_rows.append(r)

    # Check if customers table city matches orders city
    cust_city = {r["customer_id"]: r["city"] for r in customers}
    for r in dedup_rows:
        if r["customer_id"] in cust_city and norm_city(r["city"]) != cust_city[r["customer_id"]]:
            city_vs_cust_mismatch_norm += 1

    # Overlap between duplicates, test orders, refunds, cancelled
    overlap_counter = Counter()
    seen_exact = set()
    for r in orders:
        key = tuple(r[k] for k in order_fields)
        is_dup = key in seen_exact
        seen_exact.add(key)
        overlap_counter[(is_dup, r["is_test"], r["status"], r["created_at"].endswith("Z"))] += 1

    report["data_quality"] = {
        "exact_dup_extra_rows": exact_dup_extra_rows,
        "exact_dup_groups": exact_dup_groups,
        "oid_dup_extra_rows": oid_dup_extra_rows,
        "non_exact_oid_dups_count": len(non_exact_oid_dups),
        "non_exact_oid_dups_sample": non_exact_oid_dups[:10],
        "dup_by_status": dict(dup_by_status),
        "city_counts_raw": dict(city_counts.most_common()),
        "unmapped_cities": dict(unmapped_cities),
        "source_counts": dict(source_counts),
        "status_counts": dict(status_counts),
        "is_test_counts": dict(is_test_counts),
        "test_by_status": dict(test_by_status),
        "test_oid_prefixes": dict(test_oid_prefixes.most_common(10)),
        "test_cust_ids_count": len(test_cust_ids),
        "test_cust_ids_sample": sorted(test_cust_ids)[:15],
        "weird_order_ids_not_flagged_test": dict(weird_order_ids.most_common(10)),
        "weird_cust_ids": dict(weird_cust_ids.most_common(10)),
        "weird_store_ids": dict(weird_store_ids.most_common(10)),
        "weird_rider_ids": dict(weird_rider_ids.most_common(10)),
        "orphan_cust": orphan_cust,
        "orphan_store": orphan_store,
        "orphan_rider": orphan_rider,
        "city_vs_store_mismatch_raw": city_vs_store_mismatch_raw,
        "city_vs_store_mismatch_norm": city_vs_store_mismatch_norm,
        "city_vs_cust_mismatch_norm_dedup": city_vs_cust_mismatch_norm,
        "city_vs_rider_mismatch_norm": city_vs_rider_mismatch_norm,
        "promo_counts": dict(promo_counts),
        "promised_counts": dict(promised_counts),
        "deliv_fee_counts": dict(deliv_fee_counts),
        "null_counts": null_counts,
        "ts_patterns": dict(ts_patterns),
        "source_x_tz": {f"{k[0]}|{k[1]}": v for k, v in source_x_tz.items()},
        "raw_tz_mismatch_night_flag": raw_tz_mismatch_night_flag,
        "utc_z_promised_vs_raw_hr": {str(k): v for k, v in sorted(utc_z_promised_vs_raw_hr.items())},
        "utc_z_promised_vs_ist_hr": {str(k): v for k, v in sorted(utc_z_promised_vs_ist_hr.items())},
        "naive_promised_vs_hr": {str(k): v for k, v in sorted(naive_promised_vs_hr.items())},
        "ist_min": min(ist_dates).isoformat(),
        "ist_max": max(ist_dates).isoformat(),
        "night_pre_launch_delivered": night_pre_launch,
        "night_on_disabled_store_delivered": night_on_disabled_store,
        "night_on_disabled_store_post_launch": night_on_disabled_store_post_launch,
        "neg_gmv_by_status": dict(neg_gmv_by_status),
        "zero_gmv_by_status": dict(zero_gmv_by_status),
        "disc_gt_gmv": disc_gt_gmv,
        "neg_disc": neg_disc,
        "neg_fee": neg_fee,
        "neg_deliv_min": neg_deliv_min,
        "zero_deliv_min": zero_deliv_min,
        "high_deliv_min": high_deliv_min,
        "delivered_missing_min": delivered_missing_min,
        "refund_rows_total": len(refund_rows),
        "refund_unique_base": refund_unique_base,
        "refund_dup_base": refund_dup_base,
        "refund_id_suffix_mismatch": refund_id_suffix_mismatch,
        "refund_orphan_vs_all": refund_orphan_vs_all,
        "refund_orphan_vs_deliv": refund_orphan_vs_deliv,
        "refund_full_match": full_refund_match,
        "refund_partial": partial_refund,
        "refund_over": over_refund,
        "refund_is_test": refund_test,
        "refund_on_test_orig": refund_on_test_orig,
        "overlap_breakdown": {str(k): v for k, v in sorted(overlap_counter.items())},
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
