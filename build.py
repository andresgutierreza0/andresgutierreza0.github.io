#!/usr/bin/env python3
"""Build the personal website.

Reads content/ and templates/ and writes plain HTML files next to this script:

    index.html                      profile (home page)
    404.html
    projects/index.html             list of projects
    projects/<slug>/index.html      one page per project
    writings/index.html             list of writings
    writings/<slug>/index.html      one page per writing

Usage:
    python build.py            build the site
    python build.py --serve    build, then preview at http://localhost:8000

The only dependency is the "markdown" package:  pip install -r requirements.txt
"""

import argparse
import datetime
import html
import json
import re
import shutil
import sys
from pathlib import Path

try:
    import markdown
except ImportError:
    sys.exit("The 'markdown' package is missing. Install it with:  pip install markdown")

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
TEMPLATES = ROOT / "templates"

# Everything below is regenerated on every build. Do not edit it by hand.
GENERATED_DIRS = ["projects", "writings"]
GENERATED_FILES = ["index.html", "404.html"]


class BuildError(Exception):
    pass


# --------------------------------------------------------------------------
# Reading content
# --------------------------------------------------------------------------

def parse_markdown_file(path):
    """Split a content file into (metadata dict, markdown body).

    The metadata is a block of `key: value` lines, ended by a line with only
    `---`. A key with an empty value followed by indented `- item` lines is a
    list.
    """
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n").lstrip("\ufeff")
    if text.startswith("---\n"):
        text = text[4:]
    head, sep, body = text.partition("\n---\n")
    if not sep:
        raise BuildError(f"{path}: missing the '---' line that ends the metadata block")

    meta, current_list = {}, None
    for raw in head.split("\n"):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        item = re.match(r"^\s+-\s+(.*)$", raw)
        if item and current_list is not None:
            current_list.append(item.group(1).strip())
            continue
        field = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", raw)
        if not field:
            raise BuildError(f"{path}: cannot read this metadata line: {raw!r}")
        key, value = field.group(1).lower(), field.group(2).strip()
        if value == "":
            meta[key] = current_list = []
        else:
            meta[key] = value
            current_list = None
    return meta, body.strip()


def to_bool(value):
    return str(value).strip().lower() in ("true", "yes", "1")


def split_tags(value):
    return [t.strip() for t in str(value or "").split(",") if t.strip()]


def md_to_html(text):
    return markdown.markdown(text, extensions=["extra", "sane_lists"], output_format="html5")


def require(meta, key, path):
    if not meta.get(key):
        raise BuildError(f"{path}: the metadata needs a '{key}:' line")
    return meta[key]


def load_site():
    path = CONTENT / "site.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise BuildError(f"{path}: {err}")


def load_projects():
    projects = []
    base = CONTENT / "projects"
    for folder in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
        md_path = folder / "project.md"
        if not md_path.exists():
            raise BuildError(f"{folder}: expected a project.md file inside this folder")
        meta, body = parse_markdown_file(md_path)
        if to_bool(meta.get("draft")):
            continue

        title = require(meta, "title", md_path)
        summary = require(meta, "summary", md_path)
        image = require(meta, "image", md_path)
        if not (folder / image).exists():
            raise BuildError(f"{md_path}: the image '{image}' is not in {folder}")

        gallery = []
        for entry in meta.get("gallery", []):
            name, _, caption = entry.partition("|")
            name, caption = name.strip(), caption.strip()
            if not (folder / name).exists():
                raise BuildError(f"{md_path}: the gallery image '{name}' is not in {folder}")
            gallery.append((name, caption))

        try:
            order = int(meta.get("order", 100))
        except ValueError:
            raise BuildError(f"{md_path}: 'order' must be a whole number")

        projects.append({
            "slug": folder.name,
            "dir": folder,
            "title": title,
            "summary": summary,
            "image": image,
            "image_alt": meta.get("image_alt", ""),
            "order": order,
            "status": meta.get("status", ""),
            "tags": split_tags(meta.get("tags")),
            "video": meta.get("video", ""),
            "gallery": gallery,
            "body_html": md_to_html(body),
        })
    projects.sort(key=lambda p: (p["order"], p["title"].lower()))
    return projects


