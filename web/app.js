/* 颐膳 YiShan · 老人端 H5
 * 纯原生 JS，无构建、无依赖。所有数据来自 FastAPI。
 */

const $app = document.getElementById('app');
const S = {
  token: localStorage.getItem('ys_token') || '',
  user: JSON.parse(localStorage.getItem('ys_user') || 'null'),
  tomorrow: null,          // /menus/tomorrow 的返回
  mine: null,              // /orders/mine 的返回
  sel: new Set(),          // 当前正在选择的菜品 id
  meal: 'lunch',
};

/* ---------------- 基础工具 ---------------- */
function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
let toastTimer = null;
function toast(msg, isErr) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = 'toast show' + (isErr ? ' err' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = 'toast'; }, 2600);
}

async function req(path, opts) {
  opts = opts || {};
  const headers = { 'Content-Type': 'application/json' };
  if (S.token) headers['Authorization'] = 'Bearer ' + S.token;
  const res = await fetch(path, { method: opts.method || 'GET', headers, body: opts.body });
  let data = null;
  try { data = await res.json(); } catch (e) { /* 空响应 */ }
  if (res.status === 401) { logout(); throw new Error('登录已过期，请重新登录'); }
  if (!res.ok) {
    const d = data && data.detail;
    let msg = '请求失败（' + res.status + '）';
    if (typeof d === 'string') {
      msg = d;
    } else if (d && d.blocked) {
      msg = (d.message || '') + '：' + d.blocked.map(b => b.name + '（' + b.reasons[0] + '）').join('；');
    } else if (d && d.errors && d.errors.length) {
      // 组合约束这类错误，detail.errors 里才是能看懂的说明
      msg = (d.message ? d.message + '：' : '') + d.errors.join('；');
    } else if (d && d.message) {
      msg = d.message;
    }
    throw new Error(msg);
  }
  return data;
}

const MEAL_CN = { breakfast: '早餐', lunch: '午餐', dinner: '晚餐' };
const CAT_CN = { staple: '主食', meat: '荤菜', vegetable: '素菜', soup: '汤羹', porridge: '粥类', egg: '蛋类', bean: '豆制品', dessert: '点心' };
const CAPS = { staple: 1, meat: 1, soup: 1, porridge: 1, egg: 1, bean: 1, dessert: 1 };
function capsFor(meal) {
  const c = Object.assign({}, CAPS);
  if (meal === 'breakfast') c.staple = 2;      // 早餐粥+面点很常见
  return c;
}
const CAT_CN2 = { meat: '荤菜', staple: '主食', soup: '汤羹', porridge: '粥类', egg: '蛋类', bean: '豆制品', dessert: '点心' };
const REST_CN = { low_sodium: '低钠', low_sugar: '低糖', low_fat: '低脂', low_purine: '低嘌呤',
                  low_potassium: '低钾', low_protein: '低蛋白', high_protein: '高蛋白',
                  diabetic: '糖尿病饮食', soft_texture: '软食', liquid: '流质' };
const ALG_CN = { fish: '鱼类', egg: '蛋类', peanut: '花生', soybean: '大豆', gluten: '麸质',
                 crustacean: '甲壳类', milk: '乳制品', nuts: '坚果', sesame: '芝麻' };

function saveAuth(token, user) {
  S.token = token; S.user = user;
  localStorage.setItem('ys_token', token);
  localStorage.setItem('ys_user', JSON.stringify(user));
}
function logout() {
  S.token = ''; S.user = null;
  localStorage.removeItem('ys_token');
  localStorage.removeItem('ys_user');
}

function tabbar(active) {
  const items = [['menu', '餐单'], ['order', '选餐'], ['me', '我的']];
  return '<nav class="tabbar">' + items.map(function (it) {
    return '<a href="#/' + it[0] + '" class="' + (active === it[0] ? 'on' : '') + '">' + it[1] + '</a>';
  }).join('') + '</nav>';
}

