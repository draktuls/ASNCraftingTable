const sessionsRoot = document.querySelector('#sessions');


const template = document.querySelector('#session-template');
const editTemplate = document.querySelector('#field-edit-template');
const examplesTemplate = document.querySelector('#examples-template');


const fieldDiff = document.querySelector('#field-diff');
let fieldDiffState = null;
let fieldDiffEventsBound = false;


const sessions = [];


let nextEditControl = 0;
const EMPTY_FIELDS = [];


function escapeHtml(text) {
  return String(text ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  }[char]));
}
function debounce(fn, delay=300) {
  let timer;
  const schedule = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
  schedule.cancel = () => { clearTimeout(timer); timer = null; };
  return schedule;
}
function stateSnapshot(s) { return {mode:s.mode,release:s.release.value,type:s.type.value.trim(),module:s.module.value.trim(),input:s.editor.value}; }
function schemaReleaseLabel(key) {
  return ({r19:'UMTS Release 19',r14:'UMTS Release 14',r11:'UMTS Release 11',r3:'UMTS Release 3','lte-r11':'LTE Release 11','lte-r18':'LTE Release 18','nb-iot-r13':'NB-IoT Release 13','nb-iot-r18':'NB-IoT Release 18','nr-r15':'5G NR Release 15','nr-r18':'5G NR Release 18'})[key] || key;
}
const RELEASE_OPTIONS = {
  umts: [['r19', 'Release 19'], ['r14', 'Release 14'], ['r11', 'Release 11'], ['r3', 'Release 3']],
  lte: [['lte-r18', 'Release 18'], ['lte-r11', 'Release 11']],
  'nb-iot': [['nb-iot-r18', 'Release 18'], ['nb-iot-r13', 'Release 13']],
  nr: [['nr-r18', 'Release 18'], ['nr-r15', 'Release 15']]
};
function releaseOptionsFor(standard) {
  return RELEASE_OPTIONS[standard] || [];
}
function current(s,id,revision) { return s.requestId===id && s.revision===revision; }
function status(s,kind,text) { s.status.className=`result-status ${kind}`; s.status.textContent=text; }
function setEditorValue(s,value,{start=false}={}) {
  const editor=s.editor;
  const scrollTop=editor.scrollTop,scrollLeft=editor.scrollLeft;
  const selectionStart=editor.selectionStart,selectionEnd=editor.selectionEnd;
  editor.value=String(value??'');
  if(start){
    editor.focus();editor.setSelectionRange(0,0);editor.scrollTop=0;editor.scrollLeft=0;
    return;
  }
  const length=editor.value.length;
  editor.setSelectionRange(Math.min(selectionStart,length),Math.min(selectionEnd,length));
  editor.scrollTop=scrollTop;editor.scrollLeft=scrollLeft;
}
function rangesOf(field) { const ranges=Array.isArray(field.ranges)&&field.ranges.length?field.ranges:[[field.start,field.end]]; return ranges.filter(r=>Array.isArray(r)&&r.length>=2&&Number.isFinite(+r[0])&&Number.isFinite(+r[1])&&+r[1]>+r[0]).map(r=>[Math.max(0,+r[0]),+r[1]]); }
function displayRanges(field) {
  if(!field)return '—';
  const ranges=Array.isArray(field.ranges)&&field.ranges.length?field.ranges:[[field.start,field.end]];
  const valid=ranges.filter(range=>Array.isArray(range)&&range.length>=2&&Number.isFinite(+range[0])&&Number.isFinite(+range[1])&&+range[0]>=0&&+range[1]>=+range[0]);
  if(!valid.length)return '—';
  return valid.map(([start,end])=>+start===+end?`0 bits @ ${start}`:`${start}–${end}`).join(', ');
}
function selectedFields(s) {
  return [...s.selected].map(path => s.fieldByPath.get(path)).filter(Boolean);
}
function fieldColor(s,path) {
  const field=s.fieldByPath?.get(path);
  const cached=field?.uiColor;
  if(cached)return cached;
  let hash=2166136261;
  for(let i=0;i<path.length;i++)hash=Math.imul(hash^path.charCodeAt(i),16777619)>>>0;
  const hue=(hash*137.508)%360,saturation=[74,82,90][hash%3],lightness=[62,70,78][Math.floor(hash/3)%3];
  const color=`hsl(${hue.toFixed(1)} ${saturation}% ${lightness}%)`;
  if(field)field.uiColor=color;
  return color;
}
function bytesOf(hex) { const clean=String(hex||'').replace(/0x/gi,'').replace(/[^\da-f]/gi,'');const bytes=[];for(let i=0;i+1<clean.length;i+=2)bytes.push(parseInt(clean.slice(i,i+2),16));return bytes; }
function editMetadata(field) { const edit=field?.edit;return edit&&typeof edit==='object'&&['enum','integer','boolean','choice','bits','octets','text'].includes(edit.kind)?edit:null; }
function updateFromResult(s,result,snapshot) {
  const output=s.mode==='encode'?result.hex:result.text, bytesData=bytesOf(result.hex||'');
  const fields=Array.isArray(result.fields)?result.fields:EMPTY_FIELDS;
  s.latest={snapshot,revision:s.revision,output,bits:result.bits||0,bytes:result.bytes??bytesData.length,bytesData,fields,module:result.module||snapshot.module,type:result.type||snapshot.type,schema_release:result.schema_release||snapshot.release};
  const bitCount=result.bits??0,byteCount=result.bytes??bytesData.length;
  s.result.textContent=output||'';s.meta.textContent=s.mode==='encode'?`${bitCount} meaningful ${bitCount===1?'bit':'bits'} · ${byteCount} ${byteCount===1?'byte':'bytes'}`:`${s.latest.module||''} · ${s.latest.type||''}`;
  s.copy.disabled=false;s.download.disabled=s.mode!=='encode';
  if(s.mode==='encode'&&result.c){s.cOutput.textContent=result.c;s.cPanel.hidden=false;s.copyC.disabled=false;}else{s.cPanel.hidden=true;s.copyC.disabled=true;}
  status(s,'success',s.mode==='encode'?'Encoded':'Decoded');renderSession(s);refreshFieldDiff();
}
const TREE_ROW_HEIGHT = 42;
const TREE_OVERSCAN = 8;
const TREE_VIRTUAL_THRESHOLD = 140;

