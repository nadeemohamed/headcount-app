"""duplicates.py — finds RSVPs that MIGHT be the same person.

Step 1 (always): simple rules find candidate pairs (nicknames, accents,
         reversed names, near-identical spellings, same email username).
Step 2 (optional): if ANTHROPIC_API_KEY is set, an AI model gives a second
         opinion on those candidate pairs only.

Nothing is ever removed automatically. The organizer always decides.
Exact duplicate emails never get here: the server blocks them at signup.
"""

import json
import os
import re
import unicodedata
import urllib.request

# Groups of first names that are often the same person.
NICKNAME_GROUPS = [
    ["robert", "bob", "rob", "bobby", "robbie"],
    ["william", "will", "bill", "billy", "liam"],
    ["alexander", "alexandre", "alex", "alec", "sasha"],
    ["alexandra", "alex", "sasha", "lexi"],
    ["michael", "mike", "mikey", "mick", "michel"],
    ["elizabeth", "elisabeth", "liz", "beth", "lizzie", "eliza", "betty"],
    ["katherine", "catherine", "kate", "katie", "kathy", "cathy", "cat"],
    ["christopher", "christophe", "chris"],
    ["jonathan", "jon", "john", "johnny", "jean"],
    ["nicholas", "nicolas", "nick", "nico"],
    ["daniel", "dan", "danny"],
    ["matthew", "matt", "mathieu", "matthieu"],
    ["joseph", "joe", "joey"],
    ["james", "jim", "jimmy", "jamie"],
    ["jennifer", "jen", "jenny"],
    ["samuel", "sam", "sammy"],
    ["samantha", "sam", "sammy"],
    ["benjamin", "ben", "benji"],
    ["anthony", "tony", "antoine"],
    ["stephanie", "steph", "stephane"],
    ["francois", "frank", "francis"],
    ["guillaume", "will"],
    ["mohammed", "mohamed", "muhammad", "mohammad", "mo"],
    ["abdullah", "abdallah", "abdellah"],
    ["youssef", "yousef", "yusuf", "joseph"],
    ["ibrahim", "abraham", "ibra"],
]

_groups_by_name = {}
for i, group in enumerate(NICKNAME_GROUPS):
    for n in group:
        _groups_by_name.setdefault(n, set()).add(i)


