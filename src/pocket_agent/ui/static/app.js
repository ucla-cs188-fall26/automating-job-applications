'use strict';
const $ = id => document.getElementById(id);
let token = '', profile = {}, revision = 0, savedAnswers = [], showExtracted = false;
const autosaves = new Map();
function notice(message, error = false) { $('notice').textContent = message; $('notice').dataset.error = String(error); }
async function request(path, options) {
  const headers = {...(options.headers || {})};
  if (token) headers.Authorization = 'Bearer ' + token;
  if (options.body && !(options.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const response = await fetch(path, {...options, headers});
  let body = {};
  try { body = await response.json(); } catch {
    if (response.ok) throw new Error('The server sent an unexpected response. Reload and try again.');
    body = {detail: response.status === 413 ? 'That upload is too large. Choose a PDF of 10 MB or smaller.'
      : 'The server could not complete this request (' + response.status + '). Try again shortly.'};
  }
  return {response, body};
}
// The access token lives only in memory. The server mints a new one from the Keychain session.
async function refreshSession() {
  const {response, body} = await request('/api/session', {method:'POST'});
  token = response.ok && typeof body.access_token === 'string' ? body.access_token : '';
  return token !== '';
}
async function api(path, options = {}) {
  let {response, body} = await request(path, options);
  if (response.status === 401 && token && await refreshSession()) ({response, body} = await request(path, options));
  if (!response.ok) {
    if (response.status === 401 && !options.keepSession) signOut();
    throw new Error(typeof body.detail === 'string' ? body.detail : 'Check the fields and try again.');
  }
  return body;
}
function bindForm(id, action) {
  $(id).addEventListener('submit', async event => {
    event.preventDefault();
    const button = event.submitter; if (button) button.disabled = true;
    try { await action(event); } catch (error) { notice(error.message, true); }
    finally { if (button) button.disabled = false; }
  });
}
async function flushPending() {
  const keys = [...autosaves.keys()];
  for (const key of keys) {
    const record = autosaves.get(key);
    if (record && record.pending !== null) {
      try { await flushAnswer(key); } catch { /* a failed save stays pending for the next attempt */ }
    }
  }
}
function signOut() {
  for (const record of autosaves.values()) clearTimeout(record.timer);
  autosaves.clear();
  token = ''; profile = {}; revision = 0; savedAnswers = []; showExtracted = false;
  $('workspace').hidden = true; $('auth').hidden = false; $('logout').hidden = true;
  $('questionList').replaceChildren(); $('runList').replaceChildren(); $('profileForm').reset();
  $('extractedSummary').replaceChildren(); $('repeatDetails').replaceChildren();
  $('parseState').textContent = ''; $('identity').textContent = '';
  $('profile').hidden = true; $('answers').hidden = true; $('apply').hidden = true;
  $('resumeState').textContent = 'Upload your resume first. We will fill in the details for you.';
  $('advanced').value = '{}'; $('resumeFile').value = '';
  resetProgress(); $('fillResult').textContent = ''; $('askCard').hidden = true; $('continueFill').hidden = true;
  if (desk.socket) { desk.socket.close(); desk.socket = null; }
  desk.phase = 'idle'; desk.asking = null;
}
$('logout').addEventListener('click', async () => {
  try { await flushPending(); await api('/api/auth/logout', {method:'POST'}); notice('You have signed out on this computer.'); }
  catch { notice('Signed out here. EZ Jobs could not confirm the session was revoked.', true); }
  finally { signOut(); }
});
async function finishSignIn(result) {
  token = result.access_token;
  try { await reload(); notice(profile.resume_object ? 'Welcome back. Your resume details are ready.' : 'Start by uploading your resume. We will fill in your details automatically.'); }
  catch (error) {
    // Keep the valid session so a temporary profile-fetch failure can be retried.
    $('logout').hidden = false; $('workspace').hidden = false; $('auth').hidden = true;
    throw error;
  }
}
function randomOAuthValue() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return btoa(String.fromCharCode(...bytes)).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
}
$('googleLogin').addEventListener('click', async () => {
  $('googleLogin').disabled = true;
  try {
    const verifier = randomOAuthValue(), state = randomOAuthValue();
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier)));
    const challenge = btoa(String.fromCharCode(...digest)).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
    const result = await api('/api/auth/google/start', {method:'POST', body:JSON.stringify({challenge,state})});
    sessionStorage.setItem('pocketGoogleFlow', JSON.stringify({verifier,state,created:Date.now()}));
    window.location.assign(result.url);
  } catch (error) { notice(error.message,true); $('googleLogin').disabled = false; }
});
async function completeGoogleSignIn() {
  if (window.location.pathname !== '/auth/callback') return;
  const params = new URLSearchParams(window.location.search);
  const rejected = params.has('error') || new URLSearchParams(window.location.hash.slice(1)).has('error');
  history.replaceState(null, '', '/');
  try {
    const stored = sessionStorage.getItem('pocketGoogleFlow');
    sessionStorage.removeItem('pocketGoogleFlow');
    const flow = stored ? JSON.parse(stored) : null;
    if (rejected) throw new Error('Google sign-in was cancelled or rejected. Please try again.');
    if (!flow || flow.state !== params.get('pa_state') || Date.now()-flow.created > 600000 || !params.get('code')) {
      throw new Error('Sign-in expired or started in another tab. Click Continue with Google again here.');
    }
    const result = await api('/api/auth/google/exchange', {method:'POST', body:JSON.stringify({code:params.get('code'),verifier:flow.verifier})});
    await finishSignIn(result);
  } catch (error) { notice(error.message,true); }
}
const text = value => (value === null || value === undefined ? '' : String(value).trim());
const joined = (parts, separator = ', ') => parts.map(text).filter(Boolean).join(separator);
const LINK_NAMES = {github:'GitHub', linkedin:'LinkedIn', portfolio:'Portfolio', website:'Website'};
// Each section is a list of entries: a main line, an optional detail line, and optional bullets or chips.
function resumeSections(data) {
  const location = data.location || {};
  const contact = [['Name', data.name], ['Email', data.email], ['Phone', data.phone],
    ['Location', joined([location.city, location.region, location.country])]]
    .filter(([, value]) => text(value)).map(([label, value]) => ({main:text(value), detail:label}));
  const links = Object.entries(data.links || {}).filter(([, url]) => text(url))
    .map(([name, url]) => ({main:text(url), detail:LINK_NAMES[name] || name, url:text(url)}));
  const education = (data.education || []).filter(school => text(school.school) || text(school.degree)).map(school => ({
    main: joined([joined([school.degree, school.field], ' in '), school.school]),
    detail: joined([school.start && school.graduation ? school.start + ' to ' + school.graduation : school.graduation || school.end || school.start,
      school.gpa ? 'GPA ' + school.gpa : ''], ' · ')}));
  const experience = (data.experience || []).filter(job => text(job.title) || text(job.org)).map(job => ({
    main: joined([job.title, job.org], ' at '), detail: joined([job.start, job.end], ' to '),
    bullets: (job.highlights || []).map(text).filter(Boolean)}));
  const skills = (Array.isArray(data.skills) ? data.skills : Object.values(data.skills || {}).flat()).map(text).filter(Boolean);
  return [['Contact', contact], ['Links', links], ['Education', education], ['Experience', experience],
    ['Skills', skills.length ? [{chips:skills}] : []]].filter(([, entries]) => entries.length);
}
function renderResumeSummary() {
  const sections = resumeSections(profile);
  $('extractedSummary').replaceChildren();
  if (!sections.length) return;
  const heading = document.createElement('p');
  heading.textContent = 'Imported from your resume: ' + sections.map(([title]) => title.toLowerCase()).join(', ') + '.';
  const details = document.createElement('details'), summary = document.createElement('summary');
  summary.textContent = 'View extracted details';
  const grid = document.createElement('div'); grid.className = 'resume-sections';
  for (const [title, entries] of sections) {
    const section = document.createElement('section'); section.className = 'resume-section ' + title.toLowerCase();
    const label = document.createElement('h4'); label.textContent = title; section.append(label);
    for (const entry of entries) {
      const item = document.createElement('div'); item.className = 'resume-entry';
      if (entry.chips) {
        for (const skill of entry.chips) { const chip = document.createElement('span'); chip.className = 'chip'; chip.textContent = skill; item.append(chip); }
      } else {
        const main = document.createElement(entry.url ? 'a' : 'p'); main.className = 'entry-main'; main.textContent = entry.main;
        if (entry.url) { try { const url = new URL(entry.url); if (['http:','https:'].includes(url.protocol)) { main.href = url.href; main.target = '_blank'; main.rel = 'noopener noreferrer'; } } catch {} }
        item.append(main);
        if (entry.detail) { const detail = document.createElement('p'); detail.className = 'entry-detail'; detail.textContent = entry.detail; item.append(detail); }
        if (entry.bullets && entry.bullets.length) {
          const list = document.createElement('ul');
          for (const bullet of entry.bullets) { const li = document.createElement('li'); li.textContent = bullet; list.append(li); }
          item.append(list);
        }
      }
      section.append(item);
    }
    grid.append(section);
  }
  details.append(summary, grid);
  $('extractedSummary').append(heading, details);
}
function setField(name, value) { $('profileForm').elements.namedItem(name).value = value || ''; }
function onboardingState() {
  const hasResume = Boolean(profile.resume_object);
  $('profile').hidden = !hasResume; $('answers').hidden = !hasResume;
  const missing = (profile.onboarding || {}).missing_fields || [];
  $('apply').hidden = !hasResume || missing.length > 0;
  renderResumeSummary();
  const fromResume = (profile.onboarding || {}).extracted_values || {};
  for (const control of Array.from($('profileForm').elements)) {
    if (!control.name || !control.closest) continue;
    const label = control.closest('label');
    if (!label || label.closest('details')) continue;
    label.hidden = !showExtracted && Boolean(control.value.trim());
    markField(label, control, fromResume);
  }
  $('editExtracted').textContent = showExtracted ? 'Show only missing details' : 'Edit extracted details';
}
// Every field says the same way whether it is required, and whether its value came from the resume.
const RESUME_PATHS = {name:'name', email:'email', phone:'phone', phone_country:'phone_country', city:'location.city', region:'location.region', country:'location.country',
  address_line_1:'location.address_line_1', postal_code:'location.postal_code', school:'education.0.school', degree:'education.0.degree',
  graduation:'education.0.graduation', skills:'skills'};
