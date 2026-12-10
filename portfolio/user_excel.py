"""Inspect/append user-owned XLSX packages without resaving unrelated workbook parts."""
from __future__ import annotations

import hashlib
import io
import posixpath
import re
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZipFile, BadZipFile, ZIP_DEFLATED

from .job_excel import ExcelError
from .integrations.job_search.core import HEADERS

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
DOCREL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
MAX_FILE = 8 * 1024 * 1024
MAX_EXPANDED = 40 * 1024 * 1024
MAX_ROWS = 20000
MAX_COLUMNS = 64
ALIASES = {
    'job_id': ['job id', 'id', 'position id'], 'country': ['country code'],
    'title': ['job title', 'position', 'position title', 'role'],
    'company': ['employer', 'company name'], 'location': ['city', 'job location'],
    'salary_min': ['minimum salary', 'min salary'], 'salary_max': ['maximum salary', 'max salary'],
    'url': ['link', 'apply link', 'application link', 'job link', 'job url', 'application url'],
    'description': ['job description'], 'search_prompt': ['search request'],
}


def normalized(value):
    return re.sub(r'[^a-z0-9]', '', str(value).lower())


def suggested(label):
    for key in HEADERS:
        if normalized(label) in {normalized(x) for x in [key, *ALIASES.get(key, [])]}:
            return key
    return ''


def column(index):
    value = ''
    while index:
        index, remainder = divmod(index - 1, 26)
        value = chr(65 + remainder) + value
    return value


def column_index(reference):
    letters = re.match(r'[A-Z]+', reference)
    if not letters:
        raise ExcelError('The workbook contains an invalid cell reference.')
    result = 0
    for c in letters[0]:
        result = result * 26 + ord(c) - 64
    return result


def parse(data):
    try:
        decoded = data.decode('utf-8-sig')
    except UnicodeError as exc:
        raise ExcelError('Use an .xlsx workbook with UTF-8 XML parts.') from exc
    if '\x00' in decoded or '<!DOCTYPE' in decoded.upper() or '<!ENTITY' in decoded.upper():
        raise ExcelError('XML declarations with entities are not supported.')
    try:
        return ET.fromstring(decoded)
    except ET.ParseError as exc:
        raise ExcelError('This workbook contains invalid XML.') from exc


def part_path(base, target):
    path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join(posixpath.dirname(base), target))
    if path.startswith('../') or not path.startswith('xl/'):
        raise ExcelError('This workbook contains an unsupported relationship.')
    return path


def prefix(xml, name):
    match = re.search(r'<((?:[A-Za-z_][\w.-]*:)?)' + name + r'\b', xml)
    if not match:
        raise ExcelError('This workbook uses an unsupported worksheet layout.')
    return match[1]


def insert_nodes(xml, name, nodes):
    p = prefix(xml, name)
    opening = re.search(r'<' + re.escape(p + name) + r'\b[^>]*>', xml)
    if opening[0].endswith('/>'):
        return xml[:opening.start()] + opening[0][:-2] + '>' + nodes + f'</{p}{name}>' + xml[opening.end():]
    closing = f'</{p}{name}>'
    return xml.replace(closing, nodes + closing, 1)


def set_ref(xml, tag, value):
    pattern = r'(<(?:[A-Za-z_][\w.-]*:)?' + tag + r'\b[^>]*\bref=)([\'"])[^\'"]*\2'
    return re.sub(pattern, lambda m: m[1] + quoteattr(value), xml, count=1)


