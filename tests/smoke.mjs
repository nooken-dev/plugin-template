import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const file = new URL('../guest/target/wasm32-unknown-unknown/release/field_kit.wasm', import.meta.url);
const module = await WebAssembly.compile(await readFile(file));
assert.deepEqual(WebAssembly.Module.imports(module), []);
const launchApi = 1;
for (const path of ['field-kit/plugin.json', 'themes/field-kit-colors/plugin.json', 'themes/field-kit-interface/plugin.json']) {
    const manifest = JSON.parse(await readFile(new URL('../' + path, import.meta.url), 'utf-8'));
    assert.equal(manifest.api, launchApi, path);
}
const local = JSON.parse(await readFile(new URL('../local-extensions/field_kit_demo/manifest.json', import.meta.url), 'utf-8'));
assert.equal(local.build_api, launchApi);

async function send(event, data = {}, extra = {}) {
    // Nooken instantiates a fresh guest for each invocation.
    const { exports: guest } = await WebAssembly.instantiate(module);
    const input = Buffer.from(JSON.stringify({ api: launchApi, event, data, ...extra }));
    const address = guest.nooken_alloc(input.length);
    new Uint8Array(guest.memory.buffer, address, input.length).set(input);
    const packed = BigInt.asUintN(64, guest.nooken_event(address, input.length));
    if (packed === 0n) return null;
    const offset = Number(packed >> 32n);
    const length = Number(packed & 0xffffffffn);
    assert.ok(length <= 16_384);
    const reply = new Uint8Array(guest.memory.buffer, offset, length);
    return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(reply));
}

assert.equal((await send('enabled')).notice, 'Field Kit is ready.');
assert.deepEqual(await send('command', { command: 'ping' }), { notice: 'Signal received.', sound: 'star_chime' });
assert.equal(await send('command', { command: 'unknown' }), null);
assert.equal((await send('area_entered', { indoors: true })).notice, 'Field Kit detected an indoor area.');
assert.equal((await send('area_entered', { indoors: false })).notice, 'Field Kit detected an outdoor area.');
assert.equal((await send('item_used', { kind: 'file' })).notice, 'Field Kit recorded an item interaction.');
assert.equal((await send('walking_path_drawn', { points: [[0, 0], [50, 0]] })).notice, 'Walking drag recorded.');
assert.equal(await send('walking_path_drawn', { points: [[0, 0], [10, 10]] }), null);
assert.equal(await send('enabled', {}, { api: launchApi + 1 }), null);

const metrics = {
    cpu_percent: 12.3, memory_total_bytes: 4096, memory_available_bytes: 1024,
    disk_total_bytes: 1000, disk_available_bytes: 550,
};
const fullPath = Array.from({ length: 256 }, (_, index) => [index, -index]);
assert.equal((await send('walking_path_drawn', { points: fullPath }, { metrics })).notice, 'Walking drag recorded.');
assert.equal((await send('interval', {}, { metrics })).status, 'CPU 12% · RAM 25% free · Disk 55% free');
assert.equal((await send('interval', {}, { metrics, locale: 'pt_BR' })).status, 'CPU 12% · RAM 25% livre · Disco 55% livre');
assert.equal((await send('interval')).status, 'Field Kit · Metrics unavailable');

const note = await readFile(new URL('../field-note.nooknote', import.meta.url));
const fileData = { viewer: 'note', filename: 'field-note.nooknote', extension: 'nooknote', size: note.length };
const preview = (await send('file_open', { ...fileData, base64: note.toString('base64') }, { locale: 'pt_BR' })).preview;
assert.deepEqual(preview, { title: 'Nota de campo', text: note.toString('utf-8').replaceAll('\r\n', '\n') });
const longNote = Buffer.alloc(8192, 'a');
const truncated = await send('file_open', { ...fileData, base64: longNote.toString('base64'), truncated: true });
assert.equal(truncated.preview.text, 'a'.repeat(192) + '\n\n[…]');
const binaryNote = Buffer.alloc(8192, 255);
const binaryPreview = await send('file_open', { ...fileData, base64: binaryNote.toString('base64'), truncated: true });
assert.equal(binaryPreview.preview.text, '\uFFFD'.repeat(192) + '\n\n[…]');
assert.ok((await send('file_open', { ...fileData, base64: '!' })).preview.error);
console.log('Field Kit passed the Wasm ABI and all seven event checks.');
