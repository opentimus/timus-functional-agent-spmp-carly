<!DOCTYPE html>
<!-- Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司) | SPDX-License-Identifier: Apache-2.0 -->
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
__STYLE_CSS__</style>
</head>
<body>
<div class="wrap">
  <header class="masthead">
    <div class="masthead-top">
      <div class="masthead-lead">
        <h1>Global Config</h1>
        <p class="sub">Single config entry: <code id="filePath">data/timus-team.yaml</code></p>
      </div>
      <div class="head-actions">
        <button type="button" class="primary" id="btnSave">Save config</button>
        <button type="button" class="primary hidden" id="btnInit">Initialize from remote</button>
      </div>
    </div>
    <nav class="tabs" id="tabs" role="tablist">
      <button type="button" class="tab active" data-tab="init" role="tab" aria-selected="true">Settings</button>
      __TAB_METADATA____TAB_DATABASE__
      <button type="button" class="tab" data-tab="members" role="tab" aria-selected="false">Members</button>
    </nav>
    <div class="banner hidden" id="readonlyBar">This page is a read-only preview; open it with <code>python3 -S runtime/open.py config</code> locally to save.</div>
  </header>

  <p id="message" class="message hidden" role="status"></p>

  <main class="panels">
    <section id="panel-init" class="panel">
      <div class="settings-group">
        <div class="group-head"><h2>Settings</h2><span class="hint">init section</span></div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="initLanguage">Language</label>
            <p>UI language for every skill page (interface text only, not business data); save and refresh to apply.</p>
          </div>
          <div class="setting-control">
            <select id="initLanguage">
              <option value="zh">Chinese</option>
              <option value="en">English</option>
            </select>
          </div>
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="initTheme">Theme</label>
            <p>UI theme for every skill page (light or dark); takes effect when opening a page after saving, and this page refreshes on save.</p>
          </div>
          <div class="setting-control">
            <select id="initTheme">
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </div>
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="initSyncEnabled">Remote sync</label>
            <p>Off keeps everything local. On pushes queued revisions to the remote gateway and pulls each page's tables when it opens; requires the base URL and token below.</p>
          </div>
          <div class="setting-control">
            <select id="initSyncEnabled">
              <option value="false">Off — local only</option>
              <option value="true">On — push to remote</option>
            </select>
          </div>
        </div>
        <div class="group-head"><h2>Remote connection</h2><span class="hint">skill-managed, stored locally</span></div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="remoteBase">Gateway base URL</label>
            <p>https origin without <code>/api</code>. Leave both fields empty for a purely local setup; remote sync only works once this is set.</p>
          </div>
          <div class="setting-control"><input id="remoteBase" type="url" autocomplete="off" placeholder="https://example.com"></div>
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="remoteToken">Access token</label>
            <p>Stored in <code>data/connection.json</code> with mode 600 and never written to the semantic pack or any page; blank keeps the current token.</p>
          </div>
          <div class="setting-control token-control">
            <input id="remoteToken" type="text" autocomplete="new-password" placeholder="leave blank to keep">
            <button type="button" class="token-eye off" id="btnTokenEye" aria-label="Show token" aria-pressed="false" title="Show token">
              <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M1.8 10S4.8 5 10 5s8.2 5 8.2 5-3 5-8.2 5S1.8 10 1.8 10Z"/><circle cx="10" cy="10" r="2.5"/></svg>
              <svg class="slash" viewBox="0 0 20 20" aria-hidden="true"><path class="slash-cut" d="M2.6 2.6l14.8 14.8"/><path d="M2.6 2.6l14.8 14.8"/></svg>
            </button>
          </div>
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="initLocalPrefix">Local ID prefix</label>
            <p>Number segment for locally generated IDs so remote sequences never collide; up to 8 characters.</p>
          </div>
          <div class="setting-control"><input id="initLocalPrefix" type="text" maxlength="8" autocomplete="off" placeholder="L-"></div>
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="initItemId">Billing item ID</label>
            <p>Default billing item ID for new projects and pricing; also used on customer cards and the project page.</p>
          </div>
          <div class="setting-control"><input id="initItemId" type="text" autocomplete="off" placeholder="TJF-400"></div>
        </div>
        <div class="setting-row">
          <div class="setting-copy">
            <label for="initItemName">Billing item name</label>
            <p>Display name for the default billing item.</p>
          </div>
          <div class="setting-control"><input id="initItemName" type="text" autocomplete="off" placeholder="Product development - development service"></div>
        </div>
      </div>


    </section>

    __PANEL_METADATA____PANEL_DATABASE__

    <section id="panel-members" class="panel hidden">
      <div class="settings-group members-group">
        <div class="member-table-wrap">
          <table class="member-table">
            <thead>
              <tr><th class="col-name">Member name</th><th>User open_id</th><th class="col-act"></th></tr>
            </thead>
            <tbody id="memberRows"></tbody>
          </table>
        </div>
      </div>
    </section>
  </main>
</div>

<div id="memberPop" class="member-pop hidden" role="dialog" aria-label="Add member">
  <form id="memberForm">
    <label for="memberName">Member name</label>
    <input id="memberName" type="text" placeholder="Member name" autocomplete="off">
    <label for="memberId">open_id</label>
    <input id="memberId" type="text" placeholder="ou_xxxxxxxx" autocomplete="off" spellcheck="false">
    <p id="memberErr" class="member-err" role="alert"></p>
    <div class="member-pop-foot">
      <button type="button" id="memberCancel">Cancel</button>
      <button type="submit" class="primary" id="memberSubmit">Save</button>
    </div>
  </form>
</div>
<div id="initPop" class="init-pop hidden" role="dialog" aria-modal="true" aria-labelledby="initTitle">
  <div class="init-card">
    <h2 id="initTitle">Initialize local database</h2>
    <p class="init-lead">Deletes every local business row and reloads the current data from the remote. Metadata, table definitions and settings stay; the remote itself is not modified.</p>
    <ul class="init-counts">
      <li><span>Local rows to delete</span><b id="initRows">—</b></li>
      <li><span>Unpushed changes to drop</span><b id="initPending">—</b></li>
      <li><span>Tables to reload</span><b id="initTables">—</b></li>
    </ul>
    <p id="initWarn" class="init-warn"></p>
    <p id="initErr" class="member-err" role="alert"></p>
    <div class="member-pop-foot">
      <button type="button" id="initCancel">Cancel</button>
      <button type="button" class="danger" id="initConfirm">Delete and reload</button>
    </div>
  </div>
</div>
<div id="toast" class="toast"></div>
<!-- directory-local -->
<script>
__APP_JS__</script>
</body>
</html>
