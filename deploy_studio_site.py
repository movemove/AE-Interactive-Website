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
