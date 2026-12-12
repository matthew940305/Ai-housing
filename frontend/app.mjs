import {createApi} from './api.mjs';

const api = createApi();
const FIELDS = '租金 押金 付款方式 管理費 水費 電費 房型 坪數 樓層 地址 最短租期 可否開伙 可否養寵物 性別限制 設備 其他 來源網址 離中興距離'.split(' ');
const $ = id => document.getElementById(id);
const state = {all: [], visible: [], selected: new Set(), draft: null, preview: null,
  validated: false, busy: false, requestId: null, listVersion: 0, allLoaded: false};
const FAVORITES_KEY = 'ai-housing-favorites';
const SUBSIDY_LABELS = {yes: '可申請租補', no: '不可申請租補', unknown: '租補待確認'};

function readFavorites() {
  try {
    const ids = JSON.parse(localStorage.getItem(FAVORITES_KEY));
    return new Set(Array.isArray(ids) ? ids.filter(id => typeof id === 'string') : []);
  } catch {
    return new Set();
  }
}
const favorites = readFavorites();

function subsidyLabel(record) {
  return SUBSIDY_LABELS[record.features?.rent_subsidy] || SUBSIDY_LABELS.unknown;
}

function subsidySelect(record) {
  const select = element('select');
  select.append(new Option('依房源資料判讀', ''), ...Object.entries(SUBSIDY_LABELS).map(([value, label]) => new Option(label, value)));
  select.value = record.rent_subsidy ?? '';
  return select;
}

function element(tag, className = '', text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = String(text);
  return node;
}
function asText(value) {
  if (Array.isArray(value)) return value.join('、');
  if (value === undefined || value === null || value === '') return '未揭露';
  return typeof value === 'object' ? JSON.stringify(value) : String(value);
}
function title(record) {
  return typeof record.extra_fields?.title === 'string' ? record.extra_fields.title : record.fields.房型 || '房源';
}
function errorText(error) {
  return [error.message, ...(error.details || []).map(detail =>
    [detail.index == null ? '' : `第 ${detail.index + 1} 筆`, detail.field, detail.message].filter(Boolean).join(' · '))].join('\n');
}
function notify(message, type = '') {
  $('notice').textContent = message;
  $('notice').className = 'notice ' + type;
  $('notice').hidden = !message;
}
function connection(ok) {
  $('connection').textContent = ok ? '已連線資料庫' : '後端未連線';
  $('connection').className = 'status ' + (ok ? 'ok' : 'error');
}
function tab(name) {
  for (const page of ['list', 'import']) {
    $('page-' + page).hidden = page !== name;
    $('tab-' + page).classList.toggle('active', page === name);
    if (page === name) $('tab-' + page).setAttribute('aria-current', 'page');
    else $('tab-' + page).removeAttribute('aria-current');
  }
  window.scrollTo(0, 0);
}
function currentFilters() {
  const form = new FormData($('filters'));
  const filters = Object.fromEntries(form.entries());
  filters.amenities = form.getAll('amenities');
  filters.include_unknown = $('filter-unknown').checked;
  return filters;
}
function roomOptions() {
  const current = $('filter-room').value;
  const options = [...new Set(state.all.map(record => record.fields.房型))].sort((a, b) => a.localeCompare(b, 'zh-TW'));
  $('filter-room').replaceChildren(new Option('全部房型', ''), ...options.map(value => new Option(value, value)));
  $('filter-room').value = options.includes(current) ? current : '';
}
async function loadListings(refreshAll = false) {
  const version = ++state.listVersion;
  $('results-label').textContent = '正在讀取房源…';
  $('list-error').hidden = true;
  $('property-grid').classList.add('loading');
  try {
    if (refreshAll || !state.allLoaded) {
      const all = await api.list();
      if (version !== state.listVersion) return;
      state.all = all.properties;
      state.allLoaded = true;
      roomOptions();
      state.selected = new Set([...state.selected].filter(id => state.all.some(record => record.id === id)));
      $('total-count').textContent = state.all.length;
      $('hero-total').textContent = state.all.length;
      $('hero-subsidy').textContent = state.all.filter(record => record.features?.rent_subsidy === 'yes').length;
    }
    const result = await api.list(currentFilters());
    if (version !== state.listVersion) return;
    state.visible = result.properties;
    connection(true);
    renderListings();
  } catch (error) {
    if (version !== state.listVersion) return;
    state.visible = [];
    $('property-grid').replaceChildren();
    $('empty-state').hidden = true;
    $('comparison').hidden = true;
    $('results-label').textContent = '未能讀取房源';
    $('list-error').textContent = errorText(error);
    $('list-error').hidden = false;
    if (!error.code) connection(false);
  } finally {
    if (version === state.listVersion) $('property-grid').classList.remove('loading');
  }
}
function warningDetails(warnings) {
  const details = element('details');
  details.append(element('summary', '', `資料提醒 ${warnings.length} 項`));
  const list = element('ul', 'warning-list');
  for (const warning of warnings) list.append(element('li', '', [warning.field, warning.message].filter(Boolean).join('：')));
  details.append(list);
  return details;
}
function allFields(fields) {
  const list = element('dl', 'card-specs');
  for (const key of FIELDS) {
    const entry = element('div');
    entry.append(element('dt', '', key), element('dd', '', asText(fields[key])));
    list.append(entry);
  }
  return list;
}
function updateFavoriteCount() {
  $('hero-favorites').textContent = state.all.filter(record => favorites.has(record.id)).length;
}

