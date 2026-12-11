"""Static site generator: content/*.yaml + templates/*.html -> _site/

Usage:  python build.py            # build into _site/
        python build.py --serve    # build and serve on http://localhost:8000
"""
import datetime
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).parent
OUT = ROOT / "_site"

# German is the source language and lives at /; the others get /<lang>/
LANGS = ["de", "en", "id"]

CATEGORIES = {
    "de": "Data Engineering & BI",
    "da": "Data Analytics",
    "ml": "Machine Learning",
    "ai": "KI & LLM",
    "ecom": "E-Commerce & Digitalisierung",
}


def load(name):
    with open(ROOT / "content" / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def merge(base, over):
    """Overlay translations: dicts merge by key, lists of dicts by position, everything else is replaced."""
    if isinstance(base, dict) and isinstance(over, dict):
        return {**base, **{k: merge(base[k], v) if k in base else v for k, v in over.items()}}
    if (isinstance(base, list) and isinstance(over, list) and base
            and all(isinstance(x, dict) for x in base + over)):
        return [merge(b, over[i]) if i < len(over) else b for i, b in enumerate(base)]
    return over


def localized(lang):
    """site, projects and category labels in one language (German plus the language's overlay)."""
    site, projects, categories = load("site.yaml"), load("projects.yaml"), dict(CATEGORIES)
    if lang == "de":
        return site, projects, categories
    over = load(f"i18n/{lang}.yaml")
    site = merge(site, over.get("site", {}))
    categories.update(over.get("categories", {}))
    translated = over.get("projects", {})
    slugs = [p["slug"] for p in projects]
    missing = [s for s in slugs if s not in translated]
    unknown = [s for s in translated if s not in slugs]
    if missing:
        print(f"  WARNING [{lang}] untranslated projects (shown in German): {', '.join(missing)}")
    if unknown:
        print(f"  WARNING [{lang}] translations for unknown projects: {', '.join(unknown)}")
    return site, [merge(p, translated.get(p["slug"], {})) for p in projects], categories


def github_repo_count(user):
    """Public repo count from the GitHub API; None if offline or rate-limited."""
    req = urllib.request.Request(f"https://api.github.com/users/{user}")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r).get("public_repos")
    except Exception as e:  # noqa: BLE001
        print(f"  GitHub API skipped ({e.__class__.__name__}), using fallback")
        return None


def asset_version():
    """Hash of CSS/JS so browsers fetch new assets after each deploy."""
    import hashlib
    h = hashlib.md5()
    for f in sorted((ROOT / "static").rglob("*.*")):
        if f.suffix in (".css", ".js"):
            h.update(f.read_bytes())
    return h.hexdigest()[:8]


def career_timeline(experience):
    """Bars for the to-scale career ruler, in months from January of the first year."""
    today = datetime.date.today()
    now = today.year * 12 + today.month - 1

    def month(s):
        s = s.strip()
        if s.lower() in ("heute", "present", "sekarang"):
            return now
        m, y = s.split(".")
        return int(y) * 12 + int(m) - 1

    spans = []
    for e in experience:
        start, end = (month(part) for part in e["period"].replace("–", "-").split("-"))
        role = e["role"].lower()
        spans.append({"from": start, "to": end + 1, "label": e.get("short", e["company"]),
                      "current": "heute" in e["period"],
                      "qa": any(w in role for w in ("test", "qa", "quality", "qualität"))})
    first = min(s["from"] for s in spans) // 12
    last = max(max(s["to"] for s in spans) - 1, now) // 12
    origin = first * 12
    # Print a company name only once, at its first (earliest) bar
    seen = set()
    for s in sorted(spans, key=lambda s: s["from"]):
        s["show"] = s["label"] not in seen
        seen.add(s["label"])
    return {
        "years": list(range(first, last + 1)),
        "total": (last - first + 1) * 12,
        "now": now - origin,
        "spans": [{"start": s["from"] - origin, "length": s["to"] - s["from"], "qa": s["qa"],
                   "label": s["label"] if s["show"] else "", "current": s["current"]} for s in spans],
    }


def build():
    ui_all = load("ui.yaml")
    base_site, base_projects, _ = localized("de")
    timeline = career_timeline(base_site["experience"])  # periods are parsed from the German source
    repos = github_repo_count(base_site["github_user"])
    asset_v = asset_version()

    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT / "static")

    for lang in LANGS:
        t = {key: values[lang] for key, values in ui_all.items()}
        missing = [key for key, values in ui_all.items() if lang not in values]
        if missing:
            raise SystemExit(f"ui.yaml: missing '{lang}' for {', '.join(missing)}")
        site, projects, categories = localized(lang)
        prefix = "" if lang == "de" else f"{lang}/"

        for p in projects:
            p["category_label"] = categories[p["category"]]
            # Typesetting: a colon in titles and a comma in prose instead of a spaced dash
            p["title"] = p["title"].replace(" – ", ": ")
            p["summary"] = p["summary"].replace(" – ", ", ")
            for k, val in (p.get("case") or {}).items():
                if isinstance(val, str) and k != "example":
                    p["case"][k] = val.replace(" – ", ", ")

        for s in site["stats"]:
            if s.get("key") == "repos" and repos:
                s["value"] = str(repos)
            if s.get("key") == "projects":
                s["value"] = str(len(projects))

        featured = [p for p in projects if p.get("featured")]
        zahl = {1: "Eine", 2: "Zwei", 3: "Drei", 4: "Vier", 5: "Fünf", 6: "Sechs", 7: "Sieben",
                8: "Acht", 9: "Neun", 10: "Zehn", 11: "Elf", 12: "Zwölf"}.get(len(featured), str(len(featured)))
        for step in site["tour"]:
            step["text"] = step["text"].replace("{featured}", zahl if lang == "de" else str(len(featured)))
        ctx = dict(
            lang=lang,
            langs=LANGS,
            t=t,
            ui=ui_all,
            site=site,
            person=site["person"],
            projects=projects,
            featured=featured,
            categories=categories,
            timeline=timeline,
            tour_json=json.dumps(site["tour"], ensure_ascii=False),
            asset_v=asset_v,
        )

        def render(template, page, **extra):
            """page: path below the language folder, e.g. '' or 'projects/x/'."""
            path = prefix + page + ("index.html" if page == "" or page.endswith("/") else "")
            target = OUT / path
            target.parent.mkdir(parents=True, exist_ok=True)
            depth = len(Path(path).parts) - 1
            root = extra.pop("root", "../" * depth or "./")
            alternates = [
                {"lang": code, "label": code.upper(), "name": ui_all["lang_name"][code],
                 # the 404 page exists only once, so its switch points to the home pages
                 "href": "/" + ("" if code == "de" else f"{code}/") + ("" if page.endswith(".html") else page)}
                for code in LANGS
            ]
            html = env.get_template(template).render(
                **ctx, **extra, root=root, home=root if root == "/" else root + prefix,
                alternates=alternates, page=page,
            )
            target.write_text(html, encoding="utf-8")
            print(f"  {path}")

        render("index.html", "")
        for p in projects:
            if p.get("case"):
                render("project.html", f"projects/{p['slug']}/", p=p)
        if lang == "de":
            render("404.html", "404.html", root="/")  # 404 is served at any depth

    (OUT / ".nojekyll").write_text("")
    print(f"Done: {OUT}")


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        import functools
        import http.server

        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=OUT)
        print("Serving on http://localhost:8000")
        http.server.ThreadingHTTPServer(("", 8000), handler).serve_forever()