/* ---------------- 登录 ---------------- */
function renderLogin() {
  $app.innerHTML =
    '<div class="login">' +
      '<h1>颐膳</h1>' +
      '<p class="sub">明天吃什么，今天先选好</p>' +
      '<div class="field"><label>账号</label><input id="u" value="zhang" autocomplete="username"></div>' +
      '<div class="field"><label>密码</label><input id="p" type="password" value="123456" autocomplete="current-password"></div>' +
      '<button class="btn block" id="loginBtn">登录</button>' +
      '<div class="demo">演示账号：<br>' +
        '<b>zhang / 123456</b>　张阿姨（低钠 · 糖尿病 · 鱼类过敏）<br>' +
        '<b>wang / 123456</b>　王伯伯（软食 · 吞咽风险）<br>' +
        '<b>elder003 / 123456</b>　有历史行为的老人（推荐更准）' +
      '</div>' +
    '</div>';

  const doLogin = async function () {
    const u = document.getElementById('u').value.trim();
    const p = document.getElementById('p').value;
    if (!u || !p) { toast('请填写账号和密码', true); return; }
    try {
      const r = await req('/auth/login', {
        method: 'POST', body: JSON.stringify({ username: u, password: p })
      });
      saveAuth(r.access_token, r.user);
      S.tomorrow = null; S.mine = null;
      location.hash = '#/menu';
      route();
    } catch (e) { toast(e.message, true); }
  };
  document.getElementById('loginBtn').addEventListener('click', doLogin);
  document.getElementById('p').addEventListener('keydown', function (e) {
    if (e.key === 'Enter') doLogin();
  });
}

