/**
 * 胖乖转发后端（Node.js 版，零依赖）。
 *
 * ## 为什么有这一份
 *
 * Python 那版用了 `@dataclass(slots=True)`，那是 3.10+ 才有的语法。
 * 服务器上是 3.8/3.9 就直接崩：
 *
 *     TypeError: dataclass() got an unexpected keyword argument 'slots'
 *
 * 与其让用户去升级 Python，不如用 Node 重写 —— 明途守护的后端本来就是 Node，
 * 这台机器上肯定有。
 *
 * ## 设计
 *
 * **不依赖任何 npm 包**。只用内置的 `http` / `https` / `url` / `crypto`。
 * 协议部分照搬已经验证能通的那套常量：`okhttp/3.14.9` + `android_app` + `Redmi`。
 *
 * ## 起
 *
 *     node relay.js
 *     node relay.js --port 8900 --key 你的密钥
 *
 * 或者双击同目录的 `start_relay.bat`。
 *
 * ## 接口
 *
 *     GET  /health                存活
 *     POST /proxy/<原路径>        转发（body 是表单）
 *
 * @version 0.4.0-node
 */

'use strict';

const http = require('http');
const https = require('https');
const urlMod = require('url');
const crypto = require('crypto');
const querystring = require('querystring');
const fs = require('fs');
const path = require('path');

const VERSION = '0.4.0-node';

// ══════════════════ 协议常量（照搬已验证能通的那套） ══════════════════

const PG_BASE = 'userapi.qiekj.com';
const PG_VERSION = '1.52.0';
const PG_CHANNEL = 'android_app';
const PG_BRAND = 'Redmi';
const PG_UA = 'okhttp/3.14.9';

const PATHS = {
  send_code: '/common/sms/sendCode',
  reg: '/user/reg',
  user_info: '/user/getUserInfo',
  nearby_shops: '/shop/nearby/list',
  shop_points: '/appointNew/point/listByShopId',
  latest_used: '/goods/latestUsed',
  shop_list: '/shop/list',
};

// ══════════════════ 运行时状态 ══════════════════

const HERE = __dirname;
let RELAY_KEY = '';
const COUNTER = { ok: 0, fail: 0, since: Date.now() };

// ══════════════════ 工具 ══════════════════

function log(msg) {
  const line = new Date().toTimeString().slice(0, 8) + '  ' + msg;
  console.log(line);
  try {
    fs.appendFileSync(path.join(HERE, 'relay.log'), line + '\n', 'utf8');
  } catch (e) {
    /* 日志写不进去不影响主流程 */
  }
}

function loadOrMakeKey() {
  const kf = path.join(HERE, 'relay.key');
  try {
    if (fs.existsSync(kf)) {
      const k = fs.readFileSync(kf, 'utf8').trim();
      if (k) return k;
    }
  } catch (e) { /* ignore */ }
  // 默认密钥与插件里内置的一致 —— 两边装上就能用
  const k = 'rk_haut_pangguai_2026';
  try {
    fs.writeFileSync(kf, k, 'utf8');
  } catch (e) { /* ignore */ }
  return k;
}

/** 造请求头。与 Python 侧逐项一致。 */
function pgHeaders(token) {
  const h = {
    Accept: '*/*',
    Version: PG_VERSION,
    channel: PG_CHANNEL,
    phoneBrand: PG_BRAND,
    'User-Agent': PG_UA,
    Connection: 'keep-alive',
    timestamp: String(Date.now()),
  };
  if (token) h.Authorization = token;
  return h;
}

/**
 * 打一条胖乖接口。
 *
 * @returns {Promise<{kind:string, code:number, msg:string, data:any}>}
 *   kind: 'ok' | 'login' | 'rejected' | 'failed'
 */
