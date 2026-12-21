"""Offline Edge regression for v2.6.0. All host, GM, clipboard and AI traffic stays in fixtures."""
from contextlib import contextmanager
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from fixture_identity import userscript

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'docs/assets'
HOST = 'https://ai-smart-course-student-pro.zhihuishu.com'
HISTORY = HOST + '/masteryHistory/101/202/32'
COURSE = HOST + '/singleCourse/knowledgeStudy/101/202'
MAXIMUM = '/mastery-statistics/get-node-master-max'
PANEL = '#zhihuishu-mastery-assistant'
SOURCE = userscript(ROOT)
BRIDGE = r"""
globalThis.unsafeWindow = window;
const state = JSON.parse(window.name || __SEED__);
window.name = JSON.stringify(state);
globalThis.GM_getValue = (k,d) => structuredClone(k in state ? state[k] : d);
globalThis.GM_setValue = (k,v) => { state[k]=structuredClone(v); window.name=JSON.stringify(state); };
const now = Date.now;
window.advance = ms => window.offset = (window.offset || 0) + ms;
Date.now = () => now() + (window.offset || 0);
window.events = {starts:0, stops:0, beats:0, notices:[], clicks:0, requests:[]};
const events = window.events;
window.Worker = class extends Worker {
    constructor(url) {
        events.starts++;
        if (state.denyWorker) throw new Error('worker unavailable');
        super(url);
        this.addEventListener('message', () => events.beats++);
    }
    terminate() { events.stops++; super.terminate(); }
};
globalThis.GM_notification = n => events.notices.push(n.text);
globalThis.GM_setClipboard = value => events.copied = value;
Object.defineProperty(navigator, 'clipboard', {value: {writeText:async()=>{throw Error('denied')}}});
const originalFetch = fetch.bind(window);
globalThis.fetch = (url, options) => {
    if (!String(url).endsWith('/models')) return originalFetch(url, options);
    events.requests.push({url, method:options.method, redirect:options.redirect, channel:'browser',
        ...Object.hasOwn(options.headers,"Authorization") ? {auth:options.headers.Authorization} : {}, credentials:options.credentials});
    if (window.delayModels) return new Promise(resolve => window.finishModels=()=>resolve({
        status:200,url,text:async()=>'["stale"]'}));
    if (window.blockModels) return Promise.reject(new TypeError('CORS'));
    return Promise.resolve({status:200,url,text:async()=>JSON.stringify({data:[{id:'zeta'}, {id:'alpha'}, {id:'zeta'}]})});
};
globalThis.GM_xmlhttpRequest = o => {
    events.requests.push({url:o.url, method:o.method, redirect:o.redirect, channel:'gm',
        ...Object.hasOwn(o.headers,"Authorization") ? {auth:o.headers.Authorization} : {}, anonymous:o.anonymous});
    o.onload({status:200, responseText:'["local:8b"]', finalUrl:o.url});
};
"""


def active(phase='learn', **fields):
    return dict(id='fixture', course='101', cls='202', phase=phase, active=True, paused=False,
                index=0, results=[], queue=[dict(point='32', name='集合运算', rounds=0, high=0)],
                expires=9999999999999, limit=10, **fields)


@contextmanager
def fixture(browser, url, html, *, task=None, config=None, deny=False, payloads=None, csp=None):
    seed = {'mastery-ai': {'key': 'fixture-only', **(config or {})}, 'denyWorker': deny}
    if task:
        seed['mastery-task'] = task
    errors, loads, unexpected = [], [], []

    def handle(route):
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(HOST + '/'):
            unexpected.append(request.url)
            return route.abort()
        if path in (payloads or {}):
            return route.fulfill(json=payloads[path])
        if request.resource_type == 'document':
            loads.append(path)
            content = html(path, len(loads)) if callable(html) else html
            return route.fulfill(body='<meta charset="utf-8">' + content,
                                 headers={'Content-Security-Policy': csp} if csp else {},
                                 content_type='text/html; charset=utf-8')
        if path != '/favicon.ico':
            unexpected.append(path)
        return route.fulfill(status=404)

    with browser.new_context(viewport={'width': 1280, 'height': 2140}, device_scale_factor=1.5,
                             reduced_motion='reduce') as context:
        context.route('**/*', handle)
        context.add_init_script(script=BRIDGE.replace('__SEED__', json.dumps(json.dumps(seed))) + SOURCE)
        page = context.new_page()
        page.set_default_timeout(8500)
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.goto(url)
        panel = page.locator(PANEL)
        panel.wait_for()
        yield page, panel, loads
        assert not errors and not unexpected, (errors, unexpected)


