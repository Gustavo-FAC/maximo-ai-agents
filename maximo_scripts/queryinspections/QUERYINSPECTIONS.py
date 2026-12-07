# QUERYINSPECTIONS - read-only inspection results and answers query, published as an
# MCP tool.
#
# Maximo Manage automation script without launch point, language Jython 2.7.
# Source of truth: maximo_scripts/queryinspections/. Never edit directly in Maximo.
#
# Code must run on Jython 2.7 and CPython 3: the pure functions below (parsing,
# validation, where clause, answer assembly) are tested by
# tests/unit/test_queryinspections.py. Java/Maximo imports live only inside runtime
# functions. No Python standard library imports: Maximo's Jython does not ship it.

# --- BEGIN COMMON (identical in every script; see tests/unit/test_script_common.py) ---

# Values that mean "parameter not informed" (literal variables need a default).
UNSET_VALUES = ("", "*")

# Required permission, checked in code. Not script variables: every variable becomes
# a tool parameter, so the caller could override authapp/authsigoption.
PERMISSION_WHERE = (
    "app = :1 and optionname = :2"
    " and groupname in (select groupname from groupuser where userid = :3)"
)

# Only sites the calling user is authorized for (defense in depth).
SITE_AUTH_WHERE = (
    "(exists (select 1 from groupuser gu, maxgroup mg"
    " where gu.groupname = mg.groupname and gu.userid = :%d and mg.authallsites = 1)"
    " or siteid in (select sa.siteid from siteauth sa, groupuser gu"
    " where sa.groupname = gu.groupname and gu.userid = :%d))"
)

# Implicit variables Maximo may inject; logged by name to learn which exist on the
# MCP path.
IMPLICIT_NAMES = ("request", "requestBody", "userInfo", "service", "httpMethod")

# Parameter "text": words that must all appear in the description.
MAX_TEXT_WORDS = 5
MIN_WORD_LENGTH = 2
MAX_TEXT_LENGTH = 100
TEXT_WHERE = "upper(description) like :%d"


class ParamError(Exception):
    def __init__(self, code, parameter, message):
        Exception.__init__(self, message)
        self.code = code
        self.parameter = parameter
        self.message = message


def to_text(value):
    # "%s" keeps unicode on Jython 2.7; str() fails on non-ASCII (accented values).
    return "%s" % (value,)


def is_unset(value):
    return value is None or to_text(value).strip() in UNSET_VALUES


class Day(object):
    """Calendar date as days since 1970-01-01 (Hinnant's civil calendar algorithms)."""

    def __init__(self, ordinal):
        self.ordinal = ordinal

    @classmethod
    def from_ymd(cls, year, month, day):
        y = year - 1 if month <= 2 else year
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (month - 3 if month > 2 else month + 9) + 2) // 5 + day - 1
        doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
        return cls(era * 146097 + doe - 719468)

    def ymd(self):
        z = self.ordinal + 719468
        era = z // 146097
        doe = z - era * 146097
        yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
        doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
        mp = (5 * doy + 2) // 153
        day = doy - (153 * mp + 2) // 5 + 1
        month = mp + 3 if mp < 10 else mp - 9
        year = yoe + era * 400 + (1 if month <= 2 else 0)
        return (year, month, day)

    def isoformat(self):
        return "%04d-%02d-%02d" % self.ymd()


def parse_iso_day(text):
    """Day from YYYY-MM-DD, or None if text is not a valid calendar date."""
    parts = text.split("-")
    if [len(part) for part in parts] != [4, 2, 2]:
        return None
    if not all(char in "0123456789" for char in "".join(parts)):
        return None
    year, month, day = [int(part) for part in parts]
    if not 1 <= month <= 12:
        return None
    value = Day.from_ymd(year, month, day)
    # Round trip rejects days that do not exist, e.g. 2026-02-30.
    return value if value.ymd() == (year, month, day) else None


def parse_date(name, raw):
    if is_unset(raw):
        raise ParamError("required", name, "%s is required (YYYY-MM-DD)." % name)
    value = parse_iso_day(to_text(raw).strip())
    if value is None:
        raise ParamError("invalid_date", name, "%s must be YYYY-MM-DD." % name)
    return value


