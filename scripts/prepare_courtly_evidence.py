"""Copy selected screenshots and exact code excerpts; never execute the original app."""
import ast
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "PickleBall League"
TARGET = ROOT / "static/images/projects/courtly"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    sources = ["docs/project-requirements.txt", "docs/business-rules.md", "league/models.py",
               "league/services/scheduler.py", "league/services/operations.py", "league/views.py",
               "league/tests.py", "config/settings.py", "requirements.txt", "start.sh"]
    hashes = {name: sha(SOURCE / name) for name in sources}
    definitions = [
        ("dashboard.jpg", "League dashboard", "Courtly's local demo dashboard with league overview and a league card.",
         "An organizer can open existing leagues or create a new one."),
        ("schedule-workspace.jpg", "Schedule workbench", "Match settings, weekly session allocation, and preview controls in Courtly's local demo.",
         "Set counts and duration, select playing sessions, then preview before saving."),
        ("court-timetable.jpg", "Court timetable", "A Courtly timetable with Court 7, Court 8, Court 9, match entries, reserved blocks, and available time.",
         "Shared reservations are visible as occupied time without exposing another division's teams."),
        ("score-review.jpg", "Score review", "Courtly's score-review filters, status totals, and pending match score actions in the local demo.",
         "Review scores by division, session, and status before confirming results."),
    ]
    screenshots = []
    for filename, title, alt, caption in definitions:
        original = SOURCE / "artifacts" / filename
        shutil.copyfile(original, TARGET / filename)
        screenshots.append({"title": title, "file": "images/projects/courtly/" + filename,
                            "source": "artifacts/" + filename, "sha256": sha(original),
                            "alt": alt, "caption": caption})
    snippets = []

    def extract(file, start, count, title, explanation):
        lines = (SOURCE / file).read_text().splitlines()
        index = next(i for i, line in enumerate(lines) if start in line)
        snippets.append({"file": file, "start_line": index + 1, "end_line": index + count,
                         "code": "\n".join(lines[index:index + count]), "title": title,
                         "explanation": explanation})

    extract("league/services/scheduler.py", "if mode == 'per_team' and n * count % 2:", 2,
            "Reject an impossible match count", "Every match involves two teams. An odd teams × matches-per-team total cannot be divided into complete matches, so the scheduler rejects it before building fixtures.")
    extract("league/services/scheduler.py", "def overlaps(a, b):", 2,
            "Define a time conflict precisely", "Intervals are half open: one match may start when another ends. Inside the allocator, overlapping bookings are also checked for shared courts and shared players.")
    extract("league/views.py", "token = request.POST.get('confirmation','')", 6,
            "Bind confirmation to the preview", "Saving requires the session's latest signed preview token, the same input values, and a token no older than 30 minutes. Changed or expired previews must be regenerated.")
    extract("league/services/operations.py", "before = {'a':match.score_a", 5,
            "Keep score changes traceable", "This excerpt is inside the transaction-protected record_score function. Its earlier checks enforce authorization and valid final scores. The audit stores the old result, new result, actor, and correction reason.")
    tests = ast.parse((SOURCE / "league/tests.py").read_text())
    count = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_") for node in ast.walk(tests))
    evidence = {"source_sha256": hashes, "screenshots": screenshots, "snippets": snippets,
                "test_definitions": count, "screenshot_origin": "Original local demo captures; not a claim about current live data."}
    (ROOT / "portfolio/courtly_evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    assert hashes == {name: sha(SOURCE / name) for name in sources}
    print(f"Prepared {len(screenshots)} exact screenshots and {len(snippets)} source excerpts. Original project untouched.")


if __name__ == "__main__":
    main()
