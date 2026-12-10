import json
import os
import threading
from unittest.mock import patch, MagicMock

from django.test import Client, SimpleTestCase, override_settings
from langchain_core.messages import AIMessage
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel

from . import job_search_web as web
from .integrations.job_search import agents
from .integrations.job_search.core import SearchQuery


def query():
    return SearchQuery(country='us', keywords='Python developer', location='Austin',
                       salary_min=None, salary_max=None, full_time=None, permanent=None,
                       max_days_old=None, unsupported_requirements=[])


class ToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def fake_agents(session, policy=None):
    with patch.object(agents, 'model', side_effect=[ToolModel(responses=[AIMessage(content='done')]),
                                                  ToolModel(responses=[AIMessage(content='done')])]):
        return agents.build_agents(session, web_mode=True, web_policy=policy)


class WebToolPolicyTests(SimpleTestCase):
    @patch.object(agents, 'open_sheet')
    @patch.object(agents, 'filter_jobs', side_effect=lambda jobs, *_, **kwargs: jobs)
    @patch.object(agents, 'fetch_jobs', return_value=[{'id': 'provider-id', 'title': 'Python Developer'}])
    @patch.object(agents, 'parse_prompt', return_value=query())
    def test_model_cannot_enable_auto_save(self, parse, fetch, filtering, sheet):
        session = agents.JobSession()
        _, _, tools = fake_agents(session)
        result = tools['search_jobs'].invoke({'requirements': 'Python in Austin', 'save_results': True})
        self.assertEqual(result['save_receipt']['status'], 'preview_only')
        self.assertEqual(session.jobs[0]['id'], 'provider-id')
        sheet.assert_not_called()

    @patch.object(agents, 'open_sheet')
    def test_save_without_button_scope_never_touches_google(self, sheet):
        session = agents.JobSession(batch_id='batch', query=query(), jobs=[{'id': '1'}])
        _, _, tools = fake_agents(session, {})
        result = tools['save_selected_jobs'].invoke({'batch_id': 'batch', 'positions': [1]})
        self.assertIn('error', result)
        sheet.assert_not_called()

    @patch.object(agents, 'required', return_value='private-sheet')
    @patch.object(agents, 'write_sheet', return_value=1)
    @patch.object(agents, 'open_sheet')
    def test_only_exact_selection_writes_once(self, sheet, write, required):
        session = agents.JobSession(batch_id='batch', query=query(), jobs=[{'id': 'one'}, {'id': 'two'}])
        policy = {'save_selection': ('batch', (2,))}
        _, _, tools = fake_agents(session, policy)
        wrong = tools['save_selected_jobs'].invoke({'batch_id': 'batch', 'positions': [1]})
        self.assertIn('error', wrong)
        self.assertFalse(write.called)
        result = tools['save_selected_jobs'].invoke({'batch_id': 'batch', 'positions': [2]})
        self.assertEqual(result['added'], 1)
        self.assertEqual(write.call_args.args[0], [{'id': 'two'}])
        result = tools['save_selected_jobs'].invoke({'batch_id': 'batch', 'positions': [2]})
        self.assertIn('error', result)
        self.assertEqual(write.call_count, 1)
        self.assertEqual(policy['receipt']['added'], 1)

    @patch.object(agents, 'open_sheet')
    def test_public_google_inspection_is_blocked(self, sheet):
        _, _, tools = fake_agents(agents.JobSession())
        self.assertIn('error', tools['inspect_google_sheet'].invoke({}))
        sheet.assert_not_called()

    def test_unsafe_job_links_are_not_sent_to_browser(self):
        state = agents.JobSession(query=query(), jobs=[
            {'id': '1', 'redirect_url': 'javascript:alert(1)', 'salary_min': float('nan')},
            {'id': '2', 'redirect_url': 'https://user:secret@example.com/job'},
            {'id': '3', 'redirect_url': 'https://www.adzuna.com/land/ad/123'},
        ])
        cards = web.public_jobs(state)
        self.assertEqual([j['url'] for j in cards[:2]], ['', ''])
        self.assertIsNone(cards[0]['salary_min'])
        self.assertTrue(cards[2]['url'].startswith('https://'))