function fieldTreeDepth(field) {
  if (Number.isFinite(+field.depth)) return Math.max(0, +field.depth);
  return (String(field.path || '').match(/[.\[]/g) || []).length;
}

function buildTreeIndex(fields) {
  const parentByPath = new Map();
  const depthByPath = new Map();
  const subtreeEndByPath = new Map();
  const branchPaths = new Set();
  const stack = [];
  fields.forEach((field, index) => {
    const depth = fieldTreeDepth(field);
    while (stack.length && stack[stack.length - 1].depth >= depth) {
      subtreeEndByPath.set(stack.pop().path, index);
    }
    const parent = stack[stack.length - 1];
    if (parent) {
      parentByPath.set(field.path, parent.path);
      branchPaths.add(parent.path);
    }
    depthByPath.set(field.path, depth);
    stack.push({ path: field.path, depth });
  });
  while (stack.length) subtreeEndByPath.set(stack.pop().path, fields.length);
  return { parentByPath, depthByPath, subtreeEndByPath, branchPaths };
}

function visibleTreeFieldIndices(fields, treeIndex, collapsedPaths) {
  const visible = [];
  for (let index = 0; index < fields.length;) {
    const field = fields[index];
    visible.push(index);
    const branchCollapsed = treeIndex.branchPaths.has(field.path) && collapsedPaths.has(field.path);
    index = branchCollapsed ? Math.max(index + 1, treeIndex.subtreeEndByPath.get(field.path) ?? index + 1) : index + 1;
  }
  return { indices: visible, positionByIndex: new Map(visible.map((index, position) => [index, position])) };
}

function treeFieldMatches(field, query, pathOnly, normalized = false) {
  const needle = normalized ? String(query || '') : String(query || '').trim().toLocaleLowerCase();
  if (!needle) return false;
  if (pathOnly ?? (needle.includes('.') || needle.includes('['))) {
    return String(field.path || '').toLocaleLowerCase().includes(needle) ||
      String(field.value ?? '').toLocaleLowerCase().includes(needle);
  }
  return String(field.name || '').toLocaleLowerCase().includes(needle) ||
    String(field.value ?? '').toLocaleLowerCase().includes(needle);
}

function groupSelectionMarkers(selected, fieldIndexByPath, fields, height, markerHeight = 16) {
  const buckets = new Map();
  const slotCount = Math.max(1, Math.floor((height || 1) / markerHeight));
  const maxIndex = Math.max(1, fields.length - 1);
  for (const path of selected) {
    const index = fieldIndexByPath.get(path);
    if (index === undefined) continue;
    const bucket = Math.round(index / maxIndex * (slotCount - 1));
    if (!buckets.has(bucket)) buckets.set(bucket, []);
    buckets.get(bucket).push(path);
  }
  for (const paths of buckets.values()) paths.sort((a, b) => fieldIndexByPath.get(a) - fieldIndexByPath.get(b));
  return [...buckets].map(([bucket, paths]) => ({ bucket, paths }));
}

function indexFields(s, fields) {
  s.fieldByPath = new Map();
  s.fieldIndexByPath = new Map();
  s.parentPaths = new Set();
  s.rangeByPath = new Map();
  s.treeFields = fields;
  s.treeWindowFields = null;
  s.treeIndex = buildTreeIndex(fields);
  fields.forEach((field, index) => {
    s.fieldByPath.set(field.path, field);
    s.fieldIndexByPath.set(field.path, index);
    s.rangeByPath.set(field.path, rangesOf(field));
  });
  s.parentPaths = s.treeIndex.branchPaths;
  s.collapsedPaths = new Set([...s.collapsedPaths || []].filter(path => s.parentPaths.has(path)));
  s.expandedPaths = new Set([...s.expandedPaths || []].filter(path => s.parentPaths.has(path)));
  s.selected = new Set([...s.selected].filter(path => s.fieldByPath.has(path)));
  s.visibleFieldIndices = [];
  s.visiblePositionByFieldIndex = new Map();
}

function isTreeCollapsed(s, path) {
  return s.collapseAll ? !s.expandedPaths.has(path) : s.collapsedPaths.has(path);
}

function rebuildVisibleTree(s, preserveScroll = true) {
  const topPosition = Math.floor((s.tree?.scrollTop || 0) / TREE_ROW_HEIGHT);
  const topIndex = s.visibleFieldIndices?.[topPosition];
  const anchorPath = topIndex === undefined ? null : s.treeFields[topIndex]?.path;
  const priorScroll = s.tree?.scrollTop || 0;
  const collapsed = s.collapseAll
    ? new Set([...s.parentPaths].filter(path => !s.expandedPaths.has(path)))
    : s.collapsedPaths;
  const view = visibleTreeFieldIndices(s.treeFields || [], s.treeIndex, collapsed);
  s.visibleFieldIndices = view.indices;
  s.visiblePositionByFieldIndex = view.positionByIndex;
  const anchorIndex = anchorPath ? s.fieldIndexByPath.get(anchorPath) : undefined;
  const anchorPosition = anchorIndex === undefined ? undefined : s.visiblePositionByFieldIndex.get(anchorIndex);
  if (s.tree && preserveScroll) {
    const maxScroll = Math.max(0, s.visibleFieldIndices.length * TREE_ROW_HEIGHT - s.tree.clientHeight);
    const targetScroll = anchorPosition === undefined
      ? Math.min(priorScroll, maxScroll)
      : Math.min(anchorPosition * TREE_ROW_HEIGHT, maxScroll);
    renderTreeWindow(s, true);
    s.tree.scrollTop = targetScroll;
    renderTreeWindow(s, true);
  }
}

function ensureTreeSurface(s) {
  if (s.treeWindow) return;
  s.tree.innerHTML = '';
  s.treeSpacer = document.createElement('div');
  s.treeSpacer.className = 'tree-spacer';
  s.treeWindow = document.createElement('div');
  s.treeWindow.className = 'tree-window';
  s.tree.append(s.treeSpacer, s.treeWindow);
  s.tree.addEventListener('scroll', () => renderTreeWindow(s));
  if (typeof ResizeObserver !== 'undefined') {
    s.treeResizeObserver = new ResizeObserver(() => {
      renderTreeWindow(s);
      renderSelectionMarkers(s);
    });
    s.treeResizeObserver.observe(s.tree);
  }
  s.treeFilter?.addEventListener('input', () => applyTreeSearch(s, s.treeFilter.value));
  s.treeFilter?.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      moveTreeSearch(s, event.shiftKey ? -1 : 1);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      s.treeFilter.value = '';
      applyTreeSearch(s, '');
    }
  });
  s.treeSearchNext?.addEventListener('click', () => moveTreeSearch(s, 1));
  s.treeSearchPrev?.addEventListener('click', () => moveTreeSearch(s, -1));
  s.treeExpandAll?.addEventListener('click', () => setTreeExpanded(s, true));
  s.treeCollapseAll?.addEventListener('click', () => setTreeExpanded(s, false));
  s.treeMarkers?.addEventListener('click', event => {
    const marker = event.target.closest('.tree-selection-marker');
    if (!marker || !s.treeMarkers.contains(marker)) return;
    const paths = s.markerGroups.get(marker.dataset.markerId) || [];
    if (!paths.length) return;
    const group = marker.dataset.markerId;
    const current = s.markerCycleByGroup.get(group) || 0;
    s.markerCycleByGroup.set(group, (current + 1) % paths.length);
    const field = s.fieldByPath.get(paths[current]);
    const label = field?.name || paths[current];
    const value = String(field?.value ?? '').slice(0, 120);
    const destination = `${label}${value ? `: ${value}` : ''}`;
    marker.title = `${destination} (${current + 1} of ${paths.length})`;
    marker.setAttribute('aria-label', `Selected field ${destination}, ${current + 1} of ${paths.length} overlapping selections`);
    revealTreePath(s, paths[current], true);
  });
  s.tree.addEventListener('click', event => {
    const disclosure = event.target.closest('.tree-disclosure');
    if (disclosure && s.tree.contains(disclosure)) {
      toggleTreeBranch(s, disclosure.dataset.branchPath);
      return;
    }
    const editButton = event.target.closest('.field-edit-button:not(:disabled)');
    if (editButton && s.tree.contains(editButton)) {
      openFieldEditor(s, s.fieldByPath.get(editButton.dataset.editPath));
      return;
    }
    const node = event.target.closest('.tree-node');
    if (node && s.tree.contains(node)) toggleField(s, node.dataset.fieldPath);
  });
  s.tree.addEventListener('pointerover', event => {
    const node = event.target.closest('.tree-node');
    if (!node || !s.tree.contains(node) || node.dataset.fieldPath === s.hovered) return;
    s.hovered = node.dataset.fieldPath;
    renderBytes(s, node.dataset.fieldPath);
  });
  s.tree.addEventListener('pointerout', event => {
    const node = event.target.closest('.tree-node');
    if (!node || node.contains(event.relatedTarget) || node.dataset.fieldPath !== s.hovered) return;
    s.hovered = null;
    renderBytes(s);
  });
  s.tree.addEventListener('focusin', event => {
    const node = event.target.closest('.tree-node');
    if (!node || node.dataset.fieldPath === s.hovered) return;
    s.hovered = node.dataset.fieldPath;
    renderBytes(s, node.dataset.fieldPath);
  });
  s.tree.addEventListener('focusout', event => {
    if (s.tree.contains(event.relatedTarget)) return;
    if (s.hovered) {
      s.hovered = null;
      renderBytes(s);
    }
  });
  s.tree.addEventListener('keydown', event => handleTreeKeydown(s, event));
}

function treeRowMarkup(s, field, index) {
  const path = field.path;
  const selected = s.selected.has(path);
  const rangeLabel = displayRanges(field);
  const isContainer = s.parentPaths.has(path);
  const collapsed = isContainer && isTreeCollapsed(s, path);
  const searchMatch = s.searchMatchSet?.has(path) || false;
  const currentMatch = s.searchMatches?.[s.searchMatchCursor] === path;
  const editable = Boolean(editMetadata(field));
  const name = field.name || path;
  const value = String(field.value ?? '');
  const large = s.treeFields.length > TREE_VIRTUAL_THRESHOLD;
  const title = `title="${escapeHtml(`${name.slice(0, 256)}: ${value.slice(0, large ? 512 : value.length)}; bit range ${rangeLabel}`)}"`;
  const visiblePosition = s.visiblePositionByFieldIndex.get(index) ?? 0;
  const disclosure = isContainer
    ? `<button type="button" class="tree-disclosure" data-branch-path="${escapeHtml(path)}" aria-expanded="${!collapsed}" aria-label="${collapsed ? 'Expand' : 'Collapse'} ${escapeHtml(name)}" title="${collapsed ? 'Expand' : 'Collapse'} branch">${collapsed ? '+' : '−'}</button>`
    : '<span class="tree-disclosure-placeholder" aria-hidden="true"></span>';
  return `<div class="tree-row${searchMatch ? ' search-match' : ''}${currentMatch ? ' current-search-match' : ''}" role="listitem" data-row-path="${escapeHtml(path)}" aria-posinset="${visiblePosition + 1}" aria-setsize="${s.visibleFieldIndices.length}">${disclosure}<button type="button" class="tree-node ${selected ? 'selected' : ''} ${isContainer ? 'container' : ''}${searchMatch ? ' search-match' : ''}${currentMatch ? ' current-search-match' : ''}" data-field-path="${escapeHtml(path)}" data-search-match="${searchMatch}" aria-pressed="${selected}" ${title}><span class="tree-toggle">${selected ? '●' : '○'}</span><span class="tree-name">${escapeHtml(name)}</span><span class="tree-value">${escapeHtml(value)}</span><span class="tree-range" title="${escapeHtml(rangeLabel)}">${escapeHtml(rangeLabel)}</span></button><button type="button" class="field-edit-button" data-edit-path="${escapeHtml(path)}" ${editable ? '' : 'disabled'} aria-label="Edit ${escapeHtml(name)}" title="${editable ? 'Edit this field' : 'This field cannot be edited'}">${editable ? 'Edit' : '-'}</button></div>`;
}

function updateTreeRows(s) {
  const visible = s.treeWindow?.querySelectorAll('.tree-row') || [];
  for (const row of visible) {
    const path = row.dataset.rowPath;
    const field = s.fieldByPath.get(path);
    const node = row.querySelector('.tree-node');
    if (!node || !field) continue;
    const selected = s.selected.has(path);
    node.classList.toggle('selected', selected);
    node.setAttribute('aria-pressed', String(selected));
    row.querySelector('.tree-toggle').textContent = selected ? '●' : '○';
    const branch = row.querySelector('.tree-disclosure');
    if (branch) {
      const collapsed = isTreeCollapsed(s, path);
      branch.textContent = collapsed ? '+' : '−';
      branch.setAttribute('aria-expanded', String(!collapsed));
      branch.setAttribute('aria-label', `${collapsed ? 'Expand' : 'Collapse'} ${field.name || path}`);
    }
    const hit = s.searchMatchSet?.has(path) || false;
    const currentHit = s.searchMatches?.[s.searchMatchCursor] === path;
    node.classList.toggle('search-match', hit);
    node.classList.toggle('current-search-match', currentHit);
    node.dataset.searchMatch = String(hit);
    node.style.setProperty('--field-color', fieldColor(s, path));
    node.style.setProperty('--depth', String(Math.min(12, Math.max(0, +field.depth || 0))));
  }
  if (s.selectionCount) s.selectionCount.textContent = s.selected.size ? `${s.selected.size} selected` : 'Multiple selections allowed';
}