def stored(page):
    return json.loads(page.evaluate('window.name'))


def history_cases(browser):
    fetch = f'fetch("{MAXIMUM}")'
    button = '<button class="improve-btn" onclick="events.clicks++">去提升</button>'
    for phase, script in [('learn', fetch + ';history.replaceState(null,"","?router=1#tab")'),
                          ('verify', fetch + '.then(()=>setTimeout(()=>history.replaceState(null,"","?new=2"),100))')]:
        with fixture(browser, HISTORY, button + '<script>' + script + '</script>', task=active(phase, target=80),
                     config={'desktopNotify': True}, payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 84}}}) as (page, _, loads):
            page.wait_for_function("!GM_getValue('mastery-task').active")
            result = stored(page)['mastery-task']
            assert len(loads) == 1 and '80%' in result['message']
            assert result['results'][0]['high'] == 84 and result['results'][0]['rounds'] == 0
            assert page.evaluate('events.clicks===0 && events.notices.length===1 && events.starts===events.stops')
    print('History: query/hash before and after capture, learn/verify target 80%, completion notice passed.', flush=True)

    with fixture(browser, HISTORY, button, task=active()) as (page, panel, loads):
        page.wait_for_function('events.beats > 0')
        assert len(loads) == 1
        with page.expect_navigation():
            page.evaluate('advance(11000)')
        panel.wait_for()
        page.evaluate('advance(12000)')
        page.wait_for_timeout(1300)
        assert len(loads) == 2 and stored(page)['mastery-task']['historyAutoReloads'] == {'32:0': 1}
        panel.get_by_role('button', name='暂停', exact=True).click()
        page.wait_for_function('events.starts === 1 && events.stops === 1')
        assert not page.evaluate('events.notices')
    with fixture(browser, HISTORY, button + f'<script>{fetch}</script>', task=active(),
                 deny=True, payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 'invalid'}}}) as (page, _, loads):
        page.evaluate('advance(15000)')
        page.wait_for_timeout(1250)
        assert len(loads) == 1 and page.evaluate('events.starts===1 && !events.clicks')
        assert 'mastery-response-invalid' in page.evaluate('window.name')
    print('History: one reload per point/round, invalid response untouched, worker tick, shutdown and fallback passed.', flush=True)

    html = button + f'<script>{fetch}</script>'
    with fixture(browser, HISTORY, html, task=active(), config={'desktopNotify': True},
                 payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 50}}}) as (page, _, loads):
        page.wait_for_function('events.clicks === 1')
        page.evaluate("""() => {
          const mask=document.createElement('div');mask.className='el-loading-mask';mask.textContent='加载中';
          document.body.append(mask); advance(13000);
        }""")
        page.wait_for_timeout(900)
        assert page.evaluate('events.clicks') == 1
        page.evaluate("document.querySelector('.el-loading-mask').className='geetest_panel'")
        page.wait_for_function('events.notices.length===1')
        page.wait_for_timeout(850)
        assert page.evaluate('events.clicks===1 && events.notices.length===1')
        page.evaluate("document.querySelector('.geetest_panel').remove()")
        page.wait_for_function('events.clicks === 2')
        page.evaluate('advance(13000)')
        page.wait_for_function('events.clicks === 3')
        page.evaluate('advance(13000)')
        page.wait_for_timeout(1300)
        result = stored(page)['mastery-task']
        assert result['historyLaunchRetries'] == {'32:1': 2} and result['queue'][0]['rounds'] == 1
        assert page.evaluate('events.clicks') == 3 and len(loads) == 1
        page.evaluate('advance(61000)')
        page.wait_for_function("GM_getValue('mastery-task').paused")
        assert page.evaluate('events.notices.length === 2 && events.stops === 1')
        # F1: resuming after exhausted launch retries on history page must recover without incrementing rounds.
        page.get_by_role('alertdialog').get_by_role('button', name='继续自动处理').click()
        page.wait_for_function('events.clicks === 4')
        resumed = stored(page)['mastery-task']
        assert resumed['active'] and not resumed['paused'] and resumed['queue'][0]['rounds'] == 1
        assert not resumed.get('historyLaunchRetries') and not resumed.get('launchPending')
        # P2-02: clicking 继续任务 while active & waiting for launch must NOT bypass retry cooldown.
        page.locator(PANEL).get_by_role('button', name='继续任务', exact=True).click()
        page.wait_for_timeout(600)
        assert page.evaluate('events.clicks === 4')
    # P2-01: paused after launch failure, then mastery reaches target (100% >= 80%) -> resume finishes without relaunch.
    reached_task = {**active('exam'), 'active': False, 'paused': True, 'target': 80, 'examKey': None, 'examUrl': None,
                    'launchedAt': 1000, 'historyLaunchRetries': {'32:1': 2},
                    'queue': [dict(point='32', name='集合运算', rounds=1, high=50)]}
    with fixture(browser, HISTORY, html, task=reached_task, payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 100}}}) as (page, _, _):
        page.wait_for_function("JSON.parse(window.name)['mastery-task']?.paused === true")
        page.get_by_role('alertdialog').get_by_role('button', name='继续自动处理').click()
        page.wait_for_function("JSON.parse(window.name)['mastery-task']?.active === false && !JSON.parse(window.name)['mastery-task']?.paused")
        done = stored(page)['mastery-task']
        assert page.evaluate('events.clicks === 0') and done['results'][0]['high'] == 100 and not done.get('launchPending')
    # P2-03: disabled improve-btn must not transition to exam until enabled.
    disabled_btn = '<button class="improve-btn" disabled onclick="events.clicks++">去提升</button><script>' + fetch + '</script>'
    with fixture(browser, HISTORY, disabled_btn, task=active(), payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 50}}}) as (page, _, _):
        page.wait_for_function("JSON.parse(window.name)['mastery-task']?.phase === 'history'")
        page.wait_for_timeout(900)
        assert page.evaluate('events.clicks === 0') and stored(page)['mastery-task']['phase'] == 'history'
        page.evaluate("document.querySelector('.improve-btn').disabled = false")
        page.wait_for_function('events.clicks === 1')
        assert stored(page)['mastery-task']['phase'] == 'exam'
    # R1 & P2-01: reached target while waiting on history launch must finish even if button disappears or retries are exhausted.
    r1_html = button + f'<script>{fetch}</script>'
    with fixture(browser, HISTORY, r1_html, task=active(target=80),
                 payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 50}}}) as (page, _, _):
        page.wait_for_function('events.clicks === 1')
        # Remove the launch button and inject 100% before retry window: must still finish instead of timing out.
        page.evaluate("document.querySelector('.improve-btn')?.remove()")
        page.route('**' + MAXIMUM, lambda r: r.fulfill(json={'code': 200, 'data': {'masteryMax': 100}}))
        page.evaluate(f'fetch("{MAXIMUM}")')
        page.wait_for_function("JSON.parse(window.name)['mastery-task']?.active === false && !JSON.parse(window.name)['mastery-task']?.paused")
        done = stored(page)['mastery-task']
        assert page.evaluate('events.clicks === 1') and done['results'][0]['high'] == 100
    exhausted_task = {**active('exam', target=80), 'examKey': None, 'examUrl': None, 'launchedAt': 1000,
                      'historyLaunchRetries': {'32:1': 2},
                      'queue': [dict(point='32', name='集合运算', rounds=1, high=50)]}
    with fixture(browser, HISTORY, r1_html, task=exhausted_task,
                 payloads={MAXIMUM: {'code': 200, 'data': {'masteryMax': 100}}}) as (page, _, _):
        page.wait_for_function("JSON.parse(window.name)['mastery-task']?.active === false && !JSON.parse(window.name)['mastery-task']?.paused")
        done = stored(page)['mastery-task']
        assert page.evaluate('events.clicks === 0') and done['results'][0]['high'] == 100
    print('Launch: loading/CAPTCHA/disabled blocked, 2 retries, 1 round, bounded pause, resume/reached/disappeared/exhausted/cooldown guards passed.', flush=True)


