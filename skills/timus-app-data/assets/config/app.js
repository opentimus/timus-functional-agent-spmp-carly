// Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
// SPDX-License-Identifier: Apache-2.0
const DATA = __DATA_JSON__;
const LOCAL = typeof window !== "undefined" && window.__TIMUS_LOCAL__ === true;
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const LANGS = ["en"];
const LANG_LABELS = {en:"English", ja:"Japanese", ko:"Korean"};
const LANG_HEADERS = {en:"EN", ja:"JA", ko:"KO"};
//__PANEL_SCRIPT__
function zhOf(app, key){
  /* Faithful to metadata original: fields keep S. prefix, table names unchanged */
  return String(((app || {}).sources || {})[key] || "");
}
const langHead = () => (String(window.__LANG__ || "zh") === "en" ? LANG_HEADERS : LANG_LABELS);
const FORM_KEY = "表单";
const LANGS_ALLOWED = ["zh", "en"];
const LANG_LABELS_UI = {zh: "Chinese", en: "English"};
const THEMES_ALLOWED = ["light", "dark"];
const THEME_LABELS_UI = {light: "Light", dark: "Dark"};
const SOURCES_ALLOWED = ["timus-runtime", "sqlite"];

let STATE = {
  config: JSON.parse(JSON.stringify(DATA.config || {})),
  version: DATA.version || "",
  file: DATA.file || "skills/timus-app-data/references/timus-team.yaml",
  remote: Object.assign({}, DATA.remote || {})
};
let activeTab = "init";
let metadataSubtab = "schema";
let relationFocus = "";
let relationShowAll = false;
let DB = {loaded:false, loading:false, loadingRows:false, info:null, table:"", page:1, pageSize:50, query:"", data:null, error:""};
let selectedApp = "";
let selectedTable = "";
let tableQuery = "";
let dirty = false;
let saving = false;
let syncing = false;
let initializing = false;
let toastTimer = 0;
let armedConfirm = "";
let armedTimer = 0;