def parse_int(name, raw, default, minimum, maximum):
    if is_unset(raw):
        return default
    text = to_text(raw).strip()
    if not text.isdigit():
        raise ParamError("invalid_integer", name, "%s must be an integer." % name)
    value = int(text)
    if value < minimum or value > maximum:
        raise ParamError(
            "out_of_range", name, "%s must be between %d and %d." % (name, minimum, maximum)
        )
    return value


def parse_list(name, raw, kind, max_items):
    if is_unset(raw):
        return []
    values = []
    for item in to_text(raw).split(","):
        item = item.strip()
        if not item:
            continue
        if kind == "int":
            if not item.isdigit():
                raise ParamError("invalid_integer", name, "%s accepts integers only." % name)
            item = int(item)
        else:
            item = item.upper()
        if item not in values:
            values.append(item)
    if len(values) > max_items:
        raise ParamError(
            "too_many_values", name, "%s accepts at most %d values." % (name, max_items)
        )
    return values


def parse_fields(raw, field_types, default_fields, key_fields):
    """Requested fields, validated against field_types; key fields always first."""
    if is_unset(raw):
        return list(default_fields)
    fields = []
    for item in to_text(raw).split(","):
        item = item.strip().lower()
        if not item:
            continue
        if item not in field_types:
            raise ParamError("unknown_field", "fields", "Unknown field: %s." % item)
        if item not in fields:
            fields.append(item)
    for index, key in enumerate(key_fields):
        if key not in fields:
            fields.insert(index, key)
    return fields


def add_in_filter(clauses, binds, obj, attribute, values):
    """Append "attribute in (:n, ...)" with one bind per value."""
    placeholders = []
    for value in values:
        binds.append((obj, attribute.upper(), value))
        placeholders.append(":%d" % len(binds))
    clauses.append("%s in (%s)" % (attribute, ", ".join(placeholders)))


def parse_text(raw):
    """Search words (upper case), each must appear in the description; [] if unset."""
    if is_unset(raw):
        return []
    text = to_text(raw).strip()
    if len(text) > MAX_TEXT_LENGTH:
        raise ParamError(
            "out_of_range", "text", "text accepts at most %d characters." % MAX_TEXT_LENGTH
        )
    if "%" in text or "_" in text:
        # Would act as LIKE wildcards; escape syntax differs between databases.
        raise ParamError("invalid_text", "text", "text must not contain % or _.")
    words = []
    for word in text.upper().split():
        if len(word) < MIN_WORD_LENGTH:
            raise ParamError(
                "invalid_text",
                "text",
                "Each word in text needs at least %d characters." % MIN_WORD_LENGTH,
            )
        if word not in words:
            words.append(word)
    if len(words) > MAX_TEXT_WORDS:
        raise ParamError(
            "too_many_values", "text", "text accepts at most %d words." % MAX_TEXT_WORDS
        )
    return words


def add_text_filter(clauses, binds, obj, words):
    """Append one "upper(description) like :n" per word, wildcards in the bind."""
    for word in words:
        binds.append((obj, "DESCRIPTION", "%" + word + "%"))
        clauses.append(TEXT_WHERE % len(binds))


def add_site_auth(clauses, binds, userid):
    binds.append(("GROUPUSER", "USERID", userid))
    binds.append(("GROUPUSER", "USERID", userid))
    clauses.append(SITE_AUTH_WHERE % (len(binds) - 1, len(binds)))


def permission_binds(app, option, userid):
    return [
        ("APPLICATIONAUTH", "APP", app),
        ("APPLICATIONAUTH", "OPTIONNAME", option),
        ("GROUPUSER", "USERID", userid),
    ]


def paging(page, page_size, total, returned):
    total_pages = (total + page_size - 1) // page_size
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "returned": returned,
        "has_more": page < total_pages,
    }


def error_response(code, parameter, message):
    return {"error": {"code": code, "parameter": parameter, "message": message}}


def collect_params(param_names, variables, body, query_param):
    """Read each parameter from literal variable, JSON body or query string.

    How the MCP Server delivers arguments is not confirmed yet, so the first source
    with a value wins. Returns (raw, sources); sources holds names, never values.
    """
    raw = {}
    sources = {}
    for name in param_names:
        value = variables.get(name)
        source = "variable"
        if is_unset(value) and body:
            value = body.get(name)
            source = "body"
        if is_unset(value) and query_param is not None:
            value = query_param(name)
            source = "query"
        raw[name] = value
        if not is_unset(value):
            sources[name] = source
    return raw, sources


# Maximo runtime (Jython only) ------------------------------------------------


