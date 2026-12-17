import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const app = await readFile(new URL('../src/live_coder_web/app.js', import.meta.url), 'utf8');
const html = await readFile(new URL('../src/live_coder_web/index.html', import.meta.url), 'utf8');
const css = await readFile(new URL('../src/live_coder_web/style.css', import.meta.url), 'utf8');

const helperStart = app.indexOf('function rangesOf');
const treeStart = app.indexOf('function renderTree', helperStart);
const setStart = app.indexOf('function setField', treeStart);
const byteStart = app.indexOf('function byteSelections', setStart);
const renderStart = app.indexOf('function renderBytes', byteStart);
assert(helperStart >= 0 && treeStart > helperStart && setStart > treeStart && byteStart > setStart && renderStart > byteStart,
  'range, selection, and byte mapping helpers are present');

const baseCode = app.slice(helperStart, treeStart);
const selectionCode = `${app.slice(setStart, byteStart)}${app.slice(byteStart, renderStart)}`;
const sandbox = {
  module: { exports: {} },
  document: {},
  pathColors: new Map(),
  nextColor: 0,
  fieldRanges: (session, field) => session.rangeByPath?.get(field.path) || sandbox.module.exports?.rangesOf?.(field),
  renderTree() {}, renderBytes() {}, syncDiffLinks() {},
};
vm.runInNewContext(
  `${baseCode}\n${selectionCode}\nmodule.exports = { rangesOf, displayRanges, editMetadata, bytesOf, updateFromResult, selectedFields, fieldColor, setField, byteSelections };`,
  sandbox,
);
const { rangesOf, displayRanges, editMetadata, bytesOf, updateFromResult, selectedFields, fieldColor, setField, byteSelections } = sandbox.module.exports;

assert.equal(displayRanges({ start: 0, end: 0 }), '0 bits @ 0', 'zero-bit values have a readable edit range');
assert.equal(displayRanges({ ranges: [[0, 2], [4, 7]] }), `0\u20132, 4\u20137`, 'segmented fields retain every range');
assert.equal(displayRanges({ ranges: [[-1, 2], [3, 3]] }), '0 bits @ 3', 'invalid ranges are omitted while empty ranges remain visible');
assert.equal(displayRanges(null), '\u2014', 'missing ranges use a clear placeholder');
for (const kind of ['enum', 'integer', 'boolean', 'choice', 'bits', 'octets', 'text']) {
  assert.equal(editMetadata({ edit: { kind, current: 'x' } }).kind, kind, `${kind} schema metadata is editable`);
}
assert.equal(editMetadata({ edit: { kind: 'sequence' } }), null, 'unsupported schema nodes stay read-only');
assert.deepEqual(JSON.parse(JSON.stringify(bytesOf('0x0102'))), [1, 2], 'edited and decoded hex feeds the wire view');

const updateCalls = [];
Object.assign(sandbox, {
  status(session, kind, text) { updateCalls.push(['status', session.name, kind, text]); },
  renderSession(session) { updateCalls.push(['render', session.name]); },
  refreshFieldDiff() { updateCalls.push(['diff']); },
});
function resultSession(mode) {
  return {
    mode, name: mode, selected: new Set(), result: {}, meta: {}, copy: {}, download: {},
    cPanel: {}, cOutput: {}, copyC: {}, latest: null,
  };
}
const encodeSession = resultSession('encode');
const snapshot = { release: 'r19', module: 'InformationElements', type: 'NumberOfTransportBlocks', input: 'large : 512' };
updateFromResult(encodeSession, {
  hex: 'fdc0', text: 'large : 512', bits: 11, bytes: 2, c: 'static const uint8_t bytes[] = { };',
  module: snapshot.module, type: snapshot.type, schema_release: snapshot.release, fields: [{ path: 'root', value: 'large' }],
}, snapshot);
assert.equal(encodeSession.result.textContent, 'fdc0', 'field edits refresh the encoded wire display');
assert.equal(encodeSession.latest.bytesData.length, 2, 'field edits refresh byte data');
assert.equal(encodeSession.cPanel.hidden, false, 'field edits refresh the C output too');
assert.equal(encodeSession.copy.disabled, false);
assert.equal(encodeSession.download.disabled, false);
const decodeSession = resultSession('decode');
updateFromResult(decodeSession, {
  hex: 'fdc0', text: 'value InformationElements.NumberOfTransportBlocks ::= large : 512', bits: 11,
  bytes: 2, module: snapshot.module, type: snapshot.type, schema_release: snapshot.release, fields: [],
}, { ...snapshot, mode: 'decode', input: 'fdc0' });
assert.match(decodeSession.result.textContent, /NumberOfTransportBlocks/, 'field edits refresh the decoded ASN.1 display');
assert.equal(decodeSession.cPanel.hidden, true, 'decode results hide the encode-only C output');
assert(updateCalls.some(call => call[0] === 'diff'), 'every successful field edit refreshes the comparison');

