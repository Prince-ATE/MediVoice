"""
Module 6 - Report Generation  (DFD process P6)
==============================================
Builds the structured medical report from the translated consultation and
the coded entities produced by Module 5.

Providers
---------
``TemplateReportGenerator`` - deterministic, rule-based, fully offline (default)
``ClaudeReportGenerator``   - Claude via the Anthropic API (``REPORT_PROVIDER=claude``)
``BedrockReportGenerator``  - Claude via Amazon Bedrock   (``REPORT_PROVIDER=bedrock``)

Whatever the provider, the output is validated against ``REPORT_SECTIONS``.
If an AI provider fails or returns invalid JSON, the pipeline falls back to
the template generator (FR-8: "fallback to predefined templates").

Report JSON structure
---------------------
``patient_information`` {name, age, gender, patient_id, consultation_date}
``allergies``           [str]
``chief_complaints``    [str]
``medical_history``     {past_conditions, current_medications, family_history}
``clinical_findings``   {physical_exam, vital_signs, test_results}
``diagnosis``           [{type, condition, icd10_code}]
``medications``         [{name, rxnorm_code, strength, schedule, route,
                          duration_days, meal_timing, purpose}]
``supportive_care``     [str]
``follow_up_instructions`` [str]
``additional_notes``    [str]
"""
import json
import re
from datetime import datetime

from . import lexicon

REPORT_SECTIONS = ("patient_information", "allergies", "chief_complaints", "medical_history",
                   "clinical_findings", "diagnosis", "medications", "supportive_care",
                   "follow_up_instructions", "additional_notes")

NOT_SPECIFIED = "Not specified"
_ALLERGY_RE = re.compile(r"\ballerg(?:ic|y)\s+(?:to\s+)?([a-z][a-z\s-]{2,30}?)(?:[.,;]|\band\b|$)",
                         re.IGNORECASE)
_VITAL_RE = re.compile(
    r"\b(?:bp|blood pressure)\s*(?:is|was|of)?\s*(\d{2,3}\s*/\s*\d{2,3})"
    r"|\b(?:temperature|temp|fever)\s*(?:is|was|of)?\s*(\d{2,3}(?:\.\d)?)\s*(?:°|degrees?)?\s*(f|c)?\b"
    r"|\b(?:pulse|heart rate)\s*(?:is|was|of)?\s*(\d{2,3})"
    r"|\b(?:sugar|glucose)\s*(?:level)?\s*(?:is|was|of)?\s*(\d{2,3})\b"
    r"|\b(?:spo2|oxygen|saturation)\s*(?:is|was|of)?\s*(\d{2,3})\s*%?",
    re.IGNORECASE,
)
_FAMILY_RE = re.compile(r"\b(father|mother|brother|sister|parents?|family)\b[^.]{0,60}?"
                        r"\b(has|had|have|history of|suffer(?:s|ed)? from)\b[^.]{0,60}", re.IGNORECASE)


def empty_report(patient):
    return {
        "patient_information": {
            "name": patient.get("name") or NOT_SPECIFIED,
            "age": str(patient["age"]) if patient.get("age") else NOT_SPECIFIED,
            "gender": patient.get("gender") or NOT_SPECIFIED,
            "patient_id": patient["patient_id"],
            "consultation_date": datetime.now().strftime("%d %B %Y"),
        },
        "allergies": [], "chief_complaints": [],
        "medical_history": {"past_conditions": NOT_SPECIFIED, "current_medications": NOT_SPECIFIED,
                            "family_history": NOT_SPECIFIED},
        "clinical_findings": {"physical_exam": NOT_SPECIFIED, "vital_signs": NOT_SPECIFIED,
                              "test_results": NOT_SPECIFIED},
        "diagnosis": [], "medications": [], "supportive_care": [],
        "follow_up_instructions": [], "additional_notes": [],
    }


def validate_report(report):
    """Raise ``ValueError`` if a report misses mandatory sections or has wrong types."""
    if not isinstance(report, dict):
        raise ValueError("Report must be a JSON object")
    missing = [s for s in REPORT_SECTIONS if s not in report]
    if missing:
        raise ValueError(f"Report is missing sections: {', '.join(missing)}")
    for key in ("allergies", "chief_complaints", "diagnosis", "medications", "supportive_care",
                "follow_up_instructions", "additional_notes"):
        if not isinstance(report[key], list):
            raise ValueError(f"Section '{key}' must be a list")
    for d in report["diagnosis"]:
        if not isinstance(d, dict) or "condition" not in d:
            raise ValueError("Each diagnosis needs a 'condition'")
    return report


def _unique(items):
    seen, out = set(), []
    for item in items:
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


