#!/usr/bin/env python3
"""Fail when the generated public site violates release or quality invariants."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from refine_homepage_descriptions import audit as audit_homepage_descriptions
from audit_rp26_accessibility import Landmarks
from refine_remaining_localized_copy import audit as audit_remaining_localized_copy


ROOT = Path(__file__).resolve().parents[1]
RELEASE_STATE = json.loads(
    (ROOT / "data" / "release-state.json").read_text(encoding="utf-8")
)
PUBLICATION_PHASE = RELEASE_STATE["publication_phase"]
CURRENT_VERSION = RELEASE_STATE["current_release"]["version"]
NEXT_RELEASE = RELEASE_STATE.get("next_release")
NEXT_VERSION = NEXT_RELEASE["version"] if NEXT_RELEASE else None
CURRENT_RELEASE_DATE = "2026-10-16"
MAC_RELEASE_DATE = "2026-10-16"
WINDOWS_RELEASE_DATE = "2026-10-16"
SCREENSHOT_VERSION = RELEASE_STATE['publication_assets']['screenshot_version']
HISTORICAL_VERSIONS = set(RELEASE_STATE["historical_releases"])
SOCIAL_IMAGE_URL = (
    "https://recordpicker.app/" + RELEASE_STATE["publication_assets"]["social"]
)
OFFICIAL_SOCIALS = {
    "https://www.instagram.com/recordpicker/",

}
RESTORED_SOCIAL_LINKS = {"https://www.facebook.com/profile.php?id=61591096987226", "https://www.youtube.com/@recordpicker"}
REMOVED_SOCIAL_HOSTS = ("youtube.com", "facebook.com", "threads.net", "reddit.com")
LOCALES = {
    "ar", "ca", "da", "de", "el", "en-au", "en-ca", "en-gb", "en-us",
    "es-es", "es-mx", "fi", "fr", "fr-ca", "he", "hi", "id", "it", "ja", "ko",
    "nb", "nl", "pl", "pt-br", "pt-pt", "ru", "sv", "th", "tr", "vi", "zh-hans", "zh-hant",
}
RELEASE_CARD = re.compile(
    r'<article class="release-card[^>]*data-release-version="([^"]+)".*?</article>',
    flags=re.DOTALL,
)
STATUS = re.compile(
    r'<div><h3>.*?</h3><p(?: class="[^"]*")?>.*?</p>',
    flags=re.DOTALL,
)


def local_target(page: Path, value: str) -> Path | None:
    value = unescape(value)
    if not value or value.startswith(("#", "mailto:", "tel:", "data:", "javascript:")):
        return None
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return None
    target = ROOT / parsed.path.lstrip("/") if parsed.path.startswith("/") else page.parent / parsed.path
    if parsed.path.endswith("/"):
        target = target / "index.html"
    elif target.is_dir():
        target = target / "index.html"
    return target.resolve()


def page_language(relative: Path, text: str) -> str:
    if relative.parts and relative.parts[0] in LOCALES:
        return relative.parts[0]
    match = re.search(r'<html\s+lang="([^"]+)"', text, flags=re.IGNORECASE)
    if not match:
        return ""
    language = match.group(1).casefold()
    if language == "fr-ca":
        return "fr-ca"
    if language.startswith("fr"):
        return "fr"
    return language


def main() -> None:
    from audit_snory_teller import audit
    audit()
    from audit_physical import audit as audit_physical
    audit_physical()
    audit_homepage_descriptions()
    audit_remaining_localized_copy()
    # Snory Teller is an independent app; RP release rules apply only to RP pages.
    temporary_campaign_pages = {
        Path("help-record-picker/index.html"),
        Path("fr/aidez-record-picker/index.html"),
    }
    creator_manifest = json.loads((ROOT / "data/creator-hub/manifest.json").read_text())
    creator_pages = {Path(url.split("recordpicker.app/")[1]) / "index.html" for url in creator_manifest["pages"]}
    from audit_creator_locales import audit as audit_creator_locales
    audit_creator_locales()
    pages = sorted(
        path
        for path in ROOT.rglob("*.html")
        if path.relative_to(ROOT).parts[0] not in {"snory-teller", "physical", "meal-picker", "moop", "book-picker"}
        and path.relative_to(ROOT) not in creator_pages
        and path.relative_to(ROOT) not in temporary_campaign_pages
    )
    from audit_creator_hub import audit as audit_creator_hub
    audit_creator_hub()
    errors: list[str] = []
    content_pages = 0
    modern_history_pages = 0
    modern_gallery_pages = 0
    release_pages = 0
    homes = 0
    platform_expansion_pages = 0
    next_release_pages = 0
    current_gallery_pages = 0
    current_metadata_pages = 0
    modern_optional_metadata_pages = 0
    current_social_pages = 0
    optimized_picture_pages = 0
    archived_gallery_pages = 0
    seo_titles: dict[str, list[Path]] = defaultdict(list)
    seo_descriptions: dict[str, list[Path]] = defaultdict(list)
    if PUBLICATION_PHASE not in {"partial", "full"}:
        errors.append(f"unknown publication phase {PUBLICATION_PHASE}")
    platform_states = RELEASE_STATE["current_release"]["platforms"]
    required_platforms = set(
        RELEASE_STATE["current_release"]["required_platforms_for_full_release"]
    )
    platform_versions = RELEASE_STATE["current_release"]["platform_versions"]
    if {p for p in platform_states if platform_versions.get(p, "").split(".")[:2] == CURRENT_VERSION.split(".")[:2]} != required_platforms:
        errors.append("release-state platform list does not match the publication gate")
    if PUBLICATION_PHASE == "full" and set(platform_states.values()) != {"available"}:
        errors.append("full publication still has a platform that is not available")
    for page in pages:
        text = page.read_text(encoding="utf-8")
        relative = page.relative_to(ROOT)
        layout = Landmarks()
        layout.feed(text)
        if layout.modern:
            errors.extend(f"{relative}: {issue}" for issue in layout.errors())
        relative_parts = relative.parts[1:] if relative.parts and relative.parts[0] in LOCALES else relative.parts
        kind = "/".join(relative_parts)
        if layout.modern and kind == "readme/index.html":
            modern_history_pages += 1
        if layout.modern and kind == "screenshots/index.html":
            modern_gallery_pages += 1
        if re.search(r'href="(?:\.\./)*index\.html(?:#[^"]*)?"', text):
            errors.append(f"{relative}: internal index.html link creates a duplicate URL")
        platform_route = relative_parts[-2] if len(relative_parts) >= 2 else ""
        if platform_route in {"ios-app", "watch-app", "android-app", "windows-app"}:
            for hreflang, href in re.findall(
                r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', text
            ):
                if hreflang != "x-default" and not href.endswith(f"/{platform_route}/"):
                    errors.append(
                        f"{relative}: hreflang {hreflang} points outside {platform_route}"
                    )
            for href, hreflang in re.findall(
                r'<a class="language-option" href="([^"]+)" hreflang="([^"]+)"', text
            ):
                if not href.endswith(f"/{platform_route}/"):
                    errors.append(
                        f"{relative}: language option {hreflang} points outside {platform_route}"
                    )
        for host in REMOVED_SOCIAL_HOSTS:
            if any(host in url and url not in OFFICIAL_SOCIALS | RESTORED_SOCIAL_LINKS for url in re.findall(r'href="(https://[^"]+)"', text)):
                errors.append(f"{page.relative_to(ROOT)}: temporarily removed social link {host} remains")
        for value in re.findall(r'(?:href|src|srcset)="([^"]+)"', text):
            target = local_target(page, value)
            if target and not target.exists():
                errors.append(f"{page.relative_to(ROOT)}: missing {target.relative_to(ROOT)}")
        android_page_schema_found = False
        for payload in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', text, flags=re.DOTALL):
            try:
                schema = json.loads(unescape(payload))
                if kind == "android-app/index.html" and schema.get("@type") == "WebPage":
                    android_page_schema_found = True
                    about = schema.get("about", {})
                    if (
                        about.get("@type") != "SoftwareApplication"
                        or about.get("operatingSystem") != "Android"
                        or "downloadUrl" in schema
                        or "offers" in schema
                        or "downloadUrl" in about
                        or "offers" in about
                    ):
                        errors.append(
                            f"{page.relative_to(ROOT)}: inaccurate Android availability metadata"
                        )
                if schema.get("@type") == "SoftwareApplication":
                    modified = schema.get("dateModified")
                    if modified is not None:
                        try:
                            parsed_modified = date.fromisoformat(modified)
                            if parsed_modified > date.today():
                                raise ValueError("future date")
                        except (TypeError, ValueError):
                            errors.append(f"{relative}: invalid or future structured-data modification date")
                    if set(schema.get("sameAs", [])) != OFFICIAL_SOCIALS:
                        errors.append(
                            f"{page.relative_to(ROOT)}: official sameAs profiles incomplete"
                        )
                    publisher = schema.get("publisher", {})
                    if (
                        publisher.get("name") != "Record Picker"
                        or publisher.get("url") != "https://recordpicker.app/"
                        or publisher.get("logo", {}).get("url")
                        != "https://recordpicker.app/assets/brand/icon-512.png"
                    ):
                        errors.append(
                            f"{page.relative_to(ROOT)}: official publisher identity incomplete"
                        )
                    languages = set(schema.get("inLanguage", []))
                    if kind not in {"tarifs/index.html", "pricing/index.html"} and not {"es-MX", "th", "vi"}.issubset(languages):
                        errors.append(
                            f"{page.relative_to(ROOT)}: structured locale coverage incomplete"
                        )
                    regions = set(schema.get("areaServed", []))
                    if kind not in {"tarifs/index.html", "pricing/index.html"} and not {"MX", "TH", "VN"}.issubset(regions):
                        errors.append(
                            f"{page.relative_to(ROOT)}: structured market coverage incomplete"
                        )
            except json.JSONDecodeError as error:
                errors.append(f"{page.relative_to(ROOT)}: invalid JSON-LD: {error}")
        if kind == "android-app/index.html" and not android_page_schema_found:
            errors.append(f"{page.relative_to(ROOT)}: Android WebPage metadata missing")
        if "<main" not in text:
            continue
        content_pages += 1
        social_image = re.search(r'<meta property="og:image" content="([^"]+)"', text)
        if not social_image:
            errors.append(f"{relative}: social preview image missing")
        else:
            image_url = urlsplit(unescape(social_image.group(1)))
            if image_url.scheme != "https" or not image_url.netloc:
                errors.append(f"{relative}: invalid social preview image URL")
            elif image_url.netloc == "recordpicker.app" and not (ROOT / image_url.path.lstrip("/")).is_file():
                errors.append(f"{relative}: social preview image file missing")
        title_match = re.search(r"<title>(.*?)</title>", text, flags=re.DOTALL)
        description_match = re.search(
            r'<meta name="description" content="([^"]*)"', text, flags=re.DOTALL
        )
        if title_match:
            seo_titles[unescape(title_match.group(1)).strip()].append(relative)
        if description_match:
            seo_descriptions[unescape(description_match.group(1)).strip()].append(relative)
        # Historical screenshot captions identify what was actually captured;
        # they are not statements that the old release is current.
        release_copy = re.sub(r'<figcaption\b[^>]*>.*?</figcaption>', '', text, flags=re.DOTALL)
        release_copy = re.sub(r'\balt="[^"]*"', '', release_copy)
        for obsolete_version in (
            "Record Picker 2.0",
            "Record Picker v2.0",
            "macOS 2.0",
            'data-release-version="2.0"',
        ):
            if obsolete_version in release_copy:
                errors.append(f"{relative}: obsolete public version label {obsolete_version}")
        if re.search(r"Record Picker 2\.1(?!\.1)", text) or "Record Picker 2.1.1" in text:
            errors.append(f"{relative}: current version is missing its iOS/macOS platform label")
        if '>v2.1.1<' in text:
            errors.append(f"{relative}: generic 2.1.1 version pill remains")
        footer_version = (
            RELEASE_STATE["current_release"]["platform_versions"]["mac"]
            if kind == "mac-app/index.html"
            else RELEASE_STATE["current_release"]["platform_versions"]["windows"]
            if kind == "windows-app/index.html"
            else CURRENT_VERSION
        )
        footer_label = f"Record Picker · {footer_version}" if kind in {"mac-app/index.html", "windows-app/index.html", "ios-app/index.html", "watch-app/index.html"} else "Record Picker · iOS " + platform_versions["iphone"] + " · Mac " + platform_versions["mac"] + (" · Windows " + platform_versions["windows"] if kind != "index.html" else "")
        if not layout.modern:
            allowed_footer_labels = {footer_label}
            if kind == "index.html":
                allowed_footer_labels.add(footer_label + " · Windows " + platform_versions["windows"])
            if not any(f'<span id="site-footer-version">{label}</span>' in text for label in allowed_footer_labels):
                errors.append(f"{relative}: current footer version missing")
        else:
            # Current-layout pages need not print a release number; if they do,
            # SoftwareApplication metadata must identify the released version.
            for version in re.findall(r'"softwareVersion":"([^"]+)"', text):
                expected = platform_versions["mac"] if kind == "mac-app/index.html" else platform_versions["windows"] if kind == "windows-app/index.html" else CURRENT_VERSION
                if version != expected:
                    errors.append(f"{relative}: structured software version differs from the release state")
        if relative in {
            Path("mac-app/index.html"),
            Path("fr/mac-app/index.html"),
            Path("fr-ca/mac-app/index.html"),
        } and "façon calme" in text.casefold():
            errors.append(f"{relative}: vague French Mac tagline remains")
        if re.search(r"Record Picker[^<\n]{0,120}\b(?:25\+?|29)\b", text):
            errors.append(f"{relative}: obsolete localization count remains")
        if relative.parts[0] in {"en-au", "en-ca", "en-gb", "en-us"}:
            if "Today Pick" in text:
                errors.append(f"{relative}: stale Today Pick product name")
        if re.search(r'assets/screenshots/(?:v1[0-9]/|v2[0-4]/|iphone/|ipad/|mac/)', text):
            errors.append(f"{relative}: obsolete screenshot remains")
        for forbidden_visual in (
            "assets/screenshots/iphone/import.jpeg",
            "assets/screenshots/ipad/manual-edit.png",
        ):
            if forbidden_visual in text:
                errors.append(f"{relative}: tutorial visual remains")
        if re.search(
            r'assets/screenshots/(?!v19/)[^"\'?#]+\.(?:png|jpe?g)(?:\?[^"\']*)?["\']',
            text,
            flags=re.IGNORECASE,
        ):
            errors.append(f"{relative}: unoptimized legacy screenshot reference")
        if relative.parts and relative.parts[0] in LOCALES:
            expected_page_locale = relative.parts[0]
            actual_locale = (layout.language or "").casefold()
            modern_locale = {"fr": "fr-fr", "en-gb": "en-gb"}.get(expected_page_locale, expected_page_locale)
            if (layout.modern and actual_locale != modern_locale) or (not layout.modern and f'data-page-lang="{expected_page_locale}"' not in text):
                errors.append(
                    f"{relative}: data-page-lang does not match its locale directory"
                )
            if not expected_page_locale.startswith("en-") and re.search(
                r'assets/screenshots/v20/en-us/', text, flags=re.IGNORECASE
            ):
                errors.append(
                    f"{relative}: English screenshot fallback on a non-English page"
                )
        page_locale = page_language(relative, text)
        is_french_page = page_locale in {"fr", "fr-ca"}
        if is_french_page and 'href="/press/reviews/"' not in text and not (layout.modern and 'href="/press/"' in text):
            errors.append(f"{relative}: French press-review entry point missing")
        if not is_french_page and 'href="/press/reviews/"' in text:
            errors.append(f"{relative}: French press-review exposed on non-French page")
        if relative == Path("press/reviews/index.html"):
            if (
                '"@type":"NewsArticle"' not in text
                or "https://www.mac4ever.com/audio/197509-" not in text
            ):
                errors.append(f"{relative}: Mac4Ever article metadata missing")
        nav = re.search(r'<nav class="nav-links".*?</nav>', text, flags=re.DOTALL)
        if not layout.modern and (not nav or not re.search(
            r'href="[^"]*readme/(?:#version-history)?"',
            nav.group(0),
        )):
            errors.append(f"{relative}: navigation does not link to the features page")
        if kind == "readme/index.html":
            if not layout.modern and text.count('id="version-history"') != 1:
                errors.append(f"{relative}: unique version history destination missing")
            if '<details class="release-history-archive">' in text and (
                '<summary>Record Picker ≤ 1.8</summary>' not in text
            ):
                errors.append(f"{relative}: previous-version archive label is ambiguous")
            hero_title = re.search(
                r'<section class="doc-hero".*?<h1[^>]*>(.*?)</h1>',
                text,
                flags=re.DOTALL,
            )
            content = re.search(
                r'<section class="doc-content">(.*?)</section>',
                text,
                flags=re.DOTALL,
            )
            if hero_title and content:
                first_heading = re.search(
                    r'<h2[^>]*>(.*?)</h2>',
                    content.group(1),
                    flags=re.DOTALL,
                )
                if first_heading:
                    plain = lambda value: re.sub(r'<[^>]+>', '', value).strip().casefold()
                    if plain(hero_title.group(1)) == plain(first_heading.group(1)):
                        errors.append(
                            f"{relative}: page title duplicated as first Features heading"
                        )
        if kind == "mac-app/index.html":
            if 'class="mac-icon-card"' in text:
                errors.append(f"{relative}: redundant Mac app icon card remains")
            visual_locale = (
                relative.parts[0]
                if relative.parts and relative.parts[0] in LOCALES
                else "fr"
            )
            expected_visual = (
                f"assets/screenshots/v301/fr/mac-home.webp"
            )
            if not layout.modern and expected_visual not in text:
                errors.append(
                    f"{relative}: verified Mac 3.0.1 home visual missing"
                )
            if 'class="mac-intro"' in text:
                hero_visual = re.search(
                    r'<figure class="mac-hero-visual">(.*?)</figure>',
                    text,
                    flags=re.DOTALL,
                )
                if not hero_visual or '<figcaption class="screenshot-provenance">' not in hero_visual.group(1):
                    errors.append(
                        f"{relative}: Mac hero visual missing or still captioned"
                    )
            feature_row = re.search(
                r'<section class="mac-feature-row">(.*?)</section>',
                text,
                flags=re.DOTALL,
            )
            if feature_row:
                feature_cards = re.findall(
                    r'<article class="card">.*?</article>',
                    feature_row.group(1),
                    flags=re.DOTALL,
                )
                expected_search = (
                    f"assets/screenshots/v301/fr/mac-search-results.webp"
                )
                expected_mood = (
                    f"assets/screenshots/v301/fr/mac-mood-pick.webp"
                )
                if len(feature_cards) != 3 or expected_search not in feature_cards[1]:
                    errors.append(
                        f"{relative}: localized Mac search-result illustration missing from middle card"
                    )
                elif '<figcaption class="screenshot-provenance">' not in feature_cards[1]:
                    errors.append(
                        f"{relative}: redundant caption remains on Mac search-result illustration"
                    )
                if len(feature_cards) == 3 and "mac-collection.webp" in feature_cards[1]:
                    errors.append(
                        f"{relative}: collection visual duplicated in Mac search card"
                    )
                if len(feature_cards) != 3 or expected_mood not in feature_cards[2]:
                    errors.append(
                        f"{relative}: localized Mood Pick illustration missing from third card"
                    )
                elif '<figcaption class="screenshot-provenance">' not in feature_cards[2]:
                    errors.append(
                        f"{relative}: redundant caption remains on Mood Pick illustration"
                    )
                if len(feature_cards) == 3:
                    for index, card in enumerate(feature_cards, start=1):
                        if '<div class="mac-card-preview"></div>' in card:
                            errors.append(
                                f"{relative}: empty Mac feature illustration in card {index}"
                            )
        if kind in {"privacy/index.html", "readme/index.html", "support/index.html"}:
            if "support@recordpicker.app" not in text:
                errors.append(f"{relative}: public support contact missing")
        for requirement in (
            'class="skip-link"',
            'id="main-content"',
            'href="/press/"',
            'href="https://www.instagram.com/recordpicker/" rel="me"',
        ):
            if layout.modern and requirement in ('class="skip-link"', 'id="main-content"'):
                continue  # The current layout is validated by its landmarks above.
            if layout.modern and requirement == 'href="https://www.instagram.com/recordpicker/" rel="me"':
                if 'href="https://www.instagram.com/recordpicker/"' not in text:
                    errors.append(f"{relative}: missing Instagram link")
                continue
            if requirement not in text:
                errors.append(f"{relative}: missing {requirement}")
        if not layout.modern and not any(version in text for version in (
            "site.js?v=20260809-v20-pick-carousel",
            "site.js?v=20260812-growth-funnel",
            "site.js?v=20260812-complete-growth",
            "site.js?v=20260812-final-funnel",
            "site.js?v=20260813-indexnow-social",
            "site.js?v=20261008-free-light-pro",
            "site.js?v=20261018-campaigns",
            "site.js?v=20261018-campaigns-2",
        )):
            errors.append(f"{relative}: missing versioned site.js")
        if not layout.modern and not any(version in text for version in (
            "quality.css?v=20260811-press-review",
            "quality.css?v=20260812-growth-funnel",
            "quality.css?v=20260812-complete-growth",
            "quality.css?v=20260812-final-funnel",
            "quality.css?v=20260822-no-contest",
            "quality.css?v=20260822-android-beta",
            "quality.css?v=20260822-platform-spacing",
            "quality.css?v=20260822-platform-architecture",
            "quality.css?v=20260825-android-beta",
            "quality.css?v=20260825-beta-layout",
            "quality.css?v=20260827-platform-screens",
            "quality.css?v=20260828-v24",
            "quality.css?v=20260828-v24-notes",
            "quality.css?v=20260926-v26-windows",
            "quality.css?v=20261001-beta-banner",
            "quality.css?v=20261003-v271",
            "quality.css?v=20261007-v30-offer",
            "quality.css?v=20261008-free-light-pro",
            "quality.css?v=20261022-windows312",
        )):
            errors.append(f"{relative}: missing versioned quality.css")
        if kind == "readme/index.html":
            intro = re.search(
                r'<div class="context-pair feature-intro">(.*?)</div>',
                text,
                flags=re.DOTALL,
            )
            if not layout.modern and (not intro or intro.group(1).count('<figure class="context-visual wide">') != 2):
                errors.append(f"{relative}: balanced two-visual feature intro missing")
            if '<figcaption>Record Picker 2.0</figcaption>' in text:
                errors.append(f"{relative}: redundant generic screenshot caption")
            feature_cards = re.findall(
                r'<article class="card feature-card">.*?</article>',
                text,
                flags=re.DOTALL,
            )
            if feature_cards and (
                len(feature_cards) < 2
                or not all(
                    source in feature_cards[1]
                    for source in ("Cover Art Archive", "iTunes Search", "Deezer")
                )
            ):
                errors.append(f"{relative}: artwork providers are incomplete")
        if '<h2>Catalogue, en beauté</h2>' in text:
            errors.append(f"{relative}: Mac feature title is not phrased as an infinitive")
        if kind == "index.html" and not layout.modern:
            press_review = re.search(
                r'<section class="section press-review-spotlight".*?</section>',
                text,
                flags=re.DOTALL,
            )
            review_locale = (
                relative.parts[0]
                if relative.parts and relative.parts[0] in LOCALES
                else "en-us"
            )
            if review_locale in {"fr", "fr-ca"}:
                if (
                    not press_review
                    or "https://www.mac4ever.com/audio/197509-" not in press_review.group(0)
                    or f"assets/screenshots/v301/fr/mac-mood-pick" not in press_review.group(0)
                ):
                    errors.append(f"{relative}: French Mac4Ever press spotlight incomplete")
            elif press_review:
                errors.append(f"{relative}: French Mac4Ever spotlight on non-French home")
            hero_showcase = re.search(
                r'<div class="hero-showcase v20-hero-showcase">(.*?)</div>',
                text,
                flags=re.DOTALL,
            )
            if (
                not hero_showcase
                or "mac-home.avif" not in hero_showcase.group(1)
                or "mac-home.webp" not in hero_showcase.group(1)
            ):
                errors.append(f"{relative}: localized three-choice screen missing from hero")
            elif '<figcaption class="screenshot-provenance">' not in hero_showcase.group(1):
                errors.append(f"{relative}: redundant homepage hero caption remains")
            if 'class="v20-home-preview"' in text:
                errors.append(f"{relative}: three-choice screen is duplicated below the hero")
            home_gallery = re.search(
                r'<div class="screen-grid current-screens v20-home-screens">(.*?)</div>',
                text,
                flags=re.DOTALL,
            )
            if (
                not home_gallery
                or "iphone-tools.webp" not in home_gallery.group(1)
                or "mac-collection.webp" not in home_gallery.group(1)
            ):
                errors.append(f"{relative}: complete localized homepage gallery missing")
            gallery_section = re.search(
                r'<section class="section gallery".*?</section>',
                text,
                flags=re.DOTALL,
            )
            if not gallery_section or not re.search(r'<h2>[^<]+</h2>', gallery_section.group(0)):
                errors.append(f"{relative}: homepage gallery heading missing")
            elif '<p class="lead">' in gallery_section.group(0):
                errors.append(f"{relative}: redundant homepage gallery promise remains")
            expected_home_locale = relative.parts[0] if relative.parts and relative.parts[0] in {"fr", "fr-ca"} else None
            if relative == Path("index.html"):
                expected_home_locale = "en-us"
            if expected_home_locale and f"assets/screenshots/v301/fr/mac-home" not in text:
                errors.append(f"{relative}: French Mac home preview missing")
        selected_languages = re.findall(
            r'<a class="language-option"[^>]*aria-selected="true"', text
        )
        global_bilingual_page = relative == Path("press/reviews/index.html")
        if not layout.modern and not global_bilingual_page and len(selected_languages) != 1:
            errors.append(
                f"{relative}: expected one selected language, found {len(selected_languages)}"
            )
        if re.search(r'<img[^>]+src="[^"]*(?:tutorial|onboarding|walkthrough)', text, flags=re.IGNORECASE):
            errors.append(f"{relative}: forbidden tutorial image")
        if re.search(r'<(?:img\b[^>]*\bsrc|source\b[^>]*\bsrcset)="(?:"|\?)', text):
            errors.append(f"{relative}: empty or query-only image source")
        for caption in re.findall(r'<figcaption\b[^>]*>(.*?)</figcaption>', text, flags=re.DOTALL):
            if not unescape(re.sub(r'<[^>]+>', '', caption)).strip():
                errors.append(f"{relative}: empty figure caption")
        for image_tag in re.findall(r'<img\b[^>]*>', text):
            for attribute in ("alt", "width", "height"):
                if not re.search(rf'\b{attribute}="[^"]*"', image_tag):
                    errors.append(f"{relative}: image missing {attribute}")
                    break
        functional_images = [
            re.sub(r'\.(?:avif|webp|png|jpe?g)(?:\?[^"\']*)?$', '', source, flags=re.IGNORECASE)
            for source in re.findall(
                r'<img\b[^>]*src="([^"]*assets/screenshots/v301/[^"]+)"', text, flags=re.IGNORECASE
            )
        ]
        repeated_images = {source for source in functional_images if functional_images.count(source) > 1}
        if repeated_images:
            errors.append(f"{relative}: repeated functional screenshot(s): {sorted(repeated_images)}")
        if kind == "index.html" and not layout.modern:
            for requirement in (
                'data-random-pick-demo',
                'class="random-vinyl"',
                'class="random-pick-button"',
                'class="random-pick-title"',
                'class="random-pick-tags"',
                '/assets/demo/sees-the-light.jpg',
                '/assets/demo/in-waves.jpg',
                '/assets/demo/hunky-dory.jpg',
                '/assets/demo/moon-safari.jpg',
            ):
                if requirement not in text:
                    errors.append(f"{relative}: incomplete Random Pick reveal ({requirement})")
            if "random-record-a" in text or "random-pick-marker" in text or "random-picked-cover" in text:
                errors.append(f"{relative}: obsolete abstract Random Pick illustration remains")
        if kind == "screenshots/index.html":
            if 'watch-random-pick' in text or 'ipad-random-pick' in text:
                errors.append(f"{relative}: unverified iPad/Watch screenshot remains")
            if re.search(
                r'<section class="media-section[^\"]*v20-preview[^\"]*"',
                text,
            ):
                errors.append(
                    f"{relative}: redundant 2.0 release summary remains above screenshot gallery"
                )
        if kind in {"privacy/index.html", "mac-app/index.html"} and re.search(r'Record Picker v?1\.9|macOS 1\.9', text):
            errors.append(f"{relative}: stale current-version label")
        if 'content="https://recordpicker.app/assets/brand/icon-512.png"' in text:
            errors.append(f"{relative}: generic icon still used as social image")
        if '<meta name="twitter:card" content="summary_large_image">' not in text:
            errors.append(f"{relative}: Twitter large card missing")
        # The current layout does not display breadcrumbs; do not require
        # structured breadcrumbs for a navigation trail that is not visible.
        if not layout.modern and kind != "index.html" and '"@type":"BreadcrumbList"' not in text:
            errors.append(f"{relative}: breadcrumb schema missing")
        if kind in {"choose-vinyl-record/index.html", "random-vinyl-record-picker/index.html", "manage-vinyl-collection/index.html"}:
            schema_text = text
            if layout.modern:
                match = re.search(r'<link rel="canonical" href="([^"]+)"', text)
                parsed = urlsplit(match.group(1)) if match else None
                if parsed and parsed.netloc == "recordpicker.app":
                    canonical_page = ROOT / parsed.path.lstrip("/") / "index.html"
                    if canonical_page.is_file():
                        schema_text = canonical_page.read_text(encoding="utf-8")
            if '"@type":"Article"' not in schema_text:
                errors.append(f"{relative}: Article schema missing from canonical page")
        for card_match in RELEASE_CARD.finditer(text):
            version = card_match.group(1)
            card = card_match.group(0)
            if not layout.modern:
                release_pages += 1
            status = STATUS.search(card)
            if version == CURRENT_VERSION:
                if not status or "release-platform-summary" not in status.group(0):
                    errors.append(f"{relative}: current {CURRENT_VERSION} status missing")
            elif NEXT_VERSION and version == NEXT_VERSION:
                if PUBLICATION_PHASE != "full":
                    errors.append(f"{relative}: next release announced before full publication")
                if not status or "release-platform-summary" not in status.group(0):
                    errors.append(f"{relative}: next {NEXT_VERSION} status missing")
            elif version in HISTORICAL_VERSIONS and status:
                errors.append(f"{relative}: historical {version} still has a status")
        if NEXT_VERSION and NEXT_VERSION != CURRENT_VERSION and f'data-release-version="{NEXT_VERSION}"' in text:
            next_release_pages += 1
            next_block = re.search(
                rf'<(?:section|article)\b[^>]*data-release-version="{re.escape(NEXT_VERSION)}"[^>]*>',
                text,
            )
            if not next_block or not re.search(
                r'class="[^"]*(?:next-release|release-upcoming|release-partial)[^"]*"',
                next_block.group(0),
            ):
                errors.append(f"{relative}: staged {NEXT_VERSION} release state is missing")
            if next_block and "current-release" in next_block.group(0):
                errors.append(f"{relative}: next {NEXT_VERSION} is incorrectly marked current")
        screenshot_version = RELEASE_STATE['publication_assets']['screenshot_version']
        if not layout.modern and f'data-release-gallery="{screenshot_version}"' in text:
            current_gallery_pages += 1
        metadata_version = (
            RELEASE_STATE["current_release"]["platform_versions"]["mac"]
            if kind == "mac-app/index.html"
            else RELEASE_STATE["current_release"]["platform_versions"]["windows"]
            if kind == "windows-app/index.html"
            else CURRENT_VERSION
        )
        # Editorial and pricing pages do not need a SoftwareApplication
        # version; primary app pages still must describe the released build.
        optional_version_kinds = {
            "organise-vinyl-collection/index.html", "vinyl-duplicate-checker/index.html",
            "cd-collection-app/index.html", "discogs-companion-app/index.html",
            "windows-app/index.html", "classical-music-catalogue-app/index.html",
            "import-discogs-csv/index.html", "identify-vinyl-pressing/index.html",
            "pricing/index.html", "tarifs/index.html", "catalog-vinyl-collection-app/index.html",
        }
        calendar = kind.startswith(("album-anniversaries/", "anniversaires-albums/"))
        if calendar and ('"@type":"CollectionPage"' not in text or 'type="application/rss+xml"' not in text):
            errors.append(f"{relative}: calendar schema or RSS discovery missing")
        version_optional = layout.modern and (kind in optional_version_kinds or calendar)
        if version_optional:
            modern_optional_metadata_pages += 1
        elif f'"softwareVersion":"{metadata_version}"' in text:
            current_metadata_pages += 1
        if SOCIAL_IMAGE_URL in text:
            current_social_pages += 1
        if "<picture>" in text and ".avif" in text and ".webp" in text:
            optimized_picture_pages += 1
        if "data-previous-versions" in text:
            archived_gallery_pages += 1
        if kind == "index.html":
            homes += 1
            if re.search(r'class="[^"]*\bplatform-expansion\b[^"]*"', text):
                errors.append(f"{relative}: paused Android recruitment announcement remains")
            if not layout.modern and 'Windows 11 (x64 / ARM64) · Microsoft Store</a>' not in text:
                errors.append(f"{relative}: secondary Windows download link missing")
            if layout.modern and not all(feature in text for feature in ("Random Pick", "Mood Pick", "Today’s Pick")):
                errors.append(f"{relative}: a picking mode is missing from the current homepage")
            if 'class="platform-beta-callout"' in text or 'data-beta-recruitment' in text:
                errors.append(f"{relative}: paused Android recruitment call-to-action remains")
            for forbidden in ("v18-showcase", "release-history", "support-band"):
                if forbidden in text:
                    errors.append(f"{relative}: verbose home section {forbidden} remains")
            if not layout.modern:
                for required in ("privacy-compact", "current-screens", 'id="versions"'):
                    if required not in text:
                        errors.append(f"{relative}: compact home element {required} missing")
                if PUBLICATION_PHASE == "full":
                    for required in ("v20-hero", "v20-home-screens"):
                        if required not in text:
                            errors.append(f"{relative}: published home missing {required}")
        if kind == "mac-app/index.html" and "macOS 1.8" in text:
            errors.append(f"{relative}: stale macOS 1.8 label")

    media_sitemap = (ROOT / "sitemap-media.xml").read_text(encoding="utf-8")
    if re.search(r"assets/screenshots/(?:v1[0-9]/|v2[0-4]/|iphone/|ipad/|mac/)", media_sitemap):
        errors.append("sitemap-media.xml: obsolete screenshot remains")
    for forbidden_visual in (
        "assets/screenshots/iphone/import.jpeg",
        "assets/screenshots/ipad/manual-edit.png",
    ):
        if forbidden_visual in media_sitemap:
            errors.append(f"sitemap-media.xml: tutorial visual remains: {forbidden_visual}")
    for value in re.findall(r"<image:loc>(.*?)</image:loc>", media_sitemap):
        parsed = urlsplit(unescape(value))
        target = ROOT / parsed.path.lstrip("/")
        if not target.exists():
            errors.append(f"sitemap-media.xml: missing {target.relative_to(ROOT)}")

    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    canonical_urls = {
        unescape(value)
        for page in pages
        if "<main" in page.read_text(encoding="utf-8")
        for value in re.findall(
            r'<link rel="canonical" href="([^"]+)">',
            page.read_text(encoding="utf-8"),
        )
    }
    sitemap_urls = set(re.findall(r"<loc>(https://recordpicker\.app/[^<]*)</loc>", sitemap))
    media_page_urls = set(re.findall(r"<loc>(https://recordpicker\.app/[^<]*)</loc>", media_sitemap))
    missing_sitemap = canonical_urls - sitemap_urls
    missing_media_sitemap = canonical_urls - media_page_urls
    if missing_sitemap:
        errors.append(f"sitemap.xml misses {len(missing_sitemap)} canonical page(s)")
    if missing_media_sitemap:
        errors.append(
            f"sitemap-media.xml misses {len(missing_media_sitemap)} canonical page(s)"
        )

    if len(pages) < 278:
        errors.append(f"only {len(pages)} HTML pages found")
    expected_locales = len(LOCALES) + 1
    # Nine established pages plus four localized platform pages.
    # The editorial press update and the two development previews are
    # standalone pages, outside the established per-locale route set.
    standalone_editorial_routes = ("press/update", "fr/ordered-records", "en-us/ordered-records")
    expected_content_pages = expected_locales * 13 + 2 + 12 + len(standalone_editorial_routes)
    if content_pages < expected_content_pages:
        errors.append(
            f"expected at least {expected_content_pages} content pages, found {content_pages}"
        )
    if homes != expected_locales:
        errors.append(f"expected {expected_locales} home pages, found {homes}")
    # Every locale must expose the same number of cards as the reference page.
    reference_history = (ROOT / "readme" / "index.html").read_text(encoding="utf-8")
    versions_per_history = len(RELEASE_CARD.findall(reference_history))
    expected_release_cards = (expected_locales - modern_history_pages) * versions_per_history
    if release_pages != expected_release_cards:
        errors.append(
            f"expected {expected_release_cards} versioned release cards, "
            f"found {release_pages}"
        )
    # The announcement declares the routes that expose the upcoming release.
    announcement_routes = NEXT_RELEASE.get("announcement_routes", ["index.html", "readme/index.html", "screenshots/index.html", "mac-app/index.html"]) if NEXT_RELEASE else []
    expected_next_pages = expected_locales * len(announcement_routes) if PUBLICATION_PHASE == "full" and NEXT_VERSION and NEXT_VERSION != CURRENT_VERSION else 0
    if next_release_pages != expected_next_pages:
        errors.append(
            f"expected {expected_next_pages} next-release pages, found {next_release_pages}"
        )
    expected_gallery_pages = expected_locales - modern_gallery_pages
    if current_gallery_pages != expected_gallery_pages:
        errors.append(
            f"expected {expected_gallery_pages} current galleries, "
            f"found {current_gallery_pages}"
        )
    if PUBLICATION_PHASE == "full":
        # Android is still in development and intentionally uses WebPage
        # metadata. The public Windows release exposes SoftwareApplication data.
        expected_metadata_pages = content_pages - expected_locales - modern_optional_metadata_pages
        if current_metadata_pages != expected_metadata_pages:
            errors.append(
                f"only {current_metadata_pages}/{expected_metadata_pages} applicable pages expose "
                f"softwareVersion {CURRENT_VERSION}"
            )
        if optimized_picture_pages < expected_locales * 2:
            errors.append(
                f"expected responsive AVIF/WebP pictures on at least {expected_locales * 2} pages, "
                f"found {optimized_picture_pages}"
            )
        if archived_gallery_pages != 0:
            errors.append(
                "obsolete screenshot archives should not be visible; "
                f"found {archived_gallery_pages}"
            )
    for label, values in (("title", seo_titles), ("meta description", seo_descriptions)):
        for value, duplicates in values.items():
            if value and len(duplicates) > 1:
                errors.append(
                    f"duplicate {label} on " + ", ".join(str(path) for path in duplicates)
                )
        preview_galleries = sum(
            f'data-preview-gallery="{CURRENT_VERSION}"' in page.read_text(encoding="utf-8")
            for page in pages
        )
        if preview_galleries != 0:
            errors.append(
                f"expected no {CURRENT_VERSION} preview galleries after publication, found {preview_galleries}"
            )
    if (ROOT / "assets/screenshots/mac/record-crate-search.png").exists():
        errors.append("unused 4.5 MB record-crate-search.png still exists")
    for relative in (
        "assets/press/Record-Picker-Dossier-de-presse-FR.pdf",
        "assets/press/Record-Picker-Press-Kit-EN.pdf",
        "assets/press/Record-Picker-Press-Kit.zip",
    ):
        if not (ROOT / relative).is_file():
            errors.append(f"missing press asset {relative}")
    for image in (ROOT / "assets/social").glob("*.png"):
        if image.stat().st_size > 600_000:
            errors.append(f"{image.relative_to(ROOT)} exceeds 600 KB")
    for relative in RELEASE_STATE["publication_assets"]["screenshots"]:
        source = ROOT / "assets" / "screenshots" / RELEASE_STATE["publication_assets"]["screenshot_directory"] / relative
        for suffix, maximum in ((".webp", 300_000), (".avif", 250_000)):
            derivative = source.with_suffix(suffix)
            if not derivative.is_file():
                errors.append(f"missing optimized asset {derivative.relative_to(ROOT)}")
            elif derivative.stat().st_size > maximum:
                errors.append(f"{derivative.relative_to(ROOT)} exceeds {maximum} bytes")
    for language in ("ar", "he"):
        for page in (ROOT / language).rglob("*.html"):
            if '<html lang=' in page.read_text(encoding="utf-8") and 'dir="rtl"' not in page.read_text(encoding="utf-8"):
                errors.append(f"{page.relative_to(ROOT)}: RTL direction missing")
    manifest = json.loads((ROOT / "data/media-release-manifest.json").read_text())
    # The preview audit verifies the disclosure and exact images on each page.
    # Check the checksum here as well before accepting a page-specific preview.
    from audit_preview_assets import verify_asset
    previews = json.loads((ROOT / "data/record-picker-preview-assets.json").read_text())
    for page in pages:
        for figure in re.findall(r'<figure\b.*?</figure>', page.read_text(), re.DOTALL):
            source = re.search(r'<img\b[^>]*src="/?(assets/screenshots/v301/[^"]+)"', figure)
            if source and source.group(1) in manifest["assets"]:
                version = manifest["assets"][source.group(1)]["version"]
                caption = re.search(r'<figcaption\b[^>]*>(.*?)</figcaption>', figure, re.DOTALL)
                if not caption or f"Record Picker {version} ·" not in caption.group(1):
                    errors.append(f"{page.relative_to(ROOT)}: screenshot caption differs from verified version {version}")
        for source in re.findall(r'<img\b[^>]*src="([^"]*assets/screenshots/[^"]+)"', page.read_text()):
            asset = source[source.index("assets/screenshots/"):]
            relative = page.relative_to(ROOT).as_posix()
            if asset in previews["page_assets"].get(relative, ()):
                issue = verify_asset(ROOT / asset, previews["assets"][asset])
                if issue:
                    errors.append(f"{relative}: {issue} {asset}")
                continue
            if asset not in manifest["assets"]:
                errors.append(f"{page.relative_to(ROOT)}: screenshot without verified provenance {asset}")
            elif tuple(map(int, manifest["assets"][asset]["version"].split("."))) < (3, 0):
                errors.append(f"{page.relative_to(ROOT)}: screenshot predates version 3.0")
    if errors:
        print("\n".join(errors[:100]))
        raise SystemExit(f"Quality audit failed with {len(errors)} error(s).")
    print(
        f"OK: {len(pages)} HTML pages, {content_pages} content pages, "
        f"{homes} compact localized homes, {release_pages} versioned cards, "
        f"release phase {PUBLICATION_PHASE}."
    )


if __name__ == "__main__":
    main()
