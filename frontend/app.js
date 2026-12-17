/* DoshaSense — evidence-aware research workspace (frontend) */
const app = document.querySelector('#app');
const toastsEl = document.querySelector('#toasts');
const state = { page: 'dashboard', last: null, requests: [] };

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const esc = (value = '') => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' }[c]));

const ICONS = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
  search: '<circle cx="11" cy="11" r="6.4"/><path d="m20 20-4.4-4.4"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5"/>',
  check: '<path d="m4 12.5 5 5L20 6.5"/>',
  book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v18H6.5A2.5 2.5 0 0 1 4 18.5v-13Z"/><path d="M8 3v18"/>',
  upload: '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 16v2.5A2.5 2.5 0 0 0 6.5 21h11A2.5 2.5 0 0 0 20 18.5V16"/>',
  gate: '<path d="M5 21V4"/><path d="M5 5h11l-2 3 2 3H5"/><circle cx="19" cy="8" r="2"/>',
  pulse: '<path d="M3 12h4l2.5-6 4 13L16 12h5"/>',
  chart: '<path d="M4 20V11"/><path d="M10 20V5"/><path d="M16 20v-6"/><path d="M2 20h20"/>',
};
function paintIcons(root = document) {
  $$('.ico[data-ico]', root).forEach(el => {
    const path = ICONS[el.dataset.ico];
    if (path) el.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
  });
}

async function api(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let detail = response.statusText;
    try { detail = (await response.json()).detail || detail; } catch (_) { /* ignore */ }
    throw new Error(detail);
  }
  return response.json();
}

function toast(message, kind = '') {
  if (!toastsEl) return;
  const node = document.createElement('div');
  node.className = `toast ${kind}`;
  node.textContent = message;
  toastsEl.appendChild(node);
  setTimeout(() => { node.classList.add('out'); setTimeout(() => node.remove(), 320); }, 3600);
}

function reveal() {
  const nodes = $$('.reveal').filter(n => !n.classList.contains('in'));
  if (!('IntersectionObserver' in window)) { nodes.forEach(n => n.classList.add('in')); return; }
  const io = new IntersectionObserver(entries => {
    entries.forEach(entry => { if (entry.isIntersecting) { entry.target.classList.add('in'); io.unobserve(entry.target); } });
  }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });
  nodes.forEach(n => io.observe(n));
}

