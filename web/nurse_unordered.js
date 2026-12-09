/* 未选餐名单视图（线框 08）—— 追加到 nurse.js 末尾后由 render 调用 */

async function openUnordered() {
  try {
    S.view = 'unordered';
    S.uo = await req('/nurse/unordered');
    if (!S.uoMeal) S.uoMeal = 'lunch';
    S.pick = null;
    render();
  } catch (e) { toast(e.message, true); }
}

function viewUnorderedHtml() {
  const u = S.uo;
  if (!u) return '<div class="empty">加载中…</div>';
  const tabs = u.meals.map(function (m) {
    const on = S.uoMeal === m.meal_type;
    const cnt = m.unordered === undefined ? '' : ' (' + m.unordered + ')';
    return '<button data-uomeal="' + m.meal_type + '" class="' + (on ? 'on' : '') + '">' +
      (MEAL_CN[m.meal_type] || m.meal_type) + cnt + '</button>';
  }).join('');
  const m = u.meals.filter(function (x) { return x.meal_type === S.uoMeal; })[0];
  if (!m || !m.menu_id) {
    return '<div class="card2"><div class="tabs2">' + tabs + '</div>' +
      '<div class="empty">' + esc((m && m.hint) || '该餐没有菜单') + '</div></div>';
  }

  const blocked = m.blocked.length
    ? '<div class="card2" style="border-color:#e4a9a3"><h3 style="color:#8d2b25">需要人工安排（' +
        m.blocked.length + ' 人）</h3>' +
      m.blocked.map(function (x) {
        return '<div style="font-size:14px;margin-bottom:6px">' + esc(x.name) + '（' + esc(x.bed_no) +
          ' 床）今日全部菜品都被饮食限制排除，建议联系配餐单独制作</div>';
      }).join('') + '</div>'
    : '';

  const groups = m.groups.map(function (g) {
    const rows = g.items.map(function (x) {
      const tone = x.reason === 'no_dish' ? 'bad' : (x.reason === 'inactive' ? 'warn' : '');
      return '<tr><td>' + esc(x.name) + '</td><td>' + esc(x.bed_no) + '</td>' +
        '<td><span class="tag2 ' + tone + '">' + esc(x.reason_text) + '</span></td>' +
        '<td><button class="btn sm ghost" data-proxy="' + x.elder_id + '">代选</button></td></tr>';
    }).join('');
    return '<div class="card2"><h3>' + g.floor_no + ' 楼　' +
      '<span style="font-weight:400;font-size:13px;color:var(--muted)">' + g.count + ' 人未选</span></h3>' +
      '<table><thead><tr><th>姓名</th><th>床位</th><th>原因</th><th>操作</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>';
  }).join('');

  const picker = S.pick ? renderPicker() : '';

  return '<div class="card2"><h3>' + u.menu_date + ' · 未选餐名单</h3>' +
      '<div class="tabs2">' + tabs + '</div>' +
      '<p class="note">已选 ' + m.ordered + ' / ' + m.total_elders + ' 人，未选 ' +
        m.unordered + ' 人，其中 ' + m.blocked_count + ' 人无合适菜品。</p></div>' +
    picker + blocked + groups;
}

function renderPicker() {
  const p = S.pick;
  if (!p.dishes) return '<div class="card2"><div class="empty">加载可选菜品…</div></div>';
  const opts = p.dishes.map(function (d) {
    const on = p.sel.has(d.id) ? ' checked' : '';
    return '<label><input type="checkbox" data-pickdish="' + d.id + '"' + on + '><span>' +
      esc(d.name) + '</span></label>';
  }).join('');
  return '<div class="card2" style="border-color:var(--navy)">' +
    '<h3>为 ' + esc(p.name) + '（' + esc(p.bed_no) + ' 床）代选 · ' + MEAL_CN[p.meal] + '</h3>' +
    '<div class="pick2">' + (opts || '<span class="muted">没有可选项</span>') + '</div>' +
    '<div class="row" style="margin-top:12px">' +
      '<button class="btn sm" id="doProxy">提交代选</button>' +
      '<button class="btn sm ghost" id="cancelProxy">取消</button></div>' +
    '<p class="note">代选会记录操作人（来源=护理），并写审计日志。</p></div>';
}

async function startProxy(elderId) {
  const u = S.uo;
  const m = u.meals.filter(function (x) { return x.meal_type === S.uoMeal; })[0];
  let target = null;
  m.groups.forEach(function (g) { g.items.forEach(function (x) { if (x.elder_id === elderId) target = x; }); });
  S.pick = { eid: elderId, name: target ? target.name : '', bed_no: target ? target.bed_no : '',
             meal: S.uoMeal, menu_id: m.menu_id, dishes: null, sel: new Set() };
  render();
  try {
    const el = await req('/menus/' + m.menu_id + '/eligible?elder_id=' + elderId);
    S.pick.dishes = el.eligible;
    render();
  } catch (e) { toast(e.message, true); S.pick = null; render(); }
}

async function submitProxy() {
  const p = S.pick;
  if (!p || !p.sel.size) { toast('请先勾选菜品', true); return; }
  try {
    await req('/orders/submit-for/' + p.eid, {
      method: 'POST',
      body: JSON.stringify({ menu_date: S.uo.menu_date, meal_type: p.meal,
                             dish_ids: Array.from(p.sel) }),
    });
    toast('代选成功');
    S.pick = null;
    await openUnordered();
  } catch (e) { toast(e.message, true); }
}

function bindUnordered() {
  Array.prototype.forEach.call(document.querySelectorAll('[data-uomeal]'), function (el) {
    el.addEventListener('click', function () {
      S.uoMeal = el.getAttribute('data-uomeal');
      S.pick = null;
      render();
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-proxy]'), function (el) {
    el.addEventListener('click', function () { startProxy(Number(el.getAttribute('data-proxy'))); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-pickdish]'), function (el) {
    el.addEventListener('change', function () {
      const id = Number(el.getAttribute('data-pickdish'));
      if (el.checked) S.pick.sel.add(id); else S.pick.sel.delete(id);
    });
  });
  const d = document.getElementById('doProxy');
  if (d) d.addEventListener('click', submitProxy);
  const c = document.getElementById('cancelProxy');
  if (c) c.addEventListener('click', function () { S.pick = null; render(); });
}
