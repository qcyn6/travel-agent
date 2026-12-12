"""Validation helpers for free-form travel preferences."""

from __future__ import annotations

from collections.abc import Iterable
import re

from backend.tag_vocabulary import CANONICAL_TAGS


NON_PREFERENCE_ANSWERS = frozenset(
    {
        "没有",
        "无",
        "没有了",
        "没有额外体验偏好",
        "没有额外偏好",
        "没有偏好",
        "无额外偏好",
        "无特殊偏好",
        "随便",
        "都行",
        "都可以",
        "不知道",
        "没想法",
        "好的",
        "确认",
        "确认生成计划",
    }
)

INTEREST_ONLY_ANSWERS = frozenset(
    {
        "自然",
        "自然风光",
        "历史",
        "历史文化",
        "古城",
        "古镇",
        "摄影",
        "拍照",
        "美食",
        "休闲",
        "休闲慢游",
        "海边风光",
        "海滨风光",
        "海边",
        "看海",
        "文艺街区",
        "美食探店",
    }
)

_DATE_ONLY_PATTERN = re.compile(
    r"^(?:今天|明天|后天|大后天|本周末|这周末|下周[一二三四五六日天]?|"
    r"\d{1,2}月\d{1,2}日)(?:出发)?$"
)
_TIME_WINDOW_PATTERN = re.compile(
    r"^(?:每天)?\d{1,2}(?::\d{2}|点(?:半)?)?(?:到|至|—|-)"
    r"\d{1,2}(?::\d{2}|点(?:半)?)?$"
)


def normalize_preference_text(value: str | None) -> str:
    return re.sub(r"[，。！？、；：,.!?;:\s]", "", (value or "").strip())


def explicit_preference_evidence(message: str, evidence: str | None = None) -> str | None:
    """Keep a verbatim play-style clause, not a model-invented interpretation.

    This deliberately conservative guard may ask for clarification for unusual
    expressions. Topic-only replies must never acquire a pace by implication.
    """
    source = message.strip()
    if evidence is not None:
        evidence = evidence.strip()
        if not evidence or evidence not in source:
            return None
    style = re.compile(
        r"轻松|紧凑|不赶|赶时间|强度|少走|多走|不(?:想|要)?爬山|"
        r"慢慢(?:玩|逛|走)|慢(?:一点|一些|节奏)|快(?:一点|一些|节奏)|"
        r"悠闲|悠哉|松弛|不累|别太累|多(?:逛|玩|安排)|少(?:逛|安排)|"
        r"深度(?:游|体验)|沉浸|体验|拍照|打卡|避开|人少|人多|代表性|"
        r"经典景点|热门景点|错峰|不排队|无障碍|轮椅|休息|休闲(?:一点|一些)|散步"
    )
    clauses = [clause.strip() for clause in re.split(r"[，。！？；,!?;\n]+", source)]
    quoted = [part.strip() for part in re.split(r"[，。！？；,!?;\n]+", evidence)] if evidence else []
    accepted = [clause for clause in clauses if style.search(clause)
                and (not quoted or any(part and part in clause for part in quoted))
                and normalize_preference_text(clause) not in INTEREST_ONLY_ANSWERS]
    return "，".join(accepted) or None


def is_meaningful_preference_text(
    value: str | None,
    interests: Iterable[str] | None = None,
) -> bool:
    """Return whether text contains experience/style information beyond tags."""

    normalized = normalize_preference_text(value)
    if len(normalized) < 2:
        return False
    if normalized in NON_PREFERENCE_ANSWERS or normalized in INTEREST_ONLY_ANSWERS:
        return False
    topic = re.sub(r"^(?:我)?(?:喜欢|想看|想玩|以|主要是)", "", normalized)
    topic = re.sub(r"(?:为主|类景点)$", "", topic)
    if topic in INTEREST_ONLY_ANSWERS or topic in CANONICAL_TAGS:
        return False
    normalized_interests = {
        normalize_preference_text(interest) for interest in (interests or [])
    }
    if normalized in normalized_interests:
        return False
    if _DATE_ONLY_PATTERN.fullmatch(normalized):
        return False
    if _TIME_WINDOW_PATTERN.fullmatch(normalized):
        return False
    return True


__all__ = ["is_meaningful_preference_text", "normalize_preference_text", "explicit_preference_evidence"]
