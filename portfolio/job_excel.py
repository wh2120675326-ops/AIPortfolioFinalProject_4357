"""Export cached records or append to a workbook explicitly chosen by the visitor."""
from __future__ import annotations

import copy
import io
import json
import math
from datetime import datetime, timezone
from urllib.parse import urlsplit

from django.core.exceptions import RequestDataTooBig
from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from . import job_search_web as web
from .integrations.job_search.core import HEADERS, job_row
from .integrations.job_search.services import AppError

XLSX_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class ExcelError(Exception):
    pass


def safe_text(value):
    # XML 1.0 text and Excel cell limits. Formula-looking text stays literal.
    value = web.redact(str(value if value is not None else ''))
    return ''.join(c for c in value if c in '\t\n\r' or 0x20 <= ord(c) <= 0xD7FF or
                   0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF)[:32767]


def rows_for(jobs, country, prompt):
    rows = []
    for job in jobs:
        if not job.get('id'):
            raise ExcelError('A listing has no provider ID. Search again before exporting.')
        row = job_row(job, country, prompt)
        for i, value in enumerate(row):
            if i in (5, 6):
                try:
                    number = float(value) if not isinstance(value, bool) else float('nan')
                    row[i] = number if math.isfinite(number) and number >= 0 else None
                except (ValueError, TypeError, OverflowError):
                    row[i] = None
            else:
                row[i] = safe_text(value)
        try:
            parts = urlsplit(row[10])
            if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
                row[10] = ''
        except ValueError:
            row[10] = ''
        rows.append(row)
    return rows


def add_row(sheet, values):
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        if isinstance(cell.value, str):
            cell.data_type = 's'  # Never interpret provider/model/search text as a formula.
    url = sheet.cell(sheet.max_row, 11)
    if url.value:
        url.hyperlink = url.value
        url.style = 'Hyperlink'


def new_workbook():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    book = Workbook()
    sheet = book.active
    sheet.title = 'Jobs'
    sheet.append(HEADERS)
    sheet.freeze_panes = 'A2'
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='0071E3')
        cell.alignment = Alignment(vertical='center')
    sheet.row_dimensions[1].height = 25
    for i, width in enumerate([23, 12, 40, 28, 30, 18, 18, 20, 20, 27, 50, 70, 60, 32, 23, 65], 1):
        sheet.column_dimensions[get_column_letter(i)].width = width
    return book


def workbook_bytes(rows):
    book = new_workbook()
    try:
        for row in rows:
            add_row(book['Jobs'], row)
        book['Jobs'].auto_filter.ref = book['Jobs'].dimensions
        output = io.BytesIO()
        book.save(output)
        return output.getvalue()
    finally:
        book.close()


def selected_rows(request, payload=None):
    if payload is None:
        if len(request.body) > 10000:
            raise ExcelError('The request is too large.')
        payload = json.loads(request.body)
    if not isinstance(payload, dict) or set(payload) - {'batch_id', 'positions', 'all'}:
        raise ExcelError('Send only the current batch ID and a selection.')
    batch = payload.get('batch_id')
    if not isinstance(batch, str) or not batch or len(batch) > 128:
        raise ExcelError('Search for jobs before exporting.')
    all_jobs = payload.get('all', False)
    if type(all_jobs) is not bool or (all_jobs and 'positions' in payload):
        raise ExcelError('Choose either all current results or selected positions.')
    with web.LOCK:
        _, state = web.get_state(request)
        if state is None or state.status == 'running':
            raise ExcelError('Wait for the current operation to finish before exporting.')
        session = state.job_session
        if not state.jobs or batch != state.batch_id or session is None:
            raise ExcelError('These results have expired. Search again before exporting.')
        positions = list(range(1, len(session.jobs) + 1)) if all_jobs else payload.get('positions')
        if (not isinstance(positions, list) or not 1 <= len(positions) <= 5 or
                any(type(i) is not int for i in positions)):
            raise ExcelError('Select between one and five current job positions.')
        jobs = copy.deepcopy(session.select(batch, positions))
        country, prompt = session.query.country, session.prompt
    return rows_for(jobs, country, prompt)


def failure(message, status=400):
    response = JsonResponse({'error': message}, status=status)
    response['X-Content-Type-Options'] = 'nosniff'
    return response


