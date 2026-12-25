"""Small CPU-only, query-aware extractive evidence selection.

No gold labels or external model are used here. Topic matching is a conservative
lexical relevance heuristic, not a semantic entailment check.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from math import log
import re

# Generic question scaffolding; preserve substantive nouns and verbs.
SCAFFOLD = set("""the a an to of for in is was are were did does do what how why
and or on at compare between from with which this that these those company
companies disclosed disclose describes describe described report reported
fiscal year years risks risk show tell me its their our your they it
about as by against under across including applicable if only also one each both related factors
change changed changes changing difference differences over time
earlier later same unchanged wording comparable excerpt excerpts
major main disclosure disclosures explain question give please matter
would could can should may might will has have had been being
""".split())


def _stem(word):
    # Deliberately lightweight morphology, no extra language-model dependency.
    if len(word) > 5 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
    elif len(word) > 4 and word.endswith("ed"):
        word = word[:-2]
    # Common derivational pairs (competitive/competition, protect/protection,
    # innovate/innovation). Keep this a general morphology heuristic.
    for suffix, replacement in (("ition", ""), ("itive", ""), ("ation", "at"), ("tion", "t")):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            word = word[:-len(suffix)] + replacement
            break
    if len(word) > 4 and word.endswith("e"):
        word = word[:-1]
    return word


def _words(text):
    return re.findall(r"[a-z]+(?:\d+)?", str(text).lower())


def topic_words(question, scope_words=()):
    ignored = SCAFFOLD | {w for name in scope_words for w in _words(name)}
    return [_stem(w) for w in _words(question) if len(w)>1 and w not in ignored and not re.fullmatch(r"fy\d{4}", w) and w != "fy"]


def relevant(question, text, section=None, scope_words=()):
    terms = set(topic_words(question, scope_words))
    if not terms:
        # Only a genuinely broad risk-disclosure request may use generic excerpts.
        return section == "1a" and bool(re.search(r"\b(risks?|disclosures?|risk factors)\b", question, re.I))
    hits = terms.intersection(_stem(w) for w in _words(text))
    return len(hits) >= (2 if len(terms) >= 2 else 1)


def complete_sentences(text):
    """Return contiguous, complete-looking source sentences; skip ragged edges."""
    clean = re.sub(r"\s+", " ", str(text)).strip()
    out = []
    for index, sentence in enumerate(re.split(r"(?<=[.!?])\s+", clean)):
        sentence = sentence.strip()
        if not 12 <= len(sentence) <= 1000 or sentence[-1] not in ".!?":
            continue
        if index == 0 and sentence[0].islower():
            continue
        out.append(sentence)
    return out


def rank_candidates(question, evidence, scope_words=()):
    """Rank exact sentence candidates across every retrieved chunk, per group."""
    qwords = topic_words(question, scope_words)
    terms = set(qwords)
    pairs = set(zip(qwords, qwords[1:]))
    groups = defaultdict(list)
    for e in evidence:
        if e.get("kind") == "fact":
            continue
        group = (e["ticker"], e["fiscal_year"])
        for sentence in complete_sentences(e["text"]):
            if relevant(question, sentence, e.get("section"), scope_words):
                words = topic_words(sentence, scope_words)
                groups[group].append((e, sentence, words, terms.intersection(words)))
    ranked = {}
    for group, rows in groups.items():
        df = Counter(term for _, _, words, _ in rows for term in set(words) & terms)
        n = len(rows)
        def key(row):
            e, sentence, words, hits = row
            adjacent = len(pairs.intersection(zip(words, words[1:])))
            rarity = sum(log(1 + (n + 1) / (df[t] + 1)) for t in hits)
            return (-len(hits), -adjacent, -rarity, -float(e.get("score", 0)),
                    len(sentence), e["id"], sentence)
        unique = []
        for e, sentence, _, _ in sorted(rows, key=key):
            # Overlapping chunks often repeat the identical source sentence.
            norm = sentence.casefold()
            if any(norm in r["quote"].casefold() or r["quote"].casefold() in norm for r in unique):
                continue
            unique.append({"id": e["id"], "quote": sentence})
        ranked[group] = unique
    return ranked


def fallback_quotes(ranked, per_group=2):
    return [q for group in sorted(ranked) for q in ranked[group][:per_group]]


def candidate_payload(ranked, evidence, per_group=4, budget=8000):
    """Prompts contain whole short excerpts, not truncated chunk prefixes.
    Round-robin across groups preserves coverage under the global character cap.
    """
    selected = []
    for rank in range(per_group):
        for group in sorted(ranked):
            if rank >= len(ranked[group]):
                continue
            q = ranked[group][rank]
            e = evidence[q["id"]]
            cost = len(q["quote"]) + 120  # approximate JSON/metadata overhead
            if cost > budget:
                continue
            selected.append({"id": q["id"], "ticker": e["ticker"],
                             "fiscal_year": e["fiscal_year"], "text": q["quote"]})
            budget -= cost
    return selected
