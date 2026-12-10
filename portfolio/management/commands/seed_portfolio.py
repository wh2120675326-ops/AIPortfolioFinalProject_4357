from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from portfolio.models import PortfolioProfile, Project, Skill
from portfolio.aistudio_content import PROJECT as AISTUDIO_PROJECT
from portfolio.courtly_content import PROJECT as COURTLY_PROJECT, TITLE as COURTLY_TITLE
from portfolio.personal_ai_content import PROJECT as PERSONAL_AI_PROJECT

PROJECTS = [
    ("Hui Wang's AI Assistant", "personal-ai-chatbot", "Conversational AI"),
    ("AceHandyMan — n8n Multi-Agent Workflow", "n8n-agent-workflow", "Workflow automation"),
    ("LangChain Agent Project", "langchain-agent", "AI agents"),
    ("The Fifth Signal — AI Media Campaign", "google-ai-studio-media", "Generative media"),
    ("Machine Learning Project (scikit-learn)", "machine-learning", "Machine learning"),
    (COURTLY_TITLE, "pickleball-league", "Web development"),
]

# Edit the dictionary for each project to publish its real content. Keys are
# Project field names (summary, business_problem, tools_used, key_features,
# role, challenges, lessons_learned, image, image_alt, links, etc.).
# image paths are relative to static/, e.g. images/projects/project.png.
PROJECT_CONTENT = {
    "personal-ai-chatbot": PERSONAL_AI_PROJECT,
    "n8n-agent-workflow": {'summary': 'An AI-assisted handyman service workflow that turns Google Form requests into service '
                'classifications, itemized quotes, proposed appointment options, and Gmail notifications.',
     'description': 'AceHandyMan connects Google Forms, Google Sheets, n8n, four OpenAI-powered agents, '
                    'JavaScript processing, and Gmail. The portfolio embeds the original form; processing '
                    'remains in the original n8n instance.',
     'business_problem': 'Repair requests arrive as free-form descriptions. Staff must identify a supported '
                         'service, look up current fees, calculate a quote, assess appointment preferences, and '
                         'communicate the next steps. AceHandyMan connects those tasks in one workflow with '
                         'manual-review branches.',
     'tools_used': 'Google Forms\n'
                   'Google Sheets\n'
                   'n8n\n'
                   'OpenAI (gpt-4o-mini)\n'
                   'JavaScript Code nodes\n'
                   'Structured Output Parsers\n'
                   'Gmail',
     'key_features': 'Natural-language intake matched against active catalog services.\n'
                     'Spreadsheet lookups for service, travel, and urgency fees.\n'
                     'JavaScript quote arithmetic and urgency-window checks.\n'
                     'Three proposed appointment options, not confirmed bookings.\n'
                     'Separate manual-review email branches for unclear requests and scheduling conflicts.',
     'role': 'I built the AceHandyMan multi-agent workflow for the MIS 4357 handyman project, connecting '
             'customer intake, pricing, scheduling, and email communication.',
     'challenges': 'The export contains overlapping instructions in the travel and urgency lookup tool '
                   'descriptions. Date parsing also depends on the n8n runtime timezone; the High and Medium '
                   'checks only test the latest allowed time, without rejecting past appointments. These are '
                   'review considerations, not claims of complete validation.',
     'lessons_learned': 'The architecture illustrates how language models can interpret requests and draft '
                        'responses while spreadsheet lookups supply prices and JavaScript performs arithmetic. '
                        'Structured outputs define the handoffs; manual review handles explicit intake and '
                        'scheduling flags.',
     'image': 'images/projects/acehandyman-workflow.png',
     'image_alt': 'Complete AceHandyMan n8n workflow: Google Sheets Trigger, four AI agents, spreadsheet tools, '
                  'Code nodes, decision branches, and Gmail outputs.',
     'links': [{'label': 'Open Service Request Form',
                'url': 'https://docs.google.com/forms/d/e/1FAIpQLSfVLTGwnUQvgRiJ-tUCWL1t-PkHLHzTZdqCCGx40xnyLiE5zw/viewform?usp=dialog'}],
     'is_placeholder': False},
    "langchain-agent": {'summary': 'A conversational LangChain job search agent that retrieves Adzuna listings, reviews matches, '
                'and can save selected jobs to Google Sheets.',
     'image': 'images/projects/langchain-job-search-cover.png',
     'image_alt': 'Conceptual LangChain Job Search Agent cover showing Search, Review, and Save as a connected workflow.',
     'description': 'Originally built as a terminal application, this project uses a Chat Agent and a separate '
                    'Google Sheets Agent. The portfolio reuses the search, match review, session batch, and '
                    'spreadsheet logic through an English web interface.',
     'business_problem': 'Job seekers must translate preferences into search filters, compare listings against '
                         'those preferences, and keep track of useful opportunities. This project combines '
                         'conversational requirements, provider-backed search results, model-assisted match '
                         'review, and optional spreadsheet saving.',
     'tools_used': 'Python\n'
                   'LangChain create_agent\n'
                   'LangGraph\n'
                   'OpenAI\n'
                   'Adzuna Jobs API\n'
                   'Google Sheets / gspread\n'
                   'Google OAuth\n'
                   'Django',
     'key_features': 'English and Chinese requests with English replies.\n'
                     'Conversation-aware searches and clarification.\n'
                     'Adzuna candidate retrieval and model-assisted match review.\n'
                     'Provider-backed cards with source links and salary prediction labels.\n'
                     'Explicit selection-based saving through a separate Sheets Agent.',
     'role': 'I built the original LangChain Job Search terminal project with two agents, search tools, '
             'match-review logic, and Google Sheets integration. This portfolio exposes the existing '
             'implementation through a web interface.',
     'challenges': 'Match review is a model judgment and can reject suitable listings or accept imperfect '
                   'matches. Provider descriptions may be truncated. Remote-work and visa requirements cannot be '
                   'reliably enforced by the supported filters. The web demo isolates visitor sessions, limits '
                   'candidates, and requires an explicit button action for spreadsheet writes. Google '
                   'authorization and API quotas must remain valid.',
     'lessons_learned': 'The architecture separates conversational planning from provider records and '
                        'spreadsheet operations. Structured filters and real tool receipts make results and '
                        'write status inspectable; the language model alone cannot establish that a listing is '
                        'current or a write succeeded.',
     'is_placeholder': False},
    "google-ai-studio-media": AISTUDIO_PROJECT,
    "machine-learning": {'summary': 'A scikit-learn KNN classifier that predicts game-rating categories from 32 binary features, '
                'with the original analysis preserved and a real prediction demo.',
     'description': 'The original MIS_4357_ML project trains a KNN classifier with k=10, evaluates it on the '
                    'supplied test CSV, and exports predictions and a confusion matrix. This page presents those '
                    'original results and lets visitors try the same modeling approach.',
     'business_problem': 'Game content can be represented by structured descriptors such as violence, language, '
                         'and suggestive themes. This course project explores whether those descriptors and a '
                         'console flag can classify games into the four rating categories provided in the '
                         'dataset.',
     'tools_used': 'Python\n'
                   'pandas\n'
                   'scikit-learn: KNeighborsClassifier, accuracy_score, confusion_matrix\n'
                   'matplotlib\n'
                   'seaborn\n'
                   'Excel prediction export\n'
                   'Django web demo',
     'key_features': 'Preserved original training and test datasets.\n'
                     'KNN classification with k=10 and the original 32 input columns.\n'
                     'Original prediction workbook and confusion matrix.\n'
                     'Real interactive binary-feature prediction.\n'
                     'Model cache and comparison with original saved predictions.',
     'role': 'I completed the original Python game-rating classification project, including data loading, KNN '
             'training, test predictions, accuracy evaluation, confusion-matrix visualization, and Excel output.',
     'challenges': 'The original dataset does not document the console code mapping. It also contains train/test '
                   'record overlap, so its reported score is not an independent estimate for entirely new games. '
                   'This portfolio preserves the original data and results and explains those limits rather than '
                   'changing the split.',
     'lessons_learned': 'The original workflow separates input features from the Target labels, trains on the '
                        'supplied training rows, and compares predictions with test labels. Accuracy and the '
                        'confusion matrix describe different aspects of performance. Reusing a cached model '
                        'makes interactive predictions possible without rerunning exports or retraining for '
                        'every visitor.',
     'image': 'images/projects/game-ratings-original-confusion-matrix.png',
     'image_alt': 'Original game ratings KNN confusion matrix, k=10, exported accuracy 80.60%.',
     'is_placeholder': False},
    "pickleball-league": COURTLY_PROJECT,
}