class ImmediateThread:
    def __init__(self, target, args, **kwargs):
        self.target, self.args = target, args
    def start(self):
        self.target(*self.args)


@override_settings(DEBUG=True)
class JobSearchApiTests(SimpleTestCase):
    def setUp(self):
        web.STATES.clear()
        web.CAPACITY = threading.BoundedSemaphore(1)
        ready_patch = patch.object(web, 'readiness', return_value=(True, True))
        self.ready = ready_patch.start()
        self.addCleanup(ready_patch.stop)
        self.client = Client()
        self.url = '/projects/langchain-agent/api/'

    def post(self, data, client=None):
        return (client or self.client).post(self.url, json.dumps(data), content_type='application/json')

    def test_visitors_are_isolated_and_cookie_contains_no_history(self):
        self.client.get(self.url)
        other = Client(); other.get(self.url)
        first, second = list(web.STATES.values())
        first.messages.append({'role': 'user', 'text': 'private request'})
        self.assertEqual(other.get(self.url).json()['messages'], [])
        self.assertNotIn('private request', self.client.cookies[web.COOKIE].value)
        self.assertTrue(self.client.cookies[web.COOKIE]['httponly'])

    def test_empty_or_oversized_input_never_starts_worker(self):
        with patch.object(web.threading, 'Thread') as worker:
            for message in ['', '  ', 'x'*2001, None, 25]:
                response = self.post({'action': 'chat', 'message': message})
                self.assertEqual(response.status_code, 400)
            worker.assert_not_called()

    def test_csrf_is_required_for_chat_and_save(self):
        strict = Client(enforce_csrf_checks=True)
        strict.get(self.url)
        self.assertEqual(self.post({'action': 'chat', 'message': 'Python Austin'}, strict).status_code, 403)
        self.assertEqual(self.post({'action': 'save', 'positions': [1], 'batch_id': 'batch'}, strict).status_code, 403)

    def test_search_and_results_survive_page_refresh(self):
        def build(state):
            state.job_session = agents.JobSession(query=query(), batch_id='batch', jobs=[
                {'id': 'provider-id', 'title': '<script>untrusted</script>', 'redirect_url': 'https://www.adzuna.com/land/ad/123'}])
            agent = MagicMock()
            agent.invoke.side_effect = lambda data, **_: {'messages': data['messages'] + [AIMessage(content='Found one provider listing.')]}
            return agent
        with patch.object(web, 'build', side_effect=build), patch.object(web.threading, 'Thread', ImmediateThread):
            response = self.post({'action': 'chat', 'message': 'Python Austin'})
        self.assertEqual(response.status_code, 202)
        data = self.client.get(self.url).json()
        self.assertEqual(data['status'], 'done')
        self.assertEqual(data['jobs'][0]['title'], 'untrusted')
        self.assertEqual(data['batch_id'], 'batch')
        self.assertEqual(data['messages'][-1]['text'], 'Found one provider listing.')

    def test_capacity_prevents_parallel_paid_tasks(self):
        web.CAPACITY.acquire()
        with patch.object(web.threading, 'Thread') as worker:
            self.assertEqual(self.post({'action': 'chat', 'message': 'Python Austin'}).status_code, 429)
            worker.assert_not_called()
        web.CAPACITY.release()

    def test_disabled_search_never_starts_task(self):
        self.ready.return_value = (False, False)
        with patch.object(web.threading, 'Thread') as worker:
            self.assertEqual(self.post({'action': 'chat', 'message': 'Python Austin'}).status_code, 503)
            worker.assert_not_called()

    def test_disabled_save_and_stale_batch_never_start_task(self):
        self.ready.return_value = (True, False)
        self.assertEqual(self.post({'action': 'save', 'positions': [1], 'batch_id': 'old'}).status_code, 503)
        self.ready.return_value = (True, True)
        self.assertEqual(self.post({'action': 'save', 'positions': [1], 'batch_id': 'old'}).status_code, 400)

    def test_raw_exceptions_and_keys_do_not_leave_server(self):
        with patch.object(web, 'build', side_effect=RuntimeError('sk-PRIVATE and OAuth token')), patch.object(web.threading, 'Thread', ImmediateThread):
            data = self.post({'action': 'chat', 'message': 'Python Austin'}).json()
        self.assertEqual(data['status'], 'error')
        self.assertNotIn('sk-PRIVATE', json.dumps(data))
        self.assertNotIn('OAuth token', json.dumps(data))

    def test_clear_resets_only_current_conversation(self):
        self.client.get(self.url)
        first = next(iter(web.STATES.values()))
        first.messages = [{'role': 'user', 'text': 'one'}]
        other = Client(); other.get(self.url)
        second = list(web.STATES.values())[-1]
        second.messages = [{'role': 'user', 'text': 'two'}]
        self.assertEqual(self.post({'action': 'clear'}).json()['messages'], [])
        self.assertEqual(other.get(self.url).json()['messages'][0]['text'], 'two')


