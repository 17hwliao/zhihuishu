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
    print('Launch: loading and CAPTCHA blocked, 2 retries, 1 round, bounded pause and notifications passed.', flush=True)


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
    with fixture(browser, COURSE, card(31, '未分类节点', '', 82),
                 config={'courseFilter': 'elective', 'masteryTarget': 80}) as (page, panel, _):
        assert '已保留全部' in panel.locator('.plan-text').text_content()
        panel.locator('.start-task').click()
        page.wait_for_function("GM_getValue('mastery-task')?.active===false")
        assert '均已达到 80%' in stored(page)['mastery-task']['message']
    print('Filter: hub, mixed API/DOM, unknown fallback, custom 77, preset 80, queue snapshot and score passed.', flush=True)


def interface(browser):
    html = '<aside id="ocs-panel">独立脚本</aside>'
    with fixture(browser, HOST + '/myCourses', html) as (page, panel, _):
        assert panel.locator('.ocs-banner').is_visible()
        panel.locator('.copy-ocs').click()
        assert page.evaluate('events.copied.split("\\n")') == [HOST + '/' + path + '/*' for path in
            ('masteryHistory', 'examPreview', 'point')] + ['https://studentexamcomh5.zhihuishu.com/studentReviewTestOrExam/*']
        panel.locator('.ignore-ocs').click()
        assert panel.locator('.ocs-banner').is_hidden() and page.locator('#ocs-panel').inner_text() == '独立脚本'
        panel.locator('.settings summary').click()
        panel.locator('[name=provider]').select_option('custom')
        presets = panel.locator('[name=apiPreset]')
        assert presets.locator('option').count() == 7
        presets.select_option('openai')
        assert panel.locator('[name=baseUrl]').input_value() == 'https://api.openai.com/v1'
        assert panel.locator('[name=model]').input_value()
        assert not page.evaluate('events.requests')
        panel.locator('[name=key]').fill('fixture-new')
        button = panel.locator('.fetch-models')
        button.click()
        models = panel.locator('#zhs-model-list option')
        assert models.all_text_contents() == ['alpha', 'zeta']
        assert '2 个模型' in panel.locator('.settings .api-status').inner_text()
        assert page.evaluate('events.requests[0]') == dict(url='https://api.openai.com/v1/models',
            method='GET', redirect='error', channel='browser', credentials='omit', auth='Bearer fixture-new')
        page.evaluate('window.delayModels = true')
        button.click()
        presets.select_option('ollama')
        page.evaluate('window.delayModels=false;window.blockModels=true;finishModels()')
        assert models.count() == 0 and not panel.locator('[name=key]').input_value()
        button.click()
        assert models.all_text_contents() == ['local:8b']
        requests = page.evaluate('events.requests')
        assert len(requests) == 4 and all('auth' not in r for r in requests[-2:])
        assert requests[-1] == dict(url='http://127.0.0.1:11434/v1/models', method='GET', redirect='error',
                                    channel='gm', anonymous=True)
        assert 'fixture-new' not in page.evaluate('window.name')
    print('API: six presets, explicit GET, stale rejection, endpoint isolation, GM fallback and OCS copy passed.', flush=True)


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
              return [content.scrollWidth,content.clientWidth,box.x,box.right,box.y,box.bottom,
                chips.every((a,i)=>a.width>0 && chips.slice(i+1).every(b=>b.left>=a.right||b.top>=a.bottom))];
            }""")
            scroll, client, left, right, top, bottom, separated = dimensions
            assert scroll <= client and left >= 0 and right <= width and top >= 0 and bottom <= 650 and separated, dimensions
            print(f'Viewport {width}x650: scroll/client={scroll}/{client}, panel={left},{top}..{right},{bottom}', flush=True)
        assert page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches && !events.requests.length")


if __name__ == '__main__':
    with sync_playwright() as p, p.chromium.launch(channel='msedge', headless=True) as browser:
        history_cases(browser)
        catalogs(browser)
        interface(browser)
        previews(browser)
    print('v2.6.0 offline regressions and anonymized previews passed.')
