#!/usr/bin/env python3
"""Build the documentation pages under docs/ from a Reeve checkout.

Usage: python3 tools/build_docs.py PATH_TO_REEVE_CHECKOUT

Reads PATH/docs/**/*.md and PATH/CHANGELOG.md, renders every page into the
site's documentation layout and writes docs/**/index.html, docs/assets/ and
docs/search-index.json, plus sitemap.xml and robots.txt at the site root. Everything under docs/ is generated: edit the Markdown
in the Reeve repository, or the templates and navigation here, and rebuild.
"""

import html
import json
import posixpath
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from markdown_it.token import Token

SITE = Path(__file__).resolve().parent.parent
OUT = SITE / "docs"
TEMPLATES = SITE / "tools" / "templates"
SITE_ORIGIN = "https://reeve-iot.dev"
REPO_URL = "https://github.com/reeve-iot/reeve"
CHANGELOG = "../CHANGELOG.md"
SDK_DOCS_URL = "https://github.com/reeve-iot/reeve-sdk/blob/main/docs"

TECHNICAL = "technical.md"

# The guide and the technical docs have a menu each. The search lists the part of the current page first.
GUIDE_NAV = [
    ("Start here", [
        ("", "Guide home"),
        ("guide/what-is-reeve.md", "What is Reeve?"),
        ("guide/why-reeve.md", "Why Reeve"),
        ("guide/coming-from-home-assistant.md", "Coming from Home Assistant"),
        ("guide/what-you-need.md", "What you need"),
        ("guide/install-docker.md", "Install with Docker"),
        ("guide/install-kubernetes.md", "Install on Kubernetes"),
        ("guide/first-steps.md", "First steps"),
    ]),
    ("Using Reeve", [
        ("guide/devices-and-rooms.md", "Devices and rooms"),
        ("guide/automations.md", "Automations"),
        ("guide/scenes-and-helpers.md", "Scenes and helpers"),
        ("guide/dashboards.md", "Dashboards"),
        ("guide/people-and-access.md", "People and access"),
        ("guide/energy.md", "Energy"),
        ("guide/cameras.md", "Cameras"),
        ("guide/phone-app.md", "Phone app"),
        ("guide/apple-google-alexa.md", "Apple, Google and Alexa"),
    ]),
    ("Running Reeve", [
        ("guide/plugins.md", "Plugins"),
        ("guide/remote-access.md", "Reach it from your phone"),
        ("guide/alerts.md", "Alerts"),
        ("guide/updating.md", "Updating"),
        ("guide/backup.md", "Backup"),
        ("guide/several-machines.md", "Several machines"),
        ("guide/security.md", "Security"),
    ]),
    ("Help", [
        ("guide/troubleshooting.md", "Troubleshooting"),
        ("guide/faq.md", "Questions and answers"),
        ("guide/words.md", "Words used in Reeve"),
    ]),
]