function renderTreeWindow(s, force = false) {
  const fields = s.treeFields || [];
  if (!s.treeWindow) return;
  if (!fields.length || !s.visibleFieldIndices?.length) return;
  const visibleIndices = s.visibleFieldIndices;
  const visibleLength = visibleIndices.length;
  const virtual = visibleLength > TREE_VIRTUAL_THRESHOLD;
  s.tree.classList.toggle('virtualized', virtual);
  s.tree.setAttribute('role', 'list');
  const firstVisible = Math.min(visibleLength - 1, Math.floor(s.tree.scrollTop / TREE_ROW_HEIGHT));
  const start = virtual ? Math.max(0, firstVisible - TREE_OVERSCAN) : 0;
  const visibleCount = Math.ceil((s.tree.clientHeight || TREE_ROW_HEIGHT * 10) / TREE_ROW_HEIGHT);
  const end = virtual ? Math.min(visibleLength, firstVisible + visibleCount + TREE_OVERSCAN) : visibleLength;
  if (!force && start === s.treeWindowStart && end === s.treeWindowEnd) {
    updateTreeRows(s);
    return;
  }

  const active = s.tree.contains(document.activeElement) ? {
    path: document.activeElement.dataset.fieldPath || document.activeElement.dataset.editPath || document.activeElement.dataset.branchPath,
    edit: Boolean(document.activeElement.dataset.editPath),
    disclosure: Boolean(document.activeElement.dataset.branchPath)
  } : null;
  if (s.hovered) {
    const hoverIndex = s.fieldIndexByPath.get(s.hovered);
    const hoverPosition = s.visiblePositionByFieldIndex.get(hoverIndex);
    if (hoverPosition === undefined || hoverPosition < start || hoverPosition >= end) {
      s.hovered = null;
      renderBytes(s);
    }
  }
  s.treeWindowStart = start;
  s.treeWindowEnd = end;
  s.treeSpacer.style.height = virtual ? `${visibleLength * TREE_ROW_HEIGHT}px` : '0px';
  s.treeWindow.style.position = virtual ? 'absolute' : 'static';
  s.treeWindow.style.transform = virtual ? `translateY(${start * TREE_ROW_HEIGHT}px)` : '';
  s.treeWindow.innerHTML = visibleIndices.slice(start, end).map(index => treeRowMarkup(s, fields[index], index)).join('');
  s.treeWindowFields = fields;
  for (const row of s.treeWindow.querySelectorAll('.tree-row')) {
    const path = row.dataset.rowPath;
    const field = s.fieldByPath.get(path);
    const node = row.querySelector('.tree-node');
    node.style.setProperty('--field-color', fieldColor(s, path));
    node.style.setProperty('--depth', String(Math.min(12, Math.max(0, +field.depth || 0))));
  }
  updateTreeRows(s);
  if (active?.path) {
    const activeIndex = s.fieldIndexByPath.get(active.path);
    const activePosition = s.visiblePositionByFieldIndex.get(activeIndex);
    const focusPosition = activePosition !== undefined && activePosition >= start && activePosition < end
      ? activePosition
      : Math.max(start, Math.min(end - 1, activePosition ?? start));
    const focusPath = s.treeFields[visibleIndices[focusPosition]]?.path;
    const selector = active.disclosure
      ? `.tree-disclosure[data-branch-path="${CSS.escape(focusPath)}"]`
      : active.edit
      ? `.field-edit-button[data-edit-path="${CSS.escape(focusPath)}"]`
      : `.tree-node[data-field-path="${CSS.escape(focusPath)}"]`;
    s.treeWindow.querySelector(selector)?.focus({ preventScroll: true });
  }
  if (s.treeStatus) {
    s.treeStatus.textContent = virtual
      ? `Showing ${start + 1}-${end} of ${visibleLength} visible fields (${fields.length} total). Use the arrow keys to reach every field.`
      : `${visibleLength} visible of ${fields.length} fields`;
  }
  s.tree.setAttribute('aria-label', virtual
    ? `Parsed ASN.1 fields, ${visibleLength} visible of ${fields.length} total. Use arrow keys to navigate.`
    : `Parsed ASN.1 fields, ${visibleLength} visible of ${fields.length} total.`);
}

function handleTreeKeydown(s, event) {
  const node = event.target.closest('.tree-node, .field-edit-button, .tree-disclosure');
  if (!node) return;
  const path = node.dataset.fieldPath || node.dataset.editPath || node.dataset.branchPath;
  if (node.dataset.fieldPath && s.parentPaths.has(path) && event.key === 'ArrowLeft' && !isTreeCollapsed(s, path)) {
    event.preventDefault();
    toggleTreeBranch(s, path);
    return;
  }
  if (node.dataset.fieldPath && s.parentPaths.has(path) && event.key === 'ArrowRight' && isTreeCollapsed(s, path)) {
    event.preventDefault();
    toggleTreeBranch(s, path);
    return;
  }
  if (node.dataset.branchPath && event.key === 'ArrowLeft' && !isTreeCollapsed(s, path)) {
    event.preventDefault();
    toggleTreeBranch(s, path);
    return;
  }
  if (node.dataset.branchPath && event.key === 'ArrowRight' && isTreeCollapsed(s, path)) {
    event.preventDefault();
    toggleTreeBranch(s, path);
    return;
  }
  const globalIndex = s.fieldIndexByPath.get(path);
  const index = s.visiblePositionByFieldIndex.get(globalIndex);
  if (index === undefined) return;
  let target = index;
  if (event.key === 'ArrowDown') target = Math.min(s.visibleFieldIndices.length - 1, index + 1);
  else if (event.key === 'ArrowUp') target = Math.max(0, index - 1);
  else if (event.key === 'PageDown') target = Math.min(s.visibleFieldIndices.length - 1, index + Math.max(1, Math.floor(s.tree.clientHeight / TREE_ROW_HEIGHT)));
  else if (event.key === 'PageUp') target = Math.max(0, index - Math.max(1, Math.floor(s.tree.clientHeight / TREE_ROW_HEIGHT)));
  else if (event.key === 'Home') target = 0;
  else if (event.key === 'End') target = s.visibleFieldIndices.length - 1;
  else return;
  event.preventDefault();
  if (s.visibleFieldIndices.length <= TREE_VIRTUAL_THRESHOLD) {
    const pathToFocus = s.treeFields[s.visibleFieldIndices[target]].path;
    const selector = node.dataset.editPath
      ? `.field-edit-button[data-edit-path="${CSS.escape(pathToFocus)}"]`
      : `.tree-node[data-field-path="${CSS.escape(pathToFocus)}"]`;
    const next = s.treeWindow.querySelector(selector);
    if (next) {
      next.focus({ preventScroll: true });
      next.closest('.tree-row')?.scrollIntoView({ block: 'nearest' });
    }
    return;
  }
  s.tree.scrollTop = Math.max(0, target * TREE_ROW_HEIGHT - Math.floor(s.tree.clientHeight / 2));
  renderTreeWindow(s, true);
  const pathToFocus = s.treeFields[s.visibleFieldIndices[target]].path;
  const selector = node.dataset.editPath
    ? `.field-edit-button[data-edit-path="${CSS.escape(pathToFocus)}"]`
    : `.tree-node[data-field-path="${CSS.escape(pathToFocus)}"]`;
  s.treeWindow.querySelector(selector)?.focus({ preventScroll: true });
}

function treeSearchLabel(s) {
  if (!s.treeMatchCount) return;
  const total = s.searchMatches?.length || 0;
  s.treeMatchCount.textContent = s.treeSearchQuery
    ? `${s.searchMatchCursor >= 0 ? `${s.searchMatchCursor + 1} of ${total}` : `${total} matches`}`
    : `${s.visibleFieldIndices?.length ?? 0} visible`;
}

function applyTreeSearch(s, value) {
  const raw = String(value || '').trim();
  const query = raw.toLocaleLowerCase();
  if (!query && s.treeSearchQuery && s.searchCollapseSnapshot) {
    const saved = s.searchCollapseSnapshot;
    s.collapseAll = saved.collapseAll;
    s.collapsedPaths = new Set([...saved.collapsedPaths].filter(path => s.parentPaths.has(path)));
    s.expandedPaths = new Set([...saved.expandedPaths].filter(path => s.parentPaths.has(path)));
    s.searchCollapseSnapshot = null;
    rebuildVisibleTree(s, true);
  } else if (query && !s.treeSearchQuery) {
    s.searchCollapseSnapshot = {
      collapseAll: Boolean(s.collapseAll),
      collapsedPaths: new Set(s.collapsedPaths || []),
      expandedPaths: new Set(s.expandedPaths || [])
    };
  }
  s.treeSearchQuery = query;
  refreshTreeSearchMatches(s, null);
  treeSearchLabel(s);
  renderTreeWindow(s, true);
}

function refreshTreeSearchMatches(s, preservePath) {
  const query = s.treeSearchQuery || '';
  const pathOnly = query.includes('.') || query.includes('[');
  const searchMatches = [];
  if (query) {
    for (const field of s.treeFields || []) {
      if (treeFieldMatches(field, query, pathOnly, true)) searchMatches.push(field.path);
    }
  }
  s.searchMatches = searchMatches;
  s.searchMatchSet = new Set(searchMatches);
  s.searchMatchCursor = preservePath ? searchMatches.indexOf(preservePath) : -1;
}

function moveTreeSearch(s, direction) {
  const matches = s.searchMatches || [];
  if (!matches.length) return;
  const next = s.searchMatchCursor < 0
    ? (direction > 0 ? 0 : matches.length - 1)
    : (s.searchMatchCursor + direction + matches.length) % matches.length;
  s.searchMatchCursor = next;
  treeSearchLabel(s);
  revealTreePath(s, matches[next], false);
}

function revealTreePath(s, path, focus = false) {
  if (!s.fieldByPath?.has(path)) return;
  let changed = false;
  let parent = s.treeIndex.parentByPath.get(path);
  while (parent) {
    if (isTreeCollapsed(s, parent)) {
      if (s.collapseAll) s.expandedPaths.add(parent);
      else s.collapsedPaths.delete(parent);
      changed = true;
    }
    parent = s.treeIndex.parentByPath.get(parent);
  }
  if (changed) {
    rebuildVisibleTree(s, false);
    renderTreeWindow(s, true);
  }
  const index = s.fieldIndexByPath.get(path);
  const position = s.visiblePositionByFieldIndex.get(index);
  if (position === undefined) return;
  if (s.visibleFieldIndices.length > TREE_VIRTUAL_THRESHOLD) {
    s.tree.scrollTop = Math.max(0, position * TREE_ROW_HEIGHT - Math.floor((s.tree.clientHeight - TREE_ROW_HEIGHT) / 2));
  }
  renderTreeWindow(s, true);
  const node = s.treeWindow.querySelector(`.tree-node[data-field-path="${CSS.escape(path)}"]`);
  if (node) {
    const treeRect = s.tree.getBoundingClientRect();
    const rowRect = node.getBoundingClientRect();
    if (rowRect.top < treeRect.top) s.tree.scrollTop -= treeRect.top - rowRect.top;
    else if (rowRect.bottom > treeRect.bottom) s.tree.scrollTop += rowRect.bottom - treeRect.bottom;
    if (focus) node.focus({ preventScroll: true });
  }
  treeSearchLabel(s);
}

function toggleTreeBranch(s, path) {
  if (!s.parentPaths.has(path)) return;
  const wasCollapsed = isTreeCollapsed(s, path);
  if (s.collapseAll) {
    if (wasCollapsed) s.expandedPaths.add(path);
    else s.expandedPaths.delete(path);
  } else if (wasCollapsed) {
    s.collapsedPaths.delete(path);
  } else {
    s.collapsedPaths.add(path);
  }
  rebuildVisibleTree(s, true);
  renderTreeWindow(s, true);
  treeSearchLabel(s);
}