function favoriteButton(record) {
  const button = element('button', 'favorite-button');
  button.type = 'button';
  const update = () => {
    const saved = favorites.has(record.id);
    button.textContent = saved ? '♥' : '♡';
    button.setAttribute('aria-pressed', String(saved));
    button.setAttribute('aria-label', `${saved ? '取消收藏' : '收藏'}：${title(record)}`);
    button.title = saved ? '取消收藏' : '收藏房源';
  };
  update();
  button.addEventListener('click', () => {
    if (favorites.has(record.id)) favorites.delete(record.id);
    else favorites.add(record.id);
    try { localStorage.setItem(FAVORITES_KEY, JSON.stringify([...favorites])); } catch { /* 仍可在本頁收藏 */ }
    update();
    updateFavoriteCount();
    if ($('filter-favorites').checked) renderListings();
  });
  return button;
}

function subsidyEditor(record) {
  const details = element('details', 'subsidy-editor');
  const form = element('form');
  const label = element('label', '', '租補狀態');
  const select = subsidySelect(record);
  const save = element('button', 'button secondary', '儲存租補');
  save.type = 'submit';
  label.append(select);
  form.append(label, save);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    save.disabled = select.disabled = true;
    try {
      await api.update(record.id, {rent_subsidy: select.value || null});
      notify('已更新租補狀態。', 'success');
      await loadListings(true);
    } catch (error) {
      notify(errorText(error), 'error');
    } finally {
      save.disabled = select.disabled = false;
    }
  });
  details.append(element('summary', '', '編輯租補狀態'), form);
  return details;
}

