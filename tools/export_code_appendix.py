"""Build the source-code appendix for the IA (Criterion D needs it).

Run:   python tools/export_code_appendix.py
Then open docs/code_appendix.html in Chrome or Edge -> Print -> Save as PDF
(A4, margins default, "Background graphics" on).

Every source file is included with its path and line numbers. Third-party
code (static/vendor/Chart.js) and images are left out and credited instead.
"""
import html
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "code_appendix.html"

# Order matters: it is the order an examiner reads the system in.
GROUPS = [
    ("Configuration and start-up", ["config.py", "app.py", "wsgi.py", "db.py", "schema.sql"]),
    ("Models", ["models/*.py"]),
    ("Repositories (all SQL)", ["repositories/*.py"]),
    ("Services (algorithms)", ["services/*.py"]),
    ("Routes (Flask blueprints)", ["routes/*.py"]),
    ("Templates (HTML)", ["templates/*.html", "templates/*/*.html"]),
    ("Styles (CSS)", ["static/css/*.css"]),
    ("JavaScript and PWA files", ["static/js/*.js", "static/sw.js", "static/manifest.webmanifest"]),
    ("Tools and demo data", ["seed_demo.py", "tools/*.py"]),
    ("Automated tests (pytest)", ["tests/*.py"]),
]


def collect() -> list[tuple[str, list[Path]]]:
    """Expand the patterns into sorted file lists, skipping empty files."""
    result = []
    for title, patterns in GROUPS:
        files = []
        for pattern in patterns:
            files += sorted(p for p in ROOT.glob(pattern) if p.is_file() and p.stat().st_size > 0)
        result.append((title, files))
    return result


def render(groups) -> str:
    toc, body, total_lines, total_files = [], [], 0, 0
    for g, (title, files) in enumerate(groups, 1):
        toc.append(f"<li><strong>{g}. {html.escape(title)}</strong><ul>")
        body.append(f'<h2 class="group">{g}. {html.escape(title)}</h2>')
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            anchor = rel.replace("/", "-").replace(".", "-")
            lines = path.read_text(encoding="utf-8").splitlines()
            total_lines += len(lines)
            total_files += 1
            toc.append(f'<li><a href="#{anchor}">{html.escape(rel)}</a> <span>({len(lines)} lines)</span></li>')
            rows = "\n".join(f'<tr><td class="n">{i}</td><td class="c">{html.escape(line) or " "}</td></tr>'
                             for i, line in enumerate(lines, 1))
            body.append(f'<section class="file" id="{anchor}"><h3>{html.escape(rel)}</h3>'
                        f'<table>{rows}</table></section>')
        toc.append("</ul></li>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Kifaro: source code appendix</title>
<style>
  @page {{ size: A4; margin: 14mm 12mm; }}
  body {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #111; }}
  .cover {{ height: 90vh; display: flex; flex-direction: column; justify-content: center; }}
  .cover h1 {{ font-size: 28pt; margin: 0 0 8pt; color: #0F766E; }}
  .cover p {{ margin: 4pt 0; font-size: 11pt; }}
  .toc {{ break-before: page; font-size: 9pt; columns: 2; }}
  .toc ul {{ list-style: none; padding-left: 10pt; margin: 2pt 0 6pt; }}
  .toc > ul {{ padding: 0; }} .toc span {{ color: #666; }}
  .toc a {{ color: #111; text-decoration: none; }}
  h2.group {{ break-before: page; color: #0F766E; border-bottom: 2px solid #0F766E; padding-bottom: 4pt; }}
  .file {{ margin-top: 14pt; }}
  .file h3 {{ break-after: avoid; }}
  .file h3 {{ font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 10.5pt;
             background: #E6F4F1; padding: 4pt 6pt; margin: 0 0 4pt; }}
  table {{ border-collapse: collapse; width: 100%; font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 7.6pt; }}
  td {{ vertical-align: top; padding: 0 4pt; line-height: 1.35; }}
  td.n {{ color: #888; text-align: right; width: 28pt; border-right: 1px solid #ddd; user-select: none; }}
  td.c {{ white-space: pre-wrap; word-break: break-all; }}
  tr {{ break-inside: avoid; }}
</style></head><body>
<section class="cover">
  <h1>Kifaro</h1>
  <p><strong>IB Computer Science Internal Assessment: Appendix, full source code</strong></p>
  <p>Personal Finance Manager for Students (Python 3.12, Flask, SQLite, JavaScript, HTML, CSS)</p>
  <p>{total_files} files · {total_lines:,} lines · generated {date.today().strftime("%d/%m/%Y")}</p>
  <p style="margin-top:16pt;font-size:9.5pt;color:#444">Third-party code not reproduced: Chart.js 4.6.2 (MIT licence),
  bundled as static/vendor/chart-4.6.2.umd.min.js. AI assistance (Claude) was used while
  developing this code and is acknowledged in the documentation.</p>
</section>
<nav class="toc"><h2>Contents</h2><ul>{''.join(toc)}</ul></nav>
{''.join(body)}
</body></html>"""


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(collect()), encoding="utf-8")
    print(f"Written {OUT.relative_to(ROOT)}. Open it in a browser and Print -> Save as PDF.")


if __name__ == "__main__":
    main()
