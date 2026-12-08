import unittest
from pathlib import Path
from urllib.parse import urljoin


ROOT = Path(__file__).parents[1]


class PagesWorkflowTests(unittest.TestCase):
    def test_static_data_url_resolves_under_repository_subpath(self) -> None:
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<base href="./">', page)
        self.assertIn('new URL("data/offers.json", document.baseURI)', page)
        self.assertEqual(
            urljoin("https://ice-a.github.io/loveandone/", "data/offers.json"),
            "https://ice-a.github.io/loveandone/data/offers.json",
        )

    def test_workflow_uses_actions_secret_and_scheduled_trigger(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "monitor.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn('cron: "17 * * * *"', workflow)
        self.assertIn("BARK_TOKEN: ${{ secrets.BARK_TOKEN }}", workflow)
        self.assertNotIn("BARK_TOKEN: ${{ vars.", workflow)


if __name__ == "__main__":
    unittest.main()
