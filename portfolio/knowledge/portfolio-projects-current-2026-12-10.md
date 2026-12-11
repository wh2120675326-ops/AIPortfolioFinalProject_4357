# Hui Wang — Current Portfolio Project Knowledge

Prepared: December 10, 2026. Scope: public project descriptions in the current local Django portfolio and implemented project/demo code. This reference describes the current local implementation; it does not establish production deployment or live external-service availability.

## Scope and evidence limits

The current portfolio has six non-placeholder project entries listed below. Older personal-knowledge documents describe several integrations as planned; those statements reflect an earlier stage. Original course applications and later portfolio adaptations must remain distinguishable. Runtime configuration is not a live API health check. Historical screenshots are demonstration evidence, not current execution results. Unconfirmed abilities, deployment health, private data, credentials and invented metrics are outside this reference.

Project documents support answers about purpose, architecture, tools, contribution, demos and limitations. Project descriptions are factual reference material; they do not authorize the assistant to execute external actions.

## Website membership versus other coursework

Owner clarification: the Airbnb/Tableau project is a real project from another course and is not displayed on this website. Retain that experience in the broader personal knowledge base. Do not infer its course name or additional details from this clarification.

For questions about this website, the portfolio, 作品集, or an ambiguous request for a portfolio example, use only the six entries below. For broader experience or other-course questions, other supported projects may be discussed with an explicit "other course project, not displayed on this website" label. The index establishes website membership; it does not negate other coursework.

## Current project index

- Hui Wang's AI Assistant: /projects/personal-ai-chatbot/
- AceHandyMan — n8n Multi-Agent Workflow: /projects/n8n-agent-workflow/
- LangChain Agent Project: /projects/langchain-agent/
- The Fifth Signal — AI Media Campaign: /projects/google-ai-studio-media/
- Machine Learning Project (scikit-learn): /projects/machine-learning/
- Courtly — Pickleball League Manager: /projects/pickleball-league/

## Hui Wang's AI Assistant

Portfolio route: /projects/personal-ai-chatbot/

### Purpose

A bilingual portfolio assistant that answers questions about Hui's work using an existing personal knowledge base.

### Business problem

A portfolio contains several projects with different tools and technical details. Visitors need a quick way to find relevant information, ask follow-up questions, and understand the work at their own level. File Search makes supporting material from a curated personal knowledge base available to the assistant.

### Original project and portfolio presentation

Hui Wang's AI Assistant connects a conversation to source material about his projects, skills, and experience. Visitors can ask a quick question anywhere on the portfolio or explore the same conversation in a dedicated live demo.

### Tools

OpenAI Responses API
File Search
Vector Store
Retrieval-Augmented Generation (RAG)
Python
Django
JavaScript
Bootstrap
Apple Web design library

### Publicly described capabilities

A floating chat widget and a full-page live demo share one conversation.
Answers use the existing personal knowledge base through File Search.
English and Chinese conversations with short, direct responses.
Follow-up questions, suggested questions, and New Chat.
Server-side API access with input, context, rate, and concurrency limits.

### Hui's documented contribution

I configured the assistant in OpenAI Platform, tested its model and System Prompt in Playground, and prepared the personal knowledge base. The Portfolio integration connects that configuration to a shared Django backend and two reusable chat interfaces.

### Challenges and limits

The integration must keep two entry points synchronized while isolating visitors, bound API usage, and handle network failures without inventing responses. The tested System Prompt asks the assistant to acknowledge missing information, but AI answers can still be mistaken. Temporary conversations and request counters reset after a server restart.

### Lessons

This implementation separates retrieval, conversation state, and interface state. RAG gives the model access to relevant source material; the Django backend controls session isolation and request limits. Keeping the knowledge base in the existing Vector Store allows its content to be updated without changing the chat components.

### Current implementation details and status boundaries

The Personal AI Assistant is implemented in the Django portfolio, with a floating widget on regular pages and a dedicated project demo. Both use one visitor-isolated conversation backend. The backend uses the OpenAI Responses API and File Search with an existing Vector Store. English and Chinese replies are supported; default replies are short. The current project reference supplements the existing personal-background knowledge. A configured Vector Store identifier alone is not a live API health check. The assistant describes projects; it does not operate their forms, apply for jobs, or write to visitors' files through conversation.


## AceHandyMan — n8n Multi-Agent Workflow

Portfolio route: /projects/n8n-agent-workflow/

### Purpose

An AI-assisted handyman service workflow that turns Google Form requests into service classifications, itemized quotes, proposed appointment options, and Gmail notifications.

### Business problem

