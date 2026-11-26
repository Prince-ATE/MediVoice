"""Chapter 7 Cost estimation and project scheduling (FP, COCOMO, Gantt, PERT)."""
import sys

from .facts import FACTS as F, FIGURES, ROOT

# ----------------------------------------------------------------- function points
WEIGHTS = {"EI": (3, 4, 6), "EO": (4, 5, 7), "EQ": (3, 4, 6), "ILF": (7, 10, 15), "EIF": (5, 7, 10)}
FP_ITEMS = [  # (type, name, complexity 0=simple 1=average 2=complex, reason)
    ("EI", "Login", 1, "1 FTR (users), 4 DETs incl. lock-out"),
    ("EI", "Logout", 0, "no data"),
    ("EI", "Change password", 1, "1 FTR, 3 DETs"),
    ("EI", "Create audio consultation (upload / record)", 2, "3 FTRs (patients, audio_files, audit), 6 DETs + file"),
    ("EI", "Create typed-text consultation", 1, "3 FTRs, 5 DETs"),
    ("EI", "Retry failed consultation", 0, "1-2 FTRs"),
    ("EI", "Mark report reviewed", 0, "1 FTR"),
    ("EI", "Delete consultation", 0, "1 FTR (cascade)"),
    ("EI", "Create user", 1, "1 FTR, 4 DETs"),
    ("EI", "Activate / deactivate user", 0, "1 FTR"),
    ("EI", "Reset password", 1, "1 FTR, 2 DETs + unlock"),
    ("EO", "Medical report page (report, transcript, entities)", 2, "6 FTRs, many derived DETs"),
    ("EO", "PDF report", 2, "6 FTRs, layout calculation"),
    ("EO", "JSON export", 1, "4 FTRs"),
    ("EO", "HTML export / print view", 1, "4 FTRs"),
    ("EO", "Dashboard statistics", 1, "aggregates over view"),
    ("EO", "Audit trail report", 1, "2 FTRs"),
    ("EO", "Processing status (tracker)", 1, "audio_files + job state"),
    ("EQ", "Report history search with filters", 2, "view over 6 tables, 4 criteria"),
    ("EQ", "REST API - list reports", 2, "same as search"),
    ("EQ", "REST API - single report", 1, "4 FTRs"),
    ("EQ", "Consultation detail look-up", 1, "4 FTRs"),
    ("EQ", "User list", 0, "1 FTR"),
    ("EQ", "System settings", 0, "configuration"),
    ("ILF", "USERS", 1, "10 DETs, 1 RET"),
    ("ILF", "PATIENTS", 0, "6 DETs"),
    ("ILF", "AUDIO_FILES (+ encrypted files)", 1, "13 DETs, 2 RETs"),
    ("ILF", "TRANSCRIPTS", 0, "6 DETs"),
    ("ILF", "TRANSLATIONS", 0, "7 DETs"),
    ("ILF", "ANALYSES + MEDICAL_ENTITIES", 2, "15 DETs, 2 RETs"),
    ("ILF", "REPORTS", 1, "8 DETs + JSON document"),
    ("ILF", "AUDIT_LOGS", 0, "8 DETs"),
    ("EIF", "Whisper speech model", 1, "referenced, not maintained"),
    ("EIF", "ICD-10-CM / RxNorm knowledge base", 2, "3 RETs, many DETs"),
]
GSC = [("Data communications", 3), ("Distributed data processing", 1), ("Performance", 4),
       ("Heavily used configuration", 2), ("Transaction rate", 2), ("Online data entry", 5),
       ("End-user efficiency", 4), ("Online update", 4), ("Complex processing", 5), ("Reusability", 3),
       ("Installation ease", 4), ("Operational ease", 4), ("Multiple sites", 1), ("Facilitate change", 4)]
FP_PER_PERSON_MONTH = 50   # assumed productivity for Python + framework, small team
COST_PER_PERSON_MONTH = 45000  # INR, junior developer
COCOMO = {"organic": (2.4, 1.05, 2.5, 0.38), "semi-detached": (3.0, 1.12, 2.5, 0.35),
          "embedded": (3.6, 1.20, 2.5, 0.32)}