function blankApp(){
  return {team_code:"", tables:{}, table_ids:{}, field_types:{}, i18n:{}, options:{}, option_i18n:{}, roles:{}, members:{}, relations:{}, formulas:{}};
}
function clampInt(value, fallback, low, high){
  const parsed = parseInt(String(value == null ? "" : value), 10);
  return isNaN(parsed) ? fallback : Math.min(high, Math.max(low, parsed));
}
function normalizeConfig(){
  const cfg = STATE.config = STATE.config || {};
  const meta = cfg.metadata = cfg.metadata || {};
  /* chatbot no longer exposed on page; keep original value (default OTER) so metadata stays complete when packaging */
  meta.chatbot = String(meta.chatbot || "OTER");
  /* connector not exposed on page; keep original value (default timus-runtime) */
  meta.connector = String(meta.connector || "timus-runtime");
  meta.apps = meta.apps && typeof meta.apps === "object" ? meta.apps : {};
  if(!Object.keys(meta.apps).length) meta.apps["03.SPMP.TIMUS"] = blankApp();
  for(const [name, app] of Object.entries(meta.apps)){
    if(!app || typeof app !== "object") meta.apps[name] = blankApp();
    const item = meta.apps[name];
    item.team_code = String(item.team_code || "");
    item.tables = item.tables && typeof item.tables === "object" && !Array.isArray(item.tables) ? item.tables : {};
    for(const [table, fields] of Object.entries(item.tables)){
      item.tables[table] = Array.isArray(fields) ? fields.map(String) : [String(fields)];
    }
    for(const section of ["table_ids","field_types","i18n","roles","members","option_i18n","relations","formulas"]){
      item[section] = item[section] && typeof item[section] === "object" && !Array.isArray(item[section]) ? item[section] : {};
    }
    const nextI18n = {};
    for(const [table, fields] of Object.entries(item.i18n)){
      if(!fields || typeof fields !== "object" || Array.isArray(fields)) continue;
      const fieldMap = {};
      for(const [field, langs] of Object.entries(fields)){
        if(!langs || typeof langs !== "object" || Array.isArray(langs)) continue;
        const names = {};
        for(const lang of LANGS) if(langs[lang] != null) names[lang] = String(langs[lang]);
        if(Object.keys(names).length) fieldMap[field] = names;
      }
      if(Object.keys(fieldMap).length) nextI18n[table] = fieldMap;
    }
    item.i18n = nextI18n;
    const nextOptionI18n = {};
    for(const [key, options] of Object.entries(item.option_i18n)){
      if(!options || typeof options !== "object" || Array.isArray(options)) continue;
      const optionMap = {};
      for(const [option, langs] of Object.entries(options)){
        if(!langs || typeof langs !== "object" || Array.isArray(langs)) continue;
        const names = {};
        for(const lang of LANGS) if(langs[lang] != null) names[lang] = String(langs[lang]);
        if(Object.keys(names).length) optionMap[option] = names;
      }
      if(Object.keys(optionMap).length) nextOptionI18n[key] = optionMap;
    }
    item.option_i18n = nextOptionI18n;
    item.options = item.options && typeof item.options === "object" && !Array.isArray(item.options) ? item.options : {};
    for(const [key, values] of Object.entries(item.options)){
      item.options[key] = Array.isArray(values) ? values.map(String) : (values ? [String(values)] : []);
    }
  }
  const init = cfg.init = cfg.init && typeof cfg.init === "object" ? cfg.init : {};
  init.language = LANGS_ALLOWED.includes(String(init.language || "").toLowerCase()) ? String(init.language).toLowerCase() : "zh";
  init.theme = THEMES_ALLOWED.includes(String(init.theme || "").toLowerCase()) ? String(init.theme).toLowerCase() : "dark";
  const legacySource = String(init.data_source || "").toLowerCase();
  const rawSync = init.sync && typeof init.sync === "object" ? init.sync : {};
  init.sync = {
    enabled: /^(true|1|yes|on)$/i.test(String(rawSync.enabled != null ? rawSync.enabled : legacySource === "timus-runtime")) ? "true" : "false",
    pull_interval: String(clampInt(rawSync.pull_interval, 30, 5, 3600)),
    batch: String(clampInt(rawSync.batch, 50, 1, 200)),
    local_prefix: String(rawSync.local_prefix || "L-").slice(0, 8) || "L-",
    conflict: ["field-lww", "remote-wins"].includes(String(rawSync.conflict || "")) ? String(rawSync.conflict) : "field-lww"
  };
  delete init.data_source;
  const billing = init.billing_item = init.billing_item && typeof init.billing_item === "object" ? init.billing_item : {};
  billing.id = String(billing.id || "");
  billing.name = String(billing.name || "");
}
function currentApp(){
  const apps = STATE.config.metadata.apps;
  if(!selectedApp || !apps[selectedApp]) selectedApp = Object.keys(apps)[0] || "";
  return apps[selectedApp] || blankApp();
}
function currentTable(){
  const app = currentApp();
  const names = Object.keys(app.tables);
  if(!selectedTable || !names.includes(selectedTable)) selectedTable = names[0] || "";
  return selectedTable;
}
function markDirty(){
  if(!LOCAL) return;
  dirty = true;
}
function markClean(){
  dirty = false;
}
function showMessage(text, bad){
  const el = $("message");
  if(!el) return;
  if(!text){ el.textContent = ""; el.className = "message hidden"; return; }
  el.textContent = text;
  el.className = "message " + (bad ? "bad" : "ok");
}
/* window.confirm is unavailable in the embedded browser, so ask on the button itself. */
function confirmInPage(key, text){
  if(armedConfirm === key){
    armedConfirm = "";
    clearTimeout(armedTimer);
    renderHeader();
    return true;
  }
  armedConfirm = key;
  showMessage(text);
  renderHeader();
  clearTimeout(armedTimer);
  armedTimer = setTimeout(function(){
    armedConfirm = "";
    renderHeader();
    showMessage("");
  }, 8000);
  return false;
}
function toast(msg, bad){
  const el = $("toast");
  if(!el) return;
  el.textContent = msg;
  el.className = "show" + (bad ? " bad" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = ""; }, 2800);
}
async function api(url, options, timeoutMs){
  const opts = Object.assign({cache:"no-store"}, options || {});
  const limit = Number(timeoutMs) > 0 ? Number(timeoutMs) : 15000;
  let timer = 0, controller = null;
  if(typeof AbortController === "function"){
    controller = new AbortController();
    opts.signal = controller.signal;
  }
  let res;
  try{
    const request = fetch(url, opts);
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => {
        if(controller) controller.abort();
        const late = new Error("Request timed out. The local page service may have restarted; reload or reopen the page with python3 -S runtime/open.py config.");
        late.status = 0;
        reject(late);
      }, limit);
    });
    res = await Promise.race([request, timeout]);
  }catch(err){
    const offline = new Error(err && err.status === 0 && /Request timed out/.test(err.message || "")
      ? err.message
      : "The local page service has stopped. Re-run python3 -S runtime/open.py to reopen the page.");
    offline.status = 0;
    throw offline;
  }finally{
    clearTimeout(timer);
  }
  let data = {};
  try{ data = await res.json(); }catch(err){}
  if(!res.ok){
    const error = new Error(data.errorMessage || ("Request failed (" + res.status + ")"));
    error.status = res.status;
    throw error;
  }
  return data;
}
function recoverExpiredSession(err){
  if(!err || err.status !== 404) return false;
  showMessage("This page session has expired; reloading the current configuration page.", true);
  toast("Page session expired — reloading", true);
  setTimeout(() => { window.location.replace("/go?route=config"); }, 600);
  return true;
}
function hasCap(name){
  return (STATE.capabilities || ["settings", "members"]).includes(name);
}
function togglePanel(id, on){
  const el = $(id);
  if(el) el.classList.toggle("hidden", !on);
}
function setTab(tab){
  activeTab = tab;
  document.querySelectorAll(".tab").forEach(btn => {
    const on = btn.dataset.tab === tab;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-selected", on ? "true" : "false");
  });
  togglePanel("panel-init", tab === "init");
  togglePanel("panel-metadata", tab === "metadata");
  togglePanel("panel-database", tab === "database");
  togglePanel("panel-members", tab === "members");
  if(hasCap("metadata")) showMetadataSubtab();
  closeMemberPop();
  if(tokenVisible) hideToken();
  renderHeader();
  if(tab === "database" && hasCap("database")) loadDatabase();
}
function applyReadonly(){
  if(LOCAL) return;
  document.querySelectorAll("#panel-init input, #panel-init select, #panel-init button, #panel-metadata .subtab, #panel-metadata input, #panel-metadata select, #panel-metadata button:not(.table-item):not(.subtab), #panel-database input, #panel-database select, #panel-database button, #panel-members button").forEach(el => {
    if(el.classList && el.classList.contains("subtab")) return;
    el.disabled = true;
  });
}
function renderHeader(){
  const path = $("filePath");
  if(path) path.textContent = STATE.file || "skills/timus-app-data/references/timus-team.yaml";
  const metadata = activeTab === "metadata";
  const relations = metadata && metadataSubtab === "relations";
  const busy = saving || syncing;
  const btn = $("btnSave");
  btn.disabled = !LOCAL || busy || activeTab === "database";
  btn.classList.toggle("hidden", activeTab === "database");
  btn.textContent = relations
    ? (saving ? "Saving…" : "Save config")
    : metadata
      ? (syncing ? "Syncing…" : (armedConfirm === "sync" ? "Click again to confirm" : "Sync metadata"))
      : activeTab === "members"
        ? "Add member"
        : (saving ? "Saving…" : "Save config");
  $("readonlyBar").classList.toggle("hidden", LOCAL);
  if(typeof renderDbToolbar === "function") renderDbToolbar();
}
function renderInit(){
  const billing = STATE.config.init.billing_item;
  if($("initLanguage")) $("initLanguage").value = STATE.config.init.language;
  if($("initTheme")) $("initTheme").value = STATE.config.init.theme;
  const sync = STATE.config.init.sync || {};
  if($("initSyncEnabled")) $("initSyncEnabled").value = sync.enabled === "true" ? "true" : "false";
  if($("initLocalPrefix")) $("initLocalPrefix").value = sync.local_prefix || "L-";
  $("initItemId").value = billing.id;
  $("initItemName").value = billing.name;
}
let tokenMask = "", tokenFull = "", tokenVisible = false;
function paintTokenEye(){
  const eye = $("btnTokenEye");
  if(!eye) return;
  eye.classList.toggle("off", !tokenVisible);
  eye.setAttribute("aria-pressed", tokenVisible ? "true" : "false");
  const label = tokenVisible ? "Hide token" : "Show token";
  eye.setAttribute("aria-label", label);
  eye.title = label;
}
function hideToken(){
  const input = $("remoteToken");
  tokenVisible = false;
  if(input) input.value = tokenMask;
  paintTokenEye();
}
async function showToken(){
  const input = $("remoteToken");
  if(!input) return;
  try{
    if(!tokenFull){
      const out = await api("./config/remote/token", {cache:"no-store"});
      tokenFull = String((out || {}).token || "");
    }
    if(!tokenFull) return;
    input.value = tokenFull;
    tokenVisible = true;
    paintTokenEye();
    input.focus();
    input.select();
  }catch(err){
    showMessage((err && err.message) || "Failed to read the saved token", true);
  }
}
function bindTokenField(){
  const eye = $("btnTokenEye"), input = $("remoteToken");
  if(!eye || !input) return;
  hideToken();
  /* Keep focus in the field while clicking the eye, otherwise the blur handler re-masks first. */
  eye.addEventListener("mousedown", e => e.preventDefault());
  eye.addEventListener("click", () => { if(tokenVisible) hideToken(); else showToken(); });
  input.addEventListener("focus", () => { if(tokenMask && input.value === tokenMask) input.select(); });
  input.addEventListener("keydown", e => { if(e.key === "Escape"){ hideToken(); input.blur(); } });
  input.addEventListener("blur", () => {
    if(!input.value.trim() || (tokenFull && input.value === tokenFull)) hideToken();
  });
}
function renderRemote(){
  const info = STATE.remote || {};
  if($("remoteBase")) $("remoteBase").value = info.base_url || "";
  const tokenInput = $("remoteToken");
  if(tokenInput){
    tokenMask = info.token || "";
    tokenFull = "";
    tokenInput.placeholder = tokenMask ? "leave blank to keep" : "paste the access token";
    hideToken();
  }
}
/* Connection lives in data/connection.json, so the header save button writes it together with the config */
function remoteChanged(){
  const base = String(($("remoteBase") || {}).value || "").trim();
  const typed = String(($("remoteToken") || {}).value || "").trim();
  const untouched = typed === "" || typed === tokenMask || (!!tokenFull && typed === tokenFull);
  return base !== String((STATE.remote || {}).base_url || "") || !untouched;
}
async function saveRemote(){
  const base = String(($("remoteBase") || {}).value || "").trim();
  const typed = String(($("remoteToken") || {}).value || "").trim();
  /* The field shows either the mask or the revealed token; neither may be written back as a new token */
  const token = (typed === tokenMask || (!!tokenFull && typed === tokenFull)) ? "" : typed;
  if(!base) throw new Error("请填写域名，例如 https://example.com");
  const data = await api("./config/remote", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({base_url: base, token: token})
  });
  STATE.remote = data.remote || data;
  renderRemote();
}
function renderAll(){
  normalizeConfig();
  currentApp();
  currentTable();
  renderHeader();
  renderInit();
  renderRemote();
  renderMembers();
  if(hasCap("metadata")){
    renderTableList();
    renderTableDetail();
    renderRelations();
  }
  setTab(activeTab);
}
function openInitPop(){
  if(!LOCAL || initializing) return;
  const info = DB.info || {};
  const tables = info.tables || [];
  $("initRows").textContent = Number(info.total || 0).toLocaleString();
  $("initPending").textContent = Number(info.pending || 0).toLocaleString();
  $("initTables").textContent = String(tables.length || 0);
  const pending = Number(info.pending || 0);
  $("initWarn").textContent = pending
    ? pending + (pending === 1 ? " change has" : " changes have") + " not been pushed yet and will be dropped."
    : "";
  $("initErr").textContent = "";
  $("initConfirm").disabled = false;
  $("initPop").classList.remove("hidden");
  $("initCancel").focus();
}
function closeInitPop(){
  $("initPop").classList.add("hidden");
  $("initErr").textContent = "";
}
async function runInitialize(){
  if(!LOCAL || initializing) return;
  initializing = true;
  $("initConfirm").disabled = true;
  $("initErr").textContent = "";
  if(typeof renderDbToolbar === "function") renderDbToolbar();
  showMessage("Deleting local rows and reloading from the remote…");
  try{
    const out = await api("./config/init", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({version: STATE.version})
    }, 300000);
    const before = (out && out.before) || {};
    const after = (out && out.after) || {};
    closeInitPop();
    DB.loaded = false;
    DB.data = null;
    if(typeof loadDatabase === "function") await loadDatabase();
    const text = "Local database re-initialized: removed " + Number(before.total || 0).toLocaleString()
      + " rows, reloaded " + Number(after.total || 0).toLocaleString()
      + " rows from the remote across " + (((out || {}).summary || {}).tables || 0) + " tables"
      + ((out || {}).backup ? " — backup: " + out.backup : "");
    showMessage(text);
    toast("Re-initialized");
  }catch(err){
    const text = err && err.message ? err.message : "Initialization failed";
    $("initErr").textContent = text;
    showMessage(text, true);
    if(!recoverExpiredSession(err)) toast(text, true);
  }finally{
    initializing = false;
    $("initConfirm").disabled = false;
    if(typeof renderDbToolbar === "function") renderDbToolbar();
  }
}
function validateLocal(){
  const cfg = STATE.config;
  const meta = cfg.metadata || {};
  const apps = meta.apps || {};
  const appNames = Object.keys(apps);
  if(!appNames.length) throw new Error("At least one app is required");
  for(const appName of appNames){
    const app = apps[appName];
    if(!String(app.team_code || "").trim()) throw new Error("App " + appName + " is missing team_code");
    const tables = app.tables || {};
    const tableNames = Object.keys(tables);
    if(!tableNames.length) throw new Error("App " + appName + " needs at least one table");
    const ids = Object.values(app.table_ids || {});
    if(new Set(ids).size !== ids.length) throw new Error("Table IDs must be unique");
    for(const table of tableNames){
      const fields = tables[table] || [];
      if(!fields.length) throw new Error("Table " + table + " needs at least one field");
      const seen = new Set();
      for(const field of fields){
        if(!String(field).trim()) throw new Error("Table " + table + " has an empty field name");
        if(field === FORM_KEY) throw new Error("Table " + table + " cannot use this field name: " + FORM_KEY);
        if(seen.has(field)) throw new Error("Table " + table + " has a duplicate field: " + field);
        seen.add(field);
      }
      if(!String((app.table_ids || {})[table] || "").trim()) throw new Error("Table " + table + " is missing a table ID");
      const types = (app.field_types || {})[table] || {};
      for(const field of fields){
        if(!String(types[field] || "").trim()) throw new Error("Table " + table + " field " + field + " is missing a field type");
      }
    }
    for(const [table, fields] of Object.entries(app.field_types || {})){
      if(!tables[table]){
        if(fields && Object.keys(fields).length) throw new Error("field_types contains an unregistered table: " + table);
        continue;
      }
      for(const field of Object.keys(fields || {})){
        if(!tables[table].includes(field)) throw new Error("Table " + table + " field types contain an unregistered field: " + field);
      }
    }
    for(const [table, langFields] of Object.entries(app.i18n || {})){
      if(!tables[table] && langFields && Object.keys(langFields).length) throw new Error("i18n contains an unregistered table: " + table);
      for(const [field, langs] of Object.entries(langFields || {})){
        if(field !== FORM_KEY && (!tables[table] || !tables[table].includes(field))) throw new Error("Table " + table + " languages contain an unregistered field: " + field);
        for(const [lang, text] of Object.entries(langs || {})){
          if(!LANGS.includes(lang)) throw new Error("Language code not supported for languages: " + lang);
          if(typeof text !== "string") throw new Error("Language name must be a string");
        }
      }
    }
    for(const [key, values] of Object.entries(app.options || {})){
      if(!Array.isArray(values) || !values.length) throw new Error("Option list " + key + " cannot be empty");
    }
    for(const [key, options] of Object.entries(app.option_i18n || {})){
      if(!Object.prototype.hasOwnProperty.call(app.options || {}, key)) throw new Error("Option languages contain an unregistered option list: " + key);
      for(const [option, langs] of Object.entries(options || {})){
        if(!(app.options[key] || []).includes(option)) throw new Error("Option languages contain an unregistered option: " + key + " / " + option);
        for(const [lang, text] of Object.entries(langs || {})){
          if(!LANGS.includes(lang)) throw new Error("Language code not supported for option languages: " + lang);
          if(typeof text !== "string") throw new Error("Option language name must be a string");
        }
      }
    }
    for(const [table, roleMap] of Object.entries(app.roles || {})){
      if(!tables[table] && roleMap && Object.keys(roleMap).length) throw new Error("roles contains an unregistered table: " + table);
      for(const [role, field] of Object.entries(roleMap || {})){
        if(!String(role).trim()) throw new Error("Role name cannot be empty");
        if(!String(field || "").trim()) throw new Error("Role " + role + " is missing a field mapping");
      }
    }
    for(const [name, id] of Object.entries(app.members || {})){
      if(!String(name).trim() || !String(id).trim()) throw new Error("Member name and ID cannot be empty");
    }
    const allFields = new Set();
    for(const table of tableNames) for(const field of (tables[table] || [])) allFields.add(field);
    for(const [field, rel] of Object.entries(app.relations || {})){
      if(!allFields.has(field)) throw new Error("Field relations contain an unregistered field: " + field);
      if(!rel || typeof rel !== "object") throw new Error("Field relation " + field + " is invalid");
      if(!rel.table || !tables[rel.table]) throw new Error("Field relation " + field + " target table is not registered");
      if(!tables[rel.table].includes(rel.field)) throw new Error("Field relation " + field + " target field is not registered");
      const owner = field.split(".").slice(0, 2).join(".");
      if(rel.local && !(tables[owner] || []).includes(rel.local)) throw new Error("Field relation " + field + " local key is not registered");
      if(rel.key && !tables[rel.table].includes(rel.key)) throw new Error("Field relation " + field + " target key is not registered");
    }
    for(const [field, expression] of Object.entries(app.formulas || {})){
      if(!allFields.has(field)) throw new Error("Formulas contain an unregistered field: " + field);
      if(typeof expression !== "string" || !expression.trim()) throw new Error("Formula " + field + " cannot be empty");
    }
  }
  const language = String((cfg.init || {}).language || "").toLowerCase();
  if(!LANGS_ALLOWED.includes(language)) throw new Error("Language must be Chinese or English");
  const theme = String((cfg.init || {}).theme || "").toLowerCase();
  if(!THEMES_ALLOWED.includes(theme)) throw new Error("Theme must be light or dark");
  const sync = (cfg.init || {}).sync || {};
  if(!["true", "false"].includes(String(sync.enabled))) throw new Error("Remote sync must be on or off");
  const interval = Number(sync.pull_interval);
  if(!Number.isInteger(interval) || interval < 5 || interval > 3600) throw new Error("Pull interval must be 5-3600 seconds");
  const batch = Number(sync.batch);
  if(!Number.isInteger(batch) || batch < 1 || batch > 200) throw new Error("Push batch must be 1-200 records");
  if(!String(sync.local_prefix || "").trim()) throw new Error("Local ID prefix cannot be empty");
  const billing = (cfg.init || {}).billing_item || {};
  if(!String(billing.id || "").trim() || !String(billing.name || "").trim()) throw new Error("Billing item ID and name are required");
}
async function save(){
  if(!LOCAL || saving || syncing) return;
  try{
    validateLocal();
  }catch(err){
    showMessage(err.message, true);
    toast(err.message, true);
    return;
  }
  saving = true;
  renderHeader();
  showMessage("");
  try{
    if(remoteChanged()) await saveRemote();
    const out = await api("./config/save", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({config: STATE.config, version: STATE.version})
    }, 20000);
    STATE.version = out.version;
    saving = false;
    markClean();
    renderHeader();
    showMessage("Config saved; other pages apply it next time they open");
    toast("Saved");
    const rendered = String(window.__LANG__ || "zh").toLowerCase();
    const renderedTheme = String(window.__THEME__ || "dark").toLowerCase();
    if(STATE.config.init.language !== rendered || STATE.config.init.theme !== renderedTheme){
      window.location.reload();
      return;
    }
  }catch(err){
    saving = false;
    renderHeader();
    const text = err.status === 409 ? (err.message || "Config was changed elsewhere — refresh before saving") : (err.message || "Save failed");
    showMessage(text, true);
    toast(text, true);
    if(!dirty) recoverExpiredSession(err);
  }
}
async function syncRemote(){
  if(!LOCAL || saving || syncing) return;
  if(dirty && !confirmInPage("sync", "Syncing remote will reload the config and discard unsaved changes. Continue?")) return;
  syncing = true;
  renderHeader();
  showMessage("Syncing remote metadata, please wait…");
  try{
    const out = await api("./config/sync", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({app: selectedApp, version: STATE.version})
    }, 120000);
    STATE.config = out.config;
    STATE.version = out.version;
    syncing = false;
    markClean();
    renderAll();
    const summary = out.summary || {};
    const text = "Remote metadata synced" + (summary.tables != null
      ? ": " + summary.tables + " tables / " + (summary.fields || 0) + " fields"
      : "");
    showMessage(text);
    toast("Sync complete");
  }catch(err){
    syncing = false;
    renderHeader();
    const text = err.status === 409
      ? (err.message || "Config was changed elsewhere — refresh before syncing")
      : (err.message || "Sync failed");
    showMessage(text, true);
    toast(text, true);
    if(!dirty) recoverExpiredSession(err);
  }
}
function renderMembers(){
  const app = currentApp();
  const members = app.members || {};
  const names = Object.keys(members);
  $("memberRows").innerHTML = names.length ? names.map(name =>
    '<tr>' +
      '<td translate="no">' + esc(name) + '</td>' +
      '<td class="member-id" translate="no">' + esc(members[name]) + '</td>' +
      '<td class="member-act"><button type="button" class="link-btn danger" data-remove-member="' + esc(name) + '" aria-label="Remove ' + esc(name) + '">Remove</button></td>' +
    '</tr>'
  ).join("") : '<tr class="empty-row"><td colspan="3">No members yet; click "Add member" at top right</td></tr>';
  applyReadonly();
}

