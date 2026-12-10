/* Job content is untrusted: use text nodes, never inject provider/model HTML. */
(() => {
  const root = document.querySelector('[data-job-search]');
  if (!root) return;
  const get = (name) => root.querySelector(`[data-${name}]`);
  const form = get('search-form'), prompt = get('prompt');
  const search = get('search'), save = get('save'), clear = get('clear');
  const conversation = get('conversation'), results = get('results');
  let state = {}, localBusy = false, polling = false, cardsKey = '', messagesKey = '', excelBusy = '', workbookBusy = false;
  const selectAll = get('select-all'), exportSelected = get('export-selected');
  const exportAll = get('export-all');
  const positions = () => [...results.querySelectorAll('input:checked')].map(box => Number(box.value));
  function excelError(message) {
    get('excel-error').textContent = message || ''; get('excel-error').hidden = !message;
  }
  const reconnect = document.createElement('button');
  reconnect.type = 'button'; reconnect.className = 'button button-secondary';
  reconnect.textContent = 'Reconnect'; reconnect.hidden = true;
  get('status').after(reconnect);
  const text = (tag, value, className = '') => {
    const node = document.createElement(tag); node.textContent = value; node.className = className; return node;
  };
  function errors(message) {
    get('error').textContent = message || ''; get('error').hidden = !message;
  }
  function controls() {
    const agentBusy = localBusy || state.status === 'running';
    const busy = agentBusy || Boolean(excelBusy) || workbookBusy;
    root.setAttribute('aria-busy', String(busy));
    search.disabled = busy || !state.search_ready;
    clear.disabled = busy || !state.status;
    save.disabled = busy || !state.save_ready || !results.querySelector('input:checked');
    const boxes = [...results.querySelectorAll('input')], count = positions().length;
    for (const box of boxes) box.disabled = busy;
    selectAll.disabled = busy || !boxes.length;
    selectAll.checked = boxes.length > 0 && count === boxes.length;
    selectAll.indeterminate = count > 0 && count < boxes.length;
    get('selection-count').textContent = `${count} of ${boxes.length} selected`;
    exportSelected.disabled = busy || !count;
    exportAll.disabled = busy || !boxes.length;
    exportSelected.textContent = excelBusy === 'selected' ? 'Creating Excel…' : 'Download Selected Jobs (.xlsx)';
    exportAll.textContent = excelBusy === 'all' ? 'Creating Excel…' : 'Download All Current Jobs (.xlsx)';
    search.textContent = agentBusy && state.operation !== 'save' ? 'Searching…' : 'Search Jobs';
    save.textContent = agentBusy && state.operation === 'save' ? 'Saving…' : 'Save Selected Jobs to Google Sheets';
    root.dispatchEvent(new CustomEvent('job-search-state', {detail: {batch: state.batch_id, positions: positions(), busy: agentBusy || Boolean(excelBusy)}}));
  }
  function salary(job) {
    const amount = (n) => n === null ? null : new Intl.NumberFormat('en-US', {maximumFractionDigits: 0}).format(n);
    const lo = amount(job.salary_min), hi = amount(job.salary_max);
    if (lo === null && hi === null) return 'Salary not provided';
    const marker = job.salary_is_predicted === '1' ? 'Estimated salary' : job.salary_is_predicted === '0'
      ? 'Salary (not marked as estimated; not independently verified)' : 'Salary (estimate status not provided)';
    return `${marker}: ${lo ?? 'Not provided'} – ${hi ?? 'Not provided'} per year, local currency (${job.country.toUpperCase()})`;
  }
  function render(data) {
    state = data; reconnect.hidden = true;
    get('config').textContent = data.configuration_note || '';
    get('save-note').textContent = data.save_note || '';
    const mk = JSON.stringify(data.messages || []);
    if (mk !== messagesKey) {
      messagesKey = mk; conversation.replaceChildren();
      if (!data.messages?.length) conversation.append(text('p', 'Tell me what kind of job you are looking for and where you would like to work.', 't-body muted'));
      for (const item of data.messages || []) {
        const message = document.createElement('div'); message.className = `job-message job-message-${item.role}`;
        message.append(text('p', item.role === 'user' ? 'You' : 'Job Search Agent', 'eyebrow muted'));
        message.append(text('p', item.text, 't-body-reduced job-message-text'));
        conversation.append(message);
      }
    }
    const ck = JSON.stringify([data.batch_id, data.jobs]);
    if (ck !== cardsKey) {
      cardsKey = ck; results.replaceChildren();
      get('excel-receipt').textContent = ''; excelError('');
      for (const job of data.jobs || []) {
        const card = document.createElement('article'); card.className = 'job-card stack';
        const label = document.createElement('label'); label.className = 'job-selection';
        const box = document.createElement('input'); box.type = 'checkbox'; box.value = job.position;
        box.setAttribute('aria-label', `Select job ${job.position}: ${job.title || 'Untitled listing'}`);
        label.append(box, text('span', `Select job ${job.position}`, 't-body-reduced'));
        card.append(label, text('h4', job.title || 'Title not provided', 't-eyebrow'));
        card.append(text('p', `${job.company || 'Company not provided'} · ${job.location || 'Location not provided'}`, 't-body-reduced muted'));
        card.append(text('p', salary(job), 't-body-reduced'));
        if (job.contract_type || job.contract_time) card.append(text('p', [job.contract_type, job.contract_time].filter(Boolean).join(' / '), 't-body-reduced muted'));
        if (job.created) card.append(text('p', `Published: ${job.created}`, 't-caption muted'));
        if (job.description) card.append(text('p', job.description, 't-body-reduced'));
        if (job.match_reason) card.append(text('p', `Match review: ${job.match_reason}`, 't-body-reduced muted'));
        if (job.url) {
          try {
            const url = new URL(job.url);
            if (url.protocol === 'https:') {
              const link = text('a', 'View listing / Apply on source ↗', 'link-more t-body-reduced');
              link.href = url.href; link.target = '_blank'; link.rel = 'noopener noreferrer'; card.append(link);
            }
          } catch (_) { /* An invalid provider link is not offered as an action. */ }
        }
        results.append(card);
      }
    }
    get('count').textContent = data.batch_id ? `${data.jobs.length} listing${data.jobs.length === 1 ? '' : 's'} passed review.` : 'Search to see real listings.';
    get('status').textContent = data.status === 'running' ? (data.progress || 'Working…')
      : data.status === 'done' && data.batch_id && !data.jobs.length ? 'No listings passed review. Try broader supported criteria.' : '';
    get('receipt').textContent = data.receipt?.status === 'success'
      ? `Save confirmed by the tool: ${data.receipt.added} added, ${data.receipt.duplicates} duplicates skipped.` : '';
    errors(data.request_error || data.error); controls();
  }
  async function api(body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(root.dataset.apiUrl, {
        method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: body ? {'Content-Type': 'application/json', 'X-CSRFToken': form.querySelector('[name=csrfmiddlewaretoken]').value} : {},
        body: body ? JSON.stringify(body) : undefined,
      });
      if (!(response.headers.get('content-type') || '').includes('application/json')) throw new Error('Non-JSON response');
      const data = await response.json();
      if (!data.status) throw new Error(data.error || 'Service unavailable');
      return data;
    } finally { clearTimeout(timer); }
  }
  function connectionError() {
    errors(state.operation === 'save'
      ? 'Connection interrupted. Reconnect to check the save before retrying; it may have completed.'
      : 'Unable to reach the service. Reconnect to check its status before submitting again.');
    reconnect.hidden = false;
  }
  async function poll() {
    if (polling) return;
    polling = true;
    let failures = 0;
    while (state.status === 'running') {
      await new Promise(resolve => setTimeout(resolve, 1500));
      try { render(await api()); failures = 0; }
      catch (_) { if (++failures >= 3) { connectionError(); break; } }
    }
    polling = false;
  }
  async function submit(body) {
    localBusy = true; errors(''); controls();
    try {
      render(await api(body));
      if (body.action === 'chat' && state.status === 'running' && !state.request_error) prompt.value = '';
    } catch (_) {
      connectionError();
      // Never repeat a POST automatically. Recover via read-only status instead.
      try { render(await api()); } catch (_) { connectionError(); }
    } finally { localBusy = false; controls(); }
    if (state.status === 'running') poll();
  }
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (localBusy || excelBusy || workbookBusy || state.status === 'running') return;
    const message = prompt.value.trim();
    if (!message || message.length > 2000) { errors('Enter a job search request between 1 and 2,000 characters.'); prompt.focus(); return; }
    submit({action: 'chat', message});
  });
  async function excelAction(mode) {
    if (excelBusy || localBusy || workbookBusy || state.status === 'running') return;
    const payload = {batch_id: state.batch_id, ...(mode === 'all' ? {all: true} : {positions: positions()})};
    excelBusy = mode; excelError(''); get('excel-receipt').textContent = ''; controls();
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 30000);
    try {
      const response = await fetch(root.dataset.exportUrl, {
        method: 'POST', credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': form.querySelector('[name=csrfmiddlewaretoken]').value},
        body: JSON.stringify(payload),
      });
      const kind = response.headers.get('content-type') || '';
      if (kind.includes('application/json')) {
        const data = await response.json();
        throw new Error(data.error || 'Excel download failed.');
      } else {
        if (!response.ok || !kind.includes('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')) {
          throw new Error('The Excel service returned an unexpected response. Please try again.');
        }
        const blob = await response.blob(), url = URL.createObjectURL(blob);
        const link = document.createElement('a'); link.href = url;
        const match = (response.headers.get('content-disposition') || '').match(/filename="(job-search-[0-9-]+\.xlsx)"/);
        link.download = match ? match[1] : 'job-search-results.xlsx';
        document.body.append(link); link.click(); link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 60000);
        get('excel-receipt').textContent = 'Your Excel file is ready. The download has been started.';
      }
    } catch (error) {
      excelError(error.name === 'AbortError' || error instanceof TypeError
        ? 'Unable to download Excel. Check your connection and try again.'
        : error.message);
    } finally { clearTimeout(timer); excelBusy = ''; controls(); }
  }
  exportSelected.addEventListener('click', () => excelAction('selected'));
  exportAll.addEventListener('click', () => excelAction('all'));
  root.addEventListener('job-workbook-busy', event => { workbookBusy = Boolean(event.detail); controls(); });
  selectAll.addEventListener('change', () => {
    for (const box of results.querySelectorAll('input')) box.checked = selectAll.checked;
    controls();
  });
  results.addEventListener('change', controls);
  clear.addEventListener('click', () => submit({action: 'clear'}));
  save.addEventListener('click', () => {
    const positions = [...results.querySelectorAll('input:checked')].map(box => Number(box.value));
    if (positions.length) submit({action: 'save', batch_id: state.batch_id, positions});
  });
  reconnect.addEventListener('click', async () => {
    try { render(await api()); if (state.status === 'running') poll(); } catch (_) { connectionError(); }
  });
  api().then(data => { render(data); if (data.status === 'running') poll(); }).catch(connectionError);
})();