PROJECT_PLACEHOLDERS = {
    "summary": "[PLACEHOLDER: Replace with a one-sentence summary of your actual project.]",
    "description": "[PLACEHOLDER: Describe what you actually built and its context.]",
    "business_problem": "[PLACEHOLDER: Explain the real business problem and who it affects.]",
    "tools_used": "[PLACEHOLDER: List the tools you actually used, one per line.]",
    "key_features": "[PLACEHOLDER: List verified project features, one per line.]",
    "role": "[PLACEHOLDER: Explain your own contribution; distinguish it from teammates and AI tools.]",
    "challenges": "[PLACEHOLDER: Describe a challenge you actually encountered and how you addressed it.]",
    "lessons_learned": "[PLACEHOLDER: Add your own learning and reflection.]",
    "image": "", "image_alt": "", "links": [], "is_placeholder": True,
}

PROFILE_CONTENT = {
    "display_name": "Hui Wang",
    "headline": "Business problems. Practical technology.",
    "introduction": "I'm Hui Wang, a Management Information Systems student at Baylor University. "
                    "I explore how AI, data, and information systems can improve business workflows "
                    "and support better decisions. This portfolio brings together my work in AI agents, "
                    "workflow automation, machine learning, generative media, and Django web development.",
    "about": "Originally from Hangzhou, China, I'm studying Management Information Systems at Baylor "
             "University's Hankamer School of Business. I chose MIS because I'm interested in how "
             "technology and data connect to business decisions and everyday operations.\n\n"
             "During my project management internship at Zhejiang Guangju Construction Co., Ltd., "
             "I used Excel and Microsoft Project to help digitize construction records, track progress, "
             "and review material records. That experience showed me that useful systems depend on "
             "reliable data and workflows people can actually maintain.\n\n"
             "Through coursework and project work, I've explored business analytics, systems analysis, "
             "AI applications, and web development. I value practical solutions, clear communication, "
             "and checking whether a system meets the needs it was built to address.\n\n"
             "Outside academics, I enjoy traveling and experiencing different places and cultures. "
             "Studying abroad has helped me become more independent and comfortable working through uncertainty.",
    "learning_focus": "I'm continuing to develop my skills in business analytics, applied AI, and "
                      "information systems. My career interests include business analysis, technology "
                      "consulting, and digital transformation, particularly work that connects technical "
                      "teams with business decision-makers.",
    "portrait": "images/profile/hui-wang.jpg",
    "resume_introduction": "My background combines Management Information Systems coursework with practical "
                           "projects in AI, analytics, and web development, along with construction project "
                           "management internship experience. My resume provides a summary of my education, "
                           "technical skills, project work, and professional experience.\n\n"
                           "Baylor University, Hankamer School of Business\n"
                           "Bachelor of Business Administration in Management Information Systems\n"
                           "Expected graduation: May 2027",
    "resume": "documents/hui-wang-cv.pdf",
    "contact_introduction": "Email me or connect with me on LinkedIn to discuss my projects, business analytics, "
                            "or practical applications of AI and information systems.",
    "email": "hui_wang4@baylor.edu", "github_url": "",
    "linkedin_url": "https://www.linkedin.com/in/hui-wang2005/",
    "is_placeholder": False,
}

