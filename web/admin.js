/* 颐膳 · 管理端（模型对比 / 系统状态 / 审计日志）
 * 数据全部来自后端真实结果，不造假数。
 */
const $app = document.getElementById('app');
const S = {
  token: localStorage.getItem('ys_admin_token') || '',
  user: JSON.parse(localStorage.getItem('ys_admin_user') || 'null'),
  tab: 'model', proto: 'pop075', data: {},
};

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
  if (res.status === 401) { S.token = ''; localStorage.removeItem('ys_admin_token'); renderLogin(); }
  if (!res.ok) {
    const d = data && data.detail;
    throw new Error(typeof d === 'string' ? d : '请求失败 ' + res.status);
  }
  return data;
}

function renderLogin() {
  $app.innerHTML =
    '<div class="login" style="padding:64px 40px;max-width:420px;margin:0 auto">' +
      '<h1>管理端</h1><p class="sub">模型中心 · 系统状态 · 审计日志</p>' +
      '<div class="field"><label>账号</label><input id="u" value="admin"></div>' +
      '<div class="field"><label>密码</label><input id="p" type="password" value="admin123"></div>' +
      '<button class="btn block" id="go">登录</button>' +
      '<div class="demo">演示账号：<b>admin / admin123</b></div>' +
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
      localStorage.setItem('ys_admin_token', S.token);
      localStorage.setItem('ys_admin_user', JSON.stringify(S.user));
      load();
    } catch (e) { toast(e.message, true); }
  };
  document.getElementById('go').addEventListener('click', go);
  document.getElementById('p').addEventListener('keydown', function (e) { if (e.key === 'Enter') go(); });
}

async function load() {
  try {
    const [m, st, au, us, ro] = await Promise.all([
      req('/admin/metrics'), req('/admin/status'), req('/admin/audit?limit=30'),
      req('/admin/users'), req('/admin/roles'),
    ]);
    S.data = { metrics: m, status: st, audit: au, users: us, roles: ro.items };
    render();
  } catch (e) {
    $app.innerHTML = '<div class="boot">' + esc(e.message) + '</div>';
  }
}

function viewModel() {
  const m = S.data.metrics;
  const st = S.data.status;
  const p = m[S.proto];
  if (!p) return '<div class="empty">还没有实验数据，先跑 scripts/run_experiment.py</div>';

  const om = st.online;
  const head =
    '<div class="card2"><h3>当前在线模型</h3><div class="online">' +
      '<span class="pill">' + esc(om.algorithm) + '</span>' +
      '<span style="font-size:20px;font-weight:700">BPR 因子分解</span>' +
      '<span class="note">' + (om.ready ? '工件已加载' : '工件缺失，已降级为内容+热度') + '</span>' +
    '</div>' +
    '<p class="note" style="margin-top:12px">' + esc(om.note) + '<br>' +
      '训练于 ' + esc(om.trained_at || '—') + '　·　' +
      om.n_users + ' 位老人 × ' + om.n_dishes + ' 道菜　·　' + esc(om.artifact_meta) + '</p></div>';

  const rows = p.rows.map(function (r, i) {
    return '<tr class="' + (i === 0 ? 'best' : '') + '">' +
      '<td>' + esc(r.model) + '</td><td style="font-size:12px;color:var(--muted)">' + esc(r.params) + '</td>' +
      '<td class="num">' + r.recall.toFixed(4) + ' <span style="color:var(--muted);font-size:12px">±' + r.recall_std.toFixed(4) + '</span></td>' +
      '<td class="num">' + r.ndcg.toFixed(4) + '</td>' +
      '<td class="num">' + r.precision.toFixed(4) + '</td>' +
      '<td class="num">' + r.train_sec.toFixed(1) + ' s</td></tr>';
  }).join('');

  const maxR = Math.max.apply(null, p.rows.map(function (r) { return r.recall; }));
  const bars = p.rows.map(function (r, i) {
    const w = Math.round(r.recall / maxR * 100);
    return '<div class="bar-row"><span>' + esc(r.model) + '</span>' +
      '<span class="bar"><i class="' + (i === 0 ? 'best' : '') + '" style="width:' + w + '%"></i></span>' +
      '<span style="text-align:right">' + r.recall.toFixed(3) + '</span></div>';
  }).join('');

  const ds = p.dataset || {};
  return head +
    '<div class="card2"><h3>离线对比　' +
      '<span class="switch" style="margin-left:10px">' +
        '<button data-proto="pop075" class="' + (S.proto === 'pop075' ? 'on' : '') + '">热度负采样</button>' +
        '<button data-proto="uniform" class="' + (S.proto === 'uniform' ? 'on' : '') + '">均匀负采样</button>' +
      '</span></h3>' +
      '<p class="note" style="margin:0 0 12px">' + esc(p.generated_at) + '　·　' +
      ds.n_users + ' 用户 / ' + ds.n_items + ' 菜品 / ' + ds.n_train + ' 条训练交互　·　' +
      '评测种子 ' + ((p.protocol && p.protocol.seeds) || []).join('/') + '　·　耗时 ' + p.elapsed_sec + ' s</p>' +
      '<table><thead><tr><th>模型</th><th>参数</th><th class="num">Recall@10</th>' +
      '<th class="num">NDCG@10</th><th class="num">Precision@10</th><th class="num">训练耗时</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' +
    '<div class="card2"><h3>Recall@10 对比</h3>' + bars + '</div>' +
    '<div class="card2"><h3>怎么读这张表</h3><p class="note">' +
      '两种负采样协议下名次会翻转：均匀采样时「最热推荐」排第一，换成热度采样后掉到第三——' +
      '因为 4 万道菜里绝大多数是冷门菜，随机抽的负样本几乎不可能命中热门，热度基线白捡便宜。' +
      '<br>本文以热度采样为主协议，它更接近真实场景（用户面对的候选里一定有热门菜）。' +
      '<br>NCF 训练耗时是 ALS 的 15 倍，指标反而更低 —— 与 Rendle 等（2020）对 NCF 的复现结论一致。' +
    '</p></div>';
}