/* Add member popover: opens below top-right button; save writes and commits config */
function positionMemberPop(){
  const pop = $("memberPop");
  if(!pop || pop.classList.contains("hidden")) return;
  const btn = $("btnSave");
  const vw = window.innerWidth || 1024, vh = window.innerHeight || 768;
  const w = Math.min(320, Math.max(240, vw - 24));
  pop.style.width = w + "px";
  const r = btn && btn.getBoundingClientRect ? btn.getBoundingClientRect() : {left: vw - 200, right: vw - 24, bottom: 80};
  const h = pop.offsetHeight || 200;
  const left = Math.max(12, Math.min(vw - w - 12, r.right - w));
  let top = r.bottom + 8;
  if(top + h > vh - 12) top = Math.max(12, r.top - h - 8);
  pop.style.left = Math.round(left) + "px";
  pop.style.top = Math.round(top) + "px";
}
function openMemberPop(){
  if(!LOCAL) return;
  const pop = $("memberPop");
  if(!pop) return;
  $("memberName").value = "";
  $("memberId").value = "";
  $("memberErr").textContent = "";
  pop.classList.remove("hidden");
  positionMemberPop();
  $("memberName").focus();
}
function closeMemberPop(){
  const pop = $("memberPop");
  if(pop) pop.classList.add("hidden");
}
function submitMember(event){
  if(event) event.preventDefault();
  const app = currentApp();
  const name = $("memberName").value.trim();
  const id = $("memberId").value.trim();
  const err = $("memberErr");
  if(!name){ err.textContent = "Name cannot be empty"; $("memberName").focus(); return; }
  if(!/^ou_[A-Za-z0-9_-]{6,}$/.test(id)){
    err.textContent = id ? "open_id must start with ou_" : "Please enter open_id";
    $("memberId").focus();
    return;
  }
  if(Object.prototype.hasOwnProperty.call(app.members, name)){ err.textContent = "That name already exists"; $("memberName").focus(); return; }
  if(Object.values(app.members).includes(id)){ err.textContent = "That open_id already exists"; $("memberId").focus(); return; }
  app.members[name] = id;
  markDirty();
  closeMemberPop();
  renderMembers();
  toast("Member added: " + name);
  save();
}
function removeMember(name){
  const app = currentApp();
  if(!Object.prototype.hasOwnProperty.call(app.members, name)) return;
  delete app.members[name];
  markDirty();
  renderMembers();
  toast("Member removed: " + name);
  save();
}

