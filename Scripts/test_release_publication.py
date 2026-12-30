#!/usr/bin/env python3
"""Verify Apple 3.0 pricing/publication while preserving the Windows rollout."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
LOCALES = (
    "ar", "ca", "da", "de", "el", "en-au", "en-ca", "en-gb", "en-us",
    "es-es", "es-mx", "fi", "fr", "fr-ca", "he", "hi", "id", "it", "ja", "ko",
    "nb", "nl", "pl", "pt-br", "pt-pt", "ru", "sv", "th", "tr", "vi", "zh-hans",
    "zh-hant",
)


def run(*arguments: str, cwd: Path) -> None:
    subprocess.run(arguments, cwd=cwd, check=True)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="recordpicker-site-publication-") as directory:
        target = Path(directory) / "site"
        shutil.copytree(
            ROOT,
            target,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
        )
        audit = target / "Scripts" / "audit_site_quality.py"
        run("python3", str(audit), cwd=target)
        # A second pass proves that the publication audit remains repeatable.
        run("python3", str(audit), cwd=target)

        campaign_pages = {
            "help-record-picker/index.html": (
                'lang="en-GB"',
                'href="https://recordpicker.app/help-record-picker/"',
                'href="/fr/aidez-record-picker/"',
                "#HelpRecordPicker",
                "No reward, no script and no five-star request",
            ),
            "fr/aidez-record-picker/index.html": (
                'lang="fr-FR"',
                'href="https://recordpicker.app/fr/aidez-record-picker/"',
                'href="/help-record-picker/"',
                "#HelpRecordPicker",
                "pas de demande de cinq étoiles",
            ),
        }
        for relative, required_fragments in campaign_pages.items():
            campaign = (target / relative).read_text(encoding="utf-8")
            assert all(fragment in campaign for fragment in required_fragments)
            assert "/assets/campaign/basile-records.jpeg" in campaign
            assert "https://apps.apple.com/" in campaign
            assert "https://apps.microsoft.com/detail/9N2ZWRL4M3JC" in campaign

        state = json.loads(
            (target / "data" / "release-state.json").read_text(encoding="utf-8")
        )
        release = state['current_release']
        if release['version'] in ('3.2.2', '3.3', '3.5'):
            versions = release['platform_versions']
            apple = release['version']
            expected = dict.fromkeys(('iphone', 'ipad', 'watch', 'mac'), apple)
            if apple == '3.2.2':
                expected['mac'] = '3.2.1'
            else:
                assert set(release['required_platforms_for_full_release']) == set(expected)
            assert versions == {**expected, 'windows': '3.2.1'}, versions
            assert state['publication_phase'] == 'full'
            assert set(state['current_release']['platforms'].values()) == {'available'}
            assert state['publication_assets']['screenshot_version'] == '3.0.1'
            for root in (target, *(target / locale for locale in LOCALES)):
                for route, platform in (('index.html', 'iphone'), ('ios-app/index.html', 'iphone'),
                                        ('watch-app/index.html', 'watch'), ('mac-app/index.html', 'mac'),
                                        ('windows-app/index.html', 'windows')):
                    page = (root / route).read_text(encoding='utf-8')
                    assert '"softwareVersion":"' + versions[platform] + '"' in page, (root, route, versions[platform])
                for route, platform in (('ios-app/index.html', 'iphone'), ('watch-app/index.html', 'watch'),
                                        ('mac-app/index.html', 'mac'), ('windows-app/index.html', 'windows')):
                    page = (root / route).read_text(encoding='utf-8')
                    if apple in ('3.3','3.5') and root.name in ('fr', 'en-gb'):
                        assert 'class="rp26"' in page and '<footer' in page, (root, route)
                        if platform == 'windows':
                            assert 'Windows 11 · ' + versions[platform] in page and '9N2ZWRL4M3JC' in page
                        if 'id="site-footer-version"' not in page:
                            continue
                    assert 'id="site-footer-version">Record Picker · ' + versions[platform] + '</span>' in page, (root, route)
                home = (root / 'index.html').read_text(encoding='utf-8')
                assert 'data-beta-recruitment' not in home and 'beta-campaign' not in home, root
            before = {p: p.read_bytes() for p in target.rglob('*.html')}
            before[target / 'data/release-state.json'] = (target / 'data/release-state.json').read_bytes()
            for script in ('publish_release_3_0_ios.py', 'announce_release_3_0.py'):
                for _ in range(2):
                    run('python3', 'Scripts/' + script, cwd=target)
            assert all(p.read_bytes() == content for p, content in before.items()), 'legacy publication changed current pages or state'
            print(f'OK: {versions}, paused Android recruitment, screenshot provenance and legacy generator safeguards verified')
            return
        if state['current_release']['version'] in ('3.1.1', '3.1.2', '3.2', '3.2.1'):
            apple_version = state['current_release']['version']
            assert state['current_release']['platform_versions'] == {
                'iphone':apple_version, 'ipad':apple_version, 'watch':apple_version, 'mac':apple_version, 'windows':apple_version}
            from announce_release_2_3_1 import LOCALES as ACTIVE_LOCALES
            for directory in ACTIVE_LOCALES:
                for route in state['next_release']['announcement_routes']:
                    page = (target / directory / route).read_text()
                    assert 'iPhone · iPad · Mac · Apple Watch · Windows · ' + apple_version in page
                    expected = apple_version
                    assert '"softwareVersion":"' + expected + '"' in page
            before = {p:p.read_bytes() for p in target.rglob('*.html')}
            before[target/'data/release-state.json'] = (target/'data/release-state.json').read_bytes()
            for script in ('publish_release_3_0_ios.py', 'announce_release_3_0.py'):
                run('python3', 'Scripts/' + script, cwd=target)
            assert all(p.read_bytes() == content for p,content in before.items())
            print('OK: verified platform versions preserved across all localizations; legacy generators cannot downgrade them')
            return
        if state['current_release']['version'] == '3.0.1':
            from html import unescape
            from announce_release_2_3_1 import LOCALES as ANNOUNCEMENT_LOCALES
            assert state['publication_phase'] == 'full'
            assert state['current_release']['platform_versions'] == {
                'iphone': '3.0.1', 'ipad': '3.0.1', 'watch': '3.0.1', 'mac': '3.0.1', 'windows': '3.0.1'}
            assert state['next_release']['platforms']['mac'] == 'available'
            assert state['next_release']['offer']['light']['price_eur'] == '2.99'
            assert state['next_release']['offer']['pro']['price_eur'] == '9.99'
            assert state['next_release']['offer']['pro']['existing_purchases_preserved']
            for locale_dir, locale in ANNOUNCEMENT_LOCALES.items():
                for route in state['next_release']['announcement_routes']:
                    page = (target / locale_dir / route).read_text()
                    block = re.search(r'<(section|article)\b[^>]*data-release-version="3\.0\.1"[^>]*>.*?</\1>', page, re.S)
                    assert block, (locale_dir, route)
                    content = unescape(block.group())
                    assert 'release-upcoming' not in content
                    assert all('data-offer="' + tier + '"' in content for tier in ('free', 'light', 'pro'))
                    for tier in ('free', 'light', 'pro'):
                        tier_block = re.search(r'<(?:div|p)\b[^>]*data-offer="' + tier + r'"[^>]*>(.*?)</(?:div|p)>', content, re.S)
                        assert tier_block and re.sub(r'<[^>]+>', '', tier_block.group(1)).strip(), (locale_dir, route, tier)
                    terms = re.search(r'<p\b[^>]*release-offer-terms[^>]*>(.*?)</p>', content, re.S)
                    assert terms and re.sub(r'<[^>]+>', '', terms.group(1)).strip(), (locale_dir, route, 'terms')
                    if route == 'windows-app/index.html':
                        assert 'Record Picker · 3.0.1</span>' in page
                    else:
                        assert 'Record Picker · 3.0.1</span>' in page
            before = {p: p.read_bytes() for p in target.rglob('*.html')}
            for name in ('data/release-state.json', 'data/release-notes/3.0-offer.json'):
                p = target / name
                before[p] = p.read_bytes()
            for script in ('publish_release_3_0_ios.py', 'announce_release_3_0.py'):
                run('python3', 'Scripts/' + script, cwd=target)
                run('python3', 'Scripts/' + script, cwd=target)
            assert all(p.read_bytes() == content for p, content in before.items())
            print('OK: approved Apple/Windows 3.0 and Light/Pro offer remain accurate and repeatable')
            return
        assert state["publication_phase"] == "full"
        assert set(state["current_release"]["platforms"].values()) == {"available"}
        current = state["current_release"]["version"]
        assert current == "2.7"
        assert state["next_release"]["version"] == "3.0"
        assert set(state['next_release']['platforms'].values()) == {'in_preparation'}
        assert state['next_release']['offer']['light']['picks'] == ['random', 'today', 'mood']
        assert state['next_release']['offer']['light']['price_eur'] == '2.99'
        assert state['next_release']['offer']['pro']['existing_purchases_preserved']
        notes = json.loads((target / 'data/release-notes/2.7.json').read_text())
        from html import unescape
        for root in (target, *(target / locale for locale in LOCALES)):
            for route in ('index.html', 'readme/index.html', 'screenshots/index.html', 'mac-app/index.html'):
                page = (root / route).read_text()
                match = re.search(r'<(section|article)\b[^>]*data-release-version="2\.7"[^>]*>.*?</\1>', page, re.S)
                assert match, (root, route)
                assert 'current-release' in match.group()
                assert 'Windows 2.7' in match.group()
                assert 'release-upcoming' not in match.group() and 'next-release' not in match.group()
                assert any(note in unescape(match.group()) for note in notes.values())
        upcoming_copy = json.loads((target / 'data/release-notes/3.0-offer.json').read_text())
        from announce_release_2_3_1 import LOCALES as ANNOUNCEMENT_LOCALES
        for directory, locale in ANNOUNCEMENT_LOCALES.items():
            for route in state['next_release']['announcement_routes']:
                page = (target / directory / route).read_text()
                upcoming = re.search(r'<(section|article)\b[^>]*data-release-version="3\.0\.1"[^>]*>.*?</\1>', page, re.S)
                assert upcoming, (directory, route)
                assert upcoming_copy[locale]['status'] in unescape(upcoming.group())
                assert 'current-release' not in upcoming.group()
                assert all(upcoming_copy[locale][key] in unescape(upcoming.group())
                           for key in ('title', 'light_title', 'light', 'pro_title', 'pro', 'terms'))
                assert 'data-offer="light"' in upcoming.group()
                assert 'data-offer="pro"' in upcoming.group()
                assert 'data-release-version="2.7.1"' not in page
        before = {p: p.read_bytes() for p in target.rglob('*.html')}
        before[target / 'data/release-state.json'] = (target / 'data/release-state.json').read_bytes()
        run('python3', 'Scripts/announce_release_3_0.py', cwd=target)
        run('python3', 'Scripts/announce_release_3_0.py', cwd=target)
        assert all(p.read_bytes() == content for p, content in before.items())
        assert state["current_release"]["platform_versions"] == {
            "iphone": "2.7", "ipad": "2.7", "watch": "2.7", "mac": "2.7", "windows": "2.7"
        }

        roots = (target,) + tuple(target / locale for locale in LOCALES)
        for root in roots:
            home = (root / "index.html").read_text(encoding="utf-8")
            readme = (root / "readme" / "index.html").read_text(encoding="utf-8")
            screenshots = (root / "screenshots" / "index.html").read_text(encoding="utf-8")
            mac_app = (root / "mac-app" / "index.html").read_text(encoding="utf-8")
            for page in (home, readme, screenshots, mac_app):
                assert page.count('data-release-version="2.6"') == (1 if page == readme else 0)
                assert '<h3>Record Picker 2.7</h3>' in page or '<h2>Record Picker 2.7</h2>' in page
            assert "v20-hero" in home and "v20-home-screens" in home
            assert ".avif" in home and ".webp" in home
            assert f'data-release-version="{current}"' in home
            assert f'data-release-version="{current}"' in readme
            assert home.count('data-release-version="2.5"') == 0
            assert readme.count('data-release-version="2.5"') == 1
            assert screenshots.count('data-release-version="2.5"') == 0
            assert mac_app.count('data-release-version="2.5"') == 0
            assert 'data-release-version="2.4.1"' not in home
            assert 'data-release-version="2.4.1"' not in readme
            assert 'data-release-version="2.4.1"' not in screenshots
            assert 'data-release-version="2.4.1"' not in mac_app
            for page in (home, screenshots, mac_app):
                assert '<h2>Record Picker 2.7</h2>' in page
            assert "Windows 2.5 · " not in home
            assert "Windows 2.7 · " in home
            assert "iPhone · iPad · Apple Watch · Mac · " in home
            assert 'class="v24-feature-list"' in home
            assert 'class="v24-feature-list"' in readme
            assert 'class="v24-feature-list"' in mac_app
            for page in (home, readme):
                assert "Partager un choix ou un parcours" not in page
                assert "Share a pick or listening journey" not in page
                assert "sharing a pick or journey" not in page
            if root.name in {"fr", "fr-ca"}:
                assert "Un graphe fidèle à vos filtres" in home
                assert "Déplacer plusieurs disques ensemble" in home
                assert "Des analyses d’écoute plus fiables" in home
                assert "Votre collection raconte son histoire" in home
            assert "v24-graph-grid" in screenshots
            assert "v24-graph-grid" in mac_app
            screenshot_locale = "en-us"
            expected_graph_path = f"/assets/screenshots/v26/{screenshot_locale}/mac-collection-graph.webp"
            assert expected_graph_path in screenshots
            assert expected_graph_path in mac_app
            assert 'data-release-version="2.2"' not in home
            assert 'data-release-version="2.3"' in readme
            assert 'data-release-version="2.3"' not in screenshots
            assert 'class="section current-release" id="versions" data-release-version="2.7"' in home
            assert re.search(r'class="[^"]*\bplatform-expansion\b[^"]*"', home)
            assert 'class="platform-beta-callout"' in home
            assert home.count('class="beta-site-banner"') == 1
            assert 'data-weekend-campaign' not in home
            assert "support@recordpicker.app?subject=Record%20Picker%20Android%20beta%20volunteer" in home
            assert "12" in home
            assert "android-collection.webp" in home
            assert ">Android<" in home and ">Windows<" in home
            assert home.count('class="future-platform"') == 1
            assert '<span>Windows</span>' in home
            assert "release-upcoming v23-release-card" not in readme
            assert "v23-gallery-marker" not in screenshots
            assert 'data-release-version="2.3.2"' not in home
            assert 'data-release-version="2.3.2"' in readme
            assert 'data-release-version="2.3.2"' not in screenshots
            assert 'class="section current-release" id="versions" data-release-version="2.7"' in home
            assert "release-upcoming v232-release-card" not in readme
            assert "v232-gallery-marker" not in screenshots
            assert readme.count('<div class="context-pair feature-intro">') == 1
            intro = readme.split('<div class="context-pair feature-intro">', 1)[1].split('</div>', 1)[0]
            assert intro.count('<figure class="context-visual wide">') == 2
            assert '<figcaption>Record Picker 2.0</figcaption>' not in readme
            assert "Record Picker 2.0" not in home
            assert "Record Picker 2.0" not in readme
            assert "Record Picker 2.0" not in screenshots
            assert 'data-release-gallery="2.6"' in screenshots
            assert 'data-release-version="2.1.1"' not in screenshots
            assert 'class="media-section v20-preview' not in screenshots
            assert 'class="media-section current-release v20-preview' not in screenshots
            assert f'data-preview-gallery="{current}"' not in screenshots
            if root == target or root.name in {"fr", "fr-ca", "en-us", "en-au", "en-ca", "en-gb"}:
                assert "watch-random-pick" not in screenshots
            assert "data-random-pick-demo" in home
            assert 'class="random-vinyl"' in home
            assert 'class="random-pick-button"' in home
            assert 'class="random-pick-title"' in home
            assert 'class="random-pick-tags"' in home
            for cover in ("sees-the-light", "in-waves", "hunky-dory", "moon-safari"):
                assert f"/assets/demo/{cover}.jpg" in home
            assert "random-record-a" not in home
            assert "random-picked-cover" not in home
            assert "data-previous-versions" not in screenshots
            assert '"softwareVersion":"2.7"' in mac_app
            if root != target and not root.name.startswith("en-"):
                for page in (home, readme, screenshots, mac_app):
                    assert "assets/screenshots/v20/en-us/" not in page

        for root in roots:
            windows = (root / "windows-app/index.html").read_text()
            assert 'data-windows-version="2.7"' in windows
            assert 'Record Picker · 2.7</span>' in windows
            assert 'id="windows-app-schema"' in windows
            for route in ('ios-app/index.html', 'watch-app/index.html', 'mac-app/index.html'):
                apple = (root / route).read_text()
                assert '\"softwareVersion\":\"2.7\"' in apple
                assert 'Record Picker · 2.7</span>' in apple
        css = (target / "quality.css").read_text(encoding="utf-8")
        for selector in (
            ".v20-hero-showcase",
            ".v20-home-screens",
            ".v20-shot-grid",
            ".v24-graph-grid",
            "@media (max-width: 760px)",
        ):
            assert selector in css
    print("OK: 3.0 Light/Pro offer is staged in every locale; store availability, beta recruitment and screenshot provenance are preserved.")


if __name__ == "__main__":
    main()
