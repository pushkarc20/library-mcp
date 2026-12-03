"""Pure search and grouping over rows the store already fetched. No network, no MCP.

Rows are expected newest-first, so ties in ranking keep recent links on top.

Matching: a query word matches at the start of a word in a link's title, summary or URL.
A link is returned if it matches at least half of the query words (rounded up, minimum
one). Links matching more words rank first, so partial matches come after full ones.
"""
import re

from sanitize import MAX_THEME, clean_text, link_detail, link_listing

MAX_QUERY = 100
MAX_TERMS = 8


def _terms(query):
    cleaned = clean_text(query, MAX_QUERY).lower()
    return [t for t in cleaned.split(" ") if t][:MAX_TERMS]


def _prefix_pattern(term):
    """Match the term at the start of a word, so 'ai' does not match inside 'explained'."""
    return re.compile(r"(?<!\w)" + re.escape(term))


def _match(detail, patterns):
    """Return (how many terms matched, score). Title hits count most."""
    title = detail["title"].lower()
    body = " ".join([*detail["bullets"], detail["quote"], detail["theme"]]).lower()
    url = detail["url"].lower()
    matched = 0
    score = 0
    for p in patterns:
        in_title, in_body, in_url = bool(p.search(title)), bool(p.search(body)), bool(p.search(url))
        if in_title or in_body or in_url:
            matched += 1
            score += 3 * in_title + in_body + in_url
    return matched, score


def _theme_key(theme):
    return clean_text(theme, MAX_THEME).lower()


def search_links(rows, query, theme=None, limit=10):
    terms = _terms(query)
    if not terms:
        return []
    patterns = [_prefix_pattern(t) for t in terms]
    theme_key = _theme_key(theme) if theme is not None else None
    minimum = (len(terms) + 1) // 2  # at least half the words, rounded up (never below 1)

    candidates = []
    for row in rows:
        detail = link_detail(row)
        if detail is None:
            continue
        if theme_key is not None and detail["theme"].lower() != theme_key:
            continue
        matched, score = _match(detail, patterns)
        if matched >= minimum:
            candidates.append((matched, score, row))

    # Most matched words first, then score. The sort is stable, so ties stay newest-first.
    candidates.sort(key=lambda c: (c[0], c[1]), reverse=True)
    return [link_listing(row) for _, _, row in candidates[:limit]]

def theme_counts(rows):
    """Themes with counts, grouped case-insensitively, biggest first."""
    counts, names = {}, {}
    for row in rows:
        listing = link_listing(row)
        if listing is None:
            continue
        key = listing["theme"].lower()
        names.setdefault(key, listing["theme"])
        counts[key] = counts.get(key, 0) + 1
    result = [{"theme": names[k], "count": n} for k, n in counts.items()]
    result.sort(key=lambda item: (-item["count"], item["theme"].lower()))
    return result


def links_in_theme(rows, theme, limit=50):
    key = _theme_key(theme)
    found = []
    for row in rows:
        listing = link_listing(row)
        if listing is not None and listing["theme"].lower() == key:
            found.append(listing)
            if len(found) == limit:
                break
    return found
