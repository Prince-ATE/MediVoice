"""
Module 5 - Medical Entity Extraction  (DFD process P5)
======================================================
Extracts clinical entities from the English consultation text, assigns
ICD-10-CM / RxNorm codes and detects Protected Health Information (PHI).

Providers
---------
``LocalMedicalNLP``  - offline, dictionary + rule based (default)
``AwsComprehendMedical`` - Amazon Comprehend Medical (optional)

Both return the same structure::

    {
      "entities":    [ {category, text, code_system, code, description,
                        attribute, confidence, negated}, ... ],
      "masked_text": "text with PHI replaced by [NAME], [AGE] ...",
      "demographics": {"name": str|None, "age": int|None, "gender": str|None},
    }

Algorithm (LocalMedicalNLP)
---------------------------
1. Split the text into sentences.
2. For every sentence, scan it with longest-match-first patterns built from
   the lexicon (so "lower back pain" wins over "back pain" and "pain").
3. NegEx: if a negation cue occurs within the 5 words before a finding,
   the finding is flagged ``negated`` and excluded from complaints.
4. For medications, parse strength / frequency / duration / meal timing
   from the same sentence.
5. Time expressions ("for 3 days", "since yesterday") are captured and
   attached to the nearest preceding symptom in the sentence.
6. PHI (names, ages, phone numbers, e-mails, dates) is detected with
   regular expressions and masked in ``masked_text``.
"""
import re

from . import lexicon

# ---------------------------------------------------------------------------
# Pre-compiled patterns (built once at import time for efficiency)
# ---------------------------------------------------------------------------

def _build_pattern(terms):
    """Alternation regex, longest terms first, matching whole words only."""
    ordered = sorted(terms, key=len, reverse=True)
    body = "|".join(re.escape(t) for t in ordered)
    return re.compile(rf"(?<![\w-])({body})(?![\w-])", re.IGNORECASE)


_SYMPTOM_RE = _build_pattern(lexicon.SYMPTOMS)
_CONDITION_RE = _build_pattern(lexicon.CONDITIONS)
_MEDICATION_RE = _build_pattern(lexicon.MEDICATIONS)
_TEST_RE = _build_pattern(lexicon.TESTS)
_PROCEDURE_RE = _build_pattern(lexicon.PROCEDURES)
_ANATOMY_RE = _build_pattern(lexicon.ANATOMY)

_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "a": 1, "an": 1, "few": 3, "couple of": 2}
_NUM = r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|a|an|few|couple of)"
_TIME_RE = re.compile(
    rf"\b((?:for|since|from|past|last)\s+(?:the\s+)?(?:{_NUM}\s+)?"
    r"(?:days?|weeks?|months?|years?|hours?|nights?)"
    r"|since\s+(?:yesterday|morning|last night|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|(?:yesterday|today|last night|this morning))\b",
    re.IGNORECASE,
)

_STRENGTH_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s?(mg|mcg|g|ml|iu|units?)\b", re.IGNORECASE)
_DURATION_RE = re.compile(rf"\bfor\s+{_NUM}\s+(days?|weeks?)\b", re.IGNORECASE)
_FREQUENCY = [  # (regex, schedule M-A-N)
    (re.compile(r"\b(three times|thrice)\s+(a|per|in a)\s+day|\bthrice daily\b|\btds\b", re.I), "1-1-1"),
    (re.compile(r"\b(twice|two times)\s+(a|per|in a)\s+day|\btwice daily\b|\bbd\b|morning and (night|evening)", re.I), "1-0-1"),
    (re.compile(r"\b(once|one time)\s+(a|per|in a)\s+day|\bonce daily\b|\bod\b|\bdaily\b", re.I), "1-0-0"),
    (re.compile(r"\b(at night|at bedtime|before sleeping|before bed)\b", re.I), "0-0-1"),
    (re.compile(r"\b(in the morning)\b", re.I), "1-0-0"),
    (re.compile(r"\b(when needed|if needed|as needed|sos|if required)\b", re.I), "SOS"),
]
_MEAL_RE = [
    (re.compile(r"\b(after (food|meals?|eating|breakfast|lunch|dinner))\b", re.I), "After Food"),
    (re.compile(r"\b(before (food|meals?|eating|breakfast)|empty stomach)\b", re.I), "Before Food"),
]
_ROUTE_RE = [
    (re.compile(r"\b(syrup|tablet|tab|capsule|cap|drops?|orally|by mouth)\b", re.I), "Oral"),
    (re.compile(r"\b(injection|inj|intravenous|iv)\b", re.I), "Injection"),
    (re.compile(r"\b(inhaler|puffs?|nebuli[sz]ation)\b", re.I), "Inhalation"),
    (re.compile(r"\b(cream|ointment|gel|apply|lotion)\b", re.I), "Topical"),
]

