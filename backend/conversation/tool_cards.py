"""Route cards represent a directed pair of places, independent of travel mode."""


def route_card_key(card: dict) -> tuple | None:
    route = card.get("route")
    if card.get("type") != "route" or not isinstance(route, dict):
        return None

    def endpoint(prefix: str) -> tuple | None:
        longitude = route.get(f"{prefix}_longitude")
        latitude = route.get(f"{prefix}_latitude")
        if isinstance(longitude, (int, float)) and isinstance(latitude, (int, float)):
            return ("coordinates", round(longitude, 5), round(latitude, 5))
        poi_id = route.get(f"{prefix}_poi_id")
        return ("poi", poi_id) if isinstance(poi_id, str) and poi_id else None

    origin, destination = endpoint("origin"), endpoint("destination")
    return (origin, destination) if origin is not None and destination is not None else None


def _route_quality(card: dict) -> int:
    route = card["route"]
    if route.get("source") == "unavailable" or route.get("duration_min") is None or route.get("distance_m") is None:
        return 0
    return 1 if route.get("estimated") else 2


def normalize_tool_card(card: dict | None) -> dict | None:
    """Fold different modes of the same route, including in saved conversations."""
    if not isinstance(card, dict) or card.get("type") != "collection":
        return card
    items = card.get("cards")
    if not isinstance(items, list):
        return card

    merged: list[dict] = []
    routes: dict[tuple, int] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        key = route_card_key(item)
        if key is None:
            merged.append(item)
        elif key not in routes:
            routes[key] = len(merged)
            merged.append(item)
        elif _route_quality(item) > _route_quality(merged[routes[key]]):
            merged[routes[key]] = item
    if len(merged) == 1:
        return merged[0]
    return {**card, "cards": merged} if merged else None