# Owner-approved project and academic experience. No proficiency rankings.
SKILLS = [
    {"name": "Python", "category": "Programming & Web Development",
     "description": "Applied Python to data processing, agent tools, and machine learning projects using pandas and scikit-learn.",
     "is_placeholder": False},
    {"name": "Django", "category": "Programming & Web Development",
     "description": "Worked with models, views, templates, forms, authentication, and access control in league-management and portfolio applications.",
     "is_placeholder": False},
    {"name": "Lua & Solar2D", "category": "Programming & Web Development",
     "description": "Practiced event-driven programming and interactive application logic through academic mobile and game development.",
     "is_placeholder": False},
    {"name": "LangChain", "category": "AI & Automation",
     "description": "Built a two-agent job search workflow connecting conversational requirements, Adzuna listings, match review, and Google Sheets.",
     "is_placeholder": False},
    {"name": "OpenAI Responses API & RAG", "category": "AI & Automation",
     "description": "Configured a personal knowledge base and connected File Search to a Django portfolio assistant with shared conversation history.",
     "is_placeholder": False},
    {"name": "n8n", "category": "AI & Automation",
     "description": "Connected customer intake, spreadsheet lookups, pricing logic, and email outputs in the AceHandyMan workflow.",
     "is_placeholder": False},
    {"name": "Generative Media & Prompt Design", "category": "AI & Automation",
     "description": "Generated most of the video material for The Fifth Signal using TapNow, CapCut, and Doubao, and contributed suggestions for revisions.",
     "is_placeholder": False},
    {"name": "SQL & Oracle Database", "category": "Data & Systems Analysis",
     "description": "Practiced relational database design, SQL, normalization, and validation against business requirements in an academic team project.",
     "is_placeholder": False},
    {"name": "Systems Analysis", "category": "Data & Systems Analysis",
     "description": "Developed requirements, process models, ER diagrams, CRUD analysis, and interface storyboards for the SPJST academic project.",
     "is_placeholder": False},
    {"name": "Tableau", "category": "Analytics & Business Tools",
     "description": "Built an interactive NYC Airbnb dashboard with geographic views, cross-view filtering, and a structured data story.",
     "is_placeholder": False},
    {"name": "Microsoft Excel & Project", "category": "Analytics & Business Tools",
     "description": "Used PivotTables, financial modeling, sensitivity analysis, and schedule tracking in coursework and a construction internship.",
     "is_placeholder": False},
]