COST_DRIVERS = [  # intermediate COCOMO (Boehm 1981) ratings used
    ("RELY Required reliability", "High", 1.15), ("DATA Database size", "Nominal", 1.00),
    ("CPLX Product complexity", "High", 1.15), ("TIME Execution time constraint", "Nominal", 1.00),
    ("STOR Main storage constraint", "Nominal", 1.00), ("VIRT Platform volatility", "Low", 0.87),
    ("TURN Turnaround time", "Low", 0.87), ("ACAP Analyst capability", "Nominal", 1.00),
    ("AEXP Application experience", "Low", 1.13), ("PCAP Programmer capability", "High", 0.86),
    ("VEXP Platform experience", "Nominal", 1.00), ("LEXP Language experience", "High", 0.95),
    ("MODP Modern practices", "Very high", 0.82), ("TOOL Software tools", "Very high", 0.83),
    ("SCED Schedule constraint", "Nominal", 1.00),
]


def function_points():
    totals = {t: [0, 0, 0] for t in WEIGHTS}
    for t, _, c, _ in FP_ITEMS:
        totals[t][c] += 1
    ufp = sum(n * WEIGHTS[t][c] for t, counts in totals.items() for c, n in enumerate(counts))
    tdi = sum(v for _, v in GSC)
    vaf = 0.65 + 0.01 * tdi
    return totals, ufp, tdi, vaf, ufp * vaf


def delivered_kloc():
    # delivered source = everything except tests (code lines, comments excluded)
    return sum(code for group, _, _, code in F["loc_rows"] if "tests" not in group) / 1000


def schedule():
    sys.path.insert(0, str(ROOT / "docs"))
    try:
        from diagrams import schedule as sched  # computed by docs/diagrams.py
        return sched()
    except Exception:  # noqa: BLE001
        return []


