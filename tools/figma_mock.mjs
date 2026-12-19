#!/usr/bin/env node
// clawhunt-2734 - deterministic in-memory Figma API mock.
//
// It executes the GENERATED files figma/plugin/code.js and figma/verify/code.js
// unmodified inside Node's vm, against an in-memory model of the small Figma
// plugin API surface they use. This checks that the builder really creates the
// page / 32 component sets / 64 Style=Line|Fill variants and that the verifier
// reads them back; it cannot replace running both plugins in Figma Desktop.
//
// Usage: node tools/figma_mock.mjs [--json out.json]
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(HERE);
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');

const PAGE_NAME = '图标组件';
const LIB = JSON.parse(read('figma/library.json'));
const ICON_MANIFEST = JSON.parse(read('icons/manifest.json'));
const EXPECTED_SETS = LIB.component_sets.map((s) => s.component_set);
const EXPECTED_VARIANTS = ['Style=Fill', 'Style=Line'];
const EXPECTED_OBJECTS = [...new Set(ICON_MANIFEST.map((m) => m.object))];

function makeNode(type, props = {}) {
  const node = {
    type,
    name: props.name === undefined ? '' : props.name,
    x: props.x === undefined ? 0 : props.x,
    y: props.y === undefined ? 0 : props.y,
    width: props.width === undefined ? 100 : props.width,
    height: props.height === undefined ? 100 : props.height,
    visible: props.visible === undefined ? true : props.visible,
    fills: [],
    strokes: [],
    children: [],
    parent: null,
  };
  node.appendChild = (child) => {
    if (!child || typeof child.type !== 'string') throw new Error('appendChild: not a node');
    if (child.parent) child.parent.removeChild(child);
    node.children.push(child);
    child.parent = node;
    return child;
  };
  node.removeChild = (child) => {
    const i = node.children.indexOf(child);
    if (i === -1) throw new Error('removeChild: not a child');
    node.children.splice(i, 1);
    child.parent = null;
  };
  return node;
}

function solidPaint(colorText) {
  if (colorText === 'currentColor') throw new Error('currentColor reached createNodeFromSvg unresolved');
  let hex = String(colorText).replace('#', '');
  if (hex.length === 3) hex = hex.split('').map((c) => c + c).join('');
  const num = parseInt(hex, 16);
  if (!Number.isFinite(num)) return { type: 'SOLID', color: { r: 0, g: 0, b: 0 }, opacity: 1 };
  return { type: 'SOLID', color: { r: ((num >> 16) & 255) / 255, g: ((num >> 8) & 255) / 255, b: (num & 255) / 255 }, opacity: 1 };
}

function parseAttrs(text) {
  const attrs = {};
  const re = /([A-Za-z_:][\w:.-]*)="([^"]*)"/g;
  let m;
  while ((m = re.exec(text))) attrs[m[1]] = m[2];
  return attrs;
}

// Reads the document, checks it against the model and the generated build
// artifacts. Deliberately strict about structure, loose about coordinates.
function assert(condition, message) {
  if (!condition) throw new Error(message);
}
function eq(actual, expected, message) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(message + ': expected ' + JSON.stringify(expected) + ', got ' + JSON.stringify(actual));
  }
}
function deepFreeze(v) {
  if (v && typeof v === 'object') {
    for (const k of Object.keys(v)) deepFreeze(v[k]);
    Object.freeze(v);
  }
  return v;
}

