"""Unit tests for the documentation generator. Run: python3 -m unittest discover -s tools"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_docs import GUIDE_JARGON, GUIDE_NAV, INTERNAL_MENTION, NAV, SDK_DOCS_URL, SITE_ORIGIN, Site, canonical_url, moved_page, prose_text, search_words  # noqa: E402

ADR_URL = "https://github.com/reeve-iot/reeve-workloads/blob/main/docs/adr/0016-an-example-record.md"


class IsInternalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.site = Site(Path(self.tmp.name))

    def test_relative_adr_link_is_internal(self):
        self.assertTrue(self.site.is_internal("architecture/workloads.md", "../adr/0016-x.md"))

    def test_absolute_link_into_another_repos_adr_is_internal(self):
        self.assertTrue(self.site.is_internal("architecture/workloads.md", ADR_URL))

    def test_absolute_adr_link_with_fragment_is_internal(self):
        self.assertTrue(self.site.is_internal("architecture/workloads.md", ADR_URL + "#decision"))

    def test_absolute_link_to_a_non_adr_doc_is_not_internal(self):
        href = "https://github.com/reeve-iot/reeve-workloads/blob/main/docs/architecture/overview.md"
        self.assertFalse(self.site.is_internal("architecture/workloads.md", href))

    def test_absolute_link_with_adr_only_in_the_query_is_not_internal(self):
        self.assertFalse(self.site.is_internal("architecture/workloads.md", "https://example.org/page?from=/docs/adr/x"))

    def test_absolute_link_to_the_adr_directory_itself_is_internal(self):
        self.assertTrue(self.site.is_internal("architecture/workloads.md", "https://h/-/tree/main/docs/adr"))
        self.assertTrue(self.site.is_internal("architecture/workloads.md", "https://h/-/tree/main/docs/adr#x"))

    def test_absolute_link_to_a_similarly_named_directory_is_not_internal(self):
        self.assertFalse(self.site.is_internal("architecture/workloads.md", "https://h/-/blob/main/docs/adrs/x.md"))

    def test_empty_and_fragment_links_are_not_internal(self):
        self.assertFalse(self.site.is_internal("architecture/workloads.md", None))
        self.assertFalse(self.site.is_internal("architecture/workloads.md", ""))
        self.assertFalse(self.site.is_internal("architecture/workloads.md", "#decision"))

    def test_relative_link_to_a_non_adr_doc_is_not_internal(self):
        self.assertFalse(self.site.is_internal("architecture/workloads.md", "overview.md"))


class RenderTest(unittest.TestCase):
    def test_a_sentence_citing_another_repos_adr_by_url_is_stripped_whole(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Site(Path(tmp))
            text = f"# Workloads\n\nIntro.\n\nThe decision is the library's [ADR 0016]({ADR_URL}).\n"
            _, _, body, _ = site.render_markdown("architecture/workloads.md", text)
        self.assertNotIn("ADR", body)
        self.assertNotIn("/adr/", body)
        self.assertEqual(site.problems, [])


class NavigationTest(unittest.TestCase):
    def test_a_page_missing_from_the_navigation_is_reported_even_beside_a_readme(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Site(Path(tmp))
            site.pages = {"operations/README.md": None, "operations/new-page.md": None}
            site.nav_keys = {"operations/README.md"}
            self.assertEqual(site.navigation_problems(), ["page is in no navigation group: operations/new-page.md"])

    def test_a_navigation_entry_without_a_page_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Site(Path(tmp))
            site.pages = {}
            site.nav_keys = {"operations/gone.md"}
            self.assertEqual(site.navigation_problems(), ["navigation names a page that does not exist: operations/gone.md"])

    def test_the_overview_the_changelog_and_a_folder_readme_listed_in_the_navigation_are_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Site(Path(tmp))
            site.pages = {"../CHANGELOG.md": None, "operations/README.md": None, "operations/deployment.md": None}
            site.nav_keys = {"", "../CHANGELOG.md", "operations/README.md", "operations/deployment.md"}
            self.assertEqual(site.navigation_problems(), [])


class PartsTest(unittest.TestCase):
    def nav(self, key):
        with tempfile.TemporaryDirectory() as tmp:
            return Site(Path(tmp)).render_nav(key)

    def test_a_guide_page_shows_the_menu_of_the_guide_and_one_link_to_the_technical_docs(self):
        nav = self.nav("guide/backup.md")
        self.assertIn(">Install with Docker</a>", nav)
        self.assertNotIn(">Cluster</a>", nav)
        self.assertEqual(nav.count('href="../../technical/"'), 1)

    def test_a_technical_page_shows_the_technical_menu_and_one_link_to_the_guide(self):
        nav = self.nav("architecture/cluster.md")
        self.assertIn(">Deployment</a>", nav)
        self.assertNotIn(">Install with Docker</a>", nav)
        self.assertEqual(nav.count('href="../../"'), 1)

    def test_the_navigation_holds_every_page_in_its_own_part(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Site(Path(tmp))
            site.pages = {key: None for _, items in NAV for key, _ in items if not key.startswith("https://")}
            self.assertEqual(site.navigation_problems(), [])
        self.assertTrue(all(key == "" or key.startswith("guide/") for _, items in GUIDE_NAV for key, _ in items))

    def test_words_the_guide_does_not_use_are_caught_and_others_are_not(self):
        for text in ("Every replica is a silo", "an Orleans cluster", "a workload", "the .NET runtime", "HTTP endpoints"):
            with self.subTest(text=text):
                self.assertIsNotNone(GUIDE_JARGON.search(text))
        for text in ("a second copy of Reeve", "the plugin container", "please release the lock", "patch the wall"):
            with self.subTest(text=text):
                self.assertIsNone(GUIDE_JARGON.search(text))


class ProseTextTest(unittest.TestCase):
    def test_search_words_hold_each_word_of_the_page_once_with_labels_and_code(self):
        self.assertEqual(search_words("<p>Backup, a <strong>backup</strong> of <code>.env</code> &amp; 14 days</p>"), "backup days env")

    def test_labels_and_code_are_left_out_and_the_rest_is_kept(self):
        self.assertEqual(prose_text("<p>Open <strong>Network egress</strong> or <code>epoch</code> &amp; read</p>").split(),
                         ["Open", "or", "&", "read"])


class ExternalNavigationEntryTest(unittest.TestCase):
    def site(self, tmp):
        return Site(Path(tmp))

    def test_an_external_entry_is_rendered_as_a_link_to_its_address_on_every_technical_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = self.site(tmp)
            for key in ("technical.md", "faq.md", "operations/deployment.md"):
                with self.subTest(key=key):
                    nav = site.render_nav(key)
                    self.assertIn(f'<a href="{SDK_DOCS_URL}/plugin-dev-cli.md"', nav)
                    self.assertIn(">Plugin development CLI</a>", nav)
                    self.assertIn(f'<a href="{SDK_DOCS_URL}/plugin-testkit.md"', nav)

    def test_an_external_entry_is_never_the_current_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            nav = self.site(tmp).render_nav("development/plugin-authoring.md")
        self.assertEqual(nav.count('aria-current="page"'), 1)
        self.assertNotIn("plugin-dev-cli.md\" aria-current", nav)

    def test_an_external_entry_is_not_reported_as_a_page_that_does_not_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = self.site(tmp)
            site.pages = {key: None for _, items in NAV for key, _ in items if not key.startswith("https://")}
            self.assertEqual(site.navigation_problems(), [])

    def test_an_external_entry_is_not_a_page_of_the_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = self.site(tmp)
            self.assertFalse(any(key.startswith("https://") for key in site.nav_keys))
            self.assertIsNone(site.nav_key_for(f"{SDK_DOCS_URL}/plugin-testkit.md"))


class SitemapTest(unittest.TestCase):
    def sitemap(self, keys):
        with tempfile.TemporaryDirectory() as tmp:
            site = Site(Path(tmp))
            site.pages = {key: None for key in keys}
            return site.sitemap_xml()

    def test_lists_the_home_page_the_highlights_page_the_landing_page_and_every_page_as_a_directory_url(self):
        xml = self.sitemap(["operations/README.md", "operations/deployment.md", "../CHANGELOG.md"])
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertEqual(locs, [
            f"{SITE_ORIGIN}/",
            f"{SITE_ORIGIN}/changelog/",
            f"{SITE_ORIGIN}/privacy/",
            f"{SITE_ORIGIN}/docs/",
            f"{SITE_ORIGIN}/docs/technical/",
            f"{SITE_ORIGIN}/docs/changelog/",
            f"{SITE_ORIGIN}/docs/operations/",
            f"{SITE_ORIGIN}/docs/operations/deployment/",
        ])

    def test_is_a_sitemaps_org_urlset_without_dates(self):
        xml = self.sitemap(["faq.md"])
        self.assertTrue(xml.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'))
        self.assertNotIn("lastmod", xml)

    def test_is_the_same_whatever_the_page_order(self):
        self.assertEqual(self.sitemap(["faq.md", "operations/deployment.md"]),
                         self.sitemap(["operations/deployment.md", "faq.md"]))

    def test_the_canonical_url_of_the_landing_page_is_the_docs_directory(self):
        self.assertEqual(canonical_url(""), f"{SITE_ORIGIN}/docs/")
        self.assertEqual(canonical_url("faq"), f"{SITE_ORIGIN}/docs/faq/")


class MovedPageTest(unittest.TestCase):
    def test_an_old_address_leads_to_the_new_one(self):
        page = moved_page("guide/why-reeve.md")
        self.assertIn('<meta http-equiv="refresh" content="0; url=/docs/guide/why-reeve/">', page)
        self.assertIn(f'<link rel="canonical" href="{SITE_ORIGIN}/docs/guide/why-reeve/">', page)
        self.assertIn('<a href="/docs/guide/why-reeve/">', page)


class InternalMentionTest(unittest.TestCase):
    def test_every_spelling_of_a_decision_record_is_caught(self):
        for text in ("an ADR", "two ADRs", "ADR 0012", "ADR0012", "ADR-0012", "the Decision Record",
                     "decision records", "decision\nrecords", "a decision\n  record", "ADR\n12", "see docs/adr", "docs/adr/README.md", "0012-plugins-are-drivers.md"):
            with self.subTest(text=text):
                self.assertIsNotNone(INTERNAL_MENTION.search(text))

    def test_ordinary_words_are_not_caught(self):
        for text in ("the address", "a padre", "the decision recorded", "adrenaline", "release 2026-11 notes"):
            with self.subTest(text=text):
                self.assertIsNone(INTERNAL_MENTION.search(text))


if __name__ == "__main__":
    unittest.main()
