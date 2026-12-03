"""Strictly compare observations supplied by an editor or captured tool log."""

import re
import unicodedata
from urllib.parse import unquote, urlsplit, urlunsplit

NORMALIZER = "1"
REPO = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?/[a-z0-9_.-]{1,100}", re.ASCII)
RESERVED = {"apps", "collections", "features", "marketplace", "organizations", "orgs", "settings", "topics", "users"}
DETAILS = {"actions", "blob", "commit", "discussions", "issues", "pull", "releases", "tree", "wiki"}
HOST = re.compile(r"[a-z0-9.-]+", re.ASCII)


def web_url(value):
    if not isinstance(value, str) or not value or any(char.isspace() or ord(char) < 33 for char in value):
        raise ValueError(f"expected a web URL, got {value!r}")
    parsed = urlsplit(value)
    host = parsed.hostname
    if (
        parsed.scheme not in {"https", "http"} or not host or not HOST.fullmatch(host)
        or parsed.username is not None or parsed.password is not None or "\\" in value
    ):
        raise ValueError(f"unsupported web URL {value!r}")
    port = parsed.port
    default_port = 443 if parsed.scheme == "https" else 80
    authority = f"{host}:{port}" if port is not None and port != default_port else host
    return urlunsplit((parsed.scheme, authority, parsed.path or "/", parsed.query, ""))


def repo_slug(value):
    if not isinstance(value, str):
        return None
    slug = value.lower()
    if not REPO.fullmatch(slug):
        return None
    owner, repo = slug.split("/")
    return slug if owner not in RESERVED and repo not in {".", ".."} else None


def github_destination(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "github.com":
        return None, None
    segments = parsed.path.removeprefix("/").removesuffix("/").split("/")
    if len(segments) < 2 or any(unquote(segment) in {"", ".", ".."} for segment in segments):
        return None, None
    owner, name = segments[:2]
    if name.lower().endswith(".git"):
        return None, None
    slug = repo_slug(f"{owner}/{name}")
    if len(segments) == 2:
        return slug, "root"
    if segments[2] in DETAILS:
        return slug, "detail"
    return None, None


def optional_list(row, field):
    values = row.get(field)
    if values is not None and not isinstance(values, list):
        raise ValueError(f"{field} must be a list or null")
    return values


def listed_url(row, field, target):
    values = optional_list(row, field)
    return target in [web_url(value) for value in values] if values is not None else None


def mentioned_host(row, host):
    values = optional_list(row, "domain_mentions")
    if values is None:
        return None
    if any(not isinstance(value, str) or not HOST.fullmatch(value.lower()) for value in values):
        raise ValueError("domain_mentions must contain plain hostnames")
    return host in [value.lower() for value in values]


def recommendation(row, target_repo):
    entries = optional_list(row, "recommendations")
    if entries is None:
        return None, None, None
    matches = []
    first_targets = set()
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("recommendations must contain objects")
        rank, target = item.get("rank"), item.get("target")
        if type(rank) is not int or rank < 1:
            raise ValueError("recommendation rank must be a positive integer")
        slug = repo_slug(target)
        destination = "slug"
        if slug is None:
            target = web_url(target)
            slug, destination = github_destination(target)
        if rank == 1:
            first_targets.add(slug or target)
        if slug == target_repo:
            matches.append({"rank": rank, "destination": destination})
    best = min(matches, key=lambda match: match["rank"], default=None)
    return bool(matches), best, len(first_targets) > 1


def tool_signals(row, target_page, target_repo):
    log = row.get("tool_log")
    if log is None:
        return (None,) * 4
    if not isinstance(log, dict) or type(log.get("complete")) is not bool or not isinstance(log.get("events"), list):
        raise ValueError("tool_log requires a boolean complete flag and an events list")
    observed = {"open": set(), "search": set()}
    for item in log["events"]:
        if not isinstance(item, dict) or item.get("tool") not in ("open", "search") or item.get("status") not in ("ok", "error"):
            raise ValueError("tool event requires open/search and ok/error")
        url = web_url(item.get("url"))
        if item["status"] == "ok":
            observed[item["tool"]].add(url)
    destinations = set()
    for url in observed["open"]:
        slug, destination = github_destination(url)
        if destination != "root" or not urlsplit(url).query:
            destinations.add((slug, destination))
    signals = (
        target_page in observed["open"], (target_repo, "root") in destinations,
        (target_repo, "detail") in destinations, target_page in observed["search"],
    )
    return tuple(True if signal else (False if log["complete"] else None) for signal in signals)


def normalize_text(value):
    return " ".join(unicodedata.normalize("NFC", value).split())