function createMock(opts = {}) {
  const state = {
    root: makeNode('DOCUMENT', { name: 'Document', width: 0, height: 0 }),
    currentPage: null,
    notifications: [],
    closed: false,
    closeMessage: null,
    svgInputs: [],
    counters: { createComponent: 0, combineAsVariants: 0, createNodeFromSvg: 0, createPage: 0, createEmptyPageCalls: 0, setCurrentPageAsync: 0 },
    ui: null,
    uiMessages: [],
    _closeWaiters: [],
    _uiWaiters: [],
  };

  function newPage(name) {
    const page = makeNode('PAGE', { name, width: 0, height: 0 });
    page.loadAsync = async () => { state.counters.pageLoads = (state.counters.pageLoads || 0) + 1; };
    return page;
  }
  function addPage(name) {
    const page = newPage(name);
    state.root.children.push(page);
    page.parent = state.root;
    return page;
  }

  if (opts.initial === 'content') {
    state.currentPage = addPage('Existing Page');
    state.currentPage.appendChild(makeNode('RECTANGLE', { name: 'pre-existing rectangle', width: 40, height: 40 }));
  } else {
    state.currentPage = addPage(opts.initialName || 'Page 1');
  }

  const figma = { apiVersion: '1.0.0' };
  Object.defineProperty(figma, 'root', { get: () => state.root });
  Object.defineProperty(figma, 'currentPage', {
    get: () => state.currentPage,
    set: (p) => { state.currentPage = p; },
  });

  figma.createPage = () => {
    state.counters.createPage += 1;
    return addPage('Page ' + (state.root.children.length + 1));
  };
  figma.setCurrentPageAsync = async (page) => {
    state.counters.setCurrentPageAsync += 1;
    if (!state.root.children.includes(page)) throw new Error('setCurrentPageAsync: page not in document');
    state.currentPage = page;
  };
  figma.createComponent = () => {
    state.counters.createComponent += 1;
    const comp = makeNode('COMPONENT', { name: 'Component', width: 100, height: 100 });
    comp.description = '';
    comp.fills = [];
    comp.strokes = [];
    comp.resize = (w, h) => { comp.width = w; comp.height = h; };
    comp.resizeWithoutConstraints = comp.resize;
    comp.clipsContent = true;
    state.currentPage.appendChild(comp);
    return comp;
  };
  figma.createNodeFromSvg = (svg) => {
    state.counters.createNodeFromSvg += 1;
    state.svgInputs.push(svg);
    if (typeof svg !== 'string' || !svg.startsWith('<svg')) throw new Error('createNodeFromSvg: not SVG text');
    const vb = /viewBox="([^"]+)"/.exec(svg);
    const nums = vb ? vb[1].trim().split(/[ ,]+/).map(Number) : [0, 0, 24, 24];
    const frame = makeNode('FRAME', { name: 'Vector', width: nums[2] || 24, height: nums[3] || 24 });
    frame.fills = [];
    frame.strokes = [];
    frame.clipsContent = true;
    const shapeRe = /<(path|circle|rect|ellipse|line|polyline|polygon)\b([^>]*?)\/?>/g;
    let m;
    while ((m = shapeRe.exec(svg))) {
      const tag = m[1];
      const attrs = parseAttrs(m[2]);
      const type = tag === 'circle' || tag === 'ellipse' ? 'ELLIPSE' : tag === 'rect' ? 'RECTANGLE' : 'VECTOR';
      const shape = makeNode(type, { name: tag, width: 24, height: 24 });
      if (attrs.fill && attrs.fill !== 'none' && attrs.fill !== 'transparent') shape.fills = [solidPaint(attrs.fill)];
      if (attrs.stroke && attrs.stroke !== 'none') shape.strokes = [solidPaint(attrs.stroke)];
      frame.appendChild(shape);
    }
    return frame;
  };
  figma.combineAsVariants = (components, parent) => {
    state.counters.combineAsVariants += 1;
    if (!Array.isArray(components) || components.length < 2) throw new Error('combineAsVariants: need components');
    if (!parent || parent.type !== 'PAGE') throw new Error('combineAsVariants: parent must be the page');
    for (const c of components) {
      if (!c || c.type !== 'COMPONENT') throw new Error('combineAsVariants: not a COMPONENT');
      if (c.parent !== parent) throw new Error('combineAsVariants: component is not a child of parent');
    }
    const props = {};
    for (const c of components) {
      const re = /([^=,]+)=([^,]+)(?:,\s*|$)/g;
      let m;
      let found = 0;
      while ((m = re.exec(c.name))) {
        found += 1;
        const key = m[1].trim();
        const value = m[2].trim();
        if (!props[key]) props[key] = { values: [] };
        if (!props[key].values.includes(value)) props[key].values.push(value);
      }
      if (!found) throw new Error('combineAsVariants: variant name has no =property: ' + c.name);
    }
    const minX = Math.min(...components.map((c) => c.x));
    const minY = Math.min(...components.map((c) => c.y));
    const maxX = Math.max(...components.map((c) => c.x + c.width));
    const maxY = Math.max(...components.map((c) => c.y + c.height));
    const firstIndex = Math.min(...components.map((c) => parent.children.indexOf(c)));
    for (const c of [...components]) parent.removeChild(c);
    const set = makeNode('COMPONENT_SET', { name: 'Component Set', width: maxX - minX, height: maxY - minY });
    set.description = '';
    set.variantGroupProperties = props;
    parent.children.splice(firstIndex, 0, set);
    set.parent = parent;
    set.x = minX;
    set.y = minY;
    for (const c of components) {
      set.appendChild(c);
      c.x -= minX;
      c.y -= minY;
      c.fills = [];
      c.strokes = [];
    }
    return set;
  };
  figma.notify = (message, options = {}) => {
    state.notifications.push({ message: String(message), error: !!options.error, timeout: options.timeout || null });
    return { cancel() {} };
  };
  figma.closePlugin = (message) => {
    if (state.closed) return;
    state.closed = true;
    state.closeMessage = message === undefined ? null : String(message);
    for (const w of state._closeWaiters.splice(0)) w.resolve(state.closeMessage);
  };
  figma.showUI = (html, options = {}) => {
    state.ui = { html: String(html), options };
  };
  figma.ui = {
    postMessage: (message) => {
      state.uiMessages.push(message);
      for (const w of state._uiWaiters.splice(0)) w.resolve(message);
    },
  };
  state.figma = figma;

  state.waitForClose = (timeoutMs = 5000) => new Promise((resolve, reject) => {
    if (state.closed) return resolve(state.closeMessage);
    const timer = setTimeout(() => reject(new Error('builder did not call figma.closePlugin(); notifications=' + JSON.stringify(state.notifications))), timeoutMs);
    state._closeWaiters.push({ resolve: (v) => { clearTimeout(timer); resolve(v); } });
  });
  state.waitForUiMessage = (timeoutMs = 5000) => new Promise((resolve, reject) => {
    if (state.uiMessages.length) return resolve(state.uiMessages[0]);
    const timer = setTimeout(() => reject(new Error('verifier did not post a UI report')), timeoutMs);
    state._uiWaiters.push({ resolve: (v) => { clearTimeout(timer); resolve(v); } });
  });
  return state;
}

