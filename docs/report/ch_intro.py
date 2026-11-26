"""Chapter 1 Introduction, Chapter 2 Objectives."""
from .facts import FACTS as F


def chapter_introduction(r):
    r.chapter_heading("Introduction")

    r.h2("1.1 Title of the Project")
    r.para(f"**{F['title']}**")
    r.para(
        "The title is unchanged from the approved synopsis. Throughout this report the short name "
        "**MediVoice** is used for the software system.")

    r.h2("1.2 Background")
    r.para(
        "Every out-patient consultation produces information that has to be written down: the "
        "complaints and their duration, relevant history, examination findings, the diagnosis, the "
        "medicines with dose and schedule, and the advice given to the patient. In most Indian clinics "
        "this documentation is still done by hand, either by the doctor during the consultation or by a "
        "staff member afterwards. Studies quoted in the synopsis estimate that doctors spend more than "
        "15 hours a week on such administrative work, time that is taken away from patients and that "
        "contributes to burnout [1].")
    r.para(
        "Language adds a second difficulty. Consultations in North and Central India are normally "
        "conducted in Hindi, often mixed with English medical words (\"BP high hai\", \"sugar check "
        "karwaya?\"), while hospital records, prescriptions, insurance claims and referral letters are "
        "expected in English. A person transcribing a consultation therefore has to listen, translate "
        "and summarise at the same time, and to know medical vocabulary in both languages [2][3].")
    r.para(
        "Recent advances in automatic speech recognition (ASR) and natural language processing (NLP) "
        "make it possible to automate most of this chain. Multilingual neural models such as OpenAI "
        "Whisper [5] recognise Hindi speech and can translate it directly into English, and clinical "
        "NLP techniques can identify diseases, symptoms and medicines in text and map them to the "
        "international coding systems ICD-10-CM [7] and RxNorm [8]. MediVoice combines these "
        "techniques into one web application aimed at a typical Indian clinic.")

    r.h2("1.3 Problem Statement")
    r.para("The problems the system addresses are:")
    r.bullets([
        ("Manual documentation burden", "writing consultation notes by hand is slow, repetitive and "
         "takes time away from patients."),
        ("Language gap", "consultations are spoken in Hindi but records must be in English, so manual "
         "transcription also needs translation."),
        ("Missing structure and coding", "free-text notes do not carry standard diagnosis (ICD-10) or "
         "medication (RxNorm) codes, which are needed for records, analytics and insurance."),
        ("Accuracy and completeness", "handwritten or hastily typed notes miss details such as the "
         "duration of a symptom, a denied symptom (\"no chest pain\") or meal timing of a medicine."),
        ("Privacy", "consultation audio and notes contain protected health information (PHI) and must "
         "be stored and accessed securely, with an audit trail."),
        ("Cost and connectivity", "small clinics cannot always pay for, or rely on, cloud AI services "
         "and a constant internet connection."),
    ])
    r.para(
        "**Problem definition:** design and develop a secure web application that accepts a recorded "
        "Hindi (or English) consultation and automatically produces a structured, coded English "
        "medical report that a doctor can review, sign off, print and download, running on an "
        "ordinary computer in the clinic.")

    r.h2("1.4 Motivation")
    r.para(
        "AI scribes are now used in hospitals abroad, but most products are English-only, "
        "subscription-based and send patient audio to a foreign cloud. A tool that understands Hindi, "
        "produces Indian-style prescriptions (the familiar 1-0-1 morning-afternoon-night schedule, "
        "before/after food), knows Indian brand names such as Dolo, Crocin or Pantocid, and can run "
        "entirely inside the clinic is far more practical for Indian primary care. The project also "
        "covers a broad range of MCA topics: web engineering, database design, speech processing, NLP, "
        "software security and software project management.")

    r.h2("1.5 Literature Review")
    r.h3("1.5.1 AI-powered medical transcription")
    r.para(
        "AI medical transcription combines speech recognition with NLP to convert clinical "
        "conversations into documentation. Ambient \"AI scribe\" systems capture the conversation in "
        "the background and produce a summary, reducing documentation time and physician burnout [1]. "
        "Models specialised for medical vocabulary outperform general dictation software on drug and "
        "disease names.")
    r.h3("1.5.2 Speech recognition for Indian languages")
    r.para(
        "Indian clinical speech is multilingual and code-mixed [2]. Whisper [5] is a Transformer "
        "encoder-decoder trained on 680 000 hours of weakly supervised multilingual audio, including "
        "Hindi. It supports two tasks with the same model: *transcribe* (speech to text in the spoken "
        "language) and *translate* (speech in any supported language to English text). The "
        "faster-whisper implementation [6] re-implements Whisper on the CTranslate2 inference engine "
        "with 8-bit quantisation, which makes it practical on an ordinary laptop CPU.")
    r.h3("1.5.3 Medical translation")
    r.para(
        "Language barriers in healthcare lead to misdiagnosis and patient dissatisfaction, and "
        "automatic translation integrated with records improves access [3]. MediVoice uses Whisper's "
        "speech-translation task, which translates from the audio itself and therefore avoids "
        "compounding errors from a separate text translator.")
    r.h3("1.5.4 Clinical NLP and coding")
    r.para(
        "Clinical entity extraction identifies problems, medications, tests and procedures in text. "
        "Dictionary (lexicon) based extraction with longest-match rules remains widely used because it "
        "is transparent and needs no training data. A key difficulty is negation: \"no fever\" must not "
        "be recorded as fever. The NegEx algorithm [9] handles this by looking for negation cue words "
        "within a small window before a finding and ending the scope at conjunctions such as \"but\"; its "
        "successor ConText [27] also recognises hypothetical findings (\"if fever comes...\"). "
        "ICD-10-CM [7] is the standard classification for diagnoses and RxNorm [8], maintained by the "
        "U.S. National Library of Medicine, provides normalised identifiers (RxCUI) for drug "
        "ingredients. Cloud services such as Amazon Comprehend Medical [10] provide the same functions "
        "as a paid API.")
    r.h3("1.5.5 Large language models for report writing")
    r.para(
        "Large language models such as Claude [11] can turn a transcript and a list of coded entities "
        "into a well-formed narrative report. Their output must, however, be validated and must not "
        "invent medicines or doses; a deterministic template fallback is therefore good practice, as "
        "already proposed in the synopsis.")
    r.h3("1.5.6 Security of health data")
    r.para(
        "Health records require confidentiality, integrity and accountability. Relevant practices are "
        "the OWASP Top 10 web risks [13], memory-hard password hashing such as scrypt [14], "
        "authenticated symmetric encryption (Fernet) for data at rest [15], and immutable audit logs. "
        "India's Digital Personal Data Protection Act, 2023 [16] and the HIPAA Security Rule [17] "
        "describe the expected safeguards.")

    r.h2("1.6 Project Category")
    r.para(
        "**Application development - Artificial Intelligence / Machine Learning with RDBMS.** The "
        "project is a web-based information system (Python, Flask, SQLite) that integrates "
        "machine-learning models for speech recognition and translation with a rule-based clinical NLP "
        "engine. It uses the object-oriented approach (UML diagrams are provided) together with "
        "structured analysis (DFDs, ERD) for the data-centric parts.")

    r.h2("1.7 Change from the Synopsis: Cloud to Local Deployment")
    r.para(
        "The synopsis proposed a serverless AWS architecture: Cognito for login, S3 for files, "
        "DynamoDB for metadata, API Gateway and Lambda for the back end, EventBridge for events, and "
        "Transcribe, Translate, Comprehend Medical and Bedrock (Claude) for the AI stages. A prototype "
        "was built on that design (it is preserved in the project history). During development the "
        "AWS account and keys used by the prototype were closed, so the cloud services could no longer "
        "be used, and IGNOU also requires the student to demonstrate the executable at the viva.")
    r.para(
        "The design was therefore refactored so that the **same functional requirements are met "
        "locally**, while the cloud services remain available as optional providers:")
    r.table(["Function (synopsis)", "AWS service in synopsis", "Implementation in this project"], [
        ["Authentication & roles", "Amazon Cognito", "Flask session login, scrypt hashes, RBAC (M1)"],
        ["File storage", "Amazon S3 (SSE)", "Local encrypted storage, Fernet/AES (storage.py)"],
        ["Metadata database", "DynamoDB / RDBMS", "SQLite RDBMS, 8 normalised tables (schema.sql)"],
        ["API & processing trigger", "API Gateway, Lambda, EventBridge", "Flask routes + background pipeline thread"],
        ["Speech-to-text (Hindi)", "Amazon Transcribe", "Whisper (local) - or Amazon Transcribe"],
        ["Translation", "Amazon Translate", "Whisper speech translation - or Amazon Translate"],
        ["Medical entities, ICD-10, RxNorm, PHI", "Comprehend Medical", "Local lexicon NLP - or Comprehend Medical"],
        ["Report generation", "Bedrock (Claude)", "Template engine - or Claude API / Bedrock"],
        ["Monitoring & audit", "CloudWatch, X-Ray", "Application log + append-only AUDIT_LOGS table"],
    ], caption="Mapping of synopsis cloud services to the implemented system", widths=[4.5, 4.5, 6.8])
    r.para(
        "This is a deployment change, not a change of title, scope or objectives. It also brings "
        "advantages: no recurring cloud cost, patient audio never leaves the clinic, and the system "
        "works without internet access once the speech model has been downloaded.")

    r.h2("1.8 Organisation of the Report")
    r.para(
        "Chapter 2 states the objectives. Chapter 3 analyses the existing and proposed systems. "
        "Chapter 4 is the Software Requirement Specification including the feasibility study. "
        "Chapter 5 presents the software design: DFDs, data dictionary, ER diagram, database design "
        "and UML models. Chapter 6 describes the modules. Chapter 7 covers cost estimation and project "
        "scheduling. Chapter 8 discusses the coding and shows the output screens and reports. Chapter 9 "
        "covers testing, Chapter 10 the security mechanisms and Chapter 11 the future scope. The "
        "bibliography and appendices (complete source code, user manual, glossary) follow.")