function countUp(el) {
  const target = Number(el.dataset.count || 0);
  const suffix = el.dataset.suffix || '';
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { el.textContent = target + suffix; return; }
  const start = performance.now();
  const step = now => {
    const p = Math.min(1, (now - start) / 850);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(target * eased) + suffix;
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function animateMetrics(root = document) {
  $$('[data-count]', root).forEach(countUp);
  $$('.bar > i, .bar-fill', root).forEach(bar => {
    const width = bar.dataset.width || '0';
    requestAnimationFrame(() => { bar.style.width = width + '%'; });
  });
}

const STATUS_STYLE = {
  SUPPORTED: ['good', '#2f7a55'],
  'PARTIALLY SUPPORTED': ['warn', '#a3742a'],
  CONTRADICTED: ['bad', '#9c4038'],
  'NOT VERIFIED': ['neutral', '#46687f'],
};
function badge(status) {
  const [cls] = STATUS_STYLE[status] || ['neutral'];
  return `<span class="badge ${cls}"><span class="dot"></span>${esc(status)}</span>`;
}
function statusColor(status) { return (STATUS_STYLE[status] || ['', '#9aa8a0'])[1]; }

function donut(segments, total) {
  const sum = total || segments.reduce((acc, s) => acc + s.value, 0) || 1;
  let acc = 0;
  const stops = segments.filter(s => s.value > 0).map(s => {
    const start = acc / sum * 100;
    acc += s.value;
    return `${s.color} ${start}% ${(acc / sum * 100).toFixed(2)}%`;
  });
  const empty = segments.every(s => s.value === 0);
  const background = empty ? '#eef0e9' : `conic-gradient(${stops.join(',')})`;
  return `<div class="donut">
    <div class="ring" style="background:${background}"><span>${sum === 1 && empty ? 0 : Math.round(sum)}</span></div>
    <div class="legend">${segments.map(s => `<span><i style="background:${s.color}"></i>${esc(s.label)}<b>${s.value}</b></span>`).join('')}</div>
  </div>`;
}

function shell(eyebrow, title, lead = '', extra = '') {
  return `<section class="hero reveal" style="--i:0">
      <div>
        <div class="eyebrow">${esc(eyebrow)}</div>
        <h1>${title}</h1>
        ${lead ? `<p class="lead">${lead}</p>` : ''}
      </div>
      <div class="hero-side">
        <div class="mini-label">Workspace state</div>
        <p>${extra || 'Local corpus · approved-only retrieval · human review required before release.'}</p>
        <p class="mono">FastAPI · SQLite · BM25 + TF-IDF</p>
      </div>
    </section>`;
}

function skeletonPanel() {
  return `<div class="panel">
    <div class="sk-line skeleton" style="width:38%;height:18px"></div>
    <div class="sk-line skeleton" style="width:78%"></div>
    <div class="sk-line skeleton" style="width:62%"></div>
    <div class="grid" style="margin-top:18px">${Array.from({ length: 3 }).map(() => '<div class="sk-card skeleton"></div>').join('')}</div>
  </div>`;
}

/* ------------------------------ Overview ------------------------------ */
async function dashboard() {
  app.innerHTML = skeletonPanel();
  const data = await api('/api/dashboard');
  const c = data.counts;
  const total = Math.max(1, c.documents + c.passages + c.requests + c.evidence);
  const cards = [
    ['Indexed documents', c.documents, 'corpus'],
    ['Indexed passages', c.passages, 'evidence units'],
    ['Research queries', c.requests, 'orchestrated'],
    ['Evidence items', c.evidence, 'retrieved'],
    ['Unresolved claims', c.unresolved_claims, 'needs review'],
    ['Draft reports', c.draft_reports, 'held at gate'],
  ];
  const pipeline = [
    ['QUERY', 'language · intent · entities'],
    ['RETRIEVE', 'BM25 + TF-IDF fusion'],
    ['VERIFY', 'citation integrity · labels'],
    ['SYNTHESIZE', 'draft dossier + citations'],
    ['EXPLAIN', 'uncertainty · agent audit'],
    ['REVIEW', 'approve · revise · reject'],
  ];
  const categories = (data.categories || []).sort((a, b) => b.count - a.count);
  const maxCat = Math.max(1, ...categories.map(x => x.count));

  app.innerHTML = `
  <div class="page">
    ${shell('DoshaSense / Overview', 'Evidence before certainty',
      'A local-first agentic report checker for Ayurvedic medical records — laboratory panels, Prakriti assessments and prescriptions — every finding traced to a passage, every dossier held for human review.',
      'Synthetic demonstration corpus. Five agents, one bounded orchestrator, no credentials required.')}
    <div class="actions reveal" style="--i:1;margin-top:-6px">
      <button class="btn" data-goto="research">Start an investigation</button>
      <button class="btn secondary" data-goto="evidence">Explore evidence</button>
      <button class="btn ghost" data-goto="audit">Audit trail</button>
    </div>
    <div class="notice reveal" style="--i:2">Report checks are informational. DoshaSense does not diagnose, prescribe, or replace the treating physician's judgement.</div>

    <div class="grid reveal" style="--i:3">
      ${cards.map(([label, value, sub], i) => `
        <div class="card">
          <span class="metric" data-count="${value}">0</span>
          <span class="metric-label"><b>${label}</b>${sub}</span>
          <svg class="spark" width="52" height="20" viewBox="0 0 52 20" fill="none"><path d="M1 16 L10 ${12 - i * 2 % 6} L20 ${14 - i % 4} L30 ${8 + i % 5} L41 ${10 - i % 6} L51 ${3 + i % 3}" stroke="#a98b4f" stroke-width="1.4" stroke-linecap="round"/></svg>
        </div>`).join('')}
    </div>

    <div class="two-col">
      <section class="panel reveal" style="--i:4">
        <div class="panel-head"><div><h2>Agentic workflow</h2><p class="sub">Explicit handoffs, bounded retries, recorded audit events.</p></div>
          <span class="chip chip-soft"><span class="dot"></span>B3 path</span></div>
        <div class="pipeline">
          ${pipeline.map(([head, body], i) => `<div class="stage ${i === 2 ? 'hot' : ''}"><div class="num">0${i + 1}</div><strong>${head}</strong><span>${body}</span></div>`).join('')}
        </div>
        <hr class="divider" />
        <div class="stack">
          ${data.recent && data.recent.length ? data.recent.slice(0, 4).map(r => `
            <div class="activity"><span class="rail"><span class="dot live"></span></span>
              <div><b>${esc(r.question.slice(0, 92))}</b><div class="small mono">${esc(r.request_id)} · ${esc(r.status)}</div></div></div>`).join('')
            : '<div class="empty">No research request yet. Load the demo corpus, then ask a question in the research workspace.</div>'}
        </div>
      </section>

      <section class="panel reveal" style="--i:5">
        <div class="panel-head"><div><h2>Corpus composition</h2><p class="sub">Approved source types in the registry.</p></div></div>
        <div class="bars">
          ${categories.length ? categories.map(x => `
            <div class="bar-row"><span>${esc(x.source_type.replace(/_/g, ' '))}</span>
              <div class="bar-track"><div class="bar-fill" data-width="${Math.round(x.count / maxCat * 100)}"></div></div>
              <b>${x.count}</b></div>`).join('')
            : '<div class="empty">No sources registered.</div>'}
        </div>
        <hr class="divider" />
        <div class="kv">
          <dt>Retrieval</dt><dd>BM25 0.55 · TF-IDF 0.45</dd>
          <dt>Filters</dt><dd>approved-only · report type · region</dd>
          <dt>Stop condition</dt><dd>no evidence → abstain</dd>
        </div>
        <div class="actions"><button class="btn secondary small" data-goto="verification">Verification dashboard</button></div>
      </section>
    </div>

    <section class="panel reveal" style="--i:6">
      <div class="panel-head"><div><h2>Recent activity</h2><p class="sub">Newest orchestrated requests, persisted with provenance.</p></div>
        <span class="mono">${total} recorded objects</span></div>
      <div class="scroll-x"><table class="data"><thead><tr><th>Request</th><th>Question</th><th>Status</th><th>Created</th></tr></thead><tbody>
        ${data.recent && data.recent.length ? data.recent.map(r => `<tr><td class="mono">${esc(r.request_id)}</td><td>${esc(r.question)}</td><td>${badge(r.status)}</td><td class="small">${esc((r.created_at || '').slice(0, 19).replace('T', ' '))}</td></tr>`).join('')
          : '<tr><td colspan="4" class="small">Nothing recorded yet.</td></tr>'}
      </tbody></table></div>
    </section>
  </div>`;

  $$('[data-goto]').forEach(btn => btn.onclick = () => navigate(btn.dataset.goto));
  animateMetrics(app); reveal();
}

/* ------------------------------ Research ------------------------------ */
async function research() {
  app.innerHTML = `<div class="page">
    ${shell('Report check', 'Check an Ayurvedic medical report',
      'The orchestrator plans the check, retrieves the report passages, verifies each finding against them and stops at a human-review gate.',
      'Ask about a laboratory panel, a Prakriti assessment or a prescription. Try the abstention test to see a refusal.')}
    <div class="panel reveal" style="--i:1">
      <form id="research-form">
        <div class="field"><label for="question">Report check</label>
          <textarea id="question" required placeholder="Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.">Check whether the Ayurvedic lipid panel report records cholesterol or triglyceride values outside the reference range.</textarea></div>
        <div class="form-grid" style="margin-top:14px">
          <div><label for="language">Output language</label><select id="language"><option>auto</option><option>English</option><option>Hindi</option><option>Kannada</option></select></div>
          <div><label for="region">Region</label><input id="region" value="India" placeholder="Optional region" /></div>
          <div><label for="category">Report collection</label><select id="category">
            <option value="general">All approved report types</option>
            <option value="lab_report">Laboratory report</option>
            <option value="assessment">Prakriti assessment</option>
            <option value="prescription">Prescription</option>
            <option value="reference_text">Reference note</option>
            <option value="clinical_note">Consultation note</option></select></div>
          <div><label for="workflow">Workflow variant</label><select id="workflow">
            <option value="B3">B3 · full agentic workflow + abstention</option>
            <option value="B2">B2 · verification + bounded retries</option>
            <option value="B1">B1 · conventional retrieval + citations</option></select></div>
        </div>
        <div class="actions">
          <button class="btn" type="submit">Start investigation</button>
          <button class="btn secondary" type="button" id="unanswerable">Run abstention test</button>
          <span class="hint">Bounded: 12 steps · 2 retrieval retries · 2 report revisions.</span>
        </div>
      </form>
    </div>
    <div id="research-result"></div>
  </div>`;
  $('[data-page="research"]').classList.add('active');
  $('#unanswerable').onclick = () => {
    $('#question').value = 'What did the cartilage biopsy of the lunar algal specimen show?';
    $('#region').value = 'India';
    toast('Abstention question loaded — the corpus cannot answer it.');
  };
  $('#research-form').onsubmit = async event => {
    event.preventDefault();
    const target = $('#research-result');
    target.innerHTML = `<div class="panel"><div class="panel-head"><div><h2>Running the workflow</h2><p class="sub">Query understanding → retrieval → verification → synthesis → audit.</p></div><span class="chip chip-soft"><span class="dot"></span>in progress</span></div>
      ${['Query Understanding Agent', 'Research and Retrieval Agent', 'Evidence Verification Agent', 'Answer Synthesis Agent', 'Explainability and Audit Agent'].map((name, i) => `<div class="activity"><span class="rail"><span class="dot live"></span></span><div><b>${name}</b><div class="small">executing…</div></div></div>`).join('')}</div>`;
    try {
      state.last = await api('/api/research', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: $('#question').value, language: $('#language').value,
          region: $('#region').value || null, category: $('#category').value,
          workflow_variant: $('#workflow').value, approved_only: true,
        }),
      });
      renderResearchResult(target, state.last);
      animateMetrics(target); reveal();
      toast(state.last.metrics.abstained ? 'Abstained: no permitted evidence matched.' : 'Dossier drafted and held for human review.', state.last.metrics.abstained ? '' : 'good');
    } catch (err) {
      target.innerHTML = `<div class="panel notice danger">${esc(err.message)}</div>`;
      toast(err.message, 'bad');
    }
  };
  reveal();
}