function renderListings() {
  const favoritesOnly = $('filter-favorites').checked;
  const displayed = favoritesOnly ? state.visible.filter(record => favorites.has(record.id)) : state.visible;
  updateFavoriteCount();
  $('results-label').textContent = `顯示 ${displayed.length} 筆／全部 ${state.all.length} 筆房源`;
  $('empty-state').hidden = displayed.length > 0;
  const isEmpty = state.all.length === 0;
  $('empty-heading').textContent = isEmpty ? '還沒有保存的房源' : '沒有符合條件的房源';
  $('empty-message').textContent = isEmpty ? '從「匯入房源」貼上 Blue 產生的 JSON，確認後就會出現在這裡。'
    : favoritesOnly ? '取消「只看收藏」可以查看其他房源。點房源卡右上角的愛心即可收藏。' : '試試放寬預算或清除條件。';
  $('empty-import').hidden = !isEmpty;
  const cards = displayed.map(record => {
    const card = element('article', 'panel property-card');
    card.dataset.propertyId = record.id;
    const top = element('div', 'card-top');
    const badges = element('div', 'card-badges');
    const subsidy = record.features?.rent_subsidy;
    badges.append(element('span', 'status ' + (subsidy === 'yes' ? 'ok' : ''), subsidyLabel(record)),
      element('span', 'status ' + (record.reviewed ? 'ok' : 'warning'), record.reviewed ? '已核對' : '尚未核對'));
    top.append(badges, favoriteButton(record));
    const heading = element('div');
    heading.append(element('h3', '', title(record)), element('p', 'card-address', asText(record.fields.地址)));
    const rent = element('div');
    const price = element('p', 'price' + (record.rent_monthly === null ? ' unknown' : ''),
      record.rent_monthly === null ? '月租待確認' : `NT$ ${record.rent_monthly.toLocaleString('zh-TW')}`);
    if (record.rent_monthly !== null) price.append(element('small', '', '元／月'));
    rent.append(price, element('p', 'rent-text', `租金文字：${asText(record.fields.租金)}`));
    const specs = element('dl', 'card-specs');
    for (const key of ['坪數', '樓層', '水費', '電費', '可否養寵物', '離中興距離']) {
      const item = element('div');
      item.append(element('dt', '', key), element('dd', '', asText(record.fields[key])));
      specs.append(item);
    }
    const tags = element('div', 'tags');
    for (const item of record.fields.設備.filter(item => item.trim() !== '未揭露').slice(0, 4)) tags.append(element('span', 'tag', item));
    const details = element('details');
    details.append(element('summary', '', '查看完整 18 欄'), allFields(record.fields));
    const footer = element('div', 'card-footer');
    const checkLabel = element('label', 'check');
    const checkbox = element('input');
    checkbox.type = 'checkbox';
    checkbox.checked = state.selected.has(record.id);
    checkbox.setAttribute('aria-label', `加入比較：${title(record)}`);
    checkbox.addEventListener('change', () => {
      if (checkbox.checked && state.selected.size >= 4) {
        checkbox.checked = false;
        notify('一次最多比較 4 筆房源，請先取消其他勾選。');
        return;
      }
      if (checkbox.checked) state.selected.add(record.id);
      else state.selected.delete(record.id);
      compareCount();
      if (!$('comparison').hidden) renderComparison();
    });
    checkLabel.append(checkbox, document.createTextNode('加入比較'));
    footer.append(checkLabel);
    try {
      const url = new URL(record.fields.來源網址);
      if (['http:', 'https:'].includes(url.protocol)) {
        const link = element('a', '', '查看來源 ↗');
        link.href = url.href;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        footer.append(link);
      }
    } catch { /* 未揭露或不明來源只保留文字。 */ }
    card.append(top, heading, rent, specs);
    if (tags.childElementCount) card.append(tags);
    if (record.warnings.length) card.append(warningDetails(record.warnings));
    card.append(details, subsidyEditor(record), footer);
    return card;
  });
  $('property-grid').replaceChildren(...cards);
  compareCount();
  if (!$('comparison').hidden) renderComparison();
}
function compareCount() {
  $('compare-button').textContent = `比較已勾選房源（${state.selected.size}）`;
  $('compare-button').disabled = state.selected.size < 2;
}
function renderComparison() {
  const records = state.all.filter(record => state.selected.has(record.id));
  if (records.length < 2) {
    $('comparison').hidden = true;
    return;
  }
  const table = element('table');
  const thead = element('thead');
  const header = element('tr');
  header.append(element('th', '', '比較項目'), ...records.map(record => element('th', '', title(record))));
  thead.append(header);
  const tbody = element('tbody');
  for (const key of ['篩選用月租', '租金補貼', ...FIELDS]) {
    const row = element('tr');
    row.append(element('th', '', key));
    for (const record of records) row.append(element('td', '', key === '篩選用月租'
      ? (record.rent_monthly === null ? '待確認' : `${record.rent_monthly.toLocaleString('zh-TW')} 元／月`)
      : key === '租金補貼' ? subsidyLabel(record) : asText(record.fields[key])));
    tbody.append(row);
  }
  table.append(thead, tbody);
  $('comparison-table').replaceChildren(table);
  $('comparison').hidden = false;
}

