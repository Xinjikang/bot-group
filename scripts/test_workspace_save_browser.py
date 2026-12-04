"""Workspace save keeps the resource configuration entry available."""
from pathlib import Path
import re
from playwright.sync_api import sync_playwright


def check_project_mode_switch(page):
    html = (Path(__file__).resolve().parents[1] / 'frontend/index.html').read_text(encoding='utf-8')
    page.set_content(re.sub(r'<script\b[^>]*>.*?</script>', '', html, flags=re.S | re.I))
    start = html.index('function selectProjectTab(')
    select_tab = html[start:html.index('\n}', start) + 2]
    submit = html[html.index('$("#pj-detail-form").addEventListener("submit"'):html.index('// 项目管理入口由')]
    page.add_script_tag(content="""
        const $ = s => document.querySelector(s);
        const S = {projects:[{name:'p',directory_mode:'shared'}],currentProject:'p'};
        let saves = 0, memberLoads = 0;
        const loadProjectMembers = () => { memberLoads++; };
        const api = async (url, req) => {
          if (url !== '/projects/p' || req.method !== 'PATCH') throw Error(url);
          S.projects[0].directory_mode = JSON.parse(req.body).directory_mode;
          saves++;
        };
        const closeDialogAnchored = d => d.close();
        const loadProjects = async () => {}, loadThreads = async () => {};
        const renderProjectBar = () => {}, renderThreads = () => {}, loadTasks = () => {};
        """ + select_tab + submit)
    page.evaluate("""() => {
        $('#dlg-project-detail').showModal();
        Object.assign($('#pj-detail-form').dataset, {origName:'p',isNew:'0'});
        $('#pj-d-name').value='p'; $('#pj-d-root').value='project';
        $('#pj-d-mode').value='worktree';
        $('#pj-detail-form').dispatchEvent(new Event('submit',{cancelable:true}));
    }""")
    page.wait_for_function("saves === 1 && memberLoads === 1")
    assert page.locator('#dlg-project-detail').evaluate('d => d.open')
    assert page.locator('#pj-tab-members').get_attribute('aria-selected') == 'true'
    page.evaluate("$('#pj-detail-form').dispatchEvent(new Event('submit',{cancelable:true}))")
    page.wait_for_function("saves === 2 && !$('#dlg-project-detail').open")


def main():
    source = (Path(__file__).resolve().parents[1] / 'frontend/project_settings.js').read_text(encoding='utf-8')
    render = source[source.index('function renderWorkspaceMode()'):source.index("document.querySelectorAll('[name=\"member-directory-mode\"]')", source.index('function renderWorkspaceMode()'))]
    save = source[source.index('async function saveWorkspace()'):]
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page()
        page.add_script_tag(path=Path(__file__).resolve().parents[1] / 'frontend/i18n.js')
        page.set_content('<div id="pj-detail-form" data-orig-name="p"></div><dialog id="dlg-workspace"><div id="workspace-current"></div><button id="workspace-resources">资源配置</button><button id="workspace-remove"></button><div id="workspace-options"></div><button id="workspace-save-mode"></button><form id="workspace-form"><input id="workspace-path" value="E:/test/member"></form><div id="workspace-result"></div></dialog>')
        page.add_script_tag(content="const $ = s => document.querySelector(s); let workspaceEditor; const projectMembersCache = new Map(); const loadProjectMembers = async () => {}; const api = async () => ({path:'E:/test/member'});" + render + save)
        for action in ('create', 'adopt'):
            page.evaluate('''action => {
              workspaceEditor = {project:'p',profile:'dev',action,member:{workspace_assigned:false},mode:'worktree',savedMode:'worktree'};
              $('#dlg-workspace').showModal(); renderWorkspaceMode(); workspaceEditor.action=action;
            }''', action)
            assert page.locator('#workspace-resources').is_hidden()
            page.evaluate('saveWorkspace()')
            assert page.locator('#dlg-workspace').evaluate('el => el.open')
            assert page.locator('#workspace-resources').is_visible()
            assert page.locator('#workspace-resources').is_enabled()
            assert page.locator('#workspace-options').is_hidden()
            assert page.locator('#workspace-form').is_hidden()
            assert 'E:/test/member' in page.locator('#workspace-current').inner_text()
            assert '可继续查看和调整资源配置' in page.locator('#workspace-result').inner_text()
            page.evaluate("$('#dlg-workspace').close()")
        check_project_mode_switch(browser.new_page())
        browser.close()
    print('PASS: create/adopt retain window, show enabled resources, refresh path and hide creation form')


if __name__ == '__main__':
    main()
