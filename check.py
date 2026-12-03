import argparse
from datetime import date
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from evidence import NORMALIZER, listed_url, mentioned_host, normalize_text, recommendation, repo_slug, tool_signals, web_url

VERSION = "0.1.1"
REASONS = {
    "OTHER_PATH": "Locate a snapshot of the selected URL and review the claim.",
    "OTHER_SOURCE": "Check the selected source independently.",
    "DOMAIN_ONLY": "Identify the specific page and snapshot behind the domain mention.",
    "SOURCE_UNKNOWN": "Collect a selected source URL and provenance.",
    "EXACT_REVIEW": "Confirm the snapshot ID, claim text and supporting span.",
    "EXACT_SPAN_MISMATCH": "Read the identified snapshot and decide whether the claim is supported elsewhere.",
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_jsonl(path):
    rows = {}
    with Path(path).open(encoding="utf-8-sig") as file:
        for index, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line, object_pairs_hook=unique_object)
                identity = row.get("id") if isinstance(row, dict) else None
                if not isinstance(identity, str) or not identity.strip() or identity in rows:
                    raise ValueError("expected an object with a unique, nonempty string id")
            except ValueError as error:
                raise ValueError(f"{path}:{index}: {error}") from error
            rows[identity] = row
    if not rows:
        raise ValueError(f"{path}: no records")
    return rows


def string_field(row, field):
    value = row.get(field)
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise ValueError(f"{field} must be a nonempty string or null")
    return value


def load_sources(path):
    sources = read_jsonl(path)
    for identity, source in sources.items():
        try:
            source["url"] = web_url(source.get("url"))
            captured = string_field(source, "captured")
            if captured is None or date.fromisoformat(captured).isoformat() != captured:
                raise ValueError("captured must be a YYYY-MM-DD date")
            spans = source.get("spans")
            if not isinstance(spans, dict) or not spans or any(
                not span.strip() or not isinstance(text, str) or not normalize_text(text)
                for span, text in spans.items()
            ):
                raise ValueError("spans must map nonempty IDs to nonempty strings")
        except ValueError as error:
            raise ValueError(f"{path}: snapshot {identity}: {error}") from error
    return sources


def classify(row, sources, target, target_host, host_mentioned):
    source_url = string_field(row, "source_url")
    claim = string_field(row, "claim")
    snapshot_id = string_field(row, "snapshot_id")
    span_id = string_field(row, "span_id")
    if source_url is None:
        return ("DOMAIN_ONLY" if host_mentioned else "SOURCE_UNKNOWN"), None, None
    source_url = web_url(source_url)
    if source_url != target:
        label = "OTHER_PATH" if urlsplit(source_url).hostname == target_host else "OTHER_SOURCE"
        return label, source_url, None
    snapshot = sources.get(snapshot_id)
    if not claim or not snapshot or snapshot["url"] != source_url or span_id not in snapshot["spans"]:
        return "EXACT_REVIEW", source_url, None
    span = snapshot["spans"][span_id]
    label = "EXACT_SUPPORTED" if normalize_text(claim) == normalize_text(span) else "EXACT_SPAN_MISMATCH"
    evidence = {"snapshot_id": snapshot_id, "captured": snapshot["captured"], "span_id": span_id, "span": span}
    return label, source_url, evidence


def inspect(answer, sources, target, target_repo):
    host = urlsplit(target).hostname
    target_host_mentioned = mentioned_host(answer, host)
    label, source_url, evidence = classify(answer, sources, target, host, target_host_mentioned)
    recommended, best, rank_tied = recommendation(answer, target_repo)
    top1 = None if rank_tied is None or rank_tied else best is not None and best["rank"] == 1
    opened, repo_root, repo_detail, found = tool_signals(answer, target, target_repo)
    return {
        "id": answer["id"], "label": label, "source_url": source_url,
        "exact_source_url": source_url == target if source_url is not None else None,
        "claim": answer.get("claim"), "evidence": evidence,
        "target_host_mentioned": target_host_mentioned,
        "target_page_cited": listed_url(answer, "citations", target),
        "target_page_linked": listed_url(answer, "visible_links", target),
        "target_page_opened": opened, "target_page_search_hit": found,
        "target_repo_root_opened": repo_root, "target_repo_detail_opened": repo_detail,
        "target_repo_recommended": recommended,
        "target_repo_best_rank": best["rank"] if best else None,
        "rank_1_ambiguous": rank_tied,
        "target_repo_unambiguous_top1": top1,
        "target_repo_best_destination": best["destination"] if best else None,
    }


def compare_gold(path, results):
    gold = read_jsonl(path)
    labels = {*REASONS, "EXACT_SUPPORTED"}
    if set(gold) != {row["id"] for row in results}:
        raise ValueError("gold and answer IDs must match")
    matrix = {}
    for row in results:
        expected = gold[row["id"]].get("label")
        if not isinstance(expected, str) or expected not in labels:
            raise ValueError(f"invalid gold label for {row['id']}")
        observed = row["label"]
        counts = matrix.setdefault(expected, {})
        counts[observed] = counts.get(observed, 0) + 1
    return matrix


def main():
    parser = argparse.ArgumentParser(description="Review structured saved answers against versioned local evidence.")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("answers", help="Observed answers JSONL")
    parser.add_argument("sources", help="Versioned source spans JSONL")
    parser.add_argument("--target-page", required=True, help="Canonical source URL")
    parser.add_argument("--target-repo", required=True, help="Exact GitHub owner/repo")
    parser.add_argument("--gold", help="Optional separately labelled JSONL")
    args = parser.parse_args()
    try:
        target = web_url(args.target_page)
        target_repo = repo_slug(args.target_repo)
        if target_repo is None:
            raise ValueError("--target-repo must use a supported owner/repo slug")
        sources = load_sources(args.sources)
        answers = read_jsonl(args.answers)
        results = []
        for identity, answer in answers.items():
            try:
                results.append(inspect(answer, sources, target, target_repo))
            except ValueError as error:
                raise ValueError(f"answer {identity}: {error}") from error
        matrix = compare_gold(args.gold, results) if args.gold else None
    except (OSError, ValueError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    review = [
        {"id": row["id"], "label": row["label"], "next_review": REASONS[row["label"]]}
        for row in results if row["label"] in REASONS
    ]
    report = {
        "normalizer": NORMALIZER, "target_page": target, "target_repo": target_repo,
        "answers": results, "review_queue": review, "confusion": matrix,
    }
    print(json.dumps(report, indent=2))
    disagreement = matrix and any(actual != expected for expected, entries in matrix.items() for actual in entries)
    return int(bool(review or disagreement))


if __name__ == "__main__":
    raise SystemExit(main())
