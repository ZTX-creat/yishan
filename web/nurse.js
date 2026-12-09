/* 颐膳 · 护理端（档案总览 / 选餐查看 / 截止后调整申请）
 * 纯原生 JS，无构建。
 */
const $app = document.getElementById('app');
const S = {
  token: localStorage.getItem('ys_nurse_token') || '',
  user: JSON.parse(localStorage.getItem('ys_nurse_user') || 'null'),
  elders: [], menus: {}, orders: {}, elig: {},
  sel: null, date: '', edit: false, detail: null, dicts: {},
  view: 'detail', uo: null, uoMeal: 'lunch', pick: null,
};

const MEAL_CN = { breakfast: '早餐', lunch: '午餐', dinner: '晚餐' };
const ALG = { fish: '鱼类', egg: '蛋类', peanut: '花生', soybean: '大豆', gluten: '麸质',
              crustacean: '甲壳类', milk: '乳制品', nuts: '坚果', sesame: '芝麻', sulfite: '亚硫酸盐' };
const REST = { low_sodium: '低钠', low_sugar: '低糖', low_fat: '低脂', low_purine: '低嘌呤',
               low_potassium: '低钾', low_protein: '低蛋白', high_protein: '高蛋白',
               diabetic: '糖尿病饮食', soft_texture: '软食', liquid: '流质' };
const SRC = { doctor_order: '医嘱', dietitian: '营养师', nurse_assessed: '护士评估' };
const REASONS = [['new_admission', '新入院'], ['condition_change', '病情变化'],
                 ['hospital', '送医'], ['family_request', '家属要求'], ['other', '其他']];

function esc(s) {
  return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
let tT = null;
function toast(m, err) {
  const el = document.getElementById('toast');
  el.textContent = m;
  el.className = 'toast show' + (err ? ' err' : '');
  clearTimeout(tT);
  tT = setTimeout(function () { el.className = 'toast'; }, 2600);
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
  if (res.status === 401) { S.token = ''; localStorage.removeItem('ys_nurse_token'); renderLogin(); }
  if (!res.ok) {
    const d = data && data.detail;
    let msg = '请求失败 ' + res.status;
    if (typeof d === 'string') msg = d;
    else if (Array.isArray(d) && d.length) msg = '参数错误：' + (d[0].msg || '');
    else if (d && d.message) msg = d.message;
    throw new Error(msg);
  }
  return data;
}

function renderLogin() {
  $app.innerHTML =
    '<div class="login" style="padding:64px 40px;max-width:420px;margin:0 auto">' +
      '<h1>护理端</h1><p class="sub">档案总览 · 选餐查看 · 截止后调整</p>' +
      '<div class="field"><label>账号</label><input id="u" value="nurse01"></div>' +
      '<div class="field"><label>密码</label><input id="p" type="password" value="nurse123"></div>' +
      '<button class="btn block" id="go">登录</button>' +
      '<div class="demo">演示账号：<b>nurse01 / nurse123</b></div>' +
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
      localStorage.setItem('ys_nurse_token', S.token);
      localStorage.setItem('ys_nurse_user', JSON.stringify(S.user));
      load();
    } catch (e) { toast(e.message, true); }
  };
  document.getElementById('go').addEventListener('click', go);
  document.getElementById('p').addEventListener('keydown', function (e) { if (e.key === 'Enter') go(); });
}

