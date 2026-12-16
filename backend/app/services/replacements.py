"""Build the replacement queue using the existing local Kodi snapshot."""

import re
from collections import Counter, defaultdict
from urllib.parse import unquote


LEGACY_CONTAINERS = {"AVI", "FLV", "WMV", "MPG", "MPEG"}
LEGACY_CODECS = ("mpeg2", "mpeg4", "vc1", "xvid", "divx", "wmv3")
UNKNOWN = {"", "unknown", "none", "n/a", "неизвестно", "другое", "—", "-"}
REASONS = {
    "bdmv": ("Структура Blu-ray (BDMV)", "bdmv", 4),
    "legacy_container": ("Устаревший контейнер", "legacy", 3),
    "low_resolution": ("Разрешение ниже 1080p", "resolution", 3),
    "legacy_codec": ("Устаревший видеокодек", "codec", 3),
    "mp4": ("Контейнер MP4", "mp4", 2),
    "missing_resolution": ("Нет данных о разрешении", "missing", 1),
    "missing_codec": ("Не указан видеокодек", "missing", 1),
}


def _file_format(value: str) -> str:
    # Plain MKV paths dominate long series. Encoded paths, query strings
    # and Blu-ray virtual URLs still need the full parser below.
    if (value.endswith(".mkv") and value[:7].lower() != "bluray:"
            and "%" not in value and "?" not in value and "#" not in value):
        return "MKV"
    for _ in range(2):
        decoded = unquote(value)
        if decoded == value:
            break
        value = decoded
    path = re.split("[?#]", value.replace("\\", "/").casefold(), maxsplit=1)[0].rstrip("/")
    bluray = path.startswith("bluray://")
    if bluray and re.search(r"\.iso(?:/|$)", path):
        return "ISO"
    parts = path.split("/")
    extension = parts[-1].rpartition(".")[2].upper() if "." in parts[-1] else ""
    if bluray or extension in {"BDMV", "BDVM", "MPLS"}:
        return "BDMV"
    if extension in {"", "M2TS", "MTS"} and {"bdmv", "bdvm"}.intersection(parts):
        return "BDMV"
    return extension


def _file_issues(row, *, has_codec: bool):
    path = str(row.get("file_path") or "").strip()
    if path[:8].casefold() == "stack://":
        containers = {_file_format(value) for value in path[8:].split(" , ")}
    else:
        containers = {_file_format(path)}
    issues = set()
    if "BDMV" in containers:
        issues.add("bdmv")
    if "MP4" in containers:
        issues.add("mp4")
    if containers & LEGACY_CONTAINERS:
        issues.add("legacy_container")

    resolution = str(row.get("resolution") or "").strip().casefold()
    height = re.fullmatch(r"([0-9]+)p", resolution)
    if resolution in UNKNOWN:
        issues.add("missing_resolution")
    elif height and 0 < int(height[1]) < 1080:
        issues.add("low_resolution")

    if has_codec:
        codec = re.sub(r"[._\s-]", "", str(row.get("video_codec") or "").strip().casefold())
        if any(legacy in codec for legacy in LEGACY_CODECS):
            issues.add("legacy_codec")
        elif codec in UNKNOWN:
            issues.add("missing_codec")
    return issues, containers - {""}


def _candidate(row, media_type, issues, containers, *, affected_episodes=None, episodes_total=None):
    details = [
        {"code": code, "label": label, "group": group, "count": issues[code]}
        for code, (label, group, _) in REASONS.items() if code in issues
    ]
    return {
        "id": row["id"], "title": row.get("title"), "poster": row.get("poster"),
        "year": row.get("year"), "resolution": row.get("resolution"), "video_codec": row.get("video_codec"),
        "media_type": media_type, "issues": details, "reasons": [item["label"] for item in details],
        "legacy_containers": sorted(containers & LEGACY_CONTAINERS),
        "affected_episodes": affected_episodes, "episodes_total": episodes_total,
        "priority": max(REASONS[code][2] for code in issues),
    }


def replacement_candidates(movies, shows, episodes):
    candidates = []
    for movie in movies:
        issues, containers = _file_issues(movie, has_codec=True)
        if issues:
            candidates.append(_candidate(movie, "movie", Counter(issues), containers))

    totals = Counter()
    affected = Counter()
    issues_by_show = defaultdict(Counter)
    containers_by_show = defaultdict(set)
    for episode in episodes:
        show_id = episode["show_id"]
        totals[show_id] += 1
        issues, containers = _file_issues(episode, has_codec=False)
        if issues:
            affected[show_id] += 1
            issues_by_show[show_id].update(issues)
            containers_by_show[show_id].update(containers)
    for show in shows:
        show_id = show["id"]
        if affected[show_id]:
            candidates.append(_candidate(
                show, "series", issues_by_show[show_id], containers_by_show[show_id],
                affected_episodes=affected[show_id], episodes_total=totals[show_id],
            ))
    return sorted(candidates, key=lambda item: (
        -item["priority"], -len(item["issues"]), str(item["title"] or "").casefold(), item["media_type"], item["id"],
    ))