function markField(label, control, fromResume) {
  let tag = label.querySelector(':scope > .field-tag');
  if (!tag) { tag = document.createElement('span'); tag.className = 'field-tag'; label.insertBefore(tag, control.closest('label > *') || control); }
  const path = RESUME_PATHS[control.name] || control.name;
  const extracted = Object.keys(fromResume).some(key => key === path || key.startsWith(path + '.'));
  const parts = [control.required ? 'Required' : 'Optional'];
  if (!control.required && label.dataset.why) parts.push(label.dataset.why);
  if (extracted && control.value.trim()) parts.push('From your resume');
  tag.textContent = parts.join(' · ');
  tag.dataset.required = String(control.required);
}
$('editExtracted').addEventListener('click', () => { showExtracted = !showExtracted; onboardingState(); });
function repeatDetails() {
  $('repeatDetails').replaceChildren();
  const field = (name,label,value,required=false,multiline=false) => {
    const wrapper=document.createElement('label'); wrapper.textContent=label;
    const control=document.createElement(multiline ? 'textarea' : 'input');
    control.name=name; control.value=value || ''; control.required=required;
    wrapper.append(control); $('repeatDetails').append(wrapper);
  };
  (profile.education || []).slice(1).forEach((school,offset) => {
    const index=offset+1;
    for (const [key,label] of [['school','School'],['degree','Degree'],['field','Field of study'],['start','Start date'],['graduation','Graduation date']]) {
      field('education.'+index+'.'+key,'Education '+(index+1)+' · '+label,school[key],['school','degree'].includes(key));
    }
  });
  (profile.experience || []).forEach((job,index) => {
    for (const [key,label] of [['title','Job title'],['org','Employer'],['start','Start date'],['end','End date or Present']]) {
      field('experience.'+index+'.'+key,'Experience '+(index+1)+' · '+label,job[key],['title','org'].includes(key));
    }
    field('experience.'+index+'.highlights','Experience '+(index+1)+' · Accomplishments (one per line)',(job.highlights || []).join('\n'),false,true);
  });
}
function fillProfile() {
  const location = profile.location || {}, education = (profile.education || [])[0] || {};
  for (const name of ['name','email','phone','phone_country']) setField(name, profile[name]);
  for (const name of ['address_line_1','city','region','postal_code','country']) setField(name, location[name]);
  for (const name of ['school','degree','graduation']) setField(name, education[name]);
  const citizenship = profile.citizenship || {};
  setField('citizenship_country', citizenship.country);
  setField('authorized_us', Array.isArray(citizenship.authorized_to_work) ? (citizenship.authorized_to_work.includes('US') ? 'yes' : 'no') : '');
  setField('requires_sponsorship', typeof citizenship.requires_sponsorship === 'boolean' ? (citizenship.requires_sponsorship ? 'yes' : 'no') : '');
  setField('permanent_resident_us', Array.isArray(citizenship.permanent_residence) ? (citizenship.permanent_residence.includes('US') ? 'yes' : 'no') : '');
  const skills = profile.skills || [];
  setField('skills', (Array.isArray(skills) ? skills : Object.values(skills).flat()).join(', '));
  const roles = (profile.preferences || {}).roles || [];
  setField('roles', Array.isArray(roles) ? roles.join(', ') : roles);
  repeatDetails();
  $('advanced').value = JSON.stringify(profile, null, 2);
  $('revision').textContent = revision ? 'Saved · revision ' + revision : 'Your profile has not been saved yet.';
  $('resumeState').textContent = profile.resume_object ? 'Resume saved. Upload a newer version to refresh extracted details.' : 'Upload your resume first. We will fill in the details for you.';
  onboardingState();
}
function buildProfile() {
  let data;
  try { data = JSON.parse($('advanced').value); } catch { throw new Error('The advanced profile must contain valid JSON.'); }
  if (!data || Array.isArray(data) || typeof data !== 'object') throw new Error('The advanced profile must be a JSON object.');
  const field = name => $('profileForm').elements.namedItem(name).value.trim();
  for (const name of ['name','email','phone','phone_country']) data[name] = field(name);
  data.location = {...data.location, address_line_1:field('address_line_1'), city:field('city'), region:field('region'), postal_code:field('postal_code'), country:field('country')};
  const education = Array.isArray(data.education) ? data.education : [];
  data.education = [{...education[0],school:field('school'),degree:field('degree'),graduation:field('graduation')},...education.slice(1)];
  data.education.slice(1).forEach((school,offset) => {
    for (const key of ['school','degree','field','start','graduation']) {
      const control=$('profileForm').elements.namedItem('education.'+(offset+1)+'.'+key);
      if (control) school[key]=control.value.trim();
    }
  });
  (data.experience || []).forEach((job,index) => {
    for (const key of ['title','org','start','end','highlights']) {
      const control=$('profileForm').elements.namedItem('experience.'+index+'.'+key);
      if (control) job[key]=key==='highlights' ? control.value.split('\n').map(x=>x.trim()).filter(Boolean) : control.value.trim();
    }
  });
  const authorized = field('authorized_us'), sponsorship = field('requires_sponsorship');
  if (!['yes','no'].includes(authorized) || !['yes','no'].includes(sponsorship)) throw new Error('Answer work authorization and sponsorship before saving your profile.');
  const citizenship = {...data.citizenship};
  const withUS = (countries, choice) => [...(Array.isArray(countries) ? countries.filter(country => country !== 'US') : []), ...(choice === 'yes' ? ['US'] : [])];
  citizenship.authorized_to_work = withUS(citizenship.authorized_to_work, authorized);
  citizenship.requires_sponsorship = sponsorship === 'yes';
  citizenship.country = field('citizenship_country');
  const residence = field('permanent_resident_us');
  if (residence) citizenship.permanent_residence = withUS(citizenship.permanent_residence, residence);
  else if (Array.isArray(citizenship.permanent_residence)) citizenship.permanent_residence = citizenship.permanent_residence.filter(country => country !== 'US');
  data.citizenship = citizenship;
  data.skills = field('skills').split(',').map(x => x.trim()).filter(Boolean);
  data.preferences = {...data.preferences, roles:field('roles').split(',').map(x => x.trim()).filter(Boolean)};
  if (profile.resume_object) data.resume_object = profile.resume_object;
  return data;
}
async function saveProfile(data) {
  const row = await api('/api/account/profile', {method:'PUT', body:JSON.stringify({data,expected_revision:revision})});
  profile = row.data; revision = row.revision; fillProfile();
}
bindForm('profileForm', async () => { await saveProfile(buildProfile()); notice('Profile saved.'); });
$('resumeFile').addEventListener('change', async () => {
  const input = $('resumeFile'), file = input.files[0];
  if (!file) return;
  input.disabled = true;
  const busy = on => {
    // Reading a resume takes a few seconds. Say so clearly, and keep the profile from being edited meanwhile.
    $('parseState').dataset.busy = String(on); $('uploadButton').dataset.busy = String(on);
    $('uploadButton').textContent = on ? 'Reading…' : 'Upload';
    for (const button of $('profileForm').querySelectorAll('button')) button.disabled = on;
    $('profile').setAttribute('aria-busy', String(on));
  };
  try {
    if (file.size > 10 * 1024 * 1024) throw new Error('Choose a PDF resume, 10 MB or smaller.');
    const form = new FormData(); form.append('file',file); form.append('expected_revision',String(revision));
    const provider = aiReady(aiChoice()) ? aiChoice() : 'none';
    form.append('provider', provider);
    busy(true);
    $('parseState').textContent = (provider === 'none' ? 'Reading your resume' : 'Reading your resume with ' + AI_NAMES[provider][0])
      + ' and filling in your details. This takes a few seconds.';
    try {
      const uploaded = await api('/api/account/resume', {method:'POST', body:form});
      profile = uploaded.profile.data; revision = uploaded.profile.revision; showExtracted = false;
      fillProfile();
      const warnings = uploaded.warnings || [];
      const message = warnings.length ? warnings.join(' ') : 'Resume saved and details filled. Answer only the remaining questions below.';
      $('parseState').textContent = message; notice(message,warnings.length > 0);
    } catch(error) { $('parseState').textContent = 'Resume import did not finish. Your previous profile is unchanged.'; throw error; }
  } catch(error) { notice(error.message, true); }
  finally { busy(false); input.disabled = false; input.value = ''; }
});
function autosaveRecord(key, label, status) {
  if (!autosaves.has(key)) autosaves.set(key, {pending:null, inFlight:false, timer:null});
  const record = autosaves.get(key); record.label = label; record.status = status;
  return record;
}
// One request per key at a time; whatever was typed during it is sent next, so the last value typed is the one stored.
async function flushAnswer(key) {
  const record = autosaves.get(key);
  if (!record) return;
  clearTimeout(record.timer); record.timer = null;
  if (record.inFlight || record.pending === null) return;
  const value = record.pending; record.pending = null; record.inFlight = true;
  record.status.textContent = 'Saving…';
  const path = '/api/account/answers/' + encodeURIComponent(key);
  try {
    if (value.trim()) await api(path, {method:'PUT', body:JSON.stringify({value, label:record.label}), keepSession:true});
    else await api(path, {method:'DELETE', keepSession:true});
    if (record.pending === null) record.status.textContent = value.trim() ? 'Saved' : 'Removed';
  } catch(error) {
    record.pending = value;
    record.status.textContent = error.message;
  }
  finally {
    record.inFlight = false;
    if (autosaves.get(key) === record && record.pending !== null) await flushAnswer(key);
  }
}
function answerInput(key, label, value, choices) {
  let input;
  if (choices && choices.length) {
    input = document.createElement('select');
    const blank = document.createElement('option'); blank.value = ''; blank.textContent = 'Choose your answer'; input.append(blank);
    for (const choice of choices) {
      const option = document.createElement('option'); option.value = choice; option.textContent = choice;
      if (choice === value) option.selected = true;
      input.append(option);
    }
    const other = document.createElement('option'); other.value = '__other__'; other.textContent = 'Other'; input.append(other);
  } else {
    input = document.createElement('input'); input.value = value; input.maxLength = 20000;
  }
  const status = document.createElement('span'); status.className = 'muted'; status.setAttribute('role','status');
  autosaveRecord(key, label, status);
  input.addEventListener('input', () => {
    const record = autosaves.get(key); record.pending = input.value;
    clearTimeout(record.timer); record.timer = setTimeout(() => flushAnswer(key), 600);
  });
  input.addEventListener('blur', () => flushAnswer(key));
  input.addEventListener('change', () => flushAnswer(key));
  return {input, status};
}
function renderQuestions(questions) {
  $('questionList').replaceChildren();
  const entries = new Map(savedAnswers.map(a => [a.key,a]));
  for (const question of questions) {
    const saved = entries.get(question.key), row = document.createElement('div'); row.className = 'question';
    const heading = document.createElement('h3'); heading.textContent = question.label;
    if (question.sensitive) { const badge = document.createElement('span'); badge.className = 'badge'; badge.textContent = 'Sensitive · optional'; heading.append(badge); }
    const label = document.createElement('label'); label.textContent = 'Your answer';
    const {input, status} = answerInput(question.key, question.label, saved ? saved.value : '', question.choices);
    label.append(input); row.append(heading, label, status); $('questionList').append(row);
  }
  const asked = new Set(questions.map(q => q.key));
  const learned = savedAnswers.filter(a => !asked.has(a.key));
  if (learned.length) {
    // Mostly one company's questions: reused automatically when a form asks the same thing, so kept out of the way.
    const box = document.createElement('details'), summary = document.createElement('summary');
    summary.textContent = `Answers from past applications (${learned.length})`;
    const hint = document.createElement('p'); hint.className = 'muted'; hint.textContent = 'Reused automatically when a form asks the same question. Edit one here, or clear it to remove it.';
    box.append(summary, hint);
    for (const answer of learned) {
      const row = document.createElement('div'); row.className = 'question';
      const label = document.createElement('label'); label.textContent = answer.label || answer.key;
      const {input, status} = answerInput(answer.key, answer.label || '', answer.value);
      label.append(input); row.append(label, status); box.append(row);
    }
    $('questionList').append(box);
  }
}
const RUN_STATUS = {review:'Ready for review', blocked:'Needed you', stopped:'Stopped before Review'};
// Runs arrive newest first. One row per application: its latest result and how many times it was filled.
function latestRuns(runs) {
  const byUrl = new Map();
  for (const run of runs) {
    const seen = byUrl.get(run.url);
    if (seen) seen.attempts += 1; else byUrl.set(run.url, {...run, attempts:1});
  }
  return [...byUrl.values()];
}
function renderRuns(runs) {
  $('runList').replaceChildren();
  if (!runs.length) { const p = document.createElement('p'); p.className = 'muted'; p.textContent = 'Your fills will appear here.'; $('runList').append(p); }
  for (const run of latestRuns(runs)) {
    const row = document.createElement('article'); row.className = 'run';
    const status = document.createElement('strong');
    status.textContent = joined([RUN_STATUS[run.status] || run.status, new Date(run.created_at).toLocaleString(),
      run.attempts > 1 ? 'filled ' + run.attempts + ' times' : ''], ' · ');
    row.append(status);
    try { const url = new URL(run.url); if (!['http:','https:'].includes(url.protocol)) throw new Error(); const a = document.createElement('a'); a.href = url.href; a.textContent = url.href; a.target = '_blank'; a.rel = 'noopener noreferrer'; row.append(a); } catch { const p = document.createElement('p'); p.textContent = String(run.url || ''); row.append(p); }
    if (Array.isArray(run.unresolved) && run.unresolved.length) {
      const label = document.createElement('p'); label.textContent = 'Questions to review:'; const list = document.createElement('ul');
      for (const question of run.unresolved) { const item = document.createElement('li'); item.textContent = typeof question === 'string' ? question : String(question.label || question.key || 'Unanswered question'); list.append(item); }
      row.append(label,list);
    }
    $('runList').append(row);
  }
}
async function reload(options = {}) {
  const result = await api('/api/account'); profile = result.profile ? result.profile.data : {}; revision = result.profile ? result.profile.revision : 0;
  savedAnswers = result.answers || [];
  if (options.profile !== false) fillProfile();
  const focused = document.activeElement && document.activeElement.closest && document.activeElement.closest('#questionList');
  const dirty = [...autosaves.values()].some(record => record.pending !== null);
  if (!(options.profile === false && (focused || dirty))) renderQuestions(result.questions);
  renderRuns(result.runs || []);
  $('identity').textContent = result.user.email || 'YOUR WORKSPACE'; $('workspace').hidden = false; $('auth').hidden = true; $('logout').hidden = false;
  desk.open();
  if (!aiStatus) loadAI();
}
$('deleteData').addEventListener('click', async () => {
  if (!window.confirm('Delete your profile, resumes, saved answers, and fill history from EZ Jobs? This cannot be undone.')) return;
  $('deleteData').disabled = true;
  try { await api('/api/account', {method:'DELETE'}); signOut(); notice('Your EZ Jobs data was deleted. Your Google sign-in itself remains with Supabase.'); }
  catch (error) { notice(error.message, true); }
  finally { $('deleteData').disabled = false; }
});
$('reload').addEventListener('click', async () => { try { await reload(); notice('Account reloaded.'); } catch(error) { notice(error.message,true); } });
const desk = {socket:null, phase:'idle', asking:null, control:null, watching:false};
const fillStatus = {review:'Ready for your review. Check the browser window and click Submit yourself.',
  blocked:'The form needs you before it can continue. Finish the step in the browser window, then click Continue on this page.',
  watching:'The form needs you before it can continue. Fix it in the browser window and filling picks up by itself, or click Continue on this page.',
  stopped:'The fill stopped before Review. Check the browser window.'};