function renderResearchResult(target, r) {
  const counts = ['SUPPORTED', 'PARTIALLY SUPPORTED', 'CONTRADICTED', 'NOT VERIFIED']
    .map(s => ({ label: s, value: r.claims.filter(c => c.status === s).length, color: statusColor(s) }));
  target.innerHTML = `<div class="page">
    <section class="panel reveal">
      <div class="panel-head"><div><div class="eyebrow">Request ${esc(r.request_id)}</div><h2>Agent activity</h2>
        <p class="sub">${r.metrics.retrieved_passages} passages · ${r.metrics.claim_count} claims · citation coverage ${Math.round((r.metrics.citation_coverage || 0) * 100)}% · retries ${r.metrics.retries}</p></div>
        ${r.metrics.abstained ? '<span class="badge bad"><span class="dot"></span>abstained</span>' : '<span class="badge good"><span class="dot"></span>draft ready</span>'}</div>
      ${r.analysis.clarification_needed ? '<div class="notice">Clarification recommended: name the report type (laboratory report, Prakriti assessment or prescription) before relying on a check.</div>' : ''}
      ${r.metrics.abstained ? '<div class="notice danger">Abstention: no adequate permitted evidence was retrieved. The system refuses rather than invent an answer.</div>' : ''}
      <div class="stack">
        ${r.explanation.agent_sequence.map((agent, i) => `<div class="activity"><span class="rail"><span class="dot"></span></span>
          <div><b>${i + 1}. ${esc(agent)}</b><div class="small">Recorded execution event · handoff complete</div></div></div>`).join('')}
      </div>
      <div class="actions">
        <a class="btn" href="/api/reports/${esc(r.report.report_id)}/pdf">Download PDF dossier</a>
        <button class="btn secondary" data-goto="review">Open human review</button>
        <span class="mono">${esc(r.report.report_id)} · revision 1 · draft</span>
      </div>
    </section>

    <div class="two-col">
      <section class="panel reveal" style="--i:1">
        <div class="panel-head"><div><h2>Retrieved evidence</h2><p class="sub">Passages ranked by fused lexical + vector score.</p></div></div>
        ${r.evidence.length ? r.evidence.map(e => evidenceCard(e)).join('') : '<div class="empty">No evidence matched the permitted corpus.</div>'}
      </section>
      <div>
        <section class="panel reveal" style="--i:2">
          <div class="panel-head"><div><h2>Verification</h2><p class="sub">Claim labels after citation-integrity checks.</p></div></div>
          ${donut(counts)}
          <hr class="divider" />
          <div class="stack">
            ${r.claims.map(c => `<div class="passage"><div class="split-label">${badge(c.status)}<span class="mono">${esc(c.claim_id)}</span></div>
              <p>${esc(c.claim_text)}</p><div class="small">${esc(c.explanation)}</div>
              <div class="small mono">citation ${esc(c.passage_id || 'none')} · ${esc(c.verifier_method)}</div></div>`).join('')}
          </div>
        </section>
        <section class="panel reveal" style="--i:3">
          <div class="panel-head"><div><h2>How the answer was assembled</h2></div></div>
          <p class="small">${esc(r.explanation.retrieval_explanation)}</p>
          <p class="small">${esc(r.explanation.verification_explanation)}</p>
          <h3 style="margin-top:12px">Uncertainty</h3>
          ${r.explanation.uncertainties.length ? r.explanation.uncertainties.map(x => `<div class="small">• ${esc(x)}</div>`).join('') : '<div class="small">No additional uncertainty record.</div>'}
        </section>
      </div>
    </div>
  </div>`;
  $$('[data-goto]', target).forEach(btn => btn.onclick = () => navigate(btn.dataset.goto));
}

