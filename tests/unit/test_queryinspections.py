import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "maximo_scripts" / "queryinspections" / "QUERYINSPECTIONS.py"
_spec = importlib.util.spec_from_file_location("queryinspections", SCRIPT)
qi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qi)

BASE = {"date_from": "2026-11-01", "date_to": "2026-11-30"}


def query(**params):
    return qi.build_query({**BASE, **params}, "GERENTE1")


def error_code(**params):
    with pytest.raises(qi.ParamError) as exc:
        qi.build_query(params, "GERENTE1")
    return exc.value.code


def test_defaults():
    q = query()
    assert q["date_field"] == "createdate"
    assert (q["page"], q["page_size"], q["offset"]) == (1, qi.DEFAULT_PAGE_SIZE, 0)
    assert q["fields"][:5] == list(qi.KEY_FIELDS)
    assert set(q["fields"]) == set(qi.DEFAULT_FIELDS) | set(qi.KEY_FIELDS)
    assert q["filters"] == {}
    assert q["order_by"] == "createdate desc, resultnum"
    assert not q["include_answers"] and not q["action_required"]


def test_date_to_inclusive():
    q = query(date_field="duedate")
    assert [(o, a, d.isoformat()) for o, a, d in q["binds"][:2]] == [
        ("INSPECTIONRESULT", "DUEDATE", "2026-11-01"),
        ("INSPECTIONRESULT", "DUEDATE", "2026-12-01"),
    ]
    assert q["where"].startswith("duedate >= :1 and duedate < :2")


def test_dates_required_unless_keys():
    assert error_code() == "required"
    assert error_code(date_from="2026-01-01") == "required"
    q = qi.build_query({"resultnums": "1001, 1002"}, "GERENTE1")
    assert q["date_from"] is None and q["filters"]["resultnums"] == ["1001", "1002"]
    assert "resultnum in (:1, :2)" in q["where"]
    q = qi.build_query({"wonums": "1633980"}, "GERENTE1")
    assert q["date_from"] is None and q["filters"]["wonums"] == ["1633980"]
    assert error_code(date_from="2025-01-01", date_to="2026-01-02") == "range_too_large"
    assert error_code(date_from="2026-02-01", date_to="2026-01-01") == "invalid_range"
    assert error_code(**BASE, date_field="entereddate") == "invalid_date_field"
    many = ",".join(str(i) for i in range(qi.MAX_KEYS + 1))
    assert error_code(wonums=many) == "too_many_values"


def test_wonums_match_parent_or_reference():
    q = query(wonums="1633980,1634009")
    assert (
        "(parent in (:3, :4) or (referenceobject = 'WORKORDER'"
        " and referenceobjectid in (:5, :6)))" in q["where"]
    )
    assert q["binds"][2:6] == [
        ("INSPECTIONRESULT", "PARENT", "1633980"),
        ("INSPECTIONRESULT", "PARENT", "1634009"),
        ("INSPECTIONRESULT", "REFERENCEOBJECTID", "1633980"),
        ("INSPECTIONRESULT", "REFERENCEOBJECTID", "1634009"),
    ]


def test_list_filters_and_asset_attribute():
    q = query(assetnum="moi0012", status="COMPLETED", inspformnum="1001")
    assert q["filters"] == {
        "inspformnum": ["1001"],
        "status": ["COMPLETED"],
        "assetnum": ["MOI0012"],
    }
    assert "asset in (:5)" in q["where"]
    assert ("INSPECTIONRESULT", "ASSET", "MOI0012") in q["binds"]
    many = ",".join(f"S{i}" for i in range(qi.MAX_LIST_VALUES + 1))
    assert error_code(**BASE, status=many) == "too_many_values"


def test_authorized_sites_explicit_without_siteid():
    q = qi.build_query(BASE, "GERENTE1", ["FABRICA", "MINA"])
    assert "siteid in (:3, :4)" in q["where"]
    assert "siteid" not in q["filters"]
    q = qi.build_query({**BASE, "siteid": "fabrica"}, "GERENTE1", ["FABRICA", "MINA"])
    assert q["filters"]["siteid"] == ["FABRICA"]