# PHI patterns ------------------------------------------------------------
_NAME_RE = re.compile(
    r"\b(?:my name is|name is|i am|this is|patient(?:'s)? name is|mr\.?|mrs\.?|ms\.?|miss|shri|smt\.?)"
    r"\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"
)
_AGE_RE = re.compile(
    r"\b(?:(\d{1,3})\s*(?:years?|yrs?)(?:\s+old|\s+of age)?|age(?:d)?\s*(?:is|of)?\s*(\d{1,3}))\b",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
_DATE_RE = re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b")
_GENDER_HINTS = {
    "Female": re.compile(r"\b(female|woman|lady|girl|she|her|mother|wife|daughter|pregnant)\b", re.I),
    "Male": re.compile(r"\b(male|man|boy|he|his|him|father|husband|son)\b", re.I),
}
_NEG_WINDOW = 5  # words
# a disease name directly followed by one of these words is a test, not a diagnosis
_TEST_CONTEXT_RE = re.compile(r"\s*(?:ns1\s*|antigen\s*|igm\s*)?(?:test|tests|report|screening|level)\b",
                              re.IGNORECASE)


def _sentences(text):
    parts = re.split(r"(?<=[.!?।])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


def _is_negated(sentence, start):
    """NegEx-style check: negation cue within the preceding word window."""
    before = sentence[:start].lower()
    # a negation does not cross a conjunction like "but"
    before = re.split(r"\b(but|however|although)\b", before)[-1]
    window = " ".join(before.split()[-_NEG_WINDOW:])
    return any(re.search(rf"(?<![\w']){re.escape(cue)}(?![\w'])", window) for cue in lexicon.NEGATION_CUES)


def _is_hypothetical(sentence, start):
    """ConText-style check: 'if', 'in case' ... shortly before the finding."""
    before = re.split(r"\b(but|however|although|then)\b", sentence[:start].lower())[-1]
    window = " ".join(before.split()[-_NEG_WINDOW:])
    return any(re.search(rf"(?<![\w']){re.escape(cue)}(?![\w'])", window)
               for cue in lexicon.HYPOTHETICAL_CUES)


def _word_to_int(token):
    token = token.lower()
    return int(token) if token.isdigit() else _NUM_WORDS.get(token)


def parse_dosage(sentence):
    """Extract dosage attributes for a medication mentioned in ``sentence``.

    :return: dict with strength, schedule, duration_days, meal_timing, route
    """
    info = {"strength": None, "schedule": None, "duration_days": None,
            "meal_timing": None, "route": None}
    m = _STRENGTH_RE.search(sentence)
    if m:
        info["strength"] = f"{m.group(1)} {m.group(2).lower()}"
    for regex, schedule in _FREQUENCY:
        if regex.search(sentence):
            info["schedule"] = schedule
            break
    m = _DURATION_RE.search(sentence)
    if m:
        n = _word_to_int(m.group(1)) or 1
        info["duration_days"] = str(n * 7 if m.group(2).lower().startswith("week") else n)
    for regex, meal in _MEAL_RE:
        if regex.search(sentence):
            info["meal_timing"] = meal
            break
    for regex, route in _ROUTE_RE:
        if regex.search(sentence):
            info["route"] = route
            break
    return info


def detect_phi(text):
    """Return (phi_entities, masked_text, demographics)."""
    phi, demographics = [], {"name": None, "age": None, "gender": None}
    spans = []

    for m in _NAME_RE.finditer(text):
        name = m.group(1)
        if name.lower() in lexicon.SYMPTOMS or name.lower() in lexicon.CONDITIONS:
            continue
        spans.append((m.start(1), m.end(1), "NAME", name))
        demographics["name"] = demographics["name"] or name
    for m in _AGE_RE.finditer(text):
        value = m.group(1) or m.group(2)
        if value and 0 < int(value) <= 120:
            g = 1 if m.group(1) else 2
            spans.append((m.start(g), m.end(g), "AGE", value))
            demographics["age"] = demographics["age"] or int(value)
    for regex, label in ((_PHONE_RE, "PHONE"), (_EMAIL_RE, "EMAIL"), (_DATE_RE, "DATE")):
        for m in regex.finditer(text):
            spans.append((m.start(), m.end(), label, m.group()))

    female = len(_GENDER_HINTS["Female"].findall(text))
    male = len(_GENDER_HINTS["Male"].findall(text))
    if female or male:
        demographics["gender"] = "Female" if female > male else "Male" if male > female else None

    # mask from the end so earlier offsets stay valid; skip overlaps
    masked, last_start = text, len(text) + 1
    for start, end, label, value in sorted(spans, key=lambda s: s[0], reverse=True):
        if end > last_start:
            continue
        masked = masked[:start] + f"[{label}]" + masked[end:]
        last_start = start
        phi.append({"category": "PHI", "text": value, "code_system": None, "code": None,
                    "description": label, "attribute": None, "confidence": 0.9, "negated": False})
    phi.reverse()
    return phi, masked, demographics


class LocalMedicalNLP:
    """Offline medical NLP engine based on the curated lexicon."""

    name = "local-lexicon-nlp"

    def analyse(self, text):
        entities, seen = [], set()

        def add(category, surface, code_system=None, code=None, description=None,
                attribute=None, confidence=0.95, negated=False):
            key = (category, (description or surface).lower(), negated)
            if key in seen:
                # a definite mention replaces an earlier hypothetical one ("if fever..." then "has fever")
                prev = next(e for e in entities if (e["category"], (e["description"] or e["text"]).lower(),
                                                    e["negated"]) == key)
                if prev.get("hypothetical") and attribute != "hypothetical":
                    prev["hypothetical"], prev["attribute"] = False, attribute
                return None
            seen.add(key)
            ent = {"category": category, "text": surface, "code_system": code_system, "code": code,
                   "description": description, "attribute": attribute,
                   "confidence": confidence, "negated": negated}
            entities.append(ent)
            return ent

        # priority breaks ties between equally long matches of different kinds
        scanners = ((_MEDICATION_RE, "MEDICATION", 0), (_TEST_RE, "TEST", 1),
                    (_CONDITION_RE, "CONDITION", 2), (_SYMPTOM_RE, "SYMPTOM", 3),
                    (_PROCEDURE_RE, "PROCEDURE", 4), (_ANATOMY_RE, "ANATOMY", 5))

        for sentence in _sentences(text):
            # 1. collect candidate matches of every category
            candidates = [(m, category, prio) for regex, category, prio in scanners
                          for m in regex.finditer(sentence)]
            # 2. longest match wins ("blood sugar" test beats "sugar" condition)
            candidates.sort(key=lambda c: (-(c[0].end() - c[0].start()), c[2], c[0].start()))
            taken, accepted = [], []
            for m, category, _ in candidates:
                if all(m.end() <= a or m.start() >= b for a, b in taken):
                    taken.append((m.start(), m.end()))
                    accepted.append((m, category))
            accepted.sort(key=lambda c: c[0].start())

            # 3. turn accepted matches into coded entities
            med_starts = [m.start() for m, c in accepted if c == "MEDICATION"]
            tail = sentence[max(med_starts):] if med_starts else ""
            consumed_until = -1  # end of a phrase already turned into one entity
            for m, category in accepted:
                if m.start() < consumed_until:
                    continue
                surface = m.group(1)
                negated = _is_negated(sentence, m.start())
                test_ctx = _TEST_CONTEXT_RE.match(sentence, m.end())
                if category in ("CONDITION", "SYMPTOM") and test_ctx:
                    # "dengue NS1 test", "sugar test" -> an ordered test, not a diagnosis
                    phrase = (surface + test_ctx.group(0)).strip()
                    add("TEST", phrase, description=phrase.lower(), confidence=0.85)
                    consumed_until = test_ctx.end()
                elif category in ("CONDITION", "SYMPTOM"):
                    table = lexicon.CONDITIONS if category == "CONDITION" else lexicon.SYMPTOMS
                    code, desc = table[surface.lower()]
                    hypothetical = not negated and _is_hypothetical(sentence, m.start())
                    ent = add(category, surface, "ICD-10-CM", code, desc,
                              attribute="hypothetical" if hypothetical else self._time_after(sentence, m.end()),
                              confidence=0.9 if negated else 0.95, negated=negated)
                    if ent is not None:
                        ent["hypothetical"] = hypothetical
                elif category == "MEDICATION":
                    rxcui, generic, drug_class = lexicon.MEDICATIONS[surface.lower()]
                    # dosage belongs to the clause up to the next medicine in the sentence;
                    # duration / meal timing said once at the end apply to all medicines
                    nxt = next((st for st in med_starts if st > m.start()), len(sentence))
                    dosage = parse_dosage(sentence[m.start():nxt])
                    if dosage["schedule"] is None:  # bare name: "Dolo and cetirizine for 5 days"
                        shared = parse_dosage(tail)
                        for key in ("schedule", "duration_days", "meal_timing"):
                            dosage[key] = dosage[key] or shared[key]
                    attr = "; ".join(f"{k}={v}" for k, v in dosage.items() if v)
                    ent = add("MEDICATION", surface, "RxNorm" if rxcui else None, rxcui, generic,
                              attribute=attr or drug_class, confidence=0.95 if rxcui else 0.75,
                              negated=negated)
                    if ent:
                        ent["dosage"] = dosage
                        ent["drug_class"] = drug_class
                else:
                    add(category, surface, description=surface.lower(), confidence=0.85,
                        negated=negated)

            for m in _TIME_RE.finditer(sentence):
                add("TIME_EXPRESSION", m.group(1), description=m.group(1).lower(), confidence=0.8)

        phi, masked, demographics = detect_phi(text)
        entities.extend(phi)
        return {"entities": entities, "masked_text": masked, "demographics": demographics,
                "engine": self.name}

    @staticmethod
    def _time_after(sentence, pos):
        """Duration phrase that follows a finding in the same sentence."""
        m = _TIME_RE.search(sentence, pos)
        if m and m.start() - pos <= 40:
            return m.group(1)
        return None


class AwsComprehendMedical:
    """Amazon Comprehend Medical provider (requires AWS credentials)."""

    name = "aws-comprehend-medical"
    _CATEGORY = {"MEDICAL_CONDITION": "CONDITION", "MEDICATION": "MEDICATION",
                 "TEST_TREATMENT_PROCEDURE": "TEST", "ANATOMY": "ANATOMY",
                 "TIME_EXPRESSION": "TIME_EXPRESSION"}

    def __init__(self, region):
        import boto3  # imported lazily: optional dependency
        self.client = boto3.client("comprehendmedical", region_name=region)

    def analyse(self, text):
        chunk = text[:9500]  # API limit is 10 000 characters
        entities = []
        for e in self.client.infer_icd10_cm(Text=chunk).get("Entities", []):
            concept = (e.get("ICD10CMConcepts") or [{}])[0]
            negated = any(t.get("Name") == "NEGATION" for t in e.get("Traits", []))
            entities.append({"category": "CONDITION", "text": e["Text"], "code_system": "ICD-10-CM",
                             "code": concept.get("Code"), "description": concept.get("Description"),
                             "attribute": None, "confidence": e.get("Score", 0), "negated": negated})
        for e in self.client.infer_rx_norm(Text=chunk).get("Entities", []):
            concept = (e.get("RxNormConcepts") or [{}])[0]
            entities.append({"category": "MEDICATION", "text": e["Text"], "code_system": "RxNorm",
                             "code": concept.get("Code"), "description": concept.get("Description"),
                             "attribute": None, "confidence": e.get("Score", 0), "negated": False,
                             "dosage": parse_dosage(text)})
        for e in self.client.detect_entities_v2(Text=chunk).get("Entities", []):
            cat = self._CATEGORY.get(e.get("Category"))
            if cat in ("TEST", "ANATOMY", "TIME_EXPRESSION"):
                entities.append({"category": cat, "text": e["Text"], "code_system": None, "code": None,
                                 "description": e["Text"].lower(), "attribute": None,
                                 "confidence": e.get("Score", 0), "negated": False})
        phi, masked, demographics = detect_phi(text)
        entities.extend(phi)
        return {"entities": entities, "masked_text": masked, "demographics": demographics,
                "engine": self.name}


def get_medical_nlp(config):
    if config["MEDICAL_NLP_PROVIDER"] == "aws":
        return AwsComprehendMedical(config["AWS_REGION"])
    return LocalMedicalNLP()
