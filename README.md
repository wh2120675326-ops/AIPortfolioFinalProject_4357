# AI Portfolio Website

依据根目录 `PROJECT_REQUIREMENTS.md` 实现的课程作品集。Django 5.2 LTS + SQLite；已集成项目按提供的原始材料展示；仍标注 PLACEHOLDER 的个人资料或项目内容需要本人补充。线上内容来自种子命令，截图、照片和 PDF 来自 static，admin 仅供本地编辑使用。

2026-12-10：Home、About、Skills、Resume 和 Contact 已采用本人确认的英文文案。
种子包含 Hui Wang 的个人介绍、11 项技能及 LinkedIn；预计毕业时间为 May 2027，
不展示 GPA。About 使用本人提供的原始照片；Resume 提供实际 PDF 生成的清晰预览、
桌面完整页面预览、PDF 下载按钮和新标签页阅读入口，移动端保留预览和 PDF 链接。
Contact 使用 hui_wang4@baylor.edu 和已有 LinkedIn，GitHub 仍隐藏。
网站 CV 是原 Word 的公开副本：移除 GPA 和手机号，改用 Baylor 邮箱，并调整标题间距
避免语言技能一行单独溢出到第二页。原 Word 和照片未修改。公开文件为
`static/documents/hui-wang-cv.pdf`，其预览为同目录、同名的 `.png`；将来更新 CV 时
需同时更新两者，无需上传到 media 或更改核心代码。照片位于
`static/images/profile/hui-wang.jpg`。这些文件由现有 WhiteNoise 静态文件流程部署。

## 本地运行

在项目根目录执行（首次使用）：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_portfolio
python manage.py createsuperuser
python manage.py runserver
```

打开 <http://127.0.0.1:8000/>，后台 <http://127.0.0.1:8000/admin/>。
再次运行只需激活虚拟环境并启动服务器。管理员用户名和密码由你通过 `createsuperuser` 自己设置；项目不附带默认账号或密码。

本地默认 `seed_portfolio` 仅创建缺失的项目、个人资料和已定义技能，不覆盖已有记录，不创建管理员。真实项目的 slug 修改后，请勿再次运行该命令，除非希望补回原 slug 对应的必选项目。Skills 初始为空，避免假定个人技能。

构建使用 `seed_portfolio --sync`：更新种子中的所有项目/个人资料，删除种子未定义的项目，并按 `SKILLS` 重建技能。该模式以代码为准，会覆盖数据库中的相应编辑；因此 `build.sh` 用于 Render 构建或隔离测试，不用于保留本地 admin 草稿。

## 本地编辑与线上发布

1. 本地 admin 的 **Portfolio profiles** 编辑姓名、首页介绍、About、学习方向、简历介绍、联系方式。照片与简历字段现在填写 static 相对路径，不接受上传。
2. 在 **Projects** 编辑现有五个项目。工具和功能每行一条；截图字段填写 static 相对路径，并填写图片替代文本。
3. `links` 是 JSON 列表，例如 `[{"label": "GitHub", "url": "https://github.com/your-account/your-project"}]`。没有链接时保持 `[]`，不需要填写示例链接。
4. 在 **Skills** 添加真实技能、类别和使用实例，不使用编造的熟练度百分比。
5. 每条内容确认全部换成真实资料后，才取消它的 **Is placeholder** 勾选。全部资料完成后，全站草稿提示自动消失。勾选状态不会自动判断文案真实性。
6. **要发布的文案必须写进 `portfolio/management/commands/seed_portfolio.py`**：`PROJECTS` 管标题/slug/分类，`PROJECT_CONTENT` 按 slug 填写各项目字段，`PROFILE_CONTENT` 填个人资料，`SKILLS` 填技能。真实内容完成后，也要在种子中将对应的 `is_placeholder` 设置为 `False`。本地 admin 修改不会自动导出到种子。
7. 提交种子命令及实际 static 文件，再重新部署。云端没有 admin 路由，也不创建管理员账号。

项目的 `featured` 控制首页展示，`sort_order` 控制顺序。图片、简历路径留空时显示待填写状态，不生成虚假下载链接。Contact 使用邮箱、GitHub、LinkedIn 入口，没有邮件发送或数据收集表单。

## 截图、照片与 PDF

将真实文件放入以下目录并提交 Git：

```text
static/images/projects/       项目截图，如 project.png
static/images/profile/        照片，如 portrait.jpg
static/documents/             简历，如 resume.pdf
```

对应字段填 `images/projects/project.png`、`images/profile/portrait.jpg`、`documents/resume.pdf`，**不带开头的 `/` 或 `static/`**。模板通过 `{% static project.image %}` 等引用；WhiteNoise 提供随代码构建的哈希静态文件。种子命令及本地 admin 会校验路径、文件类型与文件是否存在，文件缺失会阻止构建，而不是发布坏链接。

种子中的路径目前留空，等待你提供真实截图和 PDF。没有生成虚假项目截图或简历。

## 作业要求对应

| 页面 | 地址 |
|---|---|
| Home | `/` |
| Projects | `/projects/`（支持 GET 类别筛选） |
| Individual project | `/projects/<slug>/`，五个项目各有独立详情页 |
| About | `/about/` |
| Skills | `/skills/` |
| Resume | `/resume/` |
| Contact | `/contact/` |
| Django admin | 仅本地 `/admin/`（Django 自带 auth，只有 staff 可访问）；生产环境返回 404 |

| 详情页的十部分 | Project 字段 |
|---|---|
| Project Title | `title` |
| One-Sentence Summary | `summary` |
| Business Problem | `business_problem` |
| Tools Used | `tools_used` |
| Key Features | `key_features` |
| Your Role / Contribution | `role` |
| Biggest Challenge | `challenges` |
| What You Learned | `lessons_learned` |
| Screenshot or Visual | `image`（另有 `image_alt`） |
| GitHub or Demo Link | `links` |

其他模型：`Skill` 管理技能；单条 `PortfolioProfile` 管理个人资料、简历和联系方式。项目另外保留 `description`、`category`、`slug`、排序及首页推荐字段。

五个种子项目：n8n Agent Workflow Project、LangChain Agent Project、Google AI Studio Media Project、Machine Learning Project (scikit-learn)、Courtly — Pickleball League Manager（已确认替代 Campus SkillSwap）。

## 目录与设计

```text
config/                         配置、主路由、WSGI / ASGI
portfolio/                      模型、admin、视图、路由、测试、迁移
  management/commands/seed_portfolio.py