def chapter_planning(r):
    r.chapter_heading("Cost Estimation and Project Scheduling")

    # ------------------------------------------------------- function points
    r.h2("7.1 Size Estimation - Function Point Analysis")
    r.para(
        "Function point (FP) analysis [21] measures the size of the system from the user's point of "
        "view. The functions of MediVoice were counted from the SRS and classified as External Inputs "
        "(EI), External Outputs (EO), External Inquiries (EQ), Internal Logical Files (ILF) and "
        "External Interface Files (EIF). Complexity was rated from the number of file types "
        "referenced (FTR) and data element types (DET).")
    r.table(["Type", "Function", "Complexity", "Basis"],
            [[t, n, ("Simple", "Average", "Complex")[c], why] for t, n, c, why in FP_ITEMS],
            caption="Identified function types", widths=[1.3, 6.8, 2.2, 5.5], size=8.5)
    totals, ufp, tdi, vaf, fp = function_points()
    rows = []
    for t, counts in totals.items():
        w = WEIGHTS[t]
        sub = sum(n * w[i] for i, n in enumerate(counts))
        rows.append([t, f"{counts[0]} x {w[0]}", f"{counts[1]} x {w[1]}", f"{counts[2]} x {w[2]}", sub])
    rows.append(["**Unadjusted FP (UFP)**", "", "", "", f"**{ufp}**"])
    r.table(["Type", "Simple", "Average", "Complex", "Total"], rows,
            caption="Unadjusted function point count", widths=[4.0, 2.8, 2.8, 2.8, 3.4])
    r.table(["General system characteristic", "Degree of influence (0-5)"],
            [[n, v] for n, v in GSC] + [["**Total degree of influence (TDI)**", f"**{tdi}**"]],
            caption="General system characteristics", widths=[10.5, 5.3], size=9)
    effort_fp = fp / FP_PER_PERSON_MONTH
    r.para(
        f"Value adjustment factor VAF = 0.65 + 0.01 x TDI = 0.65 + 0.01 x {tdi} = **{vaf:.2f}**.  "
        f"Adjusted function points FP = UFP x VAF = {ufp} x {vaf:.2f} = **{fp:.1f} FP**.")
    r.para(
        f"With an assumed productivity of {FP_PER_PERSON_MONTH} FP per person-month for a Python web "
        f"application built on a framework and existing libraries, the effort is {fp:.1f} / "
        f"{FP_PER_PERSON_MONTH} = **{effort_fp:.1f} person-months**.")

    # -------------------------------------------------------------- COCOMO
    r.h2("7.2 Effort Estimation - COCOMO Model")
    kloc = delivered_kloc()
    a, b, c, d = COCOMO["organic"]
    e_basic = a * kloc ** b
    t_basic = c * e_basic ** d
    r.para(
        "The Constructive Cost Model (COCOMO) [20] estimates effort from size in thousands of "
        "delivered source lines (KLOC). MediVoice is a small project developed by one person with "
        "familiar tools and flexible requirements, so it is an **organic** project. The size was "
        "measured from the source tree (non-blank, non-comment lines, excluding tests and third-party "
        "libraries):")
    r.table(["Component", "Files", "Total lines", "Code lines"],
            [[g, n, t, cd] for g, n, t, cd in F["loc_rows"]] +
            [["**Total**", "", F["loc_total"], F["loc_code"]]],
            caption="Size of the delivered system", widths=[6.0, 2.0, 3.5, 4.3])
    r.para(f"Delivered size (excluding tests) = **{kloc:.2f} KLOC**.")
    r.h3("7.2.1 Basic COCOMO")
    r.code(f"Effort E   = a x (KLOC)^b = {a} x ({kloc:.2f})^{b} = {e_basic:.2f} person-months\n"
           f"Duration D = c x (E)^d    = {c} x ({e_basic:.2f})^{d} = {t_basic:.2f} months\n"
           f"Staff      = E / D        = {e_basic / t_basic:.2f} persons")
    r.h3("7.2.2 Intermediate COCOMO")
    eaf = 1.0
    for _, _, m in COST_DRIVERS:
        eaf *= m
    e_int = 3.2 * kloc ** 1.05 * eaf
    t_int = 2.5 * e_int ** 0.38
    r.table(["Cost driver", "Rating", "Multiplier"], [list(x) for x in COST_DRIVERS] +
            [["**Effort adjustment factor (EAF) = product**", "", f"**{eaf:.3f}**"]],
            caption="Intermediate COCOMO cost drivers", widths=[8.0, 3.5, 4.3], size=9)
    r.code(f"Effort E   = 3.2 x (KLOC)^1.05 x EAF = 3.2 x ({kloc:.2f})^1.05 x {eaf:.3f} = {e_int:.2f} person-months\n"
           f"Duration D = 2.5 x (E)^0.38          = 2.5 x ({e_int:.2f})^0.38 = {t_int:.2f} months")
    r.para(
        f"The intermediate model gives **{e_int:.1f} person-months over {t_int:.1f} months**, close to "
        f"the function-point estimate of {effort_fp:.1f} person-months. The basic model's higher figure "
        "is expected: it does not account for the strong tool support (frameworks, pre-trained speech "
        "models) and modern practices used. The planned schedule of Section 7.4 (about 3.1 calendar "
        "months for one developer, plus documentation) is consistent with these estimates.")

    r.h2("7.3 Cost Estimation")
    labour = e_int * COST_PER_PERSON_MONTH
    r.table(["Cost item", "Basis", "Amount (INR)"], [
        ["Development effort", f"{e_int:.1f} PM x Rs {COST_PER_PERSON_MONTH:,} per person-month", f"{labour:,.0f}"],
        ["Hardware", "Existing laptop (no purchase)", "0"],
        ["Software & licences", "Python, Flask, SQLite, Whisper, Bootstrap - open source", "0"],
        ["Cloud services (default configuration)", "Not used - local providers", "0"],
        ["Internet & electricity", "Model download, ~4 months development", "3,000"],
        ["Documentation & printing", "Report preparation", "1,500"],
        ["**Total estimated cost**", "", f"**{labour + 4500:,.0f}**"],
    ], caption="Project cost estimate", widths=[5.5, 7.0, 3.3])
    r.para(
        "**Running cost comparison.** With the synopsis's cloud design every consultation would incur "
        "per-minute transcription charges, per-character translation and medical-NLP charges and "
        "per-token language-model charges, plus storage and request fees. The default local "
        "configuration has no per-consultation cost; the only running costs are electricity and "
        "maintenance.")

    # ------------------------------------------------------------ schedule
    tasks = schedule()
    r.h2("7.4 Project Scheduling")
    r.para(
        "The work was broken down into eleven activities. Durations are in working days; the "
        "dependencies define which activities can run in parallel. Earliest start (ES), earliest "
        "finish (EF), latest start (LS), latest finish (LF) and slack were computed by the forward "
        "and backward passes of the critical path method.")
    if tasks:
        r.table(["ID", "Activity", "Days", "Depends on", "ES", "EF", "LS", "LF", "Slack", "Dates"],
                [[t["id"], t["name"], t["duration"], ", ".join(t["deps"]) or "-", t["es"], t["ef"], t["ls"],
                  t["lf"], t["slack"],
                  f"{t['start_date']:%d %b} - {t['end_date']:%d %b %Y}"] for t in tasks],
                caption="Activities, dependencies and CPM analysis",
                widths=[0.9, 4.6, 1.0, 1.6, 0.9, 0.9, 0.9, 0.9, 1.1, 3.0], size=8)
        crit = [t["id"] for t in tasks if t["critical"]]
        total = max(t["ef"] for t in tasks)
        r.para(f"**Critical path:** {' - '.join(crit)}; total project duration **{total} days** "
               f"({tasks[0]['start_date']:%d %B %Y} to {max(t['end_date'] for t in tasks):%d %B %Y}). "
               "Activities with zero slack are critical: any delay in them delays the project. "
               + ", ".join(f"{t['id']} ({t['slack']} days)" for t in tasks if not t["critical"])
               + " have slack and can absorb delays of up to that length.")
    r.h3("7.4.1 Gantt chart")
    r.figure(FIGURES / "fig_gantt.png", "Gantt chart (critical activities in orange)")
    r.h3("7.4.2 PERT chart")
    r.figure(FIGURES / "fig_pert.png", "PERT chart (activity-on-node) with the critical path highlighted")
    r.para(
        "Each node shows the activity, its duration (D) and the ES/EF/LS/LF values. Unlike the "
        "strictly sequential plan in the synopsis, the refined network lets the user-interface work "
        "(D) and the authentication/administration module (E) run in parallel with the AI pipeline "
        "(F), and security hardening (I) in parallel with performance optimisation (J).")

    r.h2("7.5 Risk Analysis")
    r.table(["Risk", "Probability", "Impact", "Mitigation"], [
        ["Cloud account / API keys become unavailable", "Occurred", "High",
         "Provider pattern: local Whisper, lexicon NLP and template reports by default"],
        ["Low ASR accuracy on noisy phone audio", "High", "High",
         "Larger Whisper model option, VAD, no-repeat setting, doctor review, typed-text mode"],
        ["Speech model too slow on CPU", "Medium", "Medium", "8-bit quantisation, model size setting, background workers"],
        ["Library incompatibility (e.g. PyAV version)", "Medium", "Medium", "Pinned versions in requirements.txt"],
        ["Data breach of PHI", "Low", "Very high", "Encryption, RBAC, CSP/CSRF, audit trail, local-only default"],
        ["Wrong code or medicine in report", "Medium", "High", "Coded only from curated lexicon, no invented items, review sign-off"],
        ["Schedule slip", "Medium", "Medium", "Critical-path monitoring, parallel activities, increments"],
    ], caption="Risk register", widths=[4.8, 2.0, 1.8, 7.2], size=9)