function setTreeExpanded(s, expand) {
  s.collapseAll = !expand;
  s.collapsedPaths = new Set();
  s.expandedPaths = new Set();
  rebuildVisibleTree(s, true);
  renderTreeWindow(s, true);
  treeSearchLabel(s);
}

function renderSelectionMarkers(s) {
  if (!s.treeMarkers) return;
  if (!s.selected.size || !s.treeFields?.length) {
    s.treeMarkers.replaceChildren();
    s.markerGroups = new Map();
    s.markerCycleByGroup = new Map();
    return;
  }
  const height = s.treeMarkers.clientHeight || s.tree.clientHeight || 1;
  const groups = groupSelectionMarkers(s.selected, s.fieldIndexByPath, s.treeFields, height);
  const nextGroups = new Map();
  const oldCycles = s.markerCycleByGroup || new Map();
  const markup = groups.map(({ bucket, paths }, slot) => {
    const id = String(bucket);
    nextGroups.set(id, paths);
    const first = s.fieldByPath.get(paths[0]);
    const name = first?.name || paths[0];
    const value = String(first?.value ?? '');
    const details = paths.slice(0, 10).map(path => {
      const field = s.fieldByPath.get(path);
      const label = String(field?.name || path).slice(0, 160);
      const current = String(field?.value ?? '');
      return `${label}: ${current.slice(0, 96)}`;
    });
    if (paths.length > details.length) details.push(`and ${paths.length - details.length} more selected fields`);
    const description = details.join('; ');
    const short = (value || name).slice(0, 22);
    const count = paths.length > 1 ? `<span class="tree-selection-marker-count">${paths.length}</span>` : '';
    const color = fieldColor(s, paths[0]);
    const slotCount = Math.max(1, Math.floor(height / 16));
    const top = slotCount <= 1 ? height / 2 : 8 + bucket / (slotCount - 1) * Math.max(0, height - 16);
    const edge = bucket === 0 ? 'top' : bucket === slotCount - 1 ? 'bottom' : 'middle';
    return `<button type="button" class="tree-selection-marker" data-marker-id="${id}" data-field-path="${escapeHtml(paths[0])}" data-marker-edge="${edge}" data-marker-top="${Math.min(height, Math.max(0, top))}" data-field-color="${color}" title="${escapeHtml(description)}" aria-label="Selected field ${escapeHtml(description)}; ${paths.length} item${paths.length === 1 ? '' : 's'} in this marker"><span class="tree-selection-marker-tick" aria-hidden="true"></span><span class="tree-selection-marker-label">${escapeHtml(short)}</span>${count}</button>`;
  }).join('');
  s.markerGroups = nextGroups;
  s.markerCycleByGroup = new Map([...oldCycles].filter(([key]) => nextGroups.has(key)));
  s.treeMarkers.innerHTML = markup;
  for (const marker of s.treeMarkers.querySelectorAll('.tree-selection-marker')) {
    marker.style.top = `${marker.dataset.markerTop}px`;
    marker.style.setProperty('--field-color', marker.dataset.fieldColor);
  }
}