def card(point, name, badge, high):
    return (f'<div class="item-content" id="knowledgeId-{point}"><span class="item-title">{name}</span>'
            f'<span class="tag">{badge}</span><div class="item-top-right"><b class="item-top-right-svg">{high}%</b>'
            '<span class="item-top-right-text">掌握度</span></div></div>')


def catalogs(browser):
    courses = [{'courseId': '101', 'classId': '202', 'courseName': '数据结构', 'courseCategory': '必修'},
               {'courseId': '102', 'classId': '203', 'courseName': '计算机网络', 'courseCategory': '选学'}]
    html = '<script>fetch("/course-list")</script><a href="/singleCourse/knowledgeStudy/103/204">其他</a>'
    with fixture(browser, HOST + '/myCourses', html, payloads={'/course-list': {'data': courses}}) as (page, panel, _):
        panel.locator('.task-settings summary').click()
        course = panel.locator('[name=course]')
        for choice, expected in [('required', '101:202'), ('elective', '102:203'), ('all', None)]:
            panel.locator('[name=courseFilter]').select_option(choice)
            assert course.locator('option').count() == (1 if expected else 3)
            if expected:
                assert course.input_value() == expected
            assert stored(page)['mastery-ai']['courseFilter'] == choice
        assert not page.evaluate('events.starts')

    cards = (card(31, '映射与函数', '必学', 80) + card(32, '集合运算', '必学', 72)
             + card(33, '树的遍历', '选学', 50) + card(34, '图的表示', '', 62))
    payload = {'data': {'courseThemeList': [{'subThemeList': [{'knowledgeList': [
        {'knowledgeId': '32', 'knowledgeName': '集合运算', 'masteryPercentage': 70},
        {'knowledgeId': '35', 'knowledgeName': '递归', 'masteryPercentage': 54, 'resourcesSyncType': 2},
    ]}]}]}}
    html = lambda path, _: (cards + '<script>fetch("/list-knowledge-theme")</script>' if path.startswith('/singleCourse')
                            else f'<script>fetch("{MAXIMUM}")</script>')
    with fixture(browser, COURSE, html, payloads={'/list-knowledge-theme': payload, MAXIMUM: {'code': 200, 'data': {'masteryMax': 85}}}) as (page, panel, _):
        panel.locator('.catalog-preview summary').click()
        panel.locator('.task-settings summary').click()
        target = panel.locator('[name=masteryTarget]')
        assert target.input_value() == '100' and panel.locator('[name=keepAlive]').is_checked()
        assert not panel.locator('[name=desktopNotify]').is_checked()
        target.fill('77')
        target.press('Tab')
        assert stored(page)['mastery-ai']['masteryTarget'] == 77
        assert panel.locator('.preset-chips button').all_text_contents() == ['60%', '70%', '80%', '90%', '95%', '100%']
        panel.locator('.preset-chips').get_by_text('80%', exact=True).click()
        assert stored(page)['mastery-ai']['masteryTarget'] == 80
        panel.locator('[name=courseFilter]').select_option('elective')
        plan = panel.locator('.plan-text').inner_text()
        assert '树的遍历' in plan and '递归' in plan and '集合运算' not in plan
        panel.locator('[name=courseFilter]').select_option('required')
        plan = panel.locator('.plan-text').inner_text()
        assert '集合运算' in plan and '映射与函数' not in plan and '树的遍历' not in plan and '图的表示' not in plan
        panel.locator('[name=keepAlive]').uncheck()
        panel.locator('.start-task').click()
        page.wait_for_url(HISTORY + '?**')
        page.wait_for_function("GM_getValue('mastery-task')?.active===false")
        task = stored(page)['mastery-task']
        assert task['courseFilter'] == 'required' and task['target'] == 80 and len(task['queue']) == 1
        assert task['results'][0]['high'] == 85 and not page.evaluate('events.starts')
        assert not panel.locator('.unresolved-results').text_content()
    # F2 + P2-04: card titles containing 必学/选修 (even with title-label class) without badge text must not fabricate category metadata.
    untagged = ('<div class="item-content" id="knowledgeId-31"><span class="item-title title-label">大学生必学安全规范</span>'
                '<div class="item-top-right"><b class="item-top-right-svg">70%</b><span class="item-top-right-text">掌握度</span></div></div>'
                + card(32, '普通知识点', '', 65))
    with fixture(browser, COURSE, untagged,
                 config={'courseFilter': 'required', 'masteryTarget': 80}) as (page, panel, _):
        panel.locator('.catalog-preview summary').click()
        plan = panel.locator('.plan-text').inner_text()
        assert '已保留全部' in plan and '普通知识点' in plan and '大学生必学安全规范' in plan
    # P2-05: real data-badge-text="必修" without child tag DOM must NOT be clobbered by empty DOM badgeText.
    dataset_cards = ('<div class="item-content" id="knowledgeId-31" data-badge-text="必修"><span class="item-title">核心概念</span>'
                     '<div class="item-top-right"><b class="item-top-right-svg">70%</b><span class="item-top-right-text">掌握度</span></div></div>'
                     + card(32, '拓展选学', '选学', 60))
    with fixture(browser, COURSE, dataset_cards,
                 config={'courseFilter': 'required', 'masteryTarget': 80}) as (page, panel, _):
        panel.locator('.catalog-preview summary').click()
        plan = panel.locator('.plan-text').inner_text()
        assert '核心概念' in plan and '拓展选学' not in plan and '跳过 1 个点' in plan
    with fixture(browser, COURSE, card(31, '未分类节点', '', 82),
                 config={'courseFilter': 'elective', 'masteryTarget': 80}) as (page, panel, _):
        assert '已保留全部' in panel.locator('.plan-text').text_content()
        panel.locator('.start-task').click()
        page.wait_for_function("GM_getValue('mastery-task')?.active===false")
        assert '均已达到 80%' in stored(page)['mastery-task']['message']
    # R3, R4, P2-02 & P3-01: badge inside <a>, opposing title-label ignored, empty anchor dataset safe, leading generic link name overridden by card title.
    hub_edge = (
        '<a href="/singleCourse/knowledgeStudy/101/202">继续学习</a>'
        '<div class="course-card"><a href="/singleCourse/knowledgeStudy/101/202">'
        '<span class="title-label">选修课导读</span><span class="badge">必修</span></a></div>'
        '<div class="course-card" data-badge-text="必修"><a data-badge-text="" href="/singleCourse/knowledgeStudy/102/203">'
        '<span class="course-title">课程 B</span></a></div>'
        '<div class="course-card"><a href="/singleCourse/knowledgeStudy/103/204">'
        '<span class="course-title">课程 C</span><span class="badge">选修</span></a></div>'
    )
    with fixture(browser, HOST + '/myCourses', hub_edge, config={'courseFilter': 'required'}) as (page, panel, _):
        vals = panel.locator('[name=course] option').evaluate_all('opts => opts.map(o => o.value)')
        texts = panel.locator('[name=course] option').all_text_contents()
        assert vals == ['101:202', '102:203'], vals
        assert texts[0].startswith('选修课导读') and '继续学习' not in texts[0], texts
    # P2-02: untagged courses whose title-label contains category keywords must NOT be falsely classified.
    hub_untagged = (
        '<div class="course-card"><a href="/singleCourse/knowledgeStudy/101/202"><span class="title-label">必修课导读</span></a></div>'
        '<div class="course-card"><a href="/singleCourse/knowledgeStudy/102/203"><span class="title-label">普通导论</span></a></div>'
    )
    with fixture(browser, HOST + '/myCourses', hub_untagged, config={'courseFilter': 'required'}) as (page, panel, _):
        vals = panel.locator('[name=course] option').evaluate_all('opts => opts.map(o => o.value)')
        assert vals == ['101:202', '102:203'], vals
    # P2-A: layout containers like .title-row/.course-heading must NOT exclude sibling explicit .tag/.badge, verified on actual task queue & entry URL.
    title_row_cards = (
        '<div class="item-content" id="knowledgeId-31"><div class="title-row"><span class="item-title">知识点 A</span><span class="tag">必学</span></div>'
        '<div class="item-top-right"><b class="item-top-right-svg">60%</b><span class="item-top-right-text">掌握度</span></div></div>'
        '<div class="item-content" id="knowledgeId-32"><div class="title-row"><span class="item-title">知识点 B</span><span class="tag">选学</span></div>'
        '<div class="item-top-right"><b class="item-top-right-svg">70%</b><span class="item-top-right-text">掌握度</span></div></div>'
    )
    with fixture(browser, COURSE, lambda path, _: title_row_cards if path.startswith('/singleCourse') else '<div id="ok"></div>',
                 config={'courseFilter': 'required', 'masteryTarget': 80}) as (page, panel, _):
        panel.locator('.start-task').click()
        page.wait_for_url('**/masteryHistory/101/202/31*')
        assert [item['point'] for item in stored(page)['mastery-task']['queue']] == ['31']
    # Inline title markup is not a separate category. With no real labels both points must survive.
    inline_cards = (card(31, '<span class="tag">大学生必学安全规范</span>', '', 45)
                    + card(32, '<span class="stage">选修课导读</span>', '', 70))
    with fixture(browser, COURSE, lambda path, _: inline_cards if path.startswith('/singleCourse') else '<div></div>',
                 config={'courseFilter': 'required', 'masteryTarget': 80}) as (page, panel, _):
        assert '已保留全部' in panel.locator('.plan-text').text_content()
        panel.locator('.start-task').click()
        page.wait_for_url('**/masteryHistory/101/202/32*')
        assert [item['point'] for item in stored(page)['mastery-task']['queue']] == ['32', '31']
    wrapped_titles = (
        '<div class="course-card"><div class="label"><a href="/singleCourse/knowledgeStudy/101/202">必修课导读</a></div></div>'
        '<div class="course-card"><a href="/singleCourse/knowledgeStudy/102/203">'
        '<span class="title-label"><span class="label">选修课导读</span></span></a></div>'
    )
    with fixture(browser, HOST + '/myCourses', wrapped_titles, config={'courseFilter': 'required'}) as (page, panel, _):
        assert panel.locator('[name=course] option').count() == 2
    # P2-B: cross-link category aggregation must be DOM-order-independent (dataset > badge/tag > label; same-rank conflict -> unclassified).
    link_label = '<div class="course-card"><a href="/singleCourse/knowledgeStudy/101/202">课程 A</a><span class="label">选修</span></div>'
    link_data = '<div class="course-card"><a href="/singleCourse/knowledgeStudy/101/202" data-is-required="1">课程 A</a></div>'
    link_other = '<div class="course-card"><a href="/singleCourse/knowledgeStudy/103/204">课程 C</a><span class="badge">选修</span></div>'
    for html_variant in (link_label + link_data + link_other, link_data + link_label + link_other):
        with fixture(browser, HOST + '/myCourses', html_variant, config={'courseFilter': 'required'}) as (page, panel, _):
            vals = panel.locator('[name=course] option').evaluate_all('opts => opts.map(o => o.value)')
            assert vals == ['101:202'], vals
    badge_req = '<div class="course-card"><a href="/singleCourse/knowledgeStudy/101/202">课程 A</a><span class="badge">必修</span></div>'
    badge_ele = '<div class="course-card"><a href="/singleCourse/knowledgeStudy/101/202">课程 A</a><span class="badge">选修</span></div>'
    for html_variant in (badge_req + badge_ele + link_other, badge_ele + badge_req + link_other):
        with fixture(browser, HOST + '/myCourses', html_variant, config={'courseFilter': 'required'}) as (page, panel, _):
            vals = panel.locator('[name=course] option').evaluate_all('opts => opts.map(o => o.value)')
            assert vals == [], vals
    print('Filter: hub, mixed API/DOM, title-row/title-label safe, order-independent ranked category aggregation, custom 77, preset 80, queue snapshot and score passed.', flush=True)