class UserWorkbook:
    def __init__(self, data):
        if not data or len(data) > MAX_FILE:
            raise ExcelError('Choose an .xlsx workbook no larger than 8 MiB.')
        self.data = data
        self.digest = hashlib.sha256(data).hexdigest()
        try:
            with ZipFile(io.BytesIO(data)) as archive:
                info = archive.infolist()
                names = [i.filename for i in info]
                if (len(info) > 1000 or len(names) != len(set(names)) or
                        sum(i.file_size for i in info) > MAX_EXPANDED or
                        any(i.flag_bits & 1 or i.filename.startswith('/') or '..' in i.filename.split('/') for i in info)):
                    raise ExcelError('This workbook exceeds the supported package limits.')
                if any('vbaproject' in name.lower() or name.startswith('_xmlsignatures/') for name in names):
                    raise ExcelError('Macro-enabled or digitally signed workbooks are not supported. Use a standard .xlsx copy.')
                self.parts = {i.filename: archive.read(i) for i in info}
                self.info = info
        except (BadZipFile, RuntimeError, KeyError) as exc:
            raise ExcelError('Choose a valid, unencrypted .xlsx workbook.') from exc
        try:
            self.workbook = parse(self.parts['xl/workbook.xml'])
            self.rels = parse(self.parts['xl/_rels/workbook.xml.rels'])
            content = parse(self.parts['[Content_Types].xml'])
        except KeyError as exc:
            raise ExcelError('This file is not an Excel workbook.') from exc
        if self.workbook.tag != f'{{{NS}}}workbook' or any('macroEnabled' in str(x.attrib) for x in content):
            raise ExcelError('Use a standard .xlsx workbook without macros.')
        protection = self.workbook.find(f'{{{NS}}}workbookProtection')
        if protection is not None and (any(protection.get(k, '').lower() in ('1', 'true') for k in ('lockStructure', 'lockWindows', 'lockRevision')) or protection.get('workbookPassword')):
            raise ExcelError('This workbook is protected. Connect an unprotected copy.')
        self.shared = []
        if 'xl/sharedStrings.xml' in self.parts:
            strings = parse(self.parts['xl/sharedStrings.xml'])
            self.shared = [''.join(t.text or '' for t in item.iter(f'{{{NS}}}t')) for item in strings]
        relationships = {r.get('Id'): r for r in self.rels}
        self.sheets = {}
        for sheet in self.workbook.findall(f'{{{NS}}}sheets/{{{NS}}}sheet'):
            rel = relationships.get(sheet.get(f'{{{DOCREL}}}id'))
            if rel is None or rel.get('TargetMode') == 'External' or not rel.get('Type', '').endswith('/worksheet'):
                continue
            path = part_path('xl/workbook.xml', rel.get('Target', ''))
            if path not in self.parts:
                raise ExcelError('A worksheet is missing from this workbook.')
            self.sheets[sheet.get('name')] = (path, sheet.get('state', 'visible') == 'visible')
        if not self.sheets or len(self.sheets) > 30:
            raise ExcelError('Connect a workbook with between 1 and 30 worksheets.')

    def sheet_info(self, name):
        path, visible = self.sheets[name]
        sheet = parse(self.parts[path])
        data = sheet.find(f'{{{NS}}}sheetData')
        rows = [] if data is None else list(data)
        last = max((int(r.get('r', '0')) for r in rows), default=0)
        cells = {}
        width = 0
        for row in rows:
            if row.get('r') != '1':
                continue
            for cell in row.findall(f'{{{NS}}}c'):
                index = column_index(cell.get('r', ''))
                width = max(width, index)
                cells[index] = self.value(cell)
        nonempty = any(self.value(c) not in ('', None) or c.find(f'{{{NS}}}f') is not None for r in rows for c in r.findall(f'{{{NS}}}c'))
        empty = not nonempty
        # Nonempty sheets must have headers in row 1; users can choose a new tab instead.
        labels = [str(cells.get(i, ''))[:160] for i in range(1, min(width, MAX_COLUMNS) + 1)]
        reason = ''
        if not visible:
            reason = 'Hidden worksheet. Choose a visible worksheet or create a new one.'
        elif sheet.find(f'{{{NS}}}sheetProtection') is not None and sheet.find(f'{{{NS}}}sheetProtection').get('sheet', '1').lower() not in ('0', 'false'):
            reason = 'Protected worksheet. Choose another worksheet.'
        elif last > MAX_ROWS or width > MAX_COLUMNS:
            reason = 'This worksheet exceeds the 20,000-row / 64-column limit.'
        elif empty and (last > 0 or sheet.find(f'{{{NS}}}autoFilter') is not None):
            reason = 'This empty sheet has a preformatted layout. Choose a new worksheet to preserve it.'
        elif not empty and not any(labels):
            reason = 'Column headers must be in row 1. Choose a new worksheet instead.'
        elif sheet.find(f'{{{NS}}}mergeCells') is not None:
            reason = 'Merged cells are not supported as an append destination. Choose a new worksheet.'
        return {'name': name, 'empty': empty, 'last_row': last, 'columns': labels,
                'mapping': [suggested(v) for v in labels], 'available': not reason, 'reason': reason}, sheet

    def inspect(self):
        existing = {n.casefold() for n in self.sheets}
        name = 'Job Search Results'
        counter = 2
        while name.casefold() in existing:
            name = f'Job Search Results {counter}'
            counter += 1
        return {'sha256': self.digest, 'fields': HEADERS, 'new_sheet_name': name,
                'worksheets': [self.sheet_info(name)[0] for name in self.sheets]}

    def value(self, cell):
        if cell.get('t') == 'inlineStr':
            return ''.join(t.text or '' for t in cell.iter(f'{{{NS}}}t'))
        value = cell.find(f'{{{NS}}}v')
        if value is None:
            return ''
        if cell.get('t') == 's':
            try:
                return self.shared[int(value.text)]
            except (ValueError, TypeError, IndexError) as exc:
                raise ExcelError('The workbook contains an invalid shared string.') from exc
        return value.text or ''

    def add_sheet(self, name):
        ids = {r.get('Id') for r in self.rels}
        number = 1
        while f'rId{number}' in ids:
            number += 1
        path_number = 1
        while f'xl/worksheets/sheet{path_number}.xml' in self.parts:
            path_number += 1
        path = f'xl/worksheets/sheet{path_number}.xml'
        workbook_xml = self.parts['xl/workbook.xml'].decode('utf-8-sig')
        p = prefix(workbook_xml, 'sheets')
        sheet_id = max(int(s.get('sheetId')) for s in self.workbook.findall(f'{{{NS}}}sheets/{{{NS}}}sheet')) + 1
        node = f'<{p}sheet name={quoteattr(name)} sheetId="{sheet_id}" xmlns:r="{DOCREL}" r:id="rId{number}"/>'
        self.parts['xl/workbook.xml'] = insert_nodes(workbook_xml, 'sheets', node).encode()
        rel_xml = self.parts['xl/_rels/workbook.xml.rels'].decode('utf-8-sig')
        p = prefix(rel_xml, 'Relationships')
        node = f'<{p}Relationship Id="rId{number}" Type="{DOCREL}/worksheet" Target="worksheets/sheet{path_number}.xml"/>'
        self.parts['xl/_rels/workbook.xml.rels'] = insert_nodes(rel_xml, 'Relationships', node).encode()
        types = self.parts['[Content_Types].xml'].decode('utf-8-sig')
        p = prefix(types, 'Types')
        node = f'<{p}Override PartName="/{path}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        self.parts['[Content_Types].xml'] = insert_nodes(types, 'Types', node).encode()
        self.parts[path] = f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{NS}"><dimension ref="A1:P1"/><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><sheetData/></worksheet>'.encode()
        self.sheets[name] = (path, True)
        return path

    def append(self, rows, target, mapping, expected_digest):
        if expected_digest != self.digest:
            raise ExcelError('The workbook changed after it was connected. Reconnect it and review the destination again.')
        if target == '__new__':
            name = self.inspect()['new_sheet_name']
            path = self.add_sheet(name)
        elif isinstance(target, str) and target in self.sheets:
            name, path = target, self.sheets[target][0]
        else:
            raise ExcelError('Choose a worksheet from the connected workbook.')
        details, sheet = self.sheet_info(name)
        if not details['available']:
            raise ExcelError(details['reason'])
        empty = details['empty']
        if empty:
            labels, mapping, last = HEADERS, HEADERS, 0
        else:
            labels, last = details['columns'], details['last_row']
            if (not isinstance(mapping, list) or len(mapping) != len(labels) or
                    any(type(v) is not str or v not in ['', *HEADERS] for v in mapping) or
                    'title' not in mapping or 'url' not in mapping):
                raise ExcelError('Map at least Job Title and Application Link to your existing columns, or choose a new worksheet.')
        seen, keys = set(), None
        if 'job_id' in mapping and 'country' in mapping:
            keys = mapping.index('job_id') + 1, mapping.index('country') + 1
            for row in sheet.findall(f'{{{NS}}}sheetData/{{{NS}}}row'):
                if row.get('r') == '1':
                    continue
                values = {column_index(c.get('r', '')): self.value(c) for c in row.findall(f'{{{NS}}}c')}
                seen.add((values.get(keys[0], ''), values.get(keys[1], '')))
        added = []
        for values in rows:
            record = dict(zip(HEADERS, values))
            key = (record['job_id'], record['country'])
            if keys and key in seen:
                continue
            if keys:
                seen.add(key)
            added.append([record.get(source) if source else None for source in mapping])
        if last + len(added) + int(empty) > MAX_ROWS:
            raise ExcelError('The destination worksheet has reached its 20,000-row limit.')
        if not added:
            return self.data, {'added': 0, 'duplicates': len(rows), 'sheet': name, 'deduplication': bool(keys)}
        xml = self.parts[path].decode('utf-8-sig')
        p = prefix(xml, 'worksheet')
        next_row = last + 1
        nodes = []
        hyperlinks = []
        if empty:
            added_with_headers = [labels, *added]
        else:
            added_with_headers = added
        for row in added_with_headers:
            cells = []
            for index, value in enumerate(row, 1):
                if value is None:
                    continue
                ref = f'{column(index)}{next_row}'
                if isinstance(value, (int, float)):
                    cell = f'<{p}c r="{ref}" t="n"><{p}v>{value}</{p}v></{p}c>'
                else:
                    cell = f'<{p}c r="{ref}" t="inlineStr"><{p}is><{p}t xml:space="preserve">{escape(str(value))}</{p}t></{p}is></{p}c>'
                cells.append(cell)
                if mapping[index - 1] == 'url' and isinstance(value, str) and value.startswith('https://'):
                    hyperlinks.append((ref, value))
            nodes.append(f'<{p}row r="{next_row}">' + ''.join(cells) + f'</{p}row>')
            next_row += 1
        xml = insert_nodes(xml, 'sheetData', ''.join(nodes))
        ref = f'A1:{column(len(labels))}{next_row - 1}'
        xml = set_ref(xml, 'dimension', ref)
        if empty:
            filter_node = f'<{p}autoFilter ref="{ref}"/>'
            # New/empty destination: insert after sheetData in schema order.
            xml = xml.replace(f'</{p}sheetData>', f'</{p}sheetData>' + filter_node, 1)
        elif sheet.find(f'{{{NS}}}autoFilter') is not None:
            old_ref = sheet.find(f'{{{NS}}}autoFilter').get('ref')
            if old_ref == f'A1:{column(len(labels))}{last}':
                xml = set_ref(xml, 'autoFilter', ref)
        # Extend any full-width table ending at the prior last row, preserving all other parts.
        rel_path = posixpath.join(posixpath.dirname(path), '_rels', posixpath.basename(path) + '.rels')
        rel_xml = self.parts.get(rel_path, f'<Relationships xmlns="{REL}"/>'.encode()).decode('utf-8-sig')
        rel_tree = parse(rel_xml.encode())
        for relation in rel_tree:
            if relation.get('Type', '').endswith('/table') and relation.get('TargetMode') != 'External':
                table_path = part_path(path, relation.get('Target', ''))
                table_xml = self.parts[table_path].decode('utf-8-sig')
                table = parse(self.parts[table_path])
                if table.get('ref') == f'A1:{column(len(labels))}{last}':
                    if table.get('totalsRowCount', '0') != '0':
                        raise ExcelError('Tables with a totals row are not supported as an append destination. Choose a new worksheet.')
                    self.parts[table_path] = set_ref(set_ref(table_xml, 'table', ref), 'autoFilter', ref).encode()
        if hyperlinks:
            rp = prefix(rel_xml, 'Relationships')
            ids = {r.get('Id') for r in rel_tree}
            links = []
            for cell, url in hyperlinks:
                i = 1
                while f'rId{i}' in ids:
                    i += 1
                identifier = f'rId{i}'
                ids.add(identifier)
                rel_xml = insert_nodes(rel_xml, 'Relationships', f'<{rp}Relationship Id="{identifier}" Type="{DOCREL}/hyperlink" Target={quoteattr(url)} TargetMode="External"/>')
                links.append(f'<{p}hyperlink ref="{cell}" xmlns:r="{DOCREL}" r:id="{identifier}"/>')
            if sheet.find(f'{{{NS}}}hyperlinks') is not None:
                xml = insert_nodes(xml, 'hyperlinks', ''.join(links))
            else:
                node = f'<{p}hyperlinks>' + ''.join(links) + f'</{p}hyperlinks>'
                anchor = re.search(r'<'+re.escape(p)+r'(?:printOptions|pageMargins|pageSetup|headerFooter|rowBreaks|colBreaks|customProperties|cellWatches|ignoredErrors|smartTags|drawing|legacyDrawing|legacyDrawingHF|picture|oleObjects|controls|webPublishItems|tableParts|extLst)\b', xml)
                index = anchor.start() if anchor else xml.index(f'</{p}worksheet>')
                xml = xml[:index] + node + xml[index:]
            self.parts[rel_path] = rel_xml.encode()
        self.parts[path] = xml.encode()
        output = io.BytesIO()
        with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
            old_names = set()
            for info in self.info:
                archive.writestr(info, self.parts[info.filename])
                old_names.add(info.filename)
            for part, data in self.parts.items():
                if part not in old_names:
                    archive.writestr(part, data)
        return output.getvalue(), {'added': len(added), 'duplicates': len(rows) - len(added),
                                  'sheet': name, 'deduplication': bool(keys)}