async function load() {
  try {
    const [elders, tm] = await Promise.all([req('/elders'), req('/menus/tomorrow')]);
    S.elders = elders.items;
    S.date = tm.date;
    S.menus = {};
    (tm.meals || []).forEach(function (m) { if (m.menu) S.menus[m.meal_type] = m.menu; });
    S.orders = {}; S.elig = {};
    render();
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}

async function pickElder(id) {
  S.sel = id;
  S.dicts = S.dicts || {};
  try {
    const o = await req('/orders/elder/' + id + '?menu_date=' + S.date);
    S.orders = {};
    (o.meals || []).forEach(function (m) { S.orders[m.meal_type] = m.order; });
    for (const mt in S.menus) {
      try {
        S.elig[mt] = await req('/menus/' + S.menus[mt].id + '/eligible?elder_id=' + id);
      } catch (e) { S.elig[mt] = null; }
    }
    S.detail = await req('/elders/' + id);
    if (!S.dicts.allergen) {
      const [al, rs] = await Promise.all([req('/dict/allergen'), req('/dict/restriction')]);
      S.dicts.allergen = al.items; S.dicts.restriction = rs.items;
    }
    render();
  } catch (e) { toast(e.message, true); }
}

function mealBlock(mt) {
  const menu = S.menus[mt];
  const order = S.orders[mt];
  if (!menu) return '';
  const closed = menu.status === 'locked';
  const items = order ? order.items.map(function (i) { return i.dish.name; }).join('、') : '未选';
  const ex = S.elig[mt];
  const opts = ex ? ex.eligible.map(function (d) {
    return '<label><input type="checkbox" name="d-' + mt + '" value="' + d.id + '"><span>' +
      esc(d.name) + '</span></label>';
  }).join('') : '';

  return '<div class="card2" data-meal="' + mt + '">' +
    '<h3>' + MEAL_CN[mt] + '　' +
      (closed ? '<span class="tag2 bad">已截止</span>' : '<span class="tag2 warn">可选餐中</span>') +
      '<span style="font-weight:400;font-size:13px;color:var(--muted);margin-left:8px">' +
      (ex ? '可选项 ' + ex.eligible_count + ' 道 / 排除 ' + ex.excluded_count + ' 道' : '') + '</span></h3>' +
    '<div style="margin-bottom:12px;font-size:15px">当前选餐：<b>' + esc(items) + '</b></div>' +
    (closed && opts ? (
      '<div class="pick2" style="margin-bottom:12px">' + opts + '</div>' +
      '<div class="row"><label>原因类型</label><select name="rt-' + mt + '">' +
        REASONS.map(function (r) { return '<option value="' + r[0] + '">' + r[1] + '</option>'; }).join('') +
      '</select></div>' +
      '<div class="row" style="align-items:flex-start"><label>原因说明</label>' +
        '<textarea name="rs-' + mt + '" placeholder="例：血压升高，医嘱改为清淡少盐"></textarea></div>' +
      '<button class="btn sm" data-apply="' + mt + '">提交调整申请</button>'
    ) : (closed ? '' :
      // 未截止时按钮常驻但置灰，让护理知道这个功能存在、什么时候能用
      '<button class="btn sm ghost" disabled style="opacity:.55;cursor:not-allowed">发起调整申请</button>' +
      '<div class="muted" style="margin-top:8px">该餐尚未截止（截止 ' +
        esc((menu.deadline_at || '').replace('T', ' ').slice(5, 16)) +
        '），老人端可自行修改，截止后才需要走调整流程</div>')) +
  '</div>';
}


/* ---------------- 档案编辑（线框 07） ---------------- */
function num(v) { const n = parseFloat(v); return isNaN(n) ? null : n; }
function val(d, k, suffix) {
  const v = d[k];
  return '<div class="kvrow"><span>' + suffix + '</span><b>' +
    (v === null || v === undefined || v === '' ? '—' : v) + '</b></div>';
}

function viewArchive(e) {
  S.dicts = S.dicts || {};
  const h = e.health || {};
  const dis = (e.diseases || []).map(function (x) {
    return '<span class="tag2">' + esc(x.name) +
      ' <a href="#" data-del-dis="' + x.id + '" style="color:#8d2b25;text-decoration:none">×</a></span>';
  }).join('') || '<span class="muted">未录入</span>';
  const alg = (e.allergens || []).map(function (x) {
    return '<span class="tag2 bad">' + esc(ALG[x.code] || x.code) +
      ' <a href="#" data-del-alg="' + x.code + '" style="color:#8d2b25;text-decoration:none">×</a></span>';
  }).join('') || '<span class="muted">无</span>';

  const rRows = (e.restrictions || []).map(function (r) {
    return '<tr><td>' + esc(REST[r.code] || r.code) + '</td>' +
      '<td>' + esc(SRC[r.source] || r.source) + '</td>' +
      '<td>' + (r.severity === 'must' ? '阻断级' : '建议级') + '</td>' +
      '<td style="font-size:13px">' + esc((r.expire_at || '长期').slice(0, 10)) + '</td>' +
      '<td><button class="btn sm ghost" data-off-r="' + r.id + '">停用</button></td></tr>';
  }).join('');

  const disOpts = (S.dicts.disease || []).map(function (x) {
    return '<option value="' + x.code + '">' + esc(x.name) + '</option>';
  }).join('');
  const algOpts = (S.dicts.allergen || []).map(function (x) {
    return '<option value="' + x.code + '">' + esc(x.name) + '</option>';
  }).join('');
  const resOpts = (S.dicts.restriction || []).map(function (x) {
    return '<option value="' + x.code + '">' + esc(x.name) + '</option>';
  }).join('');

  return '<div class="card2"><h3>基本信息</h3>' +
      '<div class="kvgrid">' + val(e, 'name', '姓名') + val(e, 'bed_no', '床号') +
      val(e, 'floor_no', '楼层') + val(e, 'care_level', '护理等级') + '</div>' +
      '<p class="note">床号与护理等级由机构管理员维护，此处不改。</p></div>' +

    '<div class="card2"><h3>健康基础</h3>' +
      '<div class="row"><label>身高 cm</label><input type="number" id="f-height" value="' + (h.height_cm || '') + '"></div>' +
      '<div class="row"><label>体重 kg</label><input type="number" id="f-weight" value="' + (h.weight_kg || '') + '"></div>' +
      '<div class="row"><label>咀嚼能力</label><select id="f-chew">' +
        [1, 2, 3, 4].map(function (n) {
          return '<option value="' + n + '"' + (h.chewing_level === n ? ' selected' : '') + '>' + n + ' 级' +
            (n === 1 ? '（差）' : n === 4 ? '（好）' : '') + '</option>';
        }).join('') + '</select></div>' +
      '<div class="row"><label>吞咽风险</label><select id="f-swallow">' +
        '<option value="0"' + (h.swallow_risk ? '' : ' selected') + '>无</option>' +
        '<option value="1"' + (h.swallow_risk ? ' selected' : '') + '>有（需软食/流质）</option></select></div>' +
      '<div class="row"><label>食欲</label><select id="f-appetite">' +
        [1, 2, 3].map(function (n) {
          return '<option value="' + n + '"' + (h.appetite_level === n ? ' selected' : '') + '>' + n + ' 级</option>';
        }).join('') + '</select></div>' +
      '<div class="row"><label>目标能量</label><input type="number" id="f-kcal" value="' + (h.target_energy_kcal || '') + '" placeholder="千卡/日"></div>' +
      '<div class="row"><label>目标蛋白</label><input type="number" id="f-pro" value="' + (h.target_protein_g || '') + '" placeholder="g/日"></div>' +
      '<div class="row"><label>钠上限</label><input type="number" id="f-na" value="' + (h.target_sodium_mg || '') + '" placeholder="mg/日"></div>' +
      '<button class="btn sm" id="save-health">保存健康信息</button></div>' +

    '<div class="card2"><h3>疾病情况</h3><div class="tags">' + dis + '</div>' +
      '<div class="row" style="margin-top:12px"><label>添加</label>' +
        '<select id="f-disease">' + disOpts + '</select>' +
        '<button class="btn sm ghost" id="add-disease">添加</button></div></div>' +

    '<div class="card2"><h3>过敏信息</h3><div class="tags">' + alg + '</div>' +
      '<div class="row" style="margin-top:12px"><label>添加</label>' +
        '<select id="f-allergen">' + algOpts + '</select>' +
        '<button class="btn sm ghost" id="add-allergen">添加</button></div>' +
      '<p class="note">过敏是硬约束，命中即排除该菜品，不会被口味偏好抵消。</p></div>' +

    '<div class="card2"><h3>专业确认的饮食限制</h3>' +
      (rRows ? '<table><thead><tr><th>限制类型</th><th>来源</th><th>级别</th><th>有效期</th><th></th></tr></thead>' +
        '<tbody>' + rRows + '</tbody></table>' : '<div class="muted">暂无</div>') +
      '<div class="row" style="margin-top:14px"><label>类型</label><select id="f-res">' + resOpts + '</select></div>' +
      '<div class="row"><label>来源</label><select id="f-src">' +
        '<option value="doctor_order">医嘱</option><option value="dietitian">营养师</option>' +
        '<option value="nurse_assessed">护士评估</option></select></div>' +
      '<div class="row"><label>有效期至</label><input type="date" id="f-expire"></div>' +
      '<div class="row"><label>说明</label><input type="text" id="f-note" placeholder="医嘱原文摘录（选填）"></div>' +
      '<button class="btn sm" id="add-res">添加限制</button>' +
      '<p class="note" style="margin-top:10px">添加后立即生效，推荐和选餐会按新限制过滤。</p></div>';
}
function render() {
  if (S.view === 'unordered') {
    $app.innerHTML =
      '<header class="topbar"><h1>护理端 · 未选餐名单</h1>' +
        '<span class="who">' + esc(S.user ? S.user.real_name : '') + '</span>' +
        '<button class="btn sm ghost" id="backDetail" style="margin-left:12px">返回档案</button></header>' +
      '<div class="section">' + viewUnorderedHtml() + '</div>';
    document.getElementById('backDetail').addEventListener('click', function () {
      S.view = 'detail'; S.pick = null; render();
    });
    bindUnordered();
    return;
  }
  const list = S.elders.map(function (e) {
    const warn = (e.restriction_count || 0) > 0;
    return '<div class="elder ' + (S.sel === e.id ? 'on' : '') + '" data-elder="' + e.id + '">' +
      '<span class="dot2 ' + (warn ? 'warn' : '') + '"></span>' +
      '<div class="nm">' + esc(e.name) + '<small>' + esc(e.bed_no) + ' 床 · 护理 ' +
        (e.care_level || '—') + ' 级 · 限制 ' + (e.restriction_count || 0) + ' 项</small></div></div>';
  }).join('');

  let right = '<div class="card2"><div class="empty">左侧选择一位老人</div></div>';
  if (S.sel) {
    const e = S.elders.find(function (x) { return x.id === S.sel; });
    const head = '<div class="card2"><h3>' + esc(e.name) + '　<span style="font-weight:400;' +
      'font-size:13px;color:var(--muted)">' + esc(e.bed_no) + ' 床 · ' +
      (S.edit ? '饮食健康档案' : S.date + ' · 已选 ' + Object.keys(S.orders).length + ' / 3 餐') +
      '</span></h3>' +
      '<button class="btn sm ' + (S.edit ? 'ghost' : '') + '" id="toggleEdit" style="margin-top:10px">' +
      (S.edit ? '返回选餐视图' : '编辑档案') + '</button></div>';
    right = head + (S.edit
      ? (S.detail ? viewArchive(S.detail) : '<div class="card2"><div class="empty">档案加载中…</div></div>')
      : ['breakfast', 'lunch', 'dinner'].map(mealBlock).join(''));
  }

  $app.innerHTML =
    '<header class="topbar"><h1>护理端</h1>' +
      '<span class="who">' + esc(S.user ? S.user.real_name : '') + '</span>' +
      '<button class="btn sm ghost" id="btnOut" style="margin-left:12px">退出</button>' +
      '<button class="btn sm ghost" id="btnUnordered">未选餐名单</button>' +
      '<button class="btn sm ghost" id="btnAdj">我的申请</button></header>' +
    '<div class="section"><div class="cols">' +
      '<div>' + list + '</div><div>' + right + '</div>' +
    '</div></div>';

  Array.prototype.forEach.call(document.querySelectorAll('[data-elder]'), function (el) {
    el.addEventListener('click', function () { pickElder(Number(el.getAttribute('data-elder'))); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-apply]'), function (el) {
    el.addEventListener('click', function () { submitAdj(el.getAttribute('data-apply')); });
  });
  bindEdit();
  document.getElementById('btnOut').addEventListener('click', function () {
    localStorage.removeItem('ys_nurse_token'); localStorage.removeItem('ys_nurse_user');
    S.token = ''; S.user = null; renderLogin();
  });
  document.getElementById('btnAdj').addEventListener('click', showMyAdjustments);
  const btnUo = document.getElementById('btnUnordered');
  if (btnUo) btnUo.addEventListener('click', openUnordered);
}

async function submitAdj(mt) {
  const order = S.orders[mt];
  if (!order) { toast('该老人这餐还没选，无需调整', true); return; }
  const boxes = document.querySelectorAll('input[name="d-' + mt + '"]:checked');
  const ids = Array.prototype.map.call(boxes, function (b) { return Number(b.value); });
  if (!ids.length) { toast('请先勾选调整后的菜品', true); return; }
  const rt = document.querySelector('select[name="rt-' + mt + '"]').value;
  const rs = document.querySelector('textarea[name="rs-' + mt + '"]').value.trim();
  if (rs.length < 2) { toast('请填写原因说明（护理要能说清为什么改）', true); return; }
  try {
    await req('/adjustments', {
      method: 'POST',
      body: JSON.stringify({ order_id: order.id, dish_ids: ids, reason_type: rt, reason: rs }),
    });
    toast('已提交，等待配餐确认');
    pickElder(S.sel);
  } catch (e) { toast(e.message, true); }
}

async function showMyAdjustments() {
  try {
    const r = await req('/adjustments');
    const rows = r.items.map(function (a) {
      const st = { pending: '<span class="tag2 warn">待确认</span>',
                   approved: '<span class="tag2">已确认</span>',
                   rejected: '<span class="tag2 bad">已拒绝</span>' }[a.status] || a.status;
      return '<tr><td>' + esc(a.elder_name) + '</td><td>' + MEAL_CN[a.meal_type] + '</td>' +
        '<td style="font-size:13px">' + a.before.map(function (x) { return x.name; }).join('、') +
        ' → <b>' + a.after.map(function (x) { return x.name; }).join('、') + '</b></td>' +
        '<td>' + st + '</td><td style="font-size:13px">' + esc(a.reason) + '</td>' +
        '<td style="font-size:13px">' + esc(a.review_note || '—') + '</td></tr>';
    }).join('');
    $app.innerHTML =
      '<header class="topbar"><h1>我的调整申请</h1>' +
        '<button class="btn sm ghost" id="back" style="margin-left:auto">返回</button></header>' +
      '<div class="section"><div class="card2">' +
        (r.items.length ? '<table><thead><tr><th>老人</th><th>餐次</th><th>调整</th>' +
          '<th>状态</th><th>原因</th><th>配餐说明</th></tr></thead><tbody>' + rows + '</tbody></table>'
          : '<div class="empty">还没有提交过调整申请</div>') +
      '</div></div>';
    document.getElementById('back').addEventListener('click', render);
  } catch (e) { toast(e.message, true); }
}

if (!S.token) renderLogin(); else load();



async function enterEdit() {
  S.edit = true;
  S.dicts = S.dicts || {};
  if (!S.dicts.disease) {
    try {
      const [dd, ds] = await Promise.all([req('/dict/disease'), req('/elders/' + S.sel + '/diseases/dict')]);
      S.dicts.disease = (ds.items && ds.items.length) ? ds.items : dd.items;
    } catch (e) { S.dicts.disease = []; }
  }
  render();
}

function bindEdit() {
  const tog = document.getElementById('toggleEdit');
  if (tog) tog.addEventListener('click', function () {
    if (S.edit) { S.edit = false; render(); } else { enterEdit(); }
  });
  if (!S.edit || !S.detail) return;
  const eid = S.sel;
  const refresh = function () { pickElder(eid); };

  const sh = document.getElementById('save-health');
  if (sh) sh.addEventListener('click', function () {
    const body = {};
    const h = document.getElementById('f-height').value;
    const w = document.getElementById('f-weight').value;
    if (h) body.height_cm = num(h);
    if (w) body.weight_kg = num(w);
    body.chewing_level = parseInt(document.getElementById('f-chew').value, 10);
    body.swallow_risk = document.getElementById('f-swallow').value === '1';
    body.appetite_level = parseInt(document.getElementById('f-appetite').value, 10);
    const kc = document.getElementById('f-kcal').value;
    const pr = document.getElementById('f-pro').value;
    const na = document.getElementById('f-na').value;
    if (kc) body.target_energy_kcal = num(kc);
    if (pr) body.target_protein_g = num(pr);
    if (na) body.target_sodium_mg = num(na);
    req('/elders/' + eid + '/health', { method: 'PUT', body: JSON.stringify(body) })
      .then(function () { toast('健康信息已保存'); refresh(); })
      .catch(function (x) { toast(x.message, true); });
  });

  const ad = document.getElementById('add-disease');
  if (ad) ad.addEventListener('click', function () {
    const code = document.getElementById('f-disease').value;
    if (!code) { toast('请选择病种', true); return; }
    req('/elders/' + eid + '/diseases', { method: 'POST', body: JSON.stringify({ disease_code: code }) })
      .then(function () { toast('已添加疾病'); refresh(); })
      .catch(function (x) { toast(x.message, true); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-del-dis]'), function (el) {
    el.addEventListener('click', function (ev) {
      ev.preventDefault();
      if (!confirm('停用这条疾病记录？')) return;
      req('/elders/' + eid + '/diseases/' + el.getAttribute('data-del-dis') + '/disable', { method: 'POST' })
        .then(function () { toast('已停用'); refresh(); })
        .catch(function (x) { toast(x.message, true); });
    });
  });

  const aa = document.getElementById('add-allergen');
  if (aa) aa.addEventListener('click', function () {
    const code = document.getElementById('f-allergen').value;
    if (!code) { toast('请选择过敏原', true); return; }
    req('/elders/' + eid + '/allergens', { method: 'POST', body: JSON.stringify({ allergen_code: code, severity: 'must' }) })
      .then(function () { toast('已添加过敏原，推荐会立即排除相关菜品'); refresh(); })
      .catch(function (x) { toast(x.message, true); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-del-alg]'), function (el) {
    el.addEventListener('click', function (ev) {
      ev.preventDefault();
      if (!confirm('停用该过敏记录？')) return;
      req('/elders/' + eid + '/allergens/' + el.getAttribute('data-del-alg'), { method: 'DELETE' })
        .then(function () { toast('已停用'); refresh(); })
        .catch(function (x) { toast(x.message, true); });
    });
  });

  const ar = document.getElementById('add-res');
  if (ar) ar.addEventListener('click', function () {
    const code = document.getElementById('f-res').value;
    const src = document.getElementById('f-src').value;
    const exp = document.getElementById('f-expire').value;
    const note = document.getElementById('f-note').value;
    if (!code) { toast('请选择限制类型', true); return; }
    const body = { restriction_code: code, source: src, severity: 'must' };
    if (exp) body.expire_at = exp + 'T23:59:59';
    if (note) body.note = note;
    req('/elders/' + eid + '/restrictions', { method: 'POST', body: JSON.stringify(body) })
      .then(function () { toast('已添加饮食限制，推荐与选餐立即按新规则过滤'); refresh(); })
      .catch(function (x) { toast(x.message, true); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-off-r]'), function (el) {
    el.addEventListener('click', function () {
      if (!confirm('停用这条饮食限制？')) return;
      req('/elders/' + eid + '/restrictions/' + el.getAttribute('data-off-r') + '/disable', { method: 'POST' })
        .then(function () { toast('已停用'); refresh(); })
        .catch(function (x) { toast(x.message, true); });
    });
  });
}