function evidenceCard(e) {
  const score = Math.min(100, Math.round((e.fused_score || 0) * 100));
  return `<article class="passage">
    <div class="split-label"><h3>${esc(e.title)}</h3><span class="mono">${esc(e.passage_id)}</span></div>
    <div class="small">${esc(e.source_name)} · ${esc(e.source_type)} · ${esc(e.region || 'Region unknown')} · ${esc(e.publication_date || 'Date unknown')}</div>
    <div class="bar"><i data-width="${score}"></i></div>
    <div class="small mono">fused ${e.fused_score} · lexical ${e.lexical_score ?? '—'} · vector ${e.semantic_score ?? '—'}</div>
    <blockquote>${esc(e.text)}</blockquote>
    <div class="small mono">hash ${esc((e.passage_hash || '').slice(0, 26))}…${e.page_number ? ` · page ${e.page_number}` : ''}${e.section ? ` · ${esc(e.section)}` : ''}</div>
  </article>`;
}

/* ------------------------------ Evidence ------------------------------ */
async function evidence() {
  app.innerHTML = `<div class="page">
    ${shell('Evidence explorer', 'Inspect the report corpus',
      'Search stored report passages with BM25 and TF-IDF fusion. Only approved sources are retrievable.',
      'Query the synthetic corpus directly. Scores, metadata and hashes are returned for audit.')}
    <div class="panel reveal" style="--i:1">
      <form id="evidence-form">
        <label for="evidence-query">Search</label>
        <input id="evidence-query" value="cholesterol reference range" />
        <div class="actions"><button class="btn">Search evidence</button><span class="hint">Approved sources only · limit 8.</span></div>
      </form>
    </div>
    <div id="evidence-results"></div>
  </div>`;
  $('#evidence-form').onsubmit = async event => {
    event.preventDefault();
    const box = $('#evidence-results');
    box.innerHTML = skeletonPanel();
    try {
      const rows = await api(`/api/evidence/search?q=${encodeURIComponent($('#evidence-query').value)}`);
      box.innerHTML = `<section class="panel reveal"><div class="panel-head"><div><h2>${rows.length} matching passage${rows.length === 1 ? '' : 's'}</h2>
        <p class="sub">Ranked by fused relevance; zero overlap returns nothing rather than a guess.</p></div></div>
        ${rows.length ? rows.map(e => evidenceCard(e)).join('') : '<div class="empty">No matching passages in the permitted corpus.</div>'}</section>`;
      animateMetrics(box); reveal();
    } catch (err) { box.innerHTML = `<div class="panel notice danger">${esc(err.message)}</div>`; }
  };
  reveal();
}

/* ------------------------------ Sources ------------------------------ */
async function sources() {
  app.innerHTML = skeletonPanel();
  const data = await api('/api/sources');
  app.innerHTML = `<div class="page">
    ${shell('Source governance', 'Source registry',
      'Documents are never treated as approved merely because they were uploaded. Permission is recorded per source.',
      'Every source carries report type, region, language, access terms and a permission status.')}
    <div class="two-col">
      <section class="panel reveal" style="--i:1">
        <div class="panel-head"><div><h2>Register a source</h2><p class="sub">Registration precedes ingestion.</p></div></div>
        <form id="source-form">
          <div class="form-grid">
            <div><label for="s-name">Name</label><input id="s-name" required /></div>
            <div><label for="s-publisher">Publisher</label><input id="s-publisher" /></div>
            <div><label for="s-type">Report type</label><select id="s-type">
              <option>lab_report</option><option>assessment</option><option>prescription</option>
              <option>clinical_note</option><option>reference_text</option><option>demonstration</option></select></div>
            <div><label for="s-permission">Permission</label><select id="s-permission">
              <option>pending</option><option>approved</option><option>excluded</option></select></div>
            <div><label for="s-region">Region</label><input id="s-region" /></div>
            <div><label for="s-language">Language</label><input id="s-language" value="English" /></div>
          </div>
          <div style="margin-top:14px"><label for="s-licence">Licence / access terms</label><input id="s-licence" /></div>
          <div class="actions"><button class="btn">Register source</button></div>
        </form>
      </section>
      <section class="panel reveal" style="--i:2">
        <div class="panel-head"><div><h2>Registered sources</h2><p class="sub">${data.length} record${data.length === 1 ? '' : 's'}.</p></div></div>
        <div class="stack">
          ${data.length ? data.map(s => `<div class="passage">
            <div class="split-label"><b>${esc(s.source_id)} · ${esc(s.name)}</b>${badge(s.permission_status)}</div>
            <div class="small">${esc(s.publisher || 'Publisher unknown')} · ${esc(s.source_type)} · ${esc(s.region || 'Region unknown')} · ${esc(s.language || '—')}</div>
            ${s.sensitive ? '<div class="small mono">Sensitive health record · access terms recorded</div>' : ''}
          </div>`).join('') : '<div class="empty">No registered sources.</div>'}
        </div>
      </section>
    </div>
  </div>`;
  $('#source-form').onsubmit = async event => {
    event.preventDefault();
    try {
      await api('/api/sources', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: $('#s-name').value, publisher: $('#s-publisher').value, source_type: $('#s-type').value,
          permission_status: $('#s-permission').value, region: $('#s-region').value || null,
          language: $('#s-language').value, licence_terms: $('#s-licence').value || null,
        }),
      });
      toast('Source registered. It is not retrievable until approved.', 'good');
      sources();
    } catch (err) { toast(err.message, 'bad'); }
  };
  reveal();
}

