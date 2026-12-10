"""Offline Excel checks. User-owned workbook requests never write an owner file."""
import io
import json
from unittest.mock import patch
from zipfile import ZipFile

from django.test import Client, SimpleTestCase, override_settings
from openpyxl import Workbook, load_workbook

from . import job_excel as excel, job_search_web as web
from .integrations.job_search.agents import JobSession
from .integrations.job_search.core import HEADERS
from .test_job_search_web import query

API = '/projects/langchain-agent/api/'
EXPORT = '/projects/langchain-agent/excel/export/'
APPEND = '/projects/langchain-agent/excel/append/'


@override_settings(DEBUG=True, JOB_SEARCH_SAVE_ENABLED=False, JOB_SEARCH_FIXED_EXCEL_ENABLED=False,
                   JOB_SEARCH_LOAD_LOCAL_ENV=False)
class JobExcelTests(SimpleTestCase):
    def setUp(self):
        web.STATES.clear()
        self.ready = patch.object(web, 'readiness', return_value=(False, False))
        self.ready.start()
        self.addCleanup(self.ready.stop)
        self.addCleanup(web.STATES.clear)
        self.client.get(API)
        self.state = next(iter(web.STATES.values()))
        self.state.job_session = JobSession(batch_id='batch', prompt='Python jobs', query=query(), jobs=[
            {'id': '001', 'title': '=HYPERLINK("bad")', 'company': {'display_name': '+Company'},
             'description': '<b>Real cached text</b>', 'redirect_url': 'https://example.com/jobs/001',
             'salary_min': 60000, 'salary_max': float('nan')},
            {'id': '002', 'title': 'Developer', 'redirect_url': 'https://user:secret@example.com/job'},
            {'id': '003', 'title': 'Analyst', 'redirect_url': 'javascript:alert(1)'},
        ])
        self.state.jobs = web.public_jobs(self.state.job_session)
        self.state.batch_id = 'batch'
        self.payload = {'batch_id': 'batch', 'positions': [1, 2]}

    def post(self, url, payload=None, client=None):
        return (client or self.client).post(url, data=json.dumps(self.payload if payload is None else payload), content_type='application/json')

    def book(self, response):
        self.assertEqual(response.status_code, 200, response.content[:200])
        return load_workbook(io.BytesIO(response.content))

    def test_download_selected_independent_of_all_saving_and_search_switches(self):
        response = self.post(EXPORT)
        book = self.book(response)
        self.addCleanup(book.close)
        rows = list(book['Jobs'].values)
        self.assertEqual(rows[0], tuple(HEADERS))
        self.assertEqual([row[0] for row in rows[1:]], ['001', '002'])
        self.assertEqual(rows[1][5], 60000)
        self.assertIsNone(rows[1][6])
        self.assertEqual(rows[1][11], 'Real cached text')
        self.assertEqual(book['Jobs']['C2'].data_type, 's')
        self.assertEqual(book['Jobs']['D2'].value, '+Company')
        self.assertTrue(book['Jobs']['K2'].hyperlink.target.startswith('https://'))
        self.assertIsNone(book['Jobs']['K3'].hyperlink)
        with ZipFile(io.BytesIO(response.content)) as archive:
            self.assertNotIn(b'<f>', archive.read('xl/worksheets/sheet1.xml'))
        self.assertIn('no-store', response['Cache-Control'])
        self.assertIn('.xlsx', response['Content-Disposition'])
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(self.post(APPEND).status_code, 410)
        self.assertEqual(self.post(EXPORT).status_code, 200)

    def test_download_all_current_results_without_selection(self):
        book = self.book(self.post(EXPORT, {'batch_id': 'batch', 'all': True}))
        self.addCleanup(book.close)
        self.assertEqual(book['Jobs'].max_row, 4)
        self.assertIsNone(book['Jobs']['K4'].value)

    def test_reject_invalid_stale_or_browser_supplied_records(self):
        for payload in [[], {}, {'batch_id': 'old', 'positions': [1]},
                        {'batch_id': 'batch', 'positions': [1, 1]},
                        {'batch_id': 'batch', 'positions': [True]},
                        {'batch_id': 'batch', 'positions': [{}]},
                        {'batch_id': 'batch', 'positions': [0]},
                        {'batch_id': 'batch', 'positions': [4]},
                        {'batch_id': 'batch', 'positions': []},
                        {'batch_id': 'batch', 'positions': '1'},
                        {'batch_id': 'batch', 'all': 'true'},
                        {'batch_id': 'batch', 'all': True, 'positions': [1]},
                        {**self.payload, 'path': '/tmp/arbitrary.xlsx'},
                        {**self.payload, 'jobs': [{'title': 'Forged'}]}]:
            with self.subTest(payload=payload):
                self.assertEqual(self.post(EXPORT, payload).status_code, 400)
        self.assertEqual(self.client.post(EXPORT, data='{bad', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(EXPORT, data=b'x' * 10001, content_type='application/json').status_code, 400)

    def test_other_sessions_expired_results_and_busy_operations_are_blocked(self):
        self.assertEqual(self.post(EXPORT, client=Client()).status_code, 400)
        self.state.status = 'running'
        self.assertEqual(self.post(EXPORT).status_code, 400)
        self.state.status = 'done'
        self.state.batch_id = 'new-batch'
        self.assertEqual(self.post(EXPORT).status_code, 400)

    def test_csrf_required_for_both_actions(self):
        client = Client(enforce_csrf_checks=True)
        for url in [EXPORT, APPEND]:
            self.assertEqual(self.post(url, client=client).status_code, 403)
            self.assertEqual(self.client.get(url).status_code, 405)

    def test_secret_and_illegal_xml_text_are_safe(self):
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'private-secret-value'}):
            value = excel.safe_text('private-secret-value\x00\ud800=SUM(A1:A2)')
        self.assertEqual(value, '[redacted]=SUM(A1:A2)')

    def test_job_page_contains_independent_controls(self):
        # Rendering this include avoids database fixtures and any external API call.
        from django.template.loader import render_to_string
        html = render_to_string('portfolio/job_search_detail.html', {'csrf_token': 'offline-test-token'})
        for name in ['data-select-all', 'data-export-selected', 'data-export-all', 'data-append-excel', 'data-connect-excel', 'data-upload-excel', 'data-target-sheet']:
            self.assertIn(name, html)