def test_text_searches_form_name():
    q = query(text="moinho rolos")
    assert q["filters"]["text"] == ["MOINHO", "ROLOS"]
    assert "exists (select 1 from inspectionform f" in q["where"]
    assert "f.revision = inspectionresult.revision" in q["where"]
    assert "upper(f.name) like :3 and upper(f.name) like :4" in q["where"]
    assert q["binds"][2:4] == [
        ("INSPECTIONFORM", "NAME", "%MOINHO%"),
        ("INSPECTIONFORM", "NAME", "%ROLOS%"),
    ]
    assert error_code(**BASE, text="50%") == "invalid_text"


def test_action_required_filters_results():
    q = query(action_required="Y")
    assert q["filters"]["action_required"] is True
    assert "exists (select 1 from inspfieldresult a" in q["where"]
    assert "a.actionrequired = 1" in q["where"]
    assert error_code(**BASE, action_required="talvez") == "invalid_flag"


def test_site_auth_last():
    q = query(text="correia", action_required="Y")
    assert q["binds"][-2:] == [("GROUPUSER", "USERID", "GERENTE1")] * 2
    assert q["where"].endswith("where sa.groupname = gu.groupname and gu.userid = :5))")


def test_answers_cap_page():
    q = query(include_answers="Y")
    assert q["include_answers"] and q["page_size"] == qi.MAX_ANSWERS_PAGE_SIZE
    assert error_code(**BASE, include_answers="Y", page_size="51") == "out_of_range"
    assert query(page_size="500")["page_size"] == 500


def test_fields_and_plan_read():
    q = query(fields="status,assetnum")
    assert q["fields"] == [*qi.KEY_FIELDS, "status", "assetnum"]
    assert error_code(**BASE, fields="wonum") == "unknown_field"
    assert set(qi.DEFAULT_FIELDS) <= set(qi.FIELD_TYPES)
    read, aliases, types, unavailable = qi.plan_read(
        ["resultnum", "assetnum", "reviewer"], lambda name: name != "reviewer"
    )
    assert read == ["resultnum", "asset"]
    assert aliases == {"asset": "assetnum"}
    assert types == {"resultnum": "str", "asset": "str"}
    assert unavailable == ["reviewer"]


def test_params_cover_filters():
    names = {name for name, _, _, _ in qi.LIST_FILTERS}
    names |= {"date_from", "date_to", "date_field", "wonums", "text"}
    names |= {"action_required", "include_answers", "fields", "page", "page_size"}
    assert set(qi.PARAM_NAMES) == names


ITEMS = [
    {"resultnum": "R1", "orgid": "ITAMBE", "inspformnum": "F1", "revision": 2},
    {"resultnum": "R2", "orgid": "ITAMBE", "inspformnum": "F1", "revision": 1},
]


def test_answer_query_by_page_results():
    q = qi.build_answer_query(ITEMS, ["resultnum", "orgid"], action_required=True)
    assert q["where"] == "resultnum in (:1, :2) and orgid in (:3) and actionrequired = 1"
    assert q["binds"] == [
        ("INSPFIELDRESULT", "RESULTNUM", "R1"),
        ("INSPFIELDRESULT", "RESULTNUM", "R2"),
        ("INSPFIELDRESULT", "ORGID", "ITAMBE"),
    ]
    assert q["page_size"] == qi.MAX_ANSWERS
    q = qi.build_answer_query(ITEMS, ["resultnum"], action_required=False)
    assert "actionrequired" not in q["where"]


def test_form_query_and_names_match_revision():
    q = qi.build_form_query("INSPECTIONFORM", ITEMS, ["name"], "inspformnum, revision")
    assert q["where"] == "inspformnum in (:1) and orgid in (:2)"
    forms = [
        {"orgid": "ITAMBE", "inspformnum": "F1", "revision": 1, "name": "OLD"},
        {"orgid": "ITAMBE", "inspformnum": "F1", "revision": 2, "name": "NEW"},
    ]
    items = [dict(item) for item in ITEMS]
    qi.attach_form_names(items, forms, list(qi.FORM_KEYS))
    assert [item["form_name"] for item in items] == ["NEW", "OLD"]