def to_json(value):
    from com.ibm.json.java import JSONArray, JSONObject

    if isinstance(value, dict):
        obj = JSONObject()
        for key in value:
            obj.put(key, to_json(value[key]))
        return obj
    if isinstance(value, list):
        arr = JSONArray()
        for item in value:
            arr.add(to_json(item))
        return arr
    return value


def read_body(body):
    """Parse requestBody (String or byte[]) into a dict; None if absent or not JSON."""
    if body is None:
        return None
    try:
        from com.ibm.json.java import JSONObject

        if not hasattr(body, "strip"):
            from java.lang import String

            body = String(body, "UTF-8")
        if not body.strip().startswith("{"):
            return None
        obj = JSONObject.parse(body)
        return dict((key, obj.get(key)) for key in obj.keySet())
    except Exception:
        return None


def read_item(mbo, fields, field_types, date_format):
    item = {}
    for field in fields:
        kind = field_types[field]
        if mbo.isNull(field):
            item[field] = None
        elif kind == "date":
            item[field] = date_format.format(mbo.getDate(field))
        elif kind == "int":
            item[field] = mbo.getInt(field)
        elif kind == "float":
            item[field] = mbo.getDouble(field)
        elif kind == "bool":
            item[field] = mbo.getBoolean(field)
        else:
            item[field] = mbo.getString(field)
    return item


def format_where(user_info, where, binds):
    """Where clause with bind values set by SqlFormat (never concatenated)."""
    from java.text import SimpleDateFormat
    from psdi.mbo import SqlFormat

    # UserInfo gives SqlFormat the locale/timezone setObject needs.
    sqf = SqlFormat(user_info, where)
    day_format = SimpleDateFormat("yyyy-MM-dd")
    for index, (obj, attribute, value) in enumerate(binds):
        if isinstance(value, Day):
            sqf.setTimestamp(index + 1, day_format.parse(value.isoformat()))
        else:
            sqf.setObject(index + 1, obj, attribute, to_text(value))
    return sqf.format()


def has_permission(user_info, app, option):
    from psdi.server import MXServer

    binds = permission_binds(app, option, user_info.getUserName())
    auth_set = MXServer.getMXServer().getMboSet("APPLICATIONAUTH", user_info)
    try:
        auth_set.setWhere(format_where(user_info, PERMISSION_WHERE, binds))
        return not auth_set.isEmpty()
    finally:
        auth_set.cleanup()


def query_page(user_info, object_name, query, field_types):
    """Run query (where, binds, order_by, fields, offset, page_size): (total, items)."""
    from java.text import SimpleDateFormat
    from psdi.mbo import MboConstants
    from psdi.server import MXServer

    mboset = MXServer.getMXServer().getMboSet(object_name, user_info)
    try:
        mboset.setFlag(MboConstants.DISCARDABLE, True)
        mboset.setWhere(format_where(user_info, query["where"], query["binds"]))
        mboset.setOrderBy(query["order_by"])
        total = mboset.count()  # one SQL count; never call count() again
        items = []
        output_format = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss")
        index = query["offset"]
        end = min(total, index + query["page_size"])
        while index < end:
            mbo = mboset.getMbo(index)
            if mbo is None:
                break
            items.append(read_item(mbo, query["fields"], field_types, output_format))
            index += 1
        return total, items
    finally:
        mboset.cleanup()


def main(scope, throwable, script_name, param_names, run):
    """Run the tool against the script scope and return the response dict.

    Everything lives in locals: after the script ends, Maximo calls toString on
    every top-level binding, and a binding holding globals() recurses into
    itself (StackOverflowError -> BMXAA1649E).
    """
    service = scope.get("service")
    req = scope.get("request")
    try:
        raw, sources = collect_params(
            param_names,
            scope,
            read_body(scope.get("requestBody")),
            req.getQueryParam if req is not None else None,
        )
        # No isLoggingEnabled() on ScriptService in MAS 9.2; log_debug filters by level.
        if service is not None:
            service.log_debug(
                "%s implicit vars: %s; param sources: %s"
                % (script_name, [n for n in IMPLICIT_NAMES if scope.get(n) is not None], sources)
            )
        user_info = req.getUserInfo() if req is not None else scope.get("userInfo")
        if user_info is None:
            # Fail closed: never query without the caller's identity.
            return error_response("no_user", None, "Caller identity not available.")
        return run(user_info, raw)
    except ParamError as e:
        return error_response(e.code, e.parameter, e.message)
    except (Exception, throwable) as e:
        # Throwable: Java exceptions (e.g. NullPointerException) may bypass Exception.
        if service is not None:
            service.log_error("%s failed: %s" % (script_name, e))
        return error_response("internal_error", None, "Query failed. See Maximo log.")


