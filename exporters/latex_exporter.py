"""
latex_exporter.py

Generates a .tex source file the user can compile themselves (locally
with a LaTeX distribution, or by uploading to Overleaf). Uses the
standard, publicly documented LaTeX document classes for each journal
style (IEEEtran, llncs, elsarticle, acmart) - these class names and
their basic usage are public LaTeX conventions, not proprietary content.

The user is still responsible for obtaining the actual .cls file for
their target venue if it is not already on their TeX distribution
(IEEEtran, llncs, elsarticle, and acmart are all free on CTAN, and
Overleaf has them preinstalled).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from jinja2 import Template

import config
from modules.paper_generator import PaperDraft
from modules.reference_generator import ReferenceList
from modules.diagram_generator import DiagramResult
from modules.viva_generator import VivaPackage

JOURNAL_DOCUMENTCLASS = {
    "IEEE": r"\documentclass[conference]{IEEEtran}",
    "Springer": r"\documentclass{llncs}",
    "Elsevier": r"\documentclass[review]{elsarticle}",
    "ACM": r"\documentclass[sigconf]{acmart}",
}

JOURNAL_EXTRA_PREAMBLE = {
    "IEEE": r"\usepackage{cite}" + "\n" + r"\usepackage{graphicx}",
    "Springer": r"\usepackage{graphicx}",
    "Elsevier": r"\usepackage{graphicx}" + "\n" + r"\usepackage{lineno}",
    "ACM": r"\usepackage{graphicx}" + "\n" + r"\settopmatter{printacmref=false}",
}

LATEX_TEMPLATE = r"""
{{ documentclass }}
{{ extra_preamble }}

\title{ {{ title }} }

{% if journal == "IEEE" -%}
\author{
{% for author in authors -%}
\IEEEauthorblockN{ {{ author.name }} }
\IEEEauthorblockA{ {{ author.affiliation_line }}{% if author.email %} \\ {{ author.email }}{% endif %} }
{% if not loop.last %}\and{% endif %}
{% endfor -%}
}
{% elif journal == "ACM" -%}
{% for author in authors -%}
\author{ {{ author.name }} }
\affiliation{
{% if author.department %}  \department{ {{ author.department }} }
{% endif -%}
{% if author.institution %}  \institution{ {{ author.institution }} }
{% endif -%}
}
{% if author.email %}\email{ {{ author.email }} }
{% endif -%}
{% endfor -%}
{% else -%}
\author{ {{ authors_plain }} }
{% if journal == "Springer" %}\institute{ {{ first_affiliation }}{% if first_email %} \\ \email{ {{ first_email }} }{% endif %} }{% endif %}
{% endif %}

\begin{document}

\maketitle

{% if abstract %}
\begin{abstract}
{{ abstract }}
\end{abstract}
{% endif %}

{% if keywords %}
\textbf{Keywords:} {{ keywords }}
{% endif %}

{% for section in body_sections %}
\section{ {{ section.name }} }
{{ section.text }}

{% if section.name == "System Architecture" %}
{% for figure in figures %}
\begin{figure}[h]
\centering
\includegraphics[width=0.45\textwidth]{ {{ figure.filename }} }
\caption{ {{ figure.caption }} }
\end{figure}
{% endfor %}
{% endif %}

{% endfor %}

{% if references %}
\section{References}
\textit{ {{ verification_notice }} }

\begin{thebibliography}{99}
{% for ref in references %}
\bibitem{ref{{ loop.index }}} {{ ref }}
{% endfor %}
\end{thebibliography}
{% endif %}

{% if viva_questions %}
\section{Viva Questions}
{% for q in viva_questions %}
\textbf{[{{ q.difficulty }}] Q:} {{ q.question }} \\
\textbf{A:} {{ q.answer }}

{% endfor %}

{% if elevator_pitch %}
\subsection*{Elevator Pitch}
{{ elevator_pitch }}
{% endif %}

{% if presentation_script %}
\subsection*{Presentation Script}
{{ presentation_script }}
{% endif %}
{% endif %}

\end{document}
""".strip()


def _escape_latex(text: str) -> str:
    """Escape characters LaTeX treats specially. Runs on LLM-generated
    prose, which occasionally contains %, &, #, _, or $ in ordinary
    sentences that would otherwise break compilation or silently
    comment out content."""
    replacements = {
        "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
        "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
        "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    }
    for char, escaped in replacements.items():
        text = text.replace(char, escaped)
    return text


def build_latex(
    draft: PaperDraft,
    references: ReferenceList,
    diagrams: DiagramResult | None,
    output_path: Path | None = None,
    viva_package: VivaPackage | None = None,
) -> Path:
    output_path = Path(output_path) if output_path else config.OUTPUT_DIR / f"{draft.config.journal}_paper.tex"
    journal = draft.config.journal

    body_sections = []
    for name, text in draft.sections.items():
        if name in ("Abstract", "Keywords"):
            continue
        body_sections.append({"name": name, "text": _escape_latex(text)})

    figures = []
    if diagrams:
        for figure in diagrams.figures:
            if figure.path and figure.path.exists():
                figures.append({"filename": figure.path.name, "caption": _escape_latex(figure.caption)})

    viva_questions = []
    if viva_package:
        viva_questions = [
            {"difficulty": q.difficulty, "question": _escape_latex(q.question), "answer": _escape_latex(q.answer)}
            for q in viva_package.questions
        ]

    class _EscapedAuthor:
        def __init__(self, name, department, institution, email):
            self.name = _escape_latex(name)
            self.department = _escape_latex(department)
            self.institution = _escape_latex(institution)
            self.email = _escape_latex(email)
            self.affiliation_line = _escape_latex(", ".join(p for p in (department, institution) if p))

    escaped_authors = [_EscapedAuthor(a.name, a.department, a.institution, a.email) for a in draft.config.authors]

    context = {
        "documentclass": JOURNAL_DOCUMENTCLASS.get(journal, JOURNAL_DOCUMENTCLASS["IEEE"]),
        "extra_preamble": JOURNAL_EXTRA_PREAMBLE.get(journal, ""),
        "title": _escape_latex(draft.title),
        "journal": journal,
        "authors": escaped_authors,
        "authors_plain": ", ".join(a.name for a in escaped_authors),
        "first_affiliation": escaped_authors[0].affiliation_line if escaped_authors else "",
        "first_email": escaped_authors[0].email if escaped_authors else "",
        "abstract": _escape_latex(draft.sections.get("Abstract", "")),
        "keywords": _escape_latex(draft.sections.get("Keywords", "")),
        "body_sections": body_sections,
        "figures": figures,
        "references": [_escape_latex(r) for r in references.entries],
        "verification_notice": _escape_latex(references.verification_notice),
        "viva_questions": viva_questions,
        "elevator_pitch": _escape_latex(viva_package.elevator_pitch) if viva_package else "",
        "presentation_script": _escape_latex(viva_package.presentation_script) if viva_package else "",
    }

    rendered = Template(LATEX_TEMPLATE).render(**context)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")

    if diagrams:
        for figure in diagrams.figures:
            img_path = figure.path
            if img_path and img_path.exists():
                destination = output_path.parent / img_path.name
                # Diagrams are generated into config.OUTPUT_DIR by default, which
                # is often the same folder the .tex file is exported to. Copying
                # a file onto itself raises shutil.SameFileError, so skip the
                # copy in that case - the image is already where it needs to be.
                if img_path.resolve() != destination.resolve():
                    shutil.copy(img_path, destination)

    return output_path
