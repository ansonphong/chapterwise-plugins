#!/usr/bin/env python3
"""
Tests for release manifest consistency.

The plugin version lives in two files: the plugin's own manifest and the
marketplace entry that points at it. The marketplace entry is what
`/plugin install` and `/plugin update` resolve, so when the two drift the
published version silently lags what shipped. That happened between 2.10.2
and 2.11.0 — plugin.json was bumped, marketplace.json was not.
"""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
PLUGIN_MANIFEST = REPO_ROOT / 'plugins' / 'chapterwise' / '.claude-plugin' / 'plugin.json'
MARKETPLACE_MANIFEST = REPO_ROOT / '.claude-plugin' / 'marketplace.json'
CHANGELOG = REPO_ROOT / 'CHANGELOG.md'


def _plugin_version():
    return json.loads(PLUGIN_MANIFEST.read_text())['version']


def _marketplace_entry():
    entries = json.loads(MARKETPLACE_MANIFEST.read_text())['plugins']
    matching = [e for e in entries if e['name'] == 'chapterwise']
    assert len(matching) == 1, "expected exactly one 'chapterwise' marketplace entry"
    return matching[0]


class TestManifestVersionSync:
    """Drift guard — the two manifests must agree on the version."""

    def test_marketplace_version_matches_plugin(self):
        plugin = _plugin_version()
        marketplace = _marketplace_entry()['version']
        assert marketplace == plugin, (
            f"marketplace.json declares {marketplace} but plugin.json declares "
            f"{plugin}. The marketplace entry is what /plugin install resolves — "
            f"bump both together."
        )

    def test_marketplace_source_points_at_plugin(self):
        source = _marketplace_entry()['source']
        resolved = (REPO_ROOT / source).resolve()
        assert resolved == PLUGIN_MANIFEST.parent.parent.resolve(), (
            f"marketplace source {source!r} does not resolve to the plugin directory"
        )

    def test_changelog_documents_current_version(self):
        """The shipped version needs a changelog entry."""
        version = _plugin_version()
        assert f'## [{version}]' in CHANGELOG.read_text(), (
            f"CHANGELOG.md has no '## [{version}]' section for the current version"
        )