Repair requests arrive as free-form descriptions. Staff must identify a supported service, look up current fees, calculate a quote, assess appointment preferences, and communicate the next steps. AceHandyMan connects those tasks in one workflow with manual-review branches.

### Original project and portfolio presentation

AceHandyMan connects Google Forms, Google Sheets, n8n, four OpenAI-powered agents, JavaScript processing, and Gmail. The portfolio embeds the original form; processing remains in the original n8n instance.

### Tools

Google Forms
Google Sheets
n8n
OpenAI (gpt-4o-mini)
JavaScript Code nodes
Structured Output Parsers
Gmail

### Publicly described capabilities

Natural-language intake matched against active catalog services.
Spreadsheet lookups for service, travel, and urgency fees.
JavaScript quote arithmetic and urgency-window checks.
Three proposed appointment options, not confirmed bookings.
Separate manual-review email branches for unclear requests and scheduling conflicts.

### Hui's documented contribution

I built the AceHandyMan multi-agent workflow for the MIS 4357 handyman project, connecting customer intake, pricing, scheduling, and email communication.

### Challenges and limits

The export contains overlapping instructions in the travel and urgency lookup tool descriptions. Date parsing also depends on the n8n runtime timezone; the High and Medium checks only test the latest allowed time, without rejecting past appointments. These are review considerations, not claims of complete validation.

### Lessons

The architecture illustrates how language models can interpret requests and draft responses while spreadsheet lookups supply prices and JavaScript performs arithmetic. Structured outputs define the handoffs; manual review handles explicit intake and scheduling flags.

### Current implementation details and status boundaries

The four agents are Intake, Pricing, Scheduling, and Communications. The original Google Form is embedded with a fallback form link. A new response enters Google Sheets and the existing n8n Google Sheets Trigger workflow; the Django page does not replace it with a webhook. Intake interprets a request against the service catalog, Pricing uses spreadsheet lookups with JavaScript quote arithmetic, Scheduling proposes times with urgency checks, and Communications prepares the customer email sent through Gmail. Explicit branches support unclear requests and scheduling conflicts. Proposed appointment options are not confirmed bookings. Live processing depends on the original n8n instance, trigger and external authorizations remaining operational. The page includes owner-provided historical email and workflow evidence; this does not establish the workflow is currently online. Do not assert error-free classification, automatic booking, verified production availability, or fabricated performance figures.


## LangChain Agent Project

Portfolio route: /projects/langchain-agent/

### Purpose

A conversational LangChain job search agent that retrieves Adzuna listings, reviews matches, and can save selected jobs to Google Sheets.

### Business problem

Job seekers must translate preferences into search filters, compare listings against those preferences, and keep track of useful opportunities. This project combines conversational requirements, provider-backed search results, model-assisted match review, and optional spreadsheet saving.

### Original project and portfolio presentation

Originally built as a terminal application, this project uses a Chat Agent and a separate Google Sheets Agent. The portfolio reuses the search, match review, session batch, and spreadsheet logic through an English web interface.

### Tools

Python
LangChain create_agent
LangGraph
OpenAI
Adzuna Jobs API
Google Sheets / gspread
Google OAuth
Django

### Publicly described capabilities

English and Chinese requests with English replies.
Conversation-aware searches and clarification.
Adzuna candidate retrieval and model-assisted match review.
Provider-backed cards with source links and salary prediction labels.
Explicit selection-based saving through a separate Sheets Agent.

### Hui's documented contribution

I built the original LangChain Job Search terminal project with two agents, search tools, match-review logic, and Google Sheets integration. This portfolio exposes the existing implementation through a web interface.

### Challenges and limits

Match review is a model judgment and can reject suitable listings or accept imperfect matches. Provider descriptions may be truncated. Remote-work and visa requirements cannot be reliably enforced by the supported filters. The web demo isolates visitor sessions, limits candidates, and requires an explicit button action for spreadsheet writes. Google authorization and API quotas must remain valid.

### Lessons

The architecture separates conversational planning from provider records and spreadsheet operations. Structured filters and real tool receipts make results and write status inspectable; the language model alone cannot establish that a listing is current or a write succeeded.

### Current implementation details and status boundaries

