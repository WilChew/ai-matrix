#!/usr/bin/env python3
"""
scripts/auto_sync.py
Automated Frontier AI Models & Agents Sync Script for GitHub Actions.
Tracks global top AI models and autonomous agent releases, detects diffs,
and updates index.html, version.json, and CHANGELOG.md automatically.
Author: Wil Chew@2026
"""

import os
import sys
import json
import re
import html as html_lib
import datetime
import urllib.request
import urllib.error
import urllib.parse

_ZH_CACHE = {}

def translate_to_zh(text):
    """Lightweight English->Chinese translation via Google Translate GTX with safe fallback."""
    if not text or not isinstance(text, str):
        return text
    if text in _ZH_CACHE:
        return _ZH_CACHE[text]
    # Skip if already contains CJK characters
    if re.search(r'[\u4e00-\u9fff]', text):
        return text
    try:
        q = urllib.parse.quote(text[:450])
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q={q}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                arr = json.loads(resp.read().decode("utf-8"))
                translated = "".join(seg[0] for seg in arr[0] if seg and seg[0]).strip()
                if translated:
                    _ZH_CACHE[text] = translated
                    return translated
    except Exception:
        pass
    return text

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
INDEX_HTML = os.path.join(PROJECT_ROOT, "index.html")
VERSION_JSON = os.path.join(PROJECT_ROOT, "version.json")
CHANGELOG_MD = os.path.join(PROJECT_ROOT, "CHANGELOG.md")
RELEASE_NOTES_MD = os.path.join(PROJECT_ROOT, "release_notes.md")
FEED_XML = os.path.join(PROJECT_ROOT, "feed.xml")
SITEMAP_XML = os.path.join(PROJECT_ROOT, "sitemap.xml")
README_MD = os.path.join(PROJECT_ROOT, "README.md")
LLMS_TXT = os.path.join(PROJECT_ROOT, "llms.txt")
LATEST_JSON = os.path.join(PROJECT_ROOT, "latest.json")

AGENT_REPOS = [
    {
        "brand_key": "claudecode",
        "name": "Claude Code",
        "repo": "anthropics/claude-code",
        "url_prefix": "https://github.com/anthropics/claude-code/releases/tag/"
    },
    {
        "brand_key": "codex",
        "name": "OpenAI Codex CLI",
        "repo": "openai/codex",
        "url_prefix": "https://github.com/openai/codex/releases/tag/"
    },
    {
        "brand_key": "deepseek",
        "name": "DeepSeek Harness",
        "repo": "deepseek-ai/deepseek-harness",
        "url_prefix": "https://github.com/deepseek-ai/deepseek-harness/releases/tag/"
    }
]

MONTH_MAP = {
    "january": "01", "jan": "01",
    "february": "02", "feb": "02",
    "march": "03", "mar": "03",
    "april": "04", "apr": "04",
    "may": "05",
    "june": "06", "jun": "06",
    "july": "07", "jul": "07",
    "august": "08", "aug": "08",
    "september": "09", "sep": "09", "sept": "09",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
}

def parse_english_date(date_str):
    """Convert 'November 30, 2026' or 'Nov 2, 2026' to '2026.11.30'."""
    m = re.match(r'([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})', date_str.strip())
    if not m:
        return datetime.datetime.now(datetime.timezone.utc).strftime("%Y.%m.%d")
    mon, day, year = m.groups()
    mm = MONTH_MAP.get(mon.lower(), "01")
    return f"{year}.{mm}.{int(day):02d}"

def fetch_text(url, timeout=15):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return resp.read().decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"[Warning] Failed to fetch {url}: {e}")
    return None

def make_request(url, timeout=10):
    headers = {
        "User-Agent": "Antigravity-AutoSync/2.0 (Wil Chew@2026)",
        "Accept": "application/vnd.github+json"
    }
    github_token = os.environ.get("GITHUB_TOKEN")
    if github_token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {github_token}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[Warning] Failed to fetch {url}: {e}")
    return None

