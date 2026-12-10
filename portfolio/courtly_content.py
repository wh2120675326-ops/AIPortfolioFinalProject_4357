"""Courtly case study: source-backed features and a link to the separate deployed app."""
import json
from pathlib import Path

SLUG = "pickleball-league"
TITLE = "Courtly — Pickleball League Manager"
LIVE_URL = "https://pickleball-league-m1n2.onrender.com/"
PROJECT = {
    "summary": "A Django application for organizing pickleball leagues, building court-aware schedules, reviewing scores, and running fixed-team playoffs.",
    "description": "A complete league-management case study: explore the organizer workflow, the scheduling and permission rules behind it, and the independently deployed application.",
    "business_problem": "League organizers need control over match counts, available courts, and playing sessions while keeping rosters, results, and rankings consistent. Courtly brings those tasks into one application, validates scheduling conflicts, and separates organizer, player, and spectator access.",
    "tools_used": "Python 3.13\nDjango 5.2: models, forms, views, templates, auth and ORM\nSQLite for local development\nPostgreSQL with dj-database-url and psycopg in the Render configuration\nHTML, CSS and vanilla JavaScript\nGunicorn and WhiteNoise\nDjango TestCase and SimpleTestCase",
    "key_features": "League, skill-level, division, player and team management.\nFixed doubles and rotating-partner formats.\nCustom match counts, court identifiers, concurrent court limits and multi-session allocation.\nPreview confirmation and protection of previously scored sessions.\nShared-court timetable and score-review workspace.\nPlayer submissions, administrator finalization and score audits.\nSession and cumulative standings from finalized round-robin results.\nSeeded single-elimination playoffs for fixed teams.\nPlayer and read-only spectator codes, co-administrators and account management.",
    "role": "This portfolio presents my Pickleball League Django project. The walkthrough explains its application structure, scheduling rules, access permissions, score workflow, and independent deployment using the supplied project implementation.",
    "challenges": "Scheduling must enforce court limits and participant availability together. The bounded search can fail to find a schedule without proving the request impossible. Score corrections must preserve audit history and avoid invalidating later playoff rounds. Multi-week duplication and regeneration must protect existing results.",
    "lessons_learned": "Business rules belong in testable services as well as interface validation. A preview is useful only when saving revalidates its inputs and current availability. Explicit score states, identity links, transactions, and audit records help preserve trustworthy season results.",
    "image": "images/projects/courtly/dashboard.jpg",
    "image_alt": "Courtly's original local demo dashboard showing league management and a sample league card.",
    "links": [{"label": "Launch Live Demo", "url": LIVE_URL}],
    "is_placeholder": False,
}

FEATURES = [
    {"title": "Flexible league setup", "text": "Create leagues with skill levels, divisions, sessions, players, and teams. Supported formats include men's, women's and mixed doubles, plus rotating partners."},
    {"title": "Court-aware scheduling", "text": "Choose total matches or exact matches per fixed team, custom court names, available sessions, match duration, and concurrent court limits. Repeated matchups are supported."},
    {"title": "Preview before saving", "text": "Review generated matches before confirming them. A signed preview binds the confirmation to the selected settings, while saving checks availability again."},
    {"title": "A season that stays intact", "text": "Copy sessions to new dates, retain earlier scores, and view weekly or cumulative standings. Regeneration can replace only unscored matches in the selected sessions."},
    {"title": "Scores with accountability", "text": "Optional player submissions await administrator review. Final results are locked for players; administrator corrections require a reason and create an audit record."},
    {"title": "From round robin to playoffs", "text": "After round-robin results are finalized, an organizer selects fixed teams in seed order. Single-elimination brackets handle byes and advance confirmed winners."},
]
TECHNOLOGIES = [
    ("Python and Django", "Server-rendered pages, form validation, authentication, URL routing, ORM models, and migrations."),
    ("Application services", "A framework-independent Python scheduler plus Django services for transactions, permissions, standings, score audits, and bracket operations."),
    ("Data storage", "SQLite locally; the original Render configuration requires PostgreSQL through dj-database-url and psycopg."),
    ("Frontend", "Django HTML templates, custom CSS, and vanilla JavaScript. The original application's visual design is shown in the screenshots."),
    ("Deployment and checks", "Gunicorn, WhiteNoise, environment-based settings, and Django unit/integration test definitions."),
]
ARCHITECTURE = [
    ("Browser", "Organizers, players, and spectators use forms and server-rendered pages."),
    ("Django views and forms", "Authenticate users, check league access, and validate submitted inputs."),
    ("Application services", "Coordinate schedule generation, score changes, standings, and playoffs inside the business rules."),
    ("Django ORM", "Persist leagues, registrations, matches, score states, and audit records."),
    ("Database", "SQLite during local development; PostgreSQL in the Render configuration."),
]
DATA_MODEL = [
    ("League → SkillLevel → Division", "Organizes each level and competition format under a league."),
    ("Player → Registration / TeamMembership", "Separates a participant's identity from division entry and fixed-team membership."),
    ("Match → Division + Session + Court", "Each scheduled match has a competition, time window, physical court, and participant assignments."),
    ("Match → ScoreAudit", "Retains the actor, reason, and before/after values for score entries and corrections."),
    ("Division → Bracket → BracketNode", "Stores the confirmed seed order, opponent slots, winners, and progression."),
]
PROCESS = [
    ("Define the operating rules", "The requirements prioritize configurable match counts, participant numbers, and courts. The business-rules document resolves scoring, exact-count feasibility, identity binding, and history protection."),
    ("Model the domain", "Django models separate leagues, levels, divisions, players, teams, sessions, courts, matches, and audits. Database constraints reinforce key identity and membership relationships."),
    ("Isolate the scheduler", "Pure Python fixtures and slot allocation are separate from Django views. Tests can exercise repeat matchups, odd participant counts, quotas, and conflicts without rendering pages."),
    ("Build the organizer workflow", "The implementation adds a scheduling workbench, shared-court timetable, and score-review center around the same service rules. Signed preview confirmation protects the review/save handoff."),
    ("Validate and deploy independently", "The original source includes acceptance and regression tests. Its startup script collects static files, applies migrations, and starts Gunicorn; its existing Render deployment remains a separate application."),
]
TRADEOFFS = [
    ("Search time is a budget", "The allocator uses up to 24 deterministic reorderings and a default four-second search budget. Failure to find an arrangement is reported differently from a proven capacity or exact-count error."),
    ("Fairness is a heuristic", "Rotating partners prioritize playing opportunities and fewer repeat partners/opponents. The implementation does not guarantee a globally optimal season schedule."),
    ("Identity matters", "Accounts can link participant records across leagues for conflict checks. Unlinked duplicate records representing the same real person cannot be reliably recognized automatically."),
    ("Final results have consequences", "Only finalized round-robin scores feed standings. Bracket seeds are a confirmed snapshot, and earlier playoff results cannot be corrected after downstream rounds have been scheduled or completed."),
]


def page_context():
    evidence = json.loads(Path(__file__).with_name("courtly_evidence.json").read_text())
    return {"courtly_live_url": LIVE_URL, "courtly_features": FEATURES,
            "courtly_technologies": TECHNOLOGIES, "courtly_architecture": ARCHITECTURE,
            "courtly_data_model": DATA_MODEL, "courtly_process": PROCESS,
            "courtly_tradeoffs": TRADEOFFS, "courtly_screenshots": evidence["screenshots"],
            "courtly_snippets": evidence["snippets"]}