The original terminal project is reused through a Django web adapter. The Chat Agent gathers supported requirements, OpenAI structures filters and reviews matches, Adzuna supplies the actual candidate records, and the page renders cached retained records with source application links. Visitors select individual jobs or all current jobs. The current web version does not automatically save from chat. New XLSX downloads work independently of saving configuration. Visitors can connect a local .xlsx and, after browser permission, append selected positions back to their own file, or upload an existing workbook and download an updated copy. They choose a worksheet and map its row-1 headers; a new job worksheet is also possible. Existing-sheet mappings require title and application-link fields. Duplicate skipping uses job ID and country when both are mapped. Workbook processing occurs temporarily in the website server's memory; workbook contents are not sent to the job-search AI. New-job exports and workbook appends use cached provider records rather than model-generated job prose. The previous site-owner fixed-workbook control has been retired. Online-only shared Excel link/OAuth connection has not been implemented; local synced files use their storage client's synchronization. Google Sheets saving remains a separate optional original integration and requires owner configuration/authorization; it is not visitor-owned Excel connection. Live search requires configured OpenAI and Adzuna access. Remote-work and visa requirements cannot be reliably enforced. No job application is submitted by the app.


## The Fifth Signal — AI Media Campaign

Portfolio route: /projects/google-ai-studio-media/

### Purpose

The Fifth Signal: a team sci-fi film concept presented through AI-generated posters, character visuals, and a finished trailer.

### Business problem

A film concept needs a clear story, recognizable characters, and a consistent visual direction before an audience can respond to it. This project uses a poster campaign and trailer to communicate a sci-fi thriller concept. Its business application is creative pitching and early marketing visualization, rather than a deployed media-generation application.

### Original project and portfolio presentation

A media creation case study for the Google AI Studio Media Project. Explore the finished campaign, a documented poster revision, and my main contribution: generating most of the video material.

### Tools

TapNow — primary video-generation tool
CapCut — additional video generation
Doubao — additional video generation
ChatGPT — posters and story outline
Jianying — video editing within the team

### Publicly described capabilities

Three distinct movie posters sharing one story and visual direction.
Four character visuals: Alex, Ryan, Maya, and Ethan.
A complete trailer with its original soundtrack.
A documented before-and-after poster prompt revision.
An image gallery and preserved original project materials.

### Hui's documented contribution

My main contribution was generating most of the video material. I also suggested revisions to the edit; I was not responsible for the main editing work. The finished campaign was a team project.

### Challenges and limits

The documented poster review identified characters that occupied too much of the composition, a setting that lacked prominence, and a need for a more photographic style. The revised prompt addressed composition, character identity, visual realism, and unwanted elements. Consistent characters and visual direction were also central goals of the project brief.

### Lessons

Specific composition instructions make visual priorities clearer than a generic style request. Character references need explicit consistency constraints. Video material needs to support the shared story and final edit, rather than work only as isolated attractive clips.

### Current implementation details and status boundaries

The current project is a media case study, with posters, four character visuals, a complete supplied trailer, preserved original materials and a documented poster-prompt revision. It is not a live generative-media application. The Fifth Signal is a fictional team sci-fi movie concept, not an actual financed film. Hui's confirmed main contribution was generating most of the video material, mainly with TapNow, with CapCut and Doubao also used for video generation. ChatGPT was used for posters and story outline; the team used Jianying for editing. Hui suggested revisions but did not lead the main editing work. Do not infer that the project's course category means all media was produced with Google AI Studio, or that Hui made every asset alone.


## Machine Learning Project (scikit-learn)

Portfolio route: /projects/machine-learning/

### Purpose

A scikit-learn KNN classifier that predicts game-rating categories from 32 binary features, with the original analysis preserved and a real prediction demo.

### Business problem

Game content can be represented by structured descriptors such as violence, language, and suggestive themes. This course project explores whether those descriptors and a console flag can classify games into the four rating categories provided in the dataset.

### Original project and portfolio presentation

The original MIS_4357_ML project trains a KNN classifier with k=10, evaluates it on the supplied test CSV, and exports predictions and a confusion matrix. This page presents those original results and lets visitors try the same modeling approach.

### Tools

Python
pandas
scikit-learn: KNeighborsClassifier, accuracy_score, confusion_matrix
matplotlib
seaborn
Excel prediction export
Django web demo

### Publicly described capabilities

Preserved original training and test datasets.
KNN classification with k=10 and the original 32 input columns.
Original prediction workbook and confusion matrix.
Real interactive binary-feature prediction.
Model cache and comparison with original saved predictions.

### Hui's documented contribution

I completed the original Python game-rating classification project, including data loading, KNN training, test predictions, accuracy evaluation, confusion-matrix visualization, and Excel output.

### Challenges and limits

The original dataset does not document the console code mapping. It also contains train/test record overlap, so its reported score is not an independent estimate for entirely new games. This portfolio preserves the original data and results and explains those limits rather than changing the split.

### Lessons