function viewStatus() {
  const c = S.data.status.counts;
  return '<div class="kpis">' +
      '<div class="kpi"><div class="k">老人档案</div><div class="v">' + c.elders + '</div></div>' +
      '<div class="kpi"><div class="k">菜品</div><div class="v">' + c.dishes + '</div></div>' +
      '<div class="kpi"><div class="k">菜单</div><div class="v">' + c.menus + '</div></div>' +
      '<div class="kpi"><div class="k">订单</div><div class="v">' + c.orders + '</div></div>' +
      '<div class="kpi"><div class="k">交互记录</div><div class="v">' + c.interactions + '</div></div>' +
      '<div class="kpi"><div class="k">待处理调整</div><div class="v">' + c.pending_adjustments + '</div></div>' +
    '</div>' +
    '<div class="card2"><h3>协同过滤工件</h3><p class="note">' +
      esc(S.data.status.online.artifact_meta) + '<br>' +
      '训练时间：' + esc(S.data.status.online.trained_at || '—') + '<br>' +
      '覆盖 ' + S.data.status.online.n_users + ' 位老人 × ' + S.data.status.online.n_dishes + ' 道菜<br>' +
      '重新训练：<code>python scripts/train_cf_service.py --epochs 80</code>' +
    '</p></div>';
}

function viewAudit() {
  const a = S.data.audit;
  if (!a.items.length) return '<div class="empty">暂无操作记录</div>';
  return '<div class="card2"><h3>最近 ' + a.items.length + ' 条操作</h3>' +
    '<table><thead><tr><th>时间</th><th>操作人</th><th>动作</th><th>对象</th><th>原因</th></tr></thead><tbody>' +
    a.items.map(function (r) {
      return '<tr><td style="font-size:13px">' + esc((r.created_at || '').replace('T', ' ').slice(5, 16)) + '</td>' +
        '<td>' + esc(r.operator) + '</td><td>' + esc(r.action) + '</td>' +
        '<td style="font-size:13px;color:var(--muted)">' + esc(r.target) + '</td>' +
        '<td style="font-size:13px">' + esc(r.reason || '—') + '</td></tr>';
    }).join('') + '</tbody></table></div>';
}