# --- END COMMON ---


SCRIPT_NAME = "QUERYINSPECTIONS"
OBJECT_NAME = "INSPECTIONRESULT"
# Inspection results are work order execution data (routes and checklists): the
# caller needs read access to Work Order Tracking.
PERMISSION_APP = "WOTRACK"
PERMISSION_OPTION = "READ"

MAX_DATE_RANGE_DAYS = 366
MAX_KEYS = 50
MAX_ASSETNUMS = 50
MAX_LIST_VALUES = 20
DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 500
# Answers make each item large: smaller pages.
MAX_ANSWERS_PAGE_SIZE = 50
MAX_AUTHORIZED_SITES = 200
# Answers read for one page of results; above it, "answers_truncated" is true.
MAX_ANSWERS = 3000
# Questions / response fields read for the forms of one page (all their revisions).
MAX_FORM_ROWS = 5000

DATE_FIELDS = ("createdate", "statusdate", "duedate")
DEFAULT_DATE_FIELD = "createdate"

# Output field -> type. Only these fields can be selected. Standard INSPECTIONRESULT
# attributes; ATTRIBUTES maps an output field to its attribute when they differ.
FIELD_TYPES = {
    "resultnum": "str",
    "orgid": "str",
    "siteid": "str",
    "inspformnum": "str",
    "revision": "int",
    "status": "str",
    "statusdate": "date",
    "createdate": "date",
    "createdby": "str",
    "duedate": "date",
    "assetnum": "str",
    "location": "str",
    "referenceobject": "str",
    "referenceobjectid": "str",
    "parent": "str",
    "description": "str",
    "assignee": "str",
    "assigngroup": "str",
    "reviewer": "str",
    "fupobject": "str",
    "fupobjectid": "str",
    "inspectionresultid": "int",
}
ATTRIBUTES = {"assetnum": "asset"}
DEFAULT_FIELDS = (
    "resultnum",
    "siteid",
    "inspformnum",
    "revision",
    "status",
    "statusdate",
    "createdate",
    "duedate",
    "assetnum",
    "location",
    "referenceobject",
    "referenceobjectid",
    "parent",
    "createdby",
)
# orgid, inspformnum and revision key the form name and the answers.
KEY_FIELDS = ("resultnum", "orgid", "siteid", "inspformnum", "revision")

# Parameter -> (output field, value type, max values).
LIST_FILTERS = (
    ("siteid", "siteid", "str", MAX_LIST_VALUES),
    ("resultnums", "resultnum", "str", MAX_KEYS),
    ("inspformnum", "inspformnum", "str", MAX_LIST_VALUES),
    ("status", "status", "str", MAX_LIST_VALUES),
    ("assetnum", "assetnum", "str", MAX_ASSETNUMS),
    ("location", "location", "str", MAX_LIST_VALUES),
)

PARAM_NAMES = (
    "date_from",
    "date_to",
    "date_field",
    "siteid",
    "resultnums",
    "wonums",
    "inspformnum",
    "status",
    "assetnum",
    "location",
    "text",
    "action_required",
    "include_answers",
    "fields",
    "page",
    "page_size",
)

FLAG_TRUE = ("Y", "YES", "TRUE", "1")
FLAG_FALSE = ("N", "NO", "FALSE", "0")

# Work order of the inspection (reference object) or route parent work order.
WONUMS_WHERE = "(parent in (%s) or (referenceobject = 'WORKORDER' and referenceobjectid in (%s)))"
# Words of "text" must all appear in the form name (same revision as the result).
FORM_TEXT_WHERE = (
    "exists (select 1 from inspectionform f where f.orgid = inspectionresult.orgid"
    " and f.inspformnum = inspectionresult.inspformnum"
    " and f.revision = inspectionresult.revision and %s)"
)
FORM_TEXT_WORD = "upper(f.name) like :%d"
# Results with at least one answer flagged as requiring action (non-conformity).
ACTION_WHERE = (
    "exists (select 1 from inspfieldresult a where a.orgid = inspectionresult.orgid"
    " and a.resultnum = inspectionresult.resultnum and a.actionrequired = 1)"
)

