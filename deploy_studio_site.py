import os
import base64
import json
import urllib.request

base_dir = os.path.dirname(os.path.abspath(__file__))

# Read all images from public
IMAGES = {}
public_dir = os.path.join(base_dir, "public")
for fname in sorted(os.listdir(public_dir)):
    if fname.endswith(('.png', '.svg', '.jpg', '.jpeg', '.webp')):
        with open(os.path.join(public_dir, fname), "rb") as f:
            IMAGES[fname] = base64.b64encode(f.read()).decode('utf-8')
print("Bundling images:", list(IMAGES.keys()))

# Read all 6 language pages
PAGES = {}
for code in ("en", "zh-Hant", "zh-Hans", "ja", "ko", "es"):
    fname = "index.html" if code == "en" else f"index_{code}.html"
    with open(os.path.join(base_dir, "public", fname), "r", encoding="utf-8") as f:
        PAGES[code] = f.read()

LEGAL_PAGES = {}
for slug in ("privacy", "terms", "delete-account"):
    legal_path = os.path.join(base_dir, "public", f"{slug}.html")
    if os.path.exists(legal_path):
        with open(legal_path, "r", encoding="utf-8") as f:
            LEGAL_PAGES[slug] = f.read()

_LANG_CODES = ("en", "zh-Hant", "zh-Hans", "ja", "ko", "es")
_XHTML_LINKS = "\n".join(
    [f'    <xhtml:link rel="alternate" hreflang="{c}" href="{"https://appengine.fun/" if c == "en" else f"https://appengine.fun/?lang={c}"}"/>' for c in _LANG_CODES]
    + ['    <xhtml:link rel="alternate" hreflang="x-default" href="https://appengine.fun/"/>']
)
_SITEMAP_URLS = "\n".join(
    f"""  <url>
    <loc>{"https://appengine.fun/" if c == "en" else f"https://appengine.fun/?lang={c}"}</loc>
    <lastmod>2026-12-25</lastmod>
{_XHTML_LINKS}
    <changefreq>weekly</changefreq>
    <priority>{"1.0" if c == "en" else "0.9"}</priority>
  </url>"""
    for c in _LANG_CODES
)
sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
{_SITEMAP_URLS}
</urlset>
"""

robots_txt = """User-agent: *
Allow: /
Sitemap: https://appengine.fun/sitemap.xml
"""

# Read crosspromo.json API payload
with open(os.path.join(base_dir, "public", "crosspromo.json"), "r", encoding="utf-8") as f:
    CROSSPROMO_JSON = json.dumps(json.loads(f.read()), ensure_ascii=False)

worker_js = f"""
const IMAGES = {json.dumps(IMAGES)};
const PAGES = {json.dumps(PAGES)};
const LEGAL_PAGES = {json.dumps(LEGAL_PAGES)};
const CROSSPROMO_JSON = {json.dumps(CROSSPROMO_JSON)};
const SUPABASE_URL = "https://nipcashcvwunfqwrjygi.supabase.co";
const SUPABASE_ANON_KEY = "sb_publishable_FrCwrwLfAUFn26KzTofCSA_Voxc7kGS";

