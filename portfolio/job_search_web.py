"""Single-worker course demo: bounded jobs, isolated server-side sessions, no fake results."""
from __future__ import annotations

import json
import math
import os
import secrets
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

COOKIE = 'job_search_session'
TTL = 1800
DEADLINE = 240
MAX_SESSIONS = 64
MAX_TURNS = 12
LOCK = threading.RLock()
CAPACITY = threading.BoundedSemaphore(1)
STATES = {}
CONFIG_LOCK = threading.Lock()
CONFIGURED = False


@dataclass
class State:
    touched: float = field(default_factory=time.monotonic)
    status: str = 'idle'
    progress: str = ''
    messages: list = field(default_factory=list)
    history: list = field(default_factory=list)
    job_session: object = None
    agent: object = None
    policy: dict = field(default_factory=dict)
    jobs: list = field(default_factory=list)
    batch_id: str = ''
    receipt: dict | None = None
    error: str = ''
    operation: str = ''
    task_id: str = ''
    deadline: float = 0
    last_submit: float = -100
    turns: int = 0


def configure():
    """Load development secrets once; never change process configuration per visitor."""
    global CONFIGURED
    with CONFIG_LOCK:
        if CONFIGURED:
            return
        if settings.DEBUG and settings.JOB_SEARCH_LOAD_LOCAL_ENV:
            from dotenv import load_dotenv
            source = settings.BASE_DIR / 'Langchain_Job_Search'
            load_dotenv(source / '.env', override=False)
            # Original relative credential paths are relative to the source project.
            for key, fallback in [('GOOGLE_OAUTH_CLIENT_FILE', 'credentials/oauth-client.json'),
                                  ('GOOGLE_OAUTH_TOKEN_FILE', 'credentials/oauth-token.json')]:
                path = Path(os.getenv(key, fallback)).expanduser()
                if not path.is_absolute():
                    os.environ[key] = str(source / path)
        # The runtime copy must never launch a server-side login browser.
        os.environ['JOB_SEARCH_HEADLESS'] = 'true'
        os.environ.setdefault('JOB_SEARCH_API_TIMEOUT', '30')
        os.environ.setdefault('JOB_SEARCH_API_RETRIES', '0')
        # Refresh tokens into a private runtime file, never overwrite the source
        # or a read-only deployment secret mount.
        token_source = Path(os.getenv('GOOGLE_OAUTH_TOKEN_FILE', ''))
        if settings.JOB_SEARCH_SAVE_ENABLED and token_source.is_file():
            directory = Path(tempfile.mkdtemp(prefix='portfolio-job-oauth-'))
            destination = directory / 'token.json'
            descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'wb') as stream:
                stream.write(token_source.read_bytes())
            os.environ['GOOGLE_OAUTH_TOKEN_FILE'] = str(destination)
        CONFIGURED = True


def readiness():
    configure()
    search = settings.JOB_SEARCH_ENABLED and all(os.getenv(k, '').strip() for k in
              ('OPENAI_API_KEY', 'ADZUNA_APP_ID', 'ADZUNA_APP_KEY'))
    saving = search and settings.JOB_SEARCH_SAVE_ENABLED and bool(os.getenv('GOOGLE_SHEET_ID', '').strip())
    if saving:
        saving = all(Path(os.getenv(k, '')).is_file() for k in
                     ('GOOGLE_OAUTH_CLIENT_FILE', 'GOOGLE_OAUTH_TOKEN_FILE'))
    return bool(search), bool(saving)


def redact(text):
    text = str(text)
    for key in ('OPENAI_API_KEY', 'ADZUNA_APP_KEY', 'ADZUNA_APP_ID', 'GOOGLE_SHEET_ID'):
        value = os.getenv(key, '')
        if len(value) >= 6:
            text = text.replace(value, '[redacted]')
    return text[:12000]


