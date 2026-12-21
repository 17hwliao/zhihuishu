const assert = require('node:assert/strict');
const { safeUrl, redact, route, discoverCourses, fillValues, exactIndices, parsePlatformJSON, catalogPoints, cardCatalog, normalizeAPIKey, apiFailure, questionSignature, resolveAIEndpoint, chatPayload } = require('../zhihuishu-mastery.user.js');

const secret = 'arbitrary-provider-credential';
const sanitized = JSON.stringify(redact({
  apiKey: secret, nested: { Authorization: 'Bearer hidden', note: `value ${secret} token=hidden sk-hidden` },
  url: 'https://user:password@example.com/path?token=hidden&classId=200001#secret',
}, [secret]));
assert(!sanitized.includes(secret));
assert(!sanitized.includes('hidden'));
assert(!sanitized.includes('user:password'));
assert(sanitized.includes('classId=200001'));
assert.equal(safeUrl('javascript:alert(1)'), '[javascript:]');
assert.equal(route('https://ai-smart-course-student-pro.zhihuishu.com/#/learnPage/1000000000000000001/31/200001').point, '31');
assert.equal(route('https://ai-smart-course-student-pro.zhihuishu.com/singleCourse/masteryAnalysis/1000000000000000001/200001').kind, 'course-entry');
assert.deepEqual(discoverCourses({ data: [{ courseId: '1000000000000000001', classId: '200001', courseName: 'course' }] }),
  [{ course: '1000000000000000001', cls: '200001', name: 'course' }]);
assert.equal(discoverCourses({ courseId: Number.MAX_SAFE_INTEGER + 1, classId: 2 }).length, 0);
assert.equal(discoverCourses({ courseId: '1', classId: '2', newFlag: false, courseType: 0 }).length, 0);
assert.equal(discoverCourses({ courseId: '1', classId: '2', newFlag: true, courseType: 9 }).length, 0);
assert.deepEqual(fillValues(['int x=2;'], 1), ['int x=2;']);
assert.deepEqual(exactIndices(['B content', 'A content'], ['A content'], false), [1]);
const exact = parsePlatformJSON('{"id":9223372036854775807,"negative":-9223372036854775807,"safe":9007199254740991,"float":1.5,"exp":1e3,"text":"9223372036854775807","escaped":"quote \\" 9223372036854775807"}');
assert.equal(exact.id, '9223372036854775807');
assert.equal(exact.negative, '-9223372036854775807');
assert.equal(exact.safe, Number.MAX_SAFE_INTEGER);
assert.equal(exact.float, 1.5);
assert.equal(exact.exp, 1000);
assert.equal(exact.escaped, 'quote " 9223372036854775807');
const catalog = { courseThemeList: [{ subThemeList: [{ knowledgeList: [
  { knowledgeId: '29', knowledgeName: 'exempt', masteryPercentage: null },
  { knowledgeId: exact.id, knowledgeName: 'graded', masteryPercentage: 96 },
] }] }] };
const checks = [];
const points = catalogPoints(catalog, entry => checks.push(entry));
assert.equal(points.length, 1);
assert.equal(points[0].point, exact.id);
assert.equal(checks[0].status, 'exempt');
const missing = { courseThemeList: [{ subThemeList: [{ knowledgeList: [{ knowledgeId: '30' }] }] }] };
assert.throws(() => catalogPoints(missing), /mastery-field-missing/);
const cards = cardCatalog([
  { point: '1', name: 'partial', hasMastery: true, masteryText: '96%', masteryLabel: true },
  { point: '2', name: 'full', hasMastery: true, masteryText: '100%', masteryLabel: true },
  { point: '3', name: 'ungraded', hasMastery: false },
  { point: '4', name: 'loading', hasMastery: true, masteryText: '--%', masteryLabel: true },
]);
assert.equal(cards.points.length, 2);
assert.equal(cards.points.filter(point => point.high < 100).length, 1);
assert.deepEqual(cards.excluded, ['3']);
assert.equal(cards.problems[0].reason, 'card-mastery-unreadable');
assert.equal(normalizeAPIKey('  "Bearer sk-fixture"  '), 'sk-fixture');
assert.equal(normalizeAPIKey("Bearer 'sk-fixture'"), 'sk-fixture');
assert.throws(() => normalizeAPIKey('sk-one\ntwo'), /不可见字符/);
assert(apiFailure(401).includes('鉴权未通过'));
assert(apiFailure(402).includes('余额不足'));
const question = { id: '123', content: '<p>Question</p>', questionTypeName: '多选题', optionVos: [{ id: '1', content: 'A' }] };
assert.equal(questionSignature(question), questionSignature({ ...question, userAnswerVo: [{ answer: '1' }] }));
assert.notEqual(questionSignature(question), questionSignature({ ...question, content: '<p>Different</p>' }));
assert.notEqual(questionSignature(question), questionSignature({ ...question, optionVos: [{ id: '1', content: 'B' }] }));
assert.equal(resolveAIEndpoint('deepseek'), 'https://api.deepseek.com/chat/completions');
assert.equal(resolveAIEndpoint('custom', 'https://relay.example'), 'https://relay.example/v1/chat/completions');
assert.equal(resolveAIEndpoint('custom', 'https://relay.example/v1/'), 'https://relay.example/v1/chat/completions');
assert.equal(resolveAIEndpoint('custom', 'https://relay.example/api/v1/chat/completions/'), 'https://relay.example/api/v1/chat/completions');
assert.equal(resolveAIEndpoint('custom', 'http://127.0.0.1:11434/v1'), 'http://127.0.0.1:11434/v1/chat/completions');
assert.throws(() => resolveAIEndpoint('custom', 'https://user:pass@relay.example/v1'));
assert.throws(() => resolveAIEndpoint('custom', 'https://relay.example/v1?api_key=hidden'));
assert.throws(() => resolveAIEndpoint('custom', 'javascript:alert(1)'));
assert.throws(() => resolveAIEndpoint('custom', 'http://relay.example/v1'));
assert.deepEqual(chatPayload({provider:'custom',model:'vendor/model'},[{role:'user',content:'q'}],2048),
  {model:'vendor/model',messages:[{role:'user',content:'q'}],max_tokens:2048});
