/* User-selected workbook connection. No credentials or workbook bytes in browser storage. */
(() => {
  const root = document.querySelector('[data-job-search]');
  if (!root) return;
  const get = name => root.querySelector(`[data-${name}]`);
  const connect = get('connect-excel'), upload = get('upload-excel'), input = get('workbook-file');
  const disconnect = get('disconnect-excel'), target = get('target-sheet'), confirm = get('append-confirm');
  const append = get('append-excel'), copy = get('append-copy'), recover = get('recover-workbook');
  let connected = null, busy = false, search = {positions: [], busy: false}, pending = null;
  const direct = window.isSecureContext && typeof window.showOpenFilePicker === 'function';
  connect.hidden = !direct;
  function message(name, value) { get(name).textContent = value; }
  function error(value) { message('workbook-error', value || ''); get('workbook-error').hidden = !value; }
  function make(tag, value) { const el = document.createElement(tag); el.textContent = value; return el; }
  function controls() {
    const locked = busy || search.busy;
    connect.disabled = locked; upload.disabled = locked; input.disabled = locked;
    disconnect.hidden = !connected; disconnect.disabled = locked;
    target.disabled = locked; confirm.disabled = locked;
    const invalid = !connected || !confirm.checked || !search.positions.length || !destinationAvailable();
    append.disabled = locked || invalid; copy.disabled = locked || invalid;
    append.textContent = busy ? 'Working…' : connected?.handle ? 'Append & Save to Connected Excel' : 'Append & Download Updated Copy';
    copy.hidden = !connected?.handle;
    for (const select of get('column-mapping').querySelectorAll('select')) select.disabled = locked;
    recover.hidden = !pending; recover.disabled = locked;
  }
  function setBusy(value) {
    busy = value;
    root.dispatchEvent(new CustomEvent('job-workbook-busy', {detail: value}));
    controls();
  }
  function destinationAvailable() {
    if (!connected) return false;
    return target.value === '__new__' || Boolean(connected.meta.worksheets.find(s => s.name === target.value)?.available);
  }
  function destination() {
    const sheet = connected?.meta.worksheets.find(s => s.name === target.value);
    return {sheet, mapping: [...get('column-mapping').querySelectorAll('select')].map(s => s.value)};
  }
  function renderDestination() {
    confirm.checked = false;
    const area = get('column-mapping'); area.replaceChildren();
    if (!connected) return;
    const {sheet} = destination();
    if (!sheet || sheet.empty) {
      message('target-note', sheet ? `Append using the complete job schema in empty worksheet “${sheet.name}”.`
        : `Create “${connected.meta.new_sheet_name}” inside this workbook. Existing worksheets stay in place.`);
    } else {
      message('target-note', sheet.available ? `Append after row ${sheet.last_row} in “${sheet.name}”. Review the column matches below.` : sheet.reason);
      if (sheet.available) sheet.columns.forEach((heading, i) => {
        const label = document.createElement('label'); label.className = 't-caption';
        label.append(make('span', `${heading || '(blank header)'} · Column ${i + 1}`));
        const select = document.createElement('select');
        select.setAttribute('aria-label', `Job field for column ${i + 1}: ${heading || 'blank header'}`);
        const empty = make('option', 'Leave new cells blank'); empty.value = ''; select.append(empty);
        for (const field of connected.meta.fields) {
          const option = make('option', field.replaceAll('_', ' ')); option.value = field; select.append(option);
        }
        select.value = sheet.mapping[i] || '';
        select.addEventListener('change', () => { confirm.checked = false; controls(); });
        label.append(select); area.append(label);
      });
    }
    controls();
  }
  async function request(url, data) {
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 30000);
    try {
      const response = await fetch(url, {method: 'POST', credentials: 'same-origin', cache: 'no-store',
        signal: controller.signal, headers: {'X-CSRFToken': root.querySelector('[name=csrfmiddlewaretoken]').value}, body: data});
      if ((response.headers.get('content-type') || '').includes('application/json')) {
        const payload = await response.json();
        if (!response.ok || payload.status !== 'success') throw new Error(payload.error || 'Workbook request failed.');
        return payload;
      }
      if (!response.ok) throw new Error('The workbook service returned an unexpected response.');
      return response;
    } finally { clearTimeout(timer); }
  }
  async function inspect(file, handle, preferredTarget) {
    if (!file.name.toLowerCase().endsWith('.xlsx') || file.size > 8 * 1024 * 1024) {
      throw new Error('Choose a standard .xlsx workbook no larger than 8 MiB.');
    }
    const data = new FormData(); data.append('workbook', file, file.name);
    const meta = await request(root.dataset.inspectUrl, data);
    if (!meta.worksheets || !meta.sha256) throw new Error('Unable to inspect this workbook.');
    connected = {file, handle, meta};
    target.replaceChildren();
    const newSheet = make('option', `New worksheet: ${meta.new_sheet_name}`); newSheet.value = '__new__'; target.append(newSheet);
    for (const sheet of meta.worksheets) {
      const option = make('option', `${sheet.name}${sheet.available ? '' : ' (unavailable)'}`);
      option.value = sheet.name; option.disabled = !sheet.available; target.append(option);
    }
    // Prefer the existing project schema when reconnecting an already exported workbook.
    const exact = meta.worksheets.find(s => s.available && !s.empty && JSON.stringify(s.columns) === JSON.stringify(meta.fields));
    target.value = meta.worksheets.some(s => s.name === preferredTarget && s.available) ? preferredTarget : exact?.name || '__new__';
    get('workbook-options').hidden = false;
    message('workbook-status', handle ? `Connected: ${file.name}. Appends write back to this file after your browser permits access.`
      : `Connected copy: ${file.name}. Each append downloads an updated copy; the original file is not overwritten.`);
    renderDestination();
  }
  function download(blob, name) {
    const url = URL.createObjectURL(blob), link = document.createElement('a');
    link.href = url; link.download = name; document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  async function digest(file) {
    const bytes = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
    return [...new Uint8Array(bytes)].map(n => n.toString(16).padStart(2, '0')).join('');
  }
  function failure(e) {
    return e.name === 'AbortError' ? 'The workbook request was cancelled or timed out. New Excel downloads remain available.'
      : e instanceof TypeError ? 'Unable to reach the workbook service. Check your connection and try again.' : e.message;
  }
  connect.addEventListener('click', async () => {
    if (busy || search.busy) return;
    setBusy(true); error('');
    try {
      const [handle] = await window.showOpenFilePicker({multiple: false, types: [{description: 'Excel Workbook (.xlsx)', accept: {'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx']}}]});
      await inspect(await handle.getFile(), handle); pending = null;
      message('workbook-receipt', '');
    } catch (e) { if (e.name !== 'AbortError') error(failure(e)); }
    finally { setBusy(false); }
  });
  upload.addEventListener('click', () => { if (!busy && !search.busy) { input.value = ''; input.click(); } });
  input.addEventListener('change', async () => {
    if (!input.files[0] || busy || search.busy) return;
    setBusy(true); error('');
    try { await inspect(input.files[0], null); pending = null; message('workbook-receipt', ''); }
    catch (e) { error(failure(e)); }
    finally { input.value = ''; setBusy(false); }
  });
  disconnect.addEventListener('click', () => {
    connected = null; pending = null; confirm.checked = false; input.value = '';
    get('workbook-options').hidden = true; get('column-mapping').replaceChildren(); target.replaceChildren();
    message('workbook-status', 'Workbook disconnected. New Excel downloads remain available.');
    message('workbook-receipt', ''); error(''); controls();
  });
  target.addEventListener('change', renderDestination);
  confirm.addEventListener('change', controls);
  root.addEventListener('job-search-state', event => { search = event.detail; controls(); });
  async function appendJobs(forceCopy) {
    if (busy || search.busy || !connected || !confirm.checked || !search.positions.length) return;
    const connection = connected, selected = {batch_id: search.batch, positions: [...search.positions]};
    const {sheet, mapping} = destination(), selectedTarget = target.value;
    if (sheet && !sheet.empty && (!mapping.includes('title') || !mapping.includes('url'))) {
      error('Map Job Title and Application Link to your columns, or choose a new worksheet.'); return;
    }
    setBusy(true); error(''); message('workbook-receipt', ''); pending = null;
    let stream = null;
    try {
      // Request write access while still handling the user's explicit click.
      if (connection.handle && !forceCopy && await connection.handle.requestPermission({mode: 'readwrite'}) !== 'granted') {
        throw new Error('Write permission was not granted. You can use “Append & Download Updated Copy” instead.');
      }
      const file = connection.handle ? await connection.handle.getFile() : connection.file;
      if (connection.handle && await digest(file) !== connection.meta.sha256) {
        throw new Error('This file changed outside the page. Reconnect it and review the destination before appending.');
      }
      const data = new FormData(); data.append('workbook', file, file.name);
      data.append('selection', JSON.stringify(selected)); data.append('target', selectedTarget);
      data.append('mapping', JSON.stringify(mapping)); data.append('sha256', connection.meta.sha256);
      const response = await request(root.dataset.userAppendUrl, data);
      if (typeof response.blob !== 'function' || !(response.headers.get('content-type') || '').includes('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')) {
        throw new Error('The service did not return an Excel workbook.');
      }
      const blob = await response.blob(), receipt = JSON.parse(response.headers.get('X-Excel-Receipt') || '{}');
      if (!Number.isInteger(receipt.added) || !Number.isInteger(receipt.duplicates)) throw new Error('The append receipt is missing. Reconnect before retrying.');
      const copyName = file.name.replace(/\.xlsx$/i, '') + '-updated.xlsx';
      const update = {blob, name: copyName};
      if (connection.handle && !forceCopy && receipt.added > 0) {
        pending = update;
        stream = await connection.handle.createWritable({mode: 'exclusive'});
        if (await digest(await connection.handle.getFile()) !== connection.meta.sha256) {
          throw new Error('The file changed while preparing the update. Reconnect before writing. A prepared copy is available for manual review.');
        }
        await stream.write(blob); await stream.close(); stream = null; pending = null;
      } else if (forceCopy || !connection.handle) {
        download(blob, copyName);
      }
      const mode = connection.handle && !forceCopy ? 'Saved to your connected Excel' : 'Updated copy prepared; download started';
      message('workbook-receipt', `${mode}: ${receipt.added} added, ${receipt.duplicates} duplicates skipped in “${receipt.sheet}”.${receipt.deduplication ? '' : ' Duplicate skipping is off because Job ID and Country are not both mapped.'}`);
      confirm.checked = false;
      // A downloaded copy becomes the next in-page base. Direct connection re-reads disk.
      try {
        const updated = connection.handle && !forceCopy ? await connection.handle.getFile() : new File([blob], file.name, {type: blob.type});
        await inspect(updated, forceCopy ? null : connection.handle, receipt.sheet);
        // Keep the user's explicit column choices for repeated appends to this sheet.
        if (sheet && !sheet.empty && mapping.length === get('column-mapping').querySelectorAll('select').length) {
          [...get('column-mapping').querySelectorAll('select')].forEach((select, i) => { select.value = mapping[i]; });
        }
      } catch (_) {
        connected = null; get('workbook-options').hidden = true;
        message('workbook-status', 'The append completed. Reconnect the updated workbook before appending again.');
      }
    } catch (e) {
      if (stream) { try { await stream.abort(); } catch (_) { /* Do not claim a write succeeded. */ } }
      error(failure(e) + (pending ? ' You can download the prepared update below.' : ''));
    } finally { setBusy(false); }
  }
  append.addEventListener('click', () => appendJobs(false));
  copy.addEventListener('click', () => appendJobs(true));
  recover.addEventListener('click', () => { if (pending && !busy) download(pending.blob, pending.name); });
  controls();
})();
