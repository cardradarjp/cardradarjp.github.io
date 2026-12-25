"""Frozen #154 manifest, plan and response checks only. No transport."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

BASE = "10aa1844884896ba144fd6a2c21edbd6172c2fb9"
GROUPS = {
    "O1": "ds_otaroad_chuo ds_nipponbashi ds_nipponbashi2 ds_nipponbashi3 ds_namba_nansan hareruya2namba namba_clabo nipponbashi_lab girafull_namba girafull_o_n girafullotarodo amtaf_shop cardshop_gotcha kuro_tcg mimi_kaitori preyz_n_honten",
    "O2": "preyz_otaroad art_card_ cardbox_japan magi_otaroad maginipponbashi fc_nipponbashi sunrisecardshop ado_renalinemax tc_nanba chanpion2877 vshacho tontontcg_osaka hikicardosaka lotus_osakaten torecaline2 torecaline1 torekadouraku",
    "O3": "torecabomb hbstnipponbashi fullaheadosaka pozcket_ptc ninnin_osaka toreca_pike clever_osaka cardstock_kt card_daburea oldcard_topsun card_shop_n kaitori_k1 baseclovenamba cardshop_allium torekayajin torecamaison",
    "O4": "meets_tcg_osaka kirin250428 cardshop_nest15 supportchance_ poem_pokeca torekanain dream_osaka_ tcg_torejaras kaitorigorira2 bar_unknown osaka_193tcg",
    "N1": "pokekax lhub_osaka meets_chuo pdg_osaka cardshop_joe_2 amakudari_cards amenity_nmb pop_town_namba arashi_nippon_ ys_nanba3 card_hatti lotus_minamiten ninnnin_osaka2 magi_osakanamba magi_namba_st br_osaka_namba vaultosaka",
    "N2": "vaultosaka2nd torekaququ n_g2011pokeka cardshopjay cardia_jp kirin_otaroad torepicard madcardshop rojiuraotaroad otaro_labo ninnihonbashi15 nanba2_labo preyz_nanba honpo_bee001 honpo_bee_bt homuhomu_3150 torecabianco",
    "N3": "supportchance2 tcgailand_osaka torecainfinity1 card_raise torecachance torepa_ponbashi bm_namba card__monster kaitoriaiai bookoffnmb_card torekamirai3 obachan_kaitori",
    "D": "ds_otaroad_chuo ds_nipponbashi ds_nipponbashi2 ds_nipponbashi3 ds_namba_nansan",
    "D2": "ds_nipponbashi2",
    "AM": "amtaf_shop",
    "KU": "kuro_tcg",
    "GO": "cardshop_gotcha",
    "CL": "namba_clabo nipponbashi_lab otaro_labo nanba2_labo",
    "NI": "ninnin_osaka ninnnin_osaka2 ninnihonbashi15",
    "OB": "obachan_kaitori",
}
RULES = {
    "I": "has:images -is:retweet",
    "F": "(ポケカ OR ポケモンカード OR Pokemon) (買取 OR 買取表 OR WANTED OR 買取募集 OR 最低保証) has:images -is:retweet",
    "W": "((買取 OR WANTED OR 最低保証 OR 買取リスト) OR ((ポケカ OR ポケモンカード OR Pokemon) 募集)) has:images -is:retweet",
}
STAGES = dict(A="W", B="F", C="I", D="W")
MAIN = ("O1", "O2", "O3", "O4", "N1", "N2", "N3")
EXTRA = ("D", "D2", "AM", "KU", "GO", "CL", "NI", "OB")
UTC = timezone.utc
JST = timezone(timedelta(hours=9))
HOUR = timedelta(hours=1)
TIMEOUT = 20
WARNING = "実費上限の保証なし。Countsでは真の再現率・適合率は不明。"


class Stop(Exception):
    pass


def check(ok, message):
    if not ok:
        raise Stop(message)


def now():
    return datetime.now(UTC)


def stamp(t):
    return t.isoformat().replace("+00:00", "Z")


def parse(s):
    check(isinstance(s, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.0+)?Z", s), "UTC required")
    t = datetime.fromisoformat(s[:-1] + "+00:00")
    check(t.utcoffset() == timedelta(0) and not t.microsecond, "invalid timestamp")
    return t


def manifest():
    names = {k: v.split() for k, v in GROUPS.items()}
    check(tuple(names) == MAIN + EXTRA, "group order")
    check([len(names[k]) for k in MAIN] == [16, 17, 16, 11, 17, 17, 12], "sizes")
    accounts = {x for k in MAIN for x in names[k]}
    check(len(accounts) == 106 and all(re.fullmatch("[a-z0-9_]{1,15}", x)
                                       for x in accounts), "handles")
    major = [x for k in EXTRA if k != "D2" for x in names[k]]
    check(len(set(major)) == len(major) == 16 and set(major) <= accounts
          and names["D2"] == ["ds_nipponbashi2"] and names["D2"][0] in names["D"],
          "major groups")
    return names


def plan(t):
    check(not t.second and not t.microsecond, "T0 must be a whole minute")
    end = t - timedelta(minutes=1)
    start = end - 167 * HOUR
    times = dict(t0=t, start=start, end=end, deadline=t + timedelta(minutes=54))
    window = {k: stamp(v) for k, v in times.items()}
    names = manifest()
    stages = {}
    for stage, rule in STAGES.items():
        queries = {}
        for k in EXTRA if stage == "D" else MAIN:
            q = "(" + " OR ".join("from:" + x for x in names[k]) + ") " + RULES[rule]
            size = len(q.encode())
            check(size <= 500 and len(q) <= 512, "query length")
            queries[k] = dict(query=q, chars=len(q), bytes=size, accounts=len(names[k]))
        n = len(queries)
        item = dict(stage=stage, rule=rule, queries=queries, attempts_max=n,
                    usd=n * 5 / 1000, yen=n * 9 / 10, reserve_usd=0.05)
        raw = json.dumps([BASE, window, "day", item], sort_keys=True)
        item["id"] = hashlib.sha256(raw.encode()).hexdigest()
        stages[stage] = item
    return dict(base=BASE, utc=window, jst={k: v.astimezone(JST).isoformat()
                                         for k, v in times.items()},
                granularity="day", stages=stages, attempts=29, usd=0.145, yen=26.1,
                reserve_usd=0.20, reserve_yen=36, approved_yen=0, warning=WARNING)


def count_field(obj, prefix):
    names = (prefix + "post_count", prefix + "tweet_count")
    values = [obj[k] for k in names if k in obj]
    check(values, "SCHEMA_COUNT")
    check(all(type(x) is int and 0 <= x <= 2**63 - 1 for x in values), "COUNT_TYPE")
    check(len(set(values)) == 1, "COUNT_CONFLICT")
    return values[0]


def validate(payload, window):
    check(type(payload) is dict, "SCHEMA_ROOT")
    for obj in (payload, payload.get("meta")):
        check(type(obj) is dict, "SCHEMA_META")
        check("errors" not in obj and "error" not in obj, "API_ERRORS")
        check("next_token" not in obj and "pagination_token" not in obj, "PAGING")
    total = count_field(payload["meta"], "total_")
    rows = payload.get("data")
    check(type(rows) is list, "SCHEMA_DATA")
    check(len(rows) in (7, 8), "DAY_COUNT")
    cursor, end = parse(window["start"]), parse(window["end"])
    intervals = []
    for row in rows:
        check(type(row) is dict, "SCHEMA_ROW")
        try:
            a, b = parse(row.get("start")), parse(row.get("end"))
        except (Stop, ValueError, OverflowError):
            raise Stop("DAY_TIME") from None
        intervals.append((a, b, count_field(row, "")))
    daily = {}
    for a, b, value in sorted(intervals):
        check(a == cursor and a < b <= end, "DAY_GAP")
        midnight = a.replace(hour=0, minute=0, second=0) + 24 * HOUR
        check(b == min(midnight, end), "DAY_BOUNDARY")
        daily[stamp(a)] = value
        cursor = b
    check(cursor == end, "DAY_COVERAGE")
    check(sum(daily.values()) == total, "DAY_SUM")
    return daily