function renderTree(s) {
  const fields = s.latest?.fields || EMPTY_FIELDS;
  ensureTreeSurface(s);
  const indexChanged = s.treeFields !== fields;
  if (indexChanged) {
    const priorTopIndex = s.visibleFieldIndices?.[Math.floor(s.tree.scrollTop / TREE_ROW_HEIGHT)];
    const priorTopPath = priorTopIndex === undefined ? null : s.treeFields?.[priorTopIndex]?.path;
    const priorScrollTop = s.tree.scrollTop;
    const priorMatch = s.searchMatches?.[s.searchMatchCursor] || null;
    indexFields(s, fields);
    rebuildVisibleTree(s, false);
    refreshTreeSearchMatches(s, priorMatch);
    if (fields.length) {
      const anchorIndex = priorTopPath ? s.fieldIndexByPath.get(priorTopPath) : undefined;
      const anchorPosition = anchorIndex === undefined ? undefined : s.visiblePositionByFieldIndex.get(anchorIndex);
      s.tree.scrollTop = anchorPosition === undefined
        ? Math.min(priorScrollTop, Math.max(0, s.visibleFieldIndices.length * TREE_ROW_HEIGHT - s.tree.clientHeight))
        : anchorPosition * TREE_ROW_HEIGHT;
    } else {
      s.tree.scrollTop = 0;
    }
    s.markerCycleByGroup = new Map();
  }
  const changed = indexChanged || s.treeWindowFields !== fields;
  if (!fields.length) {
    s.treeWindowStart = -1;
    s.treeWindowEnd = -1;
    s.treeSpacer.style.height = '0px';
    s.tree.classList.remove('virtualized');
    s.treeWindow.style.position = 'static';
    s.treeWindow.style.transform = '';
    s.treeWindow.innerHTML = '<div class="tree-empty">No parsed fields are available for this result.</div>';
    s.treeWindowFields = fields;
    if (s.treeStatus) s.treeStatus.textContent = '';
    if (s.selectionCount) s.selectionCount.textContent = 'Multiple selections allowed';
    treeSearchLabel(s);
    renderSelectionMarkers(s);
    return;
  }
  renderTreeWindow(s, changed);
  treeSearchLabel(s);
  renderSelectionMarkers(s);
}
function openFieldEditor(s, field) {
  const edit = editMetadata(field);
  if (!edit) return;

  const dialog = editTemplate.content.firstElementChild.cloneNode(true);
  const q = selector => dialog.querySelector(selector);
  const control = q('.field-edit-control');
  const title = field.name || field.path;
  const kind = edit.kind;
  const options = Array.isArray(edit.options) ? edit.options : [];
  q('.field-edit-title').textContent = title;
  q('.field-edit-path').textContent = field.path;

  let input;
  if (kind === 'enum' || kind === 'choice' || kind === 'boolean') {
    input = document.createElement('select');
    input.className = 'field-edit-input field-option-list';
    input.size = Math.min(12, Math.max(4, options.length));
    const values = kind === 'boolean' ? (options.length ? options : ['true', 'false']) : options;
    for (const entry of values) {
      const value = typeof entry === 'object' ? String(entry.value ?? entry.name ?? '') : String(entry);
      const option = document.createElement('option');
      option.value = value;
      option.textContent = typeof entry === 'object' ? String(entry.label ?? entry.name ?? value) : value;
      input.append(option);
    }
  } else {
    input = document.createElement(kind === 'bits' || kind === 'octets' || kind === 'text' ? 'textarea' : 'input');
    input.className = 'field-edit-input';
    if (input.tagName === 'INPUT') {
      input.type = 'text';
      input.inputMode = kind === 'integer' ? 'numeric' : 'text';
    }
  }
  input.value = String(edit.current ?? field.value ?? '');
  input.id = `field-edit-value-${++nextEditControl}`;
  input.setAttribute('aria-label', `${title} value`);
  q('.field-edit-label').htmlFor = input.id;
  control.append(input);

  let integerRanges = [];
  if (kind === 'integer') {
    const declaredRanges = Array.isArray(edit.ranges) && edit.ranges.length ? edit.ranges : [[edit.min, edit.max]];
    integerRanges = declaredRanges.filter(range => Array.isArray(range) && range.length >= 2 && range[0] !== undefined && range[1] !== undefined);
    try {
      if (!integerRanges.length) throw new Error('No finite range');
      const ranges = integerRanges.map(([min, max]) => [BigInt(min), BigInt(max)]);
      const total = ranges.reduce((sum, [min, max]) => sum + max - min + 1n, 0n);
      const pageSize = 100n;
      const current = BigInt(input.value);
      let windowStart = 0n;
      let cursor = 0n;
      for (const [min, max] of ranges) {
        if (current >= min && current <= max) {
          windowStart = ((cursor + current - min) / pageSize) * pageSize;
          break;
        }
        cursor += max - min + 1n;
      }
      const choices = document.createElement('select');
      choices.className = 'field-integer-options';
      choices.size = 8;
      choices.setAttribute('aria-label', `${title} allowed integer values`);
      const pageStatus = document.createElement('span');
      pageStatus.className = 'integer-page-status';
      const previous = document.createElement('button');
      const next = document.createElement('button');
      for (const [button, label] of [[previous, 'Previous values'], [next, 'Next values']]) {
        button.type = 'button';
        button.className = 'button tertiary integer-page-button';
        button.textContent = label;
        control.insertBefore(button, input);
      }
      previous.hidden = total <= pageSize;
      next.hidden = total <= pageSize;
      control.insertBefore(choices, input);
      control.insertBefore(pageStatus, input);
      const renderPage = () => {
        choices.replaceChildren();
        let position = 0n;
        let rendered = 0;
        for (const [min, max] of ranges) {
          const count = max - min + 1n;
          if (windowStart < position + count && BigInt(rendered) < pageSize) {
            const firstIndex = windowStart > position ? windowStart - position : 0n;
            const available = pageSize - BigInt(rendered);
            const lastIndex = firstIndex + available - 1n < count - 1n ? firstIndex + available - 1n : count - 1n;
            for (let value = min + firstIndex; value <= min + lastIndex; value++) {
              const option = document.createElement('option');
              option.value = value.toString();
              option.textContent = value.toString();
              choices.append(option);
              rendered++;
            }
          }
          position += count;
        }
        choices.value = input.value;
        previous.disabled = windowStart === 0n;
        next.disabled = windowStart + pageSize >= total;
        pageStatus.textContent = `${windowStart + 1n}–${windowStart + BigInt(rendered)} of ${total} allowed values`;
      };
      previous.addEventListener('click', () => { windowStart = windowStart > pageSize ? windowStart - pageSize : 0n; renderPage(); });
      next.addEventListener('click', () => { windowStart = windowStart + pageSize; renderPage(); });
      choices.addEventListener('change', () => { input.value = choices.value; });
      input.addEventListener('input', () => { choices.value = input.value; });
      renderPage();
    } catch {
      // The text input remains available when the schema has no enumerable range.
    }
    input.setAttribute('aria-describedby', `${s.name.toLowerCase().replace(/\s/g, '-')}-edit-help`);
  }

  const help = q('.field-edit-help');
  help.id = `${s.name.toLowerCase().replace(/\s/g, '-')}-edit-help`;
  if (kind === 'integer') {
    help.textContent = integerRanges.length
      ? `Enter a whole number in the allowed range: ${integerRanges.map(([min, max]) => `${min}-${max}`).join(', ')}.`
      : 'Enter a whole number. The schema will validate its range.';
  } else if (kind === 'bits') {
    help.textContent = `${edit.input_hint || 'Enter a bit string using 0 and 1.'}${edit.min_length !== undefined || edit.max_length !== undefined ? ` Length: ${edit.min_length ?? 0} to ${edit.max_length ?? 'unbounded'} bits.` : ''}`;
  } else if (kind === 'octets') {
    help.textContent = `${edit.input_hint || 'Enter hexadecimal octets, with optional spaces.'}${edit.min_length !== undefined || edit.max_length !== undefined ? ` Length: ${edit.min_length ?? 0} to ${edit.max_length ?? 'unbounded'} octets.` : ''}`;
  } else if (kind === 'text') {
    help.textContent = `Enter the field text.${edit.min_length !== undefined || edit.max_length !== undefined ? ` Length: ${edit.min_length ?? 0} to ${edit.max_length ?? 'unbounded'} characters.` : ''}`;
  } else {
    help.textContent = 'Choose one of the values allowed by the schema.';
  }

  document.body.append(dialog);
  const apply = q('.field-edit-apply');
  const error = q('.field-edit-error');
  const previousStatus = { className: s.status.className, text: s.status.textContent };
  let pending = false;
  let failed = false;
  const submit = async () => {
    if (pending) return;
    const value = String(input.value);
    const snapshot = stateSnapshot(s);
    const revision = s.revision;
    const id = ++s.requestId;
    pending = true;
    failed = false;
    apply.disabled = true;
    error.textContent = '';
    status(s, 'pending', 'Applying field edit.');
    const body = {
      schema_release: snapshot.release,
      type: snapshot.type,
      ...(snapshot.module ? { module: snapshot.module } : {}),
      path: field.path,
      value,
      ...(s.mode === 'encode' ? { text: snapshot.input } : { hex: snapshot.input })
    };
    try {
      const response = await fetch('/api/edit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || `Edit returned ${response.status}`);
      if (!dialog.open || s.requestId !== id || s.revision !== revision) return;
      pending = false;
      failed = false;
      s.revision++;
      setEditorValue(s, s.mode === 'encode' ? (result.text ?? snapshot.input) : (result.hex ?? snapshot.input));
      const updatedSnapshot = stateSnapshot(s);
      updateFromResult(s, result, updatedSnapshot);
      dialog.close();
    } catch (cause) {
      if (dialog.open && s.requestId === id && s.revision === revision) {
        pending = false;
        failed = true;
        error.textContent = cause.message;
        status(s, 'error', 'Edit failed');
        apply.disabled = false;
        input.focus();
      }
    }
  };
  apply.addEventListener('click', submit);
  dialog.querySelector('form').addEventListener('submit', event => {
    if (event.submitter?.value === 'cancel') return;
    event.preventDefault();
    submit();
  });
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && (input.tagName === 'INPUT' || event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      submit();
    }
  });
  dialog.addEventListener('close', () => {
    if (pending) {
      s.requestId++;
    }
    if (pending || failed) {
      status(s, previousStatus.className.replace('result-status', '').trim(), previousStatus.text);
    }
    dialog.remove();
  });
  dialog.showModal();
  input.focus();
  input.select?.();
}
async function openExamples(s) {
  const dialog = examplesTemplate.content.firstElementChild.cloneNode(true);
  const q = selector => dialog.querySelector(selector);
  const search = q('.examples-search');
  const list = q('.examples-list');
  const more = q('.examples-more');
  const empty = q('.examples-empty');
  document.body.append(dialog);

  let items = [];
  let requestId = 0;
  let total = 0;

  async function load(offset = 0, append = false) {
    const id = ++requestId;
    const query = search.value.trim();
    const url = new URL('/api/examples', location.origin);
    if (query) url.searchParams.set('query', query);
    url.searchParams.set('schema_release', s.release.value);
    url.searchParams.set('limit', '100');
    url.searchParams.set('offset', String(offset));
    if (!append) {
      list.innerHTML = '<div class="examples-loading">Loading local examples…</div>';
      empty.hidden = true;
    }

    try {
      const response = await fetch(url);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not load examples');
      if (id !== requestId || !dialog.open || search.value.trim() !== query) return;
      total = data.total || 0;
      items = append ? [...items, ...(data.examples || [])] : (data.examples || []);
      render();
    } catch (cause) {
      if (id === requestId && dialog.open) list.textContent = cause.message;
    }
  }

  function render() {
    list.replaceChildren();
    empty.hidden = items.length > 0;
    for (const item of items) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'example-option';
      button.setAttribute('role', 'option');
      button.setAttribute('aria-selected', 'false');
      button.dataset.exampleId = item.id;
      button.innerHTML = `<strong>${escapeHtml(item.name)}</strong><span>${escapeHtml(item.module || '')} · ${escapeHtml(item.type || '')}</span><small>${escapeHtml(item.category || '')} · ${escapeHtml(item.profile || '')} · ${escapeHtml(schemaReleaseLabel(item.schema_release || item.release || ''))}</small>`;
      button.addEventListener('click', () => selectExample(button, item));
      list.append(button);
    }
    more.hidden = items.length >= total;
    more.textContent = `Load more (${items.length} of ${total})`;
  }

  async function selectExample(button, item) {
    button.disabled = true;
    try {
      const response = await fetch(`/api/example?id=${encodeURIComponent(item.id)}`);
      const example = await response.json();
      if (!response.ok) throw new Error(example.error || 'Could not load example');
      if (!dialog.open) return;
      s.release.value = example.release || item.release || s.release.value;
      s.reloadTypes?.();
      s.type.value = example.type || item.type || '';
      s.module.value = example.module || item.module || '';
      s.mode = 'encode';
      setEditorValue(s, example.text || '', { start: true });
      dialog.close();
      invalidate(s);
      request(s);
      s.editor.focus();
      s.editor.setSelectionRange(0, 0);
      s.editor.scrollTop = 0;
      s.editor.scrollLeft = 0;
    } catch (cause) {
      if (dialog.open) {
        button.disabled = false;
        button.title = cause.message;
      }
    }
  }

  const timer = debounce(() => load(), 180);
  search.addEventListener('input', timer);
  more.addEventListener('click', () => load(items.length, true));
  q('.examples-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => dialog.remove());
  search.addEventListener('keydown', event => {
    if (event.key === 'Escape') dialog.close();
  });
  dialog.showModal();
  search.focus();
  load();
}
function syncDiffLinks() {
  const state = fieldDiffState;
  if (!state) return;
  for (const row of state.list.querySelectorAll('.field-diff-row')) {
    const path = row.dataset.diffPath;
    const linked = (!state.left.has(path) || state.a.selected.has(path)) && (!state.right.has(path) || state.b.selected.has(path));
    row.classList.toggle('linked', linked);
    row.setAttribute('aria-pressed', String(linked));
  }
}
function fieldRanges(s,field) { return s.rangeByPath.get(field.path); }
function preserveTreeRowOffset(s, path) {
  const node = s.treeWindow?.querySelector(`.tree-node[data-field-path="${CSS.escape(path)}"]`);
  if (!node) return;
  const treeRect = s.tree.getBoundingClientRect();
  const row = node.closest('.tree-row');
  const offset = row.getBoundingClientRect().top - treeRect.top;
  const token = (s.treeAnchorToken || 0) + 1;
  s.treeAnchorToken = token;
  const restore = () => {
    if (s.treeAnchorToken !== token) return;
    const current = s.treeWindow?.querySelector(`.tree-row[data-row-path="${CSS.escape(path)}"]`);
    if (!current) return;
    const nextOffset = current.getBoundingClientRect().top - s.tree.getBoundingClientRect().top;
    s.tree.scrollTop += nextOffset - offset;
    renderTreeWindow(s);
  };
  if (typeof requestAnimationFrame === 'function') requestAnimationFrame(restore);
  else setTimeout(restore, 0);
}
function toggleField(s,path) { s.hovered=null;if(typeof preserveTreeRowOffset==='function')preserveTreeRowOffset(s,path);s.markerCycleByGroup=new Map();if(s.selected.has(path))s.selected.delete(path);else s.selected.add(path);renderTree(s);renderBytes(s,path);syncDiffLinks(); }
function setField(s,path,on=true) { if(!path)return;if(typeof preserveTreeRowOffset==='function')preserveTreeRowOffset(s,path);s.markerCycleByGroup=new Map();if(on)s.selected.add(path);else s.selected.delete(path);renderTree(s);renderBytes(s,path);syncDiffLinks(); }
function byteSelections(s,visibleIndexes) {
  const selected=selectedFields(s);
  const hovered=s.hovered?s.fieldByPath.get(s.hovered):null;
  const active=hovered?[...selected.filter(f=>f.path!==hovered.path),hovered]:selected,result=new Map();
  for(const index of visibleIndexes)result.set(index,Array.from({length:8},()=>[]));
  for(const field of active)for(const [start,end] of fieldRanges(s,field))for(const index of visibleIndexes){
    const bits=result.get(index);if(end<=index*8||start>=(index+1)*8)continue;
    for(let pos=Math.max(start,index*8);pos<Math.min(end,(index+1)*8);pos++)bits[pos-index*8].push({color:fieldColor(s,field.path),path:field.path,hovered:field.path===s.hovered});
  }
  return result;
}
const BYTE_ROW_HEIGHT = 30;
const BYTE_OVERSCAN = 4;
const BYTE_VIRTUAL_THRESHOLD = 120;

function ensureByteSurface(s) {
  if (s.byteWindow) return;
  s.byteView.innerHTML = '';
  s.byteSpacer = document.createElement('div');
  s.byteSpacer.className = 'byte-spacer';
  s.byteWindow = document.createElement('div');
  s.byteWindow.className = 'byte-window';
  s.byteView.append(s.byteSpacer, s.byteWindow);
  s.byteView.tabIndex = 0;
  if (!s.byteScrollHandler) {
    s.byteScrollHandler = () => renderByteWindow(s);
    s.byteView.addEventListener('scroll', s.byteScrollHandler);
  }
  if (typeof ResizeObserver !== 'undefined' && !s.byteResizeObserver) {
    s.byteResizeObserver = new ResizeObserver(() => renderByteWindow(s));
    s.byteResizeObserver.observe(s.byteView);
  }
}

function visibleByteBounds(s, bytes) {
  if (bytes.length <= BYTE_VIRTUAL_THRESHOLD) return [0, bytes.length];
  const first = Math.floor(s.byteView.scrollTop / BYTE_ROW_HEIGHT);
  const visible = Math.ceil((s.byteView.clientHeight || BYTE_ROW_HEIGHT * 8) / BYTE_ROW_HEIGHT);
  return [
    Math.max(0, first - BYTE_OVERSCAN),
    Math.min(bytes.length, first + visible + BYTE_OVERSCAN),
  ];
}

