// Execute the actual session-save handler against an isolated in-memory store.
// No listener, credentials or Firestore connection is used.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '../..');
const source = fs.readFileSync(path.join(root, 'products/chat/index.js'), 'utf8');
const { sanitizeSessionMessages, fitSessionBytes } = require(path.join(root, 'products/chat/index.js'));
const start = source.indexOf('app.post("/api/sessions",');
const end = source.indexOf('app.delete("/api/sessions/:sessionId",', start);
if (start < 0 || end < 0) throw new Error('Session route boundaries not found');
let handler, document = null, beforeWrite = null;
const ref = {
  async get() { const snapshot = document && structuredClone(document); return { exists: !!snapshot, data: () => snapshot }; },
  async set(data, opts) {
    if (beforeWrite) { const hook = beforeWrite; beforeWrite = null; hook(); }
    document = opts?.merge ? { ...document, ...data } : structuredClone(data);
  }
};
const tree = { collection() { return tree; }, doc(id) { return id === 'session-1' ? ref : tree; } };
vm.runInNewContext(source.slice(start, end), {
  app: { post(...args) { handler = args.at(-1); } },
  verifyAppCheck() {}, verifyFirebaseAuth() {}, hybridRateLimiter() {},
  extractUid: () => 'fixture-user', db: tree, sanitizeSessionMessages, fitSessionBytes,
  boundedText: (v, n) => typeof v === 'string' ? v.slice(0, n).trim() : '',
  admin: { firestore: { FieldValue: { serverTimestamp: () => 1 } } }, structuredLog() {}
});
async function save(content, revision) {
  const res = { code: 200, status(c) { this.code = c; return this; }, json(b) { this.body = b; return this; } };
  await handler({ body: { sessionId: 'session-1', revision, messages: [{ role: 'user', content }] } }, res);
  return { status: res.code, body: res.body };
}
(async () => {
  await save('newer content', 200);
  const stale = await save('older content', 100);
  const results = { stale_revision_overwrites: { response: stale.status, content: document.messages[0].content, revision: document.revision } };
  beforeWrite = () => { document = { deleted: true, messages: [], ownerUid: 'fixture-user' }; };
  await save('in-flight save', 300);
  results.deletion_between_read_and_write_resurrects = { deleted: document.deleted, content: document.messages[0].content };
  const messages = Array.from({ length: 60 }, () => ({ role: 'assistant', content: 'क'.repeat(4000), data: { answer: 'क'.repeat(4000), answer_clean: 'क'.repeat(4000), premium: { direct_answer: 'क'.repeat(4000) } } }));
  const fitted = fitSessionBytes(sanitizeSessionMessages(messages), 900000);
  results.text_only_session_exceeds_byte_budget = { bytes: Buffer.byteLength(JSON.stringify(fitted), 'utf8'), budget: 900000 };
  fs.writeFileSync(path.join(__dirname, 'review-working-tree-session-results.json'), JSON.stringify(results, null, 2));
  console.log(JSON.stringify(results, null, 2));
})().catch(err => { console.error(err); process.exitCode = 1; });
