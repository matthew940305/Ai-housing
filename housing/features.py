"""Convert explicit listing statements into filter values."""

import re
import unicodedata

from .errors import invalid

STATES = ("yes", "no", "unknown")
SUBSIDY_KEYS = ("租補", "租金補貼", "可否租補", "可否申請租補", "可否申請租金補貼", "租屋補助", "租屋補貼")
SUBSIDY_TERM = "(?:租金補貼|租屋補助|租屋補貼|租補)"
SUBSIDY_YES = re.compile(rf"(?:可(?:以)?(?:申請|辦理|辦)?|接受|提供|有|支援){SUBSIDY_TERM}")
SUBSIDY_NO = re.compile(rf"(?:不(?:可|能)(?:以)?(?:申請|辦理|辦)?|不接受|不提供|不支援|無|沒有|禁止){SUBSIDY_TERM}")
SUBSIDY_QUALIFIERS = re.compile(r"待確認|不確定|不一定|另議|視情況|[須需要](?:先|經)?(?:房東|屋主|出租人)?(?:同意|確認|詢問|協商)|僅限|只限")
AMENITY_NAMES = {
    "balcony": ("陽台", "獨立陽台", "獨用陽台", "私人陽台", "專屬陽台", "前陽台", "後陽台"),
    "internet": ("網路", "寬頻網路", "寬頻", "有線網路", "無線網路", "光纖網路", "網際網路", "wifi", "wi-fi", "wi‑fi"),
    "water_dispenser": ("飲水機", "飲水機設備", "開飲機", "公共飲水機", "公用飲水機", "共用飲水機"),
    "private_washer": ("獨立洗衣機", "獨用洗衣機", "專用洗衣機", "專屬洗衣機", "私人洗衣機", "房內洗衣機",
                       "一房一洗衣機", "洗衣機(獨立)", "洗衣機(專用)", "洗衣機(獨立使用)"),
    "air_conditioner": ("冷氣", "冷氣機", "變頻冷氣", "分離式冷氣", "分離式冷氣機", "空調"),
    "refrigerator": ("冰箱", "小冰箱", "雙門冰箱", "獨立冰箱", "共用冰箱", "公共冰箱"),
    "elevator": ("電梯", "電梯大樓"),
    "motorcycle_parking": ("機車停車位", "機車車位", "機車位", "機車停車格", "機車停車場"),
    "car_parking": ("汽車停車位", "汽車車位", "汽車位", "汽車停車格", "汽車停車場"),
}
AMENITY_BY_NAME = {name: key for key, names in AMENITY_NAMES.items() for name in names}
AMENITY_SEPARATOR = re.compile(r"[、,，;；。！!\n\r]+")
AMENITY_PREFIX = re.compile(r"^(沒有|不提供|未提供|不含|無|每間(?:皆|都)?(?:附設|提供|有|附)?|附設|提供|配備|含|有|附)")


def validate_state(value, field):
    if value not in STATES:
        raise invalid(field, "只接受 yes、no、unknown。")
    return value


def compact_text(value):
    return re.sub(r"\s+", "", value).strip("。！!；;") if isinstance(value, str) else ""


def subsidy_statement(value):
    text = compact_text(value)
    if value is True or text in ("有", "可", "可以", "可申請", "yes", "true") or SUBSIDY_YES.fullmatch(text):
        return "yes"
    if value is False or text in ("無", "沒有", "否", "不可", "不可以", "不接受", "不可申請", "no", "false") or SUBSIDY_NO.fullmatch(text):
        return "no"
    return "unknown"


def subsidy_status(prop):
    if prop.get("rent_subsidy") in STATES:
        return prop["rent_subsidy"]
    extra = prop.get("extra_fields", {})
    # Explicit statements only. Conflicting or conditional evidence stays unknown.
    evidence = {subsidy_statement(extra[key]) for key in SUBSIDY_KEYS if key in extra}
    for sentence in re.split(r"[。；;\n]", prop["fields"].get("其他", "")):
        sentence = compact_text(sentence)
        if not re.search(SUBSIDY_TERM, sentence):
            continue
        if SUBSIDY_QUALIFIERS.search(sentence):
            evidence.add("unknown")
            continue
        for part in re.split(r"[，,]", sentence):
            if re.search(SUBSIDY_TERM, part):
                statement = re.sub(rf"^(?:可否(?:申請)?)?{SUBSIDY_TERM}[：:]", "", part)
                evidence.add(subsidy_statement(statement))
    return next(iter(evidence)) if len(evidence) == 1 else "unknown"


def permission(value, yes, no):
    text = compact_text(value)
    if text in ("可", "可以", "允許", "不限", *yes):
        return "yes"
    if text in ("否", "不可", "不可以", "禁止", "不允許", *no):
        return "no"
    return "unknown"


def available_amenities(fields):
    """Match explicit names in equipment lists and short statements in notes."""
    available, unavailable = set(), set()
    for text in [*fields.get("設備", []), fields.get("其他", "")]:
        normalized = unicodedata.normalize("NFKC", text).lower()
        for phrase in AMENITY_SEPARATOR.split(normalized):
            phrase = compact_text(phrase)
            key = AMENITY_BY_NAME.get(phrase)
            if key:
                available.add(key)
                continue
            prefix = AMENITY_PREFIX.match(phrase)
            if prefix:
                key = AMENITY_BY_NAME.get(phrase[prefix.end():])
                if key:
                    target = unavailable if prefix[0] in ("沒有", "不提供", "未提供", "不含", "無") else available
                    target.add(key)
    return [key for key in AMENITY_NAMES if key in available and key not in unavailable]


def property_features(prop):
    fields = prop["fields"]
    return {
        "rent_subsidy": subsidy_status(prop),
        "amenities": available_amenities(fields),
        "pets": permission(fields.get("可否養寵物"), ("可養寵物", "可養寵", "可寵"),
                           ("不可養寵物", "不可養寵", "禁養寵物", "禁止養寵物", "禁寵")),
        "cooking": permission(fields.get("可否開伙"), ("可開伙", "可開火", "可煮飯"),
                              ("不可開伙", "禁止開伙", "禁開伙", "不可開火", "不可煮飯")),
    }