function viewUsers() {
  const us = S.data.users, roles = S.data.roles;
  if (!us.items.length) return '<div class="empty">没有账号</div>';
  return '<div class="card2"><h3>账号与权限　<span style="font-weight:400;font-size:13px;color:var(--muted)">' +
    '共 ' + us.total + ' 个账号，改了角色立即生效</span></h3>' +
    '<table><thead><tr><th>账号</th><th>姓名</th><th>角色</th><th>状态</th>' +
    '<th>最后登录</th><th>操作</th></tr></thead><tbody>' +
    us.items.map(function (u) {
      const sel = '<select data-role="' + u.id + '" style="font-size:13px;padding:4px 6px;border-radius:6px;border:1px solid var(--line)">' +
        roles.map(function (r) {
          return '<option value="' + r.code + '"' + (u.roles[0] === r.code ? ' selected' : '') + '>' + esc(r.name) + '</option>';
        }).join('') + '</select>';
      return '<tr><td><b>' + esc(u.username) + '</b>' +
          (u.bed_no ? '<br><span style="font-size:12px;color:var(--muted)">' + esc(u.bed_no) + ' 床</span>' : '') + '</td>' +
        '<td>' + esc(u.real_name) + '</td><td>' + sel + '</td>' +
        '<td>' + (u.is_active ? '<span class="pill">正常</span>' : '<span class="pill warn">已停用</span>') + '</td>' +
        '<td style="font-size:13px;color:var(--muted)">' + esc((u.last_login_at || '—').replace('T', ' ').slice(5, 16)) + '</td>' +
        '<td><button class="btn sm ghost" data-toggle="' + u.id + '" data-active="' + (u.is_active ? '1' : '0') + '">' +
          (u.is_active ? '停用' : '启用') + '</button> ' +
          '<button class="btn sm ghost" data-pwd="' + u.id + '">重置密码</button></td></tr>';
    }).join('') + '</tbody></table>' +
    '<p class="note" style="margin-top:12px">不能移除自己的管理员角色，也不能停用自己——否则没人能管理系统。</p></div>';
}
function render() {
  let body = '';
  if (S.tab === 'model') body = viewModel();
  else if (S.tab === 'status') body = viewStatus();
  else if (S.tab === 'users') body = viewUsers();
  else body = viewAudit();

  $app.innerHTML =
    '<header class="topbar"><h1>管理端</h1>' +
      '<span class="who">' + esc(S.user ? S.user.real_name : '') + '</span>' +
      '<button class="btn sm ghost" id="btnOut" style="margin-left:12px">退出</button></header>' +
    '<div class="section"><div class="tabs">' +
      '<button data-tab="model" class="' + (S.tab === 'model' ? 'on' : '') + '">模型中心</button>' +
      '<button data-tab="status" class="' + (S.tab === 'status' ? 'on' : '') + '">系统状态</button>' +
      '<button data-tab="users" class="' + (S.tab === 'users' ? 'on' : '') + '">账号管理</button>' +
      '<button data-tab="audit" class="' + (S.tab === 'audit' ? 'on' : '') + '">审计日志</button>' +
    '</div>' + body + '</div>';

  Array.prototype.forEach.call(document.querySelectorAll('[data-tab]'), function (el) {
    el.addEventListener('click', function () { S.tab = el.getAttribute('data-tab'); render(); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-proto]'), function (el) {
    el.addEventListener('click', function () { S.proto = el.getAttribute('data-proto'); render(); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-role]'), function (el) {
    el.addEventListener('change', function () {
      req('/admin/users/' + el.getAttribute('data-role') + '/roles', {
        method: 'PUT', body: JSON.stringify({ roles: [el.value] }),
      }).then(function () { toast('角色已更新'); load(); })
        .catch(function (e) { toast(e.message, true); load(); });
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-toggle]'), function (el) {
    el.addEventListener('click', function () {
      const on = el.getAttribute('data-active') === '1';
      if (on && !confirm('确定停用这个账号？停用后无法登录')) return;
      req('/admin/users/' + el.getAttribute('data-toggle') + '/active', {
        method: 'PUT', body: JSON.stringify({ is_active: !on }),
      }).then(function () { toast(on ? '已停用' : '已启用'); load(); })
        .catch(function (e) { toast(e.message, true); });
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-pwd]'), function (el) {
    el.addEventListener('click', function () {
      const pwd = prompt('输入新密码（至少 6 位）');
      if (!pwd) return;
      if (pwd.length < 6) { toast('密码至少 6 位', true); return; }
      req('/admin/users/' + el.getAttribute('data-pwd') + '/password', {
        method: 'POST', body: JSON.stringify({ password: pwd }),
      }).then(function () { toast('密码已重置'); })
        .catch(function (e) { toast(e.message, true); });
    });
  });
  document.getElementById('btnOut').addEventListener('click', function () {
    localStorage.removeItem('ys_admin_token'); localStorage.removeItem('ys_admin_user');
    S.token = ''; S.user = null; renderLogin();
  });
}

if (!S.token) renderLogin(); else load();