def load_writings():
    writings = []
    base = CONTENT / "writings"
    for entry in sorted(base.iterdir()):
        if entry.name.startswith(("_", ".")):
            continue
        if entry.is_file() and entry.suffix == ".md":
            md_path, slug, folder = entry, entry.stem, None
        elif entry.is_dir() and (entry / "post.md").exists():
            md_path, slug, folder = entry / "post.md", entry.name, entry
        else:
            continue
        meta, body = parse_markdown_file(md_path)
        if to_bool(meta.get("draft")):
            continue

        title = require(meta, "title", md_path)
        date_text = require(meta, "date", md_path)
        try:
            date = datetime.date.fromisoformat(date_text)
        except ValueError:
            raise BuildError(f"{md_path}: 'date' must look like 2026-01-31")

        writings.append({
            "slug": slug,
            "dir": folder,
            "title": title,
            "date": date,
            "summary": meta.get("summary", ""),
            "tags": split_tags(meta.get("tags")),
            "body_html": md_to_html(body),
        })
    writings.sort(key=lambda w: w["date"], reverse=True)
    return writings


# --------------------------------------------------------------------------
# HTML helpers
# --------------------------------------------------------------------------

def esc(text):
    return html.escape(str(text), quote=True)


def render(template_name, **ctx):
    """Fill {{ placeholders }} in a template file. A typo raises an error."""
    template = (TEMPLATES / template_name).read_text(encoding="utf-8")

    def fill(match):
        key = match.group(1)
        if key not in ctx:
            raise BuildError(f"templates/{template_name}: unknown placeholder {{{{ {key} }}}}")
        return str(ctx[key])

    return re.sub(r"\{\{\s*(\w+)\s*\}\}", fill, template)


def format_date(date):
    return f"{date.day} {date.strftime('%B %Y')}"


def youtube_id(url):
    match = re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/)|youtu\.be/)([\w-]{6,})", url)
    return match.group(1) if match else None


def status_class(status):
    return "status in-progress" if "progress" in status.lower() else "status"


def pills(project_or_writing, with_status=False, with_date=None):
    items = []
    if with_status and project_or_writing.get("status"):
        status = project_or_writing["status"]
        items.append(f'<li class="{status_class(status)}">{esc(status)}</li>')
    if with_date:
        iso = with_date.isoformat()
        items.append(f'<li class="date"><time datetime="{iso}">{format_date(with_date)}</time></li>')
    for tag in project_or_writing["tags"]:
        items.append(f'<li class="tag">{esc(tag)}</li>')
    if not items:
        return ""
    return '\t\t\t\t\t\t<ul class="pills">' + "".join(items) + "</ul>"


def project_card(project, root):
    url = f"{root}projects/{project['slug']}/"
    image = f"{root}projects/{project['slug']}/{project['image']}"
    status = ""
    if project["status"]:
        status = f'\n\t\t\t\t\t\t\t\t<p><span class="{status_class(project["status"])}">{esc(project["status"])}</span></p>'
    return f"""\t\t\t\t\t\t<div class="col-4 col-6-medium col-12-small">
\t\t\t\t\t\t\t<article class="box style2">
\t\t\t\t\t\t\t\t<a href="{url}" class="image featured" tabindex="-1" aria-hidden="true"><img src="{image}" alt="" loading="lazy" /></a>
\t\t\t\t\t\t\t\t<h3><a href="{url}">{esc(project['title'])}</a></h3>{status}
\t\t\t\t\t\t\t\t<p>{esc(project['summary'])}</p>
\t\t\t\t\t\t\t</article>
\t\t\t\t\t\t</div>"""


# --------------------------------------------------------------------------
# Building pages
# --------------------------------------------------------------------------

NAV_ITEMS = [
    ("profile", "Profile", ""),
    ("projects", "Projects", "projects/"),
    ("writings", "Writings", "writings/"),
    ("contact", "Contact", None),  # None means: the contact section of the current page
]


def build_nav(root, active):
    lines = []
    for key, label, path in NAV_ITEMS:
        href = "#contact" if path is None else root + path
        current = ' class="active" aria-current="page"' if key == active else ""
        lines.append(f'\t\t\t\t\t<li><a href="{href}"{current}>{label}</a></li>')
    return "\n".join(lines)