from django.core.files.uploadedfile import SimpleUploadedFile
from .user_excel import UserWorkbook, ExcelError
from openpyxl.worksheet.table import Table
from openpyxl.chart import BarChart, Reference
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED

INSPECT = '/projects/langchain-agent/excel/inspect/'
USER_APPEND = '/projects/langchain-agent/excel/append-user/'


def workbook_data(custom=False):
    book = Workbook()
    sheet = book.active
    sheet.title = 'Existing Tracker'
    if custom:
        sheet.append(['Notes', 'Application Link', 'Position', 'Employer', 'Job ID', 'Country', 'Salary'])
        sheet.append(['Keep my notes', 'https://example.com/old', 'Old role', 'Owner Company', 'old', 'us', '=40+2'])
        sheet.add_table(Table(displayName='ExistingJobs', ref='A1:G2'))
    else:
        sheet.append(['Original figures', 'Value'])
        sheet.append(['Keep original formula', '=40+2'])
        chart = BarChart()
        chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=2), titles_from_data=True)
        sheet.add_chart(chart, 'D2')
    output = io.BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


@override_settings(DEBUG=True, JOB_SEARCH_LOAD_LOCAL_ENV=False, JOB_SEARCH_SAVE_ENABLED=False)
class UserWorkbookTests(SimpleTestCase):
    setUp = JobExcelTests.setUp
    book = JobExcelTests.book

    def send(self, url, data, fields=None, client=None, **kwargs):
        upload = SimpleUploadedFile('my-tracker.xlsx', data, content_type=excel.XLSX_TYPE)
        return (client or self.client).post(url, {'workbook': upload, **(fields or {})}, **kwargs)

    def fields(self, data, target='__new__', mapping=None):
        return {'selection': json.dumps(self.payload), 'sha256': UserWorkbook(data).digest,
                'target': target, 'mapping': json.dumps(mapping or [])}

    def test_inspect_suggests_existing_headers_without_storing_file(self):
        data = workbook_data(custom=True)
        response = self.send(INSPECT, data)
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result['fields'], HEADERS)
        self.assertEqual(result['worksheets'][0]['mapping'], ['', 'url', 'title', 'company', 'job_id', 'country', ''])
        self.assertEqual(result['worksheets'][0]['last_row'], 2)
        self.assertEqual(result['sha256'], UserWorkbook(data).digest)
        self.assertIn('no-store', response['Cache-Control'])

    def test_append_new_worksheet_preserves_all_other_parts_formulas_and_charts(self):
        data = workbook_data()
        response = self.send(USER_APPEND, data, self.fields(data))
        book = self.book(response)
        self.addCleanup(book.close)
        self.assertEqual(book.sheetnames, ['Existing Tracker', 'Job Search Results'])
        self.assertEqual(book['Existing Tracker']['B2'].value, '=40+2')
        sheet = book['Job Search Results']
        self.assertEqual(sheet.max_row, 3)
        self.assertEqual(sheet['C2'].data_type, 's')
        self.assertTrue(sheet['C2'].value.startswith('='))
        self.assertEqual(sheet['K2'].hyperlink.target, 'https://example.com/jobs/001')
        receipt = json.loads(response['X-Excel-Receipt'])
        self.assertEqual(receipt['added'], 2)
        allowed = {'xl/workbook.xml', 'xl/_rels/workbook.xml.rels', '[Content_Types].xml'}
        with ZipFile(io.BytesIO(data)) as original, ZipFile(io.BytesIO(response.content)) as updated:
            for name in original.namelist():
                if name not in allowed:
                    self.assertEqual(original.read(name), updated.read(name), name)

    def test_append_into_custom_columns_extends_table_and_deduplicates(self):
        data = workbook_data(custom=True)
        mapping = ['', 'url', 'title', 'company', 'job_id', 'country', 'salary_min']
        response = self.send(USER_APPEND, data, self.fields(data, 'Existing Tracker', mapping))
        book = self.book(response)
        self.addCleanup(book.close)
        sheet = book.active
        self.assertEqual(sheet['G2'].value, '=40+2')
        self.assertIsNone(sheet['A3'].value)
        self.assertEqual(sheet['B3'].hyperlink.target, 'https://example.com/jobs/001')
        self.assertEqual(sheet['C3'].data_type, 's')
        self.assertEqual(sheet['D3'].value, '+Company')
        self.assertEqual(sheet['E3'].value, '001')
        self.assertEqual(sheet.tables['ExistingJobs'].ref, 'A1:G4')
        repeated = self.send(USER_APPEND, response.content, self.fields(response.content, 'Existing Tracker', mapping))
        self.assertEqual(json.loads(repeated['X-Excel-Receipt'])['duplicates'], 2)
        self.assertEqual(repeated.content, response.content)

    def test_mapping_without_ids_appends_and_reports_no_deduplication(self):
        data = workbook_data(custom=True)
        fields = self.fields(data, 'Existing Tracker', ['', 'url', 'title', 'company', '', '', ''])
        response = self.send(USER_APPEND, data, fields)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(json.loads(response['X-Excel-Receipt'])['deduplication'])
        fields['mapping'] = json.dumps([''] * 7)
        self.assertEqual(self.send(USER_APPEND, data, fields).status_code, 400)
        fields['mapping'] = json.dumps(['url', 'title', 'forged_field'])
        self.assertEqual(self.send(USER_APPEND, data, fields).status_code, 400)

    def test_file_fingerprint_session_batch_and_destination_are_validated(self):
        data = workbook_data()
        for fields in [{**self.fields(data), 'sha256': 'wrong'},
                       {**self.fields(data), 'selection': json.dumps({'batch_id': 'stale', 'positions': [1]})},
                       {**self.fields(data), 'target': 'Unknown'},
                       {**self.fields(data), 'path': '/private/other-file.xlsx'},
                       {**self.fields(data), 'selection': json.dumps({**self.payload, 'jobs': [{'title': 'Forged'}]})}]:
            with self.subTest(fields=fields):
                self.assertEqual(self.send(USER_APPEND, data, fields).status_code, 400)
        self.assertEqual(self.send(USER_APPEND, data, self.fields(data), client=Client()).status_code, 400)

    def test_csrf_required_and_valid_token_works_for_both_upload_routes(self):
        client = Client(enforce_csrf_checks=True)
        client.get(API)
        token = client.cookies['csrftoken'].value
        data = workbook_data()
        for url in [INSPECT, USER_APPEND]:
            self.assertEqual(self.send(url, data, self.fields(data) if url == USER_APPEND else {}, client=client).status_code, 403)
        self.assertEqual(self.send(INSPECT, data, client=client, HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(self.client.get(INSPECT).status_code, 405)
        self.assertEqual(self.client.get(USER_APPEND).status_code, 405)

    def test_invalid_and_oversized_packages_or_xml_entities_are_rejected(self):
        self.assertEqual(self.send(INSPECT, b'not a workbook').status_code, 400)
        self.assertEqual(self.send(INSPECT, b'x' * (8 * 1024 * 1024 + 1)).status_code, 400)
        self.assertEqual(self.send(INSPECT, workbook_data(), {'unexpected': 'value'}).status_code, 400)
        data = workbook_data()
        output = io.BytesIO()
        with ZipFile(io.BytesIO(data)) as original, ZipFile(output, 'w') as modified:
            for item in original.infolist():
                content = original.read(item)
                if item.filename == 'xl/workbook.xml':
                    content = b'<!DOCTYPE x [<!ENTITY leak SYSTEM "file:///private/secret">]>' + content
                modified.writestr(item, content)
        self.assertEqual(self.send(INSPECT, output.getvalue()).status_code, 400)

    def test_large_valid_upload_is_memory_only_and_does_not_use_temp_file(self):
        output = io.BytesIO()
        with ZipFile(io.BytesIO(workbook_data())) as original, ZipFile(output, 'w') as modified:
            for info in original.infolist():
                modified.writestr(info, original.read(info))
            modified.writestr('xl/opaque-data.bin', b'X' * (3 * 1024 * 1024))
        from django.core.files.uploadhandler import TemporaryFileUploadHandler
        with patch.object(TemporaryFileUploadHandler, 'new_file', side_effect=AssertionError('must not write to disk')):
            self.assertEqual(self.send(INSPECT, output.getvalue()).status_code, 200)

    def test_protected_hidden_merged_destinations_preserved_and_new_sheet_is_possible(self):
        book = Workbook()
        book.active.title = 'Protected'
        book.active.append(['Job Title', 'Application Link'])
        book.active.protection.sheet = True
        hidden = book.create_sheet('Hidden')
        hidden.sheet_state = 'hidden'
        merged = book.create_sheet('Merged')
        merged.merge_cells('A1:B1')
        out = io.BytesIO()
        book.save(out)
        book.close()
        data = out.getvalue()
        meta = self.send(INSPECT, data).json()
        self.assertTrue(all(not s['available'] for s in meta['worksheets']))
        self.assertEqual(self.send(USER_APPEND, data, self.fields(data, 'Protected', ['title', 'url'])).status_code, 400)
        self.assertEqual(self.send(USER_APPEND, data, self.fields(data)).status_code, 200)

    def test_prefixed_xml_namespaces_and_unicode_sheet_names(self):
        data = workbook_data()
        out = io.BytesIO()
        with ZipFile(io.BytesIO(data)) as original, ZipFile(out, 'w') as modified:
            for info in original.infolist():
                value = original.read(info)
                if info.filename in ['xl/workbook.xml', 'xl/worksheets/sheet1.xml']:
                    value = ET.tostring(ET.fromstring(value), encoding='utf-8')
                modified.writestr(info, value)
        data = out.getvalue()
        response = self.send(USER_APPEND, data, self.fields(data))
        book = self.book(response)
        book.close()

    def test_unexpected_server_errors_are_sanitized_and_download_remains_available(self):
        data = workbook_data()
        with patch.object(UserWorkbook, 'append', side_effect=RuntimeError('/private/secret-key')):
            response = self.send(USER_APPEND, data, self.fields(data))
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('/private/secret', response.content.decode())
        self.assertEqual(JobExcelTests.post(self, EXPORT).status_code, 200)
