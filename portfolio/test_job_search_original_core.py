# Original offline tests, adapted only for the vendored import path.
import unittest
from unittest.mock import patch, MagicMock

from portfolio.integrations.job_search.core import HEADERS, SearchQuery, new_rows, search_params, validate_sheet
from portfolio.integrations.job_search.__main__ import main
from portfolio.integrations.job_search.services import AppError, fetch_jobs, write_sheet, filter_jobs, MatchDecision


def query(**kwargs):
    return SearchQuery(**dict(country='us', keywords='python developer', location=None,
                              salary_min=None, salary_max=None, full_time=None,
                              permanent=None, max_days_old=None,
                              unsupported_requirements=[], **kwargs))


class CoreTests(unittest.TestCase):
    def test_zero_salary_not_dropped(self):
        q = query()
        q.salary_min = 0
        self.assertEqual(search_params(q, 20)['salary_min'], 0)
        self.assertNotIn('full_time', search_params(q, 20))

    def test_dedupe_country_and_batch(self):
        jobs = [{'id': '1'}, {'id': '2', 'title': '<b>Engineer</b>'}, {'id': '2'}, {}]
        rows = new_rows(jobs, 'us', '=user input', [HEADERS, ['1', 'us']])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], 'Engineer')
        self.assertEqual(rows[0][12], '=user input')
        self.assertEqual(len(new_rows([{'id': '1'}], 'gb', '', [HEADERS, ['1', 'us']])), 1)

    def test_header_mismatch_refused(self):
        with self.assertRaises(ValueError):
            new_rows([{'id': '1'}], 'us', '', [['existing data']])

    @patch('portfolio.integrations.job_search.services.required', return_value='secret')
    @patch('portfolio.integrations.job_search.services.requests.Session')
    def test_pagination(self, session, required):
        response = MagicMock(ok=True)
        response.json.return_value = {'results': [{'id': str(i)} for i in range(50)]}
        second = MagicMock(ok=True)
        second.json.return_value = {'results': [{'id': '50'}]}
        client = session.return_value.__enter__.return_value
        client.get.side_effect = [response, second]
        self.assertEqual(len(fetch_jobs(query(), 51)), 51)
        self.assertEqual(client.get.call_count, 2)

    @patch('portfolio.integrations.job_search.services.required', return_value='secret')
    @patch('portfolio.integrations.job_search.services.requests.Session')
    def test_http_error_does_not_expose_key(self, session, required):
        session.return_value.__enter__.return_value.get.return_value = MagicMock(ok=False, status_code=401)
        with self.assertRaises(AppError) as result:
            fetch_jobs(query(), 20)
        self.assertNotIn('secret', str(result.exception))

    @patch('portfolio.integrations.job_search.services.Path.is_file', return_value=True)
    @patch('portfolio.integrations.job_search.services.required', return_value='placeholder')
    @patch('portfolio.integrations.job_search.services.google_client')
    def test_sheet_append_raw_and_no_overwrite(self, service, required, is_file):
        sheet = service.return_value.open_by_key.return_value.get_worksheet_by_id.return_value
        sheet.get_all_values.return_value = [HEADERS, ['1', 'us']]
        count = write_sheet([{'id': '1'}, {'id': '2', 'title': '=HYPERLINK("bad")'}], query(), 'prompt')
        self.assertEqual(count, 1)
        self.assertEqual(sheet.append_rows.call_args.kwargs['value_input_option'], 'RAW')
        self.assertEqual(sheet.append_rows.call_args.args[0][0][0], '2')
        sheet.update.assert_not_called()