def test_build_answers_texts_order_and_value():
    questions = [
        {
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 2,
            "inspquestionnum": "Q1",
            "description": "VAZAMENTO?",
            "groupseq": 2.0,
        },
        {
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 2,
            "inspquestionnum": "Q2",
            "description": "ILUMINACAO",
            "groupseq": 1.0,
        },
    ]
    fields = [
        {
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 2,
            "inspquestionnum": "Q1",
            "inspfieldnum": "A",
            "description": "Resposta",
            "fieldtype": "SO",
            "measureunitid": None,
            "sequence": 1,
        },
        {
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 2,
            "inspquestionnum": "Q2",
            "inspfieldnum": "B",
            "description": "Lux",
            "fieldtype": "SE",
            "measureunitid": "LUX",
            "sequence": 1,
        },
    ]
    rows = [
        {
            "resultnum": "R1",
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 2,
            "inspquestionnum": "Q1",
            "inspfieldnum": "A",
            "inspfieldresultnum": "10",
            "txtresponse": "NAO CONFORME",
            "comments": "vazando",
            "actionrequired": True,
            "fupobject": "WORKORDER",
            "fupobjectid": "1634020",
        },
        {
            "resultnum": "R1",
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 2,
            "inspquestionnum": "Q2",
            "inspfieldnum": "B",
            "inspfieldresultnum": "11",
            "txtresponse": None,
            "numresponse": 120.0,
            "actionrequired": False,
        },
        {
            "resultnum": "R9",
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 7,
            "inspquestionnum": "Q1",
            "inspfieldnum": "A",
            "inspfieldresultnum": "12",
            "txtresponse": "OK",
        },
    ]
    keys = list(qi.FORM_KEYS)
    by_result = qi.build_answers(rows, questions, fields, keys, keys)
    r1 = by_result[("ITAMBE", "R1")]
    # Form order: question groupseq first.
    assert [a["question"] for a in r1] == ["ILUMINACAO", "VAZAMENTO?"]
    assert r1[0]["response"] == 120.0 and r1[0]["unit"] == "LUX"
    assert r1[1]["response"] == "NAO CONFORME" and r1[1]["comments"] == "vazando"
    assert r1[1]["actionrequired"] is True and r1[1]["fupobjectid"] == "1634020"
    # Unknown revision: answer kept, texts missing.
    r9 = by_result[("ITAMBE", "R9")]
    assert r9[0]["question"] is None and r9[0]["response"] == "OK"

    items = [dict(item) for item in ITEMS]
    qi.attach_answers(items, by_result)
    assert len(items[0]["answers"]) == 2 and items[1]["answers"] == []


def test_build_answers_without_orgid_in_form_objects():
    # INSPQUESTION may not expose orgid: match on the keys the object has.
    questions = [
        {"inspformnum": "F1", "revision": 1, "inspquestionnum": "Q1", "description": "LIMPEZA"}
    ]
    rows = [
        {
            "resultnum": "R1",
            "orgid": "ITAMBE",
            "inspformnum": "F1",
            "revision": 1,
            "inspquestionnum": "Q1",
            "inspfieldnum": "A",
            "txtresponse": "SIM",
        }
    ]
    by_result = qi.build_answers(rows, questions, [], ["inspformnum", "revision"], [])
    assert by_result[("ITAMBE", "R1")][0]["question"] == "LIMPEZA"


def test_answer_value_first_non_null():
    assert qi.answer_value({"txtresponse": None, "numresponse": 0.0}) == 0.0
    assert qi.answer_value({"dateresponse": "2026-11-27T10:00:00"}) == "2026-11-27T10:00:00"
    assert qi.answer_value({}) is None


def test_response_flags_only_when_requested():
    q = query()
    r = qi.build_response(q, 0, [], [])
    assert "answers_truncated" not in r and r["fields_unavailable"] == []
    q = query(include_answers="Y")
    r = qi.build_response(q, 1, [{"resultnum": "R1"}], ["reviewer"], True)
    assert r["answers_truncated"] is True and r["fields_unavailable"] == ["reviewer"]
    assert r["total"] == 1 and r["filters"] == {}