function bindEvents(){
  bindTokenField();
  document.querySelectorAll(".tab").forEach(btn => btn.addEventListener("click", () => setTab(btn.dataset.tab)));
  document.querySelectorAll(".subtab").forEach(btn => btn.addEventListener("click", () => setMetadataSubtab(btn.dataset.subtab)));
  if($("initSyncEnabled")) $("initSyncEnabled").addEventListener("change", e => {
    const before = STATE.config.init.sync.enabled;
    STATE.config.init.sync.enabled = e.target.value === "true" ? "true" : "false";
    if(STATE.config.init.sync.enabled === before) return;
    markDirty();
    showMessage(STATE.config.init.sync.enabled === "true"
      ? "Remote sync switched on; save the config to apply"
      : "Remote sync switched off; save the config to apply");
  });
  if($("initLocalPrefix")) $("initLocalPrefix").addEventListener("input", e => {
    STATE.config.init.sync.local_prefix = String(e.target.value || "").slice(0, 8);
    markDirty();
  });
  if($("initLanguage")) $("initLanguage").addEventListener("change", e => {
    const before = STATE.config.init.language;
    STATE.config.init.language = LANGS_ALLOWED.includes(e.target.value) ? e.target.value : "zh";
    if(STATE.config.init.language === before) return;
    markDirty();
    showMessage("Language switched to " + LANG_LABELS_UI[STATE.config.init.language] + "; save and refresh to apply");
  });
  if($("initTheme")) $("initTheme").addEventListener("change", e => {
    const before = STATE.config.init.theme;
    STATE.config.init.theme = THEMES_ALLOWED.includes(e.target.value) ? e.target.value : "dark";
    if(STATE.config.init.theme === before) return;
    markDirty();
    showMessage("Theme switched to " + THEME_LABELS_UI[STATE.config.init.theme] + "; save to apply");
  });
  $("initItemId").addEventListener("input", e => { STATE.config.init.billing_item.id = e.target.value; markDirty(); });
  $("initItemName").addEventListener("input", e => { STATE.config.init.billing_item.name = e.target.value; markDirty(); });
  if($("tableSearch")) $("tableSearch").addEventListener("input", e => { tableQuery = e.target.value; renderTableList(); });
  if($("tableList")) $("tableList").addEventListener("click", e => {
    const btn = e.target.closest("[data-table]");
    if(!btn) return;
    selectedTable = btn.dataset.table;
    renderTableList();
    renderTableDetail();
  });
  $("btnSave").addEventListener("click", () => {
    if(activeTab === "metadata" && metadataSubtab === "schema") syncRemote();
    else if(activeTab === "members") openMemberPop();
    else save();
  });
  if($("toggleRelationForm")) $("toggleRelationForm").addEventListener("click", () => {
    const form = $("relationForm");
    if(form.classList.contains("hidden")){
      fillRelationForm(currentApp());
      form.classList.remove("hidden");
      $("relField").focus();
    }else{
      form.classList.add("hidden");
    }
  });
  if($("relField")) $("relField").addEventListener("change", () => refreshRelationLocal(currentApp()));
  if($("relTable")) $("relTable").addEventListener("change", () => refreshRelationTarget(currentApp()));
  if($("relationForm")) $("relationForm").addEventListener("submit", submitRelation);
  if($("relCancel")) $("relCancel").addEventListener("click", () => $("relationForm").classList.add("hidden"));
  if($("relationCards")) $("relationCards").addEventListener("click", e => {
    if(!e.target.closest) return;
    const addBtn = e.target.closest("[data-add-for]");
    if(addBtn){
      const app = currentApp();
      const table = addBtn.dataset.addFor;
      const form = $("relationForm");
      fillRelationForm(app);
      form.classList.remove("hidden");
      const firstLookup = (app.tables[table] || []).find(field => (((app.field_types || {})[table] || {})[field] === "Lookup"));
      if(firstLookup){
        $("relField").value = firstLookup;
        refreshRelationLocal(app);
      }
      form.scrollIntoView({block:"nearest", behavior:"smooth"});
      $("relField").focus();
    }
  });
  if($("relFocus")) $("relFocus").addEventListener("change", e => {
    relationFocus = e.target.value;
    renderRelations();
  });
  if($("relShowAll")) $("relShowAll").addEventListener("change", e => {
    relationShowAll = !!e.target.checked;
    renderRelations();
  });
  if($("dbTableList")) $("dbTableList").addEventListener("click", e => {
    const btn = e.target.closest ? e.target.closest("[data-db-table]") : null;
    if(!btn || DB.table === btn.dataset.dbTable) return;
    DB.table = btn.dataset.dbTable;
    DB.page = 1;
    DB.data = null;
    renderDbTableList();
    renderDbDetailHead();
    loadDatabaseRows();
  });
  if($("btnInit")) $("btnInit").addEventListener("click", openInitPop);
  if($("initCancel")) $("initCancel").addEventListener("click", closeInitPop);
  if($("initConfirm")) $("initConfirm").addEventListener("click", runInitialize);
  if($("initPop")) $("initPop").addEventListener("click", e => {
    if(e.target === $("initPop")) closeInitPop();
  });
  if($("dbPager")){
    $("dbPager").addEventListener("click", e => {
      if(!e.target.closest) return;
      if(e.target.closest("#dbPrev")){
        if(DB.page > 1){ DB.page -= 1; loadDatabaseRows(); }
        return;
      }
      if(e.target.closest("#dbNext")){
        DB.page += 1;
        loadDatabaseRows();
      }
    });
    $("dbPager").addEventListener("change", e => {
      if(e.target && e.target.id === "dbPageSize"){
        DB.pageSize = Number(e.target.value) || 50;
        DB.page = 1;
        loadDatabaseRows();
      }
    });
  }
  $("memberRows").addEventListener("click", e => {
    const btn = e.target.closest ? e.target.closest("[data-remove-member]") : null;
    if(btn) removeMember(btn.dataset.removeMember);
  });
  $("memberForm").addEventListener("submit", submitMember);
  $("memberCancel").addEventListener("click", closeMemberPop);
  document.addEventListener("click", e => {
    const pop = $("memberPop");
    if(!pop || pop.classList.contains("hidden")) return;
    if(e.target.closest && (e.target.closest("#memberPop") || e.target.closest("#btnSave"))) return;
    closeMemberPop();
  });
  document.addEventListener("keydown", e => {
    if(e.key === "Escape"){ closeMemberPop(); closeInitPop(); }
  });
  window.addEventListener("resize", () => {
    positionMemberPop();
    if(activeTab === "metadata" && metadataSubtab === "relations" && typeof drawRelationLines === "function") drawRelationLines();
  });
  window.addEventListener("scroll", positionMemberPop, {passive:true});
}
function init(){
  normalizeConfig();
  renderAll();
  bindEvents();
  markClean();
}
init();