def build_social(site):
    items = []
    if site.get("linkedin"):
        items.append(f'\t\t\t\t\t\t<li><a href="{esc(site["linkedin"])}" class="icon brands fa-linkedin-in"><span class="label">LinkedIn</span></a></li>')
    if site.get("github"):
        items.append(f'\t\t\t\t\t\t<li><a href="{esc(site["github"])}" class="icon brands fa-github"><span class="label">GitHub</span></a></li>')
    if site.get("email"):
        items.append(f'\t\t\t\t\t\t<li><a href="mailto:{esc(site["email"])}" class="icon solid fa-envelope"><span class="label">Email</span></a></li>')
    return "\n".join(items)


def wrap_page(site, *, title, description, root, active, content):
    return render(
        "base.html",
        title=esc(title),
        description=esc(description),
        root=root,
        nav=build_nav(root, active),
        content=content,
        contact_title=esc(site["contact_title"]),
        contact_text=esc(site["contact_text"]),
        email=esc(site["email"]),
        social=build_social(site),
        year=datetime.date.today().year,
        name=esc(site["name"]),
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_assets(source_dir, dest_dir, skip=("project.md", "post.md")):
    """Copy everything in a content folder (images, files) except the markdown source."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    for item in source_dir.iterdir():
        if item.name in skip or item.name.startswith("."):
            continue
        target = dest_dir / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)


def build_home(site, projects):
    skills = "\n".join(
        f"""\t\t\t\t\t\t\t<div class="col-4 col-6-medium col-12-small">
\t\t\t\t\t\t\t\t<section class="box style1">
\t\t\t\t\t\t\t\t\t<span class="icon featured {esc(s['icon'])}" aria-hidden="true"></span>
\t\t\t\t\t\t\t\t\t<h3>{esc(s['title'])}</h3>
\t\t\t\t\t\t\t\t\t<p>{esc(s['text'])}</p>
\t\t\t\t\t\t\t\t</section>
\t\t\t\t\t\t\t</div>"""
        for s in site.get("skills", [])
    )
    root = "./"
    recent = projects[:3]
    cards = "\n".join(project_card(p, root) for p in recent) or '\t\t\t\t\t\t<p class="empty">Projects will appear here soon.</p>'
    content = render(
        "home.html",
        root=root,
        photo=esc(site["photo"]),
        photo_alt=esc(site["photo_alt"]),
        hero_title=site["hero_title"],   # may contain <strong>, written by the site owner
        hero_text=site["hero_text"],
        skills_title=esc(site["skills_title"]),
        skills_text=esc(site["skills_text"]),
        skills=skills,
        cards=cards,
    )
    title = f"{site['name']} | {site['tagline']}" if site.get("tagline") else site["name"]
    write(ROOT / "index.html", wrap_page(site, title=title, description=site["description"],
                                         root=root, active="profile", content=content))


def build_projects(site, projects):
    root = "../"
    if projects:
        cards = "\n".join(project_card(p, root) for p in projects)
    else:
        cards = '\t\t\t\t\t\t<p class="empty">Projects will appear here soon.</p>'
    content = render("projects.html", cards=cards)
    write(ROOT / "projects" / "index.html",
          wrap_page(site, title=f"Projects | {site['name']}",
                    description="Robotics, automation and engineering projects by " + site["name"] + ".",
                    root=root, active="projects", content=content))

    for i, project in enumerate(projects):
        root = "../../"
        out_dir = ROOT / "projects" / project["slug"]
        copy_assets(project["dir"], out_dir)

        video = ""
        if project["video"]:
            vid = youtube_id(project["video"])
            if vid:
                video = (f'\t\t\t\t\t<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" '
                         f'title="{esc(project["title"])} video" loading="lazy" allowfullscreen '
                         f'referrerpolicy="strict-origin-when-cross-origin"></iframe></div>')
            else:
                video = (f'\t\t\t\t\t<p><a class="button" href="{esc(project["video"])}">Watch the video</a></p>')

        gallery = ""
        if project["gallery"]:
            figures = []
            for n, (name, caption) in enumerate(project["gallery"], start=1):
                alt = "" if caption else f"Picture {n} of {project['title']}"
                cap = f"<figcaption>{esc(caption)}</figcaption>" if caption else ""
                figures.append(f'\t\t\t\t\t\t<figure><img src="{esc(name)}" alt="{esc(alt)}" loading="lazy" />{cap}</figure>')
            gallery = ('\t\t\t\t\t<section class="gallery" aria-label="Pictures">\n'
                       + "\n".join(figures) + "\n\t\t\t\t\t</section>")

        prev_link = next_link = ""
        if i > 0:
            p = projects[i - 1]
            prev_link = f'\t\t\t\t\t\t<a class="prev" href="{root}projects/{p["slug"]}/"><span>Previous project</span>{esc(p["title"])}</a>'
        if i < len(projects) - 1:
            nxt = projects[i + 1]
            next_link = f'\t\t\t\t\t\t<a class="next" href="{root}projects/{nxt["slug"]}/"><span>Next project</span>{esc(nxt["title"])}</a>'
        pager = "\n".join(x for x in (prev_link, f'\t\t\t\t\t\t<a class="all" href="{root}projects/">All projects</a>', next_link) if x)

        content = render(
            "project.html",
            root=root,
            title=esc(project["title"]),
            summary=esc(project["summary"]),
            meta=pills(project, with_status=True),
            video=video,
            body=project["body_html"],
            gallery=gallery,
            pager=pager,
        )
        write(out_dir / "index.html",
              wrap_page(site, title=f"{project['title']} | {site['name']}", description=project["summary"],
                        root=root, active="projects", content=content))


def build_writings(site, writings):
    root = "../"
    if writings:
        entries = []
        for w in writings:
            url = f"{root}writings/{w['slug']}/"
            summary = f"\n\t\t\t\t\t\t<p>{esc(w['summary'])}</p>" if w["summary"] else ""
            entries.append(f"""\t\t\t\t\t<article class="box entry">
\t\t\t\t\t\t<h3><a href="{url}">{esc(w['title'])}</a></h3>
{pills(w, with_date=w['date'])}{summary}
\t\t\t\t\t</article>""")
        listing = "\n".join(entries)
    else:
        listing = ('\t\t\t\t\t<p class="empty">Nothing is published here yet. In the meantime, '
                   f'take a look at my <a href="{root}projects/">projects</a>.</p>')
    content = render("writings.html", entries=listing)
    write(ROOT / "writings" / "index.html",
          wrap_page(site, title=f"Writings | {site['name']}",
                    description="Thoughts, experiments and notes by " + site["name"] + ".",
                    root=root, active="writings", content=content))

    for w in writings:
        root = "../../"
        out_dir = ROOT / "writings" / w["slug"]
        if w["dir"]:
            copy_assets(w["dir"], out_dir)
        pager = f'\t\t\t\t\t\t<a class="all" href="{root}writings/">All writings</a>'
        content = render("writing.html", root=root, title=esc(w["title"]),
                         meta=pills(w, with_date=w["date"]), body=w["body_html"], pager=pager)
        description = w["summary"] or f"{w['title']}, by {site['name']}."
        write(out_dir / "index.html",
              wrap_page(site, title=f"{w['title']} | {site['name']}", description=description,
                        root=root, active="writings", content=content))


def build_404(site):
    root = "/"  # a 404 page can be shown at any depth, so it needs absolute paths
    content = render("404.html", root=root)
    write(ROOT / "404.html",
          wrap_page(site, title=f"Page not found | {site['name']}", description="Page not found.",
                    root=root, active="", content=content))


def clean():
    for name in GENERATED_DIRS:
        shutil.rmtree(ROOT / name, ignore_errors=True)
    for name in GENERATED_FILES:
        (ROOT / name).unlink(missing_ok=True)


def build():
    site = load_site()
    projects = load_projects()
    writings = load_writings()
    clean()
    build_home(site, projects)
    build_projects(site, projects)
    build_writings(site, writings)
    build_404(site)
    (ROOT / ".nojekyll").touch()
    print(f"Built {len(projects)} project(s) and {len(writings)} writing(s).")


def main():
    parser = argparse.ArgumentParser(description="Build the personal website.")
    parser.add_argument("--serve", action="store_true", help="preview the site at http://localhost:8000 after building")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    try:
        build()
    except BuildError as err:
        sys.exit(f"Build failed: {err}")

    if args.serve:
        import functools
        import http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
        with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            print(f"Previewing at http://localhost:{args.port}  (press Ctrl+C to stop)")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print()


if __name__ == "__main__":
    main()