templates/                      base、公共导航/页脚、七类页面
static/vendor/bootstrap/        Bootstrap 5.3.8 CSS、source map、MIT license
static/vendor/apple-web/        从技能 library 原样复制的 CSS/JS
static/css/site.css             作品集适配与覆盖
static/js/site.js               移动菜单键盘行为
static/images/                  项目截图、照片
static/documents/               简历 PDF
requirements.txt                已验证的精确依赖版本
build.sh / start.sh / render.yaml
```

样式加载顺序：Bootstrap → apple-web → site.css。Bootstrap 提供栅格、响应式骨架和筛选表单；apple-web 提供黑白灰、字阶字距、间距、蓝色动作链接、圆角和毛玻璃导航参数。apple-design 用于即时按压反馈、不中断输入及减少动态效果支持；没有额外加入拖拽、弹跳或装饰性循环动画。apple-web 库保持原样，调整写在 site.css。系统字体优先，库自带的 Inter Google Fonts 请求失败时仍能使用系统字体。

## 验证

```bash
source .venv/bin/activate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py collectstatic --noinput
```

测试使用独立的临时数据库与 static 测试目录，不会向你的 SQLite 写入测试账号或经历。覆盖必选页面/十部分、本地种子保留编辑、同步模式更新与清理、静态路径及缺失文件校验、类别筛选、admin 权限与编辑、占位提示和链接校验。

实际浏览器验证结果在本地忽略提交的 `artifacts/` 下，包括截图和报告。模拟窗口不等同于真机测试。

原页面布局已在 1440 / 1068 / 734 / 375px 下验证。此轮存储/部署修改后重新运行功能测试及隔离构建与 Gunicorn 验证，报告保存在 `artifacts/static-seed-*`。尚未验证真实 Render 环境。

## Render 免费版部署准备（SQLite + 种子数据）

**这些文件已准备好，但尚未推送仓库、创建 Render 服务或部署。**

`render.yaml` 使用 `plan: free`，不声明磁盘、不创建外部数据库。SQLite 在构建时生成；线上作品集只读，以代码中的种子内容为准。截图与 PDF 随 static 一起构建部署。

官方参考：[Render 免费实例与文件系统限制](https://render.com/docs/free)、[构建与部署](https://render.com/docs/deploys)、[Django 生产检查](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)。免费实例运行时写入的 SQLite 修改会在重启、重新部署或休眠后丢失；这里不依赖这些运行时修改。

手动创建 Web Service 时，设置如下：

| 配置 | 值 |
|---|---|
| Runtime | Python |
| Python version | `3.13.17` |
| Build command | `bash build.sh` |
| Start command | `bash start.sh` |
| Health check | `/` |
| Service plan | Free |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | 新生成的私密随机密钥（不要提交 Git） |

`render.yaml` 包含同样的设置，密钥由 Render 生成。`ALLOWED_HOSTS` 自动加入 Render 提供的 `RENDER_EXTERNAL_HOSTNAME`。如绑定自定义域名，在 `DJANGO_ALLOWED_HOSTS` 加入域名，并在 `DJANGO_CSRF_TRUSTED_ORIGINS` 填入对应的 `https://域名`（多个值用逗号分隔）。

`build.sh` 按顺序执行：安装依赖 → `migrate --noinput` → `seed_portfolio --sync` → `collectstatic --noinput`。SQLite 保存在项目目录 `db.sqlite3`，与构建产物一起部署，不提交本地数据库。`start.sh` 只启动 Gunicorn（1 worker / 4 threads）。

