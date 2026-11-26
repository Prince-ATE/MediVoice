"""Cover page, certificate, placeholders, acknowledgement, abstract, contents."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from .facts import FACTS as F


def _centered(r, text, size=12, bold=False, space=6, italic=False):
    p = r.doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    return p


def cover(r):
    _centered(r, "MCA Project (MCSP-232)", 16, True, 18)
    _centered(r, "on", 12, space=18)
    _centered(r, F["title"].upper(), 20, True, 30)
    _centered(r, "by", 12, space=10)
    _centered(r, F["student"], 15, True, 2)
    _centered(r, f"Enrolment No: {F['enrolment']}", 13, space=30)
    _centered(r, "Under the Guidance", 12, space=0)
    _centered(r, "of", 12, space=6)
    _centered(r, F["guide"], 15, True, 2)
    _centered(r, F["guide_designation"], 11, space=40)
    _centered(r, "Submitted to the School of Computer and Information Sciences, IGNOU", 12, space=0)
    _centered(r, "in partial fulfilment of the requirements for the award of the degree", 12, space=0)
    _centered(r, "Master of Computer Applications (MCAOL)", 13, True, 14)
    _centered(r, F["year"], 13, True, 40)
    _centered(r, "Indira Gandhi National Open University", 14, True, 0)
    _centered(r, "Maidan Garhi", 12, space=0)
    _centered(r, "New Delhi – 110068", 12, space=0)


def placeholder(r, title, lines):
    r.unnumbered_heading(title, new_page=True)
    p = r.para("PLACEHOLDER PAGE - replace this page before creating the final PDF.", italic=True)
    p.runs[0].bold = True
    r.bullets(lines)


def certificate(r):
    r.unnumbered_heading("Certificate of Originality", new_page=True)
    r.para(
        f"This is to certify that the project report entitled **{F['title']}** submitted to the "
        "School of Computer and Information Sciences, Indira Gandhi National Open University in "
        "partial fulfilment of the requirement for the award of the degree of **MASTER OF COMPUTER "
        f"APPLICATIONS (ONLINE)**, is an authentic and original work carried out by **{F['student']}** "
        f"with enrolment no. **{F['enrolment']}** under my guidance.")
    r.para(
        "The matter embodied in this project is genuine work done by the student and has not been "
        "submitted whether to this University or to any other University / Institute for the fulfilment "
        "of the requirements of any course of study.")
    r.doc.add_paragraph()
    r.table(["", ""], [
        ["\n\n……………………………\nSignature of the Student", "\n\n……………………………\nSignature of the Guide"],
        ["Date: ……………………", "Date: ……………………"],
        [f"Name and Address of the Student\n{F['student']}\n……………………………………\n……………………………………\n"
         f"Enrolment No: {F['enrolment']}",
         f"Name, Designation and Address of the Guide\n{F['guide']}\n{F['guide_designation']}\n"
         f"{F['guide_address']}"],
    ], widths=[7.8, 7.8], size=11, header_fill="FFFFFF")


def acknowledgement(r):
    r.unnumbered_heading("Acknowledgement", new_page=True)
    r.para(
        f"I express my sincere gratitude to my project guide, **{F['guide']}** ({F['guide_designation']}), "
        "for the continuous guidance, technical insight into speech and cloud AI pipelines, and for "
        "reviewing every stage of this work from the synopsis to the final report.")
    r.para(
        "I thank the School of Computer and Information Sciences, IGNOU, and the project evaluator whose "
        "comments on the synopsis - especially on synchronising the ER diagram, data flow diagrams, "
        "database tables and modules - shaped the analysis and design presented in this report.")
    r.para(
        f"I am grateful to the staff of the {F['study_centre']} for their support, and to the doctors who "
        "allowed sample consultations to be recorded and gave feedback on the generated reports.")
    r.para("Finally, I thank my family for their patience and encouragement throughout the programme.")
    r.doc.add_paragraph()
    r.para(f"{F['student']}\nEnrolment No: {F['enrolment']}", align=WD_ALIGN_PARAGRAPH.RIGHT)


def abstract(r):
    r.unnumbered_heading("Abstract", new_page=True)
    r.para(
        "Doctors in India spend a large share of every working day writing notes, and most "
        "consultations are spoken in Hindi or a Hindi-English mix while records are kept in English. "
        "**MediVoice** is a web application that converts a recorded Hindi doctor-patient consultation "
        "into a structured English medical report, with ICD-10-CM diagnosis codes and RxNorm "
        "medication codes, within a few minutes and without manual typing.")
    r.para(
        "The doctor uploads, records (in the browser) or types a consultation. A four-stage pipeline "
        "then (1) transcribes the Hindi speech with the OpenAI Whisper speech-recognition model, (2) "
        "translates it to English with Whisper's speech-translation task, (3) extracts symptoms, "
        "conditions, medicines, tests, procedures and protected health information with a rule-based "
        "medical NLP engine built on a curated ICD-10-CM / RxNorm knowledge base, including negation "
        "detection and dosage parsing, and (4) assembles a validated report containing patient "
        "details, allergies, chief complaints, history, findings, diagnosis, treatment plan, care "
        "advice and follow-up instructions. Reports can be viewed, signed off, printed and downloaded "
        "as PDF, JSON or HTML.")
    r.para(
        "The approved synopsis proposed an AWS serverless design (Transcribe, Translate, Comprehend "
        "Medical, Bedrock, Cognito, S3, DynamoDB). Because the cloud account used for the prototype "
        "was closed, the system was re-engineered around a **provider (strategy) pattern**: every AI "
        "stage runs locally and offline by default, and the original AWS services, or Claude through "
        "the Anthropic API, can be enabled through configuration without code changes. Cognito, S3 "
        "and DynamoDB are replaced by role-based authentication, encrypted file storage and a "
        "normalised SQLite database (eight tables in 3NF, with constraints, triggers and views).")
    r.para(
        "Security measures include scrypt password hashing, account lock-out, CSRF tokens, a strict "
        "Content-Security-Policy, AES-based encryption of audio at rest, PHI masking, per-user data "
        "isolation, and an append-only audit trail enforced by database triggers. The system was "
        f"developed in Python 3 / Flask and verified with {F['tests_total']} automated unit, integration, "
        "system and security tests, together with performance measurements on real recorded "
        "consultations.")
    r.para("**Keywords:** medical transcription, speech recognition, Whisper, machine translation, "
           "clinical NLP, ICD-10-CM, RxNorm, Flask, SQLite, healthcare data security.")


def evaluator_response(r):
    r.unnumbered_heading("Incorporation of the Evaluator's Suggestions", new_page=True)
    r.para(
        "The synopsis evaluation contained the following suggestions. As required by section V(iii) of "
        "the MCSP-232 guidelines, each one has been incorporated in this report as shown below.")
    r.table(["#", "Evaluator's suggestion", "How it has been addressed", "Where"], [
        ["1", "None of the diagrams drawn properly, even the basic diagrams like ERD and DFD are not OK",
         "All diagrams were redrawn using standard notation: DFDs in Yourdon/DeMarco notation with "
         "numbered processes, open-ended numbered data stores and labelled flows, balanced between "
         "levels; ERD in Chen notation with cardinality and key attributes; UML use-case, class, "
         "activity, sequence and state diagrams.", "Chapter 5"],
        ["2", "Map entities of ERD with data stores of DFD and database table structures",
         "A single naming scheme is used everywhere: each ERD entity corresponds to exactly one DFD data "
         "store (D1-D8) and one physical table. A mapping table lists the three side by side.",
         "Section 5.6"],
        ["3", "Map attributes of entities of ERD with the structure of database tables",
         "Every ERD attribute appears as a column in the table structures, with type, key and "
         "constraint; the data dictionary lists the same attributes.", "Sections 5.4, 5.7"],
        ["4", "Synchronize ERD, DFD and database table structures",
         "The physical schema (schema.sql) is the single source of truth; DFD data stores, ERD entities, "
         "the data dictionary and the code all use its names.", "Sections 5.3-5.8"],
        ["5", "Map modules with the processes of DFD",
         "The system has eight modules M1-M8; module Mi implements DFD process Pi. A module-process "
         "mapping table and the module structure chart show this, and each source file names its process.",
         "Section 5.9, Chapter 6"],
        ["6", "Follow MCSP-232 project guidelines",
         "The report follows the guideline structure: SRS (IEEE 830 style), Gantt and PERT charts, "
         "function-point and COCOMO estimation, normalisation to 3NF, test cases with results, "
         "security measures, screen layouts, sample input/output, bibliography and appendices.",
         "Whole report"],
    ], caption="Evaluator suggestions and their incorporation", widths=[0.8, 4.5, 8.0, 2.5], size=9.5)