// One live line while filling, a short summary when it ends.
const progress = {section:'', filled:0, answered:0, drafted:0, skipped:0, ai:0, error:false};
function resetProgress() {
  Object.assign(progress, {section:'', filled:0, answered:0, drafted:0, skipped:0, ai:0, error:false});
  showNow('');
}
function showNow(text, error = false) {
  const now = $('fillNow'); now.textContent = text; now.hidden = !text;
  now.dataset.error = String(error); now.dataset.busy = String(desk.phase !== 'idle' && !error);
}
function progressText() {
  const section = progress.section.replace(/[:\s]+$/, '');
  return 'Filling' + (section ? ' ' + section : '') + (progress.filled ? ' · ' + progress.filled + ' filled' : '');
}
function summaryText() {
  const parts = [[progress.filled, 'filled'], [progress.answered, 'answered by you'], [progress.drafted, 'AI drafts used'], [progress.skipped, 'skipped'], [progress.ai, progress.ai === 1 ? 'AI request' : 'AI requests']];
  return parts.filter(([count]) => count).map(([count, what]) => count + ' ' + what).join(' · ') || 'Nothing was filled.';
}
function setPhase(phase) {
  desk.phase = phase;
  $('fill').disabled = phase !== 'idle'; $('continueFill').disabled = phase !== 'idle';
  $('askCard').hidden = phase !== 'asking';
}
// The ask card mirrors the form's own control: its menu, its radio or tick boxes, Yes/No, a date, or a text box.
const TICK = {Yes:'Yes, tick it', No:'No, leave it unticked'};
function choiceButtons(options, labels) {
  const group = document.createElement('div'); group.className = 'ask-choices'; group.setAttribute('role', 'radiogroup');
  options.forEach((value, index) => {
    const button = document.createElement('button'); button.type = 'button'; button.textContent = labels[index];
    button.dataset.value = value; button.setAttribute('role', 'radio'); button.setAttribute('aria-checked', 'false');
    button.addEventListener('click', () => {
      for (const other of group.children) other.setAttribute('aria-checked', String(other === button));
    });
    group.append(button);
  });
  return [group, () => { const on = group.querySelector('[aria-checked=true]'); return on ? on.dataset.value : ''; }];
}
function choiceBoxes(options, multiple) {
  const group = document.createElement('fieldset'); group.className = 'ask-choices';
  for (const value of options) {
    const label = document.createElement('label'); label.className = 'check';
    const input = document.createElement('input'); input.type = multiple ? 'checkbox' : 'radio'; input.name = 'askChoice'; input.value = value;
    label.append(input, document.createTextNode(value)); group.append(label);
  }
  // "Select all that apply" goes back one option per line, so a label with a comma stays whole.
  return [group, () => [...group.querySelectorAll('input:checked')].map(input => input.value).join('\n')];
}
function updateWorkdayChoices(select, options) {
  const blank = document.createElement('option');
  blank.value = ''; blank.textContent = options.length ? 'Choose one' : 'No choices available';
  select.replaceChildren(blank);
  for (const value of options) {
    const option = document.createElement('option');
    option.value = value; option.textContent = value; select.append(option);
  }
  select.disabled = !options.length;
}
function workdayChoiceControl(event) {
  const wrap = document.createElement('div');
  const search = document.createElement('input');
  search.type = 'search'; search.maxLength = 200; search.placeholder = 'Search Workday choices';
  search.setAttribute('aria-label', 'Search Workday choices');
  const button = document.createElement('button');
  button.type = 'button'; button.textContent = 'Search';
  const select = document.createElement('select');
  select.id = 'askValue'; select.setAttribute('aria-label', 'Workday choices');
  const note = document.createElement('p');
  note.setAttribute('role', 'status');
  note.textContent = event.options.length ? '' : 'Search for a choice, then select a result.';
  updateWorkdayChoices(select, event.options);
  button.addEventListener('click', () => {
    const query = search.value.trim();
    if (!query || button.disabled) return;
    button.disabled = true;
    updateWorkdayChoices(select, []);
    note.textContent = 'Searching Workday…';
    desk.socket.send(JSON.stringify({type: 'choice_search', question_id: event.question_id, query}));
  });
  search.addEventListener('keydown', key => {
    if (key.key === 'Enter') { key.preventDefault(); button.click(); }
  });
  wrap.append(search, button, select, note);
  return [wrap, () => select.value, result => {
    button.disabled = false;
    updateWorkdayChoices(select, result.options);
    note.textContent = result.error || (result.options.length ? '' : 'No matches. Try a shorter search or choose in Workday.');
  }];
}
function askControl(event) {
  if (event.can_search) return workdayChoiceControl(event);
  const options = event.options || [];
  const yesNo = options.length === 2 && options[0] === 'Yes' && options[1] === 'No';
  if (event.kind === 'checkbox' && options.length) return choiceButtons(options, options.map(value => TICK[value] || value));
  if (yesNo && event.kind !== 'multicheck') return choiceButtons(options, options);
  if (event.kind === 'multicheck' && options.length) return choiceBoxes(options, true);
  if (event.kind === 'radio' && options.length) return choiceBoxes(options, false);
  let control;
  if (event.kind === 'password') {
    // An existing account's password for the account step. Sent once; never saved as an answer.
    control = document.createElement('input'); control.type = 'password'; control.autocomplete = 'current-password';
    control.id = 'askValue'; control.maxLength = 200;
    return [control, () => control.value];
  }
  if (event.kind === 'typeahead' && options.length) {
    // A search box on the form, so typing stays allowed; its suggestions come along.
    control = document.createElement('input'); control.setAttribute('list', 'askSuggestions');
    const list = document.createElement('datalist'); list.id = 'askSuggestions';
    for (const label of options) { const option = document.createElement('option'); option.value = label; list.append(option); }
    control.id = 'askValue'; control.maxLength = 20000;
    const wrap = document.createElement('div'); wrap.append(control, list);
    return [wrap, () => control.value];
  }
  if (options.length) {
    control = document.createElement('select');
    const blank = document.createElement('option'); blank.value = ''; blank.textContent = 'Choose one'; control.append(blank);
    for (const label of options) { const option = document.createElement('option'); option.value = label; option.textContent = label; control.append(option); }
  } else {
    control = document.createElement(event.kind === 'textarea' ? 'textarea' : 'input');
    if (event.kind === 'date') control.type = 'date';
    control.maxLength = 20000;
  }
  control.id = 'askValue';
  return [control, () => control.value];
}
// Put the AI's draft into the card's own control, so using it is one click and editing it is ordinary typing.
function prefill(control, draft) {
  const picks = draft.split('\n');
  for (const button of control.querySelectorAll('[role=radio]')) button.setAttribute('aria-checked', String(button.dataset.value === draft));
  for (const input of control.querySelectorAll('input[type=checkbox], input[type=radio]')) input.checked = picks.includes(input.value);
  const field = control.matches('input, textarea, select') ? control : control.querySelector('input:not([type=checkbox]):not([type=radio]), textarea');
  if (field) field.value = draft;
}
function showAsk(event) {
  desk.asking = event;
  $('askSection').textContent = event.label; $('askQuestion').textContent = event.question;
  const [control, read, showChoices] = askControl(event);
  desk.control = control; desk.read = read; desk.showChoices = showChoices;
  $('askDraftNote').hidden = true;
  $('askSend').textContent = 'Send answer';
  const askAI = $('askAI');
  askAI.hidden = !event.can_draft; askAI.disabled = false; askAI.textContent = 'Ask AI for this';
  $('askControl').replaceChildren(control);
  const remember = $('askRemember');
  remember.checked = false;
  $('askRememberLabel').hidden = !event.sensitive;
  setPhase('asking');
}
function askForDraft() {
  if (!desk.asking) return;
  $('askAI').disabled = true; $('askAI').textContent = 'Asking AI…';
  desk.socket.send(JSON.stringify({type:'draft', question_id: desk.asking.question_id}));
}
function showDraft(event) {
  if (!desk.asking || event.question_id !== desk.asking.question_id) return;
  const note = $('askDraftNote'), askAI = $('askAI');
  askAI.disabled = false; askAI.textContent = 'Ask AI again';
  note.hidden = false;
  if (!event.value) {
    note.textContent = event.error || "The AI couldn't draft this. Type your own answer, or skip.";
    return;
  }
  prefill(desk.control, event.value);
  desk.asking.draft = event.value;
  note.textContent = 'Drafted by AI from your profile and resume. Use it as is, edit it first, or skip.';
  $('askSend').textContent = 'Use this answer';
}
function sendAnswer(skip) {
  const value = skip ? '' : desk.read();
  if (!skip && !value && desk.asking && (desk.asking.can_search || (desk.asking.options?.length && desk.asking.kind !== 'typeahead'))) {
    notice('Choose one of the options, or click Skip.', true);
    return;
  }
  // The box is an opt-out. Unchecked means this answer is remembered on this computer.
  const alwaysUse = !skip && desk.asking && desk.asking.sensitive && !$('askRemember').checked;
  desk.socket.send(JSON.stringify({type:'answer', value, skip, always_use: alwaysUse, question_id: desk.asking ? desk.asking.question_id : ''}));
  const usedDraft = !skip && desk.asking.draft && value === desk.asking.draft;
  progress[skip ? 'skipped' : usedDraft ? 'drafted' : 'answered'] += 1;
  if (desk.asking.kind === 'password') $('askControl').replaceChildren();
  desk.asking = null; setPhase('filling'); showNow(progressText());
}
const deskEvents = {
  // A tab that reconnects mid-fill learns about it from the next status or question.
  // A watching message comes while idle: Fill and Continue stay available.
  status: event => {
    if (desk.phase === 'idle' && !desk.watching) setPhase('filling');
    const kind = event.kind || 'note';
    if (kind === 'section') progress.section = event.text;
    if (kind === 'filled') progress.filled += 1;
    if (kind === 'ai') progress.ai += 1;
    if (kind === 'detail') return;
    if (kind === 'blocked') { progress.error = true; showNow(event.text); return; }
    progress.error = false;
    // A note or an AI line shows as it is; the AI finishing goes back to the progress line unless it has something to say.
    showNow(kind === 'note' || kind === 'ai' || (kind === 'ai_done' && event.text) ? event.text : progressText());
  },
  error: event => { progress.error = true; showNow(event.message, true); },
  ask: showAsk,
  draft: showDraft,
  choice_results: event => {
    if (desk.asking?.question_id === event.question_id) desk.showChoices?.(event);
  },
  // After a blocked fill the server watches the browser page and picks up by itself once it is fixed.
  watch: event => {
    desk.watching = event.active;
    $('stopWatching').hidden = !event.active;
    if (event.active) $('fillResult').textContent = fillStatus.watching;
  },
  done: async event => {
    setPhase('idle');
    if (!progress.error) showNow(summaryText());
    $('continueFill').hidden = event.status !== 'blocked';
    const unresolved = event.unresolved.length ? ' Still unanswered: ' + event.unresolved.join(', ') + '.' : '';
    $('fillResult').textContent = fillStatus[event.status] + unresolved; $('fillResult').dataset.status = event.status;
    try { await reload({profile:false}); } catch (error) { notice(error.message, true); }
  },
};
desk.open = () => {
  if (desk.socket) return;
  const socket = new WebSocket('ws://' + window.location.host + '/ws');
  desk.socket = socket;
  socket.addEventListener('message', message => {
    const event = JSON.parse(message.data);
    if (deskEvents[event.type]) deskEvents[event.type](event);
  });
  socket.addEventListener('close', () => {
    if (desk.socket !== socket) return;
    desk.socket = null; setPhase('idle');
    if (token) setTimeout(desk.open, 1000);
  });
};
desk.close = () => { const socket = desk.socket; desk.socket = null; if (socket) socket.close(); setPhase('idle'); };
function startFill(message) {
  if (!desk.socket || desk.socket.readyState !== 1) throw new Error('Still connecting to EZ Jobs. Try again in a moment.');
  // Continue carries on with the same application, so its counts carry on too.
  if (message.type === 'start') resetProgress(); else progress.error = false;
  $('fillResult').textContent = ''; $('continueFill').hidden = true; $('stopWatching').hidden = true;
  desk.watching = false; setPhase('filling');
  desk.socket.send(JSON.stringify({...message, model:aiChoice()}));
}
$('applyForm').addEventListener('submit', event => {
  event.preventDefault();
  try {
    const url = new URL($('jobUrl').value.trim());
    if (url.protocol !== 'https:' || url.username || url.password) throw new Error('Enter an HTTPS application URL without embedded credentials.');
    if (aiChoice() !== 'none' && aiStatus && !aiReady(aiChoice())) throw new Error('Finish setting up your AI in step 01, or choose Off.');
    startFill({type:'start', url:url.href});
  } catch (error) { notice(error.message, true); }
});
$('continueFill').addEventListener('click', () => { try { startFill({type:'continue'}); } catch (error) { notice(error.message, true); } });
$('stopWatching').addEventListener('click', () => {
  desk.watching = false;
  if (desk.socket && desk.socket.readyState === 1) desk.socket.send(JSON.stringify({type:'unwatch'}));
  $('stopWatching').hidden = true;
  $('fillResult').textContent = fillStatus.blocked;
});
$('askSend').addEventListener('click', () => sendAnswer(false));
$('askAI').addEventListener('click', askForDraft);
$('askSkip').addEventListener('click', () => sendAnswer(true));
// The provider requests go to: built in, off, or the one picked under Use my own AI key.
function aiChoice() { return $('model').value === 'own' ? ($('aiProvider').value || 'gemini') : $('model').value; }
// A new storage name, so choices saved before the built-in Gemini existed start on it.
try {
  const saved = localStorage.getItem('pocketAI');
  if (['none','builtin'].includes(saved)) $('model').value = saved;
  else if (['gemini','gpt','claude'].includes(saved)) { $('model').value = 'own'; $('aiProvider').value = saved; }
} catch {}
function aiChanged() { try { localStorage.setItem('pocketAI', aiChoice()); } catch {} renderAI(); }
$('model').addEventListener('change', aiChanged);
$('aiProvider').addEventListener('change', aiChanged);
let aiStatus = null;
const AI_NAMES = {builtin:['Gemini (built in)',''], gemini:['Gemini','GEMINI_API_KEY'], gpt:['OpenAI','OPENAI_API_KEY'], claude:['Claude','ANTHROPIC_API_KEY']};
// Where to get a key, and an example model ID. The user can type any model their account offers.
const AI_HELP = {gemini:['aistudio.google.com/apikey','gemini-2.5-flash'], gpt:['platform.openai.com/api-keys','gpt-5-mini'], claude:['console.anthropic.com/settings/keys','claude-haiku-5-5']};
// Three popular, low-cost models per provider, cheapest-to-run first among good choices. Any other ID can be typed.
const AI_MODELS = {
  gemini:[['gemini-2.5-flash','Gemini 2.5 Flash (recommended, free tier)'],['gemini-2.5-flash-lite','Gemini 2.5 Flash-Lite (cheapest)'],['gemini-flash-latest','Gemini Flash, latest']],
  gpt:[['gpt-5-mini','GPT-5 mini (recommended)'],['gpt-5-nano','GPT-5 nano (cheapest)'],['gpt-4.1-mini','GPT-4.1 mini']],
  claude:[['claude-haiku-5-5','Claude Haiku 5.5 (recommended, cheapest)'],['claude-sonnet-5-5','Claude Sonnet 5.5'],['claude-haiku-4-5','Claude Haiku 4.5']]};
