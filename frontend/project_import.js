// Project creation/import: seven steps with rules and workspace resource review.
(() => {
  const dialog = document.createElement('dialog');
  dialog.id = 'dlg-project-import';
  dialog.setAttribute('aria-labelledby', 'import-title');
  dialog.innerHTML = `
    <header class="import-header">
<div class="import-title-row"><h3 id="import-title" data-i18n="imp_title">导入已有项目</h3><span id="import-step"></span></div>
<p class="profile-help" data-i18n="imp_intro">逐步配置团队，核对协作规则并确认文件变更。</p>
<ol class="import-steps" aria-label="导入步骤" data-i18n-aria-label="imp_steps_aria">
<li data-i18n="imp_step_info">项目信息</li><li data-i18n="imp_step_mode">协作方式</li><li data-i18n="imp_step_roles">角色设置</li><li data-i18n="imp_step_rules">协作规则</li><li data-i18n="imp_step_members">成员分配</li><li data-i18n="imp_step_resources">工作区资源</li><li data-i18n="imp_step_review">确认导入</li>
      </ol>
    </header>
    <div class="import-body">
    <div id="import-directory">
<h4 tabindex="-1" data-i18n="imp_where">项目放在哪里？</h4>
<p class="profile-help" data-i18n="imp_where_hint">选择已有目录，再为项目填写一个容易识别的名字。</p>
<label for="import-root" data-i18n="imp_existing_dir">已有项目目录</label>
      <div class="import-input-row">
        <input id="import-root" required placeholder="E:/Code/existing-project" style="flex:1;min-width:0;box-sizing:border-box;">
<button id="import-pick-root" class="directory-picker-button" type="button" title="打开文件夹选择器" data-i18n-title="imp_pick_dir_title" aria-label="选择已有项目目录" data-i18n-aria-label="imp_pick_dir">
      </div>
<p class="profile-help" data-i18n="imp_path_hint">使用本地盘普通绝对路径；目录联接、符号链接和 subst 按实际目标查重。UNC 与扩展前缀路径请改用本地盘路径。</p>
<label><span data-i18n="imp_display_name">项目显示名</span><input id="import-name" maxlength="200" autocomplete="off" placeholder="自动使用目录名称，可修改" data-i18n-placeholder="imp_name_placeholder"></label>
<label><span data-i18n="imp_description">项目简介</span><textarea id="import-description" placeholder="项目目标或用途（选填）" data-i18n-placeholder="imp_desc_placeholder"></textarea></label>
      <label><span data-i18n="imp_template">项目模板</span><select id="import-template"><option value="software" data-i18n="imp_tpl_software">软件研发</option><option value="research" data-i18n="imp_tpl_research">产品调研</option><option value="writing" data-i18n="imp_tpl_writing">内容写作</option><option value="product-prototype" data-i18n="imp_tpl_prototype">产品原型设计</option><option value="algorithm" data-i18n="imp_tpl_algorithm">算法研发</option><option value="testing" data-i18n="imp_tpl_testing">测试项目</option></select></label>
<p class="profile-help" data-i18n="imp_template_hint">模板提供角色、默认权限和基础文件，可在后续步骤调整。</p>
<p class="profile-help" data-i18n="imp_cleanup_hint">下一步会清理可确认的初始化残留；原有项目文件和手工修改保留。</p>
    </div>
    <div id="import-existing" hidden></div>
    <div id="import-config" hidden>
<h4 tabindex="-1" data-i18n="imp_collab">团队如何协作？</h4>
<p class="profile-help" data-i18n="imp_collab_hint">选择工作目录模式，现有协作约定继续保留。</p>
      <p id="import-canonical" style="overflow-wrap:anywhere;"></p>
      <div id="import-warnings" class="profile-help"></div>
<label><span data-i18n="imp_mode">工作目录模式</span><select id="import-mode"><option value="shared" data-i18n="imp_mode_shared">共用项目主目录</option><option value="worktree" data-i18n="imp_mode_worktree">独立 Git worktree</option></select></label>
<p id="import-mode-help" class="import-note" data-i18n="imp_mode_shared_hint">成员共用项目主目录，按约定串行修改，交接前核对并提交变更。</p>
      <div id="import-supplement-option" class="project-permission-options"><label><input id="import-supplement" type="checkbox" checked><span data-i18n="imp_supplement">补齐项目基础文件</span></label></div>
<p id="import-files-help" class="profile-help" data-i18n="imp_files_help">根据模板补齐说明及文档目录，已有文件保留。AGENTS.md 在第四步单独编辑确认。</p>
      <div id="import-git-settings" hidden>
        <p id="import-git-status" class="profile-help"></p>
<div id="import-git-option" class="project-permission-options"><label><input id="import-git-init" type="checkbox"><span data-i18n="imp_git_init">初始化本地 Git，并补充缺失的 .gitignore</span></label></div>
        <div id="import-baseline-settings" hidden>
<label id="import-baseline-choice"><span data-i18n="imp_baseline">工作区基线</span><select id="import-baseline"><option value="commit" data-i18n="imp_baseline_commit">提交选定文件后作为基线</option><option value="existing" data-i18n="imp_baseline_existing_opt">使用已有提交作为基线</option></select></label>
<p id="import-baseline-initial" class="import-note" data-i18n="imp_baseline_initial" hidden>当前仓库尚无提交。系统将按下面确认的文件范围创建首次提交，并将其作为工作区基线。</p>
<p class="profile-help" data-i18n="imp_git_files_hint">选定文件由 Project Setup 提交。未选中的本地改动保留在主目录；远程仓库可后续配置。</p>
<button id="import-git-check" type="button" data-i18n="imp_git_recheck">重新检查 Git 和提交范围</button>
          <div id="import-commit-files"></div>
        </div>
      </div>
<label id="import-worktree-label" hidden><span data-i18n="imp_worktree_root">worktree 根目录</span><input id="import-worktree" style="width:100%;box-sizing:border-box;"></label>
<details class="import-card"><summary data-i18n="imp_view_docs">查看现有规则与文档</summary><div id="import-documents"></div></details>
    </div>
    <div id="import-role-step" hidden>
<h4 tabindex="-1" data-i18n="imp_roles_title">设置团队角色</h4>
<p class="profile-help" data-i18n="imp_roles_hint">按项目协作约定添加角色，展开卡片调整默认权限。同角色成员共享这些权限。</p>
      <details id="import-soul" class="import-card">
<summary data-i18n="imp_soul_ref">SOUL 角色参考 · 查看、复制与下载</summary>
        <div id="import-soul-content"></div>
        <p id="import-soul-status" role="status"></p>
<button id="import-soul-retry" type="button" data-i18n="imp_soul_retry" hidden>重新读取 SOUL 参考</button>
      </details>
      <div class="import-input-row"><input id="import-role-name" maxlength="100" aria-label="角色名称" data-i18n-aria-label="imp_role_name_aria" placeholder="例如：架构师、开发、审查员" data-i18n-placeholder="imp_role_name_placeholder"><button id="import-role-add" type="button" data-i18n="imp_add_role">添加角色</button></div>
      <div id="import-roles"></div>
    </div>
    <div id="import-agents-step" hidden>
<h4 tabindex="-1" data-i18n="imp_rules_title">核对角色与协作规则</h4>
<p class="profile-help" data-i18n="imp_rules_hint">AGENTS.md 按当前模板重新生成。请根据当前角色分工调整职责、交接和验收流程，明确各项职责的承担者；最终保存时备份并覆盖原文件。</p>
      <p id="import-agents-roles" class="import-note"></p>
      <label for="import-agents-content">AGENTS.md</label>
      <textarea id="import-agents-content" spellcheck="false" style="width:100%;min-height:320px;box-sizing:border-box;font-family:monospace;"></textarea>
<p class="profile-help" data-i18n="imp_rules_backup">最终确认页展示差异；修改已有 AGENTS.md 时会保留原文备份。</p>
<label><input id="import-agents-reviewed" type="checkbox"><span data-i18n="imp_agents_reviewed">我已根据当前角色、权限及协作方式调整文档中的职责与流程，并确认各项职责的承担者</span></label>
    </div>
    <div id="import-member-step" hidden>
<h4 tabindex="-1" data-i18n="imp_members_title">选择成员与负责人</h4>
<p class="profile-help" data-i18n="imp_members_hint">勾选已有成员或创建 profile。每位成员选择一个角色，最终确认时统一入组并配置授权。</p>
      <p id="import-member-count" class="import-note"></p>
      <div id="import-members"></div>
    </div>
<div id="import-resource-step" hidden><h4 tabindex="-1" data-i18n="imp_resources_title">配置工作区资源</h4><p data-i18n="imp_resources_hint">引擎按已选成员分配工作区。共享目录的成员共用配置；端口及数据目录在最终确认时校验并保存。可删除暂时用不到的服务。</p><div id="import-resources"></div></div>
    <div id="import-review" hidden></div>
    </div>
    <footer class="import-footer">
    <p id="import-status" role="status" style="overflow-wrap:anywhere;"></p>
    <div class="dlg-btns"><button id="import-close" type="button" data-i18n="cancel">取消</button><span class="import-button-spacer"></span><button id="import-back" type="button" data-i18n="imp_back" hidden>上一步</button><button id="import-preview" class="primary" type="button" data-i18n="imp_next">下一步</button><button id="import-next" type="button" class="primary" data-i18n="imp_next" hidden>下一步</button><button id="import-submit" type="button" class="primary" data-i18n="imp_confirm_import_step" hidden>确认导入</button><button id="import-progress" type="button" data-i18n="imp_query_result" hidden>查询操作结果</button></div>
    </footer>`;
  document.body.appendChild(dialog);
  const el = id => dialog.querySelector('#import-' + id);
  el('pick-root').addEventListener('click', () => selectProjectDirectory(el('root'), el('pick-root')));
  let version = 0, busy = false, preview = null, roles = [], members = new Map(), payload = null, step = 0;
  let nameEdited = false;
  let historicalName = null;
  let submittedRequest = '';
let ownerRole = window.t('pj_owner_role');
  let selectedTemplate = null;
  let templateExplicit = false;
  el('template').addEventListener('change', () => { templateExplicit = true; });
  let referenceGeneration = 0;
  function resetReferences() {
    referenceGeneration++;
    el('soul').open = false;
    el('soul-content').replaceChildren(); el('soul-status').textContent = '';
    el('soul-retry').hidden = true;
  }
  async function loadReferences() {
    const selected = selectedTemplate, generation = ++referenceGeneration;
    el('soul-content').replaceChildren(); el('soul-retry').hidden = true;
    if (!selected || selected.id === 'blank') {
el('soul-status').textContent = window.t('imp_soul_blank'); return;
    }
el('soul-status').textContent = window.t('imp_soul_loading');
    try {
      const template = await api(`/projects/templates/${encodeURIComponent(selected.id)}`);
      if (generation !== referenceGeneration || !dialog.open || selectedTemplate !== selected) return;
if (template.version !== selected.version) throw new Error(window.t('imp_template_version'));
      renderTemplateReferences(el('soul-content'), template, {snapshot: false});
el('soul-status').textContent = window.t('imp_soul_loaded');
    } catch (error) {
      if (generation !== referenceGeneration || !dialog.open || selectedTemplate !== selected) return;
      el('soul-status').textContent = error.message; el('soul-retry').hidden = false;
    }
  }
  el('soul').addEventListener('toggle', () => { if (el('soul').open) loadReferences(); });
  el('soul-retry').addEventListener('click', loadReferences);
  let agentsDraft = null;
  let creationMode = 'import', commitFiles = null, reviewedFiles = [];
  let resourceDrafts = [], resourceReaders = [];
  let hudReady = false, hudRestored = null, hudTimer = null, hudAgents = '';
  const hudStages = ['purpose', 'collaboration', 'roles', 'rules', 'members', 'resources', 'review'];
  function hudSnapshot() {
    captureResources();
    return {display_name:el('name').value, description:el('description').value, root:el('root').value,
      template:el('template').value, directory_mode:el('mode').value, worktree_root:el('worktree').value,
      wizard:{creationMode,roles,members:[...members.values()],resourceDrafts,agents:el('agents-content').value}};
  }
  function saveHud() {
    if(hudReady && dialog.open) return window.ProjectHUD?.saveDraft(hudSnapshot(),hudStages[step]);
  }
  function applyHud(draft, before) {
    if(!draft || !dialog.open) return;
    const ordered=value=>Array.isArray(value)?value.map(ordered):value&&typeof value==='object'
      ?Object.fromEntries(Object.keys(value).sort().map(key=>[key,ordered(value[key])])):value;
    const same=(left,right)=>JSON.stringify(ordered(left))===JSON.stringify(ordered(right));
    if(draft.wizard){
      if(!before?.wizard||same(roles,before.wizard.roles||[])){
        roles=draft.wizard.roles||roles;if(preview)renderRoles();invalidateRules();
      }
      if(!before?.wizard||same([...members.values()],before.wizard.members||[])){
        members=new Map((draft.wizard.members||[...members.values()]).map(member=>[member.bot_id,member]));
      }
      if(preview){
        renderMembers();
        const currentPreview=preview;
        if([...members.keys()].some(id=>!preview.bots.some(bot=>bot.bot_id===id))){
          MemberPicker.load().then(candidates=>{
            if(preview!==currentPreview||!dialog.open)return;
            for(const candidate of candidates)if(!preview.bots.some(bot=>bot.bot_id===candidate.bot_id))preview.bots.push(candidate);
            renderMembers();
}).catch(error=>status(window.t('imp_member_refresh_failed', [error.message]),true));
        }
      }else hudRestored={...draft.wizard,roles,members:[...members.values()]};
    }
    for(const [field,id] of Object.entries({display_name:'name',description:'description',root:'root',template:'template',directory_mode:'mode',worktree_root:'worktree'})) {
      if(typeof draft[field]==='string'&&(!before||el(id).value===(before[field]??''))) el(id).value=draft[field];
    }
    nameEdited=!!el('name').value;templateExplicit=true;updateModeHelp();
if(preview&&Object.keys(draft).some(key=>key!=='wizard')) { preview=null;payload=null;showStep(0);status(window.t('imp_hud_draft_updated')); }
  }
  dialog.addEventListener('input',e=>{
    if(e.target.closest('#project-hud'))return;
    clearTimeout(hudTimer);hudTimer=setTimeout(saveHud,700);
  });
  dialog.addEventListener('change',e=>{if(!e.target.closest('#project-hud')){clearTimeout(hudTimer);hudTimer=setTimeout(saveHud,150);}});
  const captureResources = () => { if (resourceReaders.length) resourceDrafts = resourceReaders.map(r => ({key: r.key, config: r.read()})); };
  function resourceSlot(id) {
    if (el('mode').value === 'shared') return 'shared';
    const bot = preview.bots.find(item => item.bot_id === id);
    return bot?.host_profile === 'default' && bot.host_type !== 'relay' ? 'shared' : `bot-${id}`;
  }
  function renderResourceDrafts() {
    resourceReaders = []; el('resources').replaceChildren();
    for (const resource of resourceDrafts) {
      const card = document.createElement('details'), title = document.createElement('summary'), fields = document.createElement('div');
      const bot = preview.bots.find(b => `bot-${b.bot_id}` === resource.key);
      title.textContent = resource.key === 'shared'
        ? window.t('imp_shared_root_n', [[...members.keys()].filter(id => resourceSlot(id) === 'shared').length])
        : window.t('imp_worktree_of', [bot?.display_name || bot?.host_profile || resource.key]);
      card.open = true; card.append(title, fields); el('resources').append(card);
      resourceReaders.push({key: resource.key, read: workspaceResourceForm(fields, resource.config)});
    }
if (!resourceDrafts.length) el('resources').textContent = window.t('imp_no_members_resources');
  }
  const needsGitReview = () => el('mode').value === 'worktree' || creationMode === 'new' && el('git-init').checked;
  const invalidateRules = () => { el('agents-reviewed').checked = false; };
  el('agents-content').addEventListener('input', invalidateRules);
  function syncProjectName(root = el('root').value) {
    if (nameEdited && el('name').value.trim()) return;
    const basename = root.trim().split(/[\\/]/).filter(Boolean).pop() || '';
    el('name').value = /^[a-z]:$/i.test(basename) ? '' : basename;
    nameEdited = false;
  }
  const rootChanged = () => {
    if (historicalName !== null) { nameEdited = false; historicalName = null; }
    syncProjectName();
  };
  el('root').addEventListener('input', rootChanged);
  el('root').addEventListener('change', rootChanged);
  el('name').addEventListener('input', () => { historicalName = null; nameEdited = !!el('name').value.trim(); });
  const status = (text, error = false) => { el('status').textContent = text; el('status').dataset.error = String(error); };
  const button = (label, handler) => {
    const node = document.createElement('button'); node.type = 'button'; node.textContent = label;
    node.addEventListener('click', handler); return node;
  };
  function close() { saveHud();hudReady=false;version++;closeDialogAnchored(dialog);window.ProjectHUD?.end(); }
  function showStep(value) {
    step = value;
el('step').textContent = window.t('imp_step_counter', [value + 1]);
    dialog.querySelectorAll('.import-steps li').forEach((item, index) => {
      item.classList.toggle('complete', index < value);
      if (index === value) item.setAttribute('aria-current', 'step');
      else item.removeAttribute('aria-current');
    });
    el('directory').hidden = value !== 0;
    el('config').hidden = value !== 1;
    el('role-step').hidden = value !== 2;
    el('agents-step').hidden = value !== 3;
    el('member-step').hidden = value !== 4;
    el('resource-step').hidden = value !== 5;
    el('review').hidden = value !== 6;
    el('back').hidden = value === 0;
    el('preview').hidden = value !== 0;
    el('next').hidden = value < 1 || value > 5;
el('next').textContent = value === 5 ? window.t('imp_preview') : window.t('imp_next');
    el('submit').hidden = value !== 6;
    el('progress').hidden = value !== 6 || !payload?.request_id || submittedRequest !== payload.request_id;
    dialog.querySelector('.import-body').scrollTop = 0;
    if (dialog.open) dialog.querySelector('.import-body > div:not([hidden]) h4')?.focus();
    saveHud();
  }
  function lock(value) {
    busy = value;
    dialog.setAttribute('aria-busy', String(value));
    for (const node of dialog.querySelectorAll('button,input,select,textarea')) if(!node.closest('#project-hud')) node.disabled = value;
    if (!value) {
      el('supplement').disabled = creationMode === 'new';
      el('git-init').disabled = el('mode').value === 'worktree';
    }
  }
  function permissionEditor(values, onChange) {
    const box = document.createElement('div'); box.className = 'project-permission-options import-permissions';
    for (const permission of preview.permissions) {
      const label = document.createElement('label'), input = document.createElement('input');
      input.type = 'checkbox'; input.value = permission.key; input.checked = values.includes(permission.key);
      input.addEventListener('change', () => onChange([...box.querySelectorAll('input:checked')].map(n => n.value)));
      label.append(input, document.createTextNode(permission.label)); box.append(label);
    }
    return box;
  }
  function renderRoles() {
    invalidateRules();
    el('roles').replaceChildren();
    if (!roles.length) {
      const empty = document.createElement('p'); empty.className = 'import-empty';
empty.textContent = window.t('imp_no_roles'); el('roles').append(empty);
    }
    for (const role of roles) {
      const box = document.createElement('section'), title = document.createElement('strong');
      box.className = 'import-card';
      const header = document.createElement('div'); header.className = 'import-card-header';
      title.textContent = role.name; header.append(title);
if (role.name !== ownerRole) header.append(button(window.t('imp_remove_role'), async () => {
if (!await showConfirm(window.t('imp_remove_role_confirm', [role.name]))) return;
        roles = roles.filter(r => r !== role);
        for (const member of members.values()) if (member.role === role.name) member.role = '';
        renderRoles(); renderMembers();
      }));
      const details = document.createElement('details'), summary = document.createElement('summary');
const caption = () => { summary.textContent = window.t('imp_perm_caption', [role.permissions.length]); };
      caption(); details.append(summary, permissionEditor(role.permissions, values => {
        const removed = role.permissions.some(permission => !values.includes(permission));
        role.permissions = values; invalidateRules(); caption();
if (removed) showAlert(window.t('imp_perm_reduced', [role.name]));
      }));
      box.append(header);
      if (role.name === ownerRole) {
        const duty = document.createElement('small');
duty.textContent = window.t('imp_blocker_duty');
        duty.style.cssText = 'color:var(--fg-3);font-size:12px;font-weight:normal';
        header.append(duty);
      }
      box.append(details);
      el('roles').append(box);
    }
  }
  el('supplement').addEventListener('change', renderRoles);
  function renderMembers() {
    const currentPreview = preview;
el('member-count').textContent = window.t('imp_members_selected', [members.size, preview.bots.length]);
    MemberPicker.render(el('members'), {items: preview.bots, selected: members, template: preview.template,
      isActive: () => dialog.open && preview === currentPreview,
      onBusy: value => lock(value),
      onRefresh: items => { preview.bots = items; renderMembers(); },
      onSelect: (bot, selected) => {
        if (!preview.bots.some(item => item.bot_id === bot.bot_id)) preview.bots.push(bot);
        if (selected && !members.has(bot.bot_id)) members.set(bot.bot_id, {bot_id: bot.bot_id, role: '', permissions: []});
        if (!selected) members.delete(bot.bot_id);
        renderMembers();
      },
      extra: (row, bot) => {
        const member = members.get(bot.bot_id);
const select = document.createElement('select'); select.setAttribute('aria-label', window.t('imp_member_role'));
        select.style.maxWidth = '100%';
select.replaceChildren(new Option(window.t('imp_role_empty'), ''));
        for (const role of roles) select.add(new Option(role.name, role.name));
        select.value = member.role;
        select.addEventListener('change', () => {
          member.role = select.value;
          if (member.role === ownerRole) {
            for (const other of members.values()) if (other !== member && other.role === ownerRole) other.role = '';
          }
          renderMembers();
        });
const extra = document.createElement('details'), title = document.createElement('summary'); title.textContent = window.t('imp_extra_perms');
        extra.append(title, permissionEditor(member.permissions, values => { member.permissions = values; }));
        row.append(select, extra);
      }
    });
  }
  async function openProject(project) {
    const current = version;
    try {
      const result = await api('/projects');
      if (current !== version || !dialog.open) return;
      S.projects = (result.projects || []).filter(p => !p.archived);
      renderProjectBar(); selectProject(project); close();
} catch (err) { if (current === version && dialog.open) status(window.t('imp_open_failed', [err.message]), true); }
  }
  function existingProjects(projects) {
    el('existing').hidden = false;
    el('existing').replaceChildren();
    for (const project of projects) {
      if (project.archived) {
const note = document.createElement('p'); note.textContent = window.t('imp_project_archived', [project.display_name || project.name]); el('existing').append(note);
      } else el('existing').append(button(`${project.display_name || project.name}${window.t('open_paren')}${project.name}${window.t('close_paren')}`, () => openProject(project.name)));
    }
  }
  window.openProjectInitialization = () => window.openProjectImport({mode: 'new'});
  window.openProjectImport = (options = {}) => {
    hudReady=false;hudRestored=null;hudAgents='';clearTimeout(hudTimer);
    creationMode = options.mode === 'new' ? 'new' : 'import';
    resourceDrafts = []; resourceReaders = [];
    commitFiles = null; reviewedFiles = [];
    const creating = creationMode === 'new';
    el('supplement-option').hidden = creating;
    el('files-help').textContent = creating
? window.t('imp_files_generated')
: window.t('imp_files_help');
el('title').textContent = creating ? window.t('new_project') : window.t('imp_title');
dialog.querySelector('.import-steps li:last-child').textContent = creating ? window.t('imp_confirm_create_step') : window.t('imp_confirm_import_step');
el('submit').textContent = creating ? window.t('imp_confirm_create_step') : window.t('imp_confirm_import_step');
el('directory').querySelector('h4').textContent = creating ? window.t('imp_where_new') : window.t('imp_where');
el('directory').querySelector('.profile-help').textContent = creating ? window.t('imp_where_new_hint') : window.t('imp_where_hint');
el('directory').querySelector('label[for="import-root"]').textContent = creating ? window.t('imp_save_location') : window.t('imp_existing_dir');
if (creating && !el('template').querySelector('option[value="blank"]')) el('template').add(new Option(window.t('imp_blank_project'), 'blank'));
    if (!creating) el('template').querySelector('option[value="blank"]')?.remove();
    nameEdited = false;
    historicalName = null;
    selectedTemplate = null;
    submittedRequest = '';
    templateExplicit = false;
    resetReferences();
    agentsDraft = null; el('agents-content').value = ''; invalidateRules();
    el('template').value = 'software'; el('supplement').checked = true;
    version++; busy = false; preview = null; roles = []; members = new Map(); payload = null;
    for (const id of ['root', 'name', 'description', 'worktree', 'role-name']) el(id).value = '';
    el('mode').value = 'shared'; el('worktree-label').hidden = true; el('existing').hidden = true;
    el('commit-files').replaceChildren(); el('baseline-settings').hidden = true;
    try { localStorage.removeItem('project-initialization:last'); localStorage.removeItem('project-setup:last'); } catch { /* Obsolete drafts are never loaded. */ }
    updateModeHelp(); status(''); lock(false); showStep(0); openDialogAnchored(dialog, null); el('root').focus();
    window.ProjectHUD?.begin(dialog,applyHud,options.hudDraftId,saveHud).then(session=>{
      if(!dialog.open||!session)return;
      hudReady=true;
      if(options.hudDraftId){hudRestored=session.state.draft?.wizard;applyHud(session.state.draft);}
      saveHud();
    });
  };
  dialog.addEventListener('close', () => { version++; });
  dialog.addEventListener('cancel', event => { event.preventDefault(); if(!busy)close(); });
  el('close').addEventListener('click', close);
  el('preview').addEventListener('click', async () => {
    if (busy) return;
    if (!validateDialogField(el('root'))) { el('root').focus(); return; }
const current = ++version; lock(true); status(window.t('imp_reading_dir')); el('existing').hidden = true;
    try {
      const result = await api('/projects/import/prepare', {method: 'POST', body: JSON.stringify({root: el('root').value.trim(), creation_mode: creationMode, template: {id: el('template').value}, template_explicit: templateExplicit})});
      if (current !== version || !dialog.open) return;
      if (result.existing_projects.length) {
        existingProjects(result.existing_projects);
        const active = result.existing_projects.find(project => !project.archived);
        if (active) await openProject(active.name);
else status(window.t('imp_dir_archived'));
        return;
      }
      const sameDirectory = preview?.root === result.root && selectedTemplate?.id === result.template.id;
      const directoryChanged = preview?.root !== result.root;
      if (directoryChanged) { resourceDrafts = []; resourceReaders = []; members = new Map(); }
      if (!sameDirectory || selectedTemplate?.version !== result.template.version) {
        agentsDraft = null; el('agents-content').value = ''; invalidateRules();
        commitFiles = null; el('commit-files').replaceChildren();
        el('baseline').value = result.git?.has_commit ? 'existing' : 'commit';
        el('worktree').value = result.root.replace(/[\\/]+$/, '') + '-worktrees';
      }
      preview = result;
      el('git-settings').hidden = !result.git;
      el('git-option').hidden = result.git?.status !== 'missing';
      if (!sameDirectory || result.git?.status !== 'missing') el('git-init').checked = result.git?.status === 'missing';
      el('git-status').textContent = result.git ? ({
missing: window.t('imp_git_missing'),
existing: result.git.has_commit ? window.t('imp_git_existing') : window.t('imp_git_empty'),
parent: window.t('imp_git_parent'),
invalid: window.t('imp_git_invalid'),
unavailable: window.t('imp_git_unavailable')
      }[result.git.status]) : '';
ownerRole = result.owner_role || window.t('pj_owner_role');
      if (directoryChanged || selectedTemplate?.id !== result.template.id || selectedTemplate?.version !== result.template.version) {
        resetReferences();
        roles = result.default_roles.map(r => ({...r, permissions: [...r.permissions]}));
        for (const member of members.values()) if (!roles.some(r => r.name === member.role)) member.role = '';
      }
      selectedTemplate = result.template;
if (!el('template').querySelector(`option[value="${result.template.id}"]`)) el('template').add(new Option(window.t('imp_blank_project'), result.template.id));
      el('template').value = result.template.id;
      if (directoryChanged && result.historical_config) {
        const history = result.historical_config;
        if (!nameEdited) { el('name').value = history.display_name; historicalName = history.display_name; nameEdited = true; }
        if (!el('description').value.trim()) el('description').value = history.description;
        el('mode').value = history.directory_mode || 'shared';
        el('worktree').value = history.worktree_root || result.root.replace(/[\\/]+$/, '') + '-worktrees';
        el('worktree-label').hidden = el('mode').value !== 'worktree';
        roles = history.roles.map(role => ({...role, permissions: [...role.permissions]}));
        members = new Map(history.members.map(member => [member.bot_id, {...member, permissions: [...member.permissions]}]));
        if (history.owner_role && history.owner_role !== ownerRole) {
          const previous = roles.find(role => role.name === history.owner_role);
          const current = roles.find(role => role.name === ownerRole);
          if (previous && current) {
            current.permissions = [...new Set([...previous.permissions, ...current.permissions])];
            roles = roles.filter(role => role !== previous);
          } else if (previous) previous.name = ownerRole;
          for (const member of members.values()) if (member.role === history.owner_role) member.role = ownerRole;
        }
        if (!roles.some(role => role.name === ownerRole)) roles.unshift({...result.default_roles.find(role => role.name === ownerRole)});
        resourceDrafts = history.workspace_resources || [];
        el('baseline').value = result.git?.has_commit ? history.git_baseline : 'commit';
        const names = new Set(roles.map(role => role.name));
        for (const member of members.values()) if (!names.has(member.role)) member.role = '';
      }
      const availableIds = new Set(result.bots.map(bot => bot.bot_id));
      if(hudRestored){
        roles=hudRestored.roles?.length?hudRestored.roles:roles;
        members=new Map((hudRestored.members||[]).map(m=>[m.bot_id,m]));
        resourceDrafts=hudRestored.resourceDrafts||[];
        hudAgents=hudRestored.agents||'';
        hudRestored=null;
      }
      for (const botId of members.keys()) if (!availableIds.has(botId)) members.delete(botId);
      el('canonical').textContent = result.root;
el('warnings').textContent = [result.historical_config ? window.t('imp_historical_loaded') : '', ...result.warnings].join(' ');
      el('documents').replaceChildren();
      for (const doc of result.documents) {
        const item = document.createElement('details'), title = document.createElement('summary'), text = document.createElement('pre');
title.textContent = window.t('imp_doc_title', [doc.path, doc.size, doc.truncated ? ' · ' + window.t('imp_partial') : '']);
        text.textContent = doc.content; text.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;';
        item.append(title, text); el('documents').append(item);
      }
if (!result.documents.length) el('documents').textContent = window.t('imp_no_docs');
      syncProjectName(result.root);
updateModeHelp(); renderRoles(); renderMembers(); showStep(1); status(creationMode === 'new' ? window.t('imp_ready_new') : window.t('imp_ready_import'));
} catch (err) { if (current === version) status(window.t('imp_preview_failed', [err.message]), true); }
    finally { if (current === version) lock(false); }
  });
  el('role-add').addEventListener('click', () => {
    const name = el('role-name').value.trim();
    if (!name || roles.some(r => r.name === name)) { status(window.t('imp_role_name_unique'), true); return; }
    roles.push({name, permissions: []}); el('role-name').value = ''; renderRoles(); renderMembers(); status('');
  });
  function updateModeHelp() {
    const worktree = el('mode').value === 'worktree';
    el('worktree-label').hidden = !worktree;
    el('mode-help').textContent = worktree
? window.t('imp_mode_worktree_hint')
: window.t('imp_mode_shared_hint');
    el('git-option').hidden = worktree || preview?.git?.status !== 'missing';
    el('git-init').disabled = worktree;
    el('baseline-settings').hidden = !needsGitReview();
    const hasCommit = !!preview?.git?.has_commit;
    el('baseline-choice').hidden = !hasCommit;
    el('baseline-initial').hidden = hasCommit;
    if (!hasCommit) el('baseline').value = 'commit';
  }
  el('git-init').addEventListener('change', () => { commitFiles = null; updateModeHelp(); });
  el('baseline').addEventListener('change', () => { commitFiles = null; el('commit-files').replaceChildren(); });
  function renderCommitDiff(file) {
    const diff = document.createElement('pre');
    diff.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere';
    diff.textContent = file.diff || window.t('imp_empty_or_binary');
    return diff;
  }
  async function checkGit() {
const current = version; lock(true); status(window.t('imp_checking_git'));
    try {
      const discovery = await api('/projects/import/preview', {method: 'POST', body: JSON.stringify({root: preview.root, creation_mode: creationMode, template: selectedTemplate})});
      if (current !== version || !dialog.open) return false;
      preview.git = discovery.git;
el('git-status').textContent = discovery.git?.status === 'existing' ? window.t('imp_git_ok') : window.t('imp_git_will_init');
      if (!discovery.git?.has_commit) el('baseline').value = 'commit';
      updateModeHelp();
      const checked = await api('/projects/import/preview', {method: 'POST', body: JSON.stringify(buildPayload(false))});
      if (current !== version || !dialog.open) return false;
      const plan = checked.file_plan.git_plan;
      el('commit-files').replaceChildren();
      if (plan) {
        commitFiles = new Set(plan.files.filter(f => f.selected).map(f => f.path));
        reviewedFiles = plan.files.map(f => f.path);
        const caption = document.createElement('p');
caption.textContent = plan.baseline === 'existing' ? window.t('imp_baseline_existing', [plan.head]) : window.t('imp_baseline_review');
        el('commit-files').append(caption);
        if (plan.baseline === 'commit') for (const file of plan.files) {
          const row = document.createElement('details'), label = document.createElement('summary');
          const check = document.createElement('input'); check.type = 'checkbox'; check.checked = file.selected;
          check.setAttribute('aria-label', window.t('imp_commit_file') + ' ' + file.path);
          check.addEventListener('click', event => event.stopPropagation());
          check.addEventListener('change', () => { if (check.checked) commitFiles.add(file.path); else commitFiles.delete(file.path); });
          label.append(check, document.createTextNode(' ' + file.path + (file.excluded ? window.t('open_paren') + window.t('imp_excluded') + window.t('close_paren') : '')));
          row.append(label, renderCommitDiff(file));
          el('commit-files').append(row);
        }
      }
status(window.t('imp_git_checked')); return true;
    } catch (err) { if (current === version) status(err.message, true); return false; }
    finally { if (current === version) lock(false); }
  }
  el('git-check').addEventListener('click', () => { commitFiles = null; checkGit(); });
  el('mode').addEventListener('change', () => { commitFiles = null; el('commit-files').replaceChildren(); updateModeHelp(); invalidateRules(); });
  el('back').addEventListener('click', () => { try { if (step === 5) captureResources(); showStep(step - 1); status(''); } catch (err) { status(err.message, true); } });
  el('next').addEventListener('click', async () => {
    if (busy || step < 1 || step > 5) return;
    if (step === 1 && el('mode').value === 'worktree' && !el('worktree').value.trim()) {
status(window.t('imp_worktree_required'), true); el('worktree').focus(); return;
    }
    if (step === 1 && needsGitReview() && commitFiles === null) {
      if (!await checkGit()) return;
    }
    if (step === 2) {
const current = ++version; lock(true); status(window.t('imp_loading_rules'));
      try {
        if (!agentsDraft) {
          const checked = await api('/projects/import/preview', {method: 'POST', body: JSON.stringify(buildPayload(false))});
          if (current !== version || !dialog.open) return;
          agentsDraft = checked.file_plan.agents_draft;
          el('agents-content').value = hudAgents || agentsDraft.content;
          hudAgents='';
        }
el('agents-roles').textContent = window.t('imp_current_roles', [roles.map(r => `${r.name}${window.t('open_paren')}${r.permissions.join(window.t('workspace_sep')) || window.t('imp_no_perms')}${window.t('close_paren')}`).join(window.t('workspace_sep'))]) + window.t('imp_agents_roles_hint');
showStep(3); status(window.t('imp_roles_changed_hint'));
} catch (err) { if (current === version) status(window.t('imp_rules_failed', [err.message]), true); }
      finally { if (current === version) lock(false); }
      return;
    }
    if (step === 3 && (!el('agents-content').value.trim() || !el('agents-reviewed').checked)) {
status(window.t('imp_agents_confirm_required'), true); return;
    }
    if (step < 4) {
      showStep(step + 1); status('');
      if (step === 4) {
        const current = version, currentPreview = preview;
        lock(true);
        try {
          const items = await MemberPicker.load('');
          if (current === version && preview === currentPreview && dialog.open) { preview.bots = items; renderMembers(); }
} catch (error) { if (current === version) status(window.t('imp_members_failed', [error.message]), true); }
        finally { if (current === version) lock(false); }
      }
      return;
    }
    if (step === 4) {
const current = ++version; lock(true); status(window.t('imp_generating_resources'));
      try {
        const slots = el('mode').value === 'shared' ? ['shared'] : [...members.keys()].map(resourceSlot);
        const draft = buildPayload();
        draft.workspace_resources = resourceDrafts.filter(r => slots.includes(r.key));
        resourceDrafts = draft.workspace_resources;
        const checked = await api('/projects/import/preview', {method: 'POST', body: JSON.stringify(draft)});
        if (current !== version || !dialog.open) return;
        resourceDrafts = checked.workspace_resources; renderResourceDrafts();
showStep(5); status(window.t('imp_ports_hint'));
      } catch (err) {
        if (current === version && dialog.open) {
          // Retained resources must stay editable when a port or path now conflicts.
          if (resourceDrafts.length) { renderResourceDrafts(); showStep(5); }
          status(err.message, true);
        }
      }
      finally { if (current === version) lock(false); }
      return;
    }
    try { captureResources(); } catch (err) { status(err.message, true); return; }
if (!el('name').value.trim()) { status(window.t('imp_name_required'), true); return; }
    payload = buildPayload();
    const current = ++version;
lock(true); status(window.t('imp_previewing'));
    try {
    const checked = await api('/projects/import/preview', {method: 'POST', body: JSON.stringify(payload)});
    if (current !== version || !dialog.open) return;
    if (checked.workspace_resources.length !== resourceDrafts.length) {
      resourceDrafts = checked.workspace_resources; renderResourceDrafts(); payload = null;
status(window.t('imp_resources_added')); return;
    }
    payload.plan_hash = checked.file_plan.plan_hash;
    payload.request_id = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('');
const lines = [window.t('imp_review_project', [payload.display_name]), window.t('imp_review_root', [payload.root]), window.t('imp_review_mode', [payload.directory_mode === 'shared' ? window.t('imp_mode_shared') : window.t('imp_mode_worktree')]), window.t('imp_review_files_line')];
if (payload.worktree_root) lines.push(window.t('imp_review_worktree', [payload.worktree_root]));
    const gitPlan = checked.file_plan.git_plan;
if (!gitPlan && checked.file_plan.initialize_git) lines.push(window.t('imp_review_git_init'));
    if (gitPlan) {
lines.push(gitPlan.initialize ? window.t('imp_review_git_init_main') : window.t('imp_review_git_reuse'));
lines.push(gitPlan.baseline === 'existing' ? window.t('imp_review_baseline_existing', [gitPlan.head]) : window.t('imp_review_baseline_files', [gitPlan.selected.length, gitPlan.identity]));
for (const path of gitPlan.selected) lines.push(window.t('imp_review_commit') + ': ' + path);
    }
    const permissionNames = values => values.map(p => preview.permissions.find(v => v.key === p)?.label || p).join(window.t('workspace_sep'));
    const memberName = member => {
      const bot = preview.bots.find(b => b.bot_id === member.bot_id);
      return bot?.display_name || bot?.host_profile || `Bot #${member.bot_id}`;
    };
    for (const role of payload.roles) {
      const members = payload.members.filter(member => member.role === role.name).map(memberName);
lines.push(window.t('imp_review_role_members', [role.name, role.name === ownerRole ? '\n' + window.t('imp_review_owner_duty') : '', permissionNames(role.permissions) || window.t('imp_no_perms'), members.length, members.join(window.t('workspace_sep')) || window.t('imp_unassigned_member')]));
    }
    for (const member of payload.members) {
lines.push(window.t('imp_review_member', [memberName(member), member.role || window.t('imp_unassigned_role'), permissionNames(member.permissions) || window.t('imp_no_extra_perms')]));
    }
const title = document.createElement('h4'); title.textContent = window.t('imp_review_title'); title.tabIndex = -1;
    const text = document.createElement('div'); text.className = 'import-review-list';
    for (const line of lines) { const item = document.createElement('p'); item.style.whiteSpace = 'pre-line'; item.textContent = line; text.append(item); }
    for (const path of checked.file_plan.directories) {
const item = document.createElement('p'); item.textContent = window.t('imp_review_new_dir') + ': ' + path; text.append(item);
    }
    for (const file of checked.file_plan.files) {
      const item = document.createElement('details'), summary = document.createElement('summary');
summary.textContent = `${({create: window.t('imp_fa_create'), replace: window.t('imp_fa_replace'), preserve: window.t('imp_fa_preserve')})[file.action]}${window.t('colon')}${file.path}`;
      item.append(summary);
      if (file.action !== 'preserve') {
        const content = document.createElement('pre'); content.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere';
        content.textContent = file.diff || file.content; item.append(content);
      }
      if (file.action === 'replace') item.open = true;
      text.append(item);
    }
    if (gitPlan?.baseline === 'commit') for (const file of gitPlan.files.filter(f => f.selected)) {
      const item = document.createElement('details'), summary = document.createElement('summary');
      summary.textContent = window.t('imp_review_diff') + window.t('colon') + file.path;
      item.append(summary, renderCommitDiff(file));
      text.append(item);
    }
    if (payload.directory_mode === 'worktree') for (const member of payload.members) {
      const bot = preview.bots.find(b => b.bot_id === member.bot_id), item = document.createElement('p');
item.textContent = window.t('imp_review_worktree_member', [bot.display_name || bot.host_profile, payload.worktree_root]); text.append(item);
    }
    const resourceSummary = document.createElement('pre'); resourceSummary.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere';
const resourceLines = [window.t('imp_review_resources')];
    for (const resource of resourceDrafts) {
      const bot = preview.bots.find(b => `bot-${b.bot_id}` === resource.key);
resourceLines.push(resource.key === 'shared' ? window.t('imp_review_shared_root') : window.t('imp_worktree_of', [bot?.display_name || bot?.host_profile || resource.key]));
for (const [name, service] of Object.entries(resource.config.services)) resourceLines.push(`  ${name}${window.t('colon')}${service.host}${window.t('workspace_sep')}${window.t('imp_review_port')} ${service.port}`);
      const browser = resource.config.browser;
resourceLines.push(browser ? window.t('imp_review_browser', [browser.host, browser.port, browser.data_directory]) : '  ' + window.t('imp_review_no_browser'));
resourceLines.push(window.t('imp_review_test_data', [resource.config.test_data_directory]));
    }
    resourceSummary.textContent = resourceLines.join('\n'); text.append(resourceSummary);
el('review').replaceChildren(title, text); showStep(6); status(window.t('imp_review_status'));
} catch (err) { if (current === version) { payload = null; status(window.t('imp_preview_failed', [err.message]), true); } }
    finally { if (current === version) lock(false); }
  });
  function buildPayload(includeEdit = true) {
    return {root: preview.root, display_name: el('name').value.trim(), description: el('description').value,
      directory_mode: el('mode').value, worktree_root: el('worktree').value.trim(),
      roles: roles.map(r => ({...r, permissions: [...r.permissions]})),
      members: [...members.values()].map(m => ({...m, permissions: [...m.permissions]})),
      owner_bot_id: [...members.values()].find(member => member.role === ownerRole)?.bot_id ?? null,
      template: selectedTemplate, supplement: creationMode === 'new' || el('supplement').checked,
      creation_mode: creationMode, git_setup: true,
      git_baseline: el('baseline').value,
      ...(step >= 5 ? {workspace_resources: resourceDrafts} : {}),
      ...(commitFiles !== null ? {commit_files: [...commitFiles], reviewed_files: reviewedFiles} : {}),
      initialize_git: preview.git?.status === 'missing' && (el('mode').value === 'worktree' || el('git-init').checked),
      ...(includeEdit && agentsDraft ? {agents_edit: {
        content: el('agents-content').value === agentsDraft.content.replace(/\r\n?/g, '\n') ? agentsDraft.content : el('agents-content').value,
        original_sha256: agentsDraft.original_sha256}} : {})};
  }
  el('submit').addEventListener('click', async () => {
    if (busy || !payload || step !== 6) return;
const current = ++version; lock(true); status(window.t('imp_submitting'));
    submittedRequest = payload.request_id;
    let polling = false;
    const timer = setInterval(async () => {
      if (polling || current !== version || !dialog.open) return;
      polling = true;
      try {
        const progress = await api('/projects/setup-progress/' + payload.request_id);
        if (current === version && dialog.open && progress.status === 'running') status(progress.phase);
      } catch { /* The submit response remains authoritative. */ }
      finally { polling = false; }
    }, 1500);
    try {
      const created = await api('/projects/import', {method: 'POST', body: JSON.stringify(payload)});
      if (current !== version || !dialog.open) return;
if(hudReady){const bound=await window.ProjectHUD?.bind(payload.request_id);if(!bound)throw new Error(window.t('imp_hud_bind_retry'));hudReady=false;}
      // Keep the committed ID available if refreshing the project list fails.
      el('submit').hidden = true; el('back').hidden = true;
      existingProjects([{name: created.project, display_name: payload.display_name}]);
if (creationMode === 'new' && !created.members?.length) status(window.t('imp_created_no_members'));
      else await openProject(created.project);
      if (created.review_reminder) showAlert(created.review_reminder);
    } catch (err) {
      if (current !== version) return;
      if (err.detail?.code === 'directory_registered') {
        el('submit').hidden = true; el('back').hidden = true;
        existingProjects(err.detail.existing_projects);
      }
status(window.t('imp_import_result', [err.message]), true);
    } finally { clearInterval(timer); if (dialog.open && current === version) { lock(false); el('progress').hidden = false; } }
  });
  async function queryResult() {
    if (!payload?.request_id) return;
    const current = version; lock(true);
    try {
      const progress = await api('/projects/setup-progress/' + payload.request_id);
      if (current !== version || !dialog.open) return;
      if (progress.status === 'ready') {
if(hudReady){const bound=await window.ProjectHUD?.bind(payload.request_id);if(!bound)throw new Error(window.t('imp_hud_bind_failed'));hudReady=false;}
        el('submit').hidden = true; el('back').hidden = true;
        existingProjects([{name: progress.result.project, display_name: payload.display_name}]);
        await openProject(progress.result.project);
        if (progress.result.review_reminder) showAlert(progress.result.review_reminder);
      } else {
status(progress.status === 'failed' ? window.t('imp_last_failed', [progress.error]) : progress.phase, progress.status === 'failed');
      }
    } catch (err) { if (current === version) status(err.message, true); }
    finally { if (current === version) lock(false); }
  }
  el('progress').addEventListener('click', queryResult);
})();
