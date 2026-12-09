const assert = require('node:assert/strict');
const { webcrypto } = require('node:crypto');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = readFileSync(path.join(__dirname, '../alpha/studyseat/static/prototype.js'), 'utf8')
  .replace(/^import[^\n]+\n/, '')
  .replace(/void openSession\(\);\s*$/, '');

/* Run the live UI handlers without opening a socket or starting a browser. */
function liveUi(fetch) {
  let submitted;
  const action = {
    dataset: { bookingAction: 'cancel' },
    textContent: '取消预约',
    closest: () => ({ dataset: { record: 'booking-1' } }),
  };
  const nodes = new Map();
  function element(id) {
    if (!nodes.has(id)) nodes.set(id, {
      addEventListener(type, callback) { if (id === 'sheet-confirm' && type === 'click') submitted = callback; },
      classList: { toggle() {} },
      focus() {},
      isConnected: true,
    });
    return nodes.get(id);
  }
  const dialog = element('sheet');
  dialog.open = false;
  dialog.close = () => { dialog.open = false; };
  dialog.showModal = () => { dialog.open = true; };
  element('view').querySelectorAll = selector => selector === '[data-booking-action]' ? [action] : [];
  const context = vm.createContext({
    AbortSignal,
    // HTTP on a local network still provides getRandomValues, but not randomUUID.
    crypto: { getRandomValues: webcrypto.getRandomValues.bind(webcrypto) },
    document: { getElementById: element },
    window: { addEventListener() {} },
    fetch,
  });
  const run = code => vm.runInContext(code, context);
  run(source);
  return { run, action, element, submit: () => submitted({ currentTarget: element('sheet-confirm') }) };
}

test('live writes on LAN HTTP generate a key and reuse it when the first response is lost', async () => {
  const keys = [];
  const ui = liveUi(async (url, options) => {
    keys.push(JSON.parse(options.body).idempotency_key);
    if (keys.length === 1) throw new Error('connection reset');
    return { ok: true, json: async () => ({ data: { id: 'booking-1' } }) };
  });
  const book = () => ui.run("write('/reservations', { seat_id: 'lib-a101:A01' })");
  await assert.rejects(book(), { code: 'NETWORK_UNCERTAIN' });
  assert.equal((await book()).id, 'booking-1');
  await book();
  assert.match(keys[0], /^[0-9a-f]{32}$/);
  assert.equal(keys[1], keys[0]);
  assert.notEqual(keys[2], keys[0]);
});

test('late cancellation receipt leaves the current route dialog alone', async () => {
  let deliver;
  const response = new Promise(resolve => { deliver = resolve; });
  const ui = liveUi(() => response);
  ui.run(`
    page = 'bookings';
    records = [{ id: 'booking-1', status: 'PENDING_CHECKIN', room_name: 'A101', seat_label: 'A01' }];
    paintBookings();
  `);
  ui.action.onclick();
  const pending = ui.submit();
  ui.run(`
    dialog.close();
    page = 'home';
    ++routeVersion;
    showSheet({ title: '确认退出', content: '当前弹窗' });
  `);
  deliver({ ok: true, json: async () => ({ data: { id: 'booking-1', status: 'CANCELLED' } }) });
  await pending;
  assert.equal(ui.element('sheet-title').textContent, '确认退出');
  assert.equal(ui.element('sheet').open, true);
  assert.equal(ui.element('feedback').textContent, undefined);
});

test('seat conflict guidance asks the student to query again once', () => {
  const ui = liveUi();
  const message = ui.run(`
    errorText({
      code: 'RESERVATION_CONFLICT',
      message: '座位或本人在此时段已有预约，请重新查询。',
    })
  `);
  assert.equal(message.match(/请重新查询/g).length, 1);
  assert.match(message, /到“预约”查看/);
});
