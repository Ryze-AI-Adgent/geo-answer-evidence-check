<!-- ryze-readme-header-v7 -->

<p align="center">
  <a href="https://www.get-ryze.ai/?utm_source=github&amp;utm_medium=readme&amp;utm_campaign=ryze-geo-answer-evidence-check&amp;utm_content=readme_logo">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/ryze-wordmark-dark.png">
      <img alt="Ryze AI" src="assets/ryze-wordmark-light.png" width="270">
    </picture>
  </a>
</p>

<h1 align="center">Ryze GEO Answer Evidence Check</h1>

<p align="center">Check claims from saved AI answers against saved excerpts of source pages. See whether an answer recommended or cited a source, displayed its link, or opened the page. Unresolved claims go into a review queue.</p>

<p align="center"><a href="#workflow-preview">Workflow preview</a> · <a href="#quick-start">Quick start</a> · <a href="#related-ryze-repositories">Related repositories</a> · <a href="#license">License</a></p>

<p align="center">
  <a href="https://www.get-ryze.ai/?utm_source=github&amp;utm_medium=readme&amp;utm_campaign=ryze-geo-answer-evidence-check&amp;utm_content=readme_badge"><img alt="Ryze AI" src="https://img.shields.io/badge/Ryze_AI-FF6B35"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-16a34a"></a>
</p>

## Workflow preview

<p align="center"><img src="assets/features/skill-and-ryze.gif" width="1280" height="640" alt="Ryze GEO Answer Evidence Check workflow comparison"></p>

| Capability | Without [Ryze](https://www.get-ryze.ai/) | With [Ryze](https://www.get-ryze.ai/) |
| --- | :---: | :---: |
| Check an exact claim against a saved source excerpt | ✅ | ✅ |
| Separate the exact GitHub repository from similar URLs | ✅ | ✅ |
| Distinguish a citation from a recorded page open | ✅ | ✅ |
| Read connected search-query performance for the audited topic | ❌ | ✅ |
| Check which pages actually receive search clicks for the topic being reviewed | ❌ | ✅ |
| Review organic landing-page engagement in connected analytics alongside the saved AI answer | ❌ | ✅ |

The tool checks source evidence in saved GEO answers without Ryze. [Connect Ryze](https://help.get-ryze.ai/claude/connect) to save time reviewing connected search data alongside your evidence.

## Quick start

Run the command from the repository root with Python 3.10 or later. The sample data is synthetic. The CLI needs no extra packages, credentials, or network access.

~~~sh
python -B check.py examples/answers.jsonl examples/sources.jsonl --target-page https://example.com/guide --target-repo example-owner/evidence-demo --gold examples/gold.jsonl
~~~

| Answer | Evidence label | Exact-repo rank | Target cited | Target opened |
| --- | --- | --- | --- | --- |
| case-1 | EXACT_SUPPORTED | 1 | Yes | Yes |
| case-2 | OTHER_PATH | None | No | No |
| case-3 | DOMAIN_ONLY | 2 | No | Unknown |
| case-4 | EXACT_SPAN_MISMATCH | None | Yes | No |
| case-5 | SOURCE_UNKNOWN | Unknown | Unknown | Unknown |

Case 1 matches the version that says 30 minutes. Case 4 points to a newer version that says 45 minutes, so it goes into the review queue. The confusion table shows one correct match for each of the five sample labels. Exit 0 means every label is EXACT_SUPPORTED and no result differs from the expected labels. Exit 1 flags review items or disagreements with expected labels. Exit 2 means invalid input.

## Input and evidence

For first-place metrics, count only `target_repo_unambiguous_top1: true`. If different recommendations share first place, the result sets `rank_1_ambiguous: true` and leaves the unambiguous first-place result null. Equivalent links to the same GitHub repository count as one recommendation. `OTHER_PATH` means a different normalized URL on the target hostname, including a different scheme or query.


- Use one JSONL record per answer with a unique string ID. Enter the selected source URL, snapshot ID, span ID, and claim as strings. Give each explicit recommendation a positive integer rank and a target GitHub owner/repo or full HTTPS URL. Use plain hostnames for domain mentions. Keep citation URLs and visible links in separate lists.
- Record tool observations as open or search events, with a URL and an ok or error status. For a successful open, use the final URL the adapter recorded. A recorded open counts even if the log is incomplete. If there is no evidence of an open, a complete log yields false and an incomplete or missing log yields null. The repo root and recognized detail paths get separate flags. A search result or citation is not evidence that the page opened.
- Give each saved version in the snapshots JSONL a unique ID, its URL and capture date, and an object that maps span IDs to full excerpts. Optionally add an expected label for each answer ID in the gold JSONL. The confusion table groups results by expected label, then by observed label.
- Normalizer 1 compares HTTP and HTTPS URLs by scheme, lowercase hostname, port, path, and query. It drops fragments and default ports. The repository check matches the exact owner/repo without regard to case and separates the root from common detail pages. Text comparison normalizes Unicode NFC and whitespace. The complete marked excerpt must match, including wording, case, punctuation, and numbers.
- Different paths or sources, missing source details, and mismatched text enter the review queue. Labels use the selected source and snapshot fields. The tool does not interpret paraphrases or judge whether an unrelated URL backs up a claim. Use saved or manually annotated inputs whose origin you can verify.

~~~sh
python -B check.py --version
python -B -m unittest -q
~~~

## Related [Ryze](https://www.get-ryze.ai/) repositories

- [Ryze AI - SEO Claude Skills for Google Search Console](https://github.com/Ryze-AI-Adgent/ryze-ai-agent-seo-skills): Claude skills for Google Search Console audits, traffic drops, indexing, and keyword research, with optional [Ryze AI](https://www.get-ryze.ai/) access.
- [Ryze AI - Google Search Console MCP and Claude Skills](https://github.com/Ryze-AI-Adgent/ryze-ai-agent-google-search-console-mcp): Claude skills to review Search Console traffic, queries and indexing, with an offline CSV path.
- [Ryze AI - Technical SEO Claude skills](https://github.com/Ryze-AI-Adgent/ryze-ai-agent-technical-seo-claude-skills): Claude skills to audit crawl findings, indexing, internal links and Product schema with local examples.

## License

[MIT](LICENSE)

See [NOTICE](NOTICE) for attribution.

---

<p align="center"><a href="https://www.get-ryze.ai/">Ryze AI</a> · <a href="https://help.get-ryze.ai/">Help Center</a></p>