# Form names of one page, all revisions (matched on orgid, inspformnum, revision).
FORM_OBJECT = "INSPECTIONFORM"
FORM_FIELD_TYPES = {"orgid": "str", "inspformnum": "str", "revision": "int", "name": "str"}

# Answers (one row per response field) of one page of results.
ANSWER_OBJECT = "INSPFIELDRESULT"
ANSWER_FIELD_TYPES = {
    "resultnum": "str",
    "orgid": "str",
    "inspformnum": "str",
    "revision": "int",
    "inspquestionnum": "str",
    "inspfieldnum": "str",
    "inspfieldresultnum": "str",
    "txtresponse": "str",
    "numresponse": "float",
    "dateresponse": "date",
    "comments": "str",
    "metername": "str",
    "actionrequired": "bool",
    "fupobject": "str",
    "fupobjectid": "str",
    "enteredby": "str",
    "entereddate": "date",
}
# Response attributes, first non-null is the answer.
RESPONSE_ATTRIBUTES = ("txtresponse", "numresponse", "dateresponse")

# Question and response field texts of the forms of one page.
QUESTION_OBJECT = "INSPQUESTION"
QUESTION_FIELD_TYPES = {
    "orgid": "str",
    "inspformnum": "str",
    "revision": "int",
    "inspquestionnum": "str",
    "description": "str",
    "groupseq": "float",
}
INSPFIELD_OBJECT = "INSPFIELD"
INSPFIELD_FIELD_TYPES = {
    "orgid": "str",
    "inspformnum": "str",
    "revision": "int",
    "inspquestionnum": "str",
    "inspfieldnum": "str",
    "description": "str",
    "fieldtype": "str",
    "measureunitid": "str",
    "sequence": "int",
}
# Keys of a form revision; only the ones the object has are used (data dictionary).
FORM_KEYS = ("orgid", "inspformnum", "revision")


def available_fields(candidates, exists):
    """Candidates this Maximo has, in order (exists(name) -> bool)."""
    return [name for name in candidates if exists(name)]


def rename_fields(items, aliases):
    """Rename each attribute read to its output name, in place."""
    for item in items:
        for attribute, name in aliases.items():
            if attribute in item:
                item[name] = item.pop(attribute)


def attribute_checker(object_name):
    """exists(name): True if object_name has the attribute in this Maximo."""
    from psdi.server import MXServer

    info = MXServer.getMXServer().getMaximoDD().getMboSetInfo(object_name)

    def exists(name):
        return info.getMboValueInfo(name.upper()) is not None

    return exists


def parse_flag(name, raw):
    if is_unset(raw):
        return False
    text = to_text(raw).strip().upper()
    if text in FLAG_TRUE:
        return True
    if text in FLAG_FALSE:
        return False
    raise ParamError("invalid_flag", name, "%s must be Y or N." % name)


def plan_read(fields, exists):
    """Attributes to read for the output fields: (read, aliases, types, unavailable).

    A field this Maximo lacks is left out of the items and listed in the response.
    """
    read = []
    aliases = {}
    types = {}
    unavailable = []
    for field in fields:
        attribute = ATTRIBUTES.get(field, field)
        if not exists(attribute):
            unavailable.append(field)
            continue
        read.append(attribute)
        types[attribute] = FIELD_TYPES[field]
        if attribute != field:
            aliases[attribute] = field
    return read, aliases, types, unavailable


def authorized_sites_query(userid):
    """(where, binds) for the SITE rows the user is authorized for."""
    clauses = []
    binds = []
    add_site_auth(clauses, binds, userid)
    return " and ".join(clauses), binds


def add_wonums_filter(clauses, binds, wonums):
    """Results of these work orders: the inspection's own or its route parent."""
    parents = []
    for value in wonums:
        binds.append((OBJECT_NAME, "PARENT", value))
        parents.append(":%d" % len(binds))
    references = []
    for value in wonums:
        binds.append((OBJECT_NAME, "REFERENCEOBJECTID", value))
        references.append(":%d" % len(binds))
    clauses.append(WONUMS_WHERE % (", ".join(parents), ", ".join(references)))


def add_form_text_filter(clauses, binds, words):
    """Every word must appear in the form name, wildcards in the bind."""
    parts = []
    for word in words:
        binds.append((FORM_OBJECT, "NAME", "%" + word + "%"))
        parts.append(FORM_TEXT_WORD % len(binds))
    clauses.append(FORM_TEXT_WHERE % " and ".join(parts))


