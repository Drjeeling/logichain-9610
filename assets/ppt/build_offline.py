"""构建单文件离线演示版 HTML。

输入：web/index.html + static/css/main.css + static/js/app.js + offline_data.json
输出：智关Agent9610_离线演示版.html

特点：
- CSS / JS / 单据原图 全部内联，双击即开，无需网络与 Python
- fetch 拦截到内置快照：四个场景、法规问答、节点数据均为线上真实运行结果
- 场景匹配优先级：文件名发票号 → 单据字段 → 默认场景三
- AMap 用桩替代，地图区域不渲染但不影响主流程
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"
PPT = ROOT / "assets" / "ppt"
OUT = ROOT / "智关Agent9610_离线演示版.html"

html = (WEB / "index.html").read_text(encoding="utf-8")
css = (WEB / "static" / "css" / "main.css").read_text(encoding="utf-8")
form_css_path = WEB / "static" / "css" / "form.css"
form_css = form_css_path.read_text(encoding="utf-8") if form_css_path.exists() else ""
appjs = (WEB / "static" / "js" / "app.js").read_text(encoding="utf-8")
decljs_path = WEB / "static" / "js" / "decl_form.js"
decljs = decljs_path.read_text(encoding="utf-8") if decljs_path.exists() else ""
data = json.loads((PPT / "offline_data.json").read_text(encoding="utf-8"))
decl_path = PPT / "offline_decl.json"
decl_data = json.loads(decl_path.read_text(encoding="utf-8")) if decl_path.exists() else {}

# 单据原图：<img>/<a> 不经过 fetch，构建期把 png_url 换成内嵌 data URL
appjs = appjs.replace(
    'src="${s.png_url}"',
    'src="${(window.__OFFLINE_IMG__||{})[s.png_url]||s.png_url}"',
)
appjs = appjs.replace(
    'href="${s.png_url}"',
    'href="${(window.__OFFLINE_IMG__||{})[s.png_url]||s.png_url}"',
)
appjs = "window.__OFFLINE_IMG__ = " + json.dumps(
    data.get("images", {}), ensure_ascii=False
) + ";\n" + appjs

MAP_FALLBACK = """
/* 地图加载失败时的占位提示，不影响其余关务功能 */
(function(){
  window.addEventListener('load', function(){
    setTimeout(function(){
      var c = document.getElementById('mapContainer');
      if (c && typeof window.AMap === 'undefined' && !c.innerHTML.trim()) {
        c.innerHTML = '<div style="height:100%;display:flex;align-items:center;'
          + 'justify-content:center;padding:24px;text-align:center;color:#7a8899;'
          + 'font:13px/1.8 \\'Microsoft YaHei\\',sans-serif;">'
          + '地图需联网加载高德 SDK，当前环境未能连接<br>'
          + '其余关务功能不受影响</div>';
      }
    }, 7000);
  });
})();
"""

OFFLINE_SHIM = r"""
/* 离线演示版：拦截 fetch，返回真实运行快照 */
(function(){
  var D = window.__OFFLINE_DATA__ || {};
  var runs = D.runs || {};
  var images = D.images || {};
  var DECL = window.__OFFLINE_DECL__ || {};

  function pickDecl(init){
    var body = null;
    try { body = JSON.parse((init && init.body) || '{}'); } catch(e) {}
    var decl = (body && body.declaration) || {};
    var keys = [decl.order_id, decl.logistics_no, decl.hs_code];
    for (var i = 0; i < keys.length; i++) {
      if (keys[i] && DECL[keys[i]]) return DECL[keys[i]];
    }
    var ks = Object.keys(DECL);
    return ks.length ? DECL[ks[0]] : null;
  }
  function declResponse(init, isXlsx){
    var item = pickDecl(init);
    if (!item) return Promise.resolve(errResponse('未找到对应的清单数据'));
    // 请求体里的 meta 是最新的分流/风险信息，合并覆盖预生成的旧值
    var reqMeta = null;
    try { reqMeta = (JSON.parse((init && init.body) || '{}') || {}).meta || null; } catch(e) {}
    if (isXlsx) {
      if (!item.xlsx_b64) return Promise.resolve(errResponse('该场景没有预置导出文件'));
      var bytes = b64ToBytes(item.xlsx_b64);
      return Promise.resolve(new Response(bytes, {
        status: 200,
        headers: { 'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }
      }));
    }
    var payload = item.payload;
    if (reqMeta) {
      var merged = {};
      var base = payload.meta || {};
      var k;
      for (k in base) merged[k] = base[k];
      for (k in reqMeta) merged[k] = reqMeta[k];
      payload = Object.assign({}, payload, { meta: merged });
    }
    return Promise.resolve(jsonResponse({ status: 'ok', payload: payload }));
  }

  function jsonResponse(obj){
    return new Response(JSON.stringify(obj), {
      status: 200, headers: { 'Content-Type': 'application/json' }
    });
  }
  function errResponse(msg){
    return jsonResponse({ detail: msg });
  }
  function b64ToBytes(b64){
    var bin = atob(b64);
    var len = bin.length;
    var bytes = new Uint8Array(len);
    for (var i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }
  function imageResponse(dataUrl){
    var comma = dataUrl.indexOf(',');
    var meta = dataUrl.slice(0, comma);
    var mime = meta.slice(5).split(';')[0] || 'image/png';
    var bytes = b64ToBytes(dataUrl.slice(comma + 1));
    return new Response(bytes, { status: 200, headers: { 'Content-Type': mime } });
  }
  function findImage(path){
    var candidates = [path, decodeURIComponent(path)];
    for (var i = 0; i < candidates.length; i++) {
      if (images[candidates[i]]) return images[candidates[i]];
    }
    var base = decodeURIComponent(path.split('/').pop());
    var keys = Object.keys(images);
    for (var j = 0; j < keys.length; j++) {
      if (decodeURIComponent(keys[j].split('/').pop()) === base) return images[keys[j]];
    }
    return null;
  }

  function allDocs(){    var out = [];
    Object.keys(runs).forEach(function(sid){
      var doc = (runs[sid] || {}).recognized;
      if (doc) out.push({ sid: sid, doc: doc });
    });
    return out;
  }
  function matchByDoc(doc){
    if (!doc) return null;
    var list = allDocs();
    var keys = ['invoice_no', 'cargo_name'];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      if (!doc[k]) continue;
      for (var j = 0; j < list.length; j++) {
        if (list[j].doc[k] === doc[k]) return list[j].sid;
      }
    }
    if (doc.cargo_name) {
      var head = String(doc.cargo_name).slice(0, 4);
      for (var m = 0; m < list.length; m++) {
        var cn = String(list[m].doc.cargo_name || '').slice(0, 4);
        if (head && head === cn) return list[m].sid;
      }
    }
    return null;
  }
  function matchByName(fileName){
    if (!fileName) return null;
    var norm = decodeURIComponent(fileName);
    var list = allDocs();
    for (var i = 0; i < list.length; i++) {
      var inv = list[i].doc.invoice_no;
      if (inv && norm.indexOf(inv) >= 0) return list[i].sid;
    }
    var byScene = { scene1_ip: 'RX-INV', scene2_dg: 'HT-EXP', scene3_green: 'BY-EXP', scene4_lowvalue: 'RD-EXP' };
    var sids = Object.keys(byScene);
    for (var j = 0; j < sids.length; j++) {
      if (norm.indexOf(byScene[sids[j]]) >= 0) return sids[j];
    }
    return null;
  }

  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;

  window.fetch = function(input, init){
    var url = typeof input === 'string' ? input : (input && input.url) || '';
    var path = url.split('?')[0];

    // 单据原图（PNG）直接回内置字节
    if (/\.png$/i.test(path)) {
      var img = findImage(path);
      if (img) return Promise.resolve(imageResponse(img));
      return Promise.resolve(new Response(new Uint8Array(0), { status: 404 }));
    }

    if (path.indexOf('/api/nodes') >= 0) return Promise.resolve(jsonResponse(D.nodes || {}));
    if (path.indexOf('/api/scenarios') >= 0) return Promise.resolve(jsonResponse(D.scenarios || {}));
    if (path.indexOf('/api/kb/stats') >= 0) {
      return Promise.resolve(jsonResponse({ chunks: 324, searchable: 315 }));
    }

    if (path.indexOf('/samples/') >= 0) {
      var name = decodeURIComponent(path.split('/').pop());
      var s = (D.samples || {})[name];
      if (s) return Promise.resolve(jsonResponse(s));
      return Promise.resolve(errResponse('离线演示版未内置该示例单据'));
    }

    if (path.indexOf('/api/recognize_and_dispatch') >= 0) {
      var fd = init && init.body;
      var file = fd && fd.get ? fd.get('file') : null;
      var fromName = matchByName(file && file.name);
      if (file && file.text) {
        return file.text().then(function(text){
          var doc = null;
          try { doc = JSON.parse(text); } catch(e) { doc = null; }
          var sid = fromName || matchByDoc(doc) || 'scene3_green';
          var run = runs[sid] || {};
          return jsonResponse({
            query: run.query || '离线演示：帮我做9610出口申报',
            recognized: run.recognized || doc || {},
            dispatch: run.dispatch || {},
            offline_sid: sid
          });
        });
      }
      var sid0 = fromName || 'scene3_green';
      var run0 = runs[sid0] || {};
      return Promise.resolve(jsonResponse({
        query: run0.query || '',
        recognized: run0.recognized || {},
        dispatch: run0.dispatch || {},
        offline_sid: sid0
      }));
    }

    if (path.indexOf('/api/dispatch') >= 0) {
      var sid2 = 'scene3_green';
      try {
        var payload = JSON.parse((init && init.body) || '{}');
        sid2 = matchByDoc(payload.doc_fields) || sid2;
        if (payload.query && sid2 === 'scene3_green') {
          if (payload.query.indexOf('电池') >= 0 || payload.query.indexOf('充电宝') >= 0) sid2 = 'scene2_dg';
          else if (payload.query.indexOf('iPhone') >= 0 || payload.query.indexOf('音响') >= 0) sid2 = 'scene1_ip';
        }
      } catch(e) {}
      var run2 = runs[sid2] || runs.scene3_green || {};
      return Promise.resolve(jsonResponse(run2.dispatch || {}));
    }

    if (path.indexOf('/api/kb/ask') >= 0) {
      var kb = D.kb || {};
      var keys = Object.keys(kb);
      if (keys.length) return Promise.resolve(jsonResponse(kb[keys[0]]));
      return Promise.resolve(errResponse('离线演示版未内置该问题'));
    }
    if (path.indexOf('/api/kb/search') >= 0) {
      return Promise.resolve(jsonResponse({ results: [] }));
    }
    if (path.indexOf('/api/declaration/build') >= 0) {
      return declResponse(init, false);
    }
    if (path.indexOf('/api/declaration/xlsx') >= 0) {
      return declResponse(init, true);
    }
    if (path.indexOf('/api/routes') >= 0) {
      return Promise.resolve(errResponse('离线演示版未内置运输询价，请访问在线版'));
    }
    if (path.indexOf('/api/health') >= 0) {
      return Promise.resolve(jsonResponse({ status: 'offline', llm_enabled: false }));
    }

    if (nativeFetch) return nativeFetch(input, init);
    return Promise.resolve(errResponse('离线演示版不支持该请求'));
  };

  window.addEventListener('DOMContentLoaded', function(){
    var bar = document.createElement('div');
    bar.textContent = '离线演示版 · 界面与四场景结果为真实系统运行快照，不调用大模型';
    bar.style.cssText = [
      'position:fixed','left:0','right:0','bottom:0','z-index:99999',
      'background:#14324F','color:#FBF8F3','font:12px/32px "Microsoft YaHei",sans-serif',
      'text-align:center','letter-spacing:.5px','pointer-events:none','opacity:.94'
    ].join(';');
    document.body.appendChild(bar);
  });
})();
"""

html = re.sub(
    r'<link rel="stylesheet" href="/static/css/main\.css[^"]*">',
    lambda m: "<style>\n" + css + "\n</style>",
    html,
)
# 保留真实高德 SDK：公网部署时地图需正常渲染；
# file:// 或无网络环境下由 app.js 的 initMap 守卫静默降级

# 已内联的样式与脚本，移除原始外链避免线上 404
html = re.sub(
    r'<link rel="stylesheet" href="/static/css/form\.css[^"]*">',
    "",
    html,
)
html = re.sub(
    r'<script src="/static/js/decl_form\.js[^"]*"></script>',
    "",
    html,
)

# 内联空图标，避免浏览器请求 /favicon.ico 产生 404
html = html.replace("</head>", '<link rel="icon" href="data:,">\n</head>', 1)

if form_css:
    html = html.replace("</head>", "<style>\n" + form_css + "\n</style>\n</head>", 1)

inline_js = (
    "<script>window.__OFFLINE_DATA__ = "
    + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    + ";</script>\n<script>window.__OFFLINE_DECL__ = "
    + json.dumps(decl_data, ensure_ascii=False, separators=(",", ":"))
    + ";</script>\n<script>"
    + OFFLINE_SHIM
    + "</script>\n<script>\n"
    + appjs
    + "\n</script>"
    + ("\n<script>\n" + decljs + "\n</script>" if decljs else "")
    + "\n<script>\n" + MAP_FALLBACK + "\n</script>"
)
html = re.sub(
    r'<script src="/static/js/app\.js[^"]*"></script>',
    lambda m: inline_js,
    html,
)
html = html.replace(
    "</title>",
    "</title>\n    <meta name=\"offline-build\" content=\"snapshot\">",
)

OUT.write_text(html, encoding="utf-8")
print("built:", OUT, round(len(html.encode("utf-8")) / 1024, 1), "KB")