const fields = [
  { path: 'root.prefix', name: 'prefix', depth: 1, value: '00', start: 0, end: 0, ranges: [[1, 11]] },
  { path: 'root.shared', name: 'shared', depth: 1, value: '1', start: 0, end: 0, ranges: [[7, 9], [15, 17]] },
  { path: 'root.tail', name: 'tail', depth: 1, value: '3', start: 0, end: 0, ranges: [[11, 14]] },
  { path: 'root.final', name: 'final', depth: 1, value: '2', start: 0, end: 0, ranges: [[17, 18]] },
];
const session = {
  latest: { fields }, fieldByPath: new Map(fields.map(field => [field.path, field])),
  rangeByPath: new Map(fields.map(field => [field.path, rangesOf(field)])), selected: new Set(), hovered: null,
};
for (const field of fields) setField(session, field.path, true);
assert.equal(selectedFields(session).length, 4, 'multiple fields can be selected at once');
assert.deepEqual(JSON.parse(JSON.stringify(rangesOf(fields[1]))), [[7, 9], [15, 17]],
  'noncontiguous field segments remain separate');

const byte0 = byteSelections(session, [0]).get(0);
assert.deepEqual(JSON.parse(JSON.stringify(byte0.map(bit => bit.map(mark => mark.path)))), [
  [], ['root.prefix'], ['root.prefix'], ['root.prefix'], ['root.prefix'], ['root.prefix'],
  ['root.prefix'], ['root.prefix', 'root.shared'],
], 'the first shared byte identifies exact selected bits and both fields on the overlap');
const byte1 = byteSelections(session, [1]).get(1);
assert.deepEqual(JSON.parse(JSON.stringify(byte1.map(bit => bit.map(mark => mark.path)))), [
  ['root.prefix', 'root.shared'], ['root.prefix'], ['root.prefix'], ['root.tail'],
  ['root.tail'], ['root.tail'], [], ['root.shared'],
], 'the next byte keeps partial, noncontiguous, and shared field bits exact');
assert.equal(byte0[7].length, 2, 'two selections sharing a bit retain two independent marks');
assert.deepEqual(JSON.parse(JSON.stringify(byteSelections(session, [2]).get(2)[1].map(mark => mark.path))), ['root.final'],
  'a field starting in a later byte maps to that exact bit');

session.hovered = 'root.tail';
const preview = byteSelections(session, [0, 1]);
assert(preview.get(1)[3].some(mark => mark.path === 'root.tail' && mark.hovered),
  'hover preview distinguishes the hovered range');
assert(preview.get(1)[0].some(mark => mark.path === 'root.prefix' && !mark.hovered),
  'hover preview keeps pinned ranges visible');

const manyFields = Array.from({ length: 24 }, (_, i) => ({
  path: `root.item${i}`, name: `item${i}`, value: String(i), depth: 1, start: i, end: i + 1,
}));
const many = { latest: { fields: manyFields }, fieldByPath: new Map(manyFields.map(field => [field.path, field])), selected: new Set(manyFields.map(field => field.path)) };
assert.equal(new Set(manyFields.map(field => fieldColor(many, field.path))).size, manyFields.length,
  'all simultaneously selectable fields receive distinct colors');

const compareStart = app.indexOf('function comparable()');
const compareEnd = app.indexOf('function refreshFieldDiff()', compareStart);
assert(compareStart >= 0 && compareEnd > compareStart, 'automatic result matching helper is present');
const compareSandbox = {
  module: { exports: {} },
  schemaReleaseLabel(key) { return ({ r19: 'UMTS Release 19', r14: 'UMTS Release 14', r11: 'UMTS Release 11', r3: 'UMTS Release 3', 'lte-r18': 'LTE Release 18', 'nb-iot-r18': 'NB-IoT Release 18', 'nr-r18': '5G NR Release 18' })[key] || key; },
  stateSnapshot(s) { return { mode: s.mode, release: s.release.value, type: s.type.value.trim(), module: s.module.value.trim(), input: s.editor.value }; },
  sessions: [],
};
vm.runInNewContext(`function schemaReleaseLabel(key){return key;}\n${app.slice(compareStart, compareEnd)}; module.exports = comparable;`, compareSandbox);
const current = (value, release = 'r19', module = 'PDU-definitions', type = 'RadioBearerSetup') => ({
  mode: 'encode', revision: 0, release: { value: release }, type: { value: type }, module: { value: module }, editor: { value },
  name: value.includes('rb-Identity 5') ? 'Session 1' : 'Session 2', selected: new Set(), hovered: null,
  fieldByPath: new Map([['root.rb-Identity', { path: 'root.rb-Identity', value: value.includes('rb-Identity 7') ? '7' : '5' }]]),
  fieldIndexByPath: new Map([['root.rb-Identity', 0]]), rangeByPath: new Map(),
  latest: { revision: 0, snapshot: { mode: 'encode', release, type, module, input: value }, schema_release: release, module, type,
    fields: [{ path: 'root.rb-Identity', value: value.includes('rb-Identity 7') ? '7' : '5' }] },
});
const left = current('rb-Identity 5');
const right = current('rb-Identity 7');
compareSandbox.sessions.push(left, right);
assert.equal(compareSandbox.module.exports()?.x, left.latest,
  'fresh successful same-schema results become comparable automatically');
right.latest.module = 'OtherModule';
assert.equal(compareSandbox.module.exports(), null, 'different resolved modules do not compare');
right.latest.module = 'PDU-definitions'; right.latest.schema_release = 'r14';
assert.equal(compareSandbox.module.exports(), null, 'different resolved releases do not compare');
right.latest.schema_release = 'r19'; right.latest.type = 'OtherType';
assert.equal(compareSandbox.module.exports(), null, 'different resolved types do not compare');
right.latest.type = 'RadioBearerSetup'; right.latest.error = 'bad input';
assert.equal(compareSandbox.module.exports(), null, 'failed results do not compare');