function renderByteWindow(s, force = false) {
  const bytes = s.latest?.bytesData || [];
  if (!s.byteWindow || !bytes.length) return false;
  const [start, end] = visibleByteBounds(s, bytes);
  if (!force && start === s.byteWindowStart && end === s.byteWindowEnd) return false;
  s.byteWindowStart = start;
  s.byteWindowEnd = end;
  s.byteSpacer.style.height = `${bytes.length * BYTE_ROW_HEIGHT}px`;
  s.byteWindow.style.transform = `translateY(${start * BYTE_ROW_HEIGHT}px)`;
  const rows = [];
  for (let index = start; index < end; index++) {
    const hex = bytes[index].toString(16).padStart(2, '0').toUpperCase();
    const bits = bytes[index].toString(2).padStart(8, '0');
    const bitHtml = bits.split('').map((bit, bitIndex) => `<span class="wire-bit" title="bit ${index * 8 + bitIndex}">${bit}</span>`).join('');
    rows.push(`<div class="wire-row" data-byte-index="${index}" aria-label="Byte ${index}: ${hex}"><span class="wire-offset">${String(index).padStart(4, '0')}</span><span class="wire-hex">${hex}</span><span class="wire-bits">${bitHtml}</span></div>`);
  }
  s.byteWindow.innerHTML = rows.join('');
  updateWireRows(s);
  return true;
}

function updateWireRows(s) {
  const bytes = s.latest?.bytesData || [];
  if (!s.byteWindow || !bytes.length) return;
  const [start, end] = [s.byteWindowStart || 0, s.byteWindowEnd || 0];
  const visibleIndexes = Array.from({ length: Math.max(0, end - start) }, (_, offset) => start + offset);
  const marks = byteSelections(s, visibleIndexes);
  for (const row of s.byteWindow.querySelectorAll('.wire-row')) {
    const index = Number(row.dataset.byteIndex);
    const bits = marks.get(index);
    if (!bits) continue;
    const signature = bits.map(overlap => overlap.map(mark => `${s.fieldIndexByPath?.get(mark.path) ?? mark.path}:${mark.hovered ? 'h' : 's'}`).join(',')).join('|');
    if (row.dataset.markSignature === signature) continue;
    row.dataset.markSignature = signature;
    const allMarks = bits.flat();
    const colors = [...new Set(allMarks.map(item => item.color))];
    const shownPaths = [];
    const seenPaths = new Set();
    for (const mark of allMarks) {
      if (seenPaths.has(mark.path)) continue;
      seenPaths.add(mark.path);
      shownPaths.push(mark.path);
      if (shownPaths.length === 8) break;
    }
    row.classList.toggle('in-range', allMarks.length > 0);
    row.title = shownPaths.join(', ') || 'No selected field covers this byte';
    row.setAttribute('aria-label', `Byte ${index}: ${bytes[index].toString(16).padStart(2, '0').toUpperCase()}${allMarks.length ? `; selected fields ${row.title}` : ''}`);
    const hex = row.querySelector('.wire-hex');
    hex.style.removeProperty('background');
    if (colors.length) {
      const stops = colors.map((color, i) => `color-mix(in srgb,${color} 28%,transparent) ${i * 100 / colors.length}% ${(i + 1) * 100 / colors.length}%`);
      hex.style.setProperty('background', `linear-gradient(90deg,${stops.join(',')})`);
    }
    row.querySelectorAll('.wire-bit').forEach((bit, bitIndex) => {
      const overlap = bits[bitIndex];
      const color = overlap.at(-1)?.color;
      bit.classList.toggle('marked', overlap.length > 0);
      bit.classList.toggle('hovered', overlap.some(mark => mark.hovered));
      bit.title = `bit ${index * 8 + bitIndex}${overlap.length ? ` · ${overlap.map(mark => mark.path).slice(0, 8).join(', ')}` : ''}`;
      bit.style.removeProperty('background');
      bit.style.removeProperty('--bit-color');
      if (color) bit.style.setProperty('--bit-color', color);
      if (overlap.length > 1) {
        const stripes = overlap.map((item, i) => `${item.color} ${i * 100 / overlap.length}% ${(i + 1) * 100 / overlap.length}%`);
        bit.style.setProperty('background', `linear-gradient(90deg,${stripes.join(',')})`);
      }
    });
  }
}