/* ---------------- 餐单首页 ---------------- */
async function viewMenu() {
  try {
    const [tm, mine] = await Promise.all([req('/menus/tomorrow'), req('/orders/mine')]);
    S.tomorrow = tm; S.mine = mine;

    const byMeal = {};
    (mine.meals || []).forEach(function (m) { byMeal[m.meal_type] = m.order; });

    const cards = (tm.meals || []).map(function (m) {
      const cn = MEAL_CN[m.meal_type] || m.meal_type;
      if (!m.menu) {
        return '<div class="card empty-meal">' + cn + '：配餐尚未发布</div>';
      }
      const o = byMeal[m.meal_type];
      const names = o ? o.items.map(function (i) { return i.dish.name; }).join(' · ') : '';
      const line1 = o ? '已选 ' + o.items.length + ' 道' : '还没选';
      const line2 = o ? names : ('本餐 ' + m.menu.item_count + ' 道可选');
      return '<div class="card meal-card" data-meal="' + m.meal_type + '">' +
        '<div class="meal-tag">' + cn + '</div>' +
        '<div class="meal-main"><div class="line1">' + line1 + '</div>' +
        '<div class="line2">' + esc(line2) + '</div></div>' +
        '<button class="btn sm ' + (o ? 'ghost' : '') + '">' + (o ? '修改' : '去选') + '</button>' +
      '</div>';
    }).join('');

    const dl = tm.deadline_at ? tm.deadline_at.replace('T', ' ').slice(5, 16) : '—';
    const done = (tm.meals || []).filter(function (m) { return byMeal[m.meal_type]; }).length;
    $app.innerHTML =
      '<header class="topbar"><h1>明天 · ' + (tm.date || '').slice(5) + '</h1>' +
        '<div class="sub">' + esc(S.user.real_name) + ' · 已选 ' + done + ' / 3 餐</div></header>' +
      '<div class="section">' +
        '<div class="banner ' + (done === 3 ? 'ok' : 'warn') + '">' +
          '<span>' + (done === 3 ? '三餐已选齐，截止前还能改' : '请在截止前完成选餐') + '</span>' +
          '<span class="big">' + dl + '</span></div>' +
        '<div class="meals">' + cards + '</div>' +
      '</div>' + tabbar('menu');

    Array.prototype.forEach.call(document.querySelectorAll('.meal-card'), function (el) {
      el.addEventListener('click', function () {
        location.hash = '#/meal/' + el.getAttribute('data-meal');
      });
    });
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}

/* ---------------- 选餐页 ---------------- */
async function viewMeal(type) {
  S.meal = type;
  try {
    if (!S.tomorrow) S.tomorrow = await req('/menus/tomorrow');
    const m = (S.tomorrow.meals || []).find(function (x) { return x.meal_type === type; });
    if (!m || !m.menu) throw new Error('该餐菜单尚未发布');

    const elderId = S.user.elder_id;
    if (!elderId) throw new Error('当前账号没有绑定老人档案');

    const [rec, elig, mine] = await Promise.all([
      req('/recommend?elder_id=' + elderId + '&meal_type=' + type + '&top_k=3'),
      req('/menus/' + m.menu.id + '/eligible?elder_id=' + elderId),
      req('/orders/mine'),
    ]);
    S.mine = mine;

    // 已选的菜预填
    S.sel = new Set();
    (mine.meals || []).forEach(function (x) {
      if (x.meal_type === type && x.order) x.order.items.forEach(function (i) { S.sel.add(i.dish.id); });
    });
    // 从「营养相近的替代」点「选它」跳回来时，把这一个补进选择
    if (S.pending) { S.sel.add(S.pending); S.pending = null; }

    const recHtml = (rec.status === 'NO_ELIGIBLE_DISH')
      ? '<div class="banner bad">本餐没有符合您饮食限制的菜，请联系护理人员</div>'
      : (rec.items || []).map(function (it, idx) {
          const d = it.dish;
          const reasons = (it.reasons || []).map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('');
          return '<div class="card rec">' +
            '<div class="rank">推荐 ' + (idx + 1) + '</div>' +
            '<h3>' + esc(d.name) + '</h3>' +
            '<div class="muted">' + esc(CAT_CN[d.category] || d.category) +
              ' · ' + (d.nutrition ? Math.round(d.nutrition.energy_kcal) + ' 千卡' : '营养待补') +
              ' · 质地 ' + (d.texture_level || '—') + ' 级</div>' +
            '<ul class="reason">' + reasons + '</ul>' +
            '<div class="tags"><button class="btn sm" data-pick="' + d.id + '">选这道</button>' +
              '<button class="btn sm ghost" data-detail="' + d.id + '">换一个</button></div>' +
          '</div>';
        }).join('');

    const okIds = {};
    (elig.eligible || []).forEach(function (d) { okIds[d.id] = d; });
    const list = (elig.eligible || []).map(function (d) {
      return '<div class="pick' + (S.sel.has(d.id) ? ' on' : '') + '" data-id="' + d.id + '">' +
        '<div class="dot">' + (S.sel.has(d.id) ? '✓' : '') + '</div>' +
        '<div class="nm">' + esc(d.name) + '<small>' +
          esc(CAT_CN[d.category] || d.category) + ' · 质地 ' + (d.texture_level || '—') + ' 级</small></div>' +
        '<div class="kcal">' + (d.nutrition ? Math.round(d.nutrition.energy_kcal) + ' kcal' : '') + '</div>' +
      '</div>';
    }).join('');

    const excl = (elig.excluded || []).map(function (x) {
      return '<li>' + esc(x.name) + '：' + esc(x.reasons[0]) + '</li>';
    }).join('');

    $app.innerHTML =
      '<header class="topbar">' +
        '<a class="back" href="#/menu">‹ 返回餐单</a>' +
        '<h1>' + (MEAL_CN[type] || type) + ' · 选餐</h1>' +
        '<div class="sub">' + (S.tomorrow.date || '').slice(5) + ' · 可选 ' + elig.eligible_count + ' 道，已排除 ' + elig.excluded_count + ' 道</div>' +
      '</header>' +
      '<div class="section">' +
        '<div class="banner blue">推荐依据：口味相近的老人 + 您常点的类别 + 近 7 天热度 + 营养达标</div>' +
        '<div class="rec-grid">' + recHtml + '</div>' +
        '<h2 class="section-title">全部可选<span class="hint">点一下选中</span></h2>' +
        (list || '<p class="muted">没有可选项</p>') +
        (excl ? '<h2 class="section-title">已为您排除<span class="hint">按饮食限制</span></h2><ul class="reason">' + excl + '</ul>' : '') +
      '</div>' +
      '<div class="bottombar">' +
        '<div class="count">已选 <b id="cnt">' + S.sel.size + '</b> 道</div>' +
        '<button class="btn green" id="submitBtn">提交选餐</button>' +
      '</div>';

    bindMeal(elig);
  } catch (e) {
    $app.innerHTML = '<header class="topbar"><a class="back" href="#/menu">‹ 返回</a><h1>选餐</h1></header>' +
      '<div class="boot">' + esc(e.message) + '</div>';
  }
}

function bindMeal(elig) {
  // 记录每道菜的类别，选的时候就能判断会不会超配
  S.cats = {};
  (elig.eligible || []).forEach(function (d) { S.cats[d.id] = d.category; });

  function wouldViolate(id) {
    const cat = S.cats[id];
    if (!cat) return null;
    const cap = capsFor(S.meal)[cat];
    if (cap === undefined) return null;       // 素菜不限制
    let n = 0;
    S.sel.forEach(function (x) { if (S.cats[x] === cat) n++; });
    if (n + 1 > cap) return '一餐最多 ' + cap + ' 道' + (CAT_CN2[cat] || cat) + '（已选 ' + n + ' 道），请先取消再换';
    return null;
  }
  function refresh() {
    const cnt = document.getElementById('cnt');
    if (cnt) cnt.textContent = String(S.sel.size);
    Array.prototype.forEach.call(document.querySelectorAll('.pick'), function (el) {
      const id = Number(el.getAttribute('data-id'));
      const on = S.sel.has(id);
      el.classList.toggle('on', on);
      el.querySelector('.dot').textContent = on ? '✓' : '';
    });
  }

  Array.prototype.forEach.call(document.querySelectorAll('.pick'), function (el) {
    el.addEventListener('click', function () {
      const id = Number(el.getAttribute('data-id'));
      if (S.sel.has(id)) { S.sel.delete(id); refresh(); return; }
      const bad = wouldViolate(id);
      if (bad) { toast(bad, true); return; }
      S.sel.add(id);
      refresh();
    });
  });

  Array.prototype.forEach.call(document.querySelectorAll('[data-pick]'), function (el) {
    el.addEventListener('click', function () {
      const id = Number(el.getAttribute('data-pick'));
      const bad = wouldViolate(id);
      if (bad) { toast(bad, true); return; }
      S.sel.add(id);
      refresh();
      toast('已选中，滑到下面确认');
    });
  });

  Array.prototype.forEach.call(document.querySelectorAll('[data-detail]'), function (el) {
    el.addEventListener('click', function () {
      location.hash = '#/dish/' + el.getAttribute('data-detail');
    });
  });

  const btn = document.getElementById('submitBtn');
  if (btn) btn.addEventListener('click', async function () {
    if (S.sel.size === 0) { toast('请先选择菜品', true); return; }
    btn.disabled = true;
    try {
      await req('/orders/submit', {
        method: 'POST',
        body: JSON.stringify({
          menu_date: S.tomorrow.date,
          meal_type: S.meal,
          dish_ids: Array.from(S.sel),
        }),
      });
      toast('已提交，截止前都可以修改');
      location.hash = '#/menu';
      route();
    } catch (e) {
      toast(e.message, true);
      btn.disabled = false;
    }
  });
}

/* ---------------- 菜品详情 ---------------- */
async function viewDish(id) {
  try {
    const eid = S.user.elder_id;
    const meal = S.meal || 'lunch';
    const d = await req('/dishes/' + id);
    let alts = [], altErr = '';
    try {
      const r = await req('/dishes/' + id + '/alternatives?elder_id=' + eid +
                          '&meal_type=' + meal + '&top_k=5');
      alts = r.alternatives || [];
    } catch (e) { altErr = e.message; }

    const n = d.nutrition || {};
    const cells = [
      ['能量', n.energy_kcal, '千卡'], ['蛋白质', n.protein_g, 'g'],
      ['脂肪', n.fat_g, 'g'], ['碳水', n.carb_g, 'g'],
      ['糖', n.sugar_g, 'g'], ['钠', n.sodium_mg, 'mg'],
    ].map(function (c) {
      return '<div class="nut"><div class="k">' + c[0] + '</div><div class="v">' +
        (c[1] == null ? '—' : Math.round(c[1])) + '<small>' + c[2] + '</small></div></div>';
    }).join('');

    // 三种状态必须分开：已确认无 / 含哪些 / 根本没人核验过
    let al;
    if (!d.allergen_checked) {
      al = '<div class="check-row bad">过敏原尚未核验，不能推荐给有过敏禁忌的老人</div>';
    } else if ((d.allergens || []).length) {
      al = '<div class="check-row bad">已确认含：' + esc(d.allergens.map(function (a) { return a.code; }).join('、')) + '</div>';
    } else {
      al = '<div class="check-row ok">已核验：不含常见过敏原</div>';
    }

    const altHtml = alts.length
      ? alts.map(function (a) {
          const sim = Math.round(a.similarity * 100);
          return '<div class="pick alt" data-alt="' + a.dish.id + '">' +
            '<div class="nm">' + esc(a.dish.name) +
              '<small>' + esc((a.diffs || []).slice(0, 3).join(' · ') || '营养结构接近') + '</small></div>' +
            '<div class="sim">' + sim + '%<span>接近</span></div>' +
            '<button class="btn sm">选它</button>' +
          '</div>';
        }).join('')
      : '<p class="muted">' + (altErr ? esc(altErr) : '本餐同类菜品太少，没有可替代的') + '</p>';

    $app.innerHTML =
      '<header class="topbar"><a class="back" href="#/meal/' + meal + '">‹ 返回选餐</a>' +
        '<h1>' + esc(d.name) + '</h1>' +
        '<div class="sub">' + esc(CAT_CN[d.category] || d.category) + ' · 质地 ' + (d.texture_level || '—') + ' 级（IDDSI）</div></header>' +
      '<div class="section">' +
        '<h2 class="section-title">营养（每份）<span class="hint">估算值</span></h2>' +
        '<div class="nut-grid">' + cells + '</div>' +
        '<h2 class="section-title mt8">过敏原</h2>' + al +
        '<h2 class="section-title mt8">营养相近的替代<span class="hint">同类菜里最接近的</span></h2>' +
        altHtml +
        '<p class="muted">营养数据由配方反算，仅供参考；饮食限制以医嘱和护理档案为准。</p>' +
      '</div>' + tabbar('menu');

    Array.prototype.forEach.call(document.querySelectorAll('[data-alt]'), function (el) {
      el.addEventListener('click', function () {
        S.pending = Number(el.getAttribute('data-alt'));
        location.hash = '#/meal/' + meal;
      });
    });
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}

/* ---------------- 我的选餐 ---------------- */
async function viewOrder() {
  try {
    const mine = await req('/orders/mine');
    S.mine = mine;
    const cards = (mine.meals || []).map(function (m) {
      const cn = MEAL_CN[m.meal_type] || m.meal_type;
      if (!m.order) {
        return '<div class="card"><div class="meal-card"><div class="meal-tag">' + cn + '</div>' +
          '<div class="meal-main"><div class="line1">还没选</div><div class="line2">截止前都可以选</div></div>' +
          '<button class="btn sm" data-go="' + m.meal_type + '">去选</button></div></div>';
      }
      const items = m.order.items.map(function (i) {
        return '<div class="pick" style="cursor:default"><div class="nm">' + esc(i.dish.name) +
          '<small>' + esc(CAT_CN[i.dish.category] || '') + '</small></div></div>';
      }).join('');
      const t = m.order.submitted_at ? m.order.submitted_at.replace('T', ' ').slice(5, 16) : '';
      return '<div class="card"><div class="meal-card" style="margin-bottom:12px">' +
        '<div class="meal-tag">' + cn + '</div>' +
        '<div class="meal-main"><div class="line1">已选 ' + m.order.items.length + ' 道</div>' +
        '<div class="line2">' + t + ' 提交</div></div>' +
        '<button class="btn sm ghost" data-go="' + m.meal_type + '">修改</button></div>' + items + '</div>';
    }).join('');

    $app.innerHTML =
      '<header class="topbar"><h1>我的选餐</h1>' +
        '<div class="sub">' + (mine.menu_date || '').slice(5) + ' · 截止前可随时修改</div></header>' +
      '<div class="section">' + cards +
        '<p class="muted center mt8">截止后如需调整，请联系护理人员</p>' +
      '</div>' + tabbar('order');

    Array.prototype.forEach.call(document.querySelectorAll('[data-go]'), function (el) {
      el.addEventListener('click', function () {
        location.hash = '#/meal/' + el.getAttribute('data-go');
      });
    });
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}


/* ---------------- 我的 ---------------- */
async function viewMe() {
  try {
    const d = await req('/elders/' + S.user.elder_id);
    const h = d.health || {};
    const rs = (d.restrictions || []).map(function (r) {
      return '<span class="tag bad">' + esc(REST_CN[r.code] || r.code) + '</span>';
    }).join('') || '<span class="muted">无</span>';
    const al = (d.allergens || []).map(function (a) {
      return '<span class="tag bad">' + esc(ALG_CN[a.code] || a.code) + '</span>';
    }).join('') || '<span class="muted">无</span>';

    $app.innerHTML =
      '<header class="topbar"><h1>我的</h1>' +
        '<div class="sub">档案信息由护理人员维护</div></header>' +
      '<div class="section">' +
        '<div class="card">' +
          '<div class="meal-card" style="gap:16px">' +
            '<div class="meal-tag" style="font-size:20px">' + esc((d.name || '').slice(0, 1)) + '</div>' +
            '<div class="meal-main"><div class="line1">' + esc(d.name) + '</div>' +
            '<div class="line2">' + esc(d.bed_no || '') + ' 床 · ' + (d.floor_no || '—') + ' 楼 · 护理 ' + (d.care_level || '—') + ' 级</div></div>' +
          '</div>' +
        '</div>' +
        '<div class="card">' +
          '<h2 class="section-title">饮食限制<span class="hint">来自医嘱 / 营养师确认</span></h2>' +
          '<div class="tags">' + rs + '</div>' +
          '<h2 class="section-title mt8">过敏禁忌</h2>' +
          '<div class="tags">' + al + '</div>' +
          '<h2 class="section-title mt8">营养目标</h2>' +
          '<div class="muted">每日能量 ' + (h.target_energy_kcal ? Math.round(h.target_energy_kcal) + ' 千卡' : '—') +
            ' · 蛋白质 ' + (h.target_protein_g || '—') + 'g · 钠上限 ' + (h.target_sodium_mg ? Math.round(h.target_sodium_mg) + 'mg' : '—') + '</div>' +
        '</div>' +
        '<div class="card">' +
          '<div class="muted">这些限制会直接排除不合适的菜品，<b>不会被口味偏好抵消</b>。</div>' +
        '</div>' +
        '<button class="btn ghost block" id="logout" style="color:var(--bad);border-color:#e4a9a3">退出登录</button>' +
      '</div>' + tabbar('me');

    document.getElementById('logout').addEventListener('click', function () {
      logout();
      S.tomorrow = null; S.mine = null; S.sel = new Set();
      location.hash = '#/menu';
      renderLogin();
    });
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}
/* ---------------- 路由 ---------------- */
function route() {
  const h = (location.hash || '').replace(/^#\/?/, '');
  if (!S.token || !S.user) { renderLogin(); return; }
  if (!S.user.elder_id) {
    $app.innerHTML = '<div class="boot">当前账号（' + esc(S.user.real_name) + '）不是老人账号。<br>' +
      '员工端请访问 <a href="/docs">/docs</a> 或后续的护理端页面。<br><br>' +
      '<button class="btn" onclick="localStorage.clear();location.reload()">换个账号</button></div>';
    return;
  }
  if (h.indexOf('meal/') === 0) return viewMeal(h.split('/')[1] || 'lunch');
  if (h.indexOf('dish/') === 0) return viewDish(Number(h.split('/')[1]));
  if (h === 'order') return viewOrder();
  if (h === 'me') return viewMe();
  return viewMenu();
}

window.addEventListener('hashchange', route);
route();