function escHtml(s) {{
  return String(s || "").replace(/[&<>"']/g, (ch) => ({{ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }}[ch]));
}}

async function fetchSupabasePreview(rpcName, code) {{
  try {{
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 2200);
    const resp = await fetch(`${{SUPABASE_URL}}/rest/v1/rpc/${{rpcName}}`, {{
      method: "POST",
      headers: {{
        "apikey": SUPABASE_ANON_KEY,
        "authorization": `Bearer ${{SUPABASE_ANON_KEY}}`,
        "content-type": "application/json"
      }},
      body: JSON.stringify({{ p_code: code }}),
      signal: ctrl.signal
    }});
    clearTimeout(timer);
    if (!resp.ok) return null;
    const data = await resp.json();
    return data && typeof data === "object" ? data : null;
  }} catch (_) {{
    return null;
  }}
}}

function renderInvitePage(kind, code, preview, lang) {{
  const isZh = lang === "zh-Hant" || lang === "zh-Hans";
  const isHant = lang === "zh-Hant";
  const safeCode = escHtml(code);
  const deepLink = kind === "play" ? `aedraw://play/${{safeCode}}` : `aedraw://friend/${{safeCode}}`;
  const appStoreUrl = "https://apps.apple.com/app/id6849810540";
  const playStoreUrl = "https://play.google.com/store/apps/details?id=com.chiangkevin.aedraw";

  let title, headline, subtitle, pillText;
  if (kind === "play") {{
    const drawer = escHtml((preview && preview.drawer_name) || (isZh ? "好友" : "A Friend"));
    const strokes = preview && preview.stroke_count ? Number(preview.stroke_count) : 0;
    const locHints = (preview && preview.localized_hints) || {{}};
    const hintText = escHtml(locHints[lang] || locHints["en"] || (preview && preview.masked_hint) || "");
    if (isHant) {{
      title = `${{drawer}} 畫了一題等你猜 — AE Notes`;
      headline = `${{drawer}} 畫了一題等你猜！`;
      subtitle = hintText ? `線索：${{hintText}}` : "打開 AE Notes 重播筆畫、用字磚猜出答案！";
      pillText = strokes > 0 ? `共 ${{strokes}} 筆手繪 · 跨 iPhone & Android` : "跨 iPhone & Android 你畫我猜";
    }} else if (lang === "zh-Hans") {{
      title = `${{drawer}} 画了一题等你猜 — AE Notes`;
      headline = `${{drawer}} 画了一题等你猜！`;
      subtitle = hintText ? `线索：${{hintText}}` : "打开 AE Notes 重播笔画、用字砖猜出答案！";
      pillText = strokes > 0 ? `共 ${{strokes}} 笔手绘 · 跨 iPhone & Android` : "跨 iPhone & Android 你画我猜";
    }} else {{
      title = `${{drawer}} drew a challenge for you — AE Notes`;
      headline = `${{drawer}} drew a challenge for you!`;
      subtitle = hintText ? `Hint: ${{hintText}}` : "Open AE Notes to watch the stroke replay and guess the word.";
      pillText = strokes > 0 ? `${{strokes}} strokes · iPhone, iPad & Android` : "Cross-platform Draw & Guess";
    }}
  }} else {{
    const name = escHtml((preview && preview.display_name) || (isZh ? "你的好友" : "Your Friend"));
    if (isHant) {{
      title = `加 ${{name}} 為 AE Notes 好友`;
      headline = `與 ${{name}} 一起玩你畫我猜`;
      subtitle = "點下方按鈕直接加好友，互畫 2,005 題六語畫猜並累積連勝 🔥";
      pillText = "iPhone · iPad · Android 跨平台連線";
    }} else if (lang === "zh-Hans") {{
      title = `加 ${{name}} 为 AE Notes 好友`;
      headline = `与 ${{name}} 一起玩你画我猜`;
      subtitle = "点下方按钮直接加好友，互画 2,005 题六语画猜并累积连胜 🔥";
      pillText = "iPhone · iPad · Android 跨平台连线";
    }} else {{
      title = `Add ${{name}} on AE Notes`;
      headline = `Draw & Guess with ${{name}}`;
      subtitle = "Tap below to connect across iPhone, iPad & Android and start a drawing streak.";
      pillText = "2,005 6-Language Prompts · Free & No Ads";
    }}
  }}

  const openLabel = isHant ? "在 AE Notes 中開啟" : lang === "zh-Hans" ? "在 AE Notes 中打开" : "Open in AE Notes";
  const copyLabel = isHant ? "複製 6 碼代碼" : lang === "zh-Hans" ? "复制 6 码代码" : "Copy 6-Char Code";
  const copiedLabel = isHant ? "已複製！" : lang === "zh-Hans" ? "已复制！" : "Copied!";
  const downloadHint = isHant ? "還沒安裝 AE Notes？免費下載（零廣告）：" : lang === "zh-Hans" ? "还没安装 AE Notes？免费下载（零广告）：" : "Don't have AE Notes yet? Get it free (no ads):";
  const codeLabel = kind === "play"
    ? (isHant ? "畫作挑戰代碼" : lang === "zh-Hans" ? "画作挑战代码" : "CHALLENGE CODE")
    : (isHant ? "好友專屬代碼" : lang === "zh-Hans" ? "好友专属代码" : "FRIEND CODE");

  return `<!DOCTYPE html>
<html lang="${{escHtml(lang)}}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <title>${{title}}</title>
  <meta name="description" content="${{subtitle}}">
  <meta name="theme-color" content="#0b0f1e">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="AE Notes">
  <meta property="og:title" content="${{title}}">
  <meta property="og:description" content="${{subtitle}}">
  <meta property="og:image" content="https://appengine.fun/images/icon_aenotes.png">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="${{title}}">
  <meta name="twitter:description" content="${{subtitle}}">
  <meta name="twitter:image" content="https://appengine.fun/images/icon_aenotes.png">
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang TC", "PingFang SC", "Helvetica Neue", Arial, sans-serif;
      min-height: 100vh;
      background: radial-gradient(circle at 50% 15%, #2b1d54 0%, #0b0f1e 65%);
      color: #f8faff;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px 16px;
    }}
    .card {{
      width: 100%;
      max-width: 440px;
      background: rgba(18, 22, 36, 0.92);
      border: 1px solid rgba(255, 255, 255, 0.12);
      border-radius: 28px;
      padding: 32px 24px;
      text-align: center;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5);
    }}
    .icon {{ width: 84px; height: 84px; border-radius: 20px; margin-bottom: 18px; box-shadow: 0 12px 30px rgba(102, 78, 224, 0.35); }}
    .pill {{
      display: inline-block;
      font-size: 12px;
      font-weight: 700;
      color: #bae6fd;
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.38);
      padding: 5px 12px;
      border-radius: 999px;
      margin-bottom: 14px;
    }}
    h1 {{ font-size: 26px; font-weight: 800; line-height: 1.25; margin-bottom: 10px; }}
    .sub {{ font-size: 15px; color: #b7c2dc; line-height: 1.55; margin-bottom: 22px; }}
    .code-box {{
      background: rgba(255, 255, 255, 0.05);
      border: 1px dashed rgba(125, 211, 252, 0.45);
      border-radius: 16px;
      padding: 14px 16px;
      margin-bottom: 20px;
    }}
    .code-lbl {{ font-size: 11px; letter-spacing: 1.4px; color: #8da2c8; font-weight: 700; margin-bottom: 4px; }}
    .code-val {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 30px; font-weight: 800; letter-spacing: 6px; color: #7dd3fc; }}
    .btn-primary {{
      display: block;
      width: 100%;
      padding: 15px 18px;
      border-radius: 14px;
      background: linear-gradient(135deg, #38bdf8 0%, #6366f1 100%);
      color: #fff;
      font-size: 16px;
      font-weight: 700;
      text-decoration: none;
      margin-bottom: 10px;
    }}
    .btn-secondary {{
      display: block;
      width: 100%;
      padding: 13px 16px;
      border-radius: 14px;
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.14);
      color: #f1f5f9;
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
      margin-bottom: 22px;
    }}
    .dl-hint {{ font-size: 13px; color: #94a3b8; margin-bottom: 12px; }}
    .stores {{ display: flex; gap: 10px; }}
    .store-btn {{
      flex: 1;
      padding: 12px 10px;
      border-radius: 12px;
      background: rgba(255, 255, 255, 0.06);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: #e2e8f0;
      font-size: 14px;
      font-weight: 700;
      text-decoration: none;
    }}
    .footer {{ margin-top: 20px; font-size: 12px; color: #64748b; }}
    .footer a {{ color: #94a3b8; text-decoration: none; }}
  </style>
</head>
<body>
  <div class="card">
    <img class="icon" src="https://appengine.fun/images/icon_aenotes.png" alt="AE Notes">
    <div><span class="pill">${{pillText}}</span></div>
    <h1>${{headline}}</h1>
    <p class="sub">${{subtitle}}</p>
    <div class="code-box">
      <div class="code-lbl">${{codeLabel}}</div>
      <div class="code-val" id="codeVal">${{safeCode}}</div>
    </div>
    <a class="btn-primary" href="${{deepLink}}">${{openLabel}}</a>
    <button class="btn-secondary" id="copyBtn" type="button">${{copyLabel}}</button>
    <p class="dl-hint">${{downloadHint}}</p>
    <div class="stores">
      <a class="store-btn" href="${{appStoreUrl}}">App Store (iOS)</a>
      <a class="store-btn" href="${{playStoreUrl}}">Google Play</a>
    </div>
    <div class="footer"><a href="/">AE Interactive</a> · <a href="/privacy">Privacy</a></div>
  </div>
  <script>
    const btn = document.getElementById("copyBtn");
    btn.addEventListener("click", async () => {{
      try {{
        await navigator.clipboard.writeText("${{safeCode}}");
        btn.textContent = "${{copiedLabel}}";
        setTimeout(() => btn.textContent = "${{copyLabel}}", 2000);
      }} catch (_) {{}}
    }});
  </script>
</body>
</html>`;
}}

function base64ToUint8Array(base64) {{
  const binaryString = atob(base64);
  const len = binaryString.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) {{
    bytes[i] = binaryString.charCodeAt(i);
  }}
  return bytes;
}}

