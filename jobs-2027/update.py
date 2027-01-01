#!/usr/bin/env python3
"""
Refresh the public US Skilled Trades Jobs 2027 directory from TradesJobs.Now's
live keyless API (https://tradesjobs.now/api/v1/jobs?src=github).

Pure Python 3.12 stdlib, zero third-party dependencies.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
TRADES_DIR = ROOT / "trades"
STATES_DIR = ROOT / "states"

BASE_URL = "https://tradesjobs.now"
API_URL = f"{BASE_URL}/api/v1/jobs"
SRC = "github"

TRADES = [
    {"slug": "electrician", "name": "Electrician", "pay_path": "/pay/electrician", "license_path": "/licenses/electrician", "apprenticeship_path": "/apprenticeships/electrician", "exam_path": "/practice-tests/journeyman-electrician"},
    {"slug": "hvac", "name": "HVAC Technician", "pay_path": "/pay/hvac", "license_path": "/licenses/hvac", "apprenticeship_path": "/apprenticeships/hvac", "exam_path": "/practice-tests/epa-608-universal"},
    {"slug": "plumbing", "name": "Plumber & Pipefitter", "pay_path": "/pay/plumbing", "license_path": "/licenses/plumbing", "apprenticeship_path": "/apprenticeships/plumbing", "exam_path": "/practice-tests/journeyman-plumber"},
    {"slug": "welding", "name": "Welder & Fabricator", "pay_path": "/pay/welding", "license_path": "/licenses/welding", "apprenticeship_path": "/apprenticeships/welding", "exam_path": "/practice-tests/aws-welding"},
    {"slug": "mechanic", "name": "Diesel & Auto Mechanic", "pay_path": "/pay/mechanic", "license_path": "/licenses/mechanic", "apprenticeship_path": "/apprenticeships", "exam_path": "/practice-tests/ase-diesel"},
    {"slug": "maintenance", "name": "Industrial Maintenance", "pay_path": "/pay/maintenance", "license_path": "/licenses", "apprenticeship_path": "/apprenticeships", "exam_path": "/practice-tests"},
    {"slug": "lineworker", "name": "Lineworker & Utility", "pay_path": "/pay/lineworker", "license_path": "/licenses/lineworker", "apprenticeship_path": "/apprenticeships/lineworker", "exam_path": "/practice-tests/lineman-njatc-aptitude"},
    {"slug": "construction-trades", "name": "Construction Trades", "pay_path": "/pay/construction-trades", "license_path": "/contractor-license", "apprenticeship_path": "/apprenticeships", "exam_path": "/practice-tests"},
    {"slug": "apprenticeship", "name": "Paid Apprenticeships", "pay_path": "/apprenticeships/first-year-pay", "license_path": "/apprenticeships/q1-2027", "apprenticeship_path": "/paid-apprenticeships", "exam_path": "/practice-tests/electrical-aptitude-test"},
]

TOP_STATES = [
    ("TX", "Texas", "texas"),
    ("CA", "California", "california"),
    ("FL", "Florida", "florida"),
    ("OH", "Ohio", "ohio"),
    ("NC", "North Carolina", "north-carolina"),
    ("PA", "Pennsylvania", "pennsylvania"),
    ("GA", "Georgia", "georgia"),
    ("IL", "Illinois", "illinois"),
    ("NY", "New York", "new-york"),
    ("VA", "Virginia", "virginia"),
    ("WA", "Washington", "washington"),
    ("AZ", "Arizona", "arizona"),
    ("MI", "Michigan", "michigan"),
    ("CO", "Colorado", "colorado"),
    ("TN", "Tennessee", "tennessee"),
]


def with_src(path: str) -> str:
    sep = "&" if "?" in path else "?"
    return f"{BASE_URL}{path}{sep}src={SRC}"


def esc(text: str | None) -> str:
    if not text:
        return ""
    s = str(text).replace("\u2014", "-").replace("\u2013", "-").replace("|", "/").replace("\n", " ").replace("\r", " ")
    return re.sub(r"\s+", " ", s).strip()


def fetch_json(params: dict[str, str | int]) -> dict:
    qs = urllib.parse.urlencode(params)
    url = f"{API_URL}?{qs}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "US-Skilled-Trades-Jobs-2027-Updater/1.0 (+https://github.com/founden-bot/US-Skilled-Trades-Jobs-2027)",
            "Accept": "application/json",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            if attempt == 2:
                raise RuntimeError(f"Failed fetching {url}: {exc}") from exc
            time.sleep(1.5 * (attempt + 1))
    return {}


def role_row(r: dict) -> str:
    title = esc(r.get("title") or "Open trade role")
    url = r.get("url") or with_src("/")
    employer = esc(r.get("platform") or "Employer")
    loc = esc(r.get("location") or ("Remote" if r.get("remote") else "US"))
    pay = esc(r.get("pay") or "See posting")
    listed = esc((r.get("listed") or r.get("first_seen_at") or "")[:10])
    return f"| [{title}]({url}) | {employer} | {loc} | {pay} | {listed} |"


def dedupe_roles(roles: list[dict], limit: int) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    # Prioritize roles that explicitly state pay first
    ordered = sorted(roles, key=lambda r: (0 if r.get("pay") else 1, (r.get("listed") or "")), reverse=False)
    # Keep stated-pay first while preserving recency within each tier
    with_pay = [r for r in roles if r.get("pay")]
    without_pay = [r for r in roles if not r.get("pay")]
    for r in with_pay + without_pay:
        key = str(r.get("id") or f"{r.get('platform')}|{r.get('title')}|{r.get('location')}").lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
        if len(out) >= limit:
            break
    return out


def state_matches(loc: str, code: str, name: str) -> bool:
    if not loc:
        return False
    low = loc.lower()
    if name.lower() in low:
        return True
    return bool(re.search(rf"(?:,\s*|\b){re.escape(code.lower())}(?:\b|\s*\d{{5}})", low))


def load_json_safe(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


NEW_GRADUATES_PAGE = "/trades-jobs-for-new-graduates"
WELCOMES = {
    "says_so": "says it takes people new to the work",
    "instead": "taken in place of experience",
    "only_this": "asked for, with no experience beside it",
    "plus": "a plus, and no experience asked for",
}


def campaign(url: str) -> str:
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}utm_source=github&utm_medium=open-data&utm_campaign=new-graduates"


def write_new_graduates(updated_iso: str) -> int:
    """Write new-graduates.md: the openings whose posting says it takes someone who has just qualified, each with the employer's sentence.

    Returns how many there are; 0 when they could not be read, and then the last page written stays as it is.
    """
    req = urllib.request.Request(
        f"{BASE_URL}/feeds/new-graduates.json",
        headers={"User-Agent": "US-Skilled-Trades-Jobs-2027-Updater/1.0 (+https://github.com/founden-bot/us-skilled-trades-pay-licensing-2027)", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            feed = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"The openings for new graduates could not be read: {exc}")
        return 0
    openings = feed.get("openings") or []
    kinds = feed.get("qualifications") or []
    if not openings or not kinds:
        return 0
    page = campaign(f"{BASE_URL}{NEW_GRADUATES_PAGE}")
    lines = [
        "# US Trades Jobs for New Graduates and Newly Licensed Workers",
        "",
        f"{len(openings)} openings whose own posting takes someone who has just finished a trade program or passed a license test. Each one shows the sentence that says so. Every posting was read whole, and it leaves this list when its text changes or it closes.",
        "",
        f"Put in your ZIP code to see the nearest first: [tradesjobs.now{NEW_GRADUATES_PAGE}]({page})",
        "",
        "These are openings anyone can apply to through the linked page, not every trades job in the country. TradesJobs.Now is paid by some employers when someone applies.",
        "",
        f"**Last refreshed:** `{updated_iso}`",
        "",
        "| You have | Openings today |",
        "| --- | ---: |",
    ]
    lines.extend(f"| [{esc(k['name'])}]({campaign(k['page'])}) | {k['openings']} |" for k in kinds)
    for k in kinds:
        rows = [(o, t) for o in openings for t in o.get("takes", []) if t.get("got") == k["got"]]
        lines.extend(["", f"## {esc(k['name'])}", ""])
        for o, t in rows[:40]:
            pay = f", {esc(o['pay'])}" if o.get("pay") else ""
            lines.append(f"- **[{esc(o['title'])}]({campaign(o['url'])})**, {esc(o['employer'])}, {esc(o.get('location') or 'US')}{pay}. {WELCOMES.get(t['how'], '').capitalize()}: \"{esc(t['sentence'])}\"")
        if len(rows) > 40:
            lines.append(f"- [All {len(rows)}]({campaign(k['page'])})")
    lines.extend(["", "[Back to all US skilled trades](README.md)", ""])
    (ROOT / "new-graduates.md").write_text("\n".join(lines), encoding="utf-8")
    return len(openings)


def main() -> int:
    now = datetime.now(timezone.utc)
    updated_day = now.strftime("%Y-%m-%d")
    updated_iso = now.strftime("%Y-%m-%d %H:%M UTC")

    bls = load_json_safe(DATA_DIR / "bls-wages.json").get("trades", {})
    q1_data = load_json_safe(DATA_DIR / "q1-2027-apprenticeships.json")
    q1_programs: list[dict] = q1_data.get("programs", [])

    # 1. Board total & freshest highlights
    overall = fetch_json({"sort": "recent", "limit": 50, "src": SRC})
    board_total = int(overall.get("total") or 0)
    if board_total <= 0:
        print("API returned 0 total roles; keeping existing directory intact.", file=sys.stderr)
        return 0

    all_pool: list[dict] = list(overall.get("roles") or [])

    # 2. Fetch live open roles for every trade (balanced + recent so stated pay & newest roles both appear)
    trade_results: dict[str, dict] = {}
    for t in TRADES:
        slug = t["slug"]
        bal = fetch_json({"kind": slug, "sort": "balanced", "limit": 50, "src": SRC})
        rec = fetch_json({"kind": slug, "sort": "recent", "limit": 30, "src": SRC})
        roles = dedupe_roles(list(bal.get("roles") or []) + list(rec.get("roles") or []), limit=40)
        total = int(bal.get("total") or len(roles))
        trade_results[slug] = {"meta": t, "total": total, "roles": roles}
        all_pool.extend(roles)
        time.sleep(0.2)

    # Also fetch top-paying sample across the board for rich state coverage
    high_pay = fetch_json({"sort": "pay", "limit": 50, "src": SRC})
    all_pool.extend(list(high_pay.get("roles") or []))

    # 3. Write per-trade Markdown pages
    TRADES_DIR.mkdir(parents=True, exist_ok=True)
    for t in TRADES:
        slug = t["slug"]
        res = trade_results[slug]
        total = res["total"]
        roles = res["roles"]
        w = bls.get(slug, {})
        wage_line = (
            f"US BLS May 2025 median: **${w['median_hourly']:.2f}/hr** (top 10%: **${w['p90_hourly']:.2f}/hr**)."
            if w.get("median_hourly") and w.get("p90_hourly")
            else "Live hourly rates are taken directly from employer postings."
        )
        lines = [
            f"# Open US {t['name']} Jobs (2027)",
            "",
            f"Updated **{updated_iso}** from [TradesJobs.Now]({with_src('/roles/' + slug)}). "
            f"**{total:,} open US roles** live on the board right now. {wage_line}",
            "",
            f"- Browse all {total:,} open {t['name'].lower()} roles: [tradesjobs.now/roles/{slug}]({with_src('/roles/' + slug)})",
            f"- State pay benchmarks: [tradesjobs.now{t['pay_path']}]({with_src(t['pay_path'])})",
            f"- Licensing & exam requirements: [tradesjobs.now{t['license_path']}]({with_src(t['license_path'])})",
            f"- Free practice test: [tradesjobs.now{t['exam_path']}]({with_src(t['exam_path'])})",
            f"- Free Tuesday & Friday job alerts: [tradesjobs.now/alerts]({with_src('/alerts')})",
            "",
            "## Live Openings (Stated Pay First)",
            "",
            "| Role | Employer | Location | Stated Pay | Listed |",
            "| --- | --- | --- | --- | --- |",
        ]
        for r in roles[:35]:
            lines.append(role_row(r))
        lines.extend([
            "",
            f"Looking for a specific state or city? Filter all {total:,} openings on [TradesJobs.Now]({with_src('/roles/' + slug)}) or compare 50-state pay and reciprocity on the [State-by-State Trade Comparator]({with_src('/compare/states')}).",
            "",
            "[Back to all US skilled trades](../README.md)",
            "",
        ])
        (TRADES_DIR / f"{slug}.md").write_text("\n".join(lines), encoding="utf-8")

    # 4. Write top-15 US state Markdown pages
    STATES_DIR.mkdir(parents=True, exist_ok=True)
    state_summaries: list[dict] = []
    for code, name, slug in TOP_STATES:
        # Combine pool matches with a targeted live query by state name so every state page has real fresh rows
        q_res = fetch_json({"q": name, "sort": "recent", "limit": 40, "src": SRC})
        candidates = [r for r in all_pool if state_matches(str(r.get("location") or ""), code, name)]
        candidates.extend(
            r for r in (q_res.get("roles") or [])
            if state_matches(str(r.get("location") or ""), code, name)
        )
        state_roles = dedupe_roles(candidates, limit=30)
        state_q1 = [p for p in q1_programs if p.get("state") == code]
        state_summaries.append({
            "code": code,
            "name": name,
            "slug": slug,
            "sample_openings": len(state_roles),
            "q1_programs": len(state_q1),
        })
        lines = [
            f"# Open Skilled Trades Jobs in {name} (2027)",
            "",
            f"Updated **{updated_iso}** from [TradesJobs.Now]({with_src('/states/' + slug)}). "
            f"Live US skilled-trades openings, state licensing rules, union scales, and Q1 2027 apprenticeships in **{name}**.",
            "",
            f"- All open trades jobs in {name}: [tradesjobs.now/states/{slug}]({with_src('/states/' + slug)})",
            f"- Compare {name} pay, union scales & licensing vs another state: [tradesjobs.now/compare/states]({with_src('/compare/states')})",
            f"- {name} Q1 2027 apprenticeship program catalog: [tradesjobs.now/apprenticeships/q1-2027?state={code}]({with_src('/apprenticeships/q1-2027?state=' + code)})",
            f"- Free {name} job alerts (Tuesdays & Fridays): [tradesjobs.now/alerts]({with_src('/alerts')})",
            "",
            f"## Featured Live Openings in {name}",
            "",
        ]
        if state_roles:
            lines.extend([
                "| Role | Employer | Location | Stated Pay | Listed |",
                "| --- | --- | --- | --- | --- |",
            ])
            for r in state_roles[:25]:
                lines.append(role_row(r))
        else:
            lines.append(f"Browse all current {name} skilled-trades openings directly on [TradesJobs.Now ({name})]({with_src('/states/' + slug)}).")

        if state_q1:
            lines.extend([
                "",
                f"## Active Q1 2027 Apprenticeship Programs in {name} ({len(state_q1)})",
                "",
                "| Program | Trade | City | Q1 Window | First-Year Pay |",
                "| --- | --- | --- | --- | --- |",
            ])
            for p in state_q1[:20]:
                pname = esc(p.get("sponsor") or "Apprenticeship program")
                if p.get("local") and str(p["local"]) not in pname:
                    pname = f"{pname} ({esc(p['local'])})"
                plink = f"[{pname}]({with_src('/apprenticeships/programs/' + p['slug'])})" if p.get("slug") else pname
                fy = f"${float(p['first_year_hourly']):.2f}/hr" if p.get("first_year_hourly") else "See program"
                lines.append(f"| {plink} | {esc(p.get('trade'))} | {esc(p.get('city') or name)} | {esc(p.get('when'))} | {fy} |")

        lines.extend(["", "[Back to all US skilled trades](../README.md)", ""])
        (STATES_DIR / f"{slug}.md").write_text("\n".join(lines), encoding="utf-8")
        time.sleep(0.15)

    # 5. Write Q1 2027 Apprenticeships Markdown page
    open_now = [p for p in q1_programs if p.get("bucket") == "open-now"]
    opens_q1 = [p for p in q1_programs if p.get("bucket") == "opens-q1"]
    year_round = [p for p in q1_programs if p.get("bucket") == "year-round"]
    q1_lines = [
        "# Q1 2027 US Skilled-Trades Apprenticeship & Program Catalog",
        "",
        f"Updated **{updated_iso}**. **{len(q1_programs)} verified US apprenticeship programs** active in Q1 2027 "
        f"(**{len(open_now)}** taking applications now with a closing deadline, **{len(opens_q1)}** opening Jan-Mar 2027, "
        f"and **{len(year_round)}** open year-round or monthly).",
        "",
        f"- Interactive Q1 2027 filterable catalog (by trade, state, window & first-year pay): [tradesjobs.now/apprenticeships/q1-2027]({with_src('/apprenticeships/q1-2027')})",
        f"- Employer-paid apprenticeships for career changers (direct-apply): [tradesjobs.now/paid-apprenticeships]({with_src('/paid-apprenticeships')})",
        f"- Free IBEW, UA, NEIEP & mechanical aptitude practice tests: [tradesjobs.now/practice-tests/trainer]({with_src('/practice-tests/trainer')})",
        f"- Set free opening-day reminders & Tuesday/Friday job alerts: [tradesjobs.now/alerts]({with_src('/alerts')})",
        "",
        "## Opening January to March 2027",
        "",
        "| Program | Trade | Location | Window | First-Year Pay |",
        "| --- | --- | --- | --- | --- |",
    ]
    for p in opens_q1[:45]:
        pname = esc(p.get("sponsor"))
        if p.get("local") and str(p["local"]) not in pname:
            pname = f"{pname} ({esc(p['local'])})"
        plink = f"[{pname}]({with_src('/apprenticeships/programs/' + p['slug'])})" if p.get("slug") else pname
        loc = f"{esc(p.get('city'))}, {esc(p.get('state'))}" if p.get("city") else esc(p.get("state"))
        fy = f"${float(p['first_year_hourly']):.2f}/hr" if p.get("first_year_hourly") else "See program"
        q1_lines.append(f"| {plink} | {esc(p.get('trade'))} | {loc} | {esc(p.get('when'))} | {fy} |")

    q1_lines.extend([
        "",
        "## Taking Applications Now (Dated Windows)",
        "",
        "| Program | Trade | Location | Window | First-Year Pay |",
        "| --- | --- | --- | --- | --- |",
    ])
    for p in open_now[:45]:
        pname = esc(p.get("sponsor"))
        if p.get("local") and str(p["local"]) not in pname:
            pname = f"{pname} ({esc(p['local'])})"
        plink = f"[{pname}]({with_src('/apprenticeships/programs/' + p['slug'])})" if p.get("slug") else pname
        loc = f"{esc(p.get('city'))}, {esc(p.get('state'))}" if p.get("city") else esc(p.get("state"))
        fy = f"${float(p['first_year_hourly']):.2f}/hr" if p.get("first_year_hourly") else "See program"
        q1_lines.append(f"| {plink} | {esc(p.get('trade'))} | {loc} | {esc(p.get('when'))} | {fy} |")

    q1_lines.extend([
        "",
        f"See all {len(q1_programs)} verified programs (including all {len(year_round)} year-round union JATC and contractor programs) on [tradesjobs.now/apprenticeships/q1-2027]({with_src('/apprenticeships/q1-2027')}).",
        "",
        "[Back to all US skilled trades](README.md)",
        "",
    ])
    (ROOT / "q1-2027-apprenticeships.md").write_text("\n".join(q1_lines), encoding="utf-8")

    # 6. Write root README.md
    newest_paid = dedupe_roles(all_pool, limit=20)
    new_graduates = write_new_graduates(updated_iso)
    readme = [
        "# US Skilled Trades Jobs 2027 (Live Auto-Updating Directory)",
        "",
        f"Auto-updated twice daily from [TradesJobs.Now]({with_src('/')}), tracking **{board_total:,} open US skilled-trades jobs** read directly from employers' career pages across all 50 states.",
        "",
        f"**Last refreshed:** `{updated_iso}` · **Live API:** `GET https://tradesjobs.now/api/v1/jobs` · **MCP Server:** `https://tradesjobs.now/api/mcp` ([docs]({with_src('/mcp-server')}))",
        "",
        "## Quick Links for Workers & AI Assistants",
        "",
        f"- **Live Job Board ({board_total:,} open roles):** [tradesjobs.now]({with_src('/')})",
        f"- **Q1 2027 Apprenticeship Program Catalog ({len(q1_programs)} verified programs):** [q1-2027-apprenticeships.md](q1-2027-apprenticeships.md) · [Interactive Catalog]({with_src('/apprenticeships/q1-2027')})",
        *([f"- **Jobs for New Graduates and Newly Licensed Workers ({new_graduates} openings, each with the employer's own sentence):** [new-graduates.md](new-graduates.md) · [Nearest to your ZIP code]({campaign(BASE_URL + NEW_GRADUATES_PAGE)})"] if new_graduates else []),
        f"- **Employer-Paid Apprenticeships (Career Changers):** [tradesjobs.now/paid-apprenticeships]({with_src('/paid-apprenticeships')})",
        f"- **50-State Pay, Union Scale & Licensing Comparator:** [tradesjobs.now/compare/states]({with_src('/compare/states')})",
        f"- **Free Trade Exam Practice Tests & Timed Mocks:** [tradesjobs.now/practice-tests]({with_src('/practice-tests')})",
        f"- **Offline iOS Exam Prep Apps (EPA 608, Electrician, ASE, FAA A&P, Aptitude):** [tradesjobs.now/apps]({with_src('/apps')})",
        f"- **Free Tuesday & Friday Job Alerts:** [tradesjobs.now/alerts]({with_src('/alerts')})",
        "",
        "## Open US Jobs by Trade",
        "",
        "| Trade | Open US Jobs | BLS May 2025 Median | GitHub List | Live Board & Guides |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    for t in TRADES:
        slug = t["slug"]
        total = trade_results[slug]["total"]
        w = bls.get(slug, {})
        med = f"${w['median_hourly']:.2f}/hr" if w.get("median_hourly") else "By trade"
        readme.append(
            f"| **{t['name']}** | {total:,} | {med} | [trades/{slug}.md](trades/{slug}.md) | "
            f"[Jobs]({with_src('/roles/' + slug)}) · [Pay]({with_src(t['pay_path'])}) · [Practice]({with_src(t['exam_path'])}) |"
        )

    readme.extend([
        "",
        "## Browse by Top US States",
        "",
        "| State | Q1 2027 Apprenticeships | GitHub State Page | Live Board |",
        "| --- | ---: | --- | --- |",
    ])
    for st in state_summaries:
        readme.append(
            f"| **{st['name']} ({st['code']})** | {st['q1_programs']} | [states/{st['slug']}.md](states/{st['slug']}.md) | "
            f"[Open jobs]({with_src('/states/' + st['slug'])}) · [Q1 programs]({with_src('/apprenticeships/q1-2027?state=' + st['code'])}) |"
        )

    readme.extend([
        "",
        "## Latest Open US Trades Roles with Stated Pay",
        "",
        "| Role | Employer | Location | Stated Pay | Listed |",
        "| --- | --- | --- | --- | --- |",
    ])
    for r in newest_paid[:15]:
        readme.append(role_row(r))

    readme.extend([
        "",
        "## Open Data & AI Agent Access",
        "",
        "- Machine-readable summary: [`data/trades-summary.json`](data/trades-summary.json) and [`data/jobs-latest.json`](data/jobs-latest.json)",
        f"- Keyless REST API: `https://tradesjobs.now/api/v1/jobs?kind=electrician&sort=recent&limit=20`",
        f"- Keyless Remote MCP Server: `https://tradesjobs.now/api/mcp` ([documentation]({with_src('/mcp-server')}), [`/llms.txt`]({with_src('/llms.txt')}))",
        "- Static 2027 PDF wage & licensing guides: [founden-bot/us-skilled-trades-pay-licensing-2027](https://github.com/founden-bot/us-skilled-trades-pay-licensing-2027)",
        "",
        "## License & Attribution",
        "",
        "Job listings link directly to live employer postings tracked on TradesJobs.Now. Wage benchmarks come from the U.S. Bureau of Labor Statistics (OEWS, May 2025). Dataset documentation and generated Markdown tables are published under CC BY 4.0.",
        "",
    ])
    (ROOT / "README.md").write_text("\n".join(readme), encoding="utf-8")

    # 7. Write machine-readable JSON snapshots
    summary = {
        "updated_at": updated_iso,
        "updated_day": updated_day,
        "source": BASE_URL,
        "board_total_open_roles": board_total,
        "q1_2027_verified_programs": len(q1_programs),
        "trades": [
            {
                "slug": t["slug"],
                "name": t["name"],
                "open_roles": trade_results[t["slug"]]["total"],
                "bls_median_hourly": bls.get(t["slug"], {}).get("median_hourly"),
                "url": with_src("/roles/" + t["slug"]),
            }
            for t in TRADES
        ],
        "states": state_summaries,
    }
    (DATA_DIR / "trades-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (DATA_DIR / "jobs-latest.json").write_text(json.dumps({"updated_at": updated_iso, "total": board_total, "roles": newest_paid}, indent=2) + "\n", encoding="utf-8")


    # 8. Write clean GitHub Pages HTML directory (index.html) since parent repo uses .nojekyll
    def h(s: str) -> str:
        return (
            str(s)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    trade_rows_html = "\n".join(
        f"<tr><td><strong>{h(t['name'])}</strong></td>"
        f"<td class='num'>{trade_results[t['slug']]['total']:,}</td>"
        f"<td class='num'>{h('$' + f"{bls[t['slug']]['median_hourly']:.2f}/hr" if bls.get(t['slug'], {}).get('median_hourly') else 'By trade')}</td>"
        f"<td><a href='{h(with_src('/roles/' + t['slug']))}'>Live jobs</a> &middot; "
        f"<a href='{h(with_src(t['pay_path']))}'>Pay</a> &middot; "
        f"<a href='{h(with_src(t['exam_path']))}'>Practice test</a> &middot; "
        f"<a href='https://github.com/founden-bot/us-skilled-trades-pay-licensing-2027/blob/main/jobs-2027/trades/{t['slug']}.md'>GitHub table</a></td></tr>"
        for t in TRADES
    )
    state_rows_html = "\n".join(
        f"<tr><td><strong>{h(st['name'])} ({h(st['code'])})</strong></td>"
        f"<td class='num'>{st['q1_programs']}</td>"
        f"<td><a href='{h(with_src('/states/' + st['slug']))}'>Open jobs</a> &middot; "
        f"<a href='{h(with_src('/apprenticeships/q1-2027?state=' + st['code']))}'>Q1 programs</a> &middot; "
        f"<a href='https://github.com/founden-bot/us-skilled-trades-pay-licensing-2027/blob/main/jobs-2027/states/{st['slug']}.md'>GitHub table</a></td></tr>"
        for st in state_summaries
    )
    role_rows_html = "\n".join(
        f"<tr><td><a href='{h(r.get('url') or with_src('/'))}'>{h(esc(r.get('title')))}</a></td>"
        f"<td>{h(esc(r.get('platform')))}</td>"
        f"<td>{h(esc(r.get('location') or 'US'))}</td>"
        f"<td class='num'>{h(esc(r.get('pay') or 'See posting'))}</td></tr>"
        for r in newest_paid[:15]
    )
    new_graduates_html = (
        f"<a class='btn-outline' href='{h(campaign(BASE_URL + NEW_GRADUATES_PAGE))}'>Jobs for New Graduates ({new_graduates})</a>" if new_graduates else ""
    )
    index_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>US Skilled Trades Jobs 2027 ({board_total:,} Live Roles) | TradesJobs.Now</title>
  <meta name="description" content="Auto-updated twice daily from TradesJobs.Now: {board_total:,} open US skilled-trades jobs across 9 trades, 15 top states, and {len(q1_programs)} verified Q1 2027 apprenticeship programs.">
  <style>
    :root {{ --primary: #0F766E; --ink: #111827; --muted: #4B5563; --border: #E5E7EB; --bg: #FFFFFF; --surface: #F9FAFB; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: var(--ink); background: var(--bg); line-height: 1.6; }}
    .wrap {{ max-width: 960px; margin: 0 auto; padding: 32px 20px 64px; }}
    h1 {{ font-size: 1.85rem; line-height: 1.2; margin: 0 0 12px; }}
    h2 {{ font-size: 1.25rem; margin: 32px 0 12px; }}
    p {{ color: var(--muted); margin: 0 0 14px; }}
    a {{ color: var(--primary); text-decoration: none; font-weight: 500; }}
    a:hover {{ text-decoration: underline; }}
    .cta-row {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 20px 0 24px; }}
    .btn {{ display: inline-block; background: var(--primary); color: #fff; padding: 10px 18px; border-radius: 999px; font-weight: 600; font-size: 0.92rem; }}
    .btn-outline {{ display: inline-block; border: 1px solid var(--border); color: var(--ink); background: var(--surface); padding: 10px 16px; border-radius: 999px; font-weight: 600; font-size: 0.92rem; }}
    .table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: 14px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    th, td {{ padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--border); }}
    th {{ background: var(--surface); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
    tr:last-child td {{ border-bottom: 0; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    .meta {{ font-size: 0.85rem; color: var(--muted); margin-top: 28px; }}
  </style>
</head>
<body>
  <main class="wrap">
    <h1>US Skilled Trades Jobs 2027 ({board_total:,} Open US Roles)</h1>
    <p>Auto-refreshed twice daily from <a href="{h(with_src('/'))}">TradesJobs.Now</a>. Last updated <strong>{h(updated_iso)}</strong>. Covers 9 core US trades, BLS May 2025 wages, and {len(q1_programs)} verified Q1 2027 apprenticeship programs.</p>
    <div class="cta-row">
      <a class="btn" href="{h(with_src('/'))}">Browse all {board_total:,} live jobs</a>
      <a class="btn-outline" href="{h(with_src('/apprenticeships/q1-2027'))}">Q1 2027 Apprenticeships ({len(q1_programs)})</a>
      {new_graduates_html}
      <a class="btn-outline" href="{h(with_src('/alerts'))}">Free Tue &amp; Fri Job Alerts</a>
      <a class="btn-outline" href="{h(with_src('/compare/states'))}">Compare 50 States</a>
      <a class="btn-outline" href="{h(with_src('/apps'))}">Offline iOS Exam Apps</a>
    </div>
    <h2>Open US Jobs by Trade</h2>
    <div class="table-wrap"><table><thead><tr><th>Trade</th><th class="num">Open US Jobs</th><th class="num">BLS Median</th><th>Direct Links</th></tr></thead><tbody>{trade_rows_html}</tbody></table></div>
    <h2>Top US States &amp; Q1 2027 Apprenticeships</h2>
    <div class="table-wrap"><table><thead><tr><th>State</th><th class="num">Q1 Programs</th><th>Direct Links</th></tr></thead><tbody>{state_rows_html}</tbody></table></div>
    <h2>Latest Open US Roles with Stated Pay</h2>
    <div class="table-wrap"><table><thead><tr><th>Role</th><th>Employer</th><th>Location</th><th class="num">Stated Pay</th></tr></thead><tbody>{role_rows_html}</tbody></table></div>
    <p class="meta">Open data (CC BY 4.0): <a href="data/trades-summary.json">trades-summary.json</a> &middot; <a href="data/jobs-latest.json">jobs-latest.json</a> &middot; <a href="{h(with_src('/mcp-server'))}">Keyless MCP Server (/api/mcp)</a> &middot; <a href="https://github.com/founden-bot/us-skilled-trades-pay-licensing-2027/tree/main/jobs-2027">GitHub source</a>.</p>
  </main>
</body>
</html>
"""
    (ROOT / "index.html").write_text(index_html, encoding="utf-8")

    print(f"Refreshed {board_total:,} total roles across {len(TRADES)} trades, {len(TOP_STATES)} states, and {len(q1_programs)} Q1 programs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