TECHNICAL_NAV = [
    ("Technical docs", [
        (TECHNICAL, "Overview"),
        ("operations/requirements.md", "Requirements in detail"),
        ("reference/requirements.md", "What Reeve does"),
        ("faq.md", "Questions and fixes"),
        (CHANGELOG, "Full changelog"),
    ]),
    ("Operations", [
        ("operations/README.md", "Overview"),
        ("operations/deployment.md", "Deployment"),
        ("operations/configuration.md", "Configuration"),
        ("operations/plugin-pools.md", "Plugin pools"),
        ("operations/managed-configuration.md", "Managed configuration"),
        ("operations/workloads-configuration.md", "Workloads configuration"),
        ("operations/helm-values.md", "Helm chart settings"),
        ("operations/secrets.md", "Secrets"),
        ("operations/running-multiple-replicas.md", "Running multiple replicas"),
        ("operations/upgrading.md", "Upgrading"),
        ("operations/backup-and-restore.md", "Backup and restore"),
        ("operations/observability.md", "Observability"),
        ("operations/troubleshooting.md", "Troubleshooting"),
    ]),
    ("Architecture", [
        ("architecture/README.md", "Overview"),
        ("architecture/device-model.md", "Device model"),
        ("architecture/device-drivers.md", "Device drivers"),
        ("architecture/data.md", "Data"),
        ("architecture/automation.md", "Automation"),
        ("architecture/plugins.md", "Plugins"),
        ("architecture/integrations.md", "Integrations"),
        ("architecture/workloads.md", "Workloads"),
        ("architecture/applications.md", "Applications"),
        ("architecture/clients.md", "Clients"),
        ("architecture/cluster.md", "Cluster"),
        ("architecture/camera-media.md", "Camera media"),
        ("architecture/camera-webrtc-signalling.md", "Camera WebRTC signalling"),
        ("architecture/baby-monitor.md", "Baby monitor"),
        ("architecture/constraints.md", "Constraints"),
        ("architecture/glossary.md", "Glossary"),
    ]),
    ("Security", [
        ("architecture/security/authentication.md", "Authentication"),
        ("architecture/security/authorization.md", "Authorization"),
        ("architecture/security/network-egress.md", "Network egress"),
        ("architecture/security/plugin-trust.md", "Plugin trust"),
        ("architecture/security/secrets-and-audit.md", "Secrets and audit"),
        ("architecture/security/known-limitations.md", "Security boundaries"),
    ]),
    ("Reference", [
        ("reference/README.md", "Overview"),
        ("reference/devices.md", "Devices"),
        ("reference/helpers.md", "Helpers"),
        ("reference/automation-and-workflows.md", "Automation and workflows"),
        ("reference/expressions.md", "Expressions"),
        ("reference/blueprints.md", "Blueprints"),
        ("reference/alerts.md", "Alerts"),
        ("reference/repairs.md", "Repairs"),
        ("reference/custom-widgets.md", "Custom widgets"),
        ("reference/utility-resources.md", "Utility resources"),
        ("reference/plugins.md", "Plugins"),
        ("reference/plugin-installs.md", "Installing plugins"),
        ("reference/plugin-distribution.md", "Plugin distribution"),
        ("reference/integrations.md", "Integrations"),
        ("reference/discovery.md", "Discovery"),
        ("reference/esphome.md", "ESPHome"),
        ("reference/cast-plugin.md", "Cast"),
        ("reference/adapter-microservice-pattern.md", "Adapter microservices"),
        ("reference/workloads.md", "Workloads"),
        ("reference/baby-monitor.md", "Baby monitor"),
        ("reference/mobile.md", "Mobile app"),
        ("reference/observability.md", "Observability"),
        ("reference/signalr.md", "Real-time hub"),
    ]),
    ("Sidecars", [
        ("reference/matter-bridge.md", "Matter bridge"),
        ("operations/matter-bridge.md", "Running the Matter bridge"),
        ("reference/matter-controller.md", "Matter controller"),
        ("reference/matter-vendor-clusters.md", "Matter vendor clusters"),
        ("reference/media-plane.md", "Media plane"),
        ("operations/media-plane.md", "Running the media plane"),
    ]),
    ("Development", [
        ("development/README.md", "Overview"),
        ("development/getting-started.md", "Getting started"),
        ("development/plugin-contribution-kit.md", "Contribution kit"),
        ("development/plugin-authoring.md", "Plugin authoring"),
        (f"{SDK_DOCS_URL}/plugin-dev-cli.md", "Plugin development CLI"),
        (f"{SDK_DOCS_URL}/plugin-testkit.md", "Plugin test kit"),
        ("development/backend-projects.md", "Backend projects"),
        ("development/frontend.md", "Frontend"),
        ("development/mobile.md", "Mobile"),
        ("development/design-tokens.md", "Design tokens"),
        ("development/client-value-flows.md", "Client value flows"),
        ("development/json-source-generation.md", "JSON source generation"),
        ("development/flow-end-hook.md", "Flow end hook"),
        ("development/e2e-testing.md", "End-to-end tests"),
        ("development/image-builds.md", "Image builds"),
    ]),
]
NAV = GUIDE_NAV + TECHNICAL_NAV

# Old addresses under docs/, and the page that each one leads to.
MOVED = {"reference/when-to-choose": "guide/why-reeve.md"}

