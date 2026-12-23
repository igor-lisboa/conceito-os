"""Responsive and usability audit in real browsers, per role and device (Playwright, Chromium).

It finds what the layout code cannot show: sideways scrolling, controls smaller than 44 px, very small text,
navigation in the wrong place, missing headings, and console or server errors. It also saves a full-page
screenshot of every page each role sees, including the refusal pages, for the UX reviewer agents.

Usage, from the project root:
    python scripts/audit/ux_audit.py                         # all devices and roles, starts its own server
    python scripts/audit/ux_audit.py --devices iphone-se,tablet-portrait --roles owner,client
    python scripts/audit/ux_audit.py --base-url http://127.0.0.1:8000   # a server you already run (demo data)

Its own server uses config.settings.ux and a throwaway SQLite file (UX_DB_PATH, under the output folder),
seeded with the demo accounts. It never touches the development or production database.

Output (default .ux-audit/, ignored by git):
    report.json                      every page, device and role, with its checks
    summary.md                       one table per device for the reviewers
    <device>/<role>/<page>.png       full-page screenshots

This script changes no code. A failed check is a finding to review, not a proof of a bug: read the screenshot.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "demo-senha-123"  # demo accounts only (seed_demo_accounts)
EMAILS = {
    "owner": "demo.owner@example.test",
    "manager": "demo.manager@example.test",
    "creative": "demo.creative@example.test",
    "freelancer": "demo.freelancer@example.test",
    "client": "demo.client@example.test",
}

# width, height, device scale factor, phone (is_mobile), touch.
DEVICES = {
    "iphone-se": (375, 667, 2, True, True),          # iPhone SE, 2nd/3rd generation
    "iphone-17": (393, 852, 3, True, True),          # iPhone 17 class, 6.3 inch
    "tablet-portrait": (820, 1180, 2, False, True),  # iPad Air class, portrait
    "tablet-landscape": (1180, 820, 2, False, True),
    "laptop": (1280, 800, 1, False, False),
    "desktop": (1920, 1080, 1, False, False),
    "tv": (3840, 2160, 1, False, False),             # TV browser at 4K, read from a distance
}
PHONES = {"iphone-se", "iphone-17"}
TABLETS = {"tablet-portrait", "tablet-landscape"}

COMMON = ["/accounts/account/", "/notifications/"]
PAGES = {
    "owner": ["/dashboard/", "/clients/", "/clients/new/", "/crm/leads/", "/crm/proposals/", "/finance/",
              "/finance/annual/", "/finance/cash-flow/", "/finance/categories/", "/accounts/team/",
              "/accounts/team/invite/", "/accounts/organization/", "/audit/", "/content/", "/content/board/",
              "/content/calendar/", "/content/new/", "/content/settings/board/", "/approvals/", "/boosts/",
              "/reports/", "/onboarding/", "/tasks/", "/clients/xray/"],
    "manager": ["/dashboard/", "/clients/", "/crm/leads/", "/content/", "/content/board/", "/content/calendar/",
                "/approvals/", "/boosts/", "/reports/", "/onboarding/", "/tasks/"],
    "creative": ["/dashboard/", "/clients/", "/content/", "/content/board/", "/content/calendar/", "/content/new/",
                 "/tasks/", "/accounts/team/"],
    "freelancer": ["/dashboard/", "/clients/", "/content/", "/content/board/", "/tasks/"],
    "client": ["/portal/", "/portal/calendar/", "/portal/results/", "/portal/files/", "/portal/contact/"],
    "visitor": ["/", "/accounts/login/", "/contact/"],
}
DETAIL_LINKS = {  # link pattern on a list page -> how many detail pages to visit
    "owner": ("/clients/", r"^/clients/[0-9a-f-]{36}/$"),
    "manager": ("/clients/", r"^/clients/[0-9a-f-]{36}/$"),
    "creative": ("/content/", r"^/content/[0-9a-f-]{36}/$"),
    "client": ("/portal/", r"^/portal/[0-9a-f-]{36}/$"),
}

CHECK_JS = r"""
() => {
  const vw = window.innerWidth;
  const visible = (el) => {
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 0 && r.height > 0;
  };
  const onscreen = (el) => { const r = el.getBoundingClientRect(); return visible(el) && r.right > 0 && r.left < vw; };
  const label = (el) => ((el.innerText || el.value || el.getAttribute('aria-label') || el.name || '') + '')
    .trim().replace(/\s+/g, ' ').slice(0, 50);
  const overflowPx = Math.max(0, document.documentElement.scrollWidth - vw);
  const offscreen = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1 && !el.closest('[data-scroll-x], .table-wrap, .table-scroll')) {
      offscreen.push(el.tagName.toLowerCase() +
        (el.className && el.className.baseVal === undefined ? '.' + String(el.className).split(' ')[0] : ''));
    }
  }
  const controls = [];
  const controlSel = 'button, input:not([type=hidden]), select, textarea, summary, [role=button], ' +
    'a.button, a.button-primary, a.button-secondary';
  for (const el of document.querySelectorAll(controlSel)) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 44 || r.height < 44) {
      controls.push({tag: el.tagName.toLowerCase(), label: label(el), w: Math.round(r.width), h: Math.round(r.height)});
    }
  }
  const tiny = [];
  for (const el of document.querySelectorAll('body *')) {
    const direct = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (!direct || !visible(el)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < 12) tiny.push({tag: el.tagName.toLowerCase(), size: fs, text: el.textContent.trim().slice(0, 40)});
  }
  const side = document.querySelector('aside.sidebar');
  const bottom = document.querySelector('nav.bottom-nav');
  return {
    title: document.title,
    lang: document.documentElement.lang,
    h1: document.querySelectorAll('h1').length,
    overflow_px: overflowPx,
    offscreen_count: offscreen.length,
    offscreen_sample: offscreen.slice(0, 5),
    small_controls_count: controls.length,
    small_controls_sample: controls.slice(0, 8),
    tiny_text_count: tiny.length,
    tiny_text_sample: tiny.slice(0, 5),
    sidebar_onscreen: !!side && onscreen(side),
    bottom_nav_onscreen: !!bottom && onscreen(bottom),
    viewport: [vw, window.innerHeight],
  };
}
"""


def log(message):
    print(message, flush=True)


def prepare(out_dir):
    """A throwaway SQLite database with the demo accounts, migrated with the audit settings."""
    db_path = out_dir / "ux-demo.sqlite3"
    if db_path.exists():
        db_path.unlink()
    env = dict(os.environ, UX_DB_PATH=str(db_path), DJANGO_SETTINGS_MODULE="config.settings.ux")
    for command in (["migrate", "--noinput"], ["seed_demo_accounts", "--confirm"]):
        subprocess.run([sys.executable, "manage.py", *command], cwd=ROOT, env=env, check=True,
                       stdout=subprocess.DEVNULL)
    return env


def start_server(env, port):
    process = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload", "--insecure"],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    for _ in range(120):
        try:
            with urllib.request.urlopen(base + "/accounts/login/", timeout=2):
                return process, base
        except (urllib.error.URLError, ConnectionError):
            time.sleep(0.5)
    process.kill()
    raise SystemExit("The audit server did not start.")


def slug(path):
    return re.sub(r"[^a-z0-9]+", "-", path.strip("/").lower()).strip("-") or "home"


def sign_in(page, base, email):
    page.goto(base + "/accounts/login/", wait_until="domcontentloaded")
    page.fill("input[name=username]", email)
    page.fill("input[name=password]", PASSWORD)
    page.locator("form button[type=submit], form input[type=submit]").first.click()
    page.wait_for_load_state("networkidle")
    return "/accounts/login" not in page.url


def discover(page, base, role):
    """Add one detail page from a list page, so the detail layout is reviewed too."""
    if role not in DETAIL_LINKS:
        return []
    list_path, pattern = DETAIL_LINKS[role]
    page.goto(base + list_path, wait_until="networkidle")
    hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    found = [h for h in hrefs if h and re.match(pattern, h)]
    return found[:1]


def audit_page(context, base, device, role, path, out_dir, report):
    page = context.new_page()
    console, failed = [], []
    page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))

    def on_response(response):
        if response.status >= 500 or (response.status == 404 and base in response.url):
            failed.append({"status": response.status, "url": response.url.replace(base, "")})

    page.on("response", on_response)
    started = time.time()
    response = page.goto(base + path, wait_until="networkidle")
    status = response.status if response else None
    result = {
        "device": device, "role": role, "path": path, "status": status,
        "final_path": page.url.replace(base, ""), "load_seconds": round(time.time() - started, 2),
    }
    result.update(page.evaluate(CHECK_JS))
    result["console_errors"] = console[:10]
    result["failed_responses"] = failed[:10]
    shot_dir = out_dir / device / role
    shot_dir.mkdir(parents=True, exist_ok=True)
    shot = shot_dir / f"{slug(path)}.png"
    page.screenshot(path=str(shot), full_page=True)
    result["screenshot"] = str(shot.relative_to(out_dir)).replace("\\", "/")
    report.append(result)
    page.close()


def run(args):
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    devices = args.devices.split(",") if args.devices else list(DEVICES)
    roles = args.roles.split(",") if args.roles else list(PAGES)
    server = None
    base = args.base_url
    if base is None:
        env = prepare(out_dir)
        server, base = start_server(env, args.port)
        log(f"audit server on {base}")

    from playwright.sync_api import sync_playwright

    report = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for device in devices:
                width, height, scale, phone, touch = DEVICES[device]
                for role in roles:
                    context = browser.new_context(
                        viewport={"width": width, "height": height}, device_scale_factor=scale,
                        is_mobile=phone, has_touch=touch, locale="pt-BR",
                    )
                    page = context.new_page()
                    if role != "visitor" and not sign_in(page, base, EMAILS[role]):
                        log(f"{device}/{role}: sign-in failed, skipped")
                        report.append({"device": device, "role": role, "path": "(sign-in)", "status": None,
                                       "error": "sign-in failed"})
                        context.close()
                        continue
                    paths = PAGES[role] + ([] if role == "visitor" else COMMON)
                    paths = paths + discover(page, base, role)
                    page.close()
                    for path in paths:
                        audit_page(context, base, device, role, path, out_dir, report)
                    log(f"{device}/{role}: {len(paths)} pages")
                    context.close()
            browser.close()
    finally:
        if server is not None:
            server.kill()

    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_summary(out_dir, report)
    log(f"report: {out_dir / 'report.json'}")
    log(f"summary: {out_dir / 'summary.md'}")


def write_summary(out_dir, report):
    lines = ["# UX audit summary", "",
             "Each row is one page for one role on one device. A flag is a check to review in the screenshot.", ""]
    by_device = {}
    for item in report:
        by_device.setdefault(item["device"], []).append(item)
    for device, items in by_device.items():
        lines += [f"## {device}", "",
                  "| role | page | status | overflow px | off-screen | controls < 44px | text < 12px | h1 | "
                  "errors | screenshot |", "|---|---|---|---|---|---|---|---|---|---|"]
        for item in items:
            if "error" in item:
                lines.append(f"| {item['role']} | {item['path']} | {item['error']} | | | | | | | |")
                continue
            errors = len(item.get("console_errors", [])) + len(item.get("failed_responses", []))
            lines.append(
                f"| {item['role']} | {item['path']} | {item['status']} | {item.get('overflow_px', 0)} | "
                f"{item.get('offscreen_count', 0)} | {item.get('small_controls_count', 0)} | "
                f"{item.get('tiny_text_count', 0)} | {item.get('h1', 0)} | {errors} | "
                f"{item.get('screenshot', '')} |"
            )
        lines.append("")
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--devices", help="comma-separated, default all: " + ", ".join(DEVICES))
    parser.add_argument("--roles", help="comma-separated, default all: " + ", ".join(PAGES))
    parser.add_argument("--base-url", help="use a server that is already running (it must hold the demo data)")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--out", default=str(ROOT / ".ux-audit"))
    run(parser.parse_args())


if __name__ == "__main__":
    main()