/* ------------------------------ Documents ------------------------------ */
async function documents() {
  app.innerHTML = skeletonPanel();
  const [docs, sourceList] = await Promise.all([api('/api/documents'), api('/api/sources')]);
  app.innerHTML = `<div class="page">
    ${shell('Document ingestion', 'Build the permitted corpus',
      'Upload laboratory panels, Prakriti assessment sheets, prescriptions or reference notes as PDF, DOCX, TXT, Markdown or HTML.',
      'SHA-256 hashes are stored for both files and passages, so a mutated passage fails integrity checks.')}
    <section class="panel reveal" style="--i:1">
      <div class="panel-head"><div><h2>Demonstration pack</h2><p class="sub">One synthetic Ayurvedic file per supported format: Markdown, HTML, TXT, DOCX and PDF.</p></div>
        <button class="btn secondary small" id="demo-ingest">Load demonstration pack</button></div>
      <div id="demo-output"><div class="notice">Loading the pack indexes whatever is missing and then shows the passages, pages and sections extracted from each file. Files already indexed are skipped, so the button can be pressed again during a demonstration.</div></div>
    </section>
    <div class="two-col">
      <section class="panel reveal" style="--i:2">
        <div class="panel-head"><div><h2>Extract and index</h2><p class="sub">25 MB limit · five supported formats.</p></div></div>
        <form id="upload-form">
          <label for="source-id">Registered source</label>
          <select id="source-id">${sourceList.map(s => `<option value="${esc(s.source_id)}">${esc(s.source_id)} · ${esc(s.name)} · ${esc(s.permission_status)}</option>`).join('')}</select>
          <div style="margin-top:14px"><label for="document-file">Document</label><input id="document-file" type="file" accept=".pdf,.docx,.txt,.md,.markdown,.html,.htm" required /></div>
          <div style="margin-top:14px"><label for="document-title">Title</label><input id="document-title" /></div>
          <div class="actions"><button class="btn">Extract and index</button><span class="hint" id="file-hint">No file selected.</span></div>
        </form>
        <div class="notice">A warning is recorded for layout-sensitive formats; extracted passages should be inspected.</div>
      </section>
      <section class="panel reveal" style="--i:3">
        <div class="panel-head"><div><h2>Indexed documents</h2><p class="sub" id="document-count">${docs.length} document${docs.length === 1 ? '' : 's'}.</p></div></div>
        <div class="stack" id="document-list">${documentCards(docs)}</div>
      </section>
    </div>
  </div>`;
  bindPassageButtons();
  bindDocumentActions();
  const refreshDocuments = async () => {
    const fresh = await api('/api/documents');
    $('#document-list').innerHTML = documentCards(fresh);
    $('#document-count').textContent = `${fresh.length} document${fresh.length === 1 ? '' : 's'}.`;
    bindPassageButtons($('#document-list'));
    bindDocumentActions($('#document-list'));
    return fresh;
  };
  $('#demo-ingest').onclick = async () => {
    const button = $('#demo-ingest');
    button.disabled = true;
    button.textContent = 'Extracting…';
    try {
      const result = await api('/api/demo/ingest', { method: 'POST' });
      $('#demo-output').innerHTML = demoOutput(result);
      await refreshDocuments();
      toast(`${result.ingested} indexed · ${result.skipped} already present · ${result.passages} passages added.`, 'good');
    } catch (err) { toast(err.message, 'bad'); }
    finally { button.disabled = false; button.textContent = 'Load demonstration pack'; }
  };
  $('#document-file').onchange = event => {
    const file = event.target.files[0];
    $('#file-hint').textContent = file ? `${file.name} · ${(file.size / 1024).toFixed(1)} KB` : 'No file selected.';
  };
  $('#upload-form').onsubmit = async event => {
    event.preventDefault();
    const file = $('#document-file').files[0];
    if (!file) return;
    const form = new FormData();
    form.append('file', file);
    if ($('#document-title').value) form.append('title', $('#document-title').value);
    try {
      const saved = await api(`/api/documents/upload?source_id=${encodeURIComponent($('#source-id').value)}`, { method: 'POST', body: form });
      const fresh = await refreshDocuments();
      const entry = fresh.find(d => d.document_id === saved.document_id);
      toast(entry ? `${entry.passage_count} passage${entry.passage_count === 1 ? '' : 's'} extracted from ${entry.file_type} · ${entry.file_hash.slice(0, 12)}…` : 'Document extracted, chunked and hashed.', 'good');
      const revealButton = $(`[data-passages="${saved.document_id}"]`);
      if (revealButton) revealButton.click();
    } catch (err) { toast(err.message, 'bad'); }
  };
  reveal();
}

function documentCards(docs) {
  if (!docs.length) return '<div class="empty">No documents indexed.</div>';
  return docs.map(d => `<div class="passage">
      <div class="split-label"><b>${esc(d.document_id)} · ${esc(d.title)}</b>${badge(d.permission_status)}</div>
      <div class="small">${esc(d.source_name)} · ${esc(d.file_type)} · ${esc(d.file_name)}</div>
      <div class="small mono">${d.passage_count} passage${d.passage_count === 1 ? '' : 's'}${d.page_count ? ` · ${d.page_count} page${d.page_count === 1 ? '' : 's'}` : ''}${d.section_count ? ` · ${d.section_count} section${d.section_count === 1 ? '' : 's'}` : ''}</div>
      <div class="small mono">hash ${esc((d.file_hash || '').slice(0, 32))}…</div>
      ${d.warning ? `<div class="small">${esc(d.warning)}</div>` : ''}
      <div class="actions" style="margin-top:10px"><button class="btn secondary small" data-passages="${esc(d.document_id)}">Show extracted passages</button>
        <button class="btn ghost small" data-delete="${esc(d.document_id)}" data-title="${esc(d.title)}">Remove</button></div>
      <div data-output="${esc(d.document_id)}"></div>
    </div>`).join('');
}