const BUILDER_CODE = read('figma/plugin/code.js');
const VERIFIER_CODE = read('figma/verify/code.js');
const VERIFIER_HTML = read('figma/verify/ui.html');

async function runBuilder(state) {
  const context = vm.createContext({ figma: state.figma, console });
  const script = new vm.Script(BUILDER_CODE, { filename: 'figma/plugin/code.js' });
  const closed = state.waitForClose();
  script.runInContext(context, { timeout: 5000 });
  await closed;
  // Let any trailing promise continuations settle.
  await new Promise((r) => setImmediate(r));
}

async function runVerifier(state) {
  const context = vm.createContext({ figma: state.figma, __html__: VERIFIER_HTML, console });
  const script = new vm.Script(VERIFIER_CODE, { filename: 'figma/verify/code.js' });
  const posted = state.waitForUiMessage();
  script.runInContext(context, { timeout: 5000 });
  const msg = await posted;
  await new Promise((r) => setImmediate(r));
  return msg;
}

function snapshotPages(state) {
  return state.root.children.map((p) => ({ name: p.name, children: p.children.length }));
}

// Checks shared by every successful build.
function checkBuiltDocument(state, report, expectedPageCount) {
  assert(!state.notifications.some((n) => n.error), 'builder reported an error: ' + JSON.stringify(state.notifications));
  const success = state.notifications.filter((n) => !n.error).pop();
  assert(success, 'builder sent no success notification');
  assert(success.message.includes('32 个组件集 / 64 个组件'), 'success notification lacks expected counts: ' + success.message);
  assert(state.closed, 'builder did not close the plugin');
  assert(state.counters.createComponent === 64, 'createComponent calls ' + state.counters.createComponent + ', expected 64');
  assert(state.counters.createNodeFromSvg === 64, 'createNodeFromSvg calls ' + state.counters.createNodeFromSvg + ', expected 64');
  assert(state.counters.combineAsVariants === 32, 'combineAsVariants calls ' + state.counters.combineAsVariants + ', expected 32');
  eq(state.root.children.length, expectedPageCount, 'page count');
  const pages = state.root.children;
  const iconPages = pages.filter((p) => p.name === PAGE_NAME);
  eq(iconPages.length, 1, 'pages named ' + PAGE_NAME);
  const page = iconPages[0];
  assert(state.currentPage === page, 'builder did not leave the icon page current');
  eq(page.children.length, 32, 'top-level children on icon page');
  assert(page.children.every((n) => n.type === 'COMPONENT_SET'), 'a top-level child is not a COMPONENT_SET');
  eq(page.children.map((n) => n.name), EXPECTED_SETS, 'component set names / order');
  const setNames = new Set(page.children.map((n) => n.name));
  eq(setNames.size, 32, 'unique component set names');
  assert(page.children.every((n) => n.parent === page), 'component set parent link');

  LIB.component_sets.forEach((spec, i) => {
    const set = page.children[i];
    assert(typeof set.description === 'string' && set.description.length > 0, set.name + ': empty set description');
    eq(Object.keys(set.variantGroupProperties), ['Style'], set.name + ': variant properties');
    eq(set.variantGroupProperties.Style.values.slice().sort(), ['Fill', 'Line'], set.name + ': Style values');
    eq(set.children.length, 2, set.name + ': variant count');
    eq(set.children.map((c) => c.name).slice().sort(), EXPECTED_VARIANTS, set.name + ': variant names');
    const expectedX = LIB.layout.margin_x + (i % LIB.layout.columns) * LIB.layout.cell_w;
    const expectedY = LIB.layout.margin_y + Math.floor(i / LIB.layout.columns) * LIB.layout.cell_h;
    eq(set.x, expectedX, set.name + ': x');
    eq(set.y, expectedY, set.name + ': y');
    for (const comp of set.children) {
      assert(comp.type === 'COMPONENT' && comp.parent === set, set.name + ': variant not a COMPONENT child of the set');
      eq(comp.width, 24, set.name + '/' + comp.name + ': width');
      eq(comp.height, 24, set.name + '/' + comp.name + ': height');
      assert(comp.visible === true, set.name + '/' + comp.name + ': visibility');
      eq(comp.children.length, 1, set.name + '/' + comp.name + ': art holder count');
      const holder = comp.children[0];
      assert(holder.type === 'FRAME', set.name + '/' + comp.name + ': art holder type');
      eq([holder.x, holder.y], [0, 0], set.name + '/' + comp.name + ': art holder position');
      const shapes = holder.children;
      assert(shapes.length >= 1, set.name + '/' + comp.name + ': no vector artwork');
      assert(shapes.every((s) => ['VECTOR', 'ELLIPSE', 'RECTANGLE', 'LINE', 'POLYGON', 'POLYLINE'].includes(s.type)), set.name + '/' + comp.name + ': unexpected artwork type');
      const painted = shapes.filter((s) => s.fills.some((p) => p.type === 'SOLID' && p.visible !== false) || s.strokes.some((p) => p.type === 'SOLID' && p.visible !== false));
      assert(painted.length >= 1, set.name + '/' + comp.name + ': artwork is not painted');
      assert(painted.every((s) => {
        const ps = [...s.fills, ...s.strokes];
        return ps.every((p) => p.type !== 'SOLID' || (p.color.r === 0 && p.color.g === 0 && p.color.b === 0));
      }), set.name + '/' + comp.name + ': artwork is not solid black');
    }
  });

  // Each of the 64 createNodeFromSvg inputs must be exactly the delivered SVG
  // with currentColor resolved to #000000, in model order (line, fill per set).
  const expectedOrder = [];
  for (const spec of LIB.component_sets) for (const v of spec.variants) expectedOrder.push(v);
  eq(state.svgInputs.length, expectedOrder.length, 'SVG import call count');
  expectedOrder.forEach((v, i) => {
    const disk = read(v.file).trim();
    const expected = disk.split('currentColor').join('#000000');
    eq(state.svgInputs[i], expected, 'imported SVG #' + i + ' (' + v.file + ')');
    assert(disk.includes('currentColor'), v.file + ': source SVG should keep currentColor');
  });

  assert(report, 'no verifier report');
  eq(report.schema, 'clawhunt-figma-verify/1', 'verifier report schema');
  eq(report.plugin, 'clawhunt-2734-icon-verifier', 'verifier plugin name');
  eq(report.issues, [], 'verifier issues');
  assert(report.summary && report.summary.pass === true, 'verifier summary.pass is not true');
  eq(report.summary.componentSets, 32, 'verifier componentSets');
  eq(report.summary.components, 64, 'verifier components');
  eq(report.summary.variantProperty, 'Style', 'verifier variantProperty');
  eq(report.summary.variantValues, ['Line', 'Fill'], 'verifier variantValues');
  eq(report.pageCount, expectedPageCount, 'verifier pageCount');
  eq(report.iconPage.componentSetCount, 32, 'verifier iconPage.componentSetCount');
  eq(report.iconPage.topLevelTypes, { COMPONENT_SET: 32 }, 'verifier topLevelTypes');
  eq(report.iconPage.componentSetNames, EXPECTED_SETS, 'verifier componentSetNames');
  assert(report.iconPage.componentSets.every((s) => s.children.length === 2 && s.children.every((c) => c.type === 'COMPONENT')), 'verifier children structure');
  const first = report.iconPage.componentSets[0];
  eq(first.name, 'ic-home', 'verifier first set');
  assert(first.variantGroupProperties && first.variantGroupProperties.Style && first.variantGroupProperties.Style.values.slice().sort().join('|') === 'Fill|Line', 'verifier variantGroupProperties for ic-home');
  const artShapes = (c) => ['VECTOR', 'ELLIPSE', 'RECTANGLE', 'POLYGON', 'STAR', 'LINE', 'BOOLEAN_OPERATION'].reduce((n, k) => n + ((c.descendantTypes && c.descendantTypes[k]) || 0), 0);
  assert(report.iconPage.componentSets.every((s) => s.children.every((c) => c.width === 24 && c.height === 24 && c.paintedShapes > 0 && artShapes(c) > 0)), 'verifier variant geometry / artwork for all 64 components');
}