const OTHER_MODEL = '__other';
// The model list for this provider, with the saved model chosen. A saved ID that isn't listed shows as typed.
function renderModelPick(provider, saved) {
  const pick = $('aiModelPick'); if (!pick || !pick.replaceChildren) return;
  const option = (value, label) => { const item = document.createElement('option'); item.value = value; item.textContent = label; return item; };
  const listed = AI_MODELS[provider] || [];
  pick.replaceChildren(...listed.map(([id, label]) => option(id, label)), option(OTHER_MODEL, 'Type a model ID'));
  const known = listed.some(([id]) => id === saved);
  pick.value = !saved ? listed[0][0] : known ? saved : OTHER_MODEL;
  $('aiModel').value = pick.value === OTHER_MODEL ? saved : pick.value;
  $('aiModelOther').hidden = pick.value !== OTHER_MODEL;
}
$('aiModelPick').addEventListener('change', () => {
  const other = $('aiModelPick').value === OTHER_MODEL;
  $('aiModel').value = other ? '' : $('aiModelPick').value;
  $('aiModelOther').hidden = !other;
  if (other) $('aiModel').focus();
});
function aiReady(provider) {
  const state = aiStatus && aiStatus[provider];
  if (state && state.builtin) return Boolean(state.ready);
  return Boolean(state && (state.key_saved || state.key_from_env) && state.model);
}
function renderAI() {
  const provider = aiChoice(), state = aiStatus && aiStatus[provider];
  $('aiSetup').hidden = provider === 'none' || !state || Boolean(state.builtin);
  $('aiBuiltin').hidden = provider !== 'builtin';
  $('aiBuiltin').textContent = aiReady('builtin') ? 'Ready. No key needed: uploads and Ask AI for this use Gemini through your EZ Jobs account.'
    : 'Sign in to use the built-in Gemini.';
  $('aiSummary').textContent = !AI_NAMES[provider] ? 'AI: off. Choose one in step 01 to use Ask AI for this.'
    : 'AI: ' + AI_NAMES[provider][0] + (aiReady(provider) ? '' : ' (finish setting it up in step 01)') + '.';
  if ($('aiSetup').hidden) return;
  const [name, variable] = AI_NAMES[provider];
  $('aiKey').value = '';
  $('aiKey').placeholder = state.key_saved ? 'Saved. Paste a new key to replace it.' : 'Paste your ' + name + ' API key';
  $('aiModel').value = state.model; $('aiModel').disabled = state.model_from_env;
  $('aiModel').placeholder = 'For example ' + AI_HELP[provider][1];
  renderModelPick(provider, state.model);
  if ($('aiModelPick')) $('aiModelPick').disabled = state.model_from_env;
  $('aiForget').hidden = !state.key_saved;
  $('aiStatus').textContent = state.key_from_env ? 'Using ' + variable + ' from the environment that started EZ Jobs.'
    : aiReady(provider) ? name + ' is ready. Uploads and Ask AI for this use it.'
    : 'Get a key at ' + AI_HELP[provider][0] + ', paste it here, pick a model, and click Save AI settings.';
}
async function loadAI() {
  try { aiStatus = await api('/api/ai'); } catch (error) { aiStatus = null; notice(error.message, true); }
  renderAI();
}
$('aiSave').addEventListener('click', async () => {
  const provider = aiChoice(), key = $('aiKey').value.trim(), model = $('aiModel').value.trim();
  $('aiSave').disabled = true;
  try {
    if (!model) throw new Error('Pick a model, or type a model ID from your provider account.');
    aiStatus = await api('/api/ai/' + provider, {method:'PUT', body:JSON.stringify(key ? {api_key:key, model} : {model})});
    renderAI(); notice('AI settings saved.');
  } catch (error) { notice(error.message, true); }
  finally { $('aiSave').disabled = false; }
});
$('aiForget').addEventListener('click', async () => {
  try { aiStatus = await api('/api/ai/' + aiChoice(), {method:'DELETE'}); renderAI(); notice('Saved API key removed.'); }
  catch (error) { notice(error.message, true); }
});