def public_jobs(session):
    """Only provider-backed cached records become cards; never parse model prose as jobs."""
    result = []
    for position, job in enumerate(session.jobs, 1):
        url = str(job.get('redirect_url') or '')
        try:
            parts = urlsplit(url)
            safe_url = url if parts.scheme == 'https' and parts.hostname and not parts.username and not parts.password else ''
        except ValueError:
            safe_url = ''
        def text(value):
            from .integrations.job_search.core import plain
            return redact(plain(value))[:2000]
        def amount(value):
            if isinstance(value, bool):
                return None
            try:
                number = float(value)
                return number if math.isfinite(number) and number >= 0 else None
            except (TypeError, ValueError):
                return None
        result.append({
            'position': position, 'title': text(job.get('title')),
            'company': text(job['company'].get('display_name') if isinstance(job.get('company'), dict) else ''),
            'location': text(job['location'].get('display_name') if isinstance(job.get('location'), dict) else ''),
            'salary_min': amount(job.get('salary_min')), 'salary_max': amount(job.get('salary_max')),
            'salary_is_predicted': str(job.get('salary_is_predicted', '')),
            'country': session.query.country if session.query else '',
            'contract_type': text(job.get('contract_type')), 'contract_time': text(job.get('contract_time')),
            'created': text(job.get('created')), 'description': text(job.get('description')),
            'match_reason': text(job.get('match_reason')), 'url': redact(safe_url),
        })
    return result


def get_state(request):
    try:
        sid = request.get_signed_cookie(COOKIE, salt=COOKIE, max_age=TTL)
    except Exception:
        sid = ''
    now = time.monotonic()
    with LOCK:
        for key in list(STATES):
            if STATES[key].status != 'running' and now - STATES[key].touched > TTL:
                del STATES[key]
        if sid not in STATES:
            if len(STATES) >= MAX_SESSIONS:
                return '', None
            sid = secrets.token_urlsafe(32)
            STATES[sid] = State()
        state = STATES[sid]
        state.touched = now
        return sid, state


def snapshot(state):
    search, saving = readiness()
    with LOCK:
        return {'status': state.status, 'progress': state.progress, 'messages': list(state.messages),
                'jobs': list(state.jobs), 'batch_id': state.batch_id, 'receipt': state.receipt,
                'error': state.error, 'operation': state.operation, 'task_id': state.task_id,
                'search_ready': search, 'save_ready': saving,
                'configuration_note': 'Configuration detected; API access has not been verified.' if search
                else 'Live search is unavailable until the site owner configures OpenAI and Adzuna.',
                'save_note': 'Saving uses the site owner’s configured demonstration worksheet.' if saving
                else 'Google Sheets saving has not been enabled by the site owner.'}


def build(state):
    from .integrations.job_search.agents import JobSession, build_agents
    if state.job_session is None:
        state.job_session = JobSession()
    def update(message):
        if time.monotonic() > state.deadline:
            raise TimeoutError('Operation deadline exceeded')
        with LOCK:
            state.progress = message
    if state.agent is None:
        state.agent, _, _ = build_agents(state.job_session, limit=5, web_mode=True,
                                         web_policy=state.policy, on_progress=update,
                                         should_stop=lambda: time.monotonic() > state.deadline)
    return state.agent


def run_operation(state, action, payload):
    try:
        agent = build(state)
        if action == 'chat':
            state.policy['search_used'] = False
            from .integrations.job_search.agents import message_text
            from langchain_core.messages import ToolMessage
            result = agent.invoke({'messages': state.history + [{'role': 'user', 'content': payload['message']}]},
                                  config={'recursion_limit': 12})
            history = result['messages']
            # Surface real search-tool failures independently of the model's prose.
            tool_error = ''
            for message in history[len(state.history):]:
                if isinstance(message, ToolMessage) and message.name == 'search_jobs':
                    try:
                        output = json.loads(message.content)
                        if output.get('unsupported_requirements'):
                            tool_error = 'Some requested filters cannot be reliably enforced. Please revise the request.'
                        elif output.get('error'):
                            tool_error = 'The search could not complete. Check API access, quota, and network, then try again.'
                    except (ValueError, TypeError):
                        tool_error = 'The search returned an unreadable response. Please try again.'
            with LOCK:
                state.history = history
                state.messages.append({'role': 'assistant', 'text': redact(message_text(history[-1]))})
                state.jobs = public_jobs(state.job_session)
                state.batch_id = state.job_session.batch_id
                state.error = tool_error
                state.status = 'error' if tool_error else 'done'
        else:
            batch, positions = payload['batch_id'], payload['positions']
            # This scope is created only by the explicit, validated Save endpoint.
            state.policy.update(save_selection=(batch, tuple(positions)), save_used=False, receipt=None)
            state.policy['delegate_save'].invoke({'batch_id': batch, 'positions': positions})
            receipt = state.policy.get('receipt')
            with LOCK:
                if receipt and receipt.get('status') == 'success':
                    state.receipt = {key: receipt[key] for key in ('status', 'added', 'duplicates')}
                    state.status = 'done'
                else:
                    state.error = 'Saving could not be confirmed. The owner may need to renew Google authorization. Check the worksheet before retrying.'
                    state.status = 'error'
    except Exception:
        with LOCK:
            state.error = ('Saving could not be confirmed. Check the worksheet before retrying.' if action == 'save'
                           else 'The request could not complete. Check API access, quota, and network, or clear the conversation and try again.')
            if action == 'chat' and state.job_session is not None:
                state.jobs = public_jobs(state.job_session)
                state.batch_id = state.job_session.batch_id
            state.status = 'error'
    finally:
        with LOCK:
            state.policy['save_selection'] = None
            state.progress = ''
            state.touched = time.monotonic()
        CAPACITY.release()


