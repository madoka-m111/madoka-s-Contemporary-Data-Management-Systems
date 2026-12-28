/* 极简前端公共脚本：统一 API 调用、登录态与渲染工具 */

const TOKEN_KEY = 'douban_token';
const USER_KEY = 'douban_user';
let redirectingToLogin = false;

function getToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

function currentUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null');
  } catch (e) {
    return null;
  }
}

function setAuth(user, token) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  renderNavUser();
}

function clearAuth() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  renderNavUser();
}

/**
 * 只接受站内相对路径作为登录后的回跳地址，避免 ?next= 被用来跳到外部站点
 * 或 javascript: 伪协议。
 */
function safeNext(raw) {
  if (!raw) return '/';
  try {
    const target = new URL(raw, location.origin);
    if (target.origin !== location.origin) return '/';
    // 返回 pathname 时也必须是单斜杠开头：绝对同源地址的 pathname 可能就是 //evil.com，
    // 直接赋给 location.href 会变成协议相对地址，绕回外站。
    if (!target.pathname.startsWith('/') || target.pathname.startsWith('//') ||
        target.pathname === '/login') {
      return '/';
    }
    return target.pathname + target.search + target.hash;
  } catch (e) {
    return '/';
  }
}

async function api(path, options) {
  const opts = Object.assign({}, options || {});
  const headers = Object.assign({ 'Content-Type': 'application/json' }, opts.headers || {});
  const token = getToken();
  if (token) headers['Authorization'] = 'Bearer ' + token;
  opts.headers = headers;
  if (opts.body && typeof opts.body !== 'string') opts.body = JSON.stringify(opts.body);

  let res;
  try {
    res = await fetch(path, opts);
  } catch (e) {
    throw new Error('网络请求失败，请确认服务是否已启动');
  }
  let body = null;
  try {
    body = await res.json();
  } catch (e) {
    throw new Error('服务器返回了非 JSON 响应（HTTP ' + res.status + '）');
  }

  // 登录态失效：清掉本地令牌并带着当前页面去登录，登录后回到原位置。
  // 登录/注册接口自身的 401 表示账号密码错误，不应触发跳转。
  if (res.status === 401 && token &&
      !path.startsWith('/api/auth/login') && !path.startsWith('/api/auth/register')) {
    const next = safeNext(location.pathname + location.search);
    clearAuth();
    if (!redirectingToLogin && location.pathname !== '/login') {
      redirectingToLogin = true;
      location.href = '/login?next=' + encodeURIComponent(next);
    }
  }

  if (!res.ok || (body && body.code !== 200 && body.code !== 201)) {
    const err = new Error((body && body.message) || ('请求失败 HTTP ' + res.status));
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body ? body.data : null;
}

function esc(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function stars(score) {
  const n = Math.round(Number(score) || 0);
  return '★'.repeat(n) + '☆'.repeat(Math.max(0, 5 - n));
}

function fmtDate(value) {
  if (!value) return '';
  return String(value).replace('T', ' ').slice(0, 16);
}

function tagHtml(tags) {
  return (tags || []).map(function (t) {
    return '<a class="tag" href="/?tag=' + encodeURIComponent(t) + '">' + esc(t) + '</a>';
  }).join('');
}

function renderNavUser() {
  const holder = document.getElementById('navUser');
  if (!holder) return;
  const user = currentUser();
  if (!user) {
    holder.innerHTML = '<a href="/login">登录 / 注册</a>';
    return;
  }
  holder.innerHTML =
    '<a href="/u/' + encodeURIComponent(user.username) + '">' + esc(user.nickname) + '</a>' +
    ' <button id="logoutBtn" class="btn">退出</button>';
  const btn = document.getElementById('logoutBtn');
  if (btn) {
    btn.addEventListener('click', function () {
      clearAuth();
      location.href = '/';
    });
  }
}

function goSearch(event) {
  if (event) event.preventDefault();
  const input = document.getElementById('navKeyword');
  const keyword = input ? input.value.trim() : '';
  location.href = '/' + (keyword ? '?keyword=' + encodeURIComponent(keyword) : '');
  return false;
}

function requireLogin(message) {
  if (!getToken()) {
    if (message) alert(message);
    location.href = '/login?next=' + encodeURIComponent(location.pathname + location.search);
    return false;
  }
  return true;
}

function showError(holder, message) {
  if (holder) holder.innerHTML = '<div class="error">' + esc(message) + '</div>';
}

function renderNavActive() {
  const path = location.pathname;
  document.querySelectorAll('#navLinks a[href]').forEach(function (link) {
    const href = link.getAttribute('href');
    const active = (href === '/ranking' && path === '/ranking') ||
      (href === '/lists' && (path === '/lists' || path.startsWith('/list/'))) ||
      (href === '/feed' && path === '/feed');
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
  });
}

function syncNavKeyword() {
  const input = document.getElementById('navKeyword');
  if (!input) return;
  const keyword = new URLSearchParams(location.search).get('keyword');
  if (keyword) input.value = keyword;
}

async function refreshSession() {
  if (!getToken()) return;
  try {
    const me = await api('/api/auth/me');
    localStorage.setItem(USER_KEY, JSON.stringify(me));
    renderNavUser();
  } catch (e) {
    // 401 已由 api() 统一处理；网络错误保留当前页面，避免白屏。
  }
}

document.addEventListener('DOMContentLoaded', function () {
  renderNavUser();
  renderNavActive();
  syncNavKeyword();
  refreshSession();
});
