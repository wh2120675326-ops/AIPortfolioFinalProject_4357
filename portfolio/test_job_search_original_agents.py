# Original offline tests, adapted only for the vendored import path.
import json
import unittest
from unittest.mock import MagicMock, patch

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from portfolio.integrations.job_search.agents import JobSession, build_agents
from portfolio.integrations.job_search.core import SearchQuery
from portfolio.integrations.job_search.services import AppError


class ToolModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, id='call1'):
    return AIMessage(content='', tool_calls=[{'name': name, 'args': args, 'id': id}])


def session():
    return JobSession(batch_id='batch', prompt='Python in Austin',
                      query=SearchQuery(country='us', keywords='Python developer', location='Austin',
                                        salary_min=None, salary_max=None, full_time=None,
                                        permanent=None, max_days_old=None, unsupported_requirements=[]),
                      jobs=[{'id': 'real1', 'title': 'Python Developer'},
                            {'id': 'real2', 'title': 'Python Engineer'}])


def agents(state, approve=lambda _: False, writer_messages=None, chat_messages=None):
    writer = ToolModel(responses=writer_messages or [AIMessage(content='done')])
    chat = ToolModel(responses=chat_messages or [AIMessage(content='hello')])
    with patch('portfolio.integrations.job_search.agents.model', side_effect=[writer, chat]):
        return build_agents(state, approve=approve)


class AgentTests(unittest.TestCase):
    def test_cache_rejects_stale_or_invalid_selection(self):
        state = session()
        for batch, positions in [('old', [1]), ('batch', [0]), ('batch', [3]), ('batch', [1, 1]), ('batch', [])]:
            with self.subTest(positions=positions):
                with self.assertRaises(AppError):
                    state.select(batch, positions)

    @patch('portfolio.integrations.job_search.agents.required', return_value='sheet-id')
    @patch('portfolio.integrations.job_search.agents.write_sheet')
    @patch('portfolio.integrations.job_search.agents.open_sheet')
    def test_cancel_never_writes(self, opening, write, required):
        _, _, tools = agents(session())
        result = tools['save_selected_jobs'].invoke({'batch_id': 'batch', 'positions': [1]})
        self.assertEqual(result['status'], 'cancelled')
        write.assert_not_called()

    @patch('portfolio.integrations.job_search.agents.write_sheet', return_value=1)
    @patch('portfolio.integrations.job_search.agents.open_sheet')
    def test_two_agent_graph_delegates_only_cached_selection(self, opening, write):
        opening.return_value.id = 12
        chat, _, _ = agents(session(), approve=lambda _: True,
            writer_messages=[call('save_selected_jobs', {'batch_id': 'batch', 'positions': [2]}),
                             AIMessage(content='saved')],
            chat_messages=[call('update_google_sheet', {'batch_id': 'batch', 'positions': [2]}),
                           AIMessage(content='已保存')])
        with patch('portfolio.integrations.job_search.agents.required', return_value='sheet-id'):
            result = chat.invoke({'messages': [{'role': 'user', 'content': '保存第2条'}]})
        self.assertEqual(result['messages'][-1].content, '已保存')
        self.assertEqual(write.call_count, 1)
        self.assertEqual(write.call_args.args[0], [{'id': 'real2', 'title': 'Python Engineer'}])
        receipt = json.loads(result['messages'][-2].content)
        self.assertEqual(receipt['added'], 1)

    @patch('portfolio.integrations.job_search.agents.write_sheet')
    def test_fake_subagent_success_is_not_a_receipt(self, write):
        _, _, tools = agents(session(), writer_messages=[AIMessage(content='成功保存了100条')])
        result = json.loads(tools['update_google_sheet'].invoke({'batch_id': 'batch', 'positions': [1]}))
        self.assertIn('error', result)
        write.assert_not_called()

    @patch('portfolio.integrations.job_search.agents.filter_jobs', side_effect=lambda jobs, *_: jobs)
    @patch('portfolio.integrations.job_search.agents.fetch_jobs', return_value=[{'id': 'new', 'title': 'Engineer'}])
    @patch('portfolio.integrations.job_search.agents.parse_prompt')
    @patch('portfolio.integrations.job_search.agents.write_sheet')
    def test_search_tool_graph_caches_but_never_writes(self, write, parse, fetch, filtering):
        state = session()
        parse.return_value = state.query
        chat, _, _ = agents(state, chat_messages=[
            call('search_jobs', {'requirements': 'Python in Austin', 'save_results': False}), AIMessage(content='找到职位')])
        first = chat.invoke({'messages': [{'role': 'user', 'content': '查职位'}]})
        self.assertEqual(state.jobs[0]['id'], 'new')
        self.assertNotEqual(state.batch_id, 'batch')
        write.assert_not_called()
        # Second turn receives prior human/tool/AI messages, preserving conversation.
        second = chat.invoke({'messages': first['messages'] + [{'role': 'user', 'content': '记住这些条件'}]})
        self.assertGreater(len(second['messages']), len(first['messages']))

    @patch('portfolio.integrations.job_search.agents.parse_prompt', side_effect=RuntimeError('secret'))
    def test_failed_search_invalidates_previous_batch(self, parse):
        state = session()
        _, _, tools = agents(state)
        result = tools['search_jobs'].invoke({'requirements': 'new request'})
        self.assertEqual(state.jobs, [])
        self.assertEqual(state.batch_id, '')
        self.assertNotIn('secret', result['error'])


class AutoSaveTests(unittest.TestCase):
    @patch('portfolio.integrations.job_search.agents.required', return_value='sheet-id')
    @patch('portfolio.integrations.job_search.agents.uuid4')
    @patch('portfolio.integrations.job_search.agents.open_sheet')
    @patch('portfolio.integrations.job_search.agents.write_sheet', return_value=1)
    @patch('portfolio.integrations.job_search.agents.filter_jobs', side_effect=lambda jobs, *_: jobs)
    @patch('portfolio.integrations.job_search.agents.fetch_jobs', return_value=[{'id': 'adzuna1', 'title': 'Python Developer'}])
    @patch('portfolio.integrations.job_search.agents.parse_prompt')
    @patch('builtins.input', side_effect=AssertionError('Unexpected confirmation prompt'))
    def test_search_automatically_delegates_and_saves_without_confirmation(
            self, input_mock, parse, fetch, filtering, write, opening, uuid, required):
        state = JobSession()
        parse.return_value = session().query
        uuid.return_value.hex = 'batch'
        opening.return_value.id = 12
        chat, _, _ = agents(state, approve=None,
            writer_messages=[call('save_selected_jobs', {'batch_id': 'batch', 'positions': [1]}),
                             AIMessage(content='Saved')],
            chat_messages=[call('search_jobs', {'requirements': 'Python in Austin'}),
                           AIMessage(content='Found and saved one job')])
        result = chat.invoke({'messages': [{'role': 'user', 'content': 'Find Python jobs in Austin'}]})
        receipt = json.loads(result['messages'][-2].content)['save_receipt']
        self.assertEqual(receipt['status'], 'success')
        self.assertEqual(receipt['added'], 1)
        self.assertEqual(write.call_args.args[0][0]['id'], 'adzuna1')
        input_mock.assert_not_called()