function checkModel() {
  assert(LIB.schema === 'clawhunt-figma-library/2', 'library schema');
  eq(LIB.page, { name: PAGE_NAME }, 'library page');
  eq(LIB.naming.variant_property, 'Style', 'library variant property');
  eq(LIB.naming.variant_values, ['Line', 'Fill'], 'library variant values');
  eq(LIB.counts, { pages: 1, objects: 32, component_sets: 32, variants_per_set: 2, components: 64 }, 'library counts');
  eq(LIB.component_sets.length, 32, 'library component set count');
  eq(new Set(LIB.component_sets.map((s) => s.component_set)).size, 32, 'library unique set names');
  eq(new Set(LIB.component_sets.map((s) => s.object)).size, 32, 'library unique object names');
  eq(ICON_MANIFEST.length, 64, 'icon manifest entries');
  eq(EXPECTED_OBJECTS.slice().sort(), LIB.component_sets.map((s) => s.object).slice().sort(), 'library objects vs manifest');
  for (const s of LIB.component_sets) {
    assert(s.component_set === 'ic-' + s.object, s.component_set + ': naming');
    eq(s.variants.map((v) => [v.name, v.figma_name, v.property_value]), [['line', 'Style=Line', 'Line'], ['fill', 'Style=Fill', 'Fill']], s.component_set + ': variants');
    for (const v of s.variants) {
      assert(v.file === 'icons/' + s.component_set + '-' + v.name + '.svg', v.file + ': naming');
      eq([v.width, v.height], [24, 24], v.file + ': size');
      const svg = read(v.file);
      assert(svg.includes('currentColor') && svg.includes('viewBox="0 0 24 24"'), v.file + ': source SVG currentColor/viewBox');
    }
  }
  for (const kind of ['plugin', 'verify']) {
    const manifest = JSON.parse(read('figma/' + kind + '/manifest.json'));
    assert(manifest.name === 'clawhunt-2734-icon-' + (kind === 'plugin' ? 'builder' : 'verifier'), kind + ': manifest name');
    eq(manifest.api, '1.0.0', kind + ': manifest api');
    eq(manifest.main, 'code.js', kind + ': manifest main');
    eq(manifest.editorType, ['figma'], kind + ': manifest editorType');
    eq(manifest.documentAccess, 'dynamic-page', kind + ': manifest documentAccess');
    eq(manifest.networkAccess, { allowedDomains: ['none'] }, kind + ': manifest networkAccess');
    assert(fs.existsSync(path.join(ROOT, 'figma', kind, 'code.js')), kind + ': code.js missing');
    assert(typeof manifest.id === 'string' && /^[0-9]+$/.test(manifest.id), kind + ': manifest id should be a numeric string');
  }
  {
    const ids = ['plugin', 'verify'].map((k) => JSON.parse(read('figma/' + k + '/manifest.json')).id);
    assert(new Set(ids).size === 2, 'builder and verifier manifests must have distinct ids');
  }
  eq(JSON.parse(read('figma/verify/manifest.json')).ui, 'ui.html', 'verify manifest ui');
  assert(VERIFIER_HTML.includes('figma-verify-report.json'), 'verifier UI lacks handoff filename');
  assert(VERIFIER_HTML.includes('navigator.clipboard'), 'verifier UI lacks clipboard copy');
  assert(BUILDER_CODE.includes('figma.combineAsVariants('), 'builder source lacks combineAsVariants call');
  assert(BUILDER_CODE.includes('figma.createComponent('), 'builder source lacks createComponent call');
  // The embedded payload is JSON, not a script: prove parity with icons/*.svg.
  const m = /^const ICONS = (\[[^\n]*\]);$/m.exec(BUILDER_CODE);
  assert(m, 'builder payload line not found');
  const embedded = JSON.parse(m[1]);
  eq(embedded.length, 32, 'embedded SVG payload objects');
  LIB.component_sets.forEach((s, i) => {
    eq(embedded[i].object, s.object, 'embedded order at ' + i);
    for (const v of s.variants) {
      // The embedded payload is the delivered SVG verbatim (currentColor preserved);
      // the builder resolves currentColor to #000000 only at createNodeFromSvg time.
      eq(embedded[i].svg[v.name], read(v.file).trim(), s.component_set + '/' + v.name + ': embedded SVG');
    }
  });
  return {
    schema: LIB.schema, page: LIB.page.name, component_sets: 32, variants_per_set: 2, components: 64,
    builder_code_bytes: Buffer.byteLength(BUILDER_CODE), builder_code_sha256: crypto.createHash('sha256').update(BUILDER_CODE).digest('hex'),
    verifier_code_sha256: crypto.createHash('sha256').update(VERIFIER_CODE).digest('hex'),
    svg_files: 64, builder_payload_matches_svgs: true,
  };
}