def interface(browser):
    # P3-03: unrelated id="ocs-notes" must NOT trigger false OCS banner.
    with fixture(browser, HOST + '/myCourses', '<div id="ocs-notes">普通笔记</div>') as (page, panel, _):
        assert panel.locator('.ocs-banner').is_hidden()
    html = '<aside id="ocs-panel">独立脚本</aside>'
    with fixture(browser, HOST + '/myCourses', html) as (page, panel, _):
        assert panel.locator('.ocs-banner').is_visible()
        panel.locator('.copy-ocs').click()
        assert page.evaluate('events.copied.split("\\n")') == [HOST + '/' + path + '/*' for path in
            ('masteryHistory', 'examPreview', 'point')] + ['https://studentexamcomh5.zhihuishu.com/studentReviewTestOrExam/*']
        panel.locator('.ignore-ocs').click()
        assert panel.locator('.ocs-banner').is_hidden() and page.locator('#ocs-panel').inner_text() == '独立脚本'
        panel.locator('.settings summary').click()
        get_key = panel.locator('a.get-key')
        assert get_key.is_visible() and get_key.get_attribute('href') == 'https://platform.deepseek.com/api_keys'
        assert get_key.get_attribute('target') == '_blank' and get_key.get_attribute('rel') == 'noopener noreferrer'
        # v2.7.0: DeepSeek official mode also supports fetching models directly.
        button = panel.locator('.fetch-models')
        assert button.is_visible()
        button.click()
        models = panel.locator('#zhs-model-list option')
        assert models.all_text_contents() == ['alpha', 'zeta']
        assert page.evaluate('events.requests[0]') == dict(url='https://api.deepseek.com/models',
            method='GET', redirect='error', channel='browser', credentials='omit', auth='Bearer fixture-only')
        # E-gate: real pointer click on a.get-key opens a new tab to the platform key console without navigating the course tab or leaking opener.
        page.context.route('https://platform.deepseek.com/api_keys',
                           lambda r: r.fulfill(body='<title>DeepSeek Keys</title>', content_type='text/html'))
        with page.context.expect_page() as popup_info:
            get_key.click()
        popup = popup_info.value
        popup.wait_for_load_state('domcontentloaded')
        assert popup.url == 'https://platform.deepseek.com/api_keys' and popup.evaluate('window.opener === null')
        assert page.url == HOST + '/myCourses'
        popup.close()
        page.context.unroute('https://platform.deepseek.com/api_keys')
        panel.locator('[name=provider]').select_option('custom')
        presets = panel.locator('[name=apiPreset]')
        assert presets.locator('option').count() == 11
        assert get_key.is_hidden()
        for preset_key, expected_url, expected_key_url in [
            ('deepseek', 'https://api.deepseek.com/v1', 'https://platform.deepseek.com/api_keys'),
            ('siliconflow', 'https://api.siliconflow.cn/v1', 'https://cloud.siliconflow.cn/account/ak'),
            ('dashscope', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'https://bailian.console.aliyun.com/'),
            ('glm', 'https://open.bigmodel.cn/api/paas/v4', 'https://bigmodel.cn/usercenter/proj-mgmt/apikeys'),
            ('moonshot', 'https://api.moonshot.cn/v1', 'https://platform.moonshot.cn/console/api-keys'),
            ('volcengine', 'https://ark.cn-beijing.volces.com/api/v3', 'https://console.volcengine.com/ark/region:ark+cn-beijing/apiKey'),
            ('hunyuan', 'https://api.hunyuan.cloud.tencent.com/v1', 'https://console.cloud.tencent.com/hunyuan/api-key'),
            ('qianfan', 'https://qianfan.baidubce.com/v2', 'https://console.bce.baidu.com/iam/#/iam/apikey/list'),
        ]:
            presets.select_option(preset_key)
            assert panel.locator('[name=baseUrl]').input_value() == expected_url
            assert panel.locator('[name=model]').input_value()
            if preset_key == 'deepseek':
                assert panel.locator('[name=model]').input_value() == 'deepseek-flash'
            assert get_key.is_visible() and get_key.get_attribute('href') == expected_key_url
        panel.locator('[name=baseUrl]').fill('https://api.deepseek.com/')
        assert presets.input_value() == 'deepseek' and get_key.is_visible()
        panel.locator('[name=baseUrl]').fill('https://relay.invalid/v1')
        assert presets.input_value() == '' and get_key.is_hidden()
        presets.select_option('openai')
        assert panel.locator('[name=baseUrl]').input_value() == 'https://api.openai.com/v1'
        assert get_key.is_visible() and get_key.get_attribute('href') == 'https://platform.openai.com/api-keys'
        assert panel.locator('[name=model]').input_value()
        assert len(page.evaluate('events.requests')) == 1
        panel.locator('[name=key]').fill('fixture-new')
        button.click()
        assert models.all_text_contents() == ['alpha', 'zeta']
        assert '2 个模型' in panel.locator('.settings .api-status').inner_text()
        assert page.evaluate('events.requests[1]') == dict(url='https://api.openai.com/v1/models',
            method='GET', redirect='error', channel='browser', credentials='omit', auth='Bearer fixture-new')
        page.evaluate('window.delayModels = true')
        button.click()
        presets.select_option('ollama')
        assert get_key.is_hidden()
        page.evaluate('window.delayModels=false;window.blockModels=true;finishModels()')
        assert models.count() == 0 and not panel.locator('[name=key]').input_value()
        button.click()
        assert models.all_text_contents() == ['local:8b']
        requests = page.evaluate('events.requests')
        assert len(requests) == 5 and all('auth' not in r for r in requests[-2:])
        assert requests[-1] == dict(url='http://127.0.0.1:11434/v1/models', method='GET', redirect='error',
                                    channel='gm', anonymous=True)
        assert 'fixture-new' not in page.evaluate('window.name')
        # F4: saving settings with same endpoint and key keeps fetched model list intact; loopback Ollama works without an API key.
        panel.locator('[name=model]').fill('local:8b')
        panel.get_by_role('button', name='保存设置', exact=True).click()
        assert '请为此接口填写对应的 API Key' not in panel.locator('.status').inner_text()
        assert models.all_text_contents() == ['local:8b']
        # Switching only model name (same saved endpoint & key) preserves datalist.
        panel.locator('[name=model]').fill('local:14b')
        panel.get_by_role('button', name='保存设置', exact=True).click()
        assert models.all_text_contents() == ['local:8b']
        # F1 & v2.7.0: 保存并测试 saves draft model and runs connection test in one click without an API key on loopback Ollama.
        ollama_auth = []
        ollama_models = []
        def ollama_chat(r):
            headers = {'Access-Control-Allow-Origin': HOST, 'Access-Control-Allow-Headers': 'content-type', 'Access-Control-Allow-Methods': 'POST'}
            if r.request.method == 'OPTIONS':
                return r.fulfill(status=204, headers=headers)
            ollama_auth.append(r.request.headers.get('authorization'))
            ollama_models.append(json.loads(r.request.post_data)['model'])
            return r.fulfill(headers=headers, json={'choices': [{'message': {'content': 'OK'}}]})
        page.context.route('http://127.0.0.1:11434/v1/chat/completions', ollama_chat)
        panel.locator('[name=model]').fill('local:32b')
        panel.get_by_role('button', name='保存并测试', exact=True).click()
        page.wait_for_function("JSON.parse(window.name)['mastery-api-check']?.ok === true")
        assert '连接已通过' in panel.locator('.settings .api-status').inner_text() and ollama_auth == [None] and ollama_models == ['local:32b']
        assert stored(page)['mastery-ai']['model'] == 'local:32b'
        page.context.unroute('http://127.0.0.1:11434/v1/chat/completions')
        # v2.7.0: anti-risk pacing selector persists via savePolicy.
        panel.locator('.task-settings summary').click()
        panel.locator('[name=pacing]').select_option('steady')
        assert stored(page)['mastery-ai']['pacing'] == 'steady'
    print('API: all-provider fetchModels, ten presets, live API-key jump, one-click save&test, keyless Ollama, pacing and OCS passed.', flush=True)