delete right.latest.error;
left.latest.fields = [
  { path: 'root.rb-Identity', name: 'rb-Identity', value: '5', start: 3, end: 6 },
  { path: 'root.rabList.[0]', name: 'rabList', value: 'x', ranges: [[8, 10], [13, 15]] },
];
right.latest.fields = [
  { path: 'root.rb-Identity', name: 'rb-Identity', value: '7', start: 4, end: 7 },
  { path: 'root.rabList.[0]', name: 'rabList', value: 'x', ranges: [[9, 11], [14, 16]] },
  { path: 'root.newField', name: 'newField', value: 'present', start: 17, end: 18 },
];
left.fieldByPath = new Map(left.latest.fields.map(field => [field.path, field]));
right.fieldByPath = new Map(right.latest.fields.map(field => [field.path, field]));
left.rangeByPath = new Map(left.latest.fields.map(field => [field.path, rangesOf(field)]));
right.rangeByPath = new Map(right.latest.fields.map(field => [field.path, rangesOf(field)]));
const diffRows = [];
const diffHandlers = {};
const diffSpacer = { style: { height: '' } };
const diffWindow = {
  style: { position: '', transform: '' }, _html: '',
  querySelectorAll() { return diffRows; },
  set innerHTML(value) {
    this._html = value;
    diffRows.length = 0;
    for (const match of value.matchAll(/<button[^>]*class="field-diff-row ([^"]+)"[^>]*data-diff-path="([^"]+)"/g)) {
      const classes = new Set(match[1].split(' '));
      diffRows.push({
        className: match[1], dataset: { diffPath: match[2] },
        style: { setProperty() {} }, classList: { toggle(name, on) { on ? classes.add(name) : classes.delete(name); } },
        setAttribute() {}, contains() { return false; },
      });
    }
  },
  get innerHTML() { return this._html; },
};
const diffList = {
  scrollTop: 0, clientHeight: 620, classList: { toggle() {} }, addEventListener() {},
  querySelector(selector) { return selector === '.diff-spacer' ? diffSpacer : selector === '.diff-window' ? diffWindow : null; },
};
const diffStatus = { textContent: '' };
const fieldDiff = {
  hidden: true, _html: '',
  addEventListener(name, fn) { diffHandlers[name] = fn; },
  set innerHTML(value) { this._html = value; },
  get innerHTML() { return this._html; },
  querySelector(selector) { return selector === '.field-diff-rows' ? diffList : selector === '.diff-virtual-status' ? diffStatus : null; },
};
const diffSandbox = {
  module: { exports: {} },
  schemaReleaseLabel(key) { return ({ r19: 'UMTS Release 19', r14: 'UMTS Release 14', r11: 'UMTS Release 11', r3: 'UMTS Release 3', 'lte-r18': 'LTE Release 18', 'nb-iot-r18': 'NB-IoT Release 18', 'nr-r18': '5G NR Release 18' })[key] || key; },
  sessions: [left, right], fieldDiff, pathColors: new Map(), nextColor: 0,
  renderTree() {}, renderBytes() {}, syncDiffLinks() {},
  stateSnapshot: compareSandbox.stateSnapshot,
  escapeHtml(value) { return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); },
};
const diffStart = app.indexOf('const DIFF_ROW_HEIGHT');
const diffEnd = app.indexOf('const serviceStatus=', diffStart);
const diffCode = `${baseCode}\n${selectionCode}\n${app.slice(compareStart, diffEnd)}`;
Object.assign(diffSandbox, {
  fieldDiffState: null, fieldDiffEventsBound: false,
  fieldRanges: (session, field) => session.rangeByPath?.get(field.path) || sandbox.module.exports?.rangesOf?.(field),
});
vm.runInNewContext(`${diffCode}; module.exports = { refreshFieldDiff, comparable };`, diffSandbox);
diffSandbox.renderTree = () => {};
diffSandbox.renderBytes = () => {};
const diff = diffSandbox.module.exports;
diff.refreshFieldDiff();
assert.equal(diffSandbox.fieldDiffState?.window, diffWindow, 'diff window renderer targets the field row window');
assert.equal(fieldDiff.hidden, false, 'matching successful results show the field comparison automatically');
assert.match(diffWindow.innerHTML, /3[–-]6 <b>\/<\/b> 4[–-]7/, "the diff displays both sides' changed bit ranges");
assert.match(diffWindow.innerHTML, /root\.rabList\.\[0\]/, 'nested list paths are retained in the field comparison');
const changedRow = diffRows.find(row => row.dataset.diffPath === 'root.rb-Identity');
const diffEvent = row => ({ target: { closest() { return row; } }, relatedTarget: null });
diffHandlers.pointerover(diffEvent(changedRow));
assert.equal(left.hovered, 'root.rb-Identity'); assert.equal(right.hovered, 'root.rb-Identity');
diffHandlers.pointerout(diffEvent(changedRow));
assert.equal(left.hovered, null); assert.equal(right.hovered, null);
diffHandlers.click(diffEvent(changedRow));
assert(left.selected.has('root.rb-Identity') && right.selected.has('root.rb-Identity'),
  'selecting a changed diff row pins both sessions’ corresponding ranges');