WhiteNoise 负责所有 static 文件，包括截图、照片和 PDF，不再使用 media 或 `public_media` 路由。生产环境关闭 admin 路由及页脚入口。PDF 使用静态下载链接。

云端不需要执行 `createsuperuser`。本地 admin 草稿和账号不会发布；要上线的内容必须写入种子命令。本地 `db.sqlite3`、`.local-secret-key` 均不提交 Git。后续改文案、图片路径或简历时，修改种子命令及 static 文件后重新部署。

设置从进程环境读取，**不会自动加载 `.env`**；`.env.example` 仅说明可用变量。生产环境缺少 `DJANGO_SECRET_KEY` 会拒绝启动。正式展示前，提交项仍需提供 GitHub 仓库地址和 Render 实际部署地址。

## AceHandyMan project integration

`/projects/n8n-agent-workflow/` uses its own English detail partial,
`templates/portfolio/acehandyman_detail.html`. It embeds the original Google Form
(with an English interface language hint), links to the public form as a fallback,
and shows the full workflow image with a link to the original image size.
The portfolio does not receive submissions, add a webhook, or run n8n.
Keep the original n8n instance active with its Google Sheets row-added trigger,
valid credentials, and API credits for live demonstrations. Form submission alone
does not verify workflow completion. No request was submitted during integration.

The public export at `static/downloads/acehandyman-sanitized.json` is an inactive
reference copy, served as an attachment by `/projects/n8n-agent-workflow/download/`.
It retains 26 nodes and the original connections, but removes credential references,
webhook IDs, instance metadata, private emails, spreadsheet IDs/URLs, and personal
parser examples. It requires reconfiguration before import/use. Never replace it
with an unreviewed original export. To regenerate a separate public copy:

```bash
python3 scripts/sanitize_acehandyman.py /path/to/private-export.json static/downloads/acehandyman-sanitized.json
```

Only the n8n project record was updated locally; the seed definitions preserve its
content for deployment. Other project records and the source workflow were left
untouched. The supplied assignment defines expected tests, not verified run results.
Historical output screenshots were subsequently supplied and are now displayed in the demo.

### Historical demo evidence

`portfolio/acehandyman_demo.py` transcribes eight supplied email screenshots and
three request/intake screenshots. `acehandyman_results.html` displays the records
as native expandable disclosures, without running or sending anything. Totals and
appointment strings reflect the screenshots; the $250 faucet output is not claimed
as proof of the full price-change test. December 5 scheduling is explicitly qualified
because email/run linkage is unavailable. Raw screenshots must not be added to
static: they contain private contact data. The `demo_screenshots_available` context
flag is enabled for this project after review of all 11 sanitized copies.
The originals remain outside the repository. Eight email screenshots have their
recipient headers cropped; the request, input, and output screenshots have solid
redactions over email, phone, and street-address values. The copies contain no
source metadata. `scripts/prepare_acehandyman_evidence.py` records the reviewed
redaction coordinates and preserves the original files; Pillow is a development
utility for preparing assets, not a deployed Django dependency.

## LangChain Job Search web integration

Open `/projects/langchain-agent/`. The English chat reuses the original two-agent
project through `portfolio/integrations/job_search/`; the original
`Langchain_Job_Search/` folder is ignored by the outer repository and remains
unchanged. Do not force-add its nested Git history, virtual environment, or
credentials. Project text is published through the existing seed definitions.

The Chat Agent's web tool list contains only search. Search is enforced as preview
in Python even if the model requests automatic saving, and limited to one search
per message / five candidates. Cards come from the provider-backed session cache,
never from model prose. Job data and replies render as text, and source links are
restricted to HTTPS. The original parser, Adzuna pagination, match review,
structured output, and source-link behavior remain in use.

The Save Selected Jobs button sends only the cached batch ID and positions.
A separate authorization scope lets the Sheets Agent append exactly that selection
once per operation. Existing `(job_id, country)` deduplication, header checks, RAW
writes, and actual tool receipts remain authoritative. Chat cannot save, inspect,
reconfigure or delete Google data. Do not automatically retry an uncertain write.

### Local credentials and real-service testing

In DEBUG mode, `JOB_SEARCH_LOAD_LOCAL_ENV=true` loads the original ignored
`Langchain_Job_Search/.env` once, without overriding exported environment variables.
Original relative credential paths are resolved against that project folder.
A page load checks only whether configuration exists; it does not call OpenAI,
Adzuna, or Google. Submitting a search incurs actual provider calls and charges.
The integration was verified with offline mocks; no live paid API request or
Google Sheets write was performed during implementation.