class HeadlessGoogleTests(SimpleTestCase):
    def test_missing_authorization_never_launches_browser(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from .integrations.job_search import google_auth
        with TemporaryDirectory() as directory:
            client = Path(directory) / 'client.json'
            client.write_text(json.dumps({'web': {'client_id': 'offline-test-client'}}))
            with patch.dict(os.environ, {'GOOGLE_OAUTH_CLIENT_FILE': str(client),
                                         'GOOGLE_OAUTH_TOKEN_FILE': str(Path(directory) / 'missing.json'),
                                         'JOB_SEARCH_HEADLESS': 'true'}), patch.object(google_auth, 'InstalledAppFlow') as flow:
                with self.assertRaises(google_auth.GoogleAuthError):
                    google_auth.google_client()
                flow.from_client_config.assert_not_called()

    @override_settings(DEBUG=False, JOB_SEARCH_SAVE_ENABLED=True)
    def test_token_refresh_uses_private_copy_not_source(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as directory:
            token = Path(directory) / 'original.json'
            token.write_text('{"refresh_token":"offline-test-value"}')
            with patch.dict(os.environ, {'GOOGLE_OAUTH_TOKEN_FILE': str(token)}), patch.object(web, 'CONFIGURED', False):
                web.configure()
                copied = Path(os.environ['GOOGLE_OAUTH_TOKEN_FILE'])
                self.assertNotEqual(copied, token)
                self.assertEqual(copied.read_bytes(), token.read_bytes())
                self.assertEqual(copied.stat().st_mode & 0o777, 0o600)
                copied.unlink(); copied.parent.rmdir()


class SaveReceiptApiTests(SimpleTestCase):
    setUp = JobSearchApiTests.setUp
    post = JobSearchApiTests.post
    def test_save_shows_tool_counts_not_model_claims(self):
        self.client.get(self.url)
        state = next(iter(web.STATES.values()))
        state.job_session = agents.JobSession(batch_id='batch', query=query(), jobs=[{'id': 'one'}])
        def build(target):
            delegate = MagicMock()
            def invoke(payload):
                self.assertEqual(target.policy['save_selection'], ('batch', (1,)))
                target.policy['receipt'] = {'status': 'success', 'added': 1, 'duplicates': 0,
                                             'gid': 'PRIVATE', 'sheet_id': 'PRIVATE'}
            delegate.invoke.side_effect = invoke
            target.policy['delegate_save'] = delegate
            return MagicMock()
        with patch.object(web, 'build', side_effect=build), patch.object(web.threading, 'Thread', ImmediateThread):
            response = self.post({'action': 'save', 'batch_id': 'batch', 'positions': [1]})
        data = response.json()
        self.assertEqual(data['receipt'], {'status': 'success', 'added': 1, 'duplicates': 0})
        self.assertNotIn('PRIVATE', response.content.decode())
        self.assertIsNone(state.policy['save_selection'])