# The architecture decision records are a development artifact: the site publishes none of them and
# mentions none. A link to one is dropped with the punctuation around it (see strip_internal_links); the
# sentences a dropped link would leave broken are rewritten here. Each source text must match exactly, so
# a reworded page is reported instead of silently publishing the reference.
INTERNAL_DIRS = ("adr/",)
SOURCE_EDITS = {
    CHANGELOG: [
        ("docs/operations/running-multiple-replicas.md#the-state-feed-of-a-plugin-with-one-copy",
         "docs/operations/running-multiple-replicas.md#the-state-feed-of-a-pooled-plugin"),
        ("docs/architecture/plugins.md#a-pooled-instances-drain-state",
         "docs/architecture/plugins.md#a-graceful-stop-moves-the-instances"),
        ("docs/architecture/plugins.md#the-backend-arms-a-pooled-trigger-in-a-type-scope",
         "docs/architecture/plugins.md#a-type-scope-is-the-pools-home-of-code-that-is-not-an-instance"),
        ("docs/architecture/plugins.md#a-reload-judges-its-target-before-it-stops-the-running-instance",
         "docs/architecture/plugins.md#a-reload-runs-in-the-pool"),
        ("docs/operations/configuration.md#authenticating-requests-between-replicas",
         "docs/operations/running-multiple-replicas.md#requests-between-replicas"),
    ],
}
MARK = ""
BLOCK = re.compile(r"<(p|li|td|th)\b[^>]*>((?:(?!<(?:p|li|td|th)\b).)*?)</\1>\n?", re.S)
LIST_ITEM_HEAD = re.compile(r"<li>((?:(?!<(?:p|li|ul|ol)\b).)*?)(?=<(?:ul|ol)\b)", re.S)
INTERNAL_MENTION = re.compile(r"\bADRs?\b|\bADR[-\s]?\d|\bdecision\s+records?\b|/adr\b|\b\d{4}-[a-z0-9-]+\.md\b", re.I)

# Words the guide does not use. Bold text and code are not checked: they hold labels and names from the screen.
GUIDE_JARGON = re.compile(
    r"\b(orleans|silos?|grains?|activations?|fenced|fencing|epochs?|leases?|signalr|websockets?|grpc|rbac|workloads?|sidecars?"
    r"|egress|idempotent|reconcil\w+|ephemeral|stateless|digests?|preflight|manifests?|appsettings|endpoints?)\b|\.NET\b", re.I)

GROUP_LABEL ='font-family: \'JetBrains Mono\', ui-monospace, monospace; font-size: 11px; font-weight: 500; letter-spacing: 0.14em; text-transform: uppercase; color: #7A5C2E'
LINK = "padding: 7px 12px; color: #475569"
LINK_ACTIVE = "padding: 7px 12px; background: #1B4332; border-radius: 6px; color: #F8F4ED; font-weight: 600"


def slugify(text):
    """GitHub's heading id, so links written against GitHub keep working."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def plain_text(inline):
    """The visible text of an inline token, as GitHub derives heading ids and as titles need it."""
    parts = []
    for child in inline.children or []:
        if child.type in ("text", "code_inline"):
            parts.append(child.content)
        elif child.type in ("softbreak", "hardbreak"):
            parts.append(" ")
    return "".join(parts)


def search_words(body):
    """The words of a guide page, each once, so that a reader finds a page by a word that is in none of its headings."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", body)).lower()
    return " ".join(sorted(set(re.findall(r"[^\W\d_][\w-]{2,}", text))))


