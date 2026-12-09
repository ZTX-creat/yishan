/* 颐膳 · 菜单编排（线框 09）
 * 左：候选菜品　中：本餐菜单　右：发布前校验
 */
const $app = document.getElementById('app');
const S = {
  token: localStorage.getItem('ys_cater_token') || '',
  user: JSON.parse(localStorage.getItem('ys_cater_user') || 'null'),
  date: '', meal: 'lunch', menu: null, candidates: [], publish: null,
};

const MEAL_CN = { breakfast: '早餐', lunch: '午餐', dinner: '晚餐' };
const CAT_CN = { staple: '主食', meat: '荤菜', vegetable: '素菜', soup: '汤羹',
                 porridge: '粥类', egg: '蛋类', bean: '豆制品', dessert: '点心' };

function esc(s) {
  return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
let tT = null;
function toast(m, err) {
  const el = document.getElementById('toast');
  el.textContent = m; el.className = 'toast show' + (err ? ' err' : '');
  clearTimeout(tT); tT = setTimeout(function () { el.className = 'toast'; }, 2600);
}

async function req(path, opts) {
  opts = opts || {};
  const headers = { 'Content-Type': 'application/json' };
  if (S.token) headers['Authorization'] = 'Bearer ' + S.token;
  const init = { method: opts.method || 'GET', headers };
  if (opts.body !== undefined) init.body = opts.body;
  const res = await fetch(path, init);
  const text = await res.text();
  let data = null;
  try { data = JSON.parse(text); } catch (e) { data = text; }
  if (res.status === 401) { localStorage.removeItem('ys_cater_token'); location.href = './cater.html'; }
  if (!res.ok) {
    const d = data && data.detail;
    let msg = '请求失败 ' + res.status;
    if (typeof d === 'string') msg = d;
    else if (d && d.message) msg = d.message + (d.errors ? '：' + d.errors.join('；') : '');
    const err = new Error(msg);
    err.detail = d;
    throw err;
  }
  return data;
}

function todayPlus(n) {
  const d = new Date();
  d.setDate(d.getDate() + n);
  return d.toISOString().slice(0, 10);
}

async function load() {
  try {
    const [lst, dishes] = await Promise.all([
      req('/menus?start=' + S.date + '&end=' + S.date + '&meal_type=' + S.meal),
      req('/dishes?limit=200'),
    ]);
    S.candidates = dishes.items;
    const found = lst.items.filter(function (m) { return m.meal_type === S.meal; })[0];
    S.menu = found ? await req('/menus/' + found.id) : null;
    S.publish = null;
    render();
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}

async function createMenu() {
  const dl = prompt('选餐截止时间（格式 2026-12-10T20:00）', S.date + 'T20:00');
  if (!dl) return;
  try {
    await req('/menus?menu_date=' + S.date + '&meal_type=' + S.meal + '&deadline_at=' + dl, { method: 'POST' });
    toast('草稿已创建');
    load();
  } catch (e) { toast(e.message, true); }
}

async function addDish(dishId) {
  try {
    await req('/menus/' + S.menu.id + '/items?dish_id=' + dishId + '&capacity=100', { method: 'POST' });
    load();
  } catch (e) { toast(e.message, true); }
}

async function removeItem(itemId) {
  if (!confirm('从本餐撤下这道菜？')) return;
  try {
    await req('/menus/' + S.menu.id + '/items/' + itemId, { method: 'DELETE' });
    load();
  } catch (e) {
    // 已发布且已有人选：后端返回影响人数，二次确认后才强制撤下
    if (e.detail && e.detail.affected) {
      const ok = confirm(e.detail.message + '\n\n' + (e.detail.hint || '') +
                         '\n\n确定要撤下吗？');
      if (!ok) return;
      try {
        await req('/menus/' + S.menu.id + '/items/' + itemId + '?force=true', { method: 'DELETE' });
        toast('已撤下，' + e.detail.affected + ' 位老人需要重选');
        load();
      } catch (e2) { toast(e2.message, true); }
    } else {
      toast(e.message, true);
    }
  }
}

async function publish() {
  try {
    const r = await req('/menus/' + S.menu.id + '/publish', { method: 'POST' });
    S.publish = { ok: true, warnings: r.warnings || [] };
    toast('已发布');
    load();
  } catch (e) {
    S.publish = { ok: false, message: e.message };
    toast(e.message, true);
    render();
  }
}

async function lock() {
  if (!confirm('锁定后老人不能再修改，确认截止？')) return;
  try {
    await req('/menus/' + S.menu.id + '/lock', { method: 'POST' });
    toast('已锁定');
    load();
  } catch (e) { toast(e.message, true); }
}

function render() {
  const m = S.menu;
  const inMenu = {};
  if (m) m.items.forEach(function (i) { inMenu[i.dish.id] = i; });

  const candidates = S.candidates.map(function (d) {
    const used = !!inMenu[d.id];
    return '<div class="dish-row"><span class="nm">' + esc(d.name) +
      ' <span class="cat">' + esc(CAT_CN[d.category] || d.category) + '</span></span>' +
      '<span class="cat">' + (d.nutrition && d.nutrition.energy_kcal ?
        Math.round(d.nutrition.energy_kcal) + ' kcal' : '—') + '</span>' +
      (used ? '<span class="ok">已在菜单</span>'
            : '<button class="btn sm ghost" data-add="' + d.id + '">+</button>') + '</div>';
  }).join('');

  const chosen = m ? m.items.map(function (i) {
    return '<div class="dish-row"><span class="nm">' + esc(i.dish.name) +
      ' <span class="cat">' + esc(CAT_CN[i.dish.category] || i.dish.category) + '</span></span>' +
      '<span class="cat">上限 ' + (i.capacity || '不限') + '</span>' +
      '<button class="btn sm ghost" data-del="' + i.id + '">撤下</button></div>';
  }).join('') : '';

  const statusText = m ? ({ draft: '草稿', published: '已发布', locked: '已锁定',
                            archived: '已归档' }[m.status] || m.status) : '未创建';
  const pubMsg = S.publish ? (S.publish.ok
    ? '<div class="check ok">✓ 发布成功' + ((S.publish.warnings || []).length ?
        '（' + S.publish.warnings.length + ' 条警告）' : '') + '</div>'
    : '<div class="check bad">✗ ' + esc(S.publish.message) + '</div>') : '';

  const actions = !m
    ? '<button class="btn" id="create">新建本餐菜单</button>'
    : (m.status === 'draft'
        ? '<button class="btn" id="pub">发布菜单</button>'
        : (m.status === 'published' ? '<button class="btn" id="lock">截止锁定</button>' : ''));

  $app.innerHTML =
    '<header class="topbar"><h1>菜单编排</h1>' +
      '<input type="date" id="f-date" value="' + S.date + '">' +
      '<div class="tabs2">' + ['breakfast', 'lunch', 'dinner'].map(function (k) {
        return '<button data-meal="' + k + '" class="' + (S.meal === k ? 'on' : '') + '">' +
          MEAL_CN[k] + '</button>';
      }).join('') + '</div>' +
      '<span class="who">' + esc(S.user ? S.user.real_name : '') + '</span>' +
      '<a class="btn sm ghost" href="./cater.html">返回汇总</a></header>' +
    '<div class="section">' +
      '<div class="bar"><b>' + esc(S.date) + ' ' + MEAL_CN[S.meal] + '</b>' +
        '<span class="cat">状态：' + statusText + '　共 ' + (m ? m.items.length : 0) + ' 道</span>' +
        (m && m.deadline_at ? '<span class="cat">截止 ' + esc(m.deadline_at.replace('T', ' ').slice(5, 16)) + '</span>' : '') +
      '</div>' +
      '<div class="cols3">' +
        '<div><div class="card2"><h3>候选菜品（点击 + 加入）</h3>' + candidates + '</div></div>' +
        '<div>' +
          '<div class="card2"><h3>本餐菜单</h3>' + (chosen || '<div class="empty">还没有菜品</div>') + '</div>' +
          '<div class="card2"><h3>发布前校验</h3>' +
            '<div class="check ' + (m && m.items.length ? 'ok' : 'bad') + '">' +
              (m && m.items.length ? '✓' : '✗') + ' 菜品数量：' + (m ? m.items.length : 0) + ' 道</div>' +
            '<div class="check">· 营养数据完整性、过敏原核验由发布接口校验</div>' +
            pubMsg + actions + '</div>' +
        '</div>' +
      '</div></div>';

  document.getElementById('f-date').addEventListener('change', function (e) {
    S.date = e.target.value; load();
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-meal]'), function (el) {
    el.addEventListener('click', function () { S.meal = el.getAttribute('data-meal'); load(); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-add]'), function (el) {
    el.addEventListener('click', function () { addDish(Number(el.getAttribute('data-add'))); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-del]'), function (el) {
    el.addEventListener('click', function () { removeItem(Number(el.getAttribute('data-del'))); });
  });
  const c = document.getElementById('create');
  if (c) c.addEventListener('click', createMenu);
  const p = document.getElementById('pub');
  if (p) p.addEventListener('click', publish);
  const l = document.getElementById('lock');
  if (l) l.addEventListener('click', lock);
}

S.date = todayPlus(1);
if (!S.token) location.href = './cater.html';
else load();