assert.deepEqual(chatPayload({provider:'custom',model:'vendor/model',tokenParameter:'max_completion_tokens'},[],512),
  {model:'vendor/model',messages:[],max_completion_tokens:512});
assert.deepEqual(chatPayload({provider:'deepseek',model:'deepseek-flash'},[],16).thinking,{type:'disabled'});
console.log('Helper checks passed: credential removal, safe URLs, hash routes, course IDs, exact choices and fill punctuation.');

const {masteryUrl, compatibleTokenParameter} = require('../zhihuishu-mastery.user.js');
const masteryLink = new URL(masteryUrl({course:'1001',cls:'2001',point:'31',name:'临时 + Java / 试题'}));
assert.equal(JSON.parse(decodeURIComponent(atob(masteryLink.searchParams.get('nodeName')))), '临时 + Java / 试题');
assert.equal(masteryLink.pathname, '/masteryHistory/1001/2001/31');
const unsupported = JSON.stringify({error:{message:'Unsupported max_tokens. Use max_completion_tokens instead.'}});
assert.equal(compatibleTokenParameter(400,unsupported,'max_tokens'),'max_completion_tokens');
assert.equal(compatibleTokenParameter(422,JSON.stringify({error:{message:'max_completion_tokens not supported; use max_tokens instead'}}),'max_completion_tokens'),'max_tokens');
for (const status of [401,403,429,500]) assert.equal(compatibleTokenParameter(status,unsupported,'max_tokens'),null);
assert.equal(compatibleTokenParameter(400,JSON.stringify({error:{message:'Insufficient quota'}}),'max_tokens'),null);
assert.equal(compatibleTokenParameter(400,JSON.stringify({error:{message:'max_tokens and max_completion_tokens are valid'}}),'max_tokens'),null);
console.log('Native mastery name encoding and bounded protocol adaptation contracts passed.');

const { normalizeMasteryTarget, detectStudyCategory, normalizeCourseFilter, matchesCourseFilter,
  filterByStudyCategory, resolveModelsEndpoint, parseModelsResponse, routeIdentity,
  normalizePacing, pacingDelayMs } = require('../zhihuishu-mastery.user.js');
for (const value of [undefined, null, false, true, [], {}, '', '2.5', 101, -1, 0, NaN, '1e1', '0x50'])
  assert.equal(normalizeMasteryTarget(value), 100);