def fetch_antigravity_latest():
    """Fetch latest Google Antigravity release from official changelog with summary & counts."""
    url = "https://antigravity.google/docs/changelog"
    raw = fetch_text(url)
    if not raw:
        return None
    m = re.search(r'id="rel-hub-(\d+\.\d+\.\d+)"', raw)
    if not m:
        return None
    ver = m.group(1)
    tag = f"v{ver}"
    next_rel = re.search(r'id="rel-hub-\d+\.\d+\.\d+"', raw[m.end():])
    end_idx = m.end() + next_rel.start() if next_rel else m.start() + 5000
    section = raw[m.start():end_idx]
    text = re.sub(r'<[^>]+>', '\n', section)
    lines = [html_lib.unescape(l.strip()) for l in text.splitlines() if l.strip()]
    date_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y.%m.%d")
    headline = f"Google Antigravity {tag} release"
    bullets = []
    for i, line in enumerate(lines):
        if re.match(r'^[A-Za-z]+\s+\d{1,2},\s+\d{4}$', line):
            date_str = parse_english_date(line)
            if i + 1 < len(lines):
                headline = lines[i + 1]
            if i + 2 < len(lines) and lines[i + 2] not in ("Improvements", "Fixes"):
                bullets.append(lines[i + 2])
            break
    imp_m = re.search(r'Improvements\s*\((\d+)\)', text)
    fix_m = re.search(r'Fixes\s*\((\d+)\)', text)
    if imp_m or fix_m:
        imp_n = imp_m.group(1) if imp_m else "0"
        fix_n = fix_m.group(1) if fix_m else "0"
        bullets.append(f"Official changelog breakdown: {imp_n} improvements and {fix_n} fixes.")
    if not bullets:
        bullets = [headline]
    print(f"✓ Found Google Antigravity latest release: {tag} ({date_str})")
    return {
        "brand_key": "antigravity",
        "tag": tag,
        "date": date_str,
        "headline": headline[:120],
        "bullets_en": bullets[:4],
        "url": f"{url}#rel-hub-{ver}",
        "source": "Antigravity Desktop"
    }

def fetch_grok_latest():
    """Fetch latest xAI / Grok release notes update."""
    url = "https://docs.grok.com/developers/release-notes"
    raw = fetch_text(url)
    if not raw:
        return None
    clean = re.sub(r'<script[\s\S]*?</script>', ' ', raw)
    clean = re.sub(r'<style[\s\S]*?</style>', ' ', clean)
    clean = re.sub(r'<[^>]+>', '\n', clean)
    lines = [html_lib.unescape(l.strip()) for l in clean.splitlines() if l.strip()]
    last_updated = None
    for i, line in enumerate(lines):
        m_lu = re.match(r'^Last updated:?\s*(.*)$', line, re.IGNORECASE)
        if m_lu:
            candidate = m_lu.group(1).strip()
            if not candidate and i + 1 < len(lines):
                candidate = lines[i + 1]
            if re.match(r'^[A-Za-z]+\s+\d{1,2},?\s+\d{4}$', candidate):
                last_updated = parse_english_date(candidate)
                break
    if not last_updated:
        return None
    tag = f"v{last_updated}"
    headline = "xAI Grok Platform & Agent Release Notes Update"
    print(f"✓ Found Grok / xAI latest release notes: {tag} ({last_updated})")
    return {
        "brand_key": "grok",
        "tag": tag,
        "date": last_updated,
        "headline": headline,
        "url": "https://docs.grok.com/developers/release-notes",
        "source": "Grok Bot (xAI Cloud Teammate)"
    }