def chapter_objectives(r):
    r.chapter_heading("Objectives of the Project")
    r.para(
        "The main objective is to reduce the time doctors spend on documentation by automatically "
        "producing an accurate, structured and coded English report from a Hindi consultation, while "
        "keeping patient data secure. The specific objectives, as stated in the synopsis, and their "
        "realisation are:")
    r.table(["#", "Objective (synopsis)", "How it is achieved", "Status"], [
        ["O1", "Automated transcription of Hindi consultations in multiple audio formats",
         "Whisper ASR; MP3, WAV, M4A, AAC, OGG, WEBM, FLAC; in-browser recording", "Achieved"],
        ["O2", "Translation of Hindi text to grammatically correct English",
         "Whisper speech-translation task (optional Amazon Translate)", "Achieved"],
        ["O3", "Medical NLP: entities, ICD-10 codes, RxNorm codes",
         "Lexicon NLP with longest match, NegEx negation, dosage parsing, PHI detection", "Achieved"],
        ["O4", "AI-driven structured report generation with fallback",
         "Template engine (default), Claude / Bedrock optional, automatic template fallback", "Achieved"],
        ["O5", "Secure storage and retrieval organised by patient and report",
         "Encrypted file store per patient; SQLite tables D1-D8 keyed by patient and report", "Achieved"],
        ["O6", "Interactive dashboard: upload, stage monitoring, viewing, downloads, history",
         "Dashboard, live four-stage tracker, PDF/JSON/HTML/print, search and filters", "Achieved"],
        ["O7", "Security & compliance: authentication, authorisation, encryption, PHI, audit",
         "RBAC, lock-out, CSRF, CSP, Fernet encryption, PHI masking, append-only audit trail", "Achieved"],
        ["O8", "Comprehensive documentation as per IGNOU guidelines",
         "This report, README, user manual, commented code, automated tests", "Achieved"],
    ], caption="Objectives and their realisation", widths=[1.0, 5.2, 7.6, 1.8])

    r.h2("2.1 Scope of the System")
    r.bullets([
        "Single clinic or hospital department, deployed on one computer (server) and used from "
        "browsers on the same machine or local network.",
        "Hindi and English consultations; other Whisper-supported languages work by changing one "
        "setting but were not evaluated.",
        "Audio up to 50 MB and 60 minutes per consultation (configurable).",
        "Two user roles: doctor (own consultations) and administrator (all data, users, audit).",
        "Reports are decision-support drafts that must be reviewed by the doctor; the system does not "
        "diagnose on its own.",
    ])
    r.h2("2.2 Limitations")
    r.bullets([
        "Speech-recognition accuracy depends on recording quality; noisy phone recordings with "
        "several speakers produce weaker transcripts (measured results are given in Chapter 9).",
        "The local medical knowledge base covers common out-patient conditions and medicines "
        "(142 symptom and condition terms mapped to 103 distinct ICD-10-CM codes, and 83 drug and brand "
        "names mapped to 60 RxNorm ingredients); rarer terms are not coded unless the AWS "
        "provider is enabled or the lexicon is extended.",
        "Speaker diarisation (separating doctor and patient voices) is not implemented.",
        "Integration with hospital EHR systems is outside the scope, as stated in the synopsis.",
    ])
