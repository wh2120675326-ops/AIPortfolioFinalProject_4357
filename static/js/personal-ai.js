/* One component and one server conversation, for the widget and project demo. */
(() => {
  'use strict';
  const root = document.querySelector('[data-personal-ai]');
  if (!root) return;
  const floating = root.dataset.mode === 'floating';
  const panel = root.querySelector('.personal-ai-panel');
  const opener = root.querySelector('[data-ai-open]');
  const input = root.querySelector('[data-ai-input]');
  const form = root.querySelector('[data-ai-form]');
  const send = root.querySelector('[data-ai-send]');
  const reset = root.querySelector('[data-ai-reset]');
  const status = root.querySelector('[data-ai-status]');
  const messages = root.querySelector('[data-ai-messages]');
  const transcript = root.querySelector('[data-ai-transcript]');
  const welcome = root.querySelector('[data-ai-welcome]');
  const suggestions = [...root.querySelectorAll('[data-ai-question]')];
  let ready = false, busy = false, posting = false, resetting = false;
  let version = -1, last = null, loading = null, polling = null, streamController = null;
  let channel;
  try { channel = new BroadcastChannel('hui-personal-ai'); } catch (_) { /* Polling also synchronizes tabs. */ }

  function isOpen() { return !floating || root.classList.contains('is-open'); }
  function cookie(name) {
    const item = document.cookie.split('; ').find(value => value.startsWith(name + '='));
    return item ? decodeURIComponent(item.slice(name.length + 1)) : '';
  }
  function notify() { if (channel) channel.postMessage('refresh'); }
  function buttons() {
    send.disabled = !ready || busy || posting || resetting || !input.value.trim();
    reset.disabled = resetting;
    suggestions.forEach(button => { button.disabled = !ready || busy || posting || resetting; });
    form.setAttribute('aria-busy', String(busy || posting));
  }
  function render(value) {
    if (typeof value.version !== 'number' || value.version < version) return;
    const wasBusy = busy;
    const nearBottom = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 90;
    const first = last === null;
    version = value.version;
    last = value;
    busy = value.busy;
    ready = value.available;
    const ids = new Set(value.messages.map(message => message.id));
    [...transcript.children].forEach(node => { if (!ids.has(node.dataset.id)) node.remove(); });
    value.messages.forEach(message => {
      let node = [...transcript.children].find(item => item.dataset.id === message.id);
      if (!node) {
        node = document.createElement('article');
        node.className = 'personal-ai-message personal-ai-message--' + (message.role === 'user' ? 'user' : 'assistant');
        node.dataset.id = message.id;
        const speaker = document.createElement('span');
        speaker.className = 'personal-ai-speaker';
        speaker.textContent = message.role === 'user' ? 'You' : "Hui's AI Assistant";
        const text = document.createElement('div');
        text.className = 'personal-ai-message-text';
        const warning = document.createElement('p');
        warning.className = 'personal-ai-warning';
        node.append(speaker, text, warning);
        transcript.append(node);
      }
      // Model and visitor content are always text, never interpreted as HTML.
      node.querySelector('.personal-ai-message-text').textContent = message.text || (message.status === 'running' ? 'Thinking…' : '');
      const warning = node.querySelector('.personal-ai-warning');
      warning.textContent = message.warning || '';
      warning.hidden = !message.warning;
    });
    welcome.hidden = value.messages.length > 0;
    if (!ready) status.textContent = 'The assistant is not configured right now. Please try again later.';
    else if (busy) status.textContent = 'Hui’s assistant is replying…';
    else if (wasBusy) status.textContent = 'Reply finished.';
    else status.textContent = '';
    buttons();
    if (nearBottom || first || !value.messages.length) messages.scrollTop = messages.scrollHeight;
  }
  async function sync() {
    if (loading) return loading;
    loading = (async () => {
      try {
        const response = await fetch(root.dataset.stateUrl, { credentials: 'same-origin', cache: 'no-store' });
        const value = await response.json();
        if (!response.ok) throw new Error(value.error || 'The assistant is temporarily unavailable.');
        render(value);
      } catch (_) {
        status.textContent = 'Could not connect. Check your connection and reopen the chat to try again.';
      } finally { loading = null; buttons(); }
    })();
    return loading;
  }
  function schedulePoll() {
    clearTimeout(polling);
    polling = setTimeout(async () => {
      if (isOpen() && !document.hidden) await sync();
      schedulePoll();
    }, busy ? 900 : 5000);
  }
  async function openChat() {
    root.classList.add('is-open');
    panel.inert = false;
    panel.removeAttribute('aria-hidden');
    opener.setAttribute('aria-expanded', 'true');
    try { sessionStorage.setItem('personal-ai-open', 'true'); } catch (_) {}
    await sync();
    input.focus({ preventScroll: true });
    schedulePoll();
  }
  function closeChat() {
    root.classList.remove('is-open');
    panel.inert = true;
    panel.setAttribute('aria-hidden', 'true');
    opener.setAttribute('aria-expanded', 'false');
    try { sessionStorage.setItem('personal-ai-open', 'false'); } catch (_) {}
    opener.focus({ preventScroll: true });
    // Keep the stream connected; closing the panel does not end the conversation.
  }
  async function request(url, data, signal) {
    const response = await fetch(url, {
      method: 'POST', credentials: 'same-origin', cache: 'no-store', signal,
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': cookie('csrftoken') },
      body: JSON.stringify(data)
    });
    if (!response.ok) {
      const value = await response.json().catch(() => ({}));
      throw new Error(value.error || 'Could not send your message. Please try again.');
    }
    return response;
  }
  async function submit(text) {
    if (posting || busy || resetting) return;
    const message = text.trim();
    if (!message || message.length > 2000) {
      status.textContent = 'Enter a message between 1 and 2,000 characters.';
      return;
    }
    posting = true;
    buttons();
    status.textContent = 'Sending…';
    const controller = new AbortController();
    streamController = controller;
    try {
      await sync(); // Establish the same Django session and CSRF cookie first.
      if (!ready) throw new Error('The assistant is not configured right now. Please try again later.');
      const response = await request(root.dataset.chatUrl, { message, request_id: crypto.randomUUID() }, controller.signal);
      input.value = '';
      messages.scrollTop = messages.scrollHeight;
      notify();
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let boundary;
        while ((boundary = buffer.indexOf('\n\n')) >= 0) {
          const frame = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          if (frame.startsWith('data: ')) render(JSON.parse(frame.slice(6)));
        }
      }
    } catch (error) {
      if (error.name !== 'AbortError') status.textContent = error.message || 'The connection was interrupted. Reopen the chat to reconnect.';
    } finally {
      if (streamController === controller) streamController = null;
      posting = false;
      buttons();
      notify();
      schedulePoll();
    }
  }
  form.addEventListener('submit', event => { event.preventDefault(); submit(input.value); });
  input.addEventListener('input', buttons);
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      submit(input.value);
    }
  });
  suggestions.forEach(button => button.addEventListener('click', () => {
    input.value = button.dataset.aiQuestion;
    submit(input.value);
  }));
  reset.addEventListener('click', async () => {
    if (resetting) return;
    resetting = true;
    buttons();
    try {
      await sync();
      const response = await request(root.dataset.resetUrl, {});
      if (streamController) streamController.abort();
      render(await response.json());
      input.value = '';
      status.textContent = 'New chat started.';
      notify();
      input.focus({ preventScroll: true });
    } catch (error) { status.textContent = error.message; }
    finally { resetting = false; buttons(); }
  });
  if (channel) channel.onmessage = () => { if (isOpen()) sync(); };
  window.addEventListener('focus', () => { if (isOpen()) sync(); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && isOpen()) sync(); });
  if (floating) {
    opener.addEventListener('click', () => isOpen() ? closeChat() : openChat());
    root.querySelectorAll('[data-ai-close]').forEach(button => button.addEventListener('click', closeChat));
    root.addEventListener('keydown', event => {
      if (event.key === 'Escape' && isOpen()) { event.preventDefault(); closeChat(); }
    });
    if (window.visualViewport) {
      const viewport = () => {
        const offset = Math.max(0, window.innerHeight - window.visualViewport.height - window.visualViewport.offsetTop);
        root.style.setProperty('--ai-viewport-height', window.visualViewport.height + 'px');
        root.style.setProperty('--ai-keyboard-offset', offset + 'px');
        root.classList.toggle('has-keyboard', offset > 100 || (document.activeElement === input && window.visualViewport.height < 500));
      };
      window.visualViewport.addEventListener('resize', viewport);
      window.visualViewport.addEventListener('scroll', viewport);
      input.addEventListener('focus', viewport);
      input.addEventListener('blur', viewport);
      viewport();
    }
    try { if (sessionStorage.getItem('personal-ai-open') === 'true') openChat(); } catch (_) {}
  } else { sync(); }
  buttons();
  schedulePoll();
})();
