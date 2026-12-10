// 公共请求封装：统一注入 token，401/403 自动回登录页
window.CRM = (function () {
  function token() { return localStorage.getItem('crm_token') || ''; }
  function user() {
    try { return JSON.parse(localStorage.getItem('crm_user') || '{}'); }
    catch (e) { return {}; }
  }
  async function api(path, options) {
    const opt = options || {};
    opt.headers = Object.assign({'Content-Type': 'application/json', 'X-Token': token()}, opt.headers || {});
    const res = await fetch(path, opt);
    let body = {};
    try { body = await res.json(); } catch (e) { body = {ok: false, error: {msg: '响应解析失败'}}; }
    if (res.status === 403 || res.status === 401) {
      localStorage.removeItem('crm_token');
      localStorage.removeItem('crm_user');
      location.href = '/login';
      return body;
    }
    return body;
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, c => (
      {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]
    ));
  }
  return {api: api, token: token, user: user, esc: esc};
})();