def normalize_name(name):
    """'Hélène  O'Brien' -> 'helene obrien'"""
    text = unicodedata.normalize("NFD", str(name))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")  # remove accents
    text = re.sub(r"[^a-z\s-]", "", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def _parts(name):
    parts = normalize_name(name).split()
    return {
        "first": parts[0] if parts else "",
        "last": parts[-1] if len(parts) > 1 else "",
        "full": " ".join(parts),
    }


def _are_nicknames(a, b):
    if a == b:
        return False
    return bool(_groups_by_name.get(a, set()) & _groups_by_name.get(b, set()))


def levenshtein(a, b):
    """Number of single-letter edits to turn a into b."""
    row = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, row[0] = row[0], i
        for j in range(1, len(b) + 1):
            tmp = row[j]
            row[j] = min(row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
            prev = tmp
    return row[len(b)]


def _email_user(canonical):
    return str(canonical).split("@")[0]


def _reasons(a, b):
    reasons = []
    na, nb = _parts(a["name"]), _parts(b["name"])
    ua, ub = _email_user(a["canonicalEmail"]), _email_user(b["canonicalEmail"])

    if na["full"] and na["full"] == nb["full"]:
        reasons.append("Same name")
    else:
        if na["last"] and na["last"] == nb["last"] and _are_nicknames(na["first"], nb["first"]):
            reasons.append(f'Same last name, and "{na["first"]}" and "{nb["first"]}" are often the same first name')
        if na["last"] and nb["last"] and na["first"] == nb["last"] and na["last"] == nb["first"]:
            reasons.append("Same name written in reverse order")
        if len(na["full"]) >= 5 and len(nb["full"]) >= 5:
            d = levenshtein(na["full"], nb["full"])
            if 0 < d <= 2:
                reasons.append("Names differ by only one or two letters")

    if len(ua) >= 4 and ua == ub:
        reasons.append(f'Same email username ("{ua}") at different email providers')
    else:
        # e.g. "tremblay.robert@concordia.ca" vs a guest named "Robert Tremblay"
        la, lb = re.sub(r"[^a-z]", "", ua), re.sub(r"[^a-z]", "", ub)
        last_b, last_a = nb["last"].replace("-", ""), na["last"].replace("-", "")
        if len(last_b) >= 4 and nb["first"] and na["first"] and last_b in la and na["first"][0] == nb["first"][0]:
            reasons.append(f"{a['name']}'s email contains {b['name']}'s last name")
        elif len(last_a) >= 4 and na["first"] and nb["first"] and last_a in lb and na["first"][0] == nb["first"][0]:
            reasons.append(f"{b['name']}'s email contains {a['name']}'s last name")

    return reasons


def find_candidate_pairs(rsvps):
    """Rule-based search over the guests of ONE event."""
    pairs = []
    for i in range(len(rsvps)):
        for j in range(i + 1, len(rsvps)):
            reasons = _reasons(rsvps[i], rsvps[j])
            if reasons:
                pairs.append({"a": rsvps[i], "b": rsvps[j], "reasons": reasons})
    return pairs


def _ai_review(pairs):
    """Optional AI second opinion. Sends only names and the part of each
    email BEFORE the @ (data minimization). Returns None if AI is off or
    fails, so the feature always still works with rules alone."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key or not pairs:
        return None

    items = [
        {
            "index": i,
            "guestA": {"name": p["a"]["name"], "emailUser": _email_user(p["a"]["canonicalEmail"])},
            "guestB": {"name": p["b"]["name"], "emailUser": _email_user(p["b"]["canonicalEmail"])},
        }
        for i, p in enumerate(pairs[:30])
    ]
    prompt = (
        "You help an event organizer spot people who RSVPed twice. For each pair below, "
        "decide if the two guests are LIKELY the same person (consider nicknames, accents, "
        "name order, typos, email usernames). Two different people can share a name, so be "
        "cautious. Reply with ONLY a JSON array like "
        '[{"index":0,"likelySame":true,"reason":"one short sentence"}].\n\n' + json.dumps(items)
    )
    body = json.dumps({
        "model": os.environ.get("AI_MODEL", "claude-haiku-5-5"),
        "max_tokens": 1000,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={"content-type": "application/json", "x-api-key": api_key, "anthropic-version": "2023-06-01"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            data = json.loads(res.read())
        text = "".join(c.get("text", "") for c in data.get("content", []))
        match = re.search(r"\[.*\]", text, re.S)
        if not match:
            return None
        verdicts = {}
        for v in json.loads(match.group(0)):
            if isinstance(v.get("index"), int) and isinstance(v.get("likelySame"), bool):
                verdicts[v["index"]] = {"likelySame": v["likelySame"], "reason": str(v.get("reason", ""))[:300]}
        return verdicts
    except Exception as err:  # network error, bad JSON, etc.
        print("AI duplicate review failed, using rules only:", err)
        return None


def find_possible_duplicates(rsvps):
    pairs = find_candidate_pairs(rsvps)
    ai = _ai_review(pairs)

    result = [
        {
            "a": {"id": p["a"]["id"], "name": p["a"]["name"], "email": p["a"]["email"]},
            "b": {"id": p["b"]["id"], "name": p["b"]["name"], "email": p["b"]["email"]},
            "reasons": p["reasons"],
            "ai": ai.get(i) if ai else None,
        }
        for i, p in enumerate(pairs)
    ]
    if ai:  # show the pairs the AI thinks are the same person first
        result.sort(key=lambda r: not (r["ai"] and r["ai"]["likelySame"]))
    return {"aiUsed": ai is not None, "pairs": result}