diffHandlers.click(diffEvent(changedRow));
assert(!left.selected.has('root.rb-Identity') && !right.selected.has('root.rb-Identity'),
  'selecting the same row again clears the linked selection');
right.editor.value = 'edited after result';
right.revision++;
assert.equal(diff.comparable(), null, 'stale results do not compare');

const gridStart = html.indexOf('class="work-grid"');
assert(html.indexOf('input-editor', gridStart) < html.indexOf('parsed-tree', gridStart), 'raw input precedes the field tree');
assert(html.indexOf('parsed-tree', gridStart) < html.indexOf('byte-inspector', gridStart), 'field tree precedes the wire byte inspector');
assert.match(html, /ZERO-BASED · END EXCLUSIVE/, 'the UI documents the API bit offset convention');
assert.match(html, /id="field-diff"[^>]*hidden/, 'automatic field comparison starts hidden until comparable results exist');
assert.match(app, /data-field-path/, 'field tree entries carry selectable field paths');
assert.match(html, /data-mode="decode"/, 'the UI includes decode mode');

const sessionTemplate = html.slice(html.indexOf('<template id="session-template">'), html.indexOf('</template>', html.indexOf('<template id="session-template">')));
assert.match(sessionTemplate, /class="resize-grip"[^>]*aria-label="Resize all output panes"/, 'each session has an accessible resize grip');
assert.match(sessionTemplate, /class="tree-columns"[\s\S]*?<span>EDIT<\/span>/, 'the field tree has a dedicated Edit column');
for (const control of ['tree-filter', 'tree-match-count', 'tree-search-prev', 'tree-search-next', 'tree-expand-all', 'tree-collapse-all', 'tree-selection-markers']) {
  assert(new RegExp(`class="[^"]*\\b${control}\\b`).test(sessionTemplate), `each session includes its ${control} tree control`);
}
assert.match(app, /class="field-edit-button"[^`]*data-edit-path=/, 'field edit controls carry schema paths');
assert.match(html, /<template id="field-edit-template"><dialog class="field-edit-dialog">/, 'field edits use a dialog');
assert.match(html, /class="field-edit-control"/, 'field editors render schema-specific controls');
assert.match(html, /class="[^"]*\bfield-edit-apply\b[^"]*"/, 'field edits have an explicit Apply action');
assert.match(html, /class="field-edit-error" role="alert"/, 'field edit errors are announced');
assert.match(html, /<template id="examples-template"><dialog class="examples-dialog">/, 'local examples use a dialog');
assert.match(html, /class="examples-search" type="search"/, 'local examples can be searched');
assert.match(html, /class="examples-list" role="listbox"/, 'local examples are exposed as a selectable list');

assert.match(app, /function editMetadata\(field\)/, 'editability comes from field schema metadata');
assert.match(app, /kind === 'enum' \|\| kind === 'choice' \|\| kind === 'boolean'[\s\S]*?document\.createElement\('select'\)/,
  'enums and choices use their complete allowed option lists');
assert.match(app, /kind === 'integer'[\s\S]*?BigInt\(min\)[\s\S]*?field-integer-options/,
  'integer controls page across schema-constrained ranges');
assert.match(app, /fetch\('\/api\/edit'/, 'the editor applies values through the validated codec API');
assert.match(app, /setEditorValue\(s,\s*s\.mode\s*===\s*'encode'\s*\?\s*\(result\.text\s*\?\?\s*snapshot\.input\)\s*:\s*\(result\.hex\s*\?\?\s*snapshot\.input\)\)/,
  'successful field edits update the raw ASN.1 or byte input for the current mode');
assert.match(app, /event\.submitter\?\.value === 'cancel'/, 'cancel leaves input untouched');
assert.match(app, /status\(s, 'error', 'Edit failed'\)/, 'failed field edits remain visible in the editor');
assert.match(app, /function openExamples\(s\)/, 'the examples picker is per session');
assert.match(app, /searchParams\.set\('schema_release',\s*s\.release\.value\)/, 'the examples search follows that session release');
assert.match(app, /search\.value\.trim\(\)/, 'the examples request uses the search query');
assert.match(app, /s\.release\.value\s*=\s*example\.release[\s\S]*?s\.type\.value\s*=\s*example\.type[\s\S]*?s\.module\.value\s*=\s*example\.module[\s\S]*?s\.mode\s*=\s*'encode'[\s\S]*?setEditorValue\(s,\s*example\.text\s*\|\|\s*''\s*,\s*\{\s*start:\s*true\s*\}\)/,
  'loading a local example sets its release, type, module, and ASN.1 input');
assert.match(app, /grip\.addEventListener\('pointerdown'[\s\S]*?grip\.addEventListener\('pointermove'[\s\S]*?resizeStart\.height/,
  'dragging the grip resizes the full work area');
assert.match(app, /grip\.addEventListener\('keydown'[\s\S]*?ArrowUp[\s\S]*?ArrowDown/,
  'the resize grip is keyboard operable');
assert.match(app, /Math\.max\([^,]+,Math\.min\(/, 'resizing clamps the shared work area to a usable range');
assert.match(css, /\.work-grid\s*\{[^}]*height:[^;}]*--work-height[^}]*min-height:[^;}]*--work-height/s,
  'all session panes share a work-area height');
assert.match(css, /\.field-diff-slot\s*\{[^}]*height:[^;}]+/, 'the field diff reserves a stable vertical slot');
assert.match(css, /\.field-diff-slot \.field-diff\[hidden\]\s*\{display:block;visibility:hidden\}/,
  'hiding a comparison preserves its reserved slot');
assert.match(css, /@media\(max-width:[^)]+\)[\s\S]*?\.work-grid\s*\{[^}]*grid-template-columns:\s*1fr/s,
  'the session panes stack at narrow widths');

const treeWindowStart = app.indexOf('function renderTreeWindow(');
const treeWindowEnd = app.indexOf('function handleTreeKeydown(', treeWindowStart);
const treeWindow = app.slice(treeWindowStart, treeWindowEnd);
assert(treeWindowStart >= 0 && treeWindowEnd > treeWindowStart, 'large field trees have a dedicated window renderer');
assert.match(treeWindow, /visibleIndices\.slice\(start,\s*end\)[\s\S]*?fields\[index\]/, 'large tree markup is limited to the visible window');
assert.match(treeWindow, /s\.treeSpacer\.style\.height\s*=\s*virtual\s*\?\s*`\$\{visibleLength\s*\*\s*TREE_ROW_HEIGHT\}px`/,
  'the tree spacer retains the full scroll extent without creating all rows');
assert.match(treeWindow, /TREE_VIRTUAL_THRESHOLD/, 'small trees keep their accessible full-row rendering');
assert.match(app, /aria-posinset=.*?aria-setsize=/, 'virtual rows retain their absolute position and total size');
assert.match(app, /s\.fieldByPath\s*=\s*new Map\(\)[\s\S]*?s\.fieldIndexByPath\s*=\s*new Map\(\)/,
  'fields and row indices are indexed once for selection and navigation');
assert.match(app, /function handleTreeKeydown\([\s\S]*?event\.key === 'End'[\s\S]*?renderTreeWindow\(s, true\)[\s\S]*?\.focus\(/,
  'keyboard End can reach and focus an off-screen virtual row');
assert.match(app, /s\.tree\.addEventListener\('scroll',\s*\(\)\s*=>\s*renderTreeWindow\(s\)\)/,
  'scrolling updates the bounded tree window');
assert.match(css, /\.tree-spacer[\s\S]*?\.tree-window/s, 'virtual tree rows have a scroll spacer and a positioned window');
assert.match(app, /class="tree-disclosure"[^`]*data-branch-path=/, 'nested branches have dedicated disclosure controls');
assert.match(app, /aria-expanded=/, 'branch disclosure state is exposed accessibly');
assert.match(app, /search-match/, 'search hits receive a persistent visual marker');
assert.match(app, /class="tree-selection-marker"[^`]*data-field-path=/, 'scrollbar markers identify their selected fields');

const treeHelperStart = app.indexOf('function fieldTreeDepth(');
const treeHelperEnd = app.indexOf('function indexFields(', treeHelperStart);
assert(treeHelperStart >= 0 && treeHelperEnd > treeHelperStart, 'tree hierarchy, search, and marker helpers can be exercised');
const treeHelperSandbox = { module: { exports: {} } };
vm.runInNewContext(
  `${app.slice(treeHelperStart, treeHelperEnd)}\nmodule.exports = { buildTreeIndex, visibleTreeFieldIndices, treeFieldMatches, groupSelectionMarkers };`,
  treeHelperSandbox,
);
const treeHelpers = treeHelperSandbox.module.exports;
const hierarchicalFields = [
  { path: 'root', name: 'RadioBearerSetup', value: '{...}', depth: 0 },
  { path: 'root.presence', name: 'presence', value: '{...}', depth: 1 },
  { path: 'root.presence.radioBearer', name: 'radioBearer', value: 'r3', depth: 2 },
  { path: 'root.list', name: 'bearers', value: '{...}', depth: 1 },
  { path: 'root.list.[0]', name: 'item', value: '{...}', depth: 2 },
  { path: 'root.list.[0].identity', name: 'identity', value: '5', depth: 3 },
  { path: 'root.list.[1]', name: 'item', value: '{...}', depth: 2 },
  { path: 'root.list.[1].identity', name: 'identity', value: '7', depth: 3 },
  { path: 'root.tail', name: 'transaction', value: '0', depth: 1 },
];
const hierarchy = treeHelpers.buildTreeIndex(hierarchicalFields);
assert(hierarchy.branchPaths.has('root') && hierarchy.branchPaths.has('root.presence') && hierarchy.branchPaths.has('root.list.[0]'),
  'nested sequences and indexed list items are recognized as collapsible branches');
const collapsed = treeHelpers.visibleTreeFieldIndices(hierarchicalFields, hierarchy, new Set(['root.presence', 'root.list.[0]']));
const visiblePaths = collapsed.indices.map(index => hierarchicalFields[index].path);
assert(!visiblePaths.includes('root.presence.radioBearer'), 'collapsing a presence branch hides its descendants');
assert(!visiblePaths.includes('root.list.[0].identity'), 'collapsing one list item hides only that item subtree');
assert(visiblePaths.includes('root.list.[1].identity') && visiblePaths.includes('root.tail'),
  'sibling list entries and fields after collapsed branches remain visible');
assert(treeHelpers.treeFieldMatches(hierarchicalFields[5], 'root.list.[0].identity'), 'search matches a complete nested path');
assert(treeHelpers.treeFieldMatches(hierarchicalFields[5], '5'), 'search matches a field value');
assert(!treeHelpers.treeFieldMatches(hierarchicalFields[5], 'no-such-variable'), 'search returns false for non-matching fields');
const markerGroups = treeHelpers.groupSelectionMarkers(
  new Set(['root.presence.radioBearer', 'root.list.[0].identity', 'root.list.[1].identity']),
  new Map(hierarchicalFields.map((field, index) => [field.path, index])), hierarchicalFields, 1,
);
assert.equal(markerGroups.length, 1, 'nearby or overlapping selected paths can share one scrollbar marker');
assert.deepEqual(JSON.parse(JSON.stringify(markerGroups[0].paths)),
  ['root.presence.radioBearer', 'root.list.[0].identity', 'root.list.[1].identity'],
  'a grouped marker retains every selected path for cycling and its accessible tooltip');

const searchStart = app.indexOf('function treeSearchLabel(');
const searchEnd = app.indexOf('function revealTreePath(', searchStart);
const searchSandbox = {
  module: { exports: {} },
  rebuildVisibleTree(session) {
    const view = searchSandbox.module.exports.visibleTreeFieldIndices(session.treeFields, session.treeIndex, session.collapsedPaths);
    session.visibleFieldIndices = view.indices;
    session.visiblePositionByFieldIndex = view.positionByIndex;
  },
  renderTreeWindow() {},
  revealTreePath(session, path) {
    let parent = session.treeIndex.parentByPath.get(path);
    while (parent) {
      session.collapsedPaths.delete(parent);
      parent = session.treeIndex.parentByPath.get(parent);
    }
  },
};
vm.runInNewContext(
  `${app.slice(treeHelperStart, treeHelperEnd)}\n${app.slice(searchStart, searchEnd)}\nmodule.exports = { applyTreeSearch, moveTreeSearch, visibleTreeFieldIndices };`,
  searchSandbox,
);
const searchSession = {
  treeFields: hierarchicalFields, treeIndex: hierarchy, parentPaths: hierarchy.branchPaths,
  fieldIndexByPath: new Map(hierarchicalFields.map((field, index) => [field.path, index])),
  collapsedPaths: new Set(['root.list']), expandedPaths: new Set(), collapseAll: false,
  treeSearchQuery: '', searchMatches: [], searchMatchSet: new Set(), searchMatchCursor: -1,
  searchCollapseSnapshot: null, tree: { scrollTop: 0, clientHeight: 100 }, treeMatchCount: { textContent: '' },
};
searchSandbox.module.exports.applyTreeSearch(searchSession, 'root.list.[1].identity');
searchSandbox.module.exports.moveTreeSearch(searchSession, 1);
assert.equal(searchSession.collapsedPaths.has('root.list'), false, 'search can reveal a hidden result under a collapsed list');
assert.deepEqual(JSON.parse(JSON.stringify(searchSession.searchMatches)), ['root.list.[1].identity']);
searchSandbox.module.exports.applyTreeSearch(searchSession, '');
assert.equal(searchSession.collapsedPaths.has('root.list'), true,
  'clearing search restores collapsed paths saved in Set state after result reveals');
assert.equal(searchSession.searchCollapseSnapshot, null, 'clearing search releases its saved disclosure state');

const virtualStart = app.indexOf('const TREE_ROW_HEIGHT');
const virtualEnd = app.indexOf('function openFieldEditor(', virtualStart);
assert(virtualStart >= 0 && virtualEnd > virtualStart, 'tree window functions can be exercised independently');
const visibleRows = [];
let focusedElement = null;
const virtualWindow = {
  style: { transform: '' },
  querySelectorAll() { return visibleRows; },
  querySelector(selector) {
    const match = selector.match(/(?:field-path|edit-path)="([^"]+)"/);
    const path = match?.[1]?.replaceAll('\\\\"', '"');
    return visibleRows.find(row => row.dataset.rowPath === path)?.node || null;
  },
  set innerHTML(markup) {
    visibleRows.length = 0;
    for (const match of markup.matchAll(/data-row-path="([^"]+)"/g)) {
      const path = match[1];
      const node = {
        dataset: { fieldPath: path }, classList: { toggle() {} },
        style: { setProperty() {} }, setAttribute() {},
        focus() { focusedElement = this; },
      };
      visibleRows.push({ dataset: { rowPath: path }, node, querySelector() { return node; } });
    }
  },
};
const virtualSandbox = {
  module: { exports: {} }, document: { get activeElement() { return focusedElement; } },
  CSS: { escape: value => value }, pathColors: new Map(), nextColor: 0,
  escapeHtml: value => String(value ?? ''),
  renderSelectionMarkers() {},
};
vm.runInNewContext(
  `${app.slice(helperStart, virtualStart)}\n${app.slice(virtualStart, virtualEnd)}\nmodule.exports = { indexFields, rebuildVisibleTree, renderTreeWindow, handleTreeKeydown };`,
  virtualSandbox,
);
const virtualTree = {
  latest: null, selected: new Set(), hovered: null, pathColors: new Map(),
  tree: { scrollTop: 0, clientHeight: 420, classList: { toggle() {} }, contains() { return false; }, setAttribute() {} },
  treeSpacer: { style: { height: '' } }, treeWindow: virtualWindow, treeStatus: { textContent: '' },
};
const largeFields = Array.from({ length: 10_000 }, (_, i) => ({
  path: `root.item${String(i).padStart(5, '0')}`, name: `item${i}`, value: String(i), depth: 1,
  start: i, end: i + 1,
}));
virtualSandbox.module.exports.indexFields(virtualTree, largeFields);
virtualSandbox.module.exports.rebuildVisibleTree(virtualTree, false);
const indexedFields = virtualTree.fieldByPath;
const indexedRows = virtualTree.fieldIndexByPath;
virtualTree.treeFields = largeFields;
virtualSandbox.module.exports.renderTreeWindow(virtualTree, true);
const initialWindowSize = visibleRows.length;
assert(initialWindowSize > 0 && initialWindowSize <= 100,
  'rendering a large tree creates only a small bounded set of row nodes');
assert(Number.parseFloat(virtualTree.treeSpacer.style.height) > largeFields.length,
  'large trees retain scroll height without materializing every row');
const endNode = visibleRows[0].node;
endNode.focus();
let prevented = false;
virtualSandbox.module.exports.handleTreeKeydown(virtualTree, {
  target: { closest() { return endNode; } }, key: 'End', preventDefault() { prevented = true; },
});
assert(prevented, 'End is handled as virtual tree navigation');
assert(visibleRows.some(row => row.dataset.rowPath === largeFields.at(-1).path),
  'keyboard End materializes the final off-screen field');
assert.equal(focusedElement?.dataset.fieldPath, largeFields.at(-1).path,
  'keyboard End moves focus to the final field, not just the end of the scroll range');
assert(visibleRows.length <= initialWindowSize + 2, 'scrolling to the end keeps the rendered row window bounded');
assert.equal(virtualTree.fieldByPath, indexedFields, 'window movement reuses the field lookup index');
assert.equal(virtualTree.fieldIndexByPath, indexedRows, 'window movement reuses the navigation index');

const healthStart = app.indexOf('let healthCheckInFlight=');
const healthEnd = app.indexOf('void checkBackendHealth()', healthStart);
assert(healthStart >= 0 && healthEnd > healthStart, 'backend health checker is isolated from codec requests');
let healthMode = 'ok';
let healthFetches = 0;
let healthAborted = false;
let statusWrites = 0;
const statusClasses = new Set(['checking']);
const mockStatus = {
  classList: {
    remove(...names) { for (const name of names) statusClasses.delete(name); },
    add(name) { statusClasses.add(name); },
  },
  _text: 'Checking backend…',
  set textContent(value) { statusWrites++; this._text = value; },
  get textContent() { return this._text; },
};
const healthSandbox = {
  module: { exports: {} }, serviceStatus: mockStatus,
  document: { visibilityState: 'visible' }, AbortController,
  setTimeout(callback, ms) { return globalThis.setTimeout(callback, ms === 1800 ? 1 : ms); },
  clearTimeout(timer) { globalThis.clearTimeout(timer); },
  async fetch(url, options) {
    healthFetches++;
    assert.equal(url, '/api/health');
    assert.equal(options.method, 'GET');
    assert.equal(options.cache, 'no-store');
    assert(options.signal, 'health requests are abortable');
    if (healthMode === 'timeout') return new Promise((resolve, reject) => {
      options.signal.addEventListener('abort', () => { healthAborted = true; reject(new Error('aborted')); }, { once: true });
    });
    if (healthMode === 'down') return { ok: false, status: 503 };
    return { ok: true, status: 200, json: async () => ({ status: healthMode === 'malformed' ? 'degraded' : 'ok' }) };
  },
};
vm.runInNewContext(
  `${app.slice(healthStart, healthEnd)}\nmodule.exports = { checkBackendHealth, get backendHealthState() { return backendHealthState; }, get healthCheckInFlight() { return healthCheckInFlight; } };`,
  healthSandbox,
);
const health = healthSandbox.module.exports;
await health.checkBackendHealth();
assert.equal(mockStatus.textContent, 'Backend online');
assert(statusClasses.has('ok'));
const onlineWrites = statusWrites;
await health.checkBackendHealth();
assert.equal(statusWrites, onlineWrites, 'unchanged healthy checks do not repeat screen reader announcements');
healthMode = 'down';
await health.checkBackendHealth();
assert.equal(mockStatus.textContent, 'Backend unresponsive');
healthMode = 'ok';
await health.checkBackendHealth();
assert.equal(mockStatus.textContent, 'Backend online');
healthMode = 'timeout';
await health.checkBackendHealth();
assert(healthAborted, 'a hanging health request is aborted');
assert.equal(mockStatus.textContent, 'Backend unresponsive');
healthMode = 'malformed';
const unresponsiveWrites = statusWrites;
await health.checkBackendHealth();
assert.equal(mockStatus.textContent, 'Backend unresponsive', 'HTTP 200 without the expected status stays unhealthy');
assert.equal(statusWrites, unresponsiveWrites, 'unchanged unhealthy checks do not repeat announcements');
healthSandbox.document.visibilityState = 'hidden';
const hiddenFetchCount = healthFetches;
await health.checkBackendHealth();
assert.equal(healthFetches, hiddenFetchCount, 'hidden documents skip health checks');
assert.equal(health.healthCheckInFlight, false, 'health checks release their single-flight guard');
assert.match(app, /setInterval\(\(\)=>void checkBackendHealth\(\),5000\)/, 'the checker polls at a bounded interval');
assert.match(app, /visibilitychange[\s\S]*?checkBackendHealth\(\)/, 'returning to a visible tab triggers a health check');

{
const quickSamplesStart = app.indexOf('const quickSamples = {');
const behaviorStart = app.indexOf('function isCurrentQuickSample');
const behaviorEnd = app.indexOf('\nfunction createSession', behaviorStart);
const quickSampleSource = app.slice(quickSamplesStart, behaviorEnd);
const frontendCompareStart = app.indexOf('function comparable()');
const frontendCompareEnd = app.indexOf('\nfunction ', frontendCompareStart + 10);
const compareSource = app.slice(frontendCompareStart, frontendCompareEnd);
const releaseStart = app.indexOf('const RELEASE_OPTIONS =');
const releaseEnd = app.indexOf('\nfunction releaseOptionsFor', releaseStart);
const releaseLabelStart = app.indexOf('function schemaReleaseLabel');
const releaseLabelEnd = app.indexOf('\nconst RELEASE_OPTIONS', releaseLabelStart);
const releaseSource = app.slice(releaseLabelStart, releaseLabelEnd) + app.slice(releaseStart, releaseEnd) + app.slice(releaseEnd, app.indexOf('\nfunction ', releaseEnd + 10));
const behavior = vm.runInNewContext(`${releaseSource}\n${quickSampleSource}\n${compareSource}\n({releaseOptionsFor, schemaReleaseLabel, isCurrentQuickSample, quickSampleFor, comparable, quickSamples, sessions})`, { sessions: [] });
assert.deepEqual(JSON.parse(JSON.stringify(behavior.releaseOptionsFor('umts').map(([key]) => key))), ['r19', 'r14', 'r11', 'r3']);
assert.deepEqual(JSON.parse(JSON.stringify(behavior.releaseOptionsFor('lte').map(([key]) => key))), ['lte-r18', 'lte-r11']);
assert.deepEqual(JSON.parse(JSON.stringify(behavior.releaseOptionsFor('nb-iot').map(([key]) => key))), ['nb-iot-r18', 'nb-iot-r13']);
assert.deepEqual(JSON.parse(JSON.stringify(behavior.releaseOptionsFor('nr').map(([key]) => key))), ['nr-r18', 'nr-r15']);
for (const [standard, key] of [['lte', 'lte-r18'], ['nb-iot', 'nb-iot-r18'], ['nr', 'nr-r18']]) assert.equal(behavior.releaseOptionsFor(standard)[0][0], key);
assert.equal(behavior.schemaReleaseLabel('nb-iot-r18'), 'NB-IoT Release 18');
const nb13Sample = behavior.quickSampleFor('nb-iot', 'nb-iot-r13', 0);
assert.match(nb13Sample[0], /spare '0000000000000000000000'B/);
assert.doesNotMatch(nb13Sample[0], /earlyContentionResolution-r14|cqi-NPDCCH-r14/);
for (const [standard, samples] of Object.entries(behavior.quickSamples)) assert.equal(samples.length, 2, `${standard} has paired samples`);
const sample = behavior.quickSamples.lte[1];
const sampleSession = {standard:{value:'lte'},release:{value:'lte-r18'},quickSampleRelease:'lte-r18',quickSampleIndex:1,type:{value:sample[2]},module:{value:sample[3]},editor:{value:sample[0]},mode:'encode'};
assert.equal(behavior.isCurrentQuickSample(sampleSession), true);
sampleSession.release.value = 'lte-r11';
assert.equal(behavior.isCurrentQuickSample(sampleSession, true), true, 'release changes recognize the pristine sample from the previous release');
sampleSession.release.value = 'lte-r18';
sampleSession.editor.value = `${sample[0]} custom`;
assert.equal(behavior.isCurrentQuickSample(sampleSession), false, 'custom edits after a sample are preserved across mode changes');
sampleSession.editor.value = sample[1]; sampleSession.mode = 'decode';
assert.equal(behavior.isCurrentQuickSample(sampleSession), true, 'decode mode recognizes the matching sample bytes');
const [a,b] = [{schema_release:'lte-r18',module:'M',type:'T',fields:[{}]}, {schema_release:'lte-r18',module:'M',type:'T',fields:[{}]}];
behavior.sessions.push({latest:a}, {latest:b});
assert(behavior.comparable(), 'same schema, module, and type can be compared');
b.schema_release='nr-r18'; assert.equal(behavior.comparable(), null, 'different standards cannot be compared');
b.schema_release='lte-r18'; b.type='Other'; assert.equal(behavior.comparable(), null, 'different types cannot be compared');
b.type='T'; b.schema_release='lte-r11'; assert.equal(behavior.comparable(), null, 'different LTE releases cannot be compared');
assert.match(html, /class="standard"[\s\S]*?value="umts"[\s\S]*?value="lte"[\s\S]*?value="nb-iot"[\s\S]*?value="nr"/);
}

console.log('Live coder UI: tree windowing, collapse/search/markers, health checks, diff, editing, examples, and resizing passed.');