function resolveLang(request) {{
  const url = new URL(request.url);
  const param = url.searchParams.get("lang");
  if (param && PAGES[param]) return param;
  if (param === "zh" || param === "tw" || param === "hk" || param === "zh-TW") return "zh-Hant";
  if (param === "cn" || param === "zh-CN") return "zh-Hans";
  if (param === "jp" || param === "ja-JP") return "ja";
  if (param === "kr" || param === "ko-KR") return "ko";
  if (param === "es-ES" || param === "es-MX") return "es";

  const accept = (request.headers.get("accept-language") || "").toLowerCase();
  if (accept.includes("zh-tw") || accept.includes("zh-hk") || accept.includes("zh-hant")) return "zh-Hant";
  if (accept.includes("zh")) return "zh-Hans";
  if (accept.includes("ja")) return "ja";
  if (accept.includes("ko")) return "ko";
  if (accept.includes("es")) return "es";
  return "en";
}}

export default {{
  async fetch(request, env, ctx) {{
    const url = new URL(request.url);
    const pathname = url.pathname;

    if (url.hostname === "www.appengine.fun") {{
      url.hostname = "appengine.fun";
      return Response.redirect(url.toString(), 301);
    }}

    if (pathname === "/api/crosspromo.json" || pathname === "/crosspromo.json") {{
      return new Response(CROSSPROMO_JSON, {{
        headers: {{
          "content-type": "application/json;charset=UTF-8",
          "cache-control": "public, max-age=3600, stale-while-revalidate=86400",
          "access-control-allow-origin": "*"
        }}
      }});
    }}

    if (pathname === "/sitemap.xml") {{
      return new Response(`{sitemap_xml}`, {{
        headers: {{ "content-type": "application/xml;charset=UTF-8", "cache-control": "public, max-age=86400" }}
      }});
    }}

    if (pathname === "/robots.txt") {{
      return new Response(`{robots_txt}`, {{
        headers: {{ "content-type": "text/plain;charset=UTF-8", "cache-control": "public, max-age=86400" }}
      }});
    }}

    const legalKey = pathname.replace(/^\\/+|\\/+$/g, "").replace(/\\.html$/, "");
    if (legalKey === "privacy" || legalKey === "privacy-policy") {{
      if (LEGAL_PAGES["privacy"]) {{
        return new Response(LEGAL_PAGES["privacy"], {{
          headers: {{ "content-type": "text/html;charset=UTF-8", "cache-control": "public, max-age=3600" }}
        }});
      }}
    }}
    if (legalKey === "terms" || legalKey === "terms-of-use") {{
      if (LEGAL_PAGES["terms"]) {{
        return new Response(LEGAL_PAGES["terms"], {{
          headers: {{ "content-type": "text/html;charset=UTF-8", "cache-control": "public, max-age=3600" }}
        }});
      }}
    }}
    if (legalKey === "delete-account" || legalKey === "account-deletion") {{
      if (LEGAL_PAGES["delete-account"]) {{
        return new Response(LEGAL_PAGES["delete-account"], {{
          headers: {{ "content-type": "text/html;charset=UTF-8", "cache-control": "public, max-age=3600" }}
        }});
      }}
    }}

    const playMatch = pathname.match(/^\\/(play|friend)\\/([A-Za-z0-9]{{6}})\\/?$/i);
    if (playMatch) {{
      const kind = playMatch[1].toLowerCase();
      const code = playMatch[2].toUpperCase();
      const lang = resolveLang(request);
      const rpc = kind === "play" ? "get_public_draw_preview" : "get_public_friend_preview";
      const preview = await fetchSupabasePreview(rpc, code);
      return new Response(renderInvitePage(kind, code, preview, lang), {{
        headers: {{
          "content-type": "text/html;charset=UTF-8",
          "cache-control": "public, max-age=60",
          "vary": "Accept-Language"
        }}
      }});
    }}

    if (pathname.startsWith("/images/")) {{
      const filename = pathname.replace("/images/", "");
      if (IMAGES[filename]) {{
        const bytes = base64ToUint8Array(IMAGES[filename]);
        const contentType = filename.endsWith(".svg")
          ? "image/svg+xml"
          : filename.endsWith(".webp")
          ? "image/webp"
          : filename.endsWith(".jpg") || filename.endsWith(".jpeg")
          ? "image/jpeg"
          : "image/png";
        return new Response(bytes, {{
          headers: {{
            "content-type": contentType,
            "cache-control": "public, max-age=31536000, immutable"
          }}
        }});
      }}
      return new Response("Image Not Found", {{ status: 404 }});
    }}

    const lang = resolveLang(request);
    const html = PAGES[lang] || PAGES["en"];
    return new Response(html, {{
      headers: {{
        "content-type": "text/html;charset=UTF-8",
        "cache-control": "public, max-age=0, must-revalidate",
        "vary": "Accept-Language"
      }}
    }});
  }}
}};
"""

with open("worker.js", "w", encoding="utf-8") as f:
    f.write(worker_js)

print(f"Built worker.js ({len(worker_js) / 1024:.1f} KB)")

token = os.environ.get("CF_API_TOKEN", "")
if not token and os.path.exists(os.path.expanduser("~/.cf_token")):
    with open(os.path.expanduser("~/.cf_token"), "r") as f:
        token = f.read().strip()
account_id = "9fb3b494e6d4d659f2cf567efb94fc38"
script_name = "aeinteractive-site"
url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/workers/scripts/{script_name}"

boundary = "----WebKitFormBoundary"
body = [
    f"--{boundary}".encode(),
    b'Content-Disposition: form-data; name="metadata"',
    b'Content-Type: application/json',
    b'',
    json.dumps({"main_module": "index.js", "compatibility_date": "2024-03-03"}).encode(),
    f"--{boundary}".encode(),
    b'Content-Disposition: form-data; name="index.js"; filename="index.js"',
    b'Content-Type: application/javascript+module',
    b'',
    worker_js.encode(),
    f"--{boundary}--".encode(),
    b'',
]
payload = b"\r\n".join(body)

req = urllib.request.Request(url, data=payload, method="PUT", headers={
    "Authorization": f"Bearer {token}",
    "Content-Type": f"multipart/form-data; boundary={boundary}"
})

with urllib.request.urlopen(req, timeout=45) as resp:
    res = json.loads(resp.read().decode())
    assert res.get("success"), f"Deploy failed: {res}"
    print("WORKER_UPLOADED:", script_name)
