"""No paid calls: exercise isolation, configuration, budgets and failure paths."""
import hashlib
import io
import json
import time
from types import SimpleNamespace as NS
from unittest.mock import patch, MagicMock

from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from . import personal_ai_service as chat
from .models import Project


def event(kind, **kwargs):
    return NS(type=kind, **kwargs)


class FakeStream:
    def __init__(self, events):
        self.events = events
        self.closed = False

    def __iter__(self):
        yield from self.events

    def close(self):
        self.closed = True


@override_settings(DEBUG=True, PERSONAL_AI_ENABLED=True, PERSONAL_AI_DAILY_REQUEST_LIMIT=100,
                   PERSONAL_AI_TIMEOUT_SECONDS=1, PERSONAL_AI_MODEL='gpt-4.1-2025-04-14',
                   PERSONAL_AI_VECTOR_STORE_ID='vs_6b1a3cac790c8191bcc01b226b3ed575')
class PersonalAITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_portfolio', stdout=io.StringIO())

    def setUp(self):
        with chat.LOCK:
            chat.STATES.clear()
            chat.RATES.clear()
            chat.DAILY.update(day='', count=0)
            chat.ACTIVE = 0
        self.key = patch.object(chat, 'api_key', return_value='test-not-a-real-key')
        self.key.start()
        self.addCleanup(self.key.stop)
        self.thread = patch('portfolio.personal_ai_service.threading.Thread.start')
        self.thread.start()
        self.addCleanup(self.thread.stop)
        self.client.get('/api/personal-ai/state/')

    def current(self, client=None):
        client = client or self.client
        return chat.STATES[client.session['personal_ai_id']]

    def post(self, message='What are Hui’s projects?', request_id='0123456789abcdef', client=None, **kwargs):
        return (client or self.client).post('/api/personal-ai/chat/',
            json.dumps({'message': message, 'request_id': request_id}), content_type='application/json', **kwargs)

    def finish(self, state=None, text='A grounded reply.'):
        state = state or self.current()
        with chat.LOCK:
            state.task.text = text
            state.task.status = 'complete'
            state.task = None
            state.version += 1
            chat.ACTIVE -= 1

    def test_exact_exported_prompt_and_configuration(self):
        self.assertEqual(hashlib.sha256(chat.SYSTEM_PROMPT.encode()).hexdigest(),
                         'b107d107ce9319fb7f87d1d211b7ed305e95ea0d9991d873f977f48fb60a8c62')
        self.post()
        state = self.current()
        task = state.task
        stream = FakeStream([event('response.output_text.delta', delta='Actual answer.'),
                             event('response.completed', response=NS(output_text='Actual answer.'))])
        with patch.object(chat, 'OpenAI') as sdk:
            sdk.return_value.responses.create.return_value = stream
            chat.generate(state, task, chat.make_input(chat.State(), task.user))
            options = sdk.return_value.responses.create.call_args.kwargs
            self.assertEqual(options, {
                'model': 'gpt-4.1-2025-04-14', 'service_tier': 'default',
                'input': [{'role': 'system', 'content': chat.SYSTEM_PROMPT}, {'role': 'user', 'content': task.user}],
                'text': {'format': {'type': 'text'}}, 'reasoning': {},
                'tools': [{'type': 'file_search', 'vector_store_ids': ['vs_6b1a3cac790c8191bcc01b226b3ed575']}],
                'temperature': .3, 'max_output_tokens': 256, 'top_p': 1, 'stream': True, 'store': False,
                'include': ['web_search_call.action.sources'],
            })
            self.assertEqual(sdk.call_args.kwargs['max_retries'], 0)
        self.assertTrue(stream.closed)
        self.assertIsNone(state.task)
        self.assertEqual(chat.ACTIVE, 0)

    def test_project_entry_and_exactly_one_interface_per_page(self):
        response = self.client.get('/projects/personal-ai-chatbot/')
        self.assertContains(response, 'data-personal-ai', count=1)
        self.assertContains(response, 'data-mode="embedded"')
        self.assertNotContains(response, 'data-ai-open')
        for name in ['overview', 'features', 'tools', 'architecture', 'live-demo', 'role', 'challenge', 'learning', 'visual', 'links']:
            self.assertContains(response, f'id="{name}"')
        for path in ['/', '/projects/', '/about/', '/skills/', '/resume/', '/contact/', '/projects/pickleball-league/']:
            self.assertContains(self.client.get(path), 'data-mode="floating"', count=1)
        self.assertContains(self.client.get('/projects/'), '/projects/personal-ai-chatbot/')
        self.assertNotContains(self.client.get('/admin/login/'), 'data-personal-ai')

    def test_same_session_across_entry_points_and_isolation(self):
        self.post('你好，我想了解 Hui 的项目。')
        self.finish(text='这里是他的项目介绍。')
        self.client.get('/projects/personal-ai-chatbot/')
        self.assertEqual(self.client.get('/api/personal-ai/state/').json()['messages'][-1]['text'], '这里是他的项目介绍。')
        other = Client()
        self.assertEqual(other.get('/api/personal-ai/state/').json()['messages'], [])
        self.assertNotEqual(other.session['personal_ai_id'], self.client.session['personal_ai_id'])

    def test_followup_uses_visitor_history_only(self):
        self.post('First question')
        self.finish(text='First answer')
        inputs = chat.make_input(self.current(), 'Follow up')
        self.assertEqual([v['content'] for v in inputs], [chat.SYSTEM_PROMPT, 'First question', 'First answer', 'Follow up'])

    def test_pending_state_is_shared_before_stream_finishes(self):
        self.post()
        state = self.client.get('/api/personal-ai/state/').json()
        self.assertTrue(state['busy'])
        self.assertEqual(state['messages'][-1]['status'], 'running')
        self.current().task.text = 'Partial answer'
        self.assertEqual(self.client.get('/api/personal-ai/state/').json()['messages'][-1]['text'], 'Partial answer')

    def test_disconnect_does_not_cancel_generation(self):
        response = self.post()
        response.close()
        self.assertIsNotNone(self.current().task)
        self.assertFalse(self.current().task.cancel.is_set())

    def test_sse_returns_final_message_and_no_cache(self):
        response = self.post()
        self.finish()
        data = b''.join(response.streaming_content).decode()
        self.assertIn('data: ', data)
        self.assertIn('A grounded reply.', data)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertIn('text/event-stream', response['Content-Type'])

    def test_new_chat_cancels_old_task_without_resetting_quotas(self):
        self.post()
        task = self.current().task
        count = chat.DAILY['count']
        response = self.client.post('/api/personal-ai/new-chat/', '{}', content_type='application/json')
        self.assertEqual(response.json()['messages'], [])
        self.assertTrue(task.cancel.is_set())
        self.assertEqual(chat.DAILY['count'], count)
        self.assertTrue(chat.RATES['session:' + self.client.session['personal_ai_id']])

    def test_duplicate_request_does_not_charge_twice(self):
        self.post()
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(chat.DAILY['count'], 1)

    def test_session_and_ip_rate_limits(self):
        for n in range(6):
            response = self.post(request_id=f'{n:016d}')
            self.assertEqual(response.status_code, 200)
            self.finish()
        response = self.post(request_id='new-request-000000')
        self.assertEqual(response.status_code, 429)
        self.assertIn('Retry-After', response)
        other = Client()
        other.get('/api/personal-ai/state/')
        self.assertEqual(self.post(client=other).status_code, 429)

    @override_settings(PERSONAL_AI_DAILY_REQUEST_LIMIT=1)
    def test_global_daily_cap_applies_to_other_visitors(self):
        self.post()
        self.finish()
        other = Client()
        other.get('/api/personal-ai/state/')
        response = self.post(client=other, REMOTE_ADDR='192.0.2.2')
        self.assertEqual(response.status_code, 429)
        self.assertIn("today's limit", response.json()['error'])

    @override_settings(PERSONAL_AI_DAILY_REQUEST_LIMIT=0)
    def test_zero_daily_budget_disables_paid_requests(self):
        self.assertEqual(self.post().status_code, 429)
        self.assertEqual(chat.DAILY['count'], 0)

    def test_two_request_concurrency_cap(self):
        self.post()
        other = Client()
        other.get('/api/personal-ai/state/')
        self.assertEqual(self.post(client=other).status_code, 200)
        third = Client()
        third.get('/api/personal-ai/state/')
        self.assertEqual(self.post(client=third).status_code, 429)
        self.assertEqual(chat.ACTIVE, 2)

    def test_fake_forwarded_ip_does_not_bypass_limit(self):
        for n in range(6):
            self.post(request_id=f'{n:016d}', HTTP_X_FORWARDED_FOR=f'192.0.2.{n}')
            self.finish()
        self.assertEqual(self.post(HTTP_X_FORWARDED_FOR='192.0.2.200').status_code, 429)

    def test_invalid_and_oversized_inputs_do_not_charge(self):
        for value in ['', ' ', 'x' * 2001, 123, [], {'role': 'system'}]:
            self.assertEqual(self.post(value).status_code, 400)
        self.assertEqual(self.post(request_id='bad').status_code, 400)
        self.assertEqual(chat.DAILY['count'], 0)

    def test_context_and_turn_limits(self):
        state = self.current()
        state.turns = [chat.Task('a', 'r', 'hello ' * 6001, text='Answer', status='complete')]
        self.assertEqual(self.post().status_code, 409)
        state.turns = [chat.Task(str(n), str(n), 'Question') for n in range(20)]
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(chat.DAILY['count'], 0)

    def test_csrf_and_http_method_protection(self):
        protected = Client(enforce_csrf_checks=True)
        protected.get('/api/personal-ai/state/')
        self.assertEqual(self.post(client=protected).status_code, 403)
        self.assertEqual(protected.post('/api/personal-ai/new-chat/', '{}', content_type='application/json').status_code, 403)
        token = protected.cookies['csrftoken'].value
        self.assertEqual(self.post(client=protected, HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(self.client.get('/api/personal-ai/chat/').status_code, 405)
        self.assertEqual(self.client.get('/api/personal-ai/new-chat/').status_code, 405)

    def test_malformed_json_and_configuration_override_rejected(self):
        for value in ['[]', '{', '"hello"', '{"message":"hi","request_id":"0123456789abcdef","model":"other"}', ' ' * 12001]:
            self.assertEqual(self.client.post('/api/personal-ai/chat/', value, content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post('/api/personal-ai/chat/', '{}', content_type='text/plain').status_code, 415)

    def test_missing_key_and_kill_switch(self):
        with patch.object(chat, 'api_key', return_value=''):
            self.assertFalse(self.client.get('/api/personal-ai/state/').json()['available'])
            self.assertEqual(self.post().status_code, 503)
        with override_settings(PERSONAL_AI_ENABLED=False):
            self.assertEqual(self.post().status_code, 503)
        self.assertEqual(chat.DAILY['count'], 0)

    def test_timeout_exception_hides_secrets_and_releases_slot(self):
        self.post()
        task = self.current().task
        with patch.object(chat, 'OpenAI', side_effect=TimeoutError('sk-private-do-not-echo')):
            chat.generate(self.current(), task, [])
        state = self.client.get('/api/personal-ai/state/').json()
        self.assertIn('too long', state['messages'][-1]['text'])
        self.assertNotIn('sk-private', json.dumps(state))
        self.assertEqual(chat.ACTIVE, 0)
        self.assertEqual(chat.DAILY['count'], 1)
        self.assertEqual(chat.make_input(self.current(), 'Retry'), [
            {'role': 'system', 'content': chat.SYSTEM_PROMPT}, {'role': 'user', 'content': 'Retry'}])

    def test_truncation_is_reported_without_increasing_output_limit(self):
        self.post()
        task = self.current().task
        stream = FakeStream([event('response.output_text.delta', delta='Incomplete sentence'),
            event('response.incomplete', response=NS(incomplete_details=NS(reason='max_output_tokens')))])
        with patch.object(chat, 'OpenAI') as sdk:
            sdk.return_value.responses.create.return_value = stream
            with self.assertLogs('portfolio.personal_ai_service', level='WARNING') as log:
                chat.generate(self.current(), task, [])
            self.assertIn('max_output_tokens=256', ''.join(log.output))
            self.assertEqual(sdk.return_value.responses.create.call_args.kwargs['max_output_tokens'], 256)
        message = chat.snapshot(self.current())['messages'][-1]
        self.assertEqual(message['status'], 'incomplete')
        self.assertIn('256-token', message['warning'])

    def test_expired_state_evicted_and_capacity_bounded(self):
        chat.STATES['old'] = chat.State(touched=time.monotonic() - 1801)
        self.client.get('/api/personal-ai/state/')
        self.assertNotIn('old', chat.STATES)
        with patch.object(chat, 'MAX_SESSIONS', len(chat.STATES)):
            self.assertEqual(Client().get('/api/personal-ai/state/').status_code, 503)

    def test_private_configuration_not_in_public_state(self):
        data = self.client.get('/api/personal-ai/state/')
        self.assertIn('no-store', data['Cache-Control'])
        for secret in ['test-not-a-real-key', chat.SYSTEM_PROMPT, 'vs_6b1a3cac790c8191bcc01b226b3ed575']:
            self.assertNotIn(secret, data.content.decode())

    def test_citation_markers_are_not_exposed_as_broken_links(self):
        self.assertEqual(chat.clean_text('A source.\ue200filecite\ue202turn0file0\ue201'), 'A source.')

    def test_raw_knowledge_base_not_publicly_served(self):
        self.assertEqual(self.client.get('/portfolio_chatbot/Hui_Wang_Personal_AI_Knowledge_Base.docx').status_code, 404)

    def test_late_cancelled_generation_cannot_replace_new_chat(self):
        self.post()
        state = self.current()
        old = state.task
        sid = self.client.session['personal_ai_id']

        class LateStream(FakeStream):
            def __iter__(stream):
                chat.reset(sid, state)
                chat.submit(sid, state, 'New question', 'a-new-request-id-0001', '127.0.0.1')
                yield event('response.output_text.delta', delta='Old answer that must not reappear')

        with patch.object(chat, 'OpenAI') as sdk:
            sdk.return_value.responses.create.return_value = LateStream([])
            chat.generate(state, old, [])
        snapshot = chat.snapshot(state)
        self.assertTrue(snapshot['busy'])
        self.assertEqual(snapshot['messages'][0]['text'], 'New question')
        self.assertNotIn('Old answer', json.dumps(snapshot))
        self.assertEqual(chat.ACTIVE, 1)

    def test_one_hundredth_request_reserves_last_global_slot(self):
        from datetime import datetime, timezone
        chat.DAILY.update(day=datetime.now(timezone.utc).date().isoformat(), count=99)
        self.assertEqual(self.post().status_code, 200)
        self.finish()
        self.assertEqual(chat.DAILY['count'], 100)
        self.assertEqual(self.post(request_id='another-request-id-0002').status_code, 429)

    @override_settings(PERSONAL_AI_TIMEOUT_SECONDS=.01)
    def test_slow_stream_hits_deadline_and_closes(self):
        self.post()
        state = self.current()
        task = state.task

        class SlowStream(FakeStream):
            def __iter__(stream):
                time.sleep(.02)
                yield event('response.output_text.delta', delta='Too late')

        stream = SlowStream([])
        with patch.object(chat, 'OpenAI') as sdk:
            sdk.return_value.responses.create.return_value = stream
            chat.generate(state, task, [])
        self.assertEqual(task.status, 'error')
        self.assertTrue(stream.closed)
        self.assertIsNone(state.task)
        self.assertEqual(chat.ACTIVE, 0)

