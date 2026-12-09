/* 颐膳 · 配餐端（份数 / 食材 / 特殊配餐）
 * 纯原生 JS，无构建。
 */
const $app = document.getElementById('app');
const S = {
  token: localStorage.getItem('ys_cater_token') || '',
  user: JSON.parse(localStorage.getItem('ys_cater_user') || 'null'),
  tab: 'daily',
  date: '',
  data: {},
};

const MEAL_CN = { breakfast: '早餐', lunch: '午餐', dinner: '晚餐' };
const CAT_CN = { staple: '主食', meat: '荤菜', vegetable: '素菜', soup: '汤羹',
                 porridge: '粥类', egg: '蛋类', bean: '豆制品', dessert: '点心' };

function esc(s) {
  return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
let tTimer = null;
function toast(m, err) {
  const el = document.getElementById('toast');
  el.textContent = m;
  el.className = 'toast show' + (err ? ' err' : '');
  clearTimeout(tTimer);
  tTimer = setTimeout(function () { el.className = 'toast'; }, 2600);
}

async function req(path, opts) {
  opts = opts || {};
  const headers = { 'Content-Type': 'application/json' };
  if (S.token) headers['Authorization'] = 'Bearer ' + S.token;
  const init = { method: opts.method || 'GET', headers };
  if (opts.body !== undefined) init.body = opts.body;      // ← 之前漏了这行，POST 没带 body 全部 422
  const res = await fetch(path, init);
  const text = await res.text();
  let data = null;
  try { data = JSON.parse(text); } catch (e) { data = text; }
  if (res.status === 401) { S.token = ''; localStorage.removeItem('ys_cater_token'); renderLogin(); }
  if (!res.ok) {
    const d = data && data.detail;
    let msg = '请求失败 ' + res.status;
    if (typeof d === 'string') msg = d;
    else if (Array.isArray(d) && d.length) msg = '参数错误：' + (d[0].msg || '');
    throw new Error(msg);
  }
  return data;
}

/* ---------------- 登录 ---------------- */
function renderLogin() {
  $app.innerHTML =
    '<div class="login" style="padding:64px 40px;max-width:420px;margin:0 auto">' +
      '<h1>配餐端</h1><p class="sub">份数汇总 · 食材需求 · 特殊配餐</p>' +
      '<div class="field"><label>账号</label><input id="u" value="cater01"></div>' +
      '<div class="field"><label>密码</label><input id="p" type="password" value="cater123"></div>' +
      '<button class="btn block" id="go">登录</button>' +
      '<div class="demo">演示账号：<b>cater01 / cater123</b>（配餐人员）<br>' +
      '管理员：<b>admin / admin123</b></div>' +
    '</div>';
  const go = async function () {
    try {
      const r = await req('/auth/login', {
        method: 'POST', body: JSON.stringify({
          username: document.getElementById('u').value.trim(),
          password: document.getElementById('p').value,
        }),
      });
      S.token = r.access_token; S.user = r.user;
      localStorage.setItem('ys_cater_token', S.token);
      localStorage.setItem('ys_cater_user', JSON.stringify(S.user));
      load();
    } catch (e) { toast(e.message, true); }
  };
  document.getElementById('go').addEventListener('click', go);
  document.getElementById('p').addEventListener('keydown', function (e) { if (e.key === 'Enter') go(); });
}

/* ---------------- 主流程 ---------------- */
async function load() {
  try {
    const [ov, daily, ing, sp, adj] = await Promise.all([
      req('/summary/overview'), req('/summary/daily'),
      req('/summary/ingredients'), req('/summary/special'),
      req('/adjustments?status=pending'),
    ]);
    S.data = { ov: ov, daily: daily, ing: ing, special: sp, adj: adj };
    S.date = ov.menu_date;
    render();
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}

function kpis(ov) {
  return '<div class="kpis">' +
    '<div class="kpi"><div class="k">总份数</div><div class="v">' + ov.total_qty + '<small>份</small></div></div>' +
    '<div class="kpi"><div class="k">未选餐</div><div class="v">' + ov.unordered_total + '<small>人次</small></div></div>' +
    '<div class="kpi"><div class="k">食材</div><div class="v">' + ov.ingredient_kinds + '<small>种</small></div></div>' +
    '<div class="kpi"><div class="k">特殊配餐</div><div class="v">' + ov.special_count + '<small>人</small></div></div>' +
  '</div>';
}

function viewDaily(d) {
  let html = '<div class="btnbar">' +
    '<button class="btn sm ghost" id="btnCsv">导出采购单 CSV</button>' +
    '<button class="btn sm ghost" id="btnRefresh">刷新</button></div>';
  ['breakfast', 'lunch', 'dinner'].forEach(function (m) {
    const v = d.meals[m];
    if (!v) return;
    html += '<div class="meal-block"><h3>' + MEAL_CN[m] +
      ' <span style="font-weight:400;font-size:14px;color:var(--muted)">' +
      '共 ' + v.total_qty + ' 份 · ' + v.dish_kinds + ' 种 · 已选 ' + v.ordered_elders +
      ' 人 · 未选 ' + v.unordered_elders + ' 人</span></h3>' +
      '<table><thead><tr><th>菜品</th><th>类别</th><th class="num">份数</th><th class="num">占比</th></tr></thead><tbody>' +
      v.dishes.map(function (x) {
        const pct = v.total_qty ? Math.round(x.qty / v.total_qty * 100) : 0;
        return '<tr><td>' + esc(x.name) + '</td><td class="cat">' + esc(CAT_CN[x.category] || x.category) + '</td>' +
          '<td class="num">' + x.qty + '</td><td class="num">' + pct + '%</td></tr>';
      }).join('') + '</tbody></table></div>';
  });
  return html;
}

function viewIngredient(ing) {
  let html = '<div class="btnbar"><span class="muted" style="font-size:14px;padding-top:10px">' +
    '损耗率 ' + Math.round(ing.loss_rate * 100) + '% · 采购量已按最小单位向上取整</span></div>' +
    '<table><thead><tr><th>类别</th><th>食材</th><th class="num">理论用量</th>' +
    '<th class="num">含损耗</th><th class="num">采购量</th></tr></thead><tbody>' +
    ing.items.map(function (x) {
      return '<tr><td>' + esc(x.category) + '</td><td>' + esc(x.name) + '</td>' +
        '<td class="num">' + x.demand + ' ' + x.purchase_unit + '</td>' +
        '<td class="num">' + x.demand_with_loss + ' ' + x.purchase_unit + '</td>' +
        '<td class="num"><b>' + x.purchase_qty + '</b> ' + x.purchase_unit + '</td></tr>';
    }).join('') + '</tbody></table>';
  return html;
}

function viewSpecial(sp) {
  if (!sp.items.length) return '<div class="empty">明天没有需要特殊配餐的老人</div>';
  const groups = Object.keys(sp.texture_groups).map(function (k) {
    const g = sp.texture_groups[k];
    return '<span class="chip2 warn">' + esc(g.label) + ' × ' + g.count + '</span>';
  }).join('');
  return '<div style="margin-bottom:14px">' + (groups || '<span class="muted">无质地分组</span>') + '</div>' +
    '<table><thead><tr><th>姓名</th><th>床位</th><th>饮食限制</th><th>过敏</th><th>选餐</th></tr></thead><tbody>' +
    sp.items.map(function (it) {
      const rs = it.restrictions.map(function (r) {
        return '<span class="chip2">' + esc(r.name) + '</span>';
      }).join('') || '<span class="muted">—</span>';
      const al = it.allergens.map(function (a) {
        return '<span class="chip2 bad">' + esc(a.name) + '</span>';
      }).join('') || '<span class="muted">—</span>';
      const meals = it.meals.map(function (m) {
        return MEAL_CN[m.meal_type] + '：' + m.dishes.map(function (d) { return d.name; }).join('、');
      }).join('<br>');
      return '<tr><td>' + esc(it.name) + '</td><td>' + esc(it.bed_no) + '</td>' +
        '<td>' + rs + '</td><td>' + al + '</td><td style="font-size:14px">' + meals + '</td></tr>';
    }).join('') + '</tbody></table>';
}


function viewAdj(d) {
  if (!d.items.length) return '<div class="empty">没有待处理的调整申请</div>';
  return '<table><thead><tr><th>老人</th><th>餐次</th><th>原菜品 → 调整后</th>' +
    '<th>原因</th><th>申请人 / 时间</th><th>操作</th></tr></thead><tbody>' +
    d.items.map(function (a) {
      const before = a.before.map(function (x) { return x.name; }).join('、') || '无';
      const after = a.after.map(function (x) { return x.name; }).join('、');
      return '<tr><td>' + esc(a.elder_name) + '<br><span class="muted" style="font-size:13px">' +
          esc(a.bed_no) + ' 床</span></td>' +
        '<td>' + (MEAL_CN[a.meal_type] || a.meal_type) + '</td>' +
        '<td style="font-size:14px">' + esc(before) + '<br>→ <b>' + esc(after) + '</b></td>' +
        '<td style="font-size:14px">' + esc(a.reason_type_label) + '<br>' +
          '<span class="muted">' + esc(a.reason) + '</span></td>' +
        '<td style="font-size:13px">' + esc(a.requested_by_name) + '<br>' +
          '<span class="muted">' + esc((a.requested_at || '').replace('T', ' ').slice(5, 16)) + '</span></td>' +
        '<td><button class="btn sm" data-ok="' + a.id + '">确认</button> ' +
          '<button class="btn sm ghost" data-no="' + a.id + '">拒绝</button></td></tr>';
    }).join('') + '</tbody></table>';
}
function render() {
  const ov = S.data.ov;
  let body = '';
  if (S.tab === 'daily') body = viewDaily(S.data.daily);
  else if (S.tab === 'ing') body = viewIngredient(S.data.ing);
  else if (S.tab === 'adj') body = viewAdj(S.data.adj);
  else body = viewSpecial(S.data.special);

  $app.innerHTML =
    '<header class="topbar"><h1>配餐端 · ' + (S.date || '').slice(5) + '</h1>' +
      '<span class="who">' + esc(S.user ? S.user.real_name : '') + '</span>' +
      '<a class="btn sm ghost" href="./menu_edit.html" style="margin-left:12px">菜单编排</a>' +
      '<button class="btn sm ghost" id="btnOut" style="margin-left:8px">退出</button></header>' +
    '<div class="section">' + kpis(ov) +
      '<div class="tabs">' +
        '<button data-tab="daily" class="' + (S.tab === 'daily' ? 'on' : '') + '">份数汇总</button>' +
        '<button data-tab="ing" class="' + (S.tab === 'ing' ? 'on' : '') + '">食材需求</button>' +
        '<button data-tab="special" class="' + (S.tab === 'special' ? 'on' : '') + '">特殊配餐</button>' +
        '<button data-tab="adj" class="' + (S.tab === 'adj' ? 'on' : '') + '">截止调整' + (S.data.adj && S.data.adj.total ? ' (' + S.data.adj.total + ')' : '') + '</button>' +
      '</div>' + body +
    '</div>';

  Array.prototype.forEach.call(document.querySelectorAll('[data-tab]'), function (el) {
    el.addEventListener('click', function () { S.tab = el.getAttribute('data-tab'); render(); });
  });
  const out = document.getElementById('btnOut');
  if (out) out.addEventListener('click', function () {
    localStorage.removeItem('ys_cater_token'); localStorage.removeItem('ys_cater_user');
    S.token = ''; S.user = null; renderLogin();
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-ok]'), function (el) {
    el.addEventListener('click', function () {
      if (!confirm('确认按申请调整？确认后订单立即生效')) return;
      req('/adjustments/' + el.getAttribute('data-ok') + '/approve', {
        method: 'POST', body: JSON.stringify({ note: '配餐确认' }),
      }).then(function () { toast('已确认'); load(); })
        .catch(function (e) { toast(e.message, true); });
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-no]'), function (el) {
    el.addEventListener('click', function () {
      const note = prompt('拒绝原因（必填，护理需要知道怎么办）');
      if (!note) return;
      req('/adjustments/' + el.getAttribute('data-no') + '/reject', {
        method: 'POST', body: JSON.stringify({ note: note }),
      }).then(function () { toast('已拒绝'); load(); })
        .catch(function (e) { toast(e.message, true); });
    });
  });
  const csv = document.getElementById('btnCsv');
  if (csv) csv.addEventListener('click', function () {
    fetch('/summary/purchase.csv', { headers: { 'Authorization': 'Bearer ' + S.token } })
      .then(function (r) { return r.blob(); })
      .then(function (b) {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(b);
        a.download = 'purchase_' + S.date + '.csv';
        a.click();
        URL.revokeObjectURL(a.href);
      })
      .catch(function (e) { toast('导出失败：' + e.message, true); });
  });
}

if (!S.token) renderLogin(); else load();


