#!/usr/bin/env python3
"""Compile all MeetWise core documentation into a single publication-ready PDF.

Usage:
    python3 scripts/build_docs_pdf.py

Output:
    docs/MeetWise-Complete-Documentation.pdf
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PDF = ROOT / "docs" / "MeetWise-Complete-Documentation.pdf"

CHAPTERS: list[tuple[str, str, str]] = [
    # (Part, Display Title, Relative Path)
    ("Part I — Executive Overview & Release History", "1. Project Overview & Quickstart (README)", "README.md"),
    ("Part I — Executive Overview & Release History", "2. Changelog & Implementation Summary", "CHANGELOG.md"),
    ("Part I — Executive Overview & Release History", "3. Planning Pack Overview & Index", "docs/00-overview.md"),
    ("Part II — Business, Market & Product Strategy", "4. Business Case & Feasibility", "docs/01-business-case.md"),
    ("Part II — Business, Market & Product Strategy", "5. Project Charter", "docs/02-project-charter.md"),
    ("Part II — Business, Market & Product Strategy", "6. Stakeholder Register", "docs/03-stakeholder-register.md"),
    ("Part II — Business, Market & Product Strategy", "7. Market Requirements Document (MRD)", "docs/04-mrd.md"),
    ("Part II — Business, Market & Product Strategy", "8. Product Vision & Strategy", "docs/05-product-vision-strategy.md"),
    ("Part III — Specifications & System Architecture", "9. Product Requirements Document (PRD)", "docs/06-prd.md"),
    ("Part III — Specifications & System Architecture", "10. Functional Specification Document (FSD)", "docs/07-fsd.md"),
    ("Part III — Specifications & System Architecture", "11. Technical Design & Architecture (SAD)", "docs/08-technical-design.md"),
    ("Part IV — Scope, Management & Risk", "12. Scope Statement & WBS", "docs/09-scope-statement-wbs.md"),
    ("Part IV — Scope, Management & Risk", "13. Statement of Work (SOW)", "docs/10-sow.md"),
    ("Part IV — Scope, Management & Risk", "14. Project Management Plan", "docs/11-project-management-plan.md"),
    ("Part IV — Scope, Management & Risk", "15. Risk Management Plan & Register", "docs/12-risk-register.md"),
    ("Part V — Quality, Evaluation, Security & Roadmap", "16. Quality Management Plan", "docs/13-quality-management-plan.md"),
    ("Part V — Quality, Evaluation, Security & Roadmap", "17. Test & AI Evaluation Plan", "docs/14-test-and-ai-evaluation.md"),
    ("Part V — Quality, Evaluation, Security & Roadmap", "18. Security, Privacy & Responsible AI", "docs/15-security-privacy-rai.md"),
    ("Part V — Quality, Evaluation, Security & Roadmap", "19. Development Kickoff & Engineering Guidelines", "docs/16-claude-code-kickoff.md"),
    ("Part V — Quality, Evaluation, Security & Roadmap", "20. Post-Beta Roadmap & Milestones (M1–M8)", "docs/17-roadmap-post-beta.md"),
    ("Part VI — Governance, Security Audit & Test Kit", "21. Architectural & Product Decision Log", "docs/decisions.md"),
    ("Part VI — Governance, Security Audit & Test Kit", "22. Security Audit Report (v4 — M5–M8)", "docs/security/2026-11-15-security-audit-v4.md"),
    ("Part VI — Governance, Security Audit & Test Kit", "23. End-to-End Feature Test Plan & Dummy Test Kit", "test-kit/TEST-PLAN.md"),
]


def inline_md(text: str) -> str:
    """Convert inline Markdown syntax to clean escaped HTML."""
    # Protect inline code spans first
    code_spans: list[str] = []

    def stash_code(m: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    text = re.sub(r"`([^`]+)`", stash_code, text)
    text = html.escape(text, quote=False)

    # Links [label](url)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>',
        text,
    )
    # Bold + italic
    text = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", text)

    # Restore code spans
    for idx, span in enumerate(code_spans):
        text = text.replace(f"\x00CODE{idx}\x00", span)
    return text


def md_to_html(md: str) -> str:
    """Lightweight, clean GFM Markdown-to-HTML converter supporting headings, tables, lists, code, and callouts."""
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Blank line
        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            label = f'<div class="code-lang">{html.escape(lang)}</div>' if lang else ""
            out.append(
                f'<div class="code-wrap">{label}<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre></div>'
            )
            continue

        # Horizontal rule
        if re.match(r"^[-*_]{3,}\s*$", stripped):
            out.append("<hr/>")
            i += 1
            continue

        # Headings
        hm = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if hm:
            lvl = min(len(hm.group(1)) + 1, 6)  # shift H1 -> H2 inside chapter
            out.append(f"<h{lvl}>{inline_md(hm.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        # Blockquote / GitHub Alert
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(lines[i].strip()[1:].lstrip())
                i += 1
            alert_kind = ""
            if bq_lines and re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]$", bq_lines[0]):
                alert_kind = bq_lines[0][2:-1].lower()
                bq_lines = bq_lines[1:]
            # Join wrapped lines within paragraphs while preserving blank-line paragraph breaks
            bq_paras: list[str] = []
            buf: list[str] = []
            for bl in bq_lines:
                if not bl:
                    if buf:
                        bq_paras.append(inline_md(" ".join(buf)))
                        buf = []
                else:
                    buf.append(bl)
            if buf:
                bq_paras.append(inline_md(" ".join(buf)))
            body = "<br/><br/>".join(bq_paras)
            cls = f"callout callout-{alert_kind}" if alert_kind else "quote"
            title = f'<div class="callout-title">{alert_kind.upper()}</div>' if alert_kind else ""
            out.append(f'<blockquote class="{cls}">{title}{body}</blockquote>')
            continue

        # Markdown Table
        if "|" in line and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            def split_row(r: str) -> list[str]:
                r = r.strip()
                if r.startswith("|"):
                    r = r[1:]
                if r.endswith("|"):
                    r = r[:-1]
                return [c.strip() for c in re.split(r"(?<!\\)\|", r)]

            headers = split_row(line)
            i += 2  # skip header + separator
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{inline_md(h)}</th>" for h in headers)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{inline_md(c.replace(r'\|', '|'))}</td>" for c in r) + "</tr>"
                for r in rows
            )
            out.append(f"<table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>")
            continue

        # Unordered list
        if re.match(r"^\s*[-*+]\s+", line):
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*+]\s+", "", lines[i])
                # checkbox support
                if item_text.startswith("[ ] "):
                    item_text = "☐ " + item_text[4:]
                elif item_text.startswith("[x] ") or item_text.startswith("[X] "):
                    item_text = "☑ " + item_text[4:]
                i += 1
                while i < n and lines[i].startswith("  ") and not re.match(r"^\s*[-*+]\s+", lines[i]) and not re.match(r"^\s*\d+\.\s+", lines[i]):
                    item_text += " " + lines[i].strip()
                    i += 1
                items.append(f"<li>{inline_md(item_text)}</li>")
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                i += 1
                while i < n and lines[i].startswith("  ") and not re.match(r"^\s*\d+\.\s+", lines[i]) and not re.match(r"^\s*[-*+]\s+", lines[i]):
                    item_text += " " + lines[i].strip()
                    i += 1
                items.append(f"<li>{inline_md(item_text)}</li>")
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Paragraph
        para_lines = [stripped]
        i += 1
        while (
            i < n
            and lines[i].strip()
            and not lines[i].strip().startswith(("#", "```", ">"))
            and not re.match(r"^\s*[-*+]\s+", lines[i])
            and not re.match(r"^\s*\d+\.\s+", lines[i])
            and not re.match(r"^[-*_]{3,}\s*$", lines[i].strip())
            and not ("|" in lines[i] and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]))
        ):
            para_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline_md(' '.join(para_lines))}</p>")

    return "\n".join(out)


def build_html() -> str:
    toc_parts: list[str] = []
    chapters_html: list[str] = []
    current_part = ""

    for idx, (part, title, rel_path) in enumerate(CHAPTERS, 1):
        full_path = ROOT / rel_path
        if not full_path.exists():
            continue
        anchor = f"ch-{idx}"
        if part != current_part:
            if current_part:
                toc_parts.append("</ul>")
            toc_parts.append(f'<div class="toc-part">{html.escape(part)}</div><ul class="toc-list">')
            current_part = part
        toc_parts.append(
            f'<li><a href="#{anchor}">{html.escape(title)}</a> <span class="toc-path">{html.escape(rel_path)}</span></li>'
        )
        raw_md = full_path.read_text(encoding="utf-8")
        body_html = md_to_html(raw_md)
        chapters_html.append(
            f"""
            <section class="chapter" id="{anchor}">
              <div class="chapter-meta">{html.escape(part)} &nbsp;·&nbsp; Source: <code>{html.escape(rel_path)}</code></div>
              <h1 class="chapter-title">{html.escape(title)}</h1>
              {body_html}
            </section>
            """
        )

    if current_part:
        toc_parts.append("</ul>")

    today = date.today().strftime("%d %B %Y")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>MeetWise — Complete Project &amp; Technical Documentation Compendium</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 20mm 16mm;
    @top-left {{
      content: "MeetWise — Complete Technical & Product Documentation";
      font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
    @top-right {{
      content: "develop · {today}";
      font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
    @bottom-center {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif;
      font-size: 8.5pt;
      color: #475569;
    }}
  }}
  @page :first {{
    margin: 0;
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
    @bottom-center {{ content: none; }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif;
    font-size: 9.5pt;
    line-height: 1.5;
    color: #0f172a;
    margin: 0;
    padding: 0;
  }}

  /* Cover Page */
  .cover {{
    width: 210mm;
    height: 297mm;
    background: linear-gradient(155deg, #1e1b4b 0%, #312e81 48%, #0f172a 100%);
    color: #ffffff;
    padding: 28mm 22mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
  }}
  .cover-badge {{
    display: inline-block;
    background: rgba(129, 140, 248, 0.22);
    border: 1px solid rgba(165, 180, 252, 0.5);
    color: #e0e7ff;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 5px 12px;
    border-radius: 999px;
  }}
  .cover h1 {{
    font-size: 34pt;
    line-height: 1.12;
    margin: 18px 0 12px 0;
    letter-spacing: -0.02em;
    color: #ffffff;
  }}
  .cover .subtitle {{
    font-size: 13.5pt;
    color: #c7d2fe;
    line-height: 1.45;
    max-width: 92%;
  }}
  .cover-summary {{
    background: rgba(15, 23, 42, 0.52);
    border: 1px solid rgba(165, 180, 252, 0.25);
    border-radius: 10px;
    padding: 16px 20px;
    margin-top: 24px;
  }}
  .cover-summary h3 {{
    margin: 0 0 8px 0;
    font-size: 10.5pt;
    color: #a5b4fc;
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }}
  .cover-summary ul {{
    margin: 0;
    padding-left: 18px;
    color: #e2e8f0;
    font-size: 9.2pt;
    line-height: 1.55;
  }}
  .cover-meta {{
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px 24px;
    border-top: 1px solid rgba(199, 210, 254, 0.28);
    padding-top: 16px;
    font-size: 9pt;
    color: #cbd5e1;
  }}
  .cover-meta strong {{ color: #ffffff; display: block; font-size: 8pt; text-transform: uppercase; letter-spacing: 0.05em; color: #a5b4fc; }}
  .cover code {{ background: rgba(165, 180, 252, 0.22); color: #e0e7ff; padding: 1px 5px; }}

  /* Table of Contents */
  .toc-page {{
    page-break-after: always;
  }}
  .toc-title {{
    font-size: 20pt;
    color: #1e1b4b;
    border-bottom: 2.5px solid #4f46e5;
    padding-bottom: 6px;
    margin: 0 0 14px 0;
  }}
  .toc-part {{
    font-size: 10pt;
    font-weight: 700;
    color: #4338ca;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin: 12px 0 4px 0;
  }}
  .toc-list {{
    list-style: none;
    margin: 0 0 8px 0;
    padding: 0;
  }}
  .toc-list li {{
    display: flex;
    justify-content: space-between;
    padding: 3px 0;
    border-bottom: 1px dotted #cbd5e1;
    font-size: 9.2pt;
  }}
  .toc-list a {{
    color: #0f172a;
    text-decoration: none;
    font-weight: 500;
  }}
  .toc-path {{
    font-family: 'Liberation Mono', 'DejaVu Sans Mono', monospace;
    font-size: 8pt;
    color: #64748b;
  }}

  /* Chapters */
  .chapter {{
    page-break-before: always;
  }}
  .chapter-meta {{
    font-size: 8pt;
    font-weight: 700;
    color: #4f46e5;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 4px;
  }}
  .chapter-title {{
    font-size: 18pt;
    color: #1e1b4b;
    margin: 0 0 12px 0;
    padding-bottom: 6px;
    border-bottom: 2px solid #4f46e5;
  }}
  h2 {{
    font-size: 13pt;
    color: #1e293b;
    margin: 14px 0 6px 0;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 3px;
    break-after: avoid;
  }}
  h3 {{
    font-size: 11pt;
    color: #312e81;
    margin: 12px 0 4px 0;
    break-after: avoid;
  }}
  h4, h5, h6 {{
    font-size: 9.8pt;
    color: #334155;
    margin: 10px 0 3px 0;
    break-after: avoid;
  }}
  p {{ margin: 0 0 7px 0; }}
  ul, ol {{ margin: 0 0 8px 0; padding-left: 20px; }}
  li {{ margin-bottom: 2.5px; }}
  a {{ color: #4338ca; text-decoration: none; }}
  hr {{ border: none; border-top: 1px solid #cbd5e1; margin: 12px 0; }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 8.4pt;
    line-height: 1.38;
  }}
  thead {{ display: table-header-group; }}
  tr {{ break-inside: avoid; }}
  th {{
    background: #eef2ff;
    color: #1e1b4b;
    font-weight: 700;
    text-align: left;
    padding: 5px 7px;
    border: 1px solid #cbd5e1;
  }}
  td {{
    padding: 4.5px 7px;
    border: 1px solid #e2e8f0;
    vertical-align: top;
    word-break: break-word;
  }}
  tbody tr:nth-child(even) {{ background: #f8fafc; }}

  /* Code & Callouts */
  code {{
    font-family: 'Liberation Mono', 'DejaVu Sans Mono', monospace;
    font-size: 8.2pt;
    background: #f1f5f9;
    color: #0f172a;
    padding: 1px 4px;
    border-radius: 3px;
  }}
  .code-wrap {{
    margin: 8px 0 10px 0;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    overflow: hidden;
    break-inside: avoid;
  }}
  .code-lang {{
    background: #e2e8f0;
    color: #334155;
    font-family: 'Liberation Mono', monospace;
    font-size: 7.5pt;
    font-weight: 700;
    text-transform: uppercase;
    padding: 2px 8px;
  }}
  pre {{
    margin: 0;
    padding: 8px 10px;
    background: #f8fafc;
    overflow-x: hidden;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  pre code {{
    background: none;
    padding: 0;
    font-size: 7.8pt;
    line-height: 1.4;
  }}
  blockquote {{
    margin: 8px 0 10px 0;
    padding: 8px 12px;
    border-left: 3.5px solid #6366f1;
    background: #eef2ff;
    border-radius: 0 6px 6px 0;
    font-size: 8.8pt;
    break-inside: avoid;
  }}
  .callout-important {{ border-left-color: #7c3aed; background: #f5f3ff; }}
  .callout-warning {{ border-left-color: #d97706; background: #fffbeb; }}
  .callout-title {{
    font-weight: 700;
    font-size: 8pt;
    letter-spacing: 0.05em;
    margin-bottom: 3px;
    color: #312e81;
  }}
</style>
</head>
<body>

<div class="cover">
  <div>
    <span class="cover-badge">Complete Technical &amp; Product Documentation Compendium</span>
    <h1>MeetWise</h1>
    <div class="subtitle">
      AI Meeting Notes You Can Trust — Evidence-Backed Extraction, Verifiable Media Playback,
      and 100% Offline Air-Gapped Local GPU Inference
    </div>

    <div class="cover-summary">
      <h3>What Has Been Built &amp; Verified (Executive Abstract for Literature Paper)</h3>
      <ul>
        <li><strong>Core Trust Architecture:</strong> Evidence-required LLM extraction where every decision and action item carries a verbatim transcript quote verified by RapidFuzz (&ge; 85 partial ratio), deterministic relative-date resolution in code, and explicit <em>Needs review</em> flags (never inventing owners or dates).</li>
        <li><strong>100% Offline &amp; Air-Gapped GPU Engine (AIR-01):</strong> Runs entirely on local hardware (8 GB VRAM RTX 3070) with zero outbound data egress using Ollama (<code>qwen2.5:7b-instruct-q4_K_M</code>, 16k context, native Pydantic JSON schema), <code>nomic-embed-text</code> (768d pgvector embeddings), Faster-Whisper (<code>large-v3-turbo</code> CUDA), and an automated Linux container TCP bridge.</li>
        <li><strong>Multi-Modal Ingestion &amp; Synchronized Verification (FEAT-01):</strong> Supports Audio (<code>MP3/WAV/M4A/WebM</code>), Video (<code>MP4/WebM/MOV/MKV</code>), Transcripts (<code>TXT/DOCX/VTT/SRT</code>), Paste Text, and Browser Recording, paired with HTTP 206 byte-range streaming, sticky click-to-seek MediaPlayer (0.75x–2x speed), and real-time karaoke transcript highlighting.</li>
        <li><strong>Workflow, Teams &amp; Knowledge Retrieval (M1–M8 + Post-M8):</strong> Domain templates (<em>Sprint Planning, Sales BANT, 1-on-1, Executive Brief</em>), recurring series continuity, GitHub/Linear/Jira task exports with evidence quotes, personalized follow-up email drafter, Server-side PDF/Markdown/Chat exports, Read-only share links, Team Workspaces with RLS, Full-Text &amp; pgvector Semantic Search + Cross-Meeting "Ask AI", and Daily Due-Task Reminders.</li>
        <li><strong>Enterprise-Grade Security &amp; Verification:</strong> Row Level Security (RLS) on every Postgres table via least-privilege roles, TOTP MFA, HIBP breached-password guard, single-origin CSP + Trusted Types, optional ClamAV scanning, 4 completed security audits (v1–v4), 161 passing backend unit tests, and a 15-file multi-format QA test kit.</li>
      </ul>
    </div>
  </div>

  <div class="cover-meta">
    <div><strong>Repository &amp; Branch</strong>Breaktroughf1/meetwise (<code>develop</code>)</div>
    <div><strong>Compiled Date</strong>{today}</div>
    <div><strong>Core Stack</strong>React 19 · FastAPI · Postgres 16 + pgvector · Supabase Auth/Storage</div>
    <div><strong>AI Stack</strong>Ollama (Qwen 2.5 7B + nomic-embed) · Faster-Whisper · Optional Cloud</div>
  </div>
</div>

<div class="toc-page">
  <h1 class="toc-title">Table of Contents</h1>
  <p style="color:#475569; margin-bottom:12px;">
    This compendium combines all 23 core product, strategy, functional, architectural, security, governance,
    and QA documents of MeetWise into a single reference for project teammates and academic literature review preparation.
  </p>
  {"".join(toc_parts)}
</div>

{"".join(chapters_html)}

</body>
</html>
"""


def main() -> None:
    html_content = build_html()
    browser = shutil.which("brave-browser") or shutil.which("chromium") or shutil.which("google-chrome")
    if not browser:
        raise SystemExit("No Chromium-based browser found for HTML-to-PDF rendering.")

    with tempfile.TemporaryDirectory() as td:
        html_file = Path(td) / "meetwise-docs.html"
        html_file.write_text(html_content, encoding="utf-8")

        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--print-to-pdf={OUT_PDF}",
            "--print-to-pdf-no-header",
            html_file.as_uri(),
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0 or not OUT_PDF.exists():
            raise RuntimeError(f"PDF generation failed:\n{res.stderr}")

    size_kb = OUT_PDF.stat().st_size / 1024
    print(f"Generated {OUT_PDF} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