def previews(browser):
    ASSETS.mkdir(parents=True, exist_ok=True)
    cards = (card(31, '线性表与顺序存储', '必学', 96) + card(32, '树的层序遍历', '必学', 84)
             + card(33, '哈希表与冲突处理', '必学', 76) + card(34, '图的深度优先搜索', '必学', 62)
             + card(35, '最短路径算法', '选学', 72))
    with fixture(browser, COURSE, cards, config={'masteryTarget': 90, 'courseFilter': 'required'},
                 csp="default-src 'none'; style-src 'unsafe-inline'; worker-src 'none'") as (page, panel, _):
        panel.locator('.catalog-preview summary').click()
        panel.screenshot(path=ASSETS / 'preview-panel.png')
        panel.locator('.catalog-preview summary').click()
        panel.locator('.settings summary').click()
        panel.locator('[name=provider]').select_option('custom')
        panel.locator('[name=apiPreset]').select_option('siliconflow')
        panel.locator('.task-settings summary').click()
        assert not panel.locator('[name=key]').input_value() and 'fixture' not in panel.inner_text()
        assert panel.locator('.content').evaluate('n=>n.scrollHeight<=n.clientHeight')
        panel.screenshot(path=ASSETS / 'preview-settings.png')
        for width in (1280, 430, 390, 360, 320):
            page.set_viewport_size({'width': width, 'height': 650})
            chip = panel.locator('.preset-chips button').first
            chip.focus()
            page.keyboard.press('Tab')
            assert panel.locator('.preset-chips button').nth(1).evaluate('n=>n.matches(":focus-visible")')
            dimensions = panel.evaluate("""panel=>{
              const root=panel.shadowRoot, content=root.querySelector('.content'), box=panel.getBoundingClientRect();
              const chips=[...root.querySelectorAll('.preset-chips button')].map(n=>n.getBoundingClientRect());
              const keyInput=root.querySelector('input[name=key]').getBoundingClientRect();
              const keyBtn=root.querySelector('a.get-key');
              const keyRect=keyBtn.getBoundingClientRect();
              const keyOk=keyRect.width>0 && keyRect.height>=(window.innerWidth<=440?44:34)
                && keyBtn.scrollWidth<=keyBtn.clientWidth+1 && keyRect.left>=keyInput.right && keyRect.right<=box.right;
              return [content.scrollWidth,content.clientWidth,box.x,box.right,box.y,box.bottom,
                chips.every((a,i)=>a.width>0 && chips.slice(i+1).every(b=>b.left>=a.right||b.top>=a.bottom)), keyOk];
            }""")
            scroll, client, left, right, top, bottom, separated, key_ok = dimensions
            assert scroll <= client and left >= 0 and right <= width and top >= 0 and bottom <= 650 and separated and key_ok, dimensions
            print(f'Viewport {width}x650: scroll/client={scroll}/{client}, panel={left},{top}..{right},{bottom}', flush=True)
        assert page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches && !events.requests.length")


if __name__ == '__main__':
    with sync_playwright() as p, p.chromium.launch(channel='msedge', headless=True) as browser:
        history_cases(browser)
        catalogs(browser)
        interface(browser)
        previews(browser)
    print('v2.6.0 offline regressions and anonymized previews passed.')
