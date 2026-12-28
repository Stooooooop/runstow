import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = file => fs.readFileSync(new URL('../docs/drill/' + file, import.meta.url), 'utf8');
const html = read('index.html');
const code = read('observed.js') + '\n' + read('drill.js');
function play(search = '') {
  class Tag {
    children = [];
    textContent = '';
    append(...items) { this.children.push(...items); }
    replaceChildren(...items) { this.children = items; }
    focus() {}
  }
  const tags = Object.fromEntries(Array.from(html.matchAll(/id="([^"]+)"/g), m => [m[1], new Tag()]));
  const document = {documentElement: {}, getElementById: id => tags[id], createElement: () => new Tag()};
  const window = {location: {search}, scrollTo() {}};
  const ctx = vm.createContext({URLSearchParams,document,window,navigator:{language:'en'}});
  vm.runInContext(code,ctx);
  return {tags,ctx};
}

test('the two answers show the same observation and independently matched digests', () => {
  const {tags,ctx} = play();
  assert.equal(tags.result.hidden,true);
  assert.equal(tags.status.textContent,'No output');
  for (const key of ['keep','lose']) {
    tags[key].onclick();
    assert.equal(tags.result.hidden,false);
    assert.equal(tags.feedback.textContent,key === 'lose' ? 'You got it' : 'What actually happened');
    assert.equal(tags.lost.textContent,'0 / 3');
    assert.equal(tags.saved.textContent,'3 / 3');
    assert.equal(tags.files.children.length,3);
    for (const item of tags.files.children) {
      assert.match(item.children[2].textContent,/^[0-9a-f]{64}$/);
      assert.equal(item.children[2].textContent,item.children[4].textContent);
    }
    tags.again.onclick();
    assert.equal(tags.quiz.hidden,false);
  }
  assert.equal(vm.runInContext('backup.sizes["runs/last.ckpt"]',ctx),52428800);
  assert.equal(vm.runInContext('backup.cache',ctx),1);
  assert.equal(vm.runInContext('backup.original_worktree_exists',ctx),false);
});

test('Chinese deep link, result language switch and share fallback', async () => {
  const {tags} = play('?lang=zh');
  assert.equal(tags.keep.textContent,'Git 会阻止移除');
  tags.lose.onclick();
  assert.equal(tags.feedback.textContent,'猜对了');
  await tags.share.onclick();
  assert.equal(tags.shareStatus.textContent,'https://stooooooop.github.io/runstow/drill/?lang=zh');
  tags.lang.onclick();
  assert.equal(tags.feedback.textContent,'You got it');
  assert.equal(tags.try.href,'../?lang=en');
  assert.equal(tags.result.hidden,false);
});

test('the quiz has no upload, local file or tracking APIs', () => {
  assert.doesNotMatch(html + code, /<input|XMLHttpRequest|\bfetch\(|sendBeacon|\.innerHTML|localStorage/);
  assert.match(html,/default-src 'none'/);
});