def prose_text(body):
    body = re.sub(r"<(strong|code|pre)\b.*?</\1>", " ", body, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", body))


def strip_internal_links(body):
    """Drop the marked links to internal pages with the words that only introduce them.

    A link in a list or a parenthesis goes with its separator; a sentence or clause that exists to name
    the record ("The decision is ...", "See ...", "**Decision.** ...") goes whole. Returns the cleaned body
    and, for review, (before, after) for every block that held a mark. A block left with nothing but a
    mark, or that starts with one (a list entry naming the record), is removed.
    """
    m = MARK
    changes = []
    # A clause ends at a full stop or semicolon followed by a space; dots inside file names and URLs are
    # not followed by one.
    clause = r"(?:[^.;<]|<[^>]*>|[.;](?!\s))*?"

    def clean(text):
        text = re.sub(m + r"(?:\s*(?:,|;|,?\s*and)\s*" + m + ")+", m, text)
        text = re.sub(r"\s*\(\s*" + m + r"\s*\)", "", text)
        text = re.sub(r"\(\s*" + m + r"\s*[,;]\s*", "(", text)
        text = re.sub(r"\s*[,;]\s*(?:and\s+)?" + m + r"(?=\s*\))", "", text)
        text = re.sub(r",?\s+and\s+(?:the\s+)?" + m, "", text)
        text = re.sub(r"\s*<strong>Decisions?[.:]</strong>\s*" + m + r"\.?", "", text)
        text = re.sub(r"\s*\bDecisions?[.:]\s*" + m + r"\.?", "", text)
        text = re.sub(r"\bSee " + m + r"\s+and\s+", "See ", text)
        # "...; the decision is M." keeps the sentence before the semicolon.
        text = re.sub(r";\s" + clause + m + clause + r"(?=\.(?:\s|$))", "", text)
        # "The decision is M; the rest." keeps the rest, capitalised.
        text = re.sub(r"(^|(?<=[.]\s))" + clause + m + clause + r";\s+(\w)",
                      lambda x: x.group(1) + x.group(2).upper(), text)
        # A whole sentence that names the record.
        text = re.sub(r"(?:^|(?<=[.])\s+)" + clause + m + clause + r"(?:\.(?=\s|$)|$)", "", text)
        return text.strip(" ") if text.strip() else text

    def visible(text):
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()

    def block(match):
        tag, inner = match.group(1), match.group(2)
        if m not in inner:
            return match.group(0)
        cleaned = clean(inner)
        after = visible(cleaned)
        before = visible(inner).replace(m, "[ADR]")
        if after.startswith(m) or re.fullmatch(r"\w+:\s*" + m + r"\W*", after) or not after.replace(m, "").strip(" .,;:"):
            changes.append((before, None))
            return ""
        changes.append((before, after))
        return match.group(0).replace(inner, cleaned, 1)

    def list_item_head(match):
        # The text of a list item before its nested list; the item stays because the list does.
        inner = match.group(1)
        if m not in inner:
            return match.group(0)
        cleaned = clean(inner)
        changes.append((visible(inner).replace(m, "[ADR]"), visible(cleaned)))
        return "<li>" + cleaned

    body = BLOCK.sub(block, body)
    body = LIST_ITEM_HEAD.sub(list_item_head, body)
    body = re.sub(r"<li>\s*</li>\n?", "", body)
    body = re.sub(r"<(ul|ol)>\s*</\1>\n?", "", body)
    return body, changes


def make_parser():
    # CommonMark plus GitHub's tables and strikethrough. Raw HTML stays text: the docs hold none.
    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    md.add_render_rule("table_open", lambda self, tokens, idx, options, env: '<div class="table-wrap"><table>\n')
    md.add_render_rule("table_close", lambda self, tokens, idx, options, env: "</table></div>\n")
    return md


def out_dir_for(key):
    if key in ("", "README.md"):
        return ""
    if key == CHANGELOG:
        return "changelog"
    if key.endswith("README.md"):
        return key[: -len("README.md")].rstrip("/")
    return key[: -len(".md")]


def url_from(from_dir, to_dir, fragment=""):
    """Relative URL from the page in docs/<from_dir>/ to docs/<to_dir>/."""
    rel = posixpath.relpath(posixpath.join("/docs", to_dir), posixpath.join("/docs", from_dir))
    url = "./" if rel == "." else rel + "/"
    return url + (("#" + fragment) if fragment else "")


def canonical_url(page_dir):
    """Absolute URL of the documentation page in docs/<page_dir>/."""
    return f"{SITE_ORIGIN}/docs/" + (page_dir + "/" if page_dir else "")


def moved_page(key):
    """The page left at an old address. It leads to the page of `key`."""
    url = f"/docs/{out_dir_for(key)}/"
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>Moved · Reeve</title>\n'
            f'<meta http-equiv="refresh" content="0; url={url}">\n<link rel="canonical" href="{SITE_ORIGIN}{url}">\n'
            f'</head>\n<body><p>This page moved to <a href="{url}">{url}</a>.</p></body>\n</html>\n')


def is_guide(key):
    return key in ("", "README.md") or key.startswith("guide/")


def is_external(key):
    return key.startswith("https://")


def root_from(page_dir):
    depth = 1 + (len(page_dir.split("/")) if page_dir else 0)
    return "../" * depth