@never_cache
@ensure_csrf_cookie
@csrf_protect
@require_http_methods(['GET', 'POST'])
def api(request):
    sid, state = get_state(request)
    if state is None:
        return JsonResponse({'error': 'The demo is at capacity. Please try again later.'}, status=503)
    status = 200
    error = ''
    if request.method == 'POST':
        try:
            if len(request.body) > 10000:
                raise ValueError
            payload = json.loads(request.body)
            if not isinstance(payload, dict):
                raise ValueError
        except (ValueError, UnicodeError, RecursionError, RequestDataTooBig):
            return JsonResponse({'error': 'Send a valid JSON request within the size limit.'}, status=400)
        action = payload.get('action')
        search, saving = readiness()
        with LOCK:
            if state.status == 'running':
                error, status = 'This conversation already has an operation in progress.', 409
            elif action == 'clear':
                STATES[sid] = state = State()
            elif action not in ('chat', 'save'):
                error, status = 'Unknown action.', 400
            elif not search:
                error, status = 'Live search is not configured by the site owner.', 503
            elif action == 'save' and not saving:
                error, status = 'Google Sheets saving is not enabled or configured.', 503
            elif action == 'chat' and (not isinstance(payload.get('message'), str) or not 1 <= len(payload['message'].strip()) <= 2000):
                error, status = 'Enter a job search request between 1 and 2,000 characters.', 400
            elif action == 'chat' and state.turns >= MAX_TURNS:
                error, status = 'This conversation has reached its limit. Clear it to start again.', 429
            elif action == 'save' and (not isinstance(payload.get('positions'), list) or len(payload['positions']) > 5):
                error, status = 'Choose up to five jobs from the current results.', 400
            else:
                if action == 'save':
                    try:
                        if state.job_session is None:
                            raise ValueError
                        state.job_session.select(payload.get('batch_id'), payload['positions'])
                    except Exception:
                        error, status = 'This selection is invalid or expired. Choose jobs from the current search.', 400
                if not error and time.monotonic() - state.last_submit < 3:
                    error, status = 'Please wait a few seconds before submitting again.', 429
                if not error and not CAPACITY.acquire(blocking=False):
                    error, status = 'Another search is running. Please try again shortly.', 429
                elif not error:
                    state.last_submit = time.monotonic()
                    state.deadline = time.monotonic() + DEADLINE
                    state.status, state.operation = 'running', action
                    state.task_id = secrets.token_urlsafe(16)
                    state.error, state.receipt = '', None
                    state.progress = 'Starting the job search…' if action == 'chat' else 'Preparing your selected jobs…'
                    if action == 'chat':
                        payload['message'] = payload['message'].strip()
                        state.messages.append({'role': 'user', 'text': redact(payload['message'])})
                        state.turns += 1
                        # Hide prior cards while requirements are changing.
                        state.jobs, state.batch_id = [], ''
                    threading.Thread(target=run_operation, args=(state, action, payload), daemon=True).start()
                    status = 202
    data = snapshot(state)
    if error:
        data['request_error'] = error
    response = JsonResponse(data, status=status)
    response.set_signed_cookie(COOKIE, sid, salt=COOKIE, max_age=TTL, httponly=True,
                               secure=not settings.DEBUG, samesite='Lax')
    response['X-Content-Type-Options'] = 'nosniff'
    return response