function bindPassageButtons(root = document) {
  $$('[data-passages]', root).forEach(button => {
    button.onclick = async () => {
      const box = $(`[data-output="${button.dataset.passages}"]`);
      if (!box) return;
      if (box.dataset.open === '1') {
        box.innerHTML = '';
        box.dataset.open = '0';
        button.textContent = 'Show extracted passages';
        return;
      }
      box.dataset.open = '1';
      button.textContent = 'Hide extracted passages';
      box.innerHTML = '<div class="small" style="margin-top:10px">Reading passages…</div>';
      try {
        const rows = await api(`/api/documents/${encodeURIComponent(button.dataset.passages)}/passages`);
        box.innerHTML = `<div class="stack" style="margin-top:10px">${rows.map(p => `<div class="passage" style="background:#fff;padding:12px 13px">
          <div class="split-label"><span class="mono small">${esc(p.passage_id)} · passage ${p.ordinal}</span>
            <span class="small mono">${p.page_number ? `page ${p.page_number}` : 'no page'}${p.section ? ` · ${esc(p.section)}` : ''}</span></div>
          <p style="font-size:12.5px">${esc(p.text.length > 300 ? p.text.slice(0, 300) + '…' : p.text)}</p>
          <div class="small mono">hash ${esc((p.passage_hash || '').slice(0, 26))}…</div>
        </div>`).join('')}</div>`;
      } catch (err) { box.innerHTML = `<div class="small" style="margin-top:10px">${esc(err.message)}</div>`; }
    };
  });
}

function bindDocumentActions(root = document) {
  $$('[data-delete]', root).forEach(button => {
    button.onclick = async () => {
      const label = button.dataset.title || button.dataset.delete;
      if (!confirm(`Remove ${label} from the corpus? A document cited by a research request cannot be removed.`)) return;
      try {
        await api(`/api/documents/${encodeURIComponent(button.dataset.delete)}`, { method: 'DELETE' });
        toast('Document removed from the corpus.', 'good');
        const card = button.closest('.passage');
        if (card) card.remove();
      } catch (err) { toast(err.message, 'bad'); }
    };
  });
}

function demoOutput(result) {
  const rows = result.documents.map(d => {
    const sections = d.sections || [];
    const tone = d.status === 'failed' || d.status === 'missing' ? 'bad' : d.status === 'already indexed' ? 'neutral' : 'good';
    return `<div class="passage" style="background:#fff">
      <div class="split-label"><b>${esc(d.file)}</b><span class="badge ${tone}"><span class="dot"></span>${esc(d.status)}</span></div>
      <div class="small mono">${esc(d.format)} · ${d.passages} passage${d.passages === 1 ? '' : 's'}${d.pages ? ` · ${d.pages} page${d.pages === 1 ? '' : 's'}` : ''}${sections.length ? ` · ${sections.length} section${sections.length === 1 ? '' : 's'}` : ''}</div>
      ${sections.length ? `<div class="small">${sections.map(esc).join(' · ')}</div>` : '<div class="small">No section metadata for this format.</div>'}
      ${d.error ? `<div class="small">${esc(d.error)}</div>` : `<div class="small mono">hash ${esc(d.hash)}…</div>`}
    </div>`;
  }).join('');
  return `<div class="panel-head" style="margin-top:16px"><div><h2 style="font-size:16px">Extraction output</h2>
      <p class="sub">${result.ingested} newly indexed · ${result.skipped} already present · ${result.passages} passages added.</p></div></div>
    <div class="stack">${rows}</div>`;
}

/* ------------------------------ Evaluation ------------------------------ */
async function evaluation() {
  app.innerHTML = skeletonPanel();
  const data = await api('/api/evaluation/results');
  const rows = data.rows || [];
  const variants = data.variants || [];
  const b3 = variants.find(v => v.variant === 'B3') || {};
  const abstentions = variants.reduce((sum, v) => sum + v.abstentions, 0);
  const pct1 = value => (Math.round((value || 0) * 1000) / 10).toFixed(1);
  const cards = [
    ['Recorded runs', rows.length, '3 queries × B1–B2–B3'],
    ['Mean B3 latency', `${(b3.latency || 0).toFixed(3)} s`, 'end-to-end'],
    ['Recall@k', `${pct1(b3.recall)}%`, 'mean of runs'],
    ['Citation coverage', `${pct1(b3.citation)}%`, 'claims carrying a passage'],
    ['Semantic support', `${pct1(b3.support)}%`, 'no judge offline'],
    ['Abstentions', abstentions, 'gap-query runs'],
  ];
  app.innerHTML = `<div class="page">
    ${shell('Evaluation', 'Measured behaviour, not effectiveness',
      'Recorded runs of the three workflow variants over the seeded demonstration report checks, read from evaluation/results.csv.',
      'Software measurements on a synthetic corpus. They do not establish that agentic retrieval is more accurate than a baseline.')}
    ${rows.length ? `<div class="grid reveal" style="--i:1">
      ${cards.map(([label, value, sub]) => `<div class="card">
        <span class="metric">${esc(String(value))}</span>
        <span class="metric-label"><b>${label}</b>${sub}</span>
      </div>`).join('')}
    </div>` : '<div class="notice danger">No evaluation export found. Run <span class="mono">&nbsp;python evaluation\\evaluate.py&nbsp;</span> and reload this page.</div>'}
    ${(data.charts || []).length ? `<section class="panel reveal" style="--i:2">
      <div class="panel-head"><div><h2>Figures</h2><p class="sub">Regenerated from the exported CSV by <span class="mono">presentation/figures.py</span>.</p></div>
        <span class="chip">${esc(data.generated || '')}</span></div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px">
        ${data.charts.map(name => `<img src="/assets/${encodeURIComponent(name)}" alt="${esc(name)}" loading="lazy" style="width:100%;border:1px solid var(--line);border-radius:12px;background:#fff" />`).join('')}
      </div>
    </section>` : ''}
    ${variants.length ? `<section class="panel reveal" style="--i:3">
      <div class="panel-head"><div><h2>Per-variant aggregates</h2><p class="sub">Mean over the recorded runs of each variant.</p></div></div>
      <div class="scroll-x"><table class="data"><thead><tr><th>Variant</th><th>Runs</th><th>Latency (s)</th><th>Recall@k</th><th>Citation coverage</th><th>Claim support</th><th>Abstentions</th></tr></thead><tbody>
        ${variants.map(v => `<tr><td class="mono">${esc(v.variant)}</td><td>${v.runs}</td><td>${v.latency.toFixed(3)}</td><td>${pct1(v.recall)}%</td><td>${pct1(v.citation)}%</td><td>${pct1(v.support)}%</td><td>${v.abstentions} / ${v.runs}</td></tr>`).join('')}
      </tbody></table></div>
    </section>
    <section class="panel reveal" style="--i:4">
      <div class="panel-head"><div><h2>Recorded runs</h2><p class="sub">${rows.length} rows exported by the evaluation script.</p></div></div>
      <div class="scroll-x"><table class="data"><thead><tr><th>Query</th><th>Variant</th><th>Latency</th><th>Passages</th><th>Claims</th><th>Abstained</th><th>Coverage</th><th>Recall@k</th></tr></thead><tbody>
        ${rows.map(r => `<tr><td>${esc(r.query.length > 68 ? r.query.slice(0, 68) + '…' : r.query)}</td><td class="mono">${esc(r.variant)}</td><td>${Number(r.latency_seconds).toFixed(3)}</td><td>${esc(r.passages)}</td><td>${esc(r.claims)}</td><td>${r.abstained === 'True' ? 'Yes' : 'No'}</td><td>${pct1(Number(r.citation_coverage))}%</td><td>${pct1(Number(r.recall_at_k))}%</td></tr>`).join('')}
      </tbody></table></div>
    </section>` : ''}
    <div class="notice reveal" style="--i:5">Semantic support is zero because no semantic judge is configured in local mode. Citation coverage is shown separately and is not evidence of support.</div>
  </div>`;
  reveal();
}

