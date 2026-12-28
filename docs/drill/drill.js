'use strict';

const el = id => document.getElementById(id);
const lang = new URLSearchParams(window.location.search).get('lang');
let zh = lang === 'zh' || (!lang && navigator.language.toLowerCase().startsWith('zh'));
let choice = null;
const text = (english, chinese) => zh ? chinese : english;
const fill = (id, english, chinese) => { el(id).textContent = text(english, chinese); };
const original = experiment.plain;
const backup = experiment.protected;
const names = Object.keys(backup.sha256).sort((a, b) => backup.sizes[b] - backup.sizes[a]);
const matches = names.filter(path => backup.sha256[path] === backup.restored_sha256[path]);

function fileRows() {
  el('files').replaceChildren();
  for (const path of names) {
    const row = document.createElement('details');
    const head = document.createElement('summary');
    const name = document.createElement('code');
    name.textContent = path;
    const size = document.createElement('small');
    const bytes = backup.sizes[path];
    size.textContent = bytes >= 1048576 ? (bytes / 1048576) + ' MiB' : bytes + ' B';
    head.append(name, size);
    row.append(head);
    for (const [label, hash] of [
      [text('Original SHA-256', '原文件 SHA-256'), backup.sha256[path]],
      [text('Restored SHA-256', '恢复后 SHA-256'), backup.restored_sha256[path]]
    ]) {
      const title = document.createElement('p');
      const value = document.createElement('code');
      title.textContent = label;
      value.textContent = hash;
      row.append(title, value);
    }
    el('files').append(row);
  }
}

function render() {
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  document.title = text('Will Git keep the checkpoint?', 'Git 会保留这份模型吗？') + ' · RunStow';
  el('shareStatus').textContent = '';
  el('quiz').hidden = choice !== null;
  el('result').hidden = choice === null;
  el('try').href = el('viewer').href = '../?lang=' + (zh ? 'zh' : 'en');
  el('install').href = 'https://github.com/Stooooooop/runstow' + (zh ? '/blob/main/README.zh-CN.md' : '#try-it');
  fill('lang', '中文', 'EN');
  fill('viewer', 'Open viewer', '打开查看器');
  fill('notice', 'Recorded experiment with synthetic files. This page never accesses your projects.',
    '这是用模拟文件做的真实实验，网页不会访问你的项目。');
  fill('proof', 'Reproduce the test ↗', '自己复现实验 ↗');
  fill('share', 'Copy quiz link', '复制挑战链接');
  fill('eyebrow', 'Git worktree quiz', 'Git 工作树小测验');
  fill('question', 'Will Git keep your checkpoint?', 'Git 会保住这份模型吗？');
  fill('setup', 'Your only copy is a 50 MiB file in an ignored folder. The worktree looks clean.',
    '唯一的模型权重有 50 MiB，放在 Git 忽略的目录里。工作树看起来很干净。');
  fill('ignored', 'Ignored', '已忽略');
  el('status').textContent = original.status || text('No output', '无输出');
  fill('ask', 'What happens if you remove the worktree without force?', '不用 --force 移除工作树，结果会怎样？');
  fill('keep', 'Git blocks removal', 'Git 会阻止移除');
  fill('lose', 'The file goes too', '文件会一起消失');
  if (choice === null) return;
  const removed = original.original_worktree_exists === false;
  if ((choice === 'lose') === removed) {
    fill('feedback', 'You got it', '猜对了');
  } else {
    fill('feedback', 'What actually happened', '实际测试结果');
  }
  if (!removed) throw new Error('Unexpected experiment result');
  fill('answer', 'The checkpoint went with it.', '模型随工作树一起消失了。');
  fill('explain', 'In our test, Git removed the worktree without --force. The ignored files disappeared with it. We repeated the test after saving three files outside the repository.',
    '实测时，Git 没有要求加 --force，忽略的文件随工作树一起消失了。第二次实验中，我们先把 3 个文件备份到了仓库外。');
  fill('plainLabel', 'No backup', '未做备份');
  fill('savedLabel', 'RunStow backup', '提前备份');
  el('lost').textContent = '0 / ' + names.length;
  el('saved').textContent = matches.length + ' / ' + names.length;
  fill('context', 'Files recovered in each test. RunStow only helps if you make a backup before cleanup.',
    '以上是两次实验中能恢复的文件数。RunStow 需要提前备份，无法找回已经丢失且没有副本的文件。');
  fill('filesHeading', 'Compare the restored files', '逐项核对恢复结果');
  fileRows();
  fill('hint', 'Expand any file to compare hashes. All three matched. One disposable cache file was left out.',
    '点击文件可对照原件和恢复副本的哈希值。三份文件都一致，另有一个缓存文件未备份。');
  fill('try', 'Try a sample worktree →', '试试示例工作树 →');
  fill('install', 'Get RunStow on GitHub ↗', '在 GitHub 获取工具 ↗');
  fill('again', '← Try again', '← 再试一次');
}

for (const id of ['keep', 'lose', 'again']) {
  el(id).onclick = () => {
    choice = id === 'again' ? null : id;
    render();
    el(choice ? 'answer' : 'keep').focus({preventScroll:true});
    window.scrollTo(0, 0);
  };
}
el('lang').onclick = () => { zh = !zh; render(); };
el('share').onclick = async () => {
  const link = 'https://stooooooop.github.io/runstow/drill/?lang=' + (zh ? 'zh' : 'en');
  try {
    await navigator.clipboard.writeText(link);
    fill('shareStatus', 'Link copied', '链接已复制');
  } catch {
    el('shareStatus').textContent = link;
  }
};
render();