function pgCall(targetPath, form, token, timeoutMs) {
  return new Promise((resolve) => {
    const body = querystring.stringify(form || {});
    const headers = pgHeaders(token);
    headers['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8';
    headers['Content-Length'] = Buffer.byteLength(body);

    const req = https.request(
      {
        hostname: PG_BASE,
        path: targetPath,
        method: 'POST',
        headers,
        timeout: timeoutMs || 20000,
      },
      (res) => {
        let raw = '';
        res.setEncoding('utf8');
        res.on('data', (d) => { raw += d; });
        res.on('end', () => {
          resolve(parsePgResponse(raw, res.statusCode));
        });
      }
    );

    req.on('error', (e) => {
      resolve({ kind: 'failed', code: 0, msg: '连不上胖乖：' + e.message, data: null });
    });
    req.on('timeout', () => {
      req.destroy();
      resolve({ kind: 'failed', code: 0, msg: '连胖乖超时', data: null });
    });

    req.write(body);
    req.end();
  });
}

/** 把胖乖的回包翻成统一形状。 */
function parsePgResponse(raw, status) {
  const text = (raw || '').trim();

  const head = text.slice(0, 200).toLowerCase();
  if (head.startsWith('<!doctype') || head.startsWith('<html')) {
    return {
      kind: 'failed',
      code: status || 0,
      msg:
        '服务器回的是网页而不是数据（多半被 WAF 拦了，或者路径不对）。\n' +
        '   · 出口 IP 在境外/机房 → 换成国内住宅宽带\n' +
        '   · 出口 IP 走代理        → 关掉代理直连',
      data: null,
    };
  }

  let j;
  try {
    j = JSON.parse(text);
  } catch (e) {
    return {
      kind: 'failed',
      code: status || 0,
      msg: '回包不是 JSON（开头：' + text.slice(0, 80) + '）',
      data: null,
    };
  }

  if (!j || typeof j !== 'object') {
    return { kind: 'failed', code: status || 0, msg: '回包不是对象', data: null };
  }

  const code = Number(j.code);
  if (Number.isNaN(code)) {
    return { kind: 'failed', code: 0, msg: '回包里的 code 不是数字：' + String(j.code).slice(0, 60), data: null };
  }

  if (code === 0) return { kind: 'ok', code, msg: j.msg || 'ok', data: j.data };
  if (code === 2) return { kind: 'login', code, msg: j.msg || '需要先登录', data: j.data };
  return { kind: 'rejected', code, msg: j.msg || '', data: j.data };
}

/** 按状态码回 JSON。 */
function sendJson(res, status, payload) {
  const data = Buffer.from(JSON.stringify(payload), 'utf8');
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': data.length,
  });
  res.end(data);
}

/** 定长比较密钥，别让响应时间泄露信息。 */
function keyOk(got) {
  const a = Buffer.from(String(got || ''), 'utf8');
  const b = Buffer.from(String(RELAY_KEY), 'utf8');
  if (a.length !== b.length) return false;
  try {
    return crypto.timingSafeEqual(a, b);
  } catch (e) {
    return false;
  }
}

// ══════════════════ 服务器 ══════════════════

const server = http.createServer((req, res) => {
  const parsed = urlMod.parse(req.url, true);
  const p = (parsed.pathname || '').replace(/\/+$/, '') || '/';

  // ── 健康检查（不鉴权，部署探针要用）──
  if (p === '/health') {
    sendJson(res, 200, {
      ok: true,
      data: {
        version: VERSION,
        runtime: 'node ' + process.version,
        ua: PG_UA,
        uptime_s: Math.floor((Date.now() - COUNTER.since) / 1000),
        relayed_ok: COUNTER.ok,
        relayed_fail: COUNTER.fail,
      },
    });
    return;
  }

  // ── 说明页（浏览器打开 / 或 /proxy 时给个提示）──
  //
  // 很多人会在浏览器里敲 /proxy 想「验证一下通不通」，
  // 但 /proxy 后面必须跟具体路径、而且必须是 POST，直接打开只会吃 404。
  // 这里给一段能照着做的说明，而不是冷冰冰的 404。
  if (req.method === 'GET' && (p === '/' || p === '/proxy')) {
    const lines2 = [
      'Pangguai Relay ' + VERSION,
      '',
      '这个地址是给 AstrBot 插件用的，不是给人看的网页。',
      '',
      '想确认服务活着 —— 打开这个：',
      '    http://' + (req.headers.host || ('<本机IP>:' + 8900)) + '/health',
      '',
      '真正的转发要 POST，路径是 /proxy/<胖乖的路径>：',
      '    POST /proxy/common/sms/sendCode',
      '    X-Relay-Key: <密钥>',
      '    Content-Type: application/x-www-form-urlencoded',
      '    body: phone=13800138000&template=reg',
      '',
      '境外那台不用手配 —— 插件里内置了地址和密钥，',
      '直连被 WAF 拦时会自动切过来。',
    ];
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end(lines2.join('\n'));
    return;
  }

  if (req.method !== 'POST') {
    sendJson(res, 404, {
      ok: false,
      message: '路径不对。转发要 POST /proxy/<胖乖路径>；看服务状态用 GET /health',
      hint: '浏览器打开 / 或 /proxy 有说明',
    });
    return;
  }

  if (!p.startsWith('/proxy/')) {
    sendJson(res, 404, {
      ok: false,
      message: '路径不对。转发要 POST /proxy/<胖乖路径>；看服务状态用 GET /health',
      hint: '浏览器打开 / 或 /proxy 有说明',
    });
    return;
  }

  // ── 鉴权 ──
  const got = req.headers['x-relay-key'] || parsed.query.key || '';
  if (!keyOk(got)) {
    sendJson(res, 401, { ok: false, message: '缺 X-Relay-Key，或者密钥不对' });
    return;
  }

  // /proxy/common/sms/sendCode → /common/sms/sendCode
  const targetPath = '/' + p.slice('/proxy/'.length);

  // ── 读 body ──
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on('data', (c) => {
    size += c.length;
    if (size > 500 * 1024) {
      aborted = true;
      sendJson(res, 413, { ok: false, message: 'body 太大了' });
      req.destroy();
      return;
    }
    chunks.push(c);
  });

  req.on('end', async () => {
    if (aborted) return;

    const raw = Buffer.concat(chunks).toString('utf8');
    let form = {};
    try {
      form = querystring.parse(raw) || {};
      // querystring.parse 的值可能是数组，取第一个
      for (const k of Object.keys(form)) {
        if (Array.isArray(form[k])) form[k] = form[k][0];
      }
    } catch (e) {
      form = {};
    }

    const token = req.headers['x-pg-token'] || '';
    log('→ ' + targetPath + '  form=[' + Object.keys(form).join(',') + ']');

    try {
      const r = await pgCall(targetPath, form, token, 20000);

      if (r.kind === 'ok' || r.kind === 'login') {
        COUNTER.ok++;
        sendJson(res, 200, { code: r.code, msg: r.msg, data: r.data });
      } else if (r.kind === 'rejected') {
        COUNTER.ok++;
        sendJson(res, 200, { code: r.code, msg: r.msg, data: r.data });
      } else {
        COUNTER.fail++;
        log('✗ 转发失败：' + String(r.msg).slice(0, 120));
        sendJson(res, 502, { ok: false, message: r.msg });
      }
    } catch (e) {
      COUNTER.fail++;
      log('✗ 异常：' + e.message);
      sendJson(res, 502, { ok: false, message: '转发失败：' + e.message });
    }
  });

  req.on('error', (e) => {
    log('✗ 读请求出错：' + e.message);
  });
});