for (const value of [1, 60, '75', 80, 90, '95', 100]) assert.equal(normalizeMasteryTarget(value), +value);
assert.equal(normalizeMasteryTarget('bad', 77), 77);
assert.equal(normalizeCourseFilter('other'), 'all');
for (const field of ['isRequired', 'mustLearn', 'isMust']) {
  for (const value of [true, 1, '1']) assert.equal(detectStudyCategory({ [field]: value, resourcesSyncType: 2 }), 'required');
  for (const value of [false, 0, '0']) assert.equal(detectStudyCategory({ [field]: value, studyType: 'must' }), 'elective');
}
for (const field of ['studyCategory', 'studyType', 'learnType', 'requiredType']) {
  for (const value of ['must', 'required', 'COMPULSORY']) assert.equal(detectStudyCategory({ [field]: value }), 'required');
  for (const value of ['optional', 'elective']) assert.equal(detectStudyCategory({ [field]: value }), 'elective');
}
assert.equal(detectStudyCategory({ resourcesSyncType: '1', learnType: 'optional' }), 'required');
assert.equal(detectStudyCategory({ resourcesSyncType: 2 }), 'elective');
assert.equal(detectStudyCategory('选修课'), 'elective');
assert.equal(detectStudyCategory({ courseAttribute: '必修' }), 'required');
assert.equal(detectStudyCategory({ labelList: [{ labelName: '选学' }] }), 'elective');
assert.equal(detectStudyCategory('必学 / 选学'), null);
assert.equal(detectStudyCategory({ courseType: 1, labelList: [1, 2] }), null);
const required = { studyCategory: 'required' }, elective = { studyCategory: 'elective' }, unmarked = {};
assert(matchesCourseFilter(required, 'required'));
assert(!matchesCourseFilter(elective, 'required'));
assert.deepEqual(filterByStudyCategory([unmarked], 'required'), { matched: [unmarked], skipped: [], hasCategoryMeta: false });
assert.deepEqual(filterByStudyCategory([required, elective, unmarked], 'elective'),
  { matched: [elective], skipped: [required, unmarked], hasCategoryMeta: true });
assert.equal(filterByStudyCategory([required, unmarked], 'all').matched.length, 2);
assert.equal(discoverCourses({courseId: 1, classId: 2, courseCategory: '必修课'})[0].studyCategory, 'required');
assert(!('studyCategory' in points[0]) && !('studyCategory' in cards.points[0]));
assert.equal(cardCatalog([{point:'1', name:'A', masteryText:'80%', masteryLabel:true, hasMastery:true, isMust:0}]).points[0].studyCategory, 'elective');
assert.equal(resolveModelsEndpoint('deepseek'), 'https://api.deepseek.com/models');
assert.equal(resolveModelsEndpoint('custom', 'https://proxy.invalid/v4/chat/completions/'), 'https://proxy.invalid/v4/models');
assert.equal(resolveModelsEndpoint('custom', 'http://127.0.0.1:11434/v1'), 'http://127.0.0.1:11434/v1/models');
assert.throws(() => resolveModelsEndpoint('custom', 'http://remote.invalid'));
assert.deepEqual(parseModelsResponse({data:[{id:'z:7b'}, {id:'a/b'}, 'a/b', null, '隐藏', 'a b', 'z'.repeat(201)]}), ['a/b','z:7b']);
assert.equal(parseModelsResponse(Array.from({length:210}, (_, i) => 'model-' + i)).length, 200);
assert.deepEqual(parseModelsResponse({error:'bad'}), []);
const historyBase = 'https://ai-smart-course-student-pro.zhihuishu.com/masteryHistory/101/202/32';
assert.equal(routeIdentity(historyBase + '?changed=1#extra'), 'history:101:202:32');
assert.notEqual(routeIdentity(historyBase), routeIdentity(historyBase + '1'));
const examBase = 'https://studentexamcomh5.zhihuishu.com/studentReviewTestOrExam/17/1/1/101/n?pointId=32&classId=202&examPaperId=801&point=';
assert.equal(routeIdentity(examBase + '1'), 'exam:101:202:32:801:17');
assert.equal(routeIdentity(examBase + '0'), null);
assert.equal(routeIdentity('malformed'), null);
assert.equal(normalizePacing(undefined), 'standard');
assert.equal(normalizePacing('fast'), 'standard');
assert.equal(normalizePacing('steady'), 'steady');
assert.equal(pacingDelayMs('standard', () => 0.9), 0);
assert.equal(pacingDelayMs('steady', () => 0), 1200);
assert.equal(pacingDelayMs('steady', () => 0.5), 2000);
assert.equal(pacingDelayMs('steady', () => 1), 2800);
assert.equal(pacingDelayMs('steady', () => -5), 1200);
assert.equal(pacingDelayMs('steady', () => 9), 2800);
assert.equal(pacingDelayMs('steady', () => NaN), 2000);
console.log('v2.7.0 helpers passed: target, categories, filters, models, pacing and route identities.');