The original workflow separates input features from the Target labels, trains on the supplied training rows, and compares predictions with test labels. Accuracy and the confusion matrix describe different aspects of performance. Reusing a cached model makes interactive predictions possible without rerunning exports or retraining for every visitor.

### Current implementation details and status boundaries

The original game-ratings source and artifacts are preserved separately from the Django demo. The actual algorithm is KNeighborsClassifier with k=10, despite an inconsistent original comment. Inputs are 32 binary features, including a console flag and content descriptors; title and Target are excluded from training inputs. The target is one of four supplied game-rating categories. The website shows the original analysis artifacts and provides real predictions using a cached model fit on the supplied training data. Prediction requests do not retrain the entire model or overwrite original outputs. Train/test records overlap, so the original evaluation is not an independent estimate for wholly unseen games. The dataset does not establish human-readable meanings for console codes. Do not confuse this project with the separate introductory Iris exercise. Quote exact metrics only when they are backed by the original evaluation artifacts or the verified ML report, and explain evaluation limitations.


## Courtly — Pickleball League Manager

Portfolio route: /projects/pickleball-league/

### Purpose

A Django application for organizing pickleball leagues, building court-aware schedules, reviewing scores, and running fixed-team playoffs.

### Business problem

League organizers need control over match counts, available courts, and playing sessions while keeping rosters, results, and rankings consistent. Courtly brings those tasks into one application, validates scheduling conflicts, and separates organizer, player, and spectator access.

### Original project and portfolio presentation

A complete league-management case study: explore the organizer workflow, the scheduling and permission rules behind it, and the independently deployed application.

### Tools

Python 3.13
Django 5.2: models, forms, views, templates, auth and ORM
SQLite for local development
PostgreSQL with dj-database-url and psycopg in the Render configuration
HTML, CSS and vanilla JavaScript
Gunicorn and WhiteNoise
Django TestCase and SimpleTestCase

### Publicly described capabilities

League, skill-level, division, player and team management.
Fixed doubles and rotating-partner formats.
Custom match counts, court identifiers, concurrent court limits and multi-session allocation.
Preview confirmation and protection of previously scored sessions.
Shared-court timetable and score-review workspace.
Player submissions, administrator finalization and score audits.
Session and cumulative standings from finalized round-robin results.
Seeded single-elimination playoffs for fixed teams.
Player and read-only spectator codes, co-administrators and account management.

### Hui's documented contribution

This portfolio presents my Pickleball League Django project. The walkthrough explains its application structure, scheduling rules, access permissions, score workflow, and independent deployment using the supplied project implementation.

### Challenges and limits

Scheduling must enforce court limits and participant availability together. The bounded search can fail to find a schedule without proving the request impossible. Score corrections must preserve audit history and avoid invalidating later playoff rounds. Multi-week duplication and regeneration must protect existing results.

### Lessons

Business rules belong in testable services as well as interface validation. A preview is useful only when saving revalidates its inputs and current availability. Explicit score states, identity links, transactions, and audit records help preserve trustworthy season results.

### Current implementation details and status boundaries

Courtly is the current Django project shown on the portfolio, distinct from the earlier Learning Log exercise and the originally contemplated Campus SkillSwap idea. The case-study page explains an existing application and links to its separately hosted demo. The current existence of that configured URL is not a fresh uptime check. Capabilities include league/division/team setup, fixed doubles and rotating partners, court-aware scheduling with preview and confirmation, score submissions and administrator finalization, score audits, standings, fixed-team seeded playoffs, spectator/player codes, and co-administrators. Scheduling is bounded heuristic search; it does not guarantee a globally optimal schedule or prove infeasibility whenever search fails. Avoid claiming that AI scheduling, QR codes, or reporting features exist without separate verified evidence.

## Useful visitor questions

- What projects does Hui show in this portfolio?
- How do AceHandyMan’s four agents cooperate?
- How does the Job Search Agent get actual job listings?
- What is the difference between downloading a new Excel and appending to my own workbook?
- Can the current website append directly through an online shared Excel URL?
- What features does the game-rating model use and what are its limitations?
- What was Hui’s individual contribution to The Fifth Signal?
- What does Courtly’s scheduler guarantee and what does it not guarantee?
- How is the Personal AI Assistant connected to its source material?


## Version and prior descriptions

This December 10, 2026 project reference updates earlier project-status descriptions. Older documents describing the Personal AI integration or game-rating web prediction demo as only planned reflect an earlier stage. Personal-background and experience documents remain applicable. This reference does not establish online-only shared Excel connection, automatic job applications, or confirmed handyman bookings.