def excel_response(request):
    try:
        rows = selected_rows(request)
        response = HttpResponse(workbook_bytes(rows), content_type=XLSX_TYPE)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        response['Content-Disposition'] = f'attachment; filename="job-search-{stamp}.xlsx"'
        response['X-Content-Type-Options'] = 'nosniff'
        return response
    except (ExcelError, AppError) as exc:
        return failure(str(exc))
    except (ValueError, UnicodeError, RecursionError, RequestDataTooBig):
        return failure('Invalid request or workbook data. Download a new Excel file or contact the site owner.')
    except Exception:
        # Never send local paths, provider records, keys or traceback details to visitors.
        return failure('Excel storage is unavailable. Try downloading a new Excel file; contact the owner if this continues.', 503)


@never_cache
@csrf_protect
@require_POST
def export(request):
    return excel_response(request)


@never_cache
@csrf_protect
@require_POST
def append(request):
    return failure('Connect your own Excel workbook on the project page. Saving to the owner workbook has been retired.', 410)


def uploaded_workbook(request, allowed_fields):
    from .user_excel import MAX_FILE, UserWorkbook
    # Keep uploads in memory for this endpoint; never write a visitor's workbook to disk.
    if int(request.META.get('CONTENT_LENGTH') or 0) > MAX_FILE + 30000:
        raise ExcelError('Choose an .xlsx workbook no larger than 8 MiB.')
    if set(request.POST) - allowed_fields or (set(request.FILES) != {'workbook'} or len(request.FILES.getlist('workbook')) != 1):
        raise ExcelError('Provide one workbook and only the supported destination fields.')
    upload = request.FILES['workbook']
    if not upload.name.lower().endswith('.xlsx') or upload.size > MAX_FILE:
        raise ExcelError('Choose a standard .xlsx workbook no larger than 8 MiB.')
    return UserWorkbook(upload.read(MAX_FILE + 1))


def user_excel_response(request, inspect_only=False):
    try:
        allowed = set() if inspect_only else {'selection', 'target', 'mapping', 'sha256'}
        book = uploaded_workbook(request, allowed)
        if inspect_only:
            response = JsonResponse({'status': 'success', **book.inspect()})
        else:
            selection = request.POST.get('selection', '')
            if len(selection) > 10000 or len(request.POST.get('mapping', '')) > 5000:
                raise ExcelError('The selection or column mapping is too large.')
            rows = selected_rows(request, json.loads(selection))
            result, receipt = book.append(rows, request.POST.get('target'),
                                          json.loads(request.POST.get('mapping', '[]')),
                                          request.POST.get('sha256'))
            response = HttpResponse(result, content_type=XLSX_TYPE)
            response['Content-Disposition'] = 'attachment; filename="job-search-updated.xlsx"'
            response['X-Excel-Receipt'] = json.dumps(receipt, ensure_ascii=True)
        response['X-Content-Type-Options'] = 'nosniff'
        return response
    except (ExcelError, AppError) as exc:
        return failure(str(exc))
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError, RequestDataTooBig):
        return failure('Invalid workbook or destination. Reconnect a standard .xlsx workbook and review the column mapping.')
    except Exception:
        return failure('Unable to process this workbook. Your original file has not been changed by the server.', 503)


# CSRF middleware parses multipart data before the view. Set memory upload handlers
# before that parsing, then explicitly run CSRF protection inside the wrapper.
def memory_uploads(view):
    from django.views.decorators.csrf import csrf_exempt
    from django.core.files.uploadhandler import MemoryFileUploadHandler
    from .user_excel import MAX_FILE
    from functools import wraps
    class WorkbookMemoryHandler(MemoryFileUploadHandler):
        def handle_raw_input(self, input_data, META, content_length, boundary, encoding=None):
            self.activated = True
    protected = csrf_protect(view)
    @csrf_exempt
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        try:
            if int(request.META.get('CONTENT_LENGTH') or 0) > MAX_FILE + 30000:
                return failure('Choose an .xlsx workbook no larger than 8 MiB.', 413)
        except ValueError:
            return failure('Invalid upload length.')
        request.upload_handlers = [WorkbookMemoryHandler(request)]
        return protected(request, *args, **kwargs)
    return wrapped


@never_cache
@memory_uploads
@require_POST
def inspect_workbook(request):
    return user_excel_response(request, inspect_only=True)


@never_cache
@memory_uploads
@require_POST
def append_user_workbook(request):
    return user_excel_response(request)
