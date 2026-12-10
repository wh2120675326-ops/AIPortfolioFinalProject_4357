/* Original binary feature vectors go to Django; no predictions are simulated. */
(() => {
  const root = document.querySelector('[data-ml-demo]');
  if (!root) return;
  const get = key => root.querySelector(`[data-${key}]`);
  const form = get('ml-form'), fields = [...form.querySelectorAll('[data-feature]')];
  const button = get('ml-predict'), load = get('load-sample'), reset = get('ml-reset');
  const select = get('sample-select'), status = get('ml-status'), error = get('ml-error');
  const result = get('ml-result'), runtime = get('ml-runtime');
  const consoleField = form.querySelector('[data-feature="console"]');
  const consoleStatus = get('console-status'), advanced = get('ml-advanced');
  let busy = false, sampleIndex = null;
  const node = (tag, value, className = '') => {
    const element = document.createElement(tag); element.textContent = value; element.className = className; return element;
  };
  function showError(message) { error.textContent = message || ''; error.hidden = !message; }
  function working(value, message = '') {
    busy = value; root.setAttribute('aria-busy', String(value));
    button.disabled = value; load.disabled = value; reset.disabled = value; select.disabled = value;
    fields.forEach(field => field.disabled = value);
    status.textContent = message; button.textContent = value ? 'Please wait…' : 'Predict Rating';
  }
  function clearPrediction() { result.replaceChildren(); result.hidden = true; showError(''); }
  async function request(url, body) {
    const controller = new AbortController(); const timer = setTimeout(() => controller.abort(), 60000);
    try {
      const response = await fetch(url, {method: body ? 'POST' : 'GET', credentials: 'same-origin',
        headers: body ? {'Content-Type': 'application/json', 'X-CSRFToken': form.querySelector('[name=csrfmiddlewaretoken]').value} : {},
        body: body ? JSON.stringify(body) : undefined, signal: controller.signal, cache: 'no-store'});
      if (!(response.headers.get('content-type') || '').includes('application/json')) throw new Error('The model service is unavailable. Please reload the page and try again.');
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'The request could not complete. Please try again.');
      return data;
    } finally { clearTimeout(timer); }
  }
  load.addEventListener('click', async () => {
    if (busy) return;
    if (select.value === '') { showError('Choose an original test example first.'); select.focus(); return; }
    clearPrediction(); working(true, 'Loading the original test example…');
    try {
      const data = await request(`${root.dataset.sampleUrl}?index=${encodeURIComponent(select.value)}`);
      for (const field of fields) {
        const value = data.features[field.dataset.feature];
        if (field.type === 'checkbox') field.checked = value === 1;
        else field.value = String(value);
      }
      sampleIndex = data.index;
      consoleStatus.textContent = 'Console code filled from the test example. No manual selection is needed.';
      get('example-note').textContent = `Loaded original test row ${data.index + 1}: ${data.title}. Its actual label is not used as an input. Click Predict Rating to compare.`;
      working(false, 'Original features loaded. Ready to predict.');
    } catch (e) { working(false); showError(e.name === 'AbortError' ? 'Loading timed out. Please try again.' : e.message); }
  });
  form.addEventListener('change', event => {
    sampleIndex = null; clearPrediction();
    if (event.target === consoleField) {
      consoleStatus.textContent = consoleField.value === ''
        ? 'Console code is not set. Load a test example to fill it automatically.'
        : 'Using a manually selected raw console code. Its platform meaning has not been verified.';
    }
    get('example-note').textContent = 'Custom feature vector. The current values will be predicted without a test-label comparison.';
  });
  reset.addEventListener('click', () => {
    if (busy) return;
    form.reset(); select.value = ''; sampleIndex = null; status.textContent = ''; clearPrediction();
    advanced.open = false;
    consoleStatus.textContent = 'Load a test example to fill the console code automatically. Manual codes are available in Advanced inputs.';
    get('example-note').textContent = 'Inputs reset. Load a test example to start again.';
  });
  form.addEventListener('submit', async event => {
    event.preventDefault(); if (busy) return;
    if (consoleField.value === '') {
      showError('Load a test example to fill the console code automatically, or set a raw code in Advanced inputs.');
      (select.value === '' ? select : load).focus();
      return;
    }
    if (!form.reportValidity()) return;
    const features = Object.fromEntries(fields.map(field => [field.dataset.feature, field.type === 'checkbox' ? Number(field.checked) : Number(field.value)]));
    clearPrediction(); working(true, 'Running the KNN prediction. The first request also initializes the cached model…');
    try {
      const data = await request(root.dataset.predictUrl, {features, sample_index: sampleIndex});
      result.append(node('p', 'MODEL PREDICTION', 'eyebrow muted'));
      result.append(node('h3', data.prediction.name, 't-headline-reduced'));
      result.append(node('p', `Target class ${data.prediction.code} · Source abbreviation ${data.prediction.abbreviation} · k = ${data.k}`, 't-body-reduced muted'));
      if (data.sample_comparison) {
        const c = data.sample_comparison;
        result.append(node('p', `Original test example: ${c.title}`, 't-body'));
        result.append(node('p', `Actual label: ${c.actual}. Current demo prediction ${c.matches_actual ? 'matches' : 'does not match'} this label.`, 't-body-reduced'));
        result.append(node('p', `Prediction in the original workbook: ${c.original_prediction}.`, 't-body-reduced muted'));
      }
      result.append(node('p', 'This is a model prediction, not an official rating. The original test accuracy is not the confidence of this individual prediction.', 't-caption muted'));
      result.hidden = false;
      const r = data.runtime_report;
      get('runtime-report').textContent = `Demo environment: scikit-learn ${r.scikit_learn_version}, k = ${r.k}. On the preserved test set, the current model gives ${r.correct}/${r.test_count} correct (${r.accuracy_percent.toFixed(2)}%). ${r.agreement_count}/${r.test_count} predictions agree with the original workbook. ${r.matches_original ? 'All saved predictions were reproduced.' : 'Some predictions differ from the original export; the original report above has not been changed.'}`;
      runtime.hidden = false; working(false, 'Prediction complete.');
    } catch (e) { working(false); showError(e.name === 'AbortError' ? 'The prediction timed out. Please try again; the model may still be initializing.' : e.message); }
  });
})();
