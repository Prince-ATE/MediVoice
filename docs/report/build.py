"""
Build the MCSP-232 project report (Word .docx).

    cd MediVoice
    python -m pytest --junitxml=docs/build/junit.xml   # test results used in Chapter 9
    python docs/diagrams.py                            # figures
    python -m docs.report.build                        # -> docs/build/MediVoice_Project_Report.docx

Open the .docx in Word, press Ctrl+A then F9 (or right-click > Update field) to
refresh the table of contents, list of figures and list of tables, then
File > Save As > PDF.
"""
from .ch_analysis import chapter_analysis, chapter_srs
from .ch_coding import chapter_coding
from .ch_design import chapter_design
from .ch_end import (appendix_code, appendix_glossary, appendix_manual, bibliography,
                     chapter_future)
from .ch_intro import chapter_introduction, chapter_objectives
from .ch_modules import chapter_modules
from .ch_planning import chapter_planning
from .ch_security import chapter_security
from .ch_testing import chapter_testing
from .docx_helpers import Report
from .facts import BUILD
from .front_matter import (abstract, acknowledgement, certificate, cover, evaluator_response,
                           placeholder)
from .schema_spec import verify


def build():
    verify()  # documented table structures must equal schema.sql
    r = Report()

    # ---- front matter (roman page numbers) -------------------------------
    cover(r)
    placeholder(r, "Approved Project Proforma and Synopsis", [
        "Insert here the ORIGINAL approved project proposal proforma (with the evaluator's signature) "
        "and the approved synopsis, as required by section VI(1)(i) of the MCSP-232 guidelines.",
        "Easiest way: when exporting to PDF, merge the approved proforma/synopsis PDF at this position."])
    placeholder(r, "Bio-data of the Project Guide", [
        "Insert the guide's bio-data with the guide's signature and date (section VI(1)(ii)).",
        "The signature must match the one on the project proposal proforma."])
    certificate(r)
    acknowledgement(r)
    abstract(r)
    evaluator_response(r)
    r.toc()
    r.toc("List of Figures", 'TOC \\h \\z \\c "Figure"')
    r.toc("List of Tables", 'TOC \\h \\z \\c "Table"')
    r.footer_page_numbers(r.doc.sections[0])
    r.set_numbering(r.doc.sections[0], "lowerRoman")

    # ---- main body (arabic page numbers restart at 1) ------------------------
    r.new_section(restart_numbering=True)
    chapter_introduction(r)
    chapter_objectives(r)
    chapter_analysis(r)
    chapter_srs(r)
    chapter_design(r)
    chapter_modules(r)
    chapter_planning(r)
    chapter_coding(r)
    chapter_testing(r)
    chapter_security(r)
    chapter_future(r)
    bibliography(r)
    appendix_code(r)
    appendix_manual(r)
    appendix_glossary(r)

    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / "MediVoice_Project_Report.docx"
    r.save(out)
    print(f"Report written to {out}")
    return out


if __name__ == "__main__":
    build()