class TemplateReportGenerator:
    """Rule-based report assembly from coded entities (no AI model needed)."""

    name = "template-engine"

    def generate(self, english_text, analysis, patient):
        report = empty_report(patient)
        ents = [e for e in analysis["entities"] if not e.get("negated") and not e.get("hypothetical")]
        hypothetical = [e for e in analysis["entities"] if e.get("hypothetical")]
        negated = [e for e in analysis["entities"] if e.get("negated")]
        by_cat = lambda c: [e for e in ents if e["category"] == c]  # noqa: E731

        symptoms, conditions = by_cat("SYMPTOM"), by_cat("CONDITION")
        meds, tests, procedures = by_cat("MEDICATION"), by_cat("TEST"), by_cat("PROCEDURE")

        # Chief complaints: symptoms with their duration
        report["chief_complaints"] = _unique(
            [s["text"].capitalize() + (f" ({s['attribute']})" if s.get("attribute") else "")
             for s in symptoms]) or ["Not clearly stated in the consultation"]

        # Allergies
        allergies = [m.group(1).strip().capitalize() for m in _ALLERGY_RE.finditer(english_text)]
        no_allergy = re.search(r"\bno (known )?allerg", english_text, re.I)
        report["allergies"] = _unique(allergies) or (
            ["No known allergies"] if no_allergy else ["Not recorded - please confirm with patient"])

        # Diagnosis: conditions are primary/secondary, symptoms are provisional
        diagnosis = []
        for i, c in enumerate(conditions):
            diagnosis.append({"type": "Primary" if i == 0 else "Secondary",
                              "condition": c["description"], "icd10_code": c["code"]})
        if not conditions:
            for s in symptoms[:3]:
                diagnosis.append({"type": "Provisional (symptom)", "condition": s["description"],
                                  "icd10_code": s["code"]})
        report["diagnosis"] = self._dedupe_codes(diagnosis)

        # Medications with parsed dosage instructions
        for m in meds:
            d = m.get("dosage") or {}
            report["medications"].append({
                "name": m["description"] + (f" {d['strength']}" if d.get("strength") else ""),
                "rxnorm_code": m.get("code") or "N/A",
                "schedule": d.get("schedule") or "As directed",
                "route": d.get("route") or "Oral",
                "duration_days": d.get("duration_days") or "As directed",
                "meal_timing": d.get("meal_timing") or "As directed",
                "purpose": m.get("drug_class") or "",
            })

        # History & findings
        history_conditions = [c["description"] for c in conditions
                              if re.search(rf"\b(history of|known case of|have|has|suffering from)\b[^.]{{0,40}}"
                                           rf"{re.escape(c['text'])}", english_text, re.I)]
        if history_conditions:
            report["medical_history"]["past_conditions"] = "; ".join(_unique(history_conditions))
        if meds:
            report["medical_history"]["current_medications"] = ", ".join(
                _unique(m["description"] for m in meds))
        fam = _FAMILY_RE.search(english_text)
        if fam:
            report["medical_history"]["family_history"] = fam.group(0).strip().capitalize()

        vitals = self._vitals(english_text)
        if vitals:
            report["clinical_findings"]["vital_signs"] = "; ".join(vitals)
        if tests:
            report["clinical_findings"]["test_results"] = "Tests mentioned: " + ", ".join(
                _unique(t["text"].upper() if len(t["text"]) <= 4 else t["text"] for t in tests))
        anatomy = _unique(e["text"].lower() for e in by_cat("ANATOMY"))
        if anatomy:
            report["clinical_findings"]["physical_exam"] = \
                "Complaints related to: " + ", ".join(anatomy)

        # Supportive care & follow-up from the knowledge base
        codes = [e["code"] for e in symptoms + conditions if e.get("code")]
        care, flags = [], []
        for prefix, advice in lexicon.CARE_ADVICE.items():
            if any(c.startswith(prefix) for c in codes):
                care.extend(advice)
        for prefix, flag in lexicon.RED_FLAGS.items():
            if any(c.startswith(prefix) for c in codes):
                flags.append(flag)
        # keep the advice readable: at most 8 items, most relevant (first found) first
        report["supportive_care"] = _unique(care)[:8] or ["Adequate rest, hydration and a balanced diet"]
        report["follow_up_instructions"] = _unique(
            ["Review after 3-5 days, or earlier if symptoms worsen"]
            + [f"Return immediately if: {f}" for f in flags]
            + ([f"Bring reports of: {', '.join(_unique(t['text'] for t in tests))}"] if tests else []))

        notes = []
        if negated:
            notes.append("Denied by patient: " + ", ".join(_unique(e["text"] for e in negated)))
        if hypothetical:
            notes.append("Discussed as warning signs (not current complaints): " +
                         ", ".join(_unique(e["text"] for e in hypothetical)))
        if procedures:
            notes.append("Procedures mentioned: " + ", ".join(_unique(p["text"] for p in procedures)))
        notes.append("Auto-generated from the consultation audio - to be reviewed and signed by "
                     "the treating doctor before use.")
        report["additional_notes"] = notes
        return validate_report(report)

    @staticmethod
    def _dedupe_codes(diagnosis):
        seen, out = set(), []
        for d in diagnosis:
            if d["icd10_code"] not in seen:
                seen.add(d["icd10_code"])
                out.append(d)
        return out

    @staticmethod
    def _vitals(text):
        out = []
        for m in _VITAL_RE.finditer(text):
            bp, temp, unit, pulse, sugar, spo2 = m.groups()
            if bp:
                out.append(f"BP {bp.replace(' ', '')} mmHg")
            elif temp:
                out.append(f"Temperature {temp} °{(unit or 'F').upper()}")
            elif pulse:
                out.append(f"Pulse {pulse} /min")
            elif sugar:
                out.append(f"Blood sugar {sugar} mg/dL")
            elif spo2:
                out.append(f"SpO2 {spo2}%")
        return _unique(out)