/* ------------------------------ Verification ------------------------------ */
async function verification() {
  app.innerHTML = skeletonPanel();
  const reports = await api('/api/reports');
  app.innerHTML = `<div class="page">
    ${shell('Verification dashboard', 'Findings and uncertainty',
      'Inspect persisted claims, support decisions, conflicts and citation coverage for any dossier.',
      'A real citation is not proof of support. Offline mode labels claims NOT VERIFIED rather than over-claiming.')}
    <section class="panel reveal" style="--i:1">
      <div class="panel-head"><div><h2>Report checks</h2><p class="sub">${reports.length} dossier${reports.length === 1 ? '' : 's'} recorded.</p></div></div>
      <div class="stack">
        ${reports.length ? reports.map(r => `<div class="passage">
          <div class="split-label"><b>${esc(r.report_id)}</b>${badge(r.status)}</div>
          <div>${esc(r.question)}</div>
          <div class="small">Revision ${r.revision} · approved revision ${r.approved_revision ?? '—'} · updated ${esc((r.updated_at || '').slice(0, 10))}</div>
          <div class="actions" style="margin-top:10px"><button class="btn secondary small" data-request="${esc(r.request_id)}">Inspect evidence chain</button></div>
        </div>`).join('') : '<div class="empty">No reports yet. Run a question in the research workspace.</div>'}
      </div>
    </section>
    <div id="verify-detail"></div>
  </div>`;
  $$('[data-request]').forEach(btn => btn.onclick = async () => {
    const box = $('#verify-detail');
    box.innerHTML = skeletonPanel();
    const r = await api('/api/research/' + btn.dataset.request);
    const counts = ['SUPPORTED', 'PARTIALLY SUPPORTED', 'CONTRADICTED', 'NOT VERIFIED'].map(s => ({ label: s, value: r.claims.filter(c => c.status === s).length, color: statusColor(s) }));
    box.innerHTML = `<div class="two-col">
      <section class="panel reveal"><div class="panel-head"><div><div class="eyebrow">${esc(r.request.request_id)}</div><h2>Claim ledger</h2>
        <p class="sub">${r.claims.length} claims · ${r.conflicts.length} potential conflict${r.conflicts.length === 1 ? '' : 's'}.</p></div></div>
        <div class="stack">${r.claims.map(c => `<div class="passage"><div class="split-label">${badge(c.status)}<span class="mono">${esc(c.claim_id)}</span></div>
          <p>${esc(c.claim_text)}</p><div class="small">${esc(c.explanation)}</div></div>`).join('')}</div>
      </section>
      <div>
        <section class="panel reveal" style="--i:1"><div class="panel-head"><div><h2>Verdict distribution</h2></div></div>${donut(counts)}</section>
        <section class="panel reveal" style="--i:2"><div class="panel-head"><div><h2>Audit sequence</h2><p class="sub">${r.audit.length} events.</p></div></div>
          <div class="stack">${r.audit.slice(0, 8).map(a => `<div class="activity"><span class="rail"><span class="dot"></span></span>
            <div><b>${esc(a.agent)}</b><div class="small mono">${esc(a.event_type)} · ${esc((a.created_at || '').slice(11, 19))}</div></div></div>`).join('')}</div>
        </section>
      </div>
    </div>`;
    reveal();
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  reveal();
}

/* ------------------------------ Review ------------------------------ */
async function review() {
  app.innerHTML = skeletonPanel();
  const reports = await api('/api/reports');
  app.innerHTML = `<div class="page">
    ${shell('Human review gate', 'Review a draft before relying on it',
      'Approval is explicit, revision-scoped and never releases a record externally. Editing invalidates a prior approval.',
      'No dossier is released automatically. A reviewer decides, and the decision is written to the audit trail.')}
    <section class="panel reveal" style="--i:1">
      <div class="panel-head"><div><h2>Pending dossiers</h2><p class="sub">Select a draft to inspect and decide.</p></div>
        <span class="chip">${reports.length} report${reports.length === 1 ? '' : 's'}</span></div>
      ${reports.length ? `<select id="report-select">${reports.map(r => `<option value="${esc(r.report_id)}">${esc(r.report_id)} · ${esc(r.status)} · revision ${r.revision}</option>`).join('')}</select>` : '<div class="empty">No drafts available. Run a research question first.</div>'}
      <div id="review-content"></div>
    </section>
  </div>`;
  if (!reports.length) { reveal(); return; }
  const load = async () => {
    const id = $('#report-select').value;
    const report = reports.find(x => x.report_id === id);
    const full = await api('/api/research/' + report.request_id);
    $('#review-content').innerHTML = `<div class="panel-head" style="margin-top:18px"><div><h2>Dossier ${esc(id)}</h2>
        <p class="sub">${esc(report.question)}</p></div><div>${badge(report.status)} <span class="mono">revision ${report.revision}</span></div></div>
      <label for="review-text">Draft markdown</label>
      <textarea id="review-text" style="min-height:260px;font-family:var(--mono);font-size:12.5px">${esc(full.report.markdown)}</textarea>
      <div class="form-grid" style="margin-top:14px">
        <div><label for="reviewer">Reviewer</label><input id="reviewer" value="Local reviewer" /></div>
        <div><label for="review-note">Review note</label><input id="review-note" placeholder="What did you check?" /></div>
      </div>
      <div class="actions">
        <button class="btn secondary" id="save-review">Save revision</button>
        <button class="btn" id="approve-review">Approve</button>
        <button class="btn danger" id="reject-review">Reject</button>
      </div>
      <div class="notice">Editing bumps the revision and clears any prior approval. Approval is recorded with the reviewer and timestamp.</div>`;
    $('#save-review').onclick = async () => {
      try {
        await api('/api/reports/' + id, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ markdown: $('#review-text').value }) });
        toast('Revision saved. Approval status reset.', 'good');
        review();
      } catch (err) { toast(err.message, 'bad'); }
    };
    [['approve-review', 'approved'], ['reject-review', 'rejected']].forEach(([buttonId, decision]) => {
      $('#' + buttonId).onclick = async () => {
        try {
          await api('/api/reports/' + id + '/review', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ decision, reviewer: $('#reviewer').value, note: $('#review-note').value }),
          });
          toast(`Report ${decision}. Decision written to the audit trail.`, decision === 'approved' ? 'good' : '');
          review();
        } catch (err) { toast(err.message, 'bad'); }
      };
    });
    reveal();
  };
  $('#report-select').onchange = load;
  load();
}

