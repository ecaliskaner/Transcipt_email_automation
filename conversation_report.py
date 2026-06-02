from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

from profanity_monitor import detect_curse_words, load_curse_patterns, load_settings


LINE_RE = re.compile(r"^\[(?P<start>[\d.]+)-(?P<end>[\d.]+)\]\s+(?P<speaker>[^:]+):\s*(?P<text>.*)$")


def parse_log(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = LINE_RE.match(line.strip())
        if match:
            rows.append(match.groupdict())
    return rows


def main() -> None:
    settings = load_settings()
    raw_rows = parse_log(settings.transcript_log)
    corrected_rows = parse_log(settings.corrected_transcript_log)
    patterns = load_curse_patterns(settings.curse_word_file)

    report_dir = Path("reports")
    report_dir.mkdir(exist_ok=True)
    report_path = report_dir / f"conversation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"

    detections = []
    for row in raw_rows:
        matches = detect_curse_words(row["text"], patterns)
        if matches:
            detections.append((row, matches))

    html_text = build_html(raw_rows, corrected_rows, detections)
    report_path.write_text(html_text, encoding="utf-8")
    print(f"Report created: {report_path.resolve()}")


def build_html(raw_rows: list[dict[str, str]], corrected_rows: list[dict[str, str]], detections) -> str:
    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    detection_items = "\n".join(
        f"<tr><td>{esc(row['start'])}-{esc(row['end'])}</td><td>{esc(row['speaker'])}</td>"
        f"<td>{esc(', '.join(matches))}</td><td>{esc(row['text'])}</td></tr>"
        for row, matches in detections
    ) or "<tr><td colspan='4'>No curse words detected.</td></tr>"

    raw_items = rows_to_table(raw_rows)
    corrected_items = rows_to_table(corrected_rows)

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Conversation Monitoring Report</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 32px; color: #1f2937; }}
    header {{ border-bottom: 4px solid #0f766e; margin-bottom: 24px; padding-bottom: 12px; }}
    h1 {{ margin: 0; color: #111827; font-size: 24px; }}
    h2 {{ color: #0f172a; margin-top: 28px; font-size: 18px; }}
    .meta {{ color: #64748b; margin-top: 6px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }}
    th, td {{ border: 1px solid #d1d5db; padding: 8px; vertical-align: top; }}
    th {{ background: #f1f5f9; text-align: left; }}
    .alert th {{ background: #fee2e2; }}
    .note {{ background: #ecfeff; border: 1px solid #67e8f9; padding: 10px; margin-top: 12px; }}
  </style>
</head>
<body>
  <header>
    <h1>Conversation Monitoring Report</h1>
    <div class="meta">Generated: {esc(now)}</div>
  </header>

  <div class="note">Profanity detection is based on raw STT text before AI correction.</div>

  <h2>Detected Curse Words</h2>
  <table class="alert">
    <tr><th>Time</th><th>Speaker</th><th>Matched Terms</th><th>Raw Text</th></tr>
    {detection_items}
  </table>

  <h2>AI-Corrected Transcript</h2>
  <table>
    <tr><th>Time</th><th>Speaker</th><th>Text</th></tr>
    {corrected_items}
  </table>

  <h2>Raw Transcript</h2>
  <table>
    <tr><th>Time</th><th>Speaker</th><th>Text</th></tr>
    {raw_items}
  </table>
</body>
</html>
"""


def rows_to_table(rows: list[dict[str, str]]) -> str:
    return "\n".join(
        f"<tr><td>{esc(row['start'])}-{esc(row['end'])}</td><td>{esc(row['speaker'])}</td><td>{esc(row['text'])}</td></tr>"
        for row in rows
    ) or "<tr><td colspan='3'>No transcript rows yet.</td></tr>"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


if __name__ == "__main__":
    main()