function deterministicReport(report) {
  return {
    schema: report.schema,
    plugin: report.plugin,
    apiVersion: report.apiVersion,
    pageCount: report.pageCount,
    pageNames: report.pageNames,
    iconPage: {
      name: report.iconPage.name,
      topLevelTypes: report.iconPage.topLevelTypes,
      componentSetCount: report.iconPage.componentSetCount,
      componentSetNames: report.iconPage.componentSetNames,
    },
    summary: report.summary,
    issues: report.issues,
  };
}

async function main() {
  const out = { schema: 'clawhunt-figma-mock/1', cases: [], model: null, observed: null };
  const cases = [];
  async function testCase(name, fn) {
    try {
      const detail = await fn();
      cases.push({ name, passed: true, detail: detail || null });
    } catch (err) {
      cases.push({ name, passed: false, error: err && err.stack ? err.stack : String(err) });
    }
  }

  await testCase('model-and-manifests', () => {
    out.model = checkModel();
    return 'library/model/manifest/SVG payload parity';
  });

  await testCase('builder-on-new-empty-page', async () => {
    const state = createMock({ initial: 'blank' });
    await runBuilder(state);
    const report = await runVerifier(state);
    assert(state.ui && state.ui.html === VERIFIER_HTML, 'verifier UI HTML not passed to showUI');
    assert(report.type === 'report' && report.pass === true, 'verifier UI pass flag');
    const parsed = JSON.parse(report.json);
    checkBuiltDocument(state, parsed, 1);
    eq(snapshotPages(state), [{ name: PAGE_NAME, children: 32 }], 'pages after fresh build');
    out.observed = deterministicReport(parsed);
    return 'empty Page 1 reused/renamed; 32 sets / 64 components; verifier PASS';
  });

  await testCase('builder-preserves-existing-content-page', async () => {
    const state = createMock({ initial: 'content' });
    await runBuilder(state);
    const report = await runVerifier(state);
    const parsed = JSON.parse(report.json);
    checkBuiltDocument(state, parsed, 2);
    eq(state.root.children[0].name, 'Existing Page', 'existing page name changed');
    eq(state.root.children[0].children.length, 1, 'existing page content changed');
    eq(state.root.children[0].children[0].type, 'RECTANGLE', 'existing content node type changed');
    assert(state.currentPage !== state.root.children[0], 'existing page is still current');
    eq(snapshotPages(state), [{ name: 'Existing Page', children: 1 }, { name: PAGE_NAME, children: 32 }], 'pages after build on non-empty page');
    return 'existing page preserved; new 图标组件 page created and made current';
  });

  await testCase('builder-repeat-run-guard', async () => {
    const state = createMock({ initial: 'blank' });
    await runBuilder(state);
    state.notifications.length = 0;
    state.closed = false;
    state.closeMessage = null;
    const before = JSON.stringify(snapshotPages(state));
    await runBuilder(state);
    assert(state.closed, 'second run did not close');
    const errs = state.notifications.filter((n) => n.error);
    eq(errs.length, 1, 'second-run error notifications');
    assert(errs[0].message.includes('已有内容'), 'second-run error message: ' + errs[0].message);
    assert(!state.notifications.some((n) => !n.error), 'second run sent success notification');
    eq(JSON.stringify(snapshotPages(state)), before, 'document changed on second run');
    assert(state.root.children[0].children.every((s) => s.type === 'COMPONENT_SET' && s.children.length === 2), 'second run damaged sets');
    return 'second run on populated 图标组件 page stops with error and changes nothing';
  });

  await testCase('verifier-reports-missing-variant', async () => {
    const state = createMock({ initial: 'blank' });
    await runBuilder(state);
    const home = state.root.children[0].children[0];
    home.children = home.children.filter((c) => c.name !== 'Style=Fill');
    const msg = await runVerifier(state);
    assert(msg.type === 'report' && msg.pass === false, 'verifier did not fail the damaged document');
    const parsed = JSON.parse(msg.json);
    assert(parsed.issues.some((s) => s.includes('ic-home: variants')), 'missing-variant issue not reported: ' + JSON.stringify(parsed.issues));
    eq(parsed.summary.pass, false, 'damaged summary.pass');
    eq(parsed.summary.components, 63, 'damaged components count');
    return 'verifier reports ic-home missing Style=Fill and pass=false';
  });

  out.cases = cases;
  const passed = cases.filter((c) => c.passed).length;
  out.passed = passed === cases.length;
  out.summary = { cases: cases.length, passed: passed };

  const jsonIdx = process.argv.indexOf('--json');
  if (jsonIdx !== -1 && process.argv[jsonIdx + 1]) {
    const target = path.resolve(process.argv[jsonIdx + 1]);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, JSON.stringify(out, null, 2) + '\n', 'utf8');
  }

  for (const c of cases) {
    if (c.passed) console.log('  ok    ' + c.name + ' - ' + c.detail);
    else console.log('  FAIL  ' + c.name + ' - ' + c.error.split('\n')[0]);
  }
  console.log('');
  if (out.model) console.log('model: ' + out.model.page + ': ' + out.model.component_sets + ' component sets / ' + out.model.components + ' components (Style=Line|Fill)');
  if (out.observed) console.log('mock verifier report (deterministic fields): ' + JSON.stringify({ pageCount: out.observed.pageCount, pageNames: out.observed.pageNames, topLevelTypes: out.observed.iconPage.topLevelTypes, summary: out.observed.summary }));
  console.log('figma_mock: ' + passed + '/' + cases.length + ' cases passed');
  console.log('NOTE: mock exercises generated code against an in-memory API; real Figma evidence is checked separately by tools/check_figma_real.py.');
  process.exit(out.passed ? 0 : 1);
}

main().catch((err) => {
  console.error('figma_mock harness error: ' + (err && err.stack ? err.stack : String(err)));
  process.exit(2);
});
