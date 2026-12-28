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
major main key summary summarize item section disclosure disclosures explain question give please matter
identify identified associate associated consider considered
would could can should may might will has have had been being
""".split())


# A trailing document reference constrains the source, not the risk topic.
# Remove only a bounded prepositional filing reference, not "annual" itself.
SOURCE_CONTEXT = re.compile(
    r"\b(?:in|from|according to)\s+"
    r"(?:(?:the|its|their|this|that|company['’]s)\s+)?"
    r"(?:(?:fy\s*)?(?:19|20)\d{2}\s+)?"
    r"(?:annual\s+(?:report|filing)s?|(?:form\s+)?10\s*[-–]?\s*k(?:\s+filing)?|filing|item\s+\d+[a-z]?)"
    r"(?=\s*[?.!,;:]*\s*$)", re.I
)


def strip_source_context(question):
    """Drop a trailing filing reference, leaving scope validation untouched."""
    original=str(question)
    if not SOURCE_CONTEXT.search(original):
        return original
    return SOURCE_CONTEXT.sub("", original).strip(" \t?.!,;:")


def _stem(word):
    # Deliberately lightweight morphology, no extra language-model dependency.
    # Match common compound and inflection variants without requiring exact
    # punctuation, e.g. cyberattack(s) and cybersecurity share a topic.
    if word in {"cybersecurity", "cyberattack", "cyberattacks", "cyberthreat", "cyberthreats", "cyber"}:
        return "cyber"
    if word in {"regulatory","regulator","regulators"}:
        return "regulat"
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
    return [_stem(w) for w in _words(strip_source_context(question)) if len(w)>1 and w not in ignored and not re.fullmatch(r"fy\d{4}", w) and w != "fy"]


# A small, issuer-independent vocabulary for evidence selection only.
# Keep the retrieval scoring vocabulary unchanged: these equivalences resolve
# common wording differences in the already retrieved source sentences.
_SELECTION_EQUIVALENTS = {
    "dependenc": "depend",
    "dependency": "depend",
    "dependent": "depend",
    "forecast": "predict",
    "abus": "misus",
}
# When topic coverage is tied, prefer evidence that explicitly describes a
# requested relationship or activity over evidence containing only its context.
_RELATIONSHIP_TERMS = frozenset({"depend", "predict", "handl", "misus"})


def _selection_term(word):
    return _SELECTION_EQUIVALENTS.get(word, word)


# Match explicit misuse relationships even when the source uses a phrase
# rather than the word "misuse". This affects only sentence selection,
# not retrieval, and supplies no issuer- or benchmark-specific knowledge.
_IMPROPER_USE = re.compile(r"\bimproper\s+(?:use|purposes?)\b", re.I)


def _selection_words(text, scope_words=()):
    words = [_selection_term(w) for w in topic_words(text, scope_words)]
    if "misus" not in words and _IMPROPER_USE.search(text):
        words.append("misus")
    return words


def _topic_coverage(terms, words):
    hits = terms.intersection(words)
    return len(hits), len(hits & _RELATIONSHIP_TERMS)


_CYBER_CONTEXT = re.compile(
    r"\b(?:security|vulnerabilit\w*|malware|ransomware|data breach\w*|unauthori[sz]ed access)\b",
    re.I,
)
_HACKER = re.compile(r"\bhackers?\b", re.I)
_ATTACK = re.compile(r"\b(?:attacks?|attacked|attacking)\b", re.I)


def _has_cyber_context(text):
    # Generic attacks or threats alone are ambiguous. Explicit hackers in
    # conjunction with attacks are also credible cybersecurity context.
    return bool(_CYBER_CONTEXT.search(text) or (_HACKER.search(text) and _ATTACK.search(text)))


def relevant(question, text, section=None, scope_words=()):
    terms = set(_selection_words(question, scope_words))
    if not terms:
        # Only a genuinely broad risk-disclosure request may use generic excerpts.
        return section == "1a" and bool(re.search(r"\b(risks?|disclosures?|risk factors)\b", question, re.I))
    hits = terms.intersection(_selection_words(text, scope_words))
    # For a specific cyber question, incidental product/technology terms
    # alone are not enough. Common security incident wording is accepted.
    if "cyber" in terms and "cyber" not in hits and not _has_cyber_context(text):
        return False
    # Long multi-topic questions need more than two incidental matches.
    minimum = min(3, max(1, (len(terms)+1)//2))
    if len(terms) >= 2:
        minimum = max(2, minimum)
    return len(hits) >= minimum


def complete_sentences(text):
    """Return contiguous, complete-looking source sentences; skip ragged edges."""
    clean = re.sub(r"\s+", " ", str(text)).strip()
    out = []
    # SEC risk sections frequently use bullet items terminated by semicolons.
    # Keep exact, complete-looking bullet spans; do not synthesize punctuation.
    pieces = re.split(r"(?=•)", clean)
    for part_index, part in enumerate(pieces):
        part = part.strip()
        if not part:
            continue
        if part.startswith("•"):
            if 12 <= len(part) <= 1000 and (part[-1] in ".!?;" or part_index < len(pieces)-1):
                out.append(part)
                continue
            # Too long or ragged at the end: individual complete sentences only.
        for index, sentence in enumerate(re.split(r"(?<=[.!?])\s+", part)):
            sentence = sentence.strip()
            if not 12 <= len(sentence) <= 1000 or sentence[-1] not in ".!?":
                continue
            if index == 0 and sentence[0].islower():
                continue
            out.append(sentence)
    return out


LIMIT_REQUEST = re.compile(r"\b(?:limitations?|constraints?|drawbacks?|shortcomings?)\b", re.I)
LIMIT_EVIDENCE = re.compile(
    r"\b(?:may not|cannot|can't|unable|not effective|ineffective|does not|do not|"
    r"insufficient|not guarantee)\b", re.I)
LIMIT_SECONDARY = re.compile(r"\b(?:only|limited|limiting|partially|partial|up to)\b", re.I)


def first_per_group(ranked):
    """Reserve one strong deterministic excerpt for each requested group."""
    return [ranked[group][0] for group in sorted(ranked) if ranked[group]]


def rank_candidates(question, evidence, scope_words=()):
    """Rank exact sentence candidates across every retrieved chunk, per group."""
    qwords = _selection_words(question, scope_words)
    terms = set(qwords)
    pairs = set(zip(qwords, qwords[1:]))
    groups = defaultdict(list)
    for e in evidence:
        if e.get("kind") == "fact":
            continue
        group = (e["ticker"], e["fiscal_year"])
        for sentence in complete_sentences(e["text"]):
            if relevant(question, sentence, e.get("section"), scope_words):
                words = _selection_words(sentence, scope_words)
                groups[group].append((e, sentence, words, terms.intersection(words)))
    ranked = {}
    for group, rows in groups.items():
        df = Counter(term for _, _, words, _ in rows for term in set(words) & terms)
        n = len(rows)
        def key(row):
            e, sentence, words, hits = row
            adjacent = len(pairs.intersection(zip(words, words[1:])))
            rarity = sum(log(1 + (n + 1) / (df[t] + 1)) for t in hits)
            limitation = (2 if LIMIT_EVIDENCE.search(sentence) else int(bool(LIMIT_SECONDARY.search(sentence)))) if LIMIT_REQUEST.search(question) else 0
            return (-limitation, -len(hits), -len(hits & _RELATIONSHIP_TERMS),
                    -adjacent, -rarity, -float(e.get("score", 0)),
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


def focused_lexical_scores(question, texts, scope_words=()):
    """Scoped BM25 with consistent topic normalization and a local phrase bonus.

    Returns one score per source chunk. Metadata is not a lexical feature here:
    the caller has already enforced company/year/section. No stored vectors
    or chunks are changed. A zero-topic request retains the normal retriever.
    """
    words = topic_words(question, scope_words)
    terms = set(words)
    if not terms:
        return None
    docs = [topic_words(text, scope_words) for text in texts]
    counts = [Counter(ws) for ws in docs]
    n = len(docs)
    if not n:
        return []
    df = Counter(t for doc in counts for t in doc if t in terms)
    weights = {t: log(1 + (n-df[t]+0.5)/(df[t]+0.5)) for t in terms}
    avg = max(1, sum(map(len, docs))/n)
    pairs = set(zip(words, words[1:]))
    scores = []
    for ws, doc in zip(docs, counts):
        k = 1.5*(0.25+0.75*len(ws)/avg)
        bm = sum(weights[t]*doc[t]*2.5/(doc[t]+k) for t in terms if doc[t])
        phrase = sum(min(weights[a],weights[b]) for a,b in pairs.intersection(zip(ws,ws[1:])))
        scores.append(bm + 0.5*phrase)
    return scores



def merge_model_quotes(question, ranked, evidence, model_quotes, risk_delta=False, scope_words=()):
    """Preserve a strong ranked excerpt without discarding model choices.

    Verification still checks source identity, exact substring, relevance,
    duplicate and per-group caps. On risk-delta where only one quote is
    allowed per group, reserve the ranked quote only if model choices cover
    fewer topical or relationship terms (or there is no source-matched model choice).
    """
    fallback = fallback_quotes(ranked, 1 if risk_delta else 2)
    primary = first_per_group(ranked)
    if not risk_delta:
        return primary + model_quotes + fallback
    terms = set(_selection_words(question, scope_words))
    def coverage(q):
        return _topic_coverage(terms, _selection_words(q["quote"], scope_words))
    preferred = []
    for q in primary:
        e = evidence[q["id"]]
        group = (e["ticker"], e["fiscal_year"])
        matching = []
        for candidate in model_quotes:
            source = evidence.get(candidate["id"])
            if not source or source.get("kind") == "fact":
                continue
            if (source["ticker"],source["fiscal_year"]) != group:
                continue
            exact = " ".join(candidate["quote"].split()) in " ".join(source["text"].split())
            if exact and relevant(question,candidate["quote"],source.get("section"),scope_words):
                matching.append(candidate)
        if not matching or max(map(coverage, matching)) < coverage(q):
            preferred.append(q)
    return preferred + model_quotes + fallback