/* ------------------------------ Audit ------------------------------ */
async function audit() {
  app.innerHTML = skeletonPanel();
  const data = await api('/api/dashboard');
  const recent = data.recent || [];
  app.innerHTML = `<div class="page">
    ${shell('Provenance', 'Audit trail',
      'A chronological account of planning, retrieval, verification, synthesis and review. One event per agent transition.',
      'Select a report check to inspect its full sequence of recorded events.')}
    <div class="two-col">
      <section class="panel reveal" style="--i:1">
        <div class="panel-head"><div><h2>Requests</h2><p class="sub">${recent.length} recent.</p></div></div>
        <div class="stack">
          ${recent.length ? recent.map(r => `<button class="passage" data-audit="${esc(r.request_id)}" style="text-align:left;cursor:pointer;width:100%;background:#fffefb">
            <div class="split-label"><b class="mono">${esc(r.request_id)}</b>${badge(r.status)}</div>
            <div style="font-size:13px;margin-top:4px">${esc(r.question)}</div>
            <div class="small">${esc((r.created_at || '').replace('T', ' ').slice(0, 19))}</div>
          </button>`).join('') : '<div class="empty">No requests recorded.</div>'}
        </div>
      </section>
      <section class="panel reveal" style="--i:2">
        <div class="panel-head"><div><h2>Event chain</h2><p class="sub" id="audit-sub">Select a request.</p></div></div>
        <div id="audit-events" class="stack">          <div class="small">No record selected.</div></div>
      </section>
    </div>
  </div>`;
  $$('[data-audit]').forEach(btn => btn.onclick = async () => {
    const events = await api('/api/audit/' + btn.dataset.audit);
    $('#audit-sub').textContent = `${events.length} events · ${btn.dataset.audit}`;
    $('#audit-events').innerHTML = events.map(e => `<div class="activity"><span class="rail"><span class="dot"></span></span>
      <div><b>${esc(e.agent)}</b><div class="small mono">${esc(e.event_type)}</div>
      <div class="small">${esc((e.details_json || '').slice(0, 150))}</div>
      <div class="small mono">${esc((e.created_at || '').slice(11, 19))}</div></div></div>`).join('');
    toast(`${events.length} audit events loaded.`);
  });
  reveal();
}

/* ------------------------------ router ------------------------------ */
const pages = { dashboard, research, sources, documents, evidence, verification, evaluation, review, audit };
const crumbNames = {
  dashboard: 'Overview', research: 'Report check', sources: 'Source registry',
  documents: 'Ingestion', evidence: 'Evidence explorer', verification: 'Verification',
  evaluation: 'Evaluation', review: 'Human review', audit: 'Audit trail',
};
function navigate(page) {
  if (!pages[page]) return;
  state.page = page;
  $$('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.page === page));
  $('#crumb').textContent = crumbNames[page] || page;
  document.querySelector('.shell').classList.remove('nav-open');
  if (location.hash !== '#' + page) history.replaceState(null, '', '#' + page);
  window.scrollTo({ top: 0, behavior: 'smooth' });
  pages[page]().catch(err => { app.innerHTML = `<div class="panel notice danger">${esc(err.message)}</div>`; });
}

function mobileToggle() {
  if (window.innerWidth > 860 || $('.nav-toggle')) return;
  const button = document.createElement('button');
  button.className = 'nav-toggle btn secondary small';
  button.textContent = 'Menu';
  button.style.cssText = 'position:fixed;left:16px;bottom:16px;z-index:50;box-shadow:0 10px 24px -12px rgba(0,0,0,.5)';
  button.onclick = () => document.querySelector('.shell').classList.toggle('nav-open');
  document.body.appendChild(button);
}

paintIcons();
$$('.nav-item').forEach(button => button.onclick = () => navigate(button.dataset.page));
$('.brand').onclick = event => { if (event.currentTarget.dataset.page) { event.preventDefault(); navigate('dashboard'); } };
mobileToggle();
const startPage = (location.hash || '').replace('#', '');
navigate(pages[startPage] ? startPage : 'dashboard');