def _extract_github_bullets(repo, body):
    """Extract clean release bullets from GitHub release body, falling back to Compare API."""
    bullets = []
    for raw_line in (body or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if re.match(r'^(\*\*)?Full Changelog:?\*?\*?\s*https?://', line, re.IGNORECASE):
            continue
        line = re.sub(r'^[-*•]\s+', '', line)
        line = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', line)
        if len(line) >= 6:
            bullets.append(line[:180])
        if len(bullets) >= 4:
            break
    if not bullets and body:
        cmp_m = re.search(rf'github\.com/{re.escape(repo)}/compare/([^\s)]+)', body, re.IGNORECASE)
        if cmp_m:
            comp = make_request(f"https://api.github.com/repos/{repo}/compare/{cmp_m.group(1)}")
            if comp and isinstance(comp.get("commits"), list):
                for c in comp["commits"]:
                    msg = (c.get("commit", {}).get("message") or "").splitlines()[0].strip()
                    if msg:
                        bullets.append(msg[:180])
                    if len(bullets) >= 4:
                        break
    return bullets

def fetch_agent_releases():
    """Fetch latest releases for all 5 tracked agent ecosystems."""
    results = {}
    for agent in AGENT_REPOS:
        repo = agent["repo"]
        url = f"https://api.github.com/repos/{repo}/releases?per_page=5"
        data = make_request(url)
        if data and isinstance(data, list) and len(data) > 0:
            latest = data[0]
            tag = latest.get("tag_name", "").strip()
            published_at = latest.get("published_at", "")[:10].replace("-", ".")
            body = latest.get("body") or ""
            bullets = _extract_github_bullets(repo, body)
            headline = (latest.get("name") or tag).replace(tag, "").strip(" -:")
            if not headline or re.match(r'^\d+\.\d+\.\d+', headline):
                headline = bullets[0] if bullets else "Autonomous agent capability enhancements"
            results[agent["brand_key"]] = {
                "brand_key": agent["brand_key"],
                "tag": tag,
                "date": published_at,
                "headline": headline[:120],
                "bullets_en": bullets if bullets else [headline[:120]],
                "url": latest.get("html_url", f"{agent['url_prefix']}{tag}"),
                "source": agent["name"]
            }
            print(f"✓ Found {agent['name']} latest release: {tag} ({published_at})")

    for fetcher in (fetch_antigravity_latest, fetch_grok_latest):
        rel = fetcher()
        if rel:
            results[rel["brand_key"]] = rel

    return results

def fetch_openrouter_frontier_models():
    """Fetch top models catalog from OpenRouter with full metadata."""
    url = "https://openrouter.ai/api/v1/models"
    data = make_request(url, timeout=15)
    if not data or "data" not in data:
        return []

    models = data["data"]
    frontier_prefixes = (
        "google/", "openai/", "anthropic/", "microsoft/", "x-ai/", "deepseek/", "bytedance/"
    )
    frontier_models = []
    for m in models:
        mid = m.get("id", "")
        if (
            mid.startswith(frontier_prefixes)
            and not mid.startswith("~")
            and ":batch" not in mid
            and ":tee" not in mid
        ):
            frontier_models.append(m)
    frontier_models.sort(key=lambda x: x.get("created", 0), reverse=True)
    return frontier_models

BRAND_PREFIX_MAP = {
    "gemini": "google/",
    "chatgpt": "openai/",
    "claude": "anthropic/",
    "copilot": "microsoft/",
    "grok": "x-ai/",
    "deepseek": "deepseek/",
    "bytedance": "bytedance/",
}

def _build_model_entry(brand, m):
    mid = m.get("id", "")
    raw_name = m.get("name", mid)
    clean_name = re.sub(r'^(Google|OpenAI|Anthropic|Microsoft|xAI|DeepSeek|ByteDance):\s*', '', raw_name, flags=re.IGNORECASE).strip()
    ctx = m.get("context_length") or 0
    if ctx and ctx < 1000000:
        ctx_str = f"{round(ctx / 1000)}K"
        ctx_zh = f"{ctx_str} Token"
        ctx_en = f"{ctx_str} Tokens"
    elif ctx:
        ctx_m = round(ctx / 1000000, 1)
        ctx_str = f"{ctx_m}M"
        ctx_zh = f"{round(ctx / 1000000 * 100)}万 Token"
        ctx_en = f"{ctx_str} Tokens"
    else:
        ctx_str = "N/A"
        ctx_zh = "N/A"
        ctx_en = "N/A"

    modality = (m.get("architecture") or {}).get("modality") or "text+image->text"
    if "video" in modality or "audio" in modality:
        mod_zh, mod_en = "全模态 (Omni)", "Omni (Audio/Video/Text)"
    elif "image" in modality:
        mod_zh, mod_en = "多模态 (图文)", "Text & Vision"
    else:
        mod_zh, mod_en = "纯文本与推演", "Text & Reasoning"

    desc = (m.get("description") or f"{clean_name} frontier model via OpenRouter.").strip()[:320]
    desc_zh = translate_to_zh(desc)
    created_ts = int(m.get("created") or 0)
    date_str = datetime.datetime.fromtimestamp(created_ts, tz=datetime.timezone.utc).strftime("%Y.%m.%d") if created_ts else datetime.datetime.now(datetime.timezone.utc).strftime("%Y.%m.%d")

    is_ultra = any(k in mid.lower() for k in ("pro", "ultra", "opus", "astra", "fable", "neon"))
    tier_code = "ultra" if is_ultra else "pro"
    sub_tier = "Pro / Ultra" if is_ultra else "Plus / Pro"

    return {
        "brand": brand,
        "date": date_str,
        "entry": {
            "id": mid,
            "name": clean_name,
            "created": created_ts,
            "context": ctx_str,
            "context_raw": ctx,
            "modality": modality,
            "description": desc,
            "description_en": desc,
            "description_zh": desc_zh,
            "modality_zh": mod_zh,
            "modality_en": mod_en,
            "context_zh": ctx_zh,
            "context_en": ctx_en,
            "status": "active",
            "tier_code": tier_code,
            "sub_tier_zh": sub_tier,
            "sub_tier_en": sub_tier,
            "sub_tier_desc_zh": "前沿旗舰推理与多模态能力",
            "sub_tier_desc_en": "Frontier flagship reasoning & multimodal access"
        }
    }

def detect_and_inject_new_models(html, openrouter_models, apply_changes=True):
    """Detect newer frontier models from OpenRouter and inject into DEFAULT_LIVE_MODELS."""
    m = re.search(r'(const DEFAULT_LIVE_MODELS\s*=\s*)(\{.*?\});', html)
    if not m:
        return html, []

    local_data = json.loads(m.group(2))
    new_models = []

    for brand, prefix in BRAND_PREFIX_MAP.items():
        loc_list = local_data.get(brand, [])
        loc_ids = {x.get("id") for x in loc_list}
        max_created = max((x.get("created", 0) for x in loc_list), default=0)

        candidates = [
            x for x in openrouter_models
            if x.get("id", "").startswith(prefix)
            and x.get("created", 0) > max_created
            and x.get("id") not in loc_ids
        ]
        if not candidates:
            continue

        candidates.sort(key=lambda x: x.get("created", 0), reverse=True)
        built_entries = []
        for cand in candidates:
            built = _build_model_entry(brand, cand)
            built_entries.append(built["entry"])
            new_models.append({
                "brand": brand,
                "id": cand["id"],
                "name": built["entry"]["name"],
                "date": built["date"]
            })
            print(f"🔥 NEW MODEL DETECTED [{brand}]: {built['entry']['name']} ({cand['id']}, {built['date']})!")

        if apply_changes:
            merged = built_entries + loc_list
            merged.sort(key=lambda x: x.get("created", 0), reverse=True)
            local_data[brand] = merged[:16]

    if apply_changes and new_models:
        new_json = json.dumps(local_data, ensure_ascii=False)
        html = html[:m.start(2)] + new_json + html[m.end(2):]
        print(f"✓ Injected {len(new_models)} new model(s) into DEFAULT_LIVE_MODELS.")

    return html, new_models

def get_current_tracked_releases(html_content):
    """Extract known agent tags from DEFAULT_AGENT_RELEASES in index.html."""
    pattern = r'["\']?tag["\']?\s*:\s*["\']([^"\']+)["\']'
    known_tags = set(re.findall(pattern, html_content))
    return known_tags

def bump_patch_version(current_ver):
    """Bumps version from v2.2.0 -> v2.2.1."""
    match = re.match(r'^v?(\d+)\.(\d+)\.(\d+)$', current_ver.strip())
    if match:
        major, minor, patch = match.groups()
        return f"v{major}.{minor}.{int(patch) + 1}"
    return f"{current_ver}-sync"

def inject_agent_release_into_html(html, update):
    brand = update["brand_key"]
    tag = update["tag"]
    date_str = update["date"]
    source = update["source"]
    url = update["url"]
    headline = update["headline"].replace('"', '\\"')
    headline_zh = translate_to_zh(update["headline"]).replace('"', '\\"')
    bullets_en = update.get("bullets_en") or [
        "Official agent release detected via automated GitHub Actions cloud sync.",
        "Enhanced autonomous tool usage, execution workflows, and deep IDE synergy."
    ]
    bullets_zh = [translate_to_zh(b) for b in bullets_en]
    bullets_en_json = ",\n".join(f'            "{b.replace(chr(34), chr(92)+chr(34))}"' for b in bullets_en)
    bullets_zh_json = ",\n".join(f'            "{b.replace(chr(34), chr(92)+chr(34))}"' for b in bullets_zh)

    snippet = f'''        {{
          id: "{brand}-{tag}",
          tag: "{tag}",
          date: "{date_str}",
          source: "{source}",
          url: "{url}",
          headline_zh: "{headline_zh}",
          headline_en: "{headline}",
          bullets_zh: [
{bullets_zh_json}
          ],
          bullets_en: [
{bullets_en_json}
          ]
        }},
'''
    pattern = rf'({brand}:\s*\[\s*\n)'
    if re.search(pattern, html):
        html = re.sub(pattern, rf'\1{snippet}', html, count=1)
        print(f"✓ Injected release {tag} into DEFAULT_AGENT_RELEASES.{brand}")
    return html

def bump_html_cache_keys(html):
    def repl_models(m):
        prefix = m.group(1)
        num = int(m.group(2)) + 1
        return f"{prefix}{num}"
    def repl_agents(m):
        prefix = m.group(1)
        num = int(m.group(2)) + 1
        return f"{prefix}{num}"
    html = re.sub(r'(DASHBOARD_LIVE_MODELS_V)(\d+)', repl_models, html)
    html = re.sub(r'(DASHBOARD_AGENT_RELEASES_V)(\d+)', repl_agents, html)
    return html

def generate_rss_feed(live_agents, new_ver, today_str):
    """Generate RSS 2.0 feed.xml for search engines and RSS readers."""
    items = []
    sorted_agents = sorted(live_agents.values(), key=lambda x: x.get("date", ""), reverse=True)
    now_rfc = datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    for rel in sorted_agents:
        title = html_lib.escape(f"{rel['source']} {rel['tag']} ({rel['date']})")
        link = html_lib.escape(rel.get("url", "https://wilchew.github.io/ai-matrix/"))
        desc = html_lib.escape(rel.get("headline", "Official release update"))
        guid = html_lib.escape(f"{rel['brand_key']}-{rel['tag']}")
        items.append(
            f"    <item>\n"
            f"      <title>{title}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid isPermaLink=\"false\">{guid}</guid>\n"
            f"      <description>{desc}</description>\n"
            f"      <pubDate>{now_rfc}</pubDate>\n"
            f"    </item>"
        )
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        '  <channel>\n'
        '    <title>AI Frontier Matrix · Releases &amp; Models Feed</title>\n'
        '    <link>https://wilchew.github.io/ai-matrix/</link>\n'
        '    <atom:link href="https://wilchew.github.io/ai-matrix/feed.xml" rel="self" type="application/rss+xml"/>\n'
        '    <description>24/7 automated tracking of Google Antigravity, OpenAI Codex, Claude Code, Grok Bot &amp; DeepSeek Harness.</description>\n'
        f'    <lastBuildDate>{now_rfc}</lastBuildDate>\n'
        + "\n".join(items) + "\n"
        '  </channel>\n'
        '</rss>\n'
    )
    with open(FEED_XML, "w", encoding="utf-8") as f:
        f.write(rss)
    print(f"✓ Generated {FEED_XML} ({new_ver} / {today_str})")