function importError(error) {
  $('import-error').textContent = error ? errorText(error) : '';
  $('import-error').hidden = !error;
}
function updateCommitButton() {
  $('confirm-import').disabled = !state.validated || state.busy;
  $('commit-button').disabled = !state.validated || !$('confirm-import').checked || state.busy;
  $('preview-button').disabled = state.busy;
  $('revalidate-button').disabled = state.busy;
  $('load-sample').disabled = state.busy;
  $('raw-text').disabled = state.busy;
  $('ai-json').disabled = state.busy;
  $('json-file').disabled = state.busy;
  for (const control of $('drafts').querySelectorAll('input,textarea')) {
    if (!control.dataset.manualAmount) control.disabled = state.busy;
    else control.disabled = state.busy || !state.draft?.edits[Number(control.dataset.index)]?.hasOwnProperty('rent_monthly');
  }
}
function busy(value) {
  state.busy = value;
  $('commit-button').textContent = value ? '處理中…' : '確認並儲存';
  updateCommitButton();
}
function markDirty() {
  state.validated = false;
  state.requestId = null;
  $('confirm-import').checked = false;
  $('preview-status').textContent = '已修改，請重新檢查';
  $('preview-status').className = 'status warning';
  updateCommitButton();
}
function sourceChanged() {
  state.draft = null;
  state.preview = null;
  state.validated = false;
  state.requestId = null;
  $('drafts').replaceChildren();
  $('review-actions').hidden = true;
  $('review-placeholder').hidden = false;
  $('batch-note').hidden = true;
  $('preview-status').textContent = '輸入已更新，請預覽';
  $('preview-status').className = 'status';
  $('confirm-import').checked = false;
  importError(null);
  updateCommitButton();
}
async function previewInitial() {
  const jsonText = $('ai-json').value;
  if (!jsonText.trim()) {
    importError(new Error('請先貼上 Blue 產生的 JSON，或選擇 JSON 檔案。'));
    return;
  }
  sourceChanged();
  busy(true);
  try {
    const first = await api.preview({json_text: jsonText});
    const rawText = $('raw-text').value;
    state.draft = {json_text: jsonText,
      metadata: first.items.map(() => ({raw_text: first.count === 1 ? rawText : ''})),
      edits: first.items.map(() => ({fields: {}}))};
    const result = first.count === 1 && rawText ? await api.preview(state.draft) : first;
    if (first.count > 1 && rawText.trim()) {
      $('batch-note').textContent = `本次有 ${first.count} 筆房源。上方文章不會自動套用到整批；請在每筆房源的「對應原文」填入相關內容。`;
      $('batch-note').hidden = false;
    }
    acceptPreview(result);
    connection(true);
  } catch (error) {
    state.draft = null;
    importError(error);
  } finally {
    busy(false);
  }
}
function acceptPreview(result) {
  state.preview = result;
  state.validated = result.can_commit;
  state.requestId = null;
  $('confirm-import').checked = false;
  $('review-placeholder').hidden = true;
  $('review-actions').hidden = false;
  $('preview-status').textContent = result.can_commit ? `${result.count} 筆可保存，請核對內容` : '有錯誤，請先修正';
  $('preview-status').className = 'status ' + (result.can_commit ? 'ok' : 'error');
  renderDrafts();
  updateCommitButton();
}
function renderDrafts() {
  const rows = state.preview.items.map(item => {
    const index = item.index;
    const section = element('section', 'draft');
    section.setAttribute('aria-label', `第 ${index + 1} 筆房源`);
    section.append(element('h3', '', `第 ${index + 1} 筆房源`));
    if (item.errors.length) {
      const errors = element('ul', 'error-list');
      for (const error of item.errors) errors.append(element('li', '', [error.field, error.message].filter(Boolean).join('：')));
      section.append(errors);
    }
    if (!item.property) {
      section.append(element('p', 'helper', '此筆不是房源物件，請修正左側 JSON 後重新預覽。'));
      return section;
    }
    if (item.warnings.length) section.append(warningDetails(item.warnings));
    const grid = element('div', 'edit-grid');
    FIELDS.forEach((key, fieldIndex) => {
      const label = element('label', ['設備', '其他', '地址'].includes(key) ? 'wide' : '', key);
      const value = item.property.fields[key] ?? item.property.original_ai_fields[key] ?? '未揭露';
      const input = element(['設備', '其他', '地址'].includes(key) ? 'textarea' : 'input');
      input.id = `field-${index}-${fieldIndex}`;
      input.dataset.field = key;
      input.dataset.index = index;
      input.value = key === '設備' && Array.isArray(value) ? value.join('\n') : asText(value);
      input.maxLength = 20000;
      if (input.tagName === 'TEXTAREA') input.rows = key === '其他' ? 3 : 2;
      else input.type = 'text';
      if (item.errors.some(error => error.field === key)) input.classList.add('invalid');
      input.addEventListener('input', () => {
        state.draft.edits[index].fields[key] = key === '設備' ? input.value.split(/\r?\n/).filter(value => value.trim()) : input.value;
        markDirty();
      });
      label.append(input);
      if (key === '設備') label.append(element('span', 'helper', '每行一項設備；不會自動拆分逗號。'));
      grid.append(label);
    });
    section.append(grid);
    const subsidy = element('label', 'subsidy-draft', '租金補貼');
    const select = subsidySelect(item.property);
    select.addEventListener('change', () => {
      if (select.value) state.draft.edits[index].rent_subsidy = select.value;
      else delete state.draft.edits[index].rent_subsidy;
      markDirty();
    });
    subsidy.append(select, element('span', 'helper', `目前判讀：${subsidyLabel(item.property)}`));
    section.append(subsidy);
    const monthly = element('div', 'monthly-control');
    const manualLabel = element('label', 'check');
    const manual = element('input');
    manual.type = 'checkbox';
    manual.checked = Object.hasOwn(state.draft.edits[index], 'rent_monthly');
    manualLabel.append(manual, document.createTextNode('手動指定篩選用月租（空白代表清除）'));
    const amountLabel = element('label', '', '月租數值');
    const amount = element('input');
    amount.type = 'number';
    amount.min = '0';
    amount.max = '1000000000';
    amount.step = 'any';
    amount.id = `monthly-${index}`;
    amount.dataset.manualAmount = 'true';
    amount.dataset.index = index;
    amount.value = (manual.checked ? state.draft.edits[index].rent_monthly : item.property.rent_monthly) ?? '';
    amount.disabled = !manual.checked;
    amountLabel.append(amount);
    manual.addEventListener('change', () => {
      if (manual.checked) state.draft.edits[index].rent_monthly = amount.value === '' ? null : Number(amount.value);
      else delete state.draft.edits[index].rent_monthly;
      markDirty();
    });
    amount.addEventListener('input', () => {
      state.draft.edits[index].rent_monthly = amount.value === '' ? null : Number(amount.value);
      markDirty();
    });
    monthly.append(manualLabel, amountLabel, element('p', 'helper', '不勾選時由後端安全解析；範圍或不明金額保持待確認，不自行挑一個數字。'));
    section.append(monthly);
    const rawLabel = element('label', '', '此筆對應的原始文章');
    const raw = element('textarea');
    raw.id = `record-raw-${index}`;
    raw.rows = 3;
    raw.maxLength = 20000;
    raw.value = state.draft.metadata[index].raw_text;
    raw.addEventListener('input', () => { state.draft.metadata[index].raw_text = raw.value; markDirty(); });
    rawLabel.append(raw);
    const original = element('details');
    original.append(element('summary', '', '查看未修改的 AI JSON'), element('pre', '', JSON.stringify(item.property.original_ai_fields, null, 2)));
    section.append(rawLabel, original);
    return section;
  });
  $('drafts').replaceChildren(...rows);
}
async function revalidate() {
  if (!state.draft || state.busy) return;
  for (const input of $('drafts').querySelectorAll('input,textarea,select')) {
    if (!input.reportValidity()) return;
  }
  importError(null);
  busy(true);
  try {
    acceptPreview(await api.preview(state.draft));
  } catch (error) {
    state.validated = false;
    importError(error);
  } finally {
    busy(false);
  }
}
async function commit() {
  if (!state.validated || !$('confirm-import').checked || state.busy) return;
  importError(null);
  if (!state.requestId) state.requestId = crypto.randomUUID();
  const payload = {...state.draft, edits: state.draft.edits.map(edit => ({...edit, reviewed: true}))};
  busy(true);
  try {
    const saved = await api.commit(payload, state.requestId);
    state.draft = null;
    state.preview = null;
    state.validated = false;
    state.requestId = null;
    $('review-actions').hidden = true;
    $('drafts').replaceChildren();
    $('review-placeholder').textContent = '這批房源已保存，可回清單查看，或貼上新的 JSON 繼續匯入。';
    $('review-placeholder').hidden = false;
    $('preview-status').textContent = '已保存';
    $('filters').reset();
    notify(`${saved.replayed ? '這批房源先前已保存，沒有重複新增' : '已保存 ' + saved.count + ' 筆房源'}。`, 'success');
    tab('list');
    await loadListings(true);
  } catch (error) {
    importError(error);
    // 網路失敗時保留相同 requestId，按重試不會重複新增。
  } finally {
    busy(false);
  }
}
function loadSample() {
  $('raw-text').value = '【完全虛構示範】獨立套房6坪，3/5樓，月租8000元，押金2個月，每月繳，管理費0元，含水，電費依獨立電錶帳單；附冷氣、書桌，最短租1年，不可開伙、不可養寵物，性別不限。地址為虛構示範路A棟，原文自述離中興步行10分鐘（虛構）。';
  $('ai-json').value = JSON.stringify({租金: '8000元/月', 押金: '2個月', 付款方式: '每月繳', 管理費: '0元', 水費: '包含於租金', 電費: '依獨立電錶帳單', 房型: '獨立套房', 坪數: '6坪', 樓層: '3/5', 地址: '虛構示範路A棟（非真實地址）', 最短租期: '1年', 可否開伙: '不可', 可否養寵物: '不可', 性別限制: '不限', 設備: ['冷氣', '書桌'], 其他: '完全虛構示範，無真實聯絡人或電話', 來源網址: 'https://example.com/fake-property', 離中興距離: '原文自述步行10分鐘（虛構）'}, null, 2);
  sourceChanged();
}