// ══════════════════ 启动 ══════════════════

function arg(name, def) {
  const i = process.argv.indexOf('--' + name);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : def;
}

function localIPs() {
  const os = require('os');
  const out = [];
  const ifs = os.networkInterfaces();
  for (const name of Object.keys(ifs)) {
    for (const info of ifs[name] || []) {
      if (info.family === 'IPv4' && !info.internal) out.push(info.address);
    }
  }
  return out;
}

async function main() {
  const port = parseInt(arg('port', '8900'), 10);
  const host = arg('host', '0.0.0.0');

  RELAY_KEY = arg('key', '') || process.env.HAUT_RELAY_KEY || loadOrMakeKey();

  console.log('='.repeat(64));
  console.log('  胖乖转发后端  v' + VERSION);
  console.log('='.repeat(64));
  console.log('');
  console.log('  Node：' + process.version);
  console.log('  监听：http://' + host + ':' + port);
  console.log('  密钥：' + RELAY_KEY);
  console.log('  密钥文件：' + path.join(HERE, 'relay.key'));
  console.log('');

  const ips = localIPs();
  if (ips.length) {
    console.log('  本机 IP：');
    for (const ip of ips) console.log('    http://' + ip + ':' + port + '/proxy');
    console.log('');
  }

  // 先自测一次直连
  console.log('  自测直连胖乖…');
  const probe = await pgCall('/slot/get', { slotKey: 'android_home_newcomer_switch' }, '', 15000);
  if (probe.kind === 'ok') {
    console.log('    OK  直连能通（code=0）');
  } else if (probe.kind === 'rejected') {
    console.log('    OK  走到业务层了（code=' + probe.code + '）—— 直连没问题');
  } else {
    console.log('    !!  直连失败：' + String(probe.msg).slice(0, 100));
    console.log('        这台也打不通胖乖的话，转发就没意义。');
  }
  console.log('');

  server.listen(port, host, () => {
    console.log('='.repeat(64));
    console.log('  境外那台怎么用');
    console.log('='.repeat(64));
    console.log('');
    console.log('  插件会自动探测（直连不通就走这里），不用配。');
    console.log('  想手动指定就在 bot 里发：');
    console.log('');
    console.log('    /胖乖转发 http://152.136.20.68:' + port + '/proxy ' + RELAY_KEY);
    console.log('');
    console.log('  验证：');
    console.log('    /胖乖原始 slot/get slotKey=android_home_newcomer_switch');
    console.log('');
    console.log('  ★ 别忘了在腾讯云控制台【安全组】放行 ' + port + '/tcp');
    console.log('');
    console.log('  本机自测：http://127.0.0.1:' + port + '/health');
    console.log('');
    console.log('  按 Ctrl-C 停止。');
    console.log('='.repeat(64));
    console.log('');
  });

  server.on('error', (e) => {
    if (e.code === 'EADDRINUSE') {
      console.log('');
      console.log('  [X] 端口 ' + port + ' 已被占用。');
      console.log('');
      console.log('  换个端口：node relay.js --port 8901');
      console.log('  然后境外 /胖乖转发 http://152.136.20.68:8901/proxy 密钥');
    } else {
      console.log('  [X] 启动失败：' + e.message);
    }
    process.exit(1);
  });
}

process.on('uncaughtException', (e) => {
  console.log('  [X] 未捕获异常：' + e.message);
  console.log(e.stack);
});

main();