class Site:
    def __init__(self, repo):
        self.repo = repo
        self.docs = repo / "docs"
        self.md = make_parser()
        self.pages = {}
        for path in sorted(self.docs.rglob("*.md")):
            key = path.relative_to(self.docs).as_posix()
            if key != "README.md" and not key.startswith(INTERNAL_DIRS):
                self.pages[key] = path
        self.pages[CHANGELOG] = repo / "CHANGELOG.md"
        self.nav_keys = {k for _, items in NAV for k, _ in items if not is_external(k)}
        self.group_of = {k: g for g, items in NAV for k, _ in items if not is_external(k)}
        self.ids = {}
        self.links = []
        self.problems = []
        self.stripped = []

    def navigation_problems(self):
        problems = [f"navigation names a page that does not exist: {key}"
                    for key in sorted(self.nav_keys - set(self.pages) - {"", TECHNICAL})]
        problems += [f"page is in the navigation of the other part: {k}"
                     for nav, guide in ((GUIDE_NAV, True), (TECHNICAL_NAV, False))
                     for _, items in nav for k, _ in items if not is_external(k) and is_guide(k) != guide]
        problems += [f"page is in no navigation group: {key}" for key in sorted(set(self.pages) - self.nav_keys)]
        return problems

    def nav_key_for(self, key):
        if key in self.nav_keys:
            return key
        parent = posixpath.join(posixpath.dirname(key), "README.md")
        return parent if parent in self.nav_keys else None

    def render_nav(self, key):
        page_dir = out_dir_for(key)
        active = self.nav_key_for(key) if key else ""
        active_group = self.group_of.get(active)
        guide = is_guide(key)
        menu = "Guide" if guide else "Technical docs"
        parts = [f'<nav aria-label="{menu}" class="docs-nav" style="flex: 1 1 220px; max-width: 270px; min-width: 0; padding: 36px 0 48px; font-size: 14px">',
                 '<details class="docs-menu" open><summary>' + menu + " menu</summary>"]
        for group, items in GUIDE_NAV if guide else TECHNICAL_NAV:
            is_open = " open" if guide or group == active_group else ""
            parts.append(f'<details class="docs-group"{is_open}><summary style="{GROUP_LABEL}">{group}</summary>')
            parts.append('<div style="margin-top: 8px; display: flex; flex-direction: column">')
            for item_key, label in items:
                if is_external(item_key):
                    parts.append(f'<a href="{html.escape(item_key, quote=True)}" style="{LINK}">{html.escape(label)}</a>')
                    continue
                href = url_from(page_dir, out_dir_for(item_key))
                if item_key == active:
                    parts.append(f'<a href="{href}" aria-current="page" style="{LINK_ACTIVE}">{html.escape(label)}</a>')
                else:
                    parts.append(f'<a href="{href}" style="{LINK}">{html.escape(label)}</a>')
            parts.append("</div></details>")
        other, label = (TECHNICAL, "Technical docs") if guide else ("", "Guide")
        parts.append(f'<a class="docs-switch" href="{url_from(page_dir, out_dir_for(other))}">Go to: {label}</a>')
        parts.append("</details></nav>")
        return "\n".join(parts)

    def repo_path_of(self, key, href):
        """The repository path a relative link in a Markdown file points at, or None for other links."""
        if not href or href.startswith(("#", "mailto:")) or urlsplit(href).scheme:
            return None
        source = "CHANGELOG.md" if key == CHANGELOG else "docs/" + key
        return posixpath.normpath(posixpath.join(posixpath.dirname(source), unquote(urlsplit(href).path)))

    def is_internal(self, key, href):
        """Whether the link points at an unpublished record: a relative link into docs/adr/, or an absolute
        link whose path runs through a docs/adr directory (a sentence citing another repository's record)."""
        parts = urlsplit(href or "")
        if parts.scheme:
            return any(re.search(rf"/docs/{re.escape(d.rstrip('/'))}(/|$)", parts.path) for d in INTERNAL_DIRS)
        path = self.repo_path_of(key, href)
        return path is not None and path.startswith(tuple("docs/" + d.rstrip("/") for d in INTERNAL_DIRS))

    def rewrite_href(self, key, href):
        """Map a link written in a Markdown file to its URL on the site."""
        repo_path = self.repo_path_of(key, href)
        if repo_path is None:
            return href
        parts = urlsplit(href)
        fragment = unquote(parts.fragment)
        suffix = ("#" + parts.fragment) if parts.fragment else ""
        page_dir = out_dir_for(key)
        if repo_path.startswith("../"):
            self.problems.append(f"{key}: link leaves the repository: {href}")
            return href
        target_key = None
        if repo_path == "CHANGELOG.md":
            target_key = CHANGELOG
        elif repo_path in ("docs", "docs/README.md"):
            target_key = ""
        elif repo_path.startswith("docs/"):
            rel = repo_path[len("docs/"):]
            if rel in self.pages:
                target_key = rel
            elif posixpath.join(rel, "README.md") in self.pages:
                target_key = posixpath.join(rel, "README.md")
            elif rel.startswith("assets/"):
                return posixpath.relpath(posixpath.join("/docs", rel), posixpath.join("/docs", page_dir)) + suffix
        if target_key is None:
            if not (self.repo / repo_path).exists():
                self.problems.append(f"{key}: link to a missing file: {href}")
            kind = "tree" if (self.repo / repo_path).is_dir() else "blob"
            return f"{REPO_URL}/{kind}/main/{repo_path}{suffix}"
        self.links.append((key, target_key, fragment, href))
        return url_from(page_dir, out_dir_for(target_key), parts.fragment)

    def render_markdown(self, key, text):
        env = {}
        tokens = self.md.parse(text, env)
        seen = {}
        title, description, headings = None, None, []
        for i, token in enumerate(tokens):
            if token.type == "heading_open":
                words = plain_text(tokens[i + 1]).strip()
                slug = slugify(words)
                count = seen.get(slug, 0)
                seen[slug] = count + 1
                anchor = slug if count == 0 else f"{slug}-{count}"
                token.attrSet("id", anchor)
                if token.tag == "h1" and title is None:
                    title = words
                elif token.tag in ("h2", "h3"):
                    headings.append((words, anchor))
            elif token.type == "inline":
                children, skip = [], 0
                for child in token.children or []:
                    if skip:
                        skip += {"link_open": 1, "link_close": -1}.get(child.type, 0)
                        if skip == 0:
                            children.append(Token("text", "", 0, content=MARK))
                        continue
                    if child.type == "link_open" and self.is_internal(key, child.attrGet("href")):
                        skip = 1
                        continue
                    if child.type == "link_open":
                        child.attrSet("href", self.rewrite_href(key, child.attrGet("href")))
                    elif child.type == "image":
                        child.attrSet("src", self.rewrite_href(key, child.attrGet("src")))
                    children.append(child)
                token.children = children
        self.ids[key] = {t.attrGet("id") for t in tokens if t.type == "heading_open"}
        body = self.md.renderer.render(tokens, self.md.options, env)
        if MARK in body:
            body, changes = strip_internal_links(body)
            self.stripped.extend((key, before, after) for before, after in changes)
            if MARK in body:
                self.problems.append(f"{key}: a link to an internal page is left in a sentence; add a SOURCE_EDITS entry")
                body = body.replace(MARK, "")
        first = re.search(r"</h1>\s*<p>(.*?)</p>", body, re.S)
        if first:
            description = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", first.group(1)))).strip()
        return title or posixpath.basename(key), (description or "")[:200], body, headings

    def sitemap_xml(self):
        """sitemap.xml: the home page, the highlights page, the privacy policy and every documentation page, in a fixed order and without dates."""
        urls = [SITE_ORIGIN + "/", SITE_ORIGIN + "/changelog/", SITE_ORIGIN + "/privacy/", canonical_url(""), canonical_url(out_dir_for(TECHNICAL))]
        urls += sorted(canonical_url(out_dir_for(key)) for key in self.pages)
        entries = "".join(f"  <url><loc>{html.escape(url)}</loc></url>\n" for url in dict.fromkeys(urls))
        return ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + entries + "</urlset>\n")

    def write_page(self, key, title, description, main):
        page_dir = out_dir_for(key)
        template = (TEMPLATES / "page.html").read_text(encoding="utf-8")
        page = (template.replace("{{title}}", html.escape(title))
                .replace("{{description}}", html.escape(description, quote=True))
                .replace("{{canonical}}", html.escape(canonical_url(page_dir), quote=True))
                .replace("{{nav}}", self.render_nav(key))
                .replace("{{part}}", "guide" if is_guide(key) else "technical")
                .replace("{{part_name}}", "Guide" if is_guide(key) else "Technical docs")
                .replace("{{guide}}", url_from(page_dir, ""))
                .replace("{{technical}}", url_from(page_dir, out_dir_for(TECHNICAL)))
                .replace("{{guide_current}}", ' aria-current="true"' if is_guide(key) else "")
                .replace("{{technical_current}}", "" if is_guide(key) else ' aria-current="true"')
                .replace("{{main}}", main)
                .replace("{{root}}", root_from(page_dir)))
        if INTERNAL_MENTION.search(page):
            self.problems.append(f"{key or 'landing'}: the page still mentions an internal page: "
                                 + ", ".join(sorted(set(INTERNAL_MENTION.findall(page)))))
        if is_guide(key):
            words = sorted({w.lower() for w in GUIDE_JARGON.findall(prose_text(main))})
            if words:
                self.problems.append(f"{key or 'landing'}: a word the guide does not use: {', '.join(words)}")
        target = OUT / page_dir / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")

    def write_landing(self, key, name, title, description):
        """A hand-written start page; {{page:<file>.md}} in it becomes the link to that page."""
        landing = (TEMPLATES / name).read_text(encoding="utf-8")

        def landing_link(match):
            target_key = match.group(1)
            self.links.append((key, target_key, "", target_key))
            return url_from(out_dir_for(key), out_dir_for(target_key))

        landing = re.sub(r"\{\{page:([^}]*)\}\}", landing_link, landing)
        self.ids[key] = set(re.findall(r'\bid="([^"]+)"', landing))
        self.write_page(key, title, description, landing)

    def build(self):
        if OUT.exists():
            shutil.rmtree(OUT)
        OUT.mkdir()
        if (self.docs / "assets").exists():
            shutil.copytree(self.docs / "assets", OUT / "assets")
        index = []
        self.problems.extend(self.navigation_problems())
        for key, path in self.pages.items():
            text = path.read_text(encoding="utf-8")
            for old, new in SOURCE_EDITS.get(key, []):
                if old in text:
                    text = text.replace(old, new)
                else:
                    self.problems.append(f"{key}: SOURCE_EDITS text not found, the page changed: {old[:60]!r}")
            title, description, body, headings = self.render_markdown(key, text)
            group = self.group_of.get(self.nav_key_for(key) or "", "Docs")
            part = "Guide" if is_guide(key) else "Technical docs"
            trail = part if group == part else f"{part} / {group}"
            crumb = f'<p class="docs-crumb">{html.escape(trail)}</p>'
            if not is_guide(key):
                crumb += (f'\n<p class="docs-note">This page goes into technical detail. '
                          f'To set up and use Reeve at home, read the <a href="{url_from(out_dir_for(key), "")}">guide</a>.</p>')
            main = f'{crumb}\n<article class="doc">\n{body}</article>'
            self.write_page(key, f"{title} · Reeve {part.lower()}", description, main)
            page_dir = out_dir_for(key)
            index.append({"t": title, "g": trail, "p": "guide" if is_guide(key) else "technical", "u": "docs/" + (page_dir + "/" if page_dir else ""),
                          "h": [[words, anchor] for words, anchor in headings]})
            if is_guide(key):
                index[-1]["w"] = search_words(body)

        for key, name, title, description in (
                ("", "landing.html", "Reeve guide", "Install Reeve, connect your devices and keep your home running."),
                (TECHNICAL, "technical.html", "Reeve technical docs",
                 "Every setting, how Reeve is built, and how to write a plugin or change the code.")):
            self.write_landing(key, name, title, description)
        index.insert(0, {"t": "Technical docs", "g": "Technical docs", "p": "technical", "u": "docs/technical/", "h": []})
        index.insert(0, {"t": "Guide", "g": "Guide", "p": "guide", "u": "docs/", "h": []})
        for old, key in MOVED.items():
            self.links.append(("MOVED", key, "", old))
            target = OUT / old / "index.html"
            target.parent.mkdir(parents=True)
            target.write_text(moved_page(key), encoding="utf-8")
        (OUT / "search-index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        (SITE / "sitemap.xml").write_text(self.sitemap_xml(), encoding="utf-8")
        (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_ORIGIN}/sitemap.xml\n", encoding="utf-8")

        for key, target_key, fragment, href in self.links:
            if target_key not in self.ids:
                self.problems.append(f"{key or 'landing'}: link to a page that does not exist: {href}")
            elif fragment and fragment not in self.ids[target_key]:
                self.problems.append(f"{key or 'landing'}: link to a missing heading: {href}")
        return len(self.pages) + 2


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    site = Site(Path(sys.argv[1]).resolve())
    count = site.build()
    print(f"wrote {count} pages to {OUT.relative_to(SITE)}/")
    for problem in site.problems:
        print("error:", problem)
    if site.problems:
        sys.exit(f"{len(site.problems)} problem(s); the site is not fit to publish")


if __name__ == "__main__":
    main()