$('tab-list').addEventListener('click', () => tab('list'));
for (const id of ['tab-import', 'open-import', 'empty-import']) $(id).addEventListener('click', () => tab('import'));
$('back-list').addEventListener('click', () => tab('list'));
$('refresh-list').addEventListener('click', () => loadListings(true));
$('filters').addEventListener('submit', event => { event.preventDefault(); loadListings(); });
$('filter-favorites').addEventListener('change', () => { if (state.allLoaded) renderListings(); });
$('reset-filters').addEventListener('click', () => { $('filters').reset(); loadListings(); });
$('compare-button').addEventListener('click', () => { renderComparison(); $('comparison').scrollIntoView({behavior: 'smooth'}); });
$('close-comparison').addEventListener('click', () => { $('comparison').hidden = true; });
$('preview-button').addEventListener('click', previewInitial);
$('revalidate-button').addEventListener('click', revalidate);
$('commit-button').addEventListener('click', commit);
$('confirm-import').addEventListener('change', updateCommitButton);
$('raw-text').addEventListener('input', sourceChanged);
$('ai-json').addEventListener('input', sourceChanged);
$('load-sample').addEventListener('click', loadSample);
$('json-file').addEventListener('change', async () => {
  const file = $('json-file').files[0];
  if (!file) return;
  if (file.size > 4194304) { importError(new Error('檔案過大，請控制 JSON 在 1,048,576 字元內。')); return; }
  try {
    const text = (await file.text()).replace(/^\uFEFF/, '');
    if (text.length > 1048576) throw new Error('JSON 超過 1,048,576 字元。');
    $('ai-json').value = text;
    sourceChanged();
  } catch (error) { importError(error); }
});

loadListings(true);