def build_query(raw, userid, authorized_sites=None):
    """Validate raw parameters and build the where clause with bind values.

    Returns a dict. "binds" is a list of (object, attribute, value) in placeholder
    order; values never go into the where text. "fields" are output field names;
    run() maps them to attributes with plan_read.

    The date range is required (inspections are movement), except when resultnums
    or wonums is given and both dates are omitted: both are capped at MAX_KEYS, so
    the query stays bounded. Without siteid, authorized_sites becomes an explicit
    "siteid in (...)" (same reason as QUERYWORKORDERS).
    """
    resultnums = parse_list("resultnums", raw.get("resultnums"), "str", MAX_KEYS)
    wonums = parse_list("wonums", raw.get("wonums"), "str", MAX_KEYS)
    by_key = resultnums or wonums
    if by_key and is_unset(raw.get("date_from")) and is_unset(raw.get("date_to")):
        date_from = date_to = None
    else:
        date_from = parse_date("date_from", raw.get("date_from"))
        date_to = parse_date("date_to", raw.get("date_to"))
        if date_to.ordinal < date_from.ordinal:
            raise ParamError("invalid_range", "date_to", "date_to must be on or after date_from.")
        if date_to.ordinal - date_from.ordinal + 1 > MAX_DATE_RANGE_DAYS:
            raise ParamError(
                "range_too_large",
                "date_to",
                "Date range is limited to %d days." % MAX_DATE_RANGE_DAYS,
            )

    date_field = raw.get("date_field")
    date_field = DEFAULT_DATE_FIELD if is_unset(date_field) else to_text(date_field).strip().lower()
    if date_field not in DATE_FIELDS:
        raise ParamError(
            "invalid_date_field",
            "date_field",
            "date_field must be one of: %s." % ", ".join(DATE_FIELDS),
        )

    action_required = parse_flag("action_required", raw.get("action_required"))
    include_answers = parse_flag("include_answers", raw.get("include_answers"))
    max_page_size = MAX_ANSWERS_PAGE_SIZE if include_answers else MAX_PAGE_SIZE
    page = parse_int("page", raw.get("page"), 1, 1, 100000)
    page_size = parse_int(
        "page_size", raw.get("page_size"), min(DEFAULT_PAGE_SIZE, max_page_size), 1, max_page_size
    )
    fields = parse_fields(raw.get("fields"), FIELD_TYPES, DEFAULT_FIELDS, KEY_FIELDS)
    # parse_fields returns the defaults as they are: key fields first in every case.
    fields = list(KEY_FIELDS) + [field for field in fields if field not in KEY_FIELDS]

    binds = []
    clauses = []
    if date_from is not None:
        # date_to is inclusive: compare with the start of the next day.
        binds.append((OBJECT_NAME, date_field.upper(), date_from))
        binds.append((OBJECT_NAME, date_field.upper(), Day(date_to.ordinal + 1)))
        clauses.append("%s >= :1 and %s < :2" % (date_field, date_field))

    filters = {}
    for name, field, kind, max_items in LIST_FILTERS:
        attribute = ATTRIBUTES.get(field, field)
        values = parse_list(name, raw.get(name), kind, max_items)
        if values:
            filters[name] = values
            add_in_filter(clauses, binds, OBJECT_NAME, attribute, values)
        elif name == "siteid" and authorized_sites:
            # Not reported in filters: the caller did not ask for these sites.
            add_in_filter(clauses, binds, OBJECT_NAME, attribute, authorized_sites)

    if wonums:
        filters["wonums"] = wonums
        add_wonums_filter(clauses, binds, wonums)

    words = parse_text(raw.get("text"))
    if words:
        filters["text"] = words
        add_form_text_filter(clauses, binds, words)

    if action_required:
        filters["action_required"] = True
        clauses.append(ACTION_WHERE)

    add_site_auth(clauses, binds, userid)

    return {
        "where": " and ".join(clauses),
        "binds": binds,
        "order_by": "%s desc, resultnum" % date_field,
        "date_field": date_field,
        "date_from": date_from.isoformat() if date_from is not None else None,
        "date_to": date_to.isoformat() if date_to is not None else None,
        "filters": filters,
        "fields": fields,
        "action_required": action_required,
        "include_answers": include_answers,
        "page": page,
        "page_size": page_size,
        "offset": (page - 1) * page_size,
    }