function renderBytes(s, revealPath = null) {
  const bytes = s.latest?.bytesData || [];
  if (!s.latest) {
    s.byteView.innerHTML = '<div class="byte-empty">Bytes will appear here.</div>';
    s.byteWindow = null;
    s.byteSpacer = null;
    s.byteData = null;
    s.byteWindowStart = -1;
    s.byteWindowEnd = -1;
    return;
  }
  if (!bytes.length) {
    s.byteView.innerHTML = '<div class="byte-empty">No bytes in this result.</div>';
    s.byteWindow = null;
    s.byteData = bytes;
    s.byteWindowStart = -1;
    s.byteWindowEnd = -1;
    return;
  }
  ensureByteSurface(s);
  if (s.byteData !== bytes) {
    s.byteData = bytes;
    s.byteView.scrollTop = 0;
    s.byteWindowStart = -1;
    s.byteWindowEnd = -1;
  }
  if (revealPath) {
    const field = s.fieldByPath?.get(revealPath);
    const firstRange = field && fieldRanges(s, field)[0];
    if (firstRange) {
      const byteIndex = Math.floor(firstRange[0] / 8);
      s.byteView.scrollTop = Math.max(0, byteIndex * BYTE_ROW_HEIGHT - Math.floor(s.byteView.clientHeight / 2));
    }
  }
  if (!renderByteWindow(s)) updateWireRows(s);
}
function renderSession(s) {
  const enc=s.mode==='encode';
  s.inputTitle.textContent=enc?'ASN.1 value':'Encoded bytes'; s.inputKicker.textContent=enc?'ASN.1 INPUT':'BYTE INPUT'; s.inputHint.textContent=enc?'ASN.1 value notation':'Hexadecimal · spaces and line breaks allowed';
  s.editor.setAttribute('aria-label',`${s.name} ${enc?'ASN.1 value':'hexadecimal bytes'}`); s.editor.placeholder=enc?'Enter an ASN.1 value to encode':'00 00 00';
  s.inputFoot.textContent=enc?'Edit a value to encode it':'Edit bytes to decode them'; s.count.textContent=enc?`${s.editor.value.length} chars`:`${s.editor.value.replace(/\s/g,'').length} hex chars`;
  s.outputTitle.textContent=enc?'Encoded bytes':'Decoded ASN.1 value'; s.outputKicker.textContent=enc?'WIRE OUTPUT':'DECODED VALUE'; s.wirePanel.hidden=false;
  s.el.querySelectorAll('.mode').forEach(b=>{const active=b.dataset.mode===s.mode;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
  renderTree(s);renderBytes(s);
}
function invalidate(s) {
  s.revision++;
  s.update?.cancel();
  s.stateInvalidated = true;
  const other = sessions.find(item => item !== s);
  if (other?.hovered) {
    other.hovered = null;
    renderBytes(other);
  }
  s.latest = null;
  s.selected.clear();
  s.hovered = null;
  s.copy.disabled = true;
  s.download.disabled = true;
  s.cPanel.hidden = true;
  s.copyC.disabled = true;
  s.result.textContent = '';
  s.meta.textContent = '';
  renderSession(s);
  status(s, 'pending', 'Updating…');
  refreshFieldDiff();
}

function request(s) {
  s.update?.cancel();
  const data = stateSnapshot(s);
  if (s.latest && !s.latest.error && s.latest.revision === s.revision) return;
  const alreadyInvalidated = s.stateInvalidated;
  s.stateInvalidated = false;
  const id = ++s.requestId;
  const revision = s.revision;
  s.latest = null;
  s.selected.clear();
  s.copy.disabled = true;
  s.download.disabled = true;
  s.copyC.disabled = true;
  s.cPanel.hidden = true;
  s.result.textContent = '';
  s.meta.textContent = '';
  if (!alreadyInvalidated) {
    renderSession(s);
    refreshFieldDiff();
  }
  if (!data.input.trim()) {
    status(s, '', 'Waiting for input');
    return;
  }
  if (s.mode === 'decode' && !data.type) {
    status(s, 'error', 'Choose an ASN.1 type to decode');
    return;
  }
  status(s, 'pending', s.mode === 'encode' ? 'Encoding.' : 'Decoding.');
  const body = {
    schema_release: data.release,
    ...(data.type ? { type: data.type } : {}),
    ...(data.module ? { module: data.module } : {}),
    [s.mode === 'encode' ? 'text' : 'hex']: data.input,
  };
  fetch(`/api/${s.mode}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).then(async response => {
    if (!current(s, id, revision)) return;
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || `Codec returned ${response.status}`);
    if (!current(s, id, revision)) return;
    updateFromResult(s, result, data);
  }).catch(error => {
    if (!current(s, id, revision)) return;
    s.latest = { snapshot: data, revision, error: error.message, fields: EMPTY_FIELDS };
    s.result.textContent = error.message;
    s.cPanel.hidden = true;
    s.copyC.disabled = true;
    status(s, 'error', 'Codec error');
    renderSession(s);
    refreshFieldDiff();
  });
}
const quickSamples = {
  umts: [
    ['blocks NumberOfTransportBlocks ::= large : 512', 'fdc0', 'NumberOfTransportBlocks', 'InformationElements'],
    ['blocks NumberOfTransportBlocks ::= one : NULL', '40', 'NumberOfTransportBlocks', 'InformationElements']
  ],
  lte: [
    ["value EUTRA-RRC-Definitions.RRCConnectionRequest ::= {\n  criticalExtensions rrcConnectionRequest-r8 : {\n    ue-Identity s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H },\n    establishmentCause mo-Signalling,\n    spare '0'B\n  }\n}", '2b5c68acf118', 'RRCConnectionRequest', 'EUTRA-RRC-Definitions'],
    ["value EUTRA-RRC-Definitions.RRCConnectionRequest ::= {\n  criticalExtensions rrcConnectionRequest-r8 : {\n    ue-Identity s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H },\n    establishmentCause emergency,\n    spare '0'B\n  }\n}", '2b5c68acf100', 'RRCConnectionRequest', 'EUTRA-RRC-Definitions']
  ],
  'nb-iot': [
    ["value NBIOT-RRC-Definitions.RRCConnectionRequest-NB ::= {\n  criticalExtensions rrcConnectionRequest-r13 : {\n    ue-Identity-r13 s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H },\n    establishmentCause-r13 mo-Signalling,\n    earlyContentionResolution-r14 FALSE,\n    cqi-NPDCCH-r14 candidateRep-F,\n    spare '00000000000000000'B\n  }\n}", '0ad71a2b3c42600000', 'RRCConnectionRequest-NB', 'NBIOT-RRC-Definitions'],
    ["value NBIOT-RRC-Definitions.RRCConnectionRequest-NB ::= {\n  criticalExtensions rrcConnectionRequest-r13 : {\n    ue-Identity-r13 s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H },\n    establishmentCause-r13 mo-Data,\n    earlyContentionResolution-r14 FALSE,\n    cqi-NPDCCH-r14 candidateRep-F,\n    spare '00000000000000000'B\n  }\n}", '0ad71a2b3c44600000', 'RRCConnectionRequest-NB', 'NBIOT-RRC-Definitions']
  ],
  nr: [
    ["value NR-RRC-Definitions.RRCSetupRequest ::= {\n  rrcSetupRequest {\n    ue-Identity randomValue : '001001000110100010101100111100010011010'B,\n    establishmentCause mo-Data,\n    spare '0'B\n  }\n}", '923456789a40', 'RRCSetupRequest', 'NR-RRC-Definitions'],
    ["value NR-RRC-Definitions.RRCSetupRequest ::= {\n  rrcSetupRequest {\n    ue-Identity randomValue : '001001000110100010101100111100010011010'B,\n    establishmentCause mo-Signalling,\n    spare '0'B\n  }\n}", '923456789a30', 'RRCSetupRequest', 'NR-RRC-Definitions']
  ]
};
const nb13QuickSamples = [
  ["value NBIOT-RRC-Definitions.RRCConnectionRequest-NB ::= {\n  criticalExtensions rrcConnectionRequest-r13 : {\n    ue-Identity-r13 s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H },\n    establishmentCause-r13 mo-Signalling,\n    spare '0000000000000000000000'B\n  }\n}", '0ad71a2b3c42000000', 'RRCConnectionRequest-NB', 'NBIOT-RRC-Definitions'],
  ["value NBIOT-RRC-Definitions.RRCConnectionRequest-NB ::= {\n  criticalExtensions rrcConnectionRequest-r13 : {\n    ue-Identity-r13 s-TMSI : { mmec 'AD'H, m-TMSI '71A2B3C4'H },\n    establishmentCause-r13 mo-Data,\n    spare '0000000000000000000000'B\n  }\n}", '0ad71a2b3c44000000', 'RRCConnectionRequest-NB', 'NBIOT-RRC-Definitions']
];
function loadQuickSample(session, index) {
  session.quickSampleIndex = index;
  session.quickSampleStandard = session.standard.value;
  session.quickSampleRelease = session.release.value;
  const [text, hex, type, module] = quickSampleFor(session.standard.value, session.release.value, index);
  loadSessionSample(session, text, hex, type, module);
}
function quickSampleFor(standard, release, index) {
  if (standard === 'nb-iot' && release === 'nb-iot-r13') {
    return nb13QuickSamples[index];
  }
  return quickSamples[standard][index];
}
function isCurrentQuickSample(session, allowPreviousStandard = false) {
  const sampleStandard = session.quickSampleStandard || session.standard.value;
  const sampleRelease = session.quickSampleRelease || session.release.value;
  const index = session.quickSampleIndex;
  if (index === undefined) return false;
  const sample = quickSampleFor(sampleStandard, sampleRelease, index);
  if (!sample) return false;
  const [text, hex, type, module] = sample;
  return (allowPreviousStandard || (sampleStandard === session.standard.value && sampleRelease === session.release.value)) && session.type.value === type && session.module.value === module &&
    session.editor.value === (session.mode === 'encode' ? text : hex);
}
function loadSessionSample(session, text, hex, type, module) {
  session.type.value = type;
  session.module.value = module;
  setEditorValue(session, session.mode === 'encode' ? text : hex, { start: true });
  invalidate(session);
  request(session);
}

function createSession(index) {
  const el=template.content.firstElementChild.cloneNode(true), q=selector=>el.querySelector(selector), s={standard:q('.standard'),name:`Session ${index+1}`,mode:'encode',requestId:0,revision:0,latest:null,selected:new Set(),collapsedPaths:new Set(),expandedPaths:new Set(),collapseAll:false,treeSearchQuery:'',searchMatches:[],searchMatchSet:new Set(),searchMatchCursor:-1,searchCollapseSnapshot:null,markerGroups:new Map(),markerCycleByGroup:new Map(),el,root:el,release:q('.release'),type:q('.type'),module:q('.module'),editor:q('.input-editor'),result:q('.result-view'),tree:q('.parsed-tree'),treeFilter:q('.tree-filter'),treeMatchCount:q('.tree-match-count'),treeSearchPrev:q('.tree-search-prev'),treeSearchNext:q('.tree-search-next'),treeExpandAll:q('.tree-expand-all'),treeCollapseAll:q('.tree-collapse-all'),treeMarkers:q('.tree-selection-markers'),treeStatus:q('.tree-virtual-status'),selectionCount:q('.selection-count'),byteView:q('.byte-inspector'),wirePanel:q('.wire-panel'),workGrid:q('.work-grid'),resizeGrip:q('.resize-grip'),resultActions:q('.result-actions'),status:q('.result-status'),meta:q('.result-meta'),inputTitle:q('.input-title'),inputKicker:q('.input-kicker'),inputHint:q('.input-hint'),inputFoot:q('.input-foot'),outputTitle:q('.output-title'),outputKicker:q('.output-kicker'),count:q('.input-count'),copy:q('.copy'),download:q('.download')};
  s.workGrid.id=`session-${index+1}-work-grid`;
  s.resizeGrip.setAttribute('aria-controls',s.workGrid.id);
  s.resizeGrip.setAttribute('aria-keyshortcuts','ArrowUp ArrowDown Shift+ArrowUp Shift+ArrowDown');
  q('.session-name').textContent=s.name;
  function populateReleases(){
    const options = releaseOptionsFor(s.standard.value);
    s.release.replaceChildren(...options.map(([value, label]) => new Option(label, value)));
  }
  function applyStandard(){populateReleases();s.type.value='';s.module.value='';s.selected.clear();s.collapsedPaths.clear();s.expandedPaths.clear();s.treeFilter.value='';s.treeSearchQuery='';s.searchMatches=[];s.searchMatchSet.clear();invalidate(s);}
  populateReleases(); const list=q('.type-list'),id=`rrc-types-${index+1}`;list.id=id;s.type.setAttribute('list',id);let loaded='';let typeReq=0;
  async function loadTypes(){const release=s.release.value;if(loaded===release)return;loaded=release;const req=++typeReq;list.replaceChildren();try{const response=await fetch(`/api/types?schema_release=${encodeURIComponent(release)}`);if(!response.ok)return;const data=await response.json();if(req!==typeReq||release!==s.release.value)return;for(const item of data.types||[]){const o=document.createElement('option');o.value=item.type;o.label=item.module?`${item.module} · ${item.type}`:item.type;list.append(o);}}catch{}}
  s.reloadTypes=()=>{loaded='';loadTypes();};
  loadTypes(); const update=debounce(()=>request(s));s.update=update;s.editor.addEventListener('input',()=>{invalidate(s);update();});
  s.standard.addEventListener('change',()=>{const replaceSample=isCurrentQuickSample(s,true),sampleIndex=s.quickSampleIndex??0;applyStandard();loaded='';loadTypes();if(replaceSample)loadQuickSample(s,sampleIndex);else update();});
  s.release.addEventListener('change',()=>{const replaceSample=isCurrentQuickSample(s,true),sampleIndex=s.quickSampleIndex??0;loaded='';loadTypes();if(replaceSample)loadQuickSample(s,sampleIndex);else{invalidate(s);update();}});
  s.type.addEventListener('input',()=>{invalidate(s);update();});
  s.module.addEventListener('input',()=>{invalidate(s);update();});
  el.querySelectorAll('.mode').forEach(button=>button.addEventListener('click',()=>{
    if(s.mode===button.dataset.mode)return;
    const replaceSample=isCurrentQuickSample(s),sampleIndex=s.quickSampleIndex;
    s.mode=button.dataset.mode;
    if(replaceSample)loadQuickSample(s,sampleIndex);
    else{invalidate(s);request(s);}
  }));
  q('.local-examples').addEventListener('click',()=>openExamples(s));
  q('.sample-large').addEventListener('click',()=>loadQuickSample(s,0));
  q('.sample-small').addEventListener('click',()=>loadQuickSample(s,1));
  q('.import-text').addEventListener('click',()=>q('.file-text').click());q('.import-bytes').addEventListener('click',()=>q('.file-bytes').click());
  q('.file-text').addEventListener('change',async e=>{const f=e.target.files[0];if(f){try{s.mode='encode';s.editor.value=await f.text();invalidate(s);request(s);}catch(error){status(s,'error',`Could not read file: ${error.message}`);}}e.target.value='';});
  q('.file-bytes').addEventListener('change',async e=>{const f=e.target.files[0];if(f){try{const hex=f.name.toLowerCase().endsWith('.hex')?await f.text():Array.from(new Uint8Array(await f.arrayBuffer()),x=>x.toString(16).padStart(2,'0')).join(' ');s.mode='decode';s.editor.value=hex;invalidate(s);request(s);}catch(error){status(s,'error',`Could not read file: ${error.message}`);}}e.target.value='';});
  s.cPanel=q('.c-output-panel');s.cOutput=q('.c-output-view');s.copyC=q('.copy-c');s.copy.addEventListener('click',()=>navigator.clipboard?.writeText(s.result.textContent));s.copyC.addEventListener('click',()=>navigator.clipboard?.writeText(s.cOutput.textContent));s.download.addEventListener('click',()=>{if(!s.latest||s.latest.error||s.mode!=='encode')return;const bytes=Uint8Array.from(s.latest.bytesData);const url=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'})),a=document.createElement('a');a.href=url;a.download=`session-${index+1}.uper`;a.click();URL.revokeObjectURL(url);});
  const grip=s.resizeGrip;let resizeStart=null;
  grip.addEventListener('pointerdown',event=>{if(event.button!==0)return;const cssHeight=parseFloat(getComputedStyle(s.workGrid).getPropertyValue('--work-height'))||760;resizeStart={y:event.clientY,height:cssHeight};grip.setPointerCapture(event.pointerId);event.preventDefault();});
  grip.addEventListener('pointermove',event=>{if(!resizeStart)return;const next=Math.max(720,Math.min(1800,resizeStart.height+event.clientY-resizeStart.y));s.workGrid.style.setProperty('--work-height',`${next}px`);});
  grip.addEventListener('pointerup',()=>{resizeStart=null;});grip.addEventListener('pointercancel',()=>{resizeStart=null;});
  grip.addEventListener('keydown',event=>{if(!['ArrowUp','ArrowDown'].includes(event.key))return;event.preventDefault();const step=event.shiftKey?80:24,height=(parseFloat(getComputedStyle(s.workGrid).getPropertyValue('--work-height'))||760)+(event.key==='ArrowDown'?step:-step);s.workGrid.style.setProperty('--work-height',`${Math.max(720,Math.min(1800,height))}px`);});
  renderSession(s);sessionsRoot.append(el);if(index===0)sessionsRoot.append(fieldDiff.parentElement);sessions.push(s);return s;
}
createSession(0);createSession(1);

function comparable() {
  const [a,b]=sessions;
  const readyA=a.latest&&!a.latest.error&&a.latest.revision===a.revision;
  const readyB=b.latest&&!b.latest.error&&b.latest.revision===b.revision;
  if(!readyA||!readyB)return null;
  const x=a.latest,y=b.latest;
  return x.schema_release===y.schema_release&&x.module===y.module&&x.type===y.type&&x.fields.length&&y.fields.length?{a,b,x,y}:null;
}
const DIFF_ROW_HEIGHT = 62;
const DIFF_OVERSCAN = 4;
const DIFF_VIRTUAL_THRESHOLD = 120;

function diffRowMarkup(row, index, total) {
  const name = (row.l || row.r).name || row.path;
  const leftValue = row.l ? String(row.l.value ?? '') : '-';
  const rightValue = row.r ? String(row.r.value ?? '') : '-';
  return `<button type="button" class="field-diff-row ${row.kind}" data-diff-path="${escapeHtml(row.path)}" aria-posinset="${index + 1}" aria-setsize="${total}" aria-label="${row.label} ${escapeHtml(row.path)}"><span class="diff-state">${row.label}</span><span class="diff-name">${escapeHtml(name)}<small>${escapeHtml(row.path)}</small></span><span class="diff-value" title="${escapeHtml(leftValue)}">${escapeHtml(leftValue)}</span><span class="diff-value" title="${escapeHtml(rightValue)}">${escapeHtml(rightValue)}</span><span class="diff-ranges">${displayRanges(row.l)} <b>/</b> ${displayRanges(row.r)}</span></button>`;
}

function renderDiffWindow(state, force = false) {
  const { rows, list } = state;
  if (!list) return;
  const virtual = rows.length > DIFF_VIRTUAL_THRESHOLD;
  list.classList.toggle('virtualized', virtual);
  const first = Math.floor(list.scrollTop / DIFF_ROW_HEIGHT);
  const visible = Math.ceil((list.clientHeight || DIFF_ROW_HEIGHT * 5) / DIFF_ROW_HEIGHT);
  const start = virtual ? Math.max(0, first - DIFF_OVERSCAN) : 0;
  const end = virtual ? Math.min(rows.length, first + visible + DIFF_OVERSCAN) : rows.length;
  if (!force && start === state.start && end === state.end) return;

  const oldHoverPath = state.hoverPath;
  state.start = start;
  state.end = end;
  state.spacer.style.height = virtual ? `${rows.length * DIFF_ROW_HEIGHT}px` : '0px';
  state.window.style.position = virtual ? 'absolute' : 'static';
  state.window.style.transform = virtual ? `translateY(${start * DIFF_ROW_HEIGHT}px)` : '';
  state.window.innerHTML = rows.slice(start, end).map((row, offset) => diffRowMarkup(row, start + offset, rows.length)).join('');
  for (const row of state.window.querySelectorAll('.field-diff-row')) {
    row.style.setProperty('--diff-color', fieldColor(state.a, row.dataset.diffPath));
  }
  if (oldHoverPath && !rows.slice(start, end).some(row => row.path === oldHoverPath)) {
    state.hoverPath = null;
    state.a.hovered = null;
    state.b.hovered = null;
    renderBytes(state.a);
    renderBytes(state.b);
  }
  syncDiffLinks();
  state.status.textContent = virtual
    ? `Showing rows ${start + 1}–${end} of ${rows.length}. Scroll to inspect the full comparison.`
    : `${rows.length} compared fields`;
}

function ensureDiffEvents() {
  if (fieldDiffEventsBound) return;
  fieldDiffEventsBound = true;
  fieldDiff.addEventListener('pointerover', event => {
    const state = fieldDiffState;
    const row = event.target.closest('.field-diff-row');
    if (!state || !row || row.contains(event.relatedTarget) || state.hoverPath === row.dataset.diffPath) return;
    state.hoverPath = row.dataset.diffPath;
    state.a.hovered = state.left.has(state.hoverPath) ? state.hoverPath : null;
    state.b.hovered = state.right.has(state.hoverPath) ? state.hoverPath : null;
    renderBytes(state.a, state.a.hovered);
    renderBytes(state.b, state.b.hovered);
  });
  fieldDiff.addEventListener('pointerout', event => {
    const state = fieldDiffState;
    const row = event.target.closest('.field-diff-row');
    if (!state || !row || row.contains(event.relatedTarget) || state.hoverPath !== row.dataset.diffPath) return;
    state.hoverPath = null;
    state.a.hovered = null;
    state.b.hovered = null;
    renderBytes(state.a);
    renderBytes(state.b);
  });
  fieldDiff.addEventListener('click', event => {
    const state = fieldDiffState;
    const row = event.target.closest('.field-diff-row');
    if (!state || !row) return;
    const path = row.dataset.diffPath;
    const selectedA = !state.left.has(path) || state.a.selected.has(path);
    const selectedB = !state.right.has(path) || state.b.selected.has(path);
    const select = !(selectedA && selectedB);
    setField(state.a, path, select && state.left.has(path));
    setField(state.b, path, select && state.right.has(path));
  });
}

function refreshFieldDiff() {
  const match = comparable();
  if (!match) {
    for (const session of sessions) {
      if (session.hovered) {
        session.hovered = null;
        renderBytes(session);
      }
    }
    fieldDiffState = null;
    fieldDiff.hidden = true;
    fieldDiff.innerHTML = '';
    return;
  }

  const { a, b, x, y } = match;
  const left = a.fieldByPath;
  const right = b.fieldByPath;
  const paths = new Set(left.keys());
  for (const path of right.keys()) paths.add(path);
  const directKinds = new Map();
  const nestedPaths = new Set();

  for (const path of paths) {
    const l = left.get(path), r = right.get(path);
    const kind = !l ? 'added' : !r ? 'removed' : l.value === r.value ? 'equal' : 'changed';
    directKinds.set(path, kind);
    if (kind !== 'equal') {
      for (let i = 0; i < path.length; i++) {
        if ('.['.includes(path[i])) nestedPaths.add(path.slice(0, i));
      }
    }
  }
  const grouped = { changed: [], added: [], removed: [], nested: [], equal: [] };
  let changes = 0;
  for (const path of paths) {
    const l = left.get(path), r = right.get(path), direct = directKinds.get(path);
    const nested = direct !== 'added' && direct !== 'removed' && nestedPaths.has(path);
    if (direct !== 'equal' && !nestedPaths.has(path)) changes++;
    const kind = nested ? 'nested' : direct;
    grouped[kind].push({ path, l, r, kind, label: nested ? 'contains changes' : direct });
  }
  const rows = Object.values(grouped).flat();

  fieldDiff.hidden = false;
  fieldDiff.innerHTML = `<div class="diff-heading"><div><span class="eyebrow">FIELD COMPARISON · ${changes} FIELD ${changes === 1 ? 'CHANGE' : 'CHANGES'}</span><h2>Resolved ${escapeHtml(x.module)} · ${escapeHtml(x.type)}</h2><p>${escapeHtml(schemaReleaseLabel(x.schema_release))} schema · select a row to link each session's own bit ranges</p></div><div class="diff-legend"><span class="equal">Equal</span><span class="changed">Changed</span><span class="added">Added</span><span class="removed">Removed</span></div></div><div class="field-diff-head"><span>Status</span><span>Field</span><span>${escapeHtml(a.name)}</span><span>${escapeHtml(b.name)}</span><span>Bit ranges · A / B</span></div><div class="field-diff-rows" role="list" aria-label="Field comparison rows"><div class="diff-spacer"></div><div class="diff-window"></div></div><div class="diff-virtual-status" aria-live="off"></div>`;
  const list = fieldDiff.querySelector('.field-diff-rows');
  fieldDiffState = {
    a, b, left, right, rows, list,
    spacer: list.querySelector('.diff-spacer'),
    window: list.querySelector('.diff-window'),
    status: fieldDiff.querySelector('.diff-virtual-status'),
    start: -1, end: -1, hoverPath: null,
  };
  ensureDiffEvents();
  const state = fieldDiffState;
  list.addEventListener('scroll', () => {
    if (fieldDiffState === state && fieldDiff.contains(list)) renderDiffWindow(state);
  });
  renderDiffWindow(fieldDiffState, true);
}
const serviceStatus=document.querySelector('#service-status');
let healthCheckInFlight=false;
let backendHealthState='checking';
function showBackendHealth(state,label){
  if(backendHealthState===state)return;
  backendHealthState=state;
  serviceStatus.textContent=label;
  serviceStatus.classList.remove('checking','ok','error');
  serviceStatus.classList.add(state);
}
async function checkBackendHealth(){
  if(healthCheckInFlight||document.visibilityState==='hidden')return;
  healthCheckInFlight=true;
  const controller=new AbortController();
  const timeoutId=setTimeout(()=>controller.abort(),1800);
  try{
    const response=await fetch('/api/health',{method:'GET',cache:'no-store',signal:controller.signal});
    if(!response.ok)throw new Error(`Health check returned ${response.status}`);
    const health=await response.json();
    if(health?.status!=='ok')throw new Error('Health check response was not healthy');
    showBackendHealth('ok','Backend online');
  }catch{
    showBackendHealth('error','Backend unresponsive');
  }finally{
    clearTimeout(timeoutId);
    healthCheckInFlight=false;
  }
}
void checkBackendHealth();
setInterval(()=>void checkBackendHealth(),5000);
document.addEventListener('visibilitychange',()=>{
  if(document.visibilityState==='visible')void checkBackendHealth();
});