class Command(BaseCommand):
    help = "Seed portfolio content. Default: preserve local edits. --sync: make seed data authoritative for deployment."

    def add_arguments(self, parser):
        parser.add_argument("--sync", action="store_true", help=(
            "Overwrite seeded content and remove projects/skills absent from seed definitions. Used by build.sh."
        ))

    @transaction.atomic
    def handle(self, *args, **options):
        # Preserve the original slot's identity when replacing the approved placeholder.
        if not Project.objects.filter(slug="pickleball-league").exists():
            Project.objects.filter(slug="campus-skillswap").update(slug="pickleball-league")
        sync = options["sync"]
        save_project = Project.objects.update_or_create if sync else Project.objects.get_or_create
        count = 0
        for order, (title, slug, category) in enumerate(PROJECTS, start=1):
            content = {
                **PROJECT_PLACEHOLDERS,
                "title": title, "category": category, "sort_order": order,
                "featured": slug in {"n8n-agent-workflow", "langchain-agent"}, **PROJECT_CONTENT[slug],
            }
            self.validate_seed(Project(slug=slug, **content))
            _, created = save_project(slug=slug, defaults=content)
            count += created
        self.validate_seed(PortfolioProfile(pk=1, **PROFILE_CONTENT))
        save_profile = PortfolioProfile.objects.update_or_create if sync else PortfolioProfile.objects.get_or_create
        save_profile(pk=1, defaults=PROFILE_CONTENT)
        if sync:
            Project.objects.exclude(slug__in=[slug for _, slug, _ in PROJECTS]).delete()
            Skill.objects.all().delete()
        for order, definition in enumerate(SKILLS, start=1):
            content = {"description": "", "sort_order": order, "is_placeholder": True, **definition}
            self.validate_seed(Skill(**content))
            Skill.objects.get_or_create(name=content["name"], category=content["category"], defaults=content)
        self.stdout.write(self.style.SUCCESS(
            f"Created {count} required projects. " + (
                "Projects, profile, and skills synchronized from seed definitions."
                if sync else "Existing local content preserved."
            )
        ))

    def validate_seed(self, instance):
        try:
            instance.full_clean(validate_unique=False)
        except ValidationError as error:
            raise CommandError(f"Invalid seed data for {instance}: {error}") from error