def distinct_values(items, field):
    """Non-empty values of field in the items, in first-seen order."""
    values = []
    for item in items:
        value = item.get(field)
        if value is not None and value != "" and value not in values:
            values.append(value)
    return values


def build_lookup_query(object_name, filters, fields, order_by, page_size, extra=None):
    """Rows of object_name whose attributes are in the given values (filters is a
    list of (attribute, values)); extra is a fixed clause without binds."""
    clauses = []
    binds = []
    for attribute, values in filters:
        add_in_filter(clauses, binds, object_name, attribute, values)
    if extra:
        clauses.append(extra)
    return {
        "where": " and ".join(clauses),
        "binds": binds,
        "order_by": order_by,
        "fields": fields,
        "offset": 0,
        "page_size": page_size,
    }


def build_answer_query(items, fields, action_required):
    """Answers of the results of one page (already authorized), by orgid + resultnum.

    The result may hold pairs that are not in the page; answers_by_result drops them.
    """
    return build_lookup_query(
        ANSWER_OBJECT,
        [
            ("resultnum", distinct_values(items, "resultnum")),
            ("orgid", distinct_values(items, "orgid")),
        ],
        fields,
        "orgid, resultnum, inspfieldresultnum",
        MAX_ANSWERS,
        "actionrequired = 1" if action_required else None,
    )


def build_form_query(object_name, items, fields, order_by):
    """Rows of the forms of one page (all revisions; matched later by form_key)."""
    return build_lookup_query(
        object_name,
        [
            ("inspformnum", distinct_values(items, "inspformnum")),
            ("orgid", distinct_values(items, "orgid")),
        ],
        fields,
        order_by,
        MAX_FORM_ROWS,
    )


def form_key(row, keys, *extra):
    """Key of a form revision row (keys present in the object), plus extra attributes."""
    return tuple([row.get(name) for name in keys] + [row.get(name) for name in extra])


def attach_form_names(items, forms, keys):
    """Put the form name of each result under "form_name" (None if not found)."""
    names = dict((form_key(form, keys), form.get("name")) for form in forms)
    for item in items:
        item["form_name"] = names.get(form_key(item, keys))


def answer_value(row):
    """First non-null response attribute (text, number or date)."""
    for name in RESPONSE_ATTRIBUTES:
        if row.get(name) is not None:
            return row[name]
    return None


def build_answers(rows, questions, fields, question_keys, field_keys):
    """Answers with question and field texts, by (orgid, resultnum), form order.

    question_keys / field_keys: form keys present in INSPQUESTION / INSPFIELD.
    """
    by_question = dict((form_key(q, question_keys, "inspquestionnum"), q) for q in questions)
    by_field = dict((form_key(f, field_keys, "inspquestionnum", "inspfieldnum"), f) for f in fields)
    grouped = {}
    for row in rows:
        question = by_question.get(form_key(row, question_keys, "inspquestionnum")) or {}
        field = by_field.get(form_key(row, field_keys, "inspquestionnum", "inspfieldnum")) or {}
        answer = {
            "inspquestionnum": row.get("inspquestionnum"),
            "question": question.get("description"),
            "inspfieldnum": row.get("inspfieldnum"),
            "field": field.get("description"),
            "fieldtype": field.get("fieldtype"),
            "response": answer_value(row),
            "unit": field.get("measureunitid"),
            "comments": row.get("comments"),
            "metername": row.get("metername"),
            "actionrequired": row.get("actionrequired"),
            "fupobject": row.get("fupobject"),
            "fupobjectid": row.get("fupobjectid"),
            "enteredby": row.get("enteredby"),
            "entereddate": row.get("entereddate"),
        }
        order = (
            question.get("groupseq") or 0,
            field.get("sequence") or 0,
            row.get("inspfieldresultnum") or "",
        )
        key = (row.get("orgid"), row.get("resultnum"))
        grouped.setdefault(key, []).append((order, answer))
    by_result = {}
    for key in grouped:
        by_result[key] = [answer for _, answer in sorted(grouped[key], key=lambda p: p[0])]
    return by_result


def attach_answers(items, by_result):
    """Put the answers of each result under "answers" ([] if none)."""
    for item in items:
        item["answers"] = by_result.get((item.get("orgid"), item.get("resultnum")), [])