Search requires `OPENAI_API_KEY`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`; `OPENAI_MODEL`
and `DEFAULT_COUNTRY` retain the original settings. Do not enter secrets into chat
or browser forms. In deployment, configure these as secret environment variables;
DEBUG is false and the local .env is not loaded. The shared portfolio .env example
is documentation, not an automatically loaded configuration file.

Saving is disabled by default (`JOB_SEARCH_SAVE_ENABLED=false`) until the owner
confirms the target demonstration worksheet and authorizes its use. To enable it,
configure `GOOGLE_SHEET_ID`, numeric `GOOGLE_WORKSHEET_GID`, and absolute paths in
`GOOGLE_OAUTH_CLIENT_FILE` / `GOOGLE_OAUTH_TOKEN_FILE` to server Secret Files,
then set `JOB_SEARCH_SAVE_ENABLED=true` and restart. Use a dedicated demo tab with
the original 16-column schema (or an empty tab); existing rows are never cleared.
The owner must enable Sheets API and authorize the selected Google account using
the unchanged original CLI, which can open the local browser. Deploy the authorized
client/token files privately. Search works without Google credentials.

The runtime never opens a login browser. A valid refresh token is refreshed when
needed; revoked/expired authorization produces an unavailable-save message.
Token refresh uses a private temporary 0600 copy, never the original token file or
a read-only Secret File. A server restart reloads the configured token source.
If Google rotates/invalidates its refresh token, the owner must renew and update
the deployed secret; ephemeral runtime files are not persistent credential storage.

### Session and deployment bounds

Use the existing **one Gunicorn worker with four threads**. An opaque signed,
HttpOnly cookie identifies a server-side session; conversation/history/results
are never stored in the browser cookie or the seeded SQLite database. Sessions
expire after 30 minutes of inactivity and are lost on server restart. Up to 64
sessions and 12 chat turns per session are retained. There is one active background
operation per process, no unbounded queue, a 3-second per-session cooldown, and
provider timeouts. The 240-second deadline is cooperative between stages, not
forceful cancellation of an HTTP request already in flight. Frontend polling
recovers status without automatically resubmitting searches or saves.

This is a bounded single-process classroom demo, not a durable job queue. Do not
increase worker count or run multiple instances without moving state/tasks/locks
to shared infrastructure. Restart/deploy can interrupt an in-flight operation;
if saving was in progress, inspect the sheet before retrying. Existing deduplication
helps prevent repeat appends but is not a distributed transaction guarantee.

The combined dependency lock keeps Portfolio's `packaging==26.4` and the original
job project's other pinned versions. Validate with `python -m pip check` and
`python manage.py test`. Offline tests cover preview enforcement, exact selection
saves, stale batches, session isolation, CSRF, invalid input, failure redaction,
capacity limits, and original workflow regressions. Mock records are confined to
tests and are not exposed as demonstration job results on the actual page.

## Game ratings ML: original version and interactive demo

`/projects/machine-learning/` introduces the **original** MIS_4357_ML project.
The original folder is never imported or executed by Django: its top-level script
would retrain, overwrite exports, and open a plot window. It remains unchanged.
A byte-for-byte snapshot of the six project files (script, three CSVs, PNG, XLSX)
is in `portfolio/ml_original/`, with SHA-256 digests in `manifest.json`. Virtual
environments, caches, and unrelated files are excluded. The original-project ZIP
contains those same six files plus the manifest. The static confusion-matrix image
is also an unchanged copy. Never overwrite this snapshot to refresh demo results.

The primary page figures come from the preserved workbook aligned with the test
CSV: 403/500 correct (80.60%), 97 errors, 32 features, 1,895 training rows. They are
original-version results, not prediction confidence. The original split contains
21 distinct complete records shared across train/test and three duplicate test
rows; this is documented without changing the original split. Console encoding
and source provenance are not supplied, and no platform meanings are invented.
The source typo `strong_janguage` and target abbreviation `ET` remain unchanged.

`portfolio/ml_service.py` reads k=10 from the original script AST without executing
it, retains original CSV order, excludes title/Target from input, and applies
KNeighborsClassifier(n_neighbors=k) without new scaling, cleaning, tuning, or data
splitting. A process lock initializes the model once; later requests reuse it.
It fits **only** training rows. Initialization also evaluates the original test
rows and compares every prediction against the original workbook. The current
locked environment (scikit-learn 1.9.1) reproduced all 500 saved predictions and
its confusion matrix. The reproduction report is separate from the original
introduction and is displayed after a real prediction. If it differs in another
environment, the original report stays unchanged and the demo reports the gap.

The prediction form sends all 32 named features as strict integer 0/1 values.
The primary flow loads an original test example and fills its console code
automatically. The raw console selector is inside a collapsed Advanced inputs
section; the platform meanings of 0 and 1 remain unverified. No default code is
guessed. A missing code prompts visitors to load a test example or explicitly use
the advanced input. Changing inputs removes the original-test comparison; reset
clears the code and closes the advanced section.
Unexpected or missing features, booleans, floats, and invalid sample indices are
rejected. The server orders columns by the original training schema. Sample GETs
return original test features without their target; sample-label comparisons are
returned only after prediction and only if the submitted vector is unchanged.
Modifying a loaded example turns it into a custom vector. Game titles are labels,
not model inputs. The form includes Loading, reset, error handling, and CSRF.
No API keys, external services, uploads, or result persistence are required.

The model is cached per process and is rebuilt on the first prediction after a
restart. Page loads and sample loads do not train it. Predict requests are locally
serialized and native ML thread use is bounded. Dependencies are pinned alongside
existing dependencies; matplotlib/seaborn/openpyxl also support reproducing the
original standalone analysis in a separate working copy. Deployment still uses
`build.sh` / WhiteNoise and the existing worker setup; no migration is needed.

Offline checks: `python manage.py test` exercises actual KNN predictions,
500-row parity, training-only fit, concurrent cache initialization, feature order,
input validation, artifact hashes, downloads, and CSRF. Tests do not overwrite the
original results. The original source directory is optional in deployment because
the preserved runtime snapshot is sufficient.

## The Fifth Signal: AI media campaign

`/projects/google-ai-studio-media/` presents the Google AI Studio Media Project
as a team media-creation case study, with an English interface. The page includes
three posters, four character visuals, the complete 50.6-second trailer with its
existing soundtrack, an original before/after poster revision, a creative-stage
walkthrough, tool roles, individual contribution, and original-material downloads.
There is no live generation service or new Gemini API dependency.

Confirmed attribution: the portfolio owner generated most of the video material
and suggested revisions to the edit, rather than carrying out the main editing.
TapNow was the primary video-generation tool. CapCut and Doubao were also used for
video generation; ChatGPT was used for posters and story outlines, and the team
used Jianying for editing. No model names or versions are inferred from these
product names.

The two original prompt texts are transcribed from `AIStudio/Example 1.docx` and
paired with its actual before/after images. The separate trailer-opening example
is visibly labeled **Reconstructed Prompt Example** and is not a historical
production record. Character cards use the clearly documented character names
and roles; they do not infer which teammate played which character. The brief's
ambiguous cross-reference inside Maya's paragraph is not repeated as a new fact.

### Original files and prepared assets

- `AIStudio/` remains unchanged: the three original DOCX documents and original MOV.
- `portfolio/aistudio_manifest.json` records the four originals' SHA-256 hashes,
  the eight distinct embedded images and their exact document members, and the
  playback MP4 hash, duration and codecs.
- `static/images/projects/aistudio/` contains eight byte-for-byte extracted images
  plus a trailer poster frame. The revised prompt result is the hero poster, so
  it is reused rather than presented as a separate ninth artwork.
- `static/videos/aistudio/the-fifth-signal.mp4` is a full-length H.264 playback copy
  of the HEVC original, retaining the original AAC audio packets. It is not a new
  generated or shortened edit. No independent audio player or audio asset is added.
- `static/downloads/aistudio-originals.zip` includes all four unmodified original
  files (including the full MOV) and the manifest.

Prepared images, MP4 and ZIP must be committed alongside the code so Render's
normal `collectstatic` step includes them. Do not rely on a local `staticfiles/`
folder or runtime uploads. Template paths use `{% static %}` and production
WhiteNoise supplies hashed URLs. A local production check also verifies byte-range
video requests, needed for seeking, and the ZIP download. Actual Render hosting
must still be checked after deployment.

To deliberately rebuild the assets after reviewing source changes, run locally:

```bash
python scripts/prepare_aistudio_assets.py
```

This preparation script needs `ffmpeg` and `ffprobe`; Render does not run it and
needs neither binary. It does not modify original documents or invoke AI tools.
To change English page copy, use `portfolio/aistudio_content.py`. It supplies the
project's seed dictionary and read-only gallery/prompt content. The existing
`seed_portfolio --sync` build step publishes that metadata. A targeted local
update was used for this integration to preserve other admin drafts and profiles.

### Validation

```bash
python manage.py test portfolio.test_aistudio
python manage.py test
python manage.py collectstatic --noinput
```

Tests check all original/archive hashes, exact embedded images, original prompt
text, truthful attribution, reconstructed-example labeling, the player/gallery
markup, and isolation from other project pages. Browser checks cover image
loading and zoom, Escape/focus handling, native video playback and seeking,
responsive widths, production hashed assets and Range requests. Native image
links and video controls remain usable without gallery JavaScript.

## Courtly: independent Pickleball League project

The approved Django-project replacement is **Courtly — Pickleball League Manager**.
The case-study URL is `/projects/pickleball-league/`; the former
`/projects/campus-skillswap/` URL permanently redirects there. The original
`PROJECT_REQUIREMENTS.md` remains the unedited assignment source. The project list,
seed data, title, introduction and live-demo link now describe the actual league
application rather than a skill-exchange platform.

The English case study provides Project Overview, Problem & Solution, Key Features,
Technologies Used, System Architecture, Development Process, Key Code Snippets,
Challenges & Lessons Learned, and Screenshots. Business summaries remain visible;
source excerpts and data relationships can be expanded during technical questions.
The Launch Live Demo links open the existing application in a new tab:
<https://pickleball-league-m1n2.onrender.com/>. League management requires an account;
the original app also has its separate spectator-code viewing path.

The original `PickleBall League/` folder is read-only source material and excluded
from the Portfolio Git repository. It contains its own project, environment and
local data. It is not imported, run, migrated, merged, archived or redeployed by the
Portfolio. No private local credentials or database files are included in the case
study. The original application remains responsible for all league operations.

Source-backed presentation data lives in `portfolio/courtly_content.py`. Selected
code excerpts, their original line numbers, source hashes and four screenshot
hashes live in `portfolio/courtly_evidence.json`. The screenshots are byte-for-byte
copies of the original local demo captures, not new captures of current live data.
They are committed under `static/images/projects/courtly/` and served through the
existing static-file build. Captions distinguish the screenshots from the live app.

To deliberately refresh these selected assets after reviewing source changes:

```bash
python scripts/prepare_courtly_evidence.py
```

This script reads an allowlist of source files and copies four existing screenshots.
It does not execute Django from the original project or read its credential files.
Render uses the already prepared assets and does not need the original folder.
`seed_portfolio` renames the former placeholder's slug when the Courtly row does not
yet exist, preserving its database identity. Its normal local mode still preserves
existing content; deployment's `--sync` mode publishes the Courtly dictionary.
This integration updated only that row locally, leaving other drafts intact.

Features and limits follow the actual source: fixed doubles, rotating partners,
repeat matchups, court constraints, weekly sessions, signed preview confirmation,
finalized-only standings, score audits, fixed-team single-elimination playoffs,
and role-based access. The scheduler uses bounded heuristic search; it does not
claim globally optimal schedules. AI setup, QR codes and expanded reporting are
future options, not implemented features. SQLite is the original local database;
PostgreSQL is required by its Render configuration, separate from the Portfolio's
own seeded SQLite database.

Validation includes the Portfolio test suite, exact screenshot/source comparisons,
legacy-link redirection, native disclosure/gallery behavior, responsive layouts,
and production static-file access. Original-project integrity is checked separately
against a before/after hash inventory. The original league test suite is not rerun
as part of the Portfolio integration; source coverage is described without claiming
new original-project test results or verifying all authenticated live workflows.

Courtly integration verification: 93 Portfolio tests passed. Browser checks at 1440,
1068, 734 and 375px loaded all screenshots without page overflow, including expanded
code disclosures. Production-mode hashed assets, old-URL redirection, screenshot
zoom/keyboard focus, no-JavaScript fallbacks and live-demo new-tab navigation passed.
The external demo reached its login page; authenticated production workflows were
not exercised. A before/after inventory confirmed 71 original-project files,
including the local SQLite database, remained byte-for-byte unchanged.

The former Chatbase / Baylor Business Student Helper project has been removed from
the Portfolio, including its seed definition and embedded demo. The current seed
now contains six projects, including the new Personal AI Assistant below. The
original assignment document remains unchanged. The retired Chatbase route stays
removed; the new assistant has its own project URL and backend.

## Personal AI Assistant — local integration

`/projects/personal-ai-chatbot/` contains the project story and a full-size live
demo. All other regular portfolio pages include a floating widget. Both mount
`templates/includes/personal_ai_chat.html` and use `static/js/personal-ai.js`,
`static/css/personal-ai.css`, and the same three backend routes:

- `GET /api/personal-ai/state/` — current visitor's state and CSRF cookie.
- `POST /api/personal-ai/chat/` — JSON `{message, request_id}`, returning an SSE
  stream over `fetch`; no automatic retry or canned answers.
- `POST /api/personal-ai/new-chat/` — JSON `{}`, clearing active history.

`portfolio/personal_ai_service.py` extends the exported Playground System
Prompt with owner-confirmed website membership rules and retains the gpt-4.1-2025-04-14 model, temperature 0.3, top_p 1, 256 output tokens,
default service tier, text format, empty reasoning options, streaming and the
original include option. The include option does not enable Web Search. Provider-side response storage remains disabled with **store=False**. No historical
Playground test messages, tool outputs, or retrieved documents are preloaded.
The website never creates a Vector Store or uploads knowledge files.

For local development, place `OPENAI_API_KEY=...` in the ignored root `.env`
(permissions 600) or export it in the server's environment. Only this assistant's
key reader uses the local file, only with DEBUG=True; it does not set global
environment values or change Job Search's model/configuration. Do not paste keys
into source files. Production reads the key only from process environment.

Optional process environment settings (documented in `.env.example`):

- `PERSONAL_AI_ENABLED=true` — set false for an immediate server-side kill switch
  after restarting the server.
- `PERSONAL_AI_MODEL=gpt-4.1-2025-04-14` — preserves the tested snapshot.
- `PERSONAL_AI_VECTOR_STORE_ID=vs_6b1a3cac790c8191bcc01b226b3ed575`.
- `PERSONAL_AI_TIMEOUT_SECONDS=25` — 1–25 seconds, zero automatic SDK retries.
- `PERSONAL_AI_DAILY_REQUEST_LIMIT=100` — per UTC day; zero blocks paid requests.

The key must belong to an OpenAI project with access to the existing Vector
Store. Render environment values must be configured manually when deployment is
authorized; no deployment is performed by these local changes. Existing build,
seed, Gunicorn and WhiteNoise commands remain applicable. Screenshot assets are
stored under `static/`, so no persistent media disk is needed.

### Sessions and safeguards

Django's opaque, HttpOnly session cookie identifies server-side state. Bounded
in-memory history is shared across routes; another visitor cannot select that
state by posting a conversation ID. A background generation continues if the
visitor navigates away or closes the widget. Both interfaces consume state
snapshots, with streaming, BroadcastChannel notifications and visible-page
polling to update another tab during generation. No transcripts or keys go into
localStorage, sessionStorage, or BroadcastChannel; sessionStorage holds only the
widget's open/closed preference.

Limits: 2,000 Unicode characters per message, a 12 KB JSON request body, 20
attempted turns per conversation, at most 6,000 submitted conversation tokens
(including the scope-updated System Prompt), six generation attempts per minute per
session AND remote IP, two concurrent generations globally, 128 active/idle
conversation slots and 30 minutes of inactivity. File Search's retrieved context
is managed by OpenAI; the 6,000-token limit bounds submitted conversation, not
all retrieved input. Failed requests reserve quota too. New Chat does not reset
rate or daily quotas; it cancels the previous generation without mixing its
late output into a new conversation. Partial/failed answers do not become trusted
follow-up history. New Chat itself is limited to ten requests per session/minute.

POST routes enforce CSRF, JSON shape/size and allowed methods. Model output uses
textContent, never HTML. Error messages do not expose provider details or keys.
Truncation caused by max_output_tokens is shown in the interface and logged;
the code never silently increases 256. Standard info logs expose only completion
status, File Search call count and output token count, never messages or passages.
`store=False` disables Response object storage; it does not promise zero retention
under every OpenAI abuse-monitoring policy.

These safeguards assume the existing **one Gunicorn worker / four threads**.
Conversations and all runtime counters are ephemeral and reset on restart,
redeploy or Render instance replacement. The cap applies to this assistant's API
attempts, not the separate LangChain project or existing Vector Store storage
charges. It is not a durable dollar-denominated spending cap. Additional workers
or replicas require shared external state and atomic quotas before use. IP
limiting deliberately uses REMOTE_ADDR, not untrusted X-Forwarded-For; if a proxy
shares that address across visitors, the IP limit is conservative and may apply
to that group. Production proxy behavior has not been tested locally.

### Updating the knowledge base

Original owner-provided files remain untouched under the ignored
`portfolio_chatbot/` directory, including DOCX, ZIP, Markdown corpus and setup
notes. They are not public static assets or part of the runtime dependencies.
Maintain the local originals, then update the public-safe files in the **existing
OpenAI Vector Store** through OpenAI Platform and wait for indexing to finish.
Keep its ID to use the updated content without any core-code change. If switching
to another store intentionally, change PERSONAL_AI_VECTOR_STORE_ID. Replacing
only a local Markdown file does not update the already-hosted knowledge base.

### Local validation

`python manage.py test portfolio` includes `portfolio/test_personal_ai.py` for
prompt/config preservation, session isolation, shared pending/final state,
follow-up history, cancellation, quotas, CSRF, hostile input, oversized context,
timeouts, truncated output and errors. These automated tests mock the provider
and consume no API credits. Separate browser checks under ignored `artifacts/`
exercise live English and Chinese follow-up calls, cross-tab sharing, responsive
layout, reduced motion, text rendering and accessibility. Local validation is
not verification of a deployed Render service or a physical mobile keyboard.

Local results, December 10, 2026: 122 automated tests passed; four small real
provider requests covered English, a Chinese contextual follow-up, an unavailable
personal fact, and a source-backed Courtly question (one File Search call
confirmed). No real response was observed to hit 256 output tokens. One English
answer exceeded the prompt's default 15–40-word guidance; the model/prompt were
preserved and no answer was silently trimmed. Browser checks passed at 1440,
1068, 734, 375 and 320px, including cross-tab sharing, separate-visitor isolation,
New Chat, reduced motion, hostile HTML rendered as text, and a simulated 310px
visual viewport with the input visible. The chat component had zero axe
violations. Eleven existing pages loaded without mobile horizontal overflow.
An isolated DEBUG=False migration/seed/static build served hashed chat assets
through WhiteNoise. A configured-key scan found no key in 115 source/template/
static/documentation files. SHA-256 comparison preserved all 8,568 baseline
original files, including the local knowledge-base artifacts. Detailed reports
are in ignored `artifacts/personal-ai-*` files. No Render deployment was made.

## Job Search: new Excel downloads and visitor-owned workbooks

**Download Selected Jobs** / **Download All Current Jobs** still generate new XLSX
files solely from the visitor's signed-session cached provider records. Google
Sheets, live API configuration and workbook connections do not gate these downloads.

The previous site-owner shared workbook control has been removed. Its legacy POST
endpoint now returns 410, so a stale page cannot silently write to the owner's file.
Existing `runtime_data/` files are retained unchanged and remain gitignored/private.
The obsolete fixed-path environment variables have no effect on visitor operations.

Visitors have two local workbook options:
- **Connect Local Excel (write back)**: supported secure-context browsers expose a
  user-initiated file picker. After inspecting the destination, the user explicitly
  permits read/write access and appends into that original file. Permissions/handles
  remain in that page's memory and are forgotten on disconnect/reload.
- **Upload Excel (download updated copy)**: works without filesystem write access.
  Appending downloads an updated workbook; it does not overwrite the original.
  The in-page connected copy advances after each successful append, so more searches
  can be appended. The user must save the downloaded file to their preferred location.

The workbook can contain existing data, formulas, links, styling, images and other
worksheets. The visitor chooses an existing visible worksheet and maps its row-1
headers to project fields, or creates a new `Job Search Results` worksheet. Job
Title and Application Link are required for existing-sheet mappings. Unmapped new
cells are blank. Duplicate `(job_id, country)` rows are skipped when both fields
are mapped; otherwise the UI explicitly reports that duplicate skipping is off.
No arbitrary existing worksheet or column is silently overwritten or renamed.

`portfolio/user_excel.py` edits the XLSX ZIP/XML package instead of resaving the
entire workbook with openpyxl. Unchanged package parts retain their original bytes;
new job values are literal cells, with HTTPS application hyperlinks. Relevant
full-width Excel table/filter ranges ending at the old last row are extended.
Protected/hidden/merged destinations and tables with totals rows are rejected;
users can choose a new worksheet. Standard transitional, unencrypted, unsigned,
macro-free `.xlsx` packages only: max 8 MiB compressed, 40 MiB expanded, 1,000 parts,
30 worksheets, and destination limits of 20,000 rows / 64 columns.

Multipart requests use memory-only upload handlers before explicit CSRF checking.
Files are parsed temporarily in request memory, never persisted in an owner/shared
store, logged, or sent to AI/search services. Destination/mapping/file fingerprint
are checked again at append time. Direct-write clients re-read the local file and
verify its SHA-256 before saving; concurrent edits require reconnecting. This is
optimistic conflict detection, not a cloud coauthoring lock. Close desktop Excel
before local write-back to avoid an older desktop copy overwriting a later append.
No automatic write retries occur; permission failure offers an updated-copy download.

A synced shared file selected from the local computer follows the same local flow;
the existing sync client handles upload/sharing and its own conflict policy. No
online-only sharing URL, OneDrive/SharePoint OAuth, or other provider connection is
implemented by the local controls. Direct cloud append requires identifying the
provider, app registration/account authorization, and testing a writable workbook;
never describe a local download as a confirmed cloud append. No new dependency or
migration is required. Validation uses offline fixtures and temporary workbooks.

### Portfolio project knowledge refresh — December 10, 2026

The owner approved publishing the six current public project descriptions to the
existing Personal AI Vector Store. The versioned, public-safe source is
`portfolio/knowledge/portfolio-projects-current-2026-12-10.md`. Its cloud file
completed indexing. Two duplicate older `05_ai_portfolio_projects.md` references
were detached from the store; their underlying Files API objects were retained
for rollback. All 17 other pre-existing references, including personal profile,
background, experience and combined documents, remained connected. The final
connected-file count was 18. The running chat still uses the same configured
Vector Store, model, prompt and generation parameters; no chat component change
or deployment was needed to use the new hosted reference.

This is a dated snapshot, not automatic synchronization from Django or project
code. Future feature changes require reviewing and replacing the project reference
and waiting for indexing again. Original personal-knowledge files under the
ignored `portfolio_chatbot/` folder were not overwritten. Older combined documents
may still contain earlier project descriptions, so retrieval answers should be
checked after substantial updates. Online-only shared Excel connection and current
external-service uptime are explicitly not asserted by this reference.

Validation of this refresh: four live English/Chinese questions used the existing
website generation function and settings. All completed and each made one File
Search call. Answers distinguished local Excel write-back from uploaded-copy
download and unsupported online URL append; identified KNN k=10, 32 binary inputs
and four rating outputs with split-overlap limits; distinguished proposed handyman
times from bookings; and identified Hui's media contribution and implemented
assistant interfaces. One Chinese ML phrase was awkward (binary features versus
classification); the same answer explicitly stated four output classes. This
sampled validation does not establish error-free answers. No project business
workflow, visitor file or personal original document was modified by the tests.

## Assistant project scope clarification

The website System Prompt now supplements the original Playground prompt with an explicit six-project website index. Ambiguous portfolio questions default to this index. The owner-confirmed Airbnb/Tableau project remains valid other-course experience and must be labeled as not displayed on this website. Other background knowledge remains available; no existing Vector Store documents are removed or overwritten. The local project reference records the same distinction; this change does not upload it to the Vector Store.