def update_sitemap(today_str):
    if os.path.exists(SITEMAP_XML):
        with open(SITEMAP_XML, "r", encoding="utf-8") as f:
            sm = f.read()
        sm = re.sub(r'<lastmod>[^<]+</lastmod>', f'<lastmod>{today_str}</lastmod>', sm)
        with open(SITEMAP_XML, "w", encoding="utf-8") as f:
            f.write(sm)
        print(f"✓ Updated {SITEMAP_XML} -> {today_str}")

def update_readme_table(live_agents, today_str):
    if not os.path.exists(README_MD):
        return
    with open(README_MD, "r", encoding="utf-8") as f:
        readme = f.read()
    start_marker = "<!-- AUTO-SYNC-TABLE-START -->"
    end_marker = "<!-- AUTO-SYNC-TABLE-END -->"
    if start_marker not in readme or end_marker not in readme:
        return
    order = ["antigravity", "codex", "claudecode", "grok", "deepseek"]
    rows = [
        "| Ecosystem / Agent | Latest Version | Release Date | Official Source |",
        "| :--- | :--- | :--- | :--- |"
    ]
    for key in order:
        rel = live_agents.get(key)
        if rel:
            rows.append(f"| **{rel['source']}** | `{rel['tag']}` | {rel['date']} | [Changelog]({rel['url']}) |")
    rows.append("")
    rows.append(f"_Last auto-synced: `{today_str}` via GitHub Actions_")
    block = f"{start_marker}\n" + "\n".join(rows) + f"\n{end_marker}"
    readme = re.sub(
        rf"{re.escape(start_marker)}[\s\S]*?{re.escape(end_marker)}",
        block,
        readme,
        count=1
    )
    with open(README_MD, "w", encoding="utf-8") as f:
        f.write(readme)
    print(f"✓ Updated live version table in {README_MD}")