# ---------------------------------------------------------------------------
# AI providers (Claude) - optional
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = (
    "You are a clinical documentation assistant for an Indian out-patient clinic. "
    "You convert a doctor-patient consultation (already translated to English) into a structured "
    "medical report. Use only facts stated in the consultation or in the coded entities; write "
    "'Not specified' when something was not mentioned. Never invent medicines or doses. Use the "
    "ICD-10-CM and RxNorm codes supplied in the entity list where they apply. Medication schedule "
    "uses the Indian M-A-N notation, e.g. 1-0-1."
)


def build_prompt(english_text, analysis, patient):
    """Assemble the user prompt: consultation + coded entities + target JSON schema."""
    coded = [{k: e.get(k) for k in ("category", "text", "code_system", "code", "description",
                                    "attribute", "negated")}
             for e in analysis["entities"] if e["category"] != "PHI"]
    skeleton = empty_report(patient)
    skeleton["diagnosis"] = [{"type": "Primary", "condition": "...", "icd10_code": "..."}]
    skeleton["medications"] = [{"name": "...", "rxnorm_code": "...", "schedule": "1-0-1",
                                "route": "Oral", "duration_days": "5", "meal_timing": "After Food",
                                "purpose": "..."}]
    return (
        f"<consultation>\n{english_text}\n</consultation>\n\n"
        f"<coded_entities>\n{json.dumps(coded, ensure_ascii=False, indent=1)}\n</coded_entities>\n\n"
        "Return only a JSON object with exactly this structure (no markdown fences):\n"
        f"{json.dumps(skeleton, ensure_ascii=False, indent=1)}"
    )


def parse_json_reply(text):
    """Extract the JSON object from a model reply (tolerates ``` fences)."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        text = text[4:] if text.startswith("json") else text
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("Model reply did not contain JSON")
    return json.loads(text[start:end + 1])


class ClaudeReportGenerator:
    """Claude through the Anthropic API (needs ``ANTHROPIC_API_KEY``)."""

    def __init__(self, model):
        import anthropic  # optional dependency: pip install anthropic
        self.client = anthropic.Anthropic()
        self.model = model

    @property
    def name(self):
        return f"claude:{self.model}"

    def generate(self, english_text, analysis, patient):
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # retry on a fallback model if the request is declined
            messages=[{"role": "user", "content": build_prompt(english_text, analysis, patient)}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("Model declined to generate the report")
        reply = "".join(b.text for b in response.content if b.type == "text")
        report = parse_json_reply(reply)
        report["patient_information"]["patient_id"] = patient["patient_id"]
        return validate_report(report)


class BedrockReportGenerator:
    """Claude through Amazon Bedrock (needs AWS credentials)."""

    def __init__(self, model, region):
        from anthropic import AnthropicBedrockMantle
        self.client = AnthropicBedrockMantle(aws_region=region)
        self.model = model

    @property
    def name(self):
        return f"bedrock:{self.model}"

    def generate(self, english_text, analysis, patient):
        response = self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": build_prompt(english_text, analysis, patient)}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("Model declined to generate the report")
        reply = "".join(b.text for b in response.content if b.type == "text")
        report = parse_json_reply(reply)
        report["patient_information"]["patient_id"] = patient["patient_id"]
        return validate_report(report)


def get_report_generator(config):
    provider = config["REPORT_PROVIDER"]
    if provider == "claude":
        return ClaudeReportGenerator(config["CLAUDE_MODEL"])
    if provider == "bedrock":
        return BedrockReportGenerator(config["BEDROCK_MODEL_ID"], config["AWS_REGION"])
    return TemplateReportGenerator()