def build_response(query, total, items, unavailable, answers_truncated=False):
    response = paging(query["page"], query["page_size"], total, len(items))
    response["date_field"] = query["date_field"]
    response["date_from"] = query["date_from"]
    response["date_to"] = query["date_to"]
    response["filters"] = query["filters"]
    response["fields_unavailable"] = unavailable
    if query["include_answers"]:
        response["answers_truncated"] = answers_truncated
    response["items"] = items
    return response


def read_lookup(user_info, object_name, field_types, build):
    """Rows of object_name with the fields this Maximo has: (rows, truncated, fields)."""
    fields = available_fields(tuple(field_types), attribute_checker(object_name))
    query = build(fields)
    total, rows = query_page(user_info, object_name, query, field_types)
    return rows, total > len(rows), fields


def run(user_info, raw):
    if not has_permission(user_info, PERMISSION_APP, PERMISSION_OPTION):
        return error_response(
            "not_authorized",
            None,
            "User needs %s access to %s." % (PERMISSION_OPTION, PERMISSION_APP),
        )
    userid = user_info.getUserName()
    sites = read_authorized_sites(user_info, userid)
    if not sites:
        return error_response("not_authorized", "siteid", "User has no authorized site.")
    query = build_query(raw, userid, sites)
    read, aliases, types, unavailable = plan_read(query["fields"], attribute_checker(OBJECT_NAME))
    query["fields"] = read
    total, items = query_page(user_info, OBJECT_NAME, query, types)
    rename_fields(items, aliases)
    if not items:
        return build_response(query, total, items, unavailable)

    forms, _, form_fields = read_lookup(
        user_info,
        FORM_OBJECT,
        FORM_FIELD_TYPES,
        lambda fields: build_form_query(FORM_OBJECT, items, fields, "inspformnum, revision"),
    )
    attach_form_names(items, forms, [k for k in FORM_KEYS if k in form_fields])

    answers_truncated = False
    if query["include_answers"]:
        rows, answers_truncated, _ = read_lookup(
            user_info,
            ANSWER_OBJECT,
            ANSWER_FIELD_TYPES,
            lambda fields: build_answer_query(items, fields, query["action_required"]),
        )
        questions, questions_truncated, question_fields = read_lookup(
            user_info,
            QUESTION_OBJECT,
            QUESTION_FIELD_TYPES,
            lambda fields: build_form_query(QUESTION_OBJECT, items, fields, "inspformnum"),
        )
        fields, fields_truncated, field_fields = read_lookup(
            user_info,
            INSPFIELD_OBJECT,
            INSPFIELD_FIELD_TYPES,
            lambda fields: build_form_query(INSPFIELD_OBJECT, items, fields, "inspformnum"),
        )
        answers_truncated = answers_truncated or questions_truncated or fields_truncated
        by_result = build_answers(
            rows,
            questions,
            fields,
            [k for k in FORM_KEYS if k in question_fields],
            [k for k in FORM_KEYS if k in field_fields],
        )
        attach_answers(items, by_result)
    return build_response(query, total, items, unavailable, answers_truncated)


def read_authorized_sites(user_info, userid):
    """Site IDs the user is authorized for, sorted, at most MAX_AUTHORIZED_SITES."""
    from psdi.mbo import MboConstants
    from psdi.server import MXServer

    where, binds = authorized_sites_query(userid)
    site_set = MXServer.getMXServer().getMboSet("SITE", user_info)
    try:
        site_set.setFlag(MboConstants.DISCARDABLE, True)
        site_set.setWhere(format_where(user_info, where, binds))
        site_set.setOrderBy("siteid")
        sites = []
        mbo = site_set.getMbo(0)
        while mbo is not None and len(sites) < MAX_AUTHORIZED_SITES:
            sites.append(mbo.getString("siteid"))
            mbo = site_set.getMbo(len(sites))
        return sites
    finally:
        site_set.cleanup()


try:
    from java.lang import System  # noqa: F401  (resolves only under Jython)

    _IN_MAXIMO = True
except ImportError:  # CPython: module imported by tests
    _IN_MAXIMO = False


if _IN_MAXIMO:
    from com.ibm.tivoli.maximo.oslc import OslcUtils
    from java.lang import Throwable

    # No top-level variable may reference globals() (see main).
    responseBody = OslcUtils.jsonToBytes(
        to_json(main(globals(), Throwable, SCRIPT_NAME, PARAM_NAMES, run))
    )