def notify_indexnow():
    """Automatically ping IndexNow (Bing, Yandex, etc.) after updates."""
    key = "4f8e2c9a1b7d4e6f8a3c5d7e9b1a2c3d"
    payload = json.dumps({
        "host": "wilchew.github.io",
        "key": key,
        "keyLocation": f"https://wilchew.github.io/ai-matrix/{key}.txt",
        "urlList": [
            "https://wilchew.github.io/ai-matrix/",
            "https://wilchew.github.io/ai-matrix/feed.xml"
        ]
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            print(f"✓ IndexNow pinged successfully (HTTP {resp.status})")
    except Exception as e:
        print(f"[Warning] IndexNow ping skipped/failed: {e}")

def generate_llms_txt(live_agents, today_str):
    """Generate llms.txt for AI search engines (ChatGPT, Claude, Perplexity)."""
    order = ["antigravity", "codex", "claudecode", "grok", "deepseek"]
    lines = [
        "# AI Frontier Matrix",
        "",
        "> 24/7 automated intelligence dashboard tracking frontier AI models and autonomous AI agents.",
        "",
        f"Last Updated: {today_str}",
        "Live Dashboard: https://wilchew.github.io/ai-matrix/",
        "RSS Feed: https://wilchew.github.io/ai-matrix/feed.xml",
        "JSON API: https://wilchew.github.io/ai-matrix/latest.json",
        "GitHub Repository: https://github.com/WilChew/ai-matrix",
        "",
        "## Latest Tracked AI Agent Releases",
        ""
    ]
    for key in order:
        rel = live_agents.get(key)
        if rel:
            lines.append(f"- **{rel['source']}**: `{rel['tag']}` ({rel['date']}) — {rel['headline']} ([Source]({rel['url']}))")
    lines.extend([
        "",
        "## Tracked Frontier Model Families",
        "",
        "- Google Gemini (Gemini 4 Neon / Argon / Carbon)",
        "- OpenAI ChatGPT (GPT-6.3 Astra / Sol / Terra)",
        "- Anthropic Claude (Claude 5.5 / 5.2 Fable / Opus / Sonnet)",
        "- Microsoft Copilot (Copilot Workspace & Phi-4)",
        "- xAI Grok (Grok 4.7 / Grok 4)",
        "- DeepSeek (DeepSeek-V4.1 / V4-Pro & R1)",
        "- ByteDance Doubao (Doubao 2.1 Pro / Turbo & 2.0 Code)",
        ""
    ])
    with open(LLMS_TXT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"✓ Generated {LLMS_TXT}")

def fetch_gemini_app_release():
    """Fetch latest Gemini App release note from gemini.google/release-notes/."""
    url = "https://gemini.google/release-notes/"
    raw = fetch_text(url)
    if not raw:
        return None
    clean = re.sub(r'<script[\s\S]*?</script>', ' ', raw)
    clean = re.sub(r'<style[\s\S]*?</style>', ' ', clean)
    clean = re.sub(r'<[^>]+>', '\n', clean)
    lines = [html_lib.unescape(l.strip()) for l in clean.splitlines() if l.strip()]
    for i, line in enumerate(lines):
        if re.match(r'^202\d\.\d{2}\.\d{2}$', line):
            date_str = line
            title = lines[i + 1] if i + 1 < len(lines) else "Gemini App Update"
            summary = ""
            for j in range(i + 2, min(i + 8, len(lines))):
                if lines[j] not in ("What:", "Why:") and len(lines[j]) > 30:
                    summary = lines[j][:220]
                    break
            print(f"✓ Found Gemini App latest release note: {date_str}")
            return {"date": date_str, "title": title[:100], "summary": summary or title}
    return None

def sync_new_releases_tools(html, apply_changes=True):
    """Sync Gemini App release note into NEW_RELEASES_TOOLS if newer."""
    gem_rel = fetch_gemini_app_release()
    if not gem_rel:
        return html, []
    m = re.search(r'(id:\s*"gemini-cloud-updates"[\s\S]*?date:\s*")(\d{4}\.\d{2}\.\d{2})(")', html)
    if not m:
        return html, []
    current_date = m.group(2)
    if gem_rel["date"] <= current_date:
        return html, []
    print(f"🔥 NEW RELEASE NOTE DETECTED [Gemini App]: {gem_rel['date']} -> {gem_rel['title']}")
    if apply_changes:
        title_en = f"Gemini App · {gem_rel['title']}"[:90].replace('"', '\\"')
        title_zh = translate_to_zh(title_en).replace('"', '\\"')
        tag_en = gem_rel["summary"].replace('"', '\\"')
        tag_zh = translate_to_zh(gem_rel["summary"]).replace('"', '\\"')
        html = html[:m.start(2)] + gem_rel["date"] + html[m.end(2):]
        html = re.sub(
            r'(id:\s*"gemini-cloud-updates"[\s\S]*?title_en:\s*")[^"]*(")',
            rf'\g<1>{title_en}\g<2>',
            html,
            count=1
        )
        html = re.sub(
            r'(id:\s*"gemini-cloud-updates"[\s\S]*?title_zh:\s*")[^"]*(")',
            rf'\g<1>{title_zh}\g<2>',
            html,
            count=1
        )
        html = re.sub(
            r'(id:\s*"gemini-cloud-updates"[\s\S]*?tagline_en:\s*")[^"]*(")',
            rf'\g<1>{tag_en}\g<2>',
            html,
            count=1
        )
        html = re.sub(
            r'(id:\s*"gemini-cloud-updates"[\s\S]*?tagline_zh:\s*")[^"]*(")',
            rf'\g<1>{tag_zh}\g<2>',
            html,
            count=1
        )
    return html, [{"name": f"Gemini App ({gem_rel['date']})", "title": gem_rel["title"]}]

def generate_latest_json(live_agents, html_content, new_ver, today_str):
    """Generate public zero-auth latest.json API endpoint on GitHub Pages."""
    latest_models = {}
    m = re.search(r'const DEFAULT_LIVE_MODELS\s*=\s*(\{.*?\});', html_content)
    if m:
        try:
            m_data = json.loads(m.group(1))
            for brand, lst in m_data.items():
                if isinstance(lst, list) and lst:
                    top = lst[0]
                    ts = int(top.get("created") or 0)
                    d_str = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%Y.%m.%d") if ts else ""
                    latest_models[brand] = {
                        "id": top.get("id"),
                        "name": top.get("name"),
                        "date": d_str,
                        "context": top.get("context")
                    }
        except Exception:
            pass
    payload = {
        "dashboard_version": new_ver,
        "updated_at": today_str,
        "live_url": "https://wilchew.github.io/ai-matrix/",
        "rss_url": "https://wilchew.github.io/ai-matrix/feed.xml",
        "agents": live_agents,
        "models": latest_models
    }
    with open(LATEST_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"✓ Generated {LATEST_JSON}")

def main():
    if "--ping-indexnow" in sys.argv:
        notify_indexnow()
        return
    if "--refresh-feeds" in sys.argv:
        live_agents = fetch_agent_releases()
        today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        cur_ver = "v2.3.18"
        if os.path.exists(VERSION_JSON):
            with open(VERSION_JSON, "r", encoding="utf-8") as f:
                cur_ver = json.load(f).get("version", cur_ver)
        html_raw = ""
        if os.path.exists(INDEX_HTML):
            with open(INDEX_HTML, "r", encoding="utf-8") as f:
                html_raw = f.read()
        generate_rss_feed(live_agents, cur_ver, today_str)
        generate_llms_txt(live_agents, today_str)
        generate_latest_json(live_agents, html_raw, cur_ver, today_str)
        update_sitemap(today_str)
        update_readme_table(live_agents, today_str)
        return
    dry_run = "--dry-run" in sys.argv
    force_sync = "--force" in sys.argv
    print(f"=== Starting Frontier AI & Agent Auto-Sync (Dry-run: {dry_run}, Force: {force_sync}) ===")

    if not os.path.exists(INDEX_HTML):
        print(f"Error: {INDEX_HTML} not found.")
        sys.exit(1)

    with open(INDEX_HTML, "r", encoding="utf-8") as f:
        html = f.read()

    known_tags = get_current_tracked_releases(html)
    print(f"Tracked agent releases currently in index.html: {len(known_tags)} tags found.")

    # 1. Fetch live releases
    live_agents = fetch_agent_releases()
    new_agent_updates = []

    for brand, rel in live_agents.items():
        tag = rel["tag"]
        if tag and tag not in known_tags:
            print(f"🔥 NEW RELEASE DETECTED: {rel['source']} {tag}!")
            new_agent_updates.append(rel)

    # 2. Fetch live OpenRouter catalog & detect new frontier models
    frontier_models = fetch_openrouter_frontier_models()
    print(f"Fetched {len(frontier_models)} frontier models from OpenRouter catalog.")
    updated_html_models, new_model_updates = detect_and_inject_new_models(html, frontier_models, apply_changes=not dry_run)

    # 3. Check Gemini App release notes for New Release tab
    updated_html_all, new_release_updates = sync_new_releases_tools(updated_html_models, apply_changes=not dry_run)

    has_updates = len(new_agent_updates) > 0 or len(new_model_updates) > 0 or len(new_release_updates) > 0 or force_sync

    if not has_updates:
        print("\n✨ All tracked models, agents, and tools are already at their latest releases. No changes needed.")
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write("has_updates=false\n")
        return

    print(f"\n🚀 Proceeding with update: {len(new_agent_updates)} new agent releases, {len(new_model_updates)} new models, {len(new_release_updates)} new tool updates found.")

    # Load current version
    current_ver = "v2.2.0"
    if os.path.exists(VERSION_JSON):
        with open(VERSION_JSON, "r", encoding="utf-8") as f:
            v_data = json.load(f)
            current_ver = v_data.get("version", current_ver)

    new_ver = bump_patch_version(current_ver)
    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    summary_parts = [u['source'] for u in new_agent_updates] + [m['name'] for m in new_model_updates] + [r['name'] for r in new_release_updates]
    release_title = f"{new_ver} - Automated Frontier Sync: {', '.join(summary_parts[:4]) or 'Daily Pulse'}"

    # Generate release notes
    notes_lines = [
        f"### 🤖 Automated Frontier Intelligence & Agent Sync ({today_str})",
        "",
        "This update was automatically discovered, verified, and released via GitHub Actions:",
        ""
    ]
    for u in new_agent_updates:
        notes_lines.append(f"- **{u['source']} `{u['tag']}`** ({u['date']}): {u['headline']}")
    for m_upd in new_model_updates:
        notes_lines.append(f"- **Model `{m_upd['name']}`** (`{m_upd['id']}`, {m_upd['date']}): Auto-synced from OpenRouter catalog")
    for r_upd in new_release_updates:
        notes_lines.append(f"- **{r_upd['name']}**: {r_upd['title']}")
    if not new_agent_updates and not new_model_updates and not new_release_updates:
        notes_lines.append("- Routine daily frontier catalog synchronization and cache refresh.")
    notes_lines.append("")
    notes_lines.append("- **Author**: `Wil Chew@2026`")

    release_notes_text = "\n".join(notes_lines)

    if dry_run:
        print(f"\n[DRY RUN] Would bump version to: {new_ver}")
        print(f"[DRY RUN] Release Title: {release_title}")
        print(f"[DRY RUN] Release Notes:\n{release_notes_text}")
        return

    # Update index.html
    updated_html = updated_html_all
    for update in new_agent_updates:
        updated_html = inject_agent_release_into_html(updated_html, update)
    updated_html = bump_html_cache_keys(updated_html)
    with open(INDEX_HTML, "w", encoding="utf-8") as f:
        f.write(updated_html)
    print("✓ Updated index.html with new releases and bumped cache keys.")

    # Update version.json
    new_v_data = {
        "version": new_ver,
        "title": release_title,
        "release_notes": release_notes_text
    }
    with open(VERSION_JSON, "w", encoding="utf-8") as f:
        json.dump(new_v_data, f, indent=2, ensure_ascii=False)
    print(f"✓ Updated version.json -> {new_ver}")

    # Update CHANGELOG.md
    if os.path.exists(CHANGELOG_MD):
        with open(CHANGELOG_MD, "r", encoding="utf-8") as f:
            old_changelog = f.read()
        changelog_entry = f"## [{new_ver}] - {today_str}\n\n{release_notes_text}\n\n---\n\n"
        if "---" in old_changelog:
            header, rest = old_changelog.split("---", 1)
            updated_changelog = header + "---\n\n" + changelog_entry + rest.lstrip("\n")
        else:
            updated_changelog = changelog_entry + old_changelog
        with open(CHANGELOG_MD, "w", encoding="utf-8") as f:
            f.write(updated_changelog)
        print(f"✓ Updated CHANGELOG.md with entry for {new_ver}")

    # Write release_notes.md for gh release create
    with open(RELEASE_NOTES_MD, "w", encoding="utf-8") as f:
        f.write(release_notes_text)
    print(f"✓ Written {RELEASE_NOTES_MD}")

    # Update RSS feed, llms.txt, latest.json, sitemap, and README snapshot table
    generate_rss_feed(live_agents, new_ver, today_str)
    generate_llms_txt(live_agents, today_str)
    generate_latest_json(live_agents, updated_html, new_ver, today_str)
    update_sitemap(today_str)
    update_readme_table(live_agents, today_str)

    # Set GITHUB_OUTPUT
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("has_updates=true\n")
            f.write(f"new_version={new_ver}\n")
            f.write(f"release_title={release_title}\n")

    print(f"\n🎉 Auto-sync completed successfully! Ready for commit & release {new_ver}.")

if __name__ == "__main__":
    main()