class PipelineTests(unittest.TestCase):
    @patch('portfolio.integrations.job_search.__main__.filter_jobs', side_effect=lambda jobs, *_: jobs)
    @patch('portfolio.integrations.job_search.__main__.write_sheet')
    @patch('portfolio.integrations.job_search.__main__.fetch_jobs', return_value=[{'id': '1'}])
    @patch('portfolio.integrations.job_search.__main__.parse_prompt')
    @patch('sys.argv', ['job_search', 'Python jobs', '--dry-run'])
    def test_dry_run_never_writes(self, parse, fetch, write, filtering):
        parse.return_value = query()
        self.assertEqual(main(), 0)
        fetch.assert_called_once()
        write.assert_not_called()

    @patch('portfolio.integrations.job_search.__main__.write_sheet')
    @patch('portfolio.integrations.job_search.__main__.fetch_jobs')
    @patch('portfolio.integrations.job_search.__main__.parse_prompt')
    @patch('sys.argv', ['job_search', 'remote Python jobs', '--dry-run'])
    def test_unsupported_filter_stops_before_search(self, parse, fetch, write):
        q = query()
        q.unsupported_requirements = ['remote work']
        parse.return_value = q
        self.assertEqual(main(), 2)
        fetch.assert_not_called()
        write.assert_not_called()


class RegressionTests(unittest.TestCase):
    def test_empty_sheet_representations(self):
        for existing in ([], [[]], [['']], [['', ''], []]):
            with self.subTest(existing=existing):
                self.assertTrue(validate_sheet(existing))
                self.assertEqual(len(new_rows([{'id': '1'}], 'us', '', existing)), 1)

    def test_data_below_blank_header_is_not_empty(self):
        with self.assertRaises(ValueError):
            validate_sheet([[], ['important existing data']])

    def test_padded_header_and_salary_flag(self):
        self.assertFalse(validate_sheet([HEADERS + ['', '']]))
        rows = new_rows([{'id': '1', 'salary_is_predicted': 1}], 'us', '', [])
        self.assertEqual(rows[0][HEADERS.index('salary_is_predicted')], '1')
        self.assertEqual(len(rows[0]), len(HEADERS))

    def test_empty_sheet_gets_header_in_same_append(self):
        sheet = MagicMock()
        sheet.get_all_values.return_value = [[]]
        self.assertEqual(write_sheet([{'id': '1'}], query(), '', sheet=sheet), 1)
        self.assertEqual(sheet.append_rows.call_args.args[0][0], HEADERS)
        sheet.update.assert_not_called()

    @patch('portfolio.integrations.job_search.__main__.parse_prompt')
    @patch('portfolio.integrations.job_search.__main__.fetch_jobs')
    @patch('portfolio.integrations.job_search.__main__.open_sheet', side_effect=AppError('bad header'))
    @patch('sys.argv', ['job_search', 'python jobs', '--batch'])
    def test_preflight_before_paid_calls(self, opening, fetch, parse):
        self.assertEqual(main(), 1)
        parse.assert_not_called()
        fetch.assert_not_called()

    @patch('portfolio.integrations.job_search.__main__.write_sheet')
    @patch('portfolio.integrations.job_search.__main__.filter_jobs', return_value=[])
    @patch('portfolio.integrations.job_search.__main__.fetch_jobs', return_value=[{'id': '1'}])
    @patch('portfolio.integrations.job_search.__main__.parse_prompt')
    @patch('portfolio.integrations.job_search.__main__.open_sheet')
    @patch('sys.argv', ['job_search', 'python jobs', '--batch'])
    def test_rejected_results_never_written(self, opening, parse, fetch, filtering, write):
        parse.return_value = query()
        self.assertEqual(main(), 0)
        write.assert_not_called()

    @patch('portfolio.integrations.job_search.services.required', return_value='fake')
    @patch('portfolio.integrations.job_search.services.ChatPromptTemplate')
    @patch('portfolio.integrations.job_search.services.ChatOpenAI')
    def test_matching_only_accepts_supported_decisions(self, model, template, required):
        chain = template.from_messages.return_value.__or__.return_value
        chain.invoke.side_effect = [MatchDecision(matches=False, reason='Wrong job function'),
                                    MatchDecision(matches=True, reason='Python developer in Austin')]
        jobs = [{'id': '1', 'title': 'Node.js developer'}, {'id': '2', 'title': 'Python developer'}]
        accepted = filter_jobs(jobs, query(), 'Python developer')
        self.assertEqual([j['id'] for j in accepted], ['2'])
        self.assertEqual(accepted[0]['match_reason'], 'Python developer in Austin')


if __name__ == '__main__':
    unittest.main()