// Workday account settings show only for a Workday link. The password goes to Keychain and is never shown again.
let workdayStatus = null, workdayLoading = false;
function workdayLink() {
  try { return /(^|\.)(myworkdayjobs|myworkdaysite)\.com$/i.test(new URL($('jobUrl').value.trim()).hostname); } catch { return false; }
}
function renderWorkday() {
  const show = workdayLink();
  if (show && !workdayStatus) { loadWorkday(); return; }
  $('workdaySetup').hidden = !show;
  if (!show) return;
  const state = workdayStatus, on = state.enabled, editing = !$('workdayPasswordForm').hidden;
  $('workdayAccounts').checked = on;
  $('workdayActions').hidden = !on || state.password_from_env || editing;
  $('workdayPasswordForm').hidden = !on || !editing;
  $('workdaySetPassword').textContent = state.password_saved ? 'Change password' : 'Use my own password';
  $('workdayForget').hidden = !state.password_saved;
  $('workdayStatus').textContent = !on
    ? "Turn this on to have EZ Jobs click Apply, then sign in or create an account with your profile email. You still finish email verification and CAPTCHAs."
    : state.password_from_env ? 'New accounts use POCKET_AGENT_ACCOUNT_PASSWORD from the environment that started EZ Jobs.'
    : state.password_saved ? "Uses your profile email. New accounts get the password you saved in this computer's Keychain."
    : "Uses your profile email. Each new account gets its own generated password, saved in this computer's Keychain.";
}
async function loadWorkday() {
  if (workdayLoading) return;
  workdayLoading = true;
  try { workdayStatus = await api('/api/workday'); }
  catch (error) { notice(error.message, true); return; }
  finally { workdayLoading = false; }
  renderWorkday();
}
async function saveWorkday(body, message) {
  try { workdayStatus = await api('/api/workday', {method:'PUT', body:JSON.stringify(body)}); if (message) notice(message); return true; }
  catch (error) { notice(error.message, true); return false; }
  finally { renderWorkday(); }
}
function closeWorkdayPassword() { $('workdayPassword').value = ''; $('workdayPasswordForm').hidden = true; renderWorkday(); }
$('jobUrl').addEventListener('input', renderWorkday);
$('workdayAccounts').addEventListener('change', () => saveWorkday({accounts: $('workdayAccounts').checked}));
$('workdaySetPassword').addEventListener('click', () => { $('workdayPasswordForm').hidden = false; renderWorkday(); $('workdayPassword').focus(); });
$('workdayCancel').addEventListener('click', closeWorkdayPassword);
$('workdaySave').addEventListener('click', async () => {
  const password = $('workdayPassword').value;
  if (!password) { notice('Enter a password, or click Cancel.', true); return; }
  $('workdaySave').disabled = true;
  try { if (await saveWorkday({password}, "Workday password saved to this computer's Keychain.")) closeWorkdayPassword(); }
  finally { $('workdaySave').disabled = false; }
});
$('workdayForget').addEventListener('click', async () => {
  try { workdayStatus = await api('/api/workday/password', {method:'DELETE'}); notice('Saved Workday password removed. Each new account gets a generated password.'); }
  catch (error) { notice(error.message, true); }
  finally { renderWorkday(); }
});

async function restoreSession() {
  const {response, body} = await request('/api/session', {method:'POST'});
  token = response.ok && typeof body.access_token === 'string' ? body.access_token : '';
  if (token) {
    await finishSignIn({access_token: token});
    return;
  }
  // 401 means this computer is simply signed out. A 503, such as a missing Keychain,
  // is a setup problem and the server's message has to stay on screen.
  if (response.status !== 401) {
    const detail = typeof body.detail === 'string' && body.detail.trim()
      ? body.detail
      : 'EZ Jobs could not restore your session (' + response.status + ').';
    notice(detail, true);
  }
}
(window.location.pathname === '/auth/callback' ? completeGoogleSignIn() : restoreSession())
  .catch(error => notice(error.message, true));
