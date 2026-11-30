# -*- coding: utf-8 -*-
"""
build.py — Static site generator for Al Jawareh Auto Spare Parts.

Reads content from data.py and writes a complete static website into dist/.
Pure HTML + modern CSS + vanilla JS. No frameworks, no runtime dependencies.

Usage:
    python3 build.py
Then commit the whole repo (including dist/) and let cPanel deploy dist/ to
public_html via .cpanel.yml.  See README.md.
"""

import os
import re
import json
import shutil
import html as _html
from datetime import date
from urllib.parse import quote

from data import SITE, BRANDS, CATEGORIES, LOCATIONS, FAQS, POSTS
try:
    from data import BRANCH_1
except ImportError:
    BRANCH_1 = None
try:
    from data import GOOGLE_ADS
except ImportError:
    GOOGLE_ADS = {}
try:
    from data import FITMENT, SYMPTOMS, GUIDES_FOR
except ImportError:
    FITMENT, SYMPTOMS, GUIDES_FOR = {}, {}, {}
ADS_ID = (GOOGLE_ADS.get("tag_id") or "").strip()
import theme
import hashlib
import sys


def _asset_version():
    h = hashlib.sha1()
    for part in (theme.STYLE_CSS, theme.MAIN_JS, theme.FAVICON_SVG):
        h.update(part.encode("utf-8"))
    for d in (getattr(theme, "SITE_IMAGES_B64", {}), getattr(theme, "BRAND_LOGOS_B64", {})):
        for k in sorted(d):
            h.update(k.encode("utf-8"))
            h.update(d[k].encode("utf-8"))
    return h.hexdigest()[:10]


ASSET_VER = _asset_version()
FONT_VER = hashlib.sha1("".join(sorted(getattr(theme, "FONTS_B64", {}).values())).encode("ascii")).hexdigest()[:8]

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
ASSETS_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
TODAY = date.today().isoformat()

# Collected for sitemap.xml as we write pages.
PAGES = []

# Every image that actually exists in the build (filled by copy_assets). Pages only
# reference files in here, so the site never requests a missing image.
AVAILABLE_IMAGES = set()

# Quick lookups
BRAND_BY_SLUG = {b["slug"]: b for b in BRANDS}
CAT_BY_SLUG = {c["slug"]: c for c in CATEGORIES}
POST_BY_SLUG = {p["slug"]: p for p in POSTS}


# ---------------------------------------------------------------------------
# SVG ICONS (inline, currentColor, no manufacturer trademarks)
# ---------------------------------------------------------------------------
ICONS = {
    'engine': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M5 13H3v-3h2V8h3l2-2h4v2h3l2 2v3h2v3h-2v2l-2 2h-4l-2-2H8l-2 2H5z"/><path d="M8 10v4"/><path d="M14 6v3"/></svg>',
    'suspension': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3h4"/><path d="M12 3v3"/><path d="M8 6h8l-1.5 3H9.5z"/><path d="M12 9c-2 1.4-2 2.6 0 4s2 2.6 0 4"/><path d="M8 21h8l-1.5-3H9.5z"/><path d="M12 18v3"/></svg>',
    'brakes': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="12" r="7.5"/><circle cx="11" cy="12" r="3"/><path d="M18 8.5a4 4 0 0 1 3 3.5v2a1.5 1.5 0 0 1-1.5 1.5H18"/></svg>',
    'filter': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16"/><path d="M7 5v3.5a2 2 0 0 0 .6 1.4L12 14v6"/><path d="M17 5v3.5a2 2 0 0 1-.6 1.4L12 14"/></svg>',
    'electrical': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 5 13h5l-1 9 8-11h-5z"/></svg>',
    'body': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 13l1.6-4.2A3 3 0 0 1 7.4 7h9.2a3 3 0 0 1 2.8 1.8L21 13"/><path d="M2.5 13h19v3.5a1 1 0 0 1-1 1H19a2 2 0 0 1-4 0H9a2 2 0 0 1-4 0H3.5a1 1 0 0 1-1-1z"/><path d="M6.5 15.5h.01M17.5 15.5h.01"/></svg>',
    'transmission': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="7" cy="7" r="2.4"/><circle cx="7" cy="17" r="2.4"/><path d="M7 9.4v5.2"/><path d="M7 7h5a2 2 0 0 1 2 2v0"/><circle cx="16.5" cy="9" r="2.4"/><path d="M16.5 11.4V15a2 2 0 0 1-2 2h-3"/></svg>',
    'cooling': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v20"/><path d="M4.5 6.5 12 11l7.5-4.5"/><path d="M4.5 17.5 12 13l7.5 4.5"/><path d="M12 2 9.5 4M12 2l2.5 2M12 22l-2.5-2M12 22l2.5-2M3 12l2.2-1.3M3 12l2.2 1.3M21 12l-2.2-1.3M21 12l-2.2 1.3"/></svg>',
    'steering': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.4"/><path d="M12 14.4V21M9.9 11 3.7 8.4M14.1 11l6.2-2.6"/></svg>',
    'whatsapp': '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.5 14.4c-.3-.15-1.77-.87-2.04-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.65.07-.3-.15-1.26-.46-2.4-1.48-.89-.79-1.49-1.77-1.66-2.07-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.07-.15-.67-1.62-.92-2.22-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.8.37-.27.3-1.04 1.02-1.04 2.49s1.07 2.89 1.22 3.09c.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49 1.69.62.71.23 1.36.2 1.87.12.57-.09 1.77-.72 2.02-1.42.25-.7.25-1.29.17-1.42-.07-.13-.27-.2-.57-.35zM12.05 21.7h-.01a9.6 9.6 0 0 1-4.9-1.34l-.35-.21-3.64.95.97-3.55-.23-.36a9.56 9.56 0 0 1-1.47-5.1c0-5.29 4.31-9.6 9.61-9.6 2.57 0 4.98 1 6.79 2.82a9.54 9.54 0 0 1 2.81 6.79c0 5.29-4.31 9.6-9.6 9.6zm8.17-17.77A11.5 11.5 0 0 0 12.05.55C5.7.55.55 5.7.55 12.04c0 2.02.53 4 1.54 5.74L.5 23.5l5.86-1.54a11.47 11.47 0 0 0 5.69 1.45h.01c6.35 0 11.5-5.16 11.5-11.5a11.44 11.44 0 0 0-3.34-8.08z"/></svg>',
    'phone': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 3h-2A1.5 1.5 0 0 0 3 4.6C3 13 11 21 19.4 21A1.5 1.5 0 0 0 21 19.5v-2a1 1 0 0 0-.8-1l-3-.6a1 1 0 0 0-1 .4l-.9 1.2a13 13 0 0 1-5.8-5.8l1.2-.9a1 1 0 0 0 .4-1l-.6-3a1 1 0 0 0-1-.8z"/></svg>',
    'location': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 5.5-8 12-8 12s-8-6.5-8-12a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="2.6"/></svg>',
    'clock': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7.5V12l3 1.8"/></svg>',
    'mail': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2.2"/><path d="m4 7 8 5.5L20 7"/></svg>',
    'check': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    'arrow': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h13M13 6l6 6-6 6"/></svg>',
    'chevron': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>',
    'menu': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    'close': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    'search': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/></svg>',
    'shield': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 4.5 5.2v6.1c0 4.6 3.2 7.8 7.5 9.7 4.3-1.9 7.5-5.1 7.5-9.7V5.2z"/><path d="m8.8 12 2.2 2.2 4.2-4.4"/></svg>',
    'truck': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H13a1 1 0 0 1 1 1v9H3z"/><path d="M14 9h3.5a2 2 0 0 1 1.6.8L21 12.5V15h-7z"/><circle cx="7" cy="18" r="1.9"/><circle cx="17.5" cy="18" r="1.9"/></svg>',
    'vin': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="6" width="19" height="12" rx="1.5"/><path d="M6 9v6M9 9l1.5 6L12 9l1.5 6L15 9M18 9v6"/></svg>',
    'quote': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 11h9"/><path d="m14 13 2.5 2.5L22 10"/><path d="M4 16h6"/></svg>',
    'chat': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 20.5 12z"/><path d="M8.5 11h.01M12 11h.01M15.5 11h.01"/></svg>',
    'tag': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 12 22l-9-9V4.5A1.5 1.5 0 0 1 4.5 3H13z"/><circle cx="7.5" cy="7.5" r="1.3"/></svg>',
    'star': '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 2.5 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 18.9 6.1 21l1.1-6.5L2.5 9.9l6.5-.9z"/></svg>',
    'money': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.6"/><path d="M6 9.5v5M18 9.5v5"/></svg>',
    'wrench': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15.2 6.3a4 4 0 0 0-5.3 5L3.5 17.7l2.8 2.8 6.4-6.4a4 4 0 0 0 5-5.3l-2.6 2.6-2.2-2.2z"/></svg>',
    'box': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8.2 12 3 3 8.2m18 0L12 13.4 3 8.2m18 0V16L12 21m0-7.6V21M3 8.2V16l9 5"/></svg>',
    'headset': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 13a8 8 0 0 1 16 0"/><rect x="2.5" y="13" width="4" height="6" rx="1.6"/><rect x="17.5" y="13" width="4" height="6" rx="1.6"/><path d="M20 19a4 4 0 0 1-4 3h-2.5"/></svg>',
    'external': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5"/></svg>',
    'dot': '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="12" r="6"/></svg>',
    'sparkles': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6z"/><path d="M18 14l.8 2.2L21 17l-2.2.8L18 20l-.8-2.2L15 17l2.2-.8z"/></svg>',
    'award': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="9" r="5.5"/><path d="M9 13.5 7.5 21l4.5-2.5L16.5 21 15 13.5"/></svg>',
    'gauge': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15a8 8 0 1 1 16 0"/><path d="M12 15l4-4"/><circle cx="12" cy="15" r="1"/></svg>',
    'layers': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/></svg>',
    'plus': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></svg>',
    'car': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12l1.7-4.5A3 3 0 0 1 7.5 6h9a3 3 0 0 1 2.8 1.5L21 12"/><path d="M2.5 12h19v4.5a1 1 0 0 1-1 1H19a2 2 0 0 1-4 0H9a2 2 0 0 1-4 0H3.5a1 1 0 0 1-1-1z"/><path d="M6.5 15h.01M17.5 15h.01"/></svg>',
    'spark': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/></svg>',
    'refresh': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.6-6.3"/><path d="M21 4v5h-5"/></svg>',
}


def icon(name, cls="ic"):
    svg = ICONS.get(name, "")
    return f'<span class="{cls}" aria-hidden="true">{svg}</span>'


# ---------------------------------------------------------------------------
# SMALL HELPERS
# ---------------------------------------------------------------------------
def low(s):
    """Lowercase for mid-sentence use, keeping acronyms like AC, EAS, DSG intact."""
    return " ".join(w if (len(w) > 1 and w.isupper()) else w.lower() for w in str(s).split(" "))


def esc(s):
    return _html.escape(str(s), quote=True)


def abs_url(path):
    if not path:
        return SITE["base_url"] + "/"
    if str(path).startswith("http"):
        return path
    return SITE["base_url"].rstrip("/") + path


def wa_link(text):
    return f'https://wa.me/{SITE["whatsapp"]}?text={quote(text)}'


WA_GENERIC = "Hello Al Jawareh Auto Spare Parts, I'd like to enquire about a spare part."


# WhatsApp buttons point at an internal /go/ page (blocked in robots.txt) instead of
# wa.me, so SEO crawlers never hammer wa.me (it answers them with 429 "Too Many Requests").
# main.js opens WhatsApp directly on click; the /go/ page forwards anyone else.
WA_GO = {"main": "/go/whatsapp/", "branch-1": "/go/whatsapp-branch-1/"}


def wa_attrs(number=None, message=None, go="main"):
    number = number or SITE["whatsapp"]
    message = message or WA_GENERIC
    return (f'href="{WA_GO[go]}" data-wa-num="{esc(number)}" data-wa-msg="{esc(message)}" '
            f'target="_blank" rel="nofollow noopener"')


def tel_link():
    # always dial in international format (+971...), which works from any phone
    num = "".join(ch for ch in str(SITE["phone_href"]) if ch.isdigit())
    return "tel:+" + num


def media(path, alt, ratio="4x3", label=None, icon_name="box", cls="", logo_brand=None, tag=None):
    """Real photo when it exists in the build; otherwise a designed art panel.
    Never emits a request for a missing file."""
    if path and path in AVAILABLE_IMAGES:
        return (f'<figure class="media media--{ratio} {cls}">'
                f'<img src="{esc(path)}?v={ASSET_VER}" alt="{esc(alt)}" loading="lazy" decoding="async"></figure>')
    if logo_brand:
        centre = f'<span class="art__logo">{brand_logo(logo_brand, "art")}</span>'
    else:
        centre = f'<span class="art__ic">{icon(icon_name, "art__icon")}</span>'
    tag_html = f'<span class="art__tag">{esc(tag)}</span>' if tag else ""
    return (f'<figure class="media media--{ratio} art {cls}" role="img" aria-label="{esc(alt)}">'
            f'<span class="art__grid" aria-hidden="true"></span><span class="art__glow" aria-hidden="true"></span>'
            f'<span class="art__mark" aria-hidden="true">{icon(icon_name, "art__watermark")}</span>'
            f'{centre}{tag_html}</figure>')


def logo_slot(brand, size="md"):
    """Brand logo upload slot — shows the marque name as text until a logo file is added.
    No manufacturer logos are reproduced."""
    slug = brand["slug"]
    name = brand["name"]
    return (
        f'<span class="logoslot logoslot--{size} ph" data-ph title="{esc(name)}">'
        f'<img src="/assets/images/brands/{slug}-logo.svg" alt="{esc(name)} logo" loading="lazy" '
        f'onload="this.closest(\'[data-ph]\').classList.add(\'is-loaded\')" '
        f'onerror="this.closest(\'[data-ph]\').classList.add(\'is-fallback\')">'
        f'<span class="logoslot__text" aria-hidden="true">{esc(name)}</span>'
        f'</span>'
    )


def monogram(name):
    """Neutral text initials used as a placeholder tile in dense grids (not a logo)."""
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name) if w]
    if len(words) >= 2:
        m = (words[0][0] + words[1][0]).upper()
    elif words:
        m = words[0][:2].upper()
    else:
        m = "?"
    return f'<span class="mono" aria-hidden="true">{esc(m)}</span>'


def brand_logo(b, size="sm"):
    """Real brand logo on a white badge; clean name badge if no logo file exists."""
    slug, name = b["slug"], b["name"]
    path = f"/assets/images/brands/{slug}-logo.png"
    if path in AVAILABLE_IMAGES:
        dims = getattr(theme, "BRAND_LOGO_DIMS", {}).get(slug)
        wh = f' width="{dims[0]}" height="{dims[1]}"' if dims else ""
        return (f'<span class="blogo blogo--{size} is-loaded" title="{esc(name)}">'
                f'<img src="{path}?v={ASSET_VER}" alt="{esc(name)} logo"{wh} loading="lazy" decoding="async"></span>')
    return (f'<span class="blogo blogo--{size} is-fallback" title="{esc(name)}">'
            f'<span class="blogo__text">{esc(name)}</span></span>')


def title_of_brand_cat(brand, cat, loc="Sharjah & UAE"):
    return f'{brand["name"]} {cat["name"]}'


# ---------------------------------------------------------------------------
# JSON-LD SCHEMA BUILDERS
# ---------------------------------------------------------------------------
def store_schema():
    a = SITE["address"]
    obj = {
        "@context": "https://schema.org",
        "@type": "AutoPartsStore",
        "@id": SITE["base_url"] + "/#store",
        "name": SITE["name"],
        "url": SITE["base_url"] + "/",
        "image": abs_url(SITE["og_image"]),
        "telephone": SITE["phone_intl"],
        "email": SITE["email"],
        "priceRange": SITE["price_range"],
        "currenciesAccepted": "AED",
        "paymentAccepted": "Cash, Card, Bank Transfer",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": a["line1"] + ", " + a["line2"],
            "addressLocality": a["city"],
            "addressRegion": a["region"],
            "addressCountry": a["country_code"],
        },
        "geo": {
            "@type": "GeoCoordinates",
            "latitude": SITE["geo"]["lat"],
            "longitude": SITE["geo"]["lng"],
        },
        "areaServed": [{"@type": "City", "name": l["name"]} for l in LOCATIONS],
        "openingHoursSpecification": [
            {
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": h["days"],
                "opens": h["opens"],
                "closes": h["closes"],
            }
            for h in SITE["hours_schema"]
        ],
    }
    obj["logo"] = abs_url("/assets/images/site/logo.png")
    obj["hasMap"] = "https://www.google.com/maps/search/?api=1&query=" + quote(SITE["maps_query"])
    obj["brand"] = [{"@type": "Brand", "name": br["name"]} for br in BRANDS]
    obj["hasOfferCatalog"] = {
        "@type": "OfferCatalog",
        "name": "Genuine & OEM auto spare parts",
        "itemListElement": [
            {"@type": "OfferCatalog", "name": c["name"], "url": abs_url(f'/parts/{c["slug"]}/')}
            for c in CATEGORIES
        ],
    }
    if SITE.get("landline_href"):
        obj["contactPoint"] = [{"@type": "ContactPoint", "telephone": "+" + SITE["landline_href"],
                                "contactType": "customer service", "areaServed": "AE"}]
    if BRANCH_1:
        obj["department"] = [{"@id": abs_url("/" + BRANCH_1["slug"] + "/") + "#store"}]
    sameas = [v for v in SITE["social"].values() if v]
    if sameas:
        obj["sameAs"] = sameas
    return obj


def breadcrumb_schema(items):
    elements = []
    for i, (label, path) in enumerate(items, start=1):
        el = {"@type": "ListItem", "position": i, "name": label}
        if path:
            el["item"] = abs_url(path)
        elements.append(el)
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": elements,
    }


def faq_schema(faqs):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faqs
        ],
    }


def article_schema(post):
    return {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": post["excerpt"],
        "datePublished": post["date"],
        "dateModified": post["date"],
        "image": abs_url(f'/assets/images/blog/{post["slug"]}.jpg'
                         if f'/assets/images/blog/{post["slug"]}.jpg' in AVAILABLE_IMAGES else SITE["og_image"]),
        "author": {"@type": "Organization", "name": SITE["name"]},
        "publisher": {
            "@type": "Organization",
            "name": SITE["name"],
            "logo": {"@type": "ImageObject", "url": abs_url("/assets/images/site/logo.png")},
        },
        "mainEntityOfPage": abs_url(f'/blog/{post["slug"]}/'),
    }


def fit_title(t, n=60):
    """Keep titles inside Google's ~60-char display width, shortening progressively."""
    segs = t.split(" | ")
    while len(" | ".join(segs)) > n and len(segs) > 2:
        segs.pop(-2)
    if len(" | ".join(segs)) > n and len(segs) > 1 and segs[-1].startswith("Al Jawareh"):
        segs[-1] = "Al Jawareh"
    if len(" | ".join(segs)) > n:
        segs[0] = segs[0].replace(" in Sharjah & the UAE", " in Sharjah").replace(" in Sharjah & UAE", " in Sharjah")
    if len(" | ".join(segs)) > n and len(segs) > 1:
        segs = segs[:1]
    return " | ".join(segs)


def clip_desc(d, n=158):
    d = " ".join(str(d).split())
    if len(d) <= n:
        return d
    cut = d[:n - 1].rsplit(" ", 1)[0].rstrip(",;:-–— ")
    return cut + "…"


def jsonld_tags(objs):
    out = ""
    for o in objs:
        out += '<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False) + "</script>\n"
    return out


# ---------------------------------------------------------------------------
# HEAD + PAGE SHELL
# ---------------------------------------------------------------------------
def _ads_js():
    """Google tag bootstrap (external file, so the strict CSP needs no 'unsafe-inline')."""
    if not ADS_ID:
        return ""
    sends = {k: ADS_ID + "/" + v.strip() for k, v in (GOOGLE_ADS.get("conversions") or {}).items() if v and v.strip()}
    return ("/* Google Ads tag, generated by build.py from data.py GOOGLE_ADS */\n"
            "window.dataLayer = window.dataLayer || [];\n"
            "function gtag(){dataLayer.push(arguments);}\n"
            "window.gtag = gtag;\n"
            "gtag('js', new Date());\n"
            "gtag('config', " + json.dumps(ADS_ID) + ");\n"
            "window.AJ_ADS = " + json.dumps(sends) + ";\n"
            "window.AJ_ADS_VALUE = " + json.dumps({"value": GOOGLE_ADS.get("value"), "currency": GOOGLE_ADS.get("currency")}) + ";\n")


ADS_JS = _ads_js()
ADS_VER = hashlib.md5(ADS_JS.encode("utf-8")).hexdigest()[:10] if ADS_JS else ""


def ads_head():
    if not ADS_JS:
        return ""
    return (f'<script src="/assets/js/site-init.js?v={ADS_VER}" defer></script>\n'
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(ADS_ID)}"></script>\n')


def csp_policy():
    g = ADS_JS != ""
    G_SCRIPT = (" https://www.googletagmanager.com https://*.googletagmanager.com https://www.googleadservices.com"
                " https://googleads.g.doubleclick.net https://www.google.com https://tagassistant.google.com")
    G_IMG = (" https://www.googletagmanager.com https://googleads.g.doubleclick.net https://www.googleadservices.com"
             " https://www.google.com https://www.google.ae https://*.google-analytics.com https://ssl.gstatic.com https://www.gstatic.com")
    G_CONNECT = (" https://www.googletagmanager.com https://www.google.com https://www.google.ae https://googleads.g.doubleclick.net"
                 " https://www.googleadservices.com https://pagead2.googlesyndication.com https://*.google-analytics.com https://*.analytics.google.com"
                 " https://*.googletagmanager.com https://tagassistant.google.com")
    G_FRAME = " https://www.googletagmanager.com https://td.doubleclick.net https://bid.g.doubleclick.net https://tagassistant.google.com"
    return ("default-src 'self'; "
            "script-src 'self'" + (G_SCRIPT if g else "") + "; "
            "style-src 'self'; "
            "img-src 'self' data:" + (G_IMG if g else "") + "; "
            "font-src 'self'; "
            "connect-src 'self'" + (G_CONNECT if g else "") + "; "
            "frame-src https://maps.google.com https://www.google.com" + (G_FRAME if g else "") + "; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'; upgrade-insecure-requests")


def render_head(title, description, path, jsonld_objs, og_type="website", image=None, preload=""):
    title = fit_title(title)
    description = clip_desc(description)
    canonical = abs_url(path)
    if image and image not in AVAILABLE_IMAGES:
        image = None
    img = abs_url(image or SITE["og_image"])
    og_dims = ('<meta property="og:image:width" content="1200">\n'
               '<meta property="og:image:height" content="630">\n') if not image else ""
    lat, lng = SITE["geo"]["lat"], SITE["geo"]["lng"]
    return f"""<!DOCTYPE html>
<html lang="en-AE">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="theme-color" content="#12332B">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="format-detection" content="telephone=no">
<meta name="geo.region" content="AE-SH">
<meta name="geo.placename" content="Sharjah">
<meta name="geo.position" content="{lat};{lng}">
<meta name="ICBM" content="{lat}, {lng}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(SITE['name'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(img)}">
{og_dims}<meta property="og:image:alt" content="{esc(SITE['name'])}">
<meta property="og:locale" content="en_AE">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(img)}">
<link rel="icon" href="/favicon.ico?v={ASSET_VER}" sizes="48x48">
<link rel="icon" href="/assets/images/site/favicon-32.png?v={ASSET_VER}" type="image/png" sizes="32x32">
<link rel="icon" href="/assets/images/site/icon-192.png?v={ASSET_VER}" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/assets/images/site/apple-touch-icon.png?v={ASSET_VER}">
<link rel="manifest" href="/site.webmanifest">
<link rel="preload" href="/assets/fonts/archivo-var.woff2?v={FONT_VER}" as="font" type="font/woff2" crossorigin>
{preload}<link rel="stylesheet" href="/assets/css/style.css?v={ASSET_VER}">
{jsonld_tags(jsonld_objs)}{ads_head()}</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
"""


def render_page(title, description, path, body, jsonld_objs, active="", og_type="website", image=None,
                priority="0.7", changefreq="monthly", lastmod=None, preload=""):
    doc = (
        render_head(title, description, path, jsonld_objs, og_type, image, preload)
        + nav(active)
        + f'<main id="main">{body}</main>'
        + footer()
        + whatsapp_widget()
        + '<script src="/assets/js/main.js?v=' + ASSET_VER + '" defer></script>\n</body>\n</html>\n'
    )
    write_page(path, doc, priority=priority, changefreq=changefreq, lastmod=lastmod)


def write_page(path, doc, priority="0.7", changefreq="monthly", lastmod=None):
    # path like "/brands/range-rover/" -> dist/brands/range-rover/index.html
    rel = path.strip("/")
    if rel == "":
        out_dir = DIST
    else:
        out_dir = os.path.join(DIST, *rel.split("/"))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    PAGES.append({"loc": abs_url(path if path.endswith("/") or path == "/" else path + "/"),
                  "priority": priority, "changefreq": changefreq, "lastmod": lastmod or TODAY})



def _search_index():
    rows = []
    for br in BRANDS:
        rows.append({"t": br["name"] + " parts", "u": f"/brands/{br['slug']}/", "k": "Brand",
                     "m": " ".join(br.get("models", [])), "x": " ".join([br["origin"]] + br.get("popular", []))})
    for c in CATEGORIES:
        rows.append({"t": c["name"], "u": f"/parts/{c['slug']}/", "k": "Parts", "x": " ".join([c["short"]] + c["items"])})
    for br in BRANDS:
        for c in CATEGORIES:
            rows.append({"t": f"{br['name']} {low(c['name'])}", "u": f"/brands/{br['slug']}/{c['slug']}/", "k": "Parts",
                         "x": " ".join([c["short"]] + c["items"][:4] + br.get("models", [])[:6])})
    for p in POSTS:
        rows.append({"t": p["title"], "u": f"/blog/{p['slug']}/", "k": "Guide", "x": p["category"] + " " + p["excerpt"]})
    for l in LOCATIONS:
        rows.append({"t": "Parts delivery in " + l["name"], "u": f"/locations/{l['slug']}/", "k": "Area", "x": " ".join(l.get("areas", []))})
    rows += [
        {"t": "Request a part", "u": "/request-a-part/", "k": "Page", "x": "quote order whatsapp vin enquiry price"},
        {"t": "Branch 1, Al Sajaa", "u": "/branch-1/", "k": "Page", "x": "branch al sajaa tasheel roundabout al safi medical center mosque new auto spare parts 058 251 7009 range rover land rover jaguar bmw mercedes"},
        {"t": "Contact and opening hours", "u": "/contact/", "k": "Page", "x": "phone call address map location hours directions"},
        {"t": "Questions and answers", "u": "/faq/", "k": "Page", "x": "faq warranty delivery payment returns genuine oem"},
        {"t": "About Al Jawareh", "u": "/about/", "k": "Page", "x": "about shop story sharjah"},
    ]
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":"))


SEARCH_JSON = _search_index()
SEARCH_URL = "/assets/search.json?v=" + hashlib.sha1(SEARCH_JSON.encode("utf-8")).hexdigest()[:10]

# ---------------------------------------------------------------------------
# HEADER / NAV
# ---------------------------------------------------------------------------
def nav(active=""):
    def act(key):
        return " is-active" if active == key else ""

    brand_links = "".join(
        f'<a class="mega__item mega__item--brand" href="/brands/{b["slug"]}/">'
        f'{brand_logo(b, "mega")}'
        f'<span><span class="mega__name">{esc(b["name"])}</span>'
        f'<span class="mega__sub">{esc(b["origin"])}</span></span></a>'
        for b in BRANDS
    )
    cat_links = "".join(
        f'<a class="mega__item mega__item--icon" href="/parts/{c["slug"]}/">'
        f'{icon(c["icon"], "mega__ic")}'
        f'<span><span class="mega__name">{esc(c["name"])}</span>'
        f'<span class="mega__sub">{esc(c["short"])}</span></span></a>'
        for c in CATEGORIES
    )
    m_brands = "".join(f'<a href="/brands/{b["slug"]}/">{esc(b["name"])}</a>' for b in BRANDS)
    m_parts = "".join(f'<a href="/parts/{c["slug"]}/">{esc(c["name"])}</a>' for c in CATEGORIES)
    maps = "https://www.google.com/maps/search/?api=1&query=" + quote(SITE["maps_query"])
    a = SITE["address"]

    return f"""<header class="site-header" data-header>
  <div class="topbar">
    <div class="container topbar__inner">
      <div class="hours">
        <button type="button" class="status" data-hours-status data-hours-toggle aria-expanded="false" aria-controls="hours-pop">
          <span class="status__dot" aria-hidden="true"></span>
          <span class="status__text" aria-live="polite"><b class="status__label">Open</b> <span class="status__detail">Sat to Thu</span></span>
          {icon('chevron','ic ic--xs')}
        </button>
        <div class="hours__pop" id="hours-pop" data-hours-pop hidden>
          <p class="hours__t">Opening hours</p>
          <ul class="hours__list">
            <li data-days="sat-thu"><span>Saturday to Thursday</span><span>8 AM to 1 PM<br>4 PM to 9 PM</span></li>
            <li data-days="fri"><span>Friday</span><span>Closed</span></li>
          </ul>
          <p class="hours__note">Afternoon break from 1 PM to 4 PM. All times are UAE time.</p>
          <a class="hours__link" href="{maps}" target="_blank" rel="noopener">{icon('location','ic ic--sm')} Get directions to the shop</a>
        </div>
      </div>
      <span class="topbar__sep" aria-hidden="true"></span>
      <a class="topbar__item topbar__link topbar__loc" href="{maps}" target="_blank" rel="noopener" title="{esc(a['line1'])}, {esc(a['line2'])}, {esc(a['city'])}">{icon('location','ic ic--sm')} Shop #4, {esc(a['line2'])}, {esc(a['city'])}</a>
      <span class="topbar__spacer"></span>
      <span class="topbar__item topbar__note">{icon('truck','ic ic--sm')} Delivery across the UAE</span>
      <a class="topbar__item topbar__link topbar__wa" {wa_attrs()}>{icon('whatsapp','ic ic--sm')} WhatsApp</a>
      <a class="topbar__item topbar__link topbar__dir" href="{maps}" target="_blank" rel="noopener" aria-label="Directions to the shop">{icon('location','ic ic--sm')}<span class="topbar__dir-t">Directions</span></a>
      <a class="topbar__item topbar__link topbar__tel" href="{tel_link()}" aria-label="Call {esc(SITE['phone_display'])}">{icon('phone','ic ic--sm')}<span class="topbar__tel-t">{esc(SITE['phone_display'])}</span></a>
    </div>
  </div>
  <div class="nav">
    <div class="container nav__inner">
      <a class="brand" href="/" aria-label="{esc(SITE['name'])} home">
        <picture class="brand__pic"><source srcset="/assets/images/site/logo-full-520.webp?v={ASSET_VER} 520w, /assets/images/site/logo-full.webp?v={ASSET_VER} 1040w" sizes="(min-width: 1201px) 260px, 204px" type="image/webp"><img class="brand__logo" src="/assets/images/site/logo-full.png?v={ASSET_VER}" alt="{esc(SITE['name'])}" width="1040" height="225"></picture>
      </a>
      <nav class="nav__links" aria-label="Primary navigation">
        <a class="nav__link{act('home')}" href="/">Home</a>
        <div class="nav__group has-mega">
          <button type="button" class="nav__link nav__toggle{act('brands')}" aria-expanded="false" aria-haspopup="true">Brands {icon('chevron','ic ic--xs')}</button>
          <div class="mega mega--brands" role="menu">
            <div class="mega__main">
              <div class="mega__grid">{brand_links}</div>
              <a class="mega__all" href="/brands/">All brands</a>
            </div>
            <a class="mega__feature" href="/brands/range-rover/">
              <img src="/assets/images/site/shop-counter.webp?v={ASSET_VER}" alt="" width="720" height="465" loading="lazy" decoding="async">
              <span class="mega__feature-t">Range Rover and Land Rover specialists</span>
              <span class="mega__feature-p">Air suspension, cooling and engine parts on the shelf in Sharjah.</span>
            </a>
          </div>
        </div>
        <div class="nav__group has-mega">
          <button type="button" class="nav__link nav__toggle{act('parts')}" aria-expanded="false" aria-haspopup="true">Parts {icon('chevron','ic ic--xs')}</button>
          <div class="mega mega--parts" role="menu">
            <div class="mega__grid mega__grid--icon">{cat_links}</div>
            <div class="mega__foot">
              <a class="mega__all" href="/parts/">All part categories</a>
              <span class="mega__vin">Know your VIN? We'll match the exact part number.
                <button type="button" class="btn btn--wa btn--sm" data-enquiry-open>{icon('whatsapp','ic ic--sm')}<span>Send your VIN</span></button></span>
            </div>
          </div>
        </div>
        <a class="nav__link{act('branch')}" href="/branch-1/">Branch 1</a>
        <a class="nav__link{act('contact')}" href="/contact/">Contact</a>
      </nav>
      <div class="nav__cta">
        <button type="button" class="nav__search" data-search-open aria-label="Search brands and parts (press /)" aria-expanded="false" aria-controls="site-search">{icon('search','ic')}</button>
        <a class="btn btn--ghost btn--sm nav__call" href="{tel_link()}" aria-label="Call {esc(SITE['phone_display'])}">{icon('phone','ic ic--sm')}<span class="nav__call-t">Call</span></a>
        <button type="button" class="btn btn--wa btn--sm nav__req" data-enquiry-open>{icon('whatsapp','ic ic--sm')}<span>Request a part</span></button>
        <button type="button" class="nav__burger" data-menu-open aria-label="Open menu" aria-expanded="false">{icon('menu','ic')}</button>
      </div>
    </div>
  </div>
  <div class="search" id="site-search" data-search data-search-src="{SEARCH_URL}" hidden>
    <div class="search__scrim" data-search-close></div>
    <div class="search__panel">
      <div class="container">
        <div class="search__box">
          {icon('search','ic')}
          <input type="search" class="search__input" data-search-input placeholder="Search a brand, part or model, or paste your VIN"
            autocomplete="off" spellcheck="false" role="combobox" aria-expanded="true" aria-controls="search-results" aria-autocomplete="list" aria-label="Search the site">
          <button type="button" class="search__close" data-search-close aria-label="Close search">Esc</button>
        </div>
        <ul class="search__results" id="search-results" role="listbox" data-search-results></ul>
        <p class="search__hint">Try <b>Defender</b>, <b>water pump</b>, <b>BMW brakes</b>, or paste a 17-character VIN.</p>
      </div>
    </div>
  </div>
  <div class="mobile" data-mobile hidden>
    <div class="mobile__scrim" data-menu-close></div>
    <div class="mobile__panel">
      <div class="mobile__head">
        <picture class="brand__pic"><source srcset="/assets/images/site/logo-full-520.webp?v={ASSET_VER} 520w, /assets/images/site/logo-full.webp?v={ASSET_VER} 1040w" sizes="(min-width: 1201px) 260px, 204px" type="image/webp"><img class="brand__logo" src="/assets/images/site/logo-full.png?v={ASSET_VER}" alt="{esc(SITE['name'])}" width="1040" height="225"></picture>
        <button type="button" class="mobile__close" data-menu-close aria-label="Close menu">{icon('close','ic')}</button>
      </div>
      <div class="mobile__status"><span class="status" data-hours-status><span class="status__dot" aria-hidden="true"></span><span class="status__text"><b class="status__label">Open</b> <span class="status__detail">Sat to Thu</span></span></span></div>
      <div class="mobile__body">
        <a class="mobile__link" href="/">Home</a>
        <details class="mobile__acc"><summary>Brands {icon('chevron','ic ic--xs')}</summary><div class="mobile__sub">{m_brands}<a href="/brands/">All brands</a></div></details>
        <details class="mobile__acc"><summary>Parts {icon('chevron','ic ic--xs')}</summary><div class="mobile__sub">{m_parts}<a href="/parts/">All part categories</a></div></details>
        <a class="mobile__link" href="/branch-1/">Branch 1, Al Sajaa</a>
        <a class="mobile__link" href="/contact/">Contact</a>
      </div>
      <div class="mobile__foot">
        <button type="button" class="btn btn--wa btn--block" data-enquiry-open>{icon('whatsapp','ic ic--sm')} Request a part</button>
        <a class="btn btn--ghost-light btn--block" href="{tel_link()}">{icon('phone','ic ic--sm')} {esc(SITE['phone_display'])}</a>
      </div>
    </div>
  </div>
</header>
"""


# Visible breadcrumb bar switched off site-wide. Google still gets the trail from the
# BreadcrumbList structured data (breadcrumb_schema), so search results keep showing it.
SHOW_BREADCRUMBS = False


def breadcrumbs(items):
    """items: list of (label, path|None). Returns HTML string."""
    if not SHOW_BREADCRUMBS:
        return ""
    parts = []
    for i, (label, path) in enumerate(items):
        last = i == len(items) - 1
        if last or not path:
            parts.append(f'<span aria-current="page">{esc(label)}</span>')
        else:
            parts.append(f'<a href="{esc(path)}">{esc(label)}</a>')
    sep = f'<span class="crumbs__sep">{icon("chevron","ic ic--xs")}</span>'
    inner = sep.join(parts)
    return f'<nav class="crumbs" aria-label="Breadcrumb"><div class="container">{inner}</div></nav>'


# ---------------------------------------------------------------------------
# FOOTER
# ---------------------------------------------------------------------------
def footer():
    a = SITE["address"]
    brand_cols = "".join(f'<li><a href="/brands/{b["slug"]}/">{esc(b["name"])}</a></li>' for b in BRANDS)
    cat_cols = "".join(f'<li><a href="/parts/{c["slug"]}/">{esc(c["name"])}</a></li>' for c in CATEGORIES)
    loc_cols = "".join(f'<li><a href="/locations/{l["slug"]}/">{esc(l["name"])}</a></li>' for l in LOCATIONS)
    hours = "".join(f'<li><span>{esc(d)}</span><span>{esc(t)}</span></li>' for d, t in SITE["hours_display"])

    socials = ""
    labels = {"facebook": "Facebook", "instagram": "Instagram", "tiktok": "TikTok",
              "youtube": "YouTube", "google_business": "Google"}
    for key, url in SITE["social"].items():
        if url:
            socials += f'<a class="soc" href="{esc(url)}" target="_blank" rel="noopener" aria-label="{labels.get(key,key)}">{labels.get(key,key)}</a>'

    return f"""<footer class="footer">
  <div class="container footer__grid">
    <div class="footer__col footer__brand">
      <a class="brand brand--footer" href="/">
        <picture class="brand__pic"><source srcset="/assets/images/site/logo-light.webp?v={ASSET_VER}" type="image/webp"><img class="brand__logo" src="/assets/images/site/logo-light.png?v={ASSET_VER}" alt="{esc(SITE['name'])}" width="600" height="412" loading="lazy" decoding="async"></picture>
      </a>
      <p class="footer__blurb">Genuine &amp; OEM spare parts for premium European and American vehicles — supplied across the UAE from our shop in Sharjah.</p>
      <div class="footer__contact">
        <a href="{tel_link()}">{icon('phone','ic ic--sm')} {esc(SITE['phone_display'])}</a>
        <a {wa_attrs()}>{icon('whatsapp','ic ic--sm')} WhatsApp us</a>
        <a href="mailto:{esc(SITE['email'])}">{icon('mail','ic ic--sm')} {esc(SITE['email'])}</a>
        <span>{icon('location','ic ic--sm')} {esc(a['line1'])}, {esc(a['line2'])}, {esc(a['city'])}</span>
      </div>
    </div>
    <div class="footer__col">
      <h2 class="footer__h">Brands</h2>
      <ul class="footer__list">{brand_cols}</ul>
    </div>
    <div class="footer__col">
      <h2 class="footer__h">Parts</h2>
      <ul class="footer__list">{cat_cols}</ul>
    </div>
    <div class="footer__col">
      <h2 class="footer__h">Areas we serve</h2>
      <ul class="footer__list">{loc_cols}<li><a href="/locations/">All areas</a></li></ul>
      <h2 class="footer__h footer__h--mt">Company</h2>
      <ul class="footer__list">
        <li><a href="/about/">About us</a></li>
        <li><a href="/branch-1/">Branch 1, Al Sajaa</a></li>
        <li><a href="/blog/">Blog &amp; guides</a></li>
        <li><a href="/faq/">FAQ</a></li>
        <li><a href="/request-a-part/">Request a part</a></li>
        <li><a href="/contact/">Contact</a></li>
      </ul>
    </div>
    <div class="footer__col">
      <h2 class="footer__h">Opening hours</h2>
      <ul class="footer__hours">{hours}</ul>
      <div class="footer__socials">{socials}</div>
    </div>
  </div>
  <div class="footer__bar">
    <div class="container footer__bar-inner">
      <p>&copy; <span data-year>{date.today().year}</span> {esc(SITE['name'])}. All rights reserved.</p>
      <p class="footer__note">Genuine &amp; OEM parts. Brand names are used for reference only; all trademarks belong to their respective owners.</p>
      <button type="button" class="footer__top" data-scroll-top aria-label="Back to top">{icon('chevron','ic')}<span>Top</span></button>
    </div>
  </div>
</footer>
"""


# ---------------------------------------------------------------------------
# WHATSAPP ENQUIRY ASSISTANT (floating button + drawer) — on every page
# ---------------------------------------------------------------------------
def parts_catalog_json():
    import json as _json
    cat = [{"cat": c["name"], "icon": c["icon"], "items": c["items"]} for c in CATEGORIES]
    return _json.dumps(cat, ensure_ascii=False)


def parts_builder():
    cat_opts = "".join(f'<option value="{esc(c["name"])}">{esc(c["name"])}</option>' for c in CATEGORIES)
    return f"""<div class="pb" data-parts-builder>
      <span class="field__label">Parts you need <b>*</b></span>
      <div class="pb__pickrow">
        <div class="pb__field">
          <select class="pb__select" data-pb-cat aria-label="Part category">
            <option value="" disabled selected>Choose a category</option>{cat_opts}
            <option value="__other">Something else / not sure</option>
          </select>
        </div>
        <div class="pb__field">
          <select class="pb__select" data-pb-part aria-label="Select part" disabled>
            <option value="" disabled selected>Select a category first</option>
          </select>
        </div>
        <button type="button" class="pb__add" data-pb-add aria-label="Add part">{icon('plus','ic ic--sm')}<span>Add</span></button>
      </div>
      <input type="text" class="pb__other" data-pb-other placeholder="Type the exact part or describe the fault" hidden>
      <ul class="pb__list" data-pb-list aria-live="polite"></ul>
      <p class="pb__empty" data-pb-empty>No parts added yet — pick a category and part above, or type your own.</p>
      <input type="hidden" name="parts" data-pb-hidden>
    </div>"""


def whatsapp_widget():
    make_opts = "".join(f'<option value="{esc(b["name"])}">{esc(b["name"])}</option>' for b in BRANDS)
    return f"""<nav class="mbar" aria-label="Quick actions">
  <a class="mbar__btn mbar__btn--call" href="{tel_link()}">{icon('phone','ic ic--sm')}<span>Call</span></a>
  <a class="mbar__btn mbar__btn--chat" {wa_attrs()}>{icon('chat','ic ic--sm')}<span>Chat</span></a>
  <button type="button" class="mbar__btn mbar__btn--wa" data-enquiry-open>{icon('whatsapp','ic ic--sm')}<span>Request a part</span></button>
</nav>
<div class="enquiry" data-enquiry hidden>
  <div class="enquiry__scrim" data-enquiry-close></div>
  <aside class="enquiry__panel" role="dialog" aria-modal="true" aria-labelledby="enq-title">
    <header class="enquiry__head">
      <div>
        <p class="enquiry__eyebrow">{icon('whatsapp','ic ic--sm')} WhatsApp enquiry</p>
        <h2 class="enquiry__title" id="enq-title">Request a part and get a quote</h2>
      </div>
      <button type="button" class="enquiry__close" data-enquiry-close aria-label="Close">{icon('close','ic')}</button>
    </header>
    <p class="enquiry__intro">Add one or more parts to your list, tell us your vehicle, and we'll open WhatsApp with everything ready to send. We confirm the exact parts and quote you.</p>
    <form class="enquiry__form" data-enquiry-form>
      <label class="field"><span>Your name</span><input type="text" name="name" placeholder="e.g. Ahmed" autocomplete="name"></label>
      <div class="field-row">
        <label class="field"><span>Vehicle make <b>*</b></span>
          <select name="make" required>
            <option value="" disabled selected>Select brand</option>
            {make_opts}
            <option value="Other">Other</option>
          </select>
        </label>
        <label class="field"><span>Model</span><input type="text" name="model" placeholder="e.g. Sport / C 200"></label>
      </div>
      <div class="field-row">
        <label class="field"><span>Year</span><input type="text" name="year" inputmode="numeric" placeholder="e.g. 2019"></label>
        <label class="field"><span>VIN / chassis no.</span><input type="text" name="vin" placeholder="Helps us match exactly"></label>
      </div>
      {parts_builder()}
      <label class="field"><span>Notes (optional)</span><textarea name="notes" rows="2" placeholder="Anything else that helps"></textarea></label>
      <button type="submit" class="btn btn--wa btn--block btn--lg">{icon('whatsapp','ic ic--sm')} Send my list on WhatsApp</button>
      <p class="enquiry__fine">No account needed. Opens WhatsApp to <b>{esc(SITE['phone_display'])}</b>.</p>
    </form>
    <script type="application/json" data-parts-catalog>{parts_catalog_json()}</script>
  </aside>
</div>
"""


# ---------------------------------------------------------------------------
# REUSABLE UI SECTIONS
# ---------------------------------------------------------------------------
def section_header(eyebrow, title, sub=None, center=False, light=False):
    l = " sec-head--light" if light else ""
    subhtml = f'<p class="sec-head__sub">{sub}</p>' if sub else ""
    return f'<div class="sec-head{l}"><h2 class="sec-head__title">{title}</h2>{subhtml}</div>'


def btn_enquiry(label, make=None, cls="btn btn--wa", icon_name="whatsapp"):
    data = f' data-make="{esc(make)}"' if make else ""
    return (f'<button type="button" class="{cls}" data-enquiry-open{data}>'
            f'{icon(icon_name,"ic ic--sm")}<span>{esc(label)}</span></button>')


def btn_wa_link(label, message, cls="btn btn--wa", icon_name="whatsapp"):
    return (f'<a class="{cls}" {wa_attrs(message=message)}>'
            f'{icon(icon_name,"ic ic--sm")}<span>{esc(label)}</span></a>')


def hero_quick_form():
    make_opts = "".join(f'<option value="{esc(b["name"])}">{esc(b["name"])}</option>' for b in BRANDS)
    return f"""<form class="quickform" data-quick-form>
      <p class="quickform__title">{icon('vin','ic ic--sm')} Quick part enquiry</p>
      <div class="quickform__fields">
        <select name="make" required aria-label="Vehicle make">
          <option value="" disabled selected>Brand</option>{make_opts}<option value="Other">Other</option>
        </select>
        <input type="text" name="model" placeholder="Model &amp; year" aria-label="Model and year">
        <input type="text" name="part" placeholder="Part or fault" required aria-label="Part needed">
      </div>
      <button type="submit" class="btn btn--wa btn--block">{icon('whatsapp','ic ic--sm')} Get a quote on WhatsApp</button>
      <span class="quickform__hint">Prefer the full form? <button type="button" class="linkbtn" data-enquiry-open>Open the request assistant</button></span>
    </form>"""


def brand_card(b):
    return (f'<a class="btile" href="/brands/{b["slug"]}/">{brand_logo(b, "tile")}'
            f'<span class="btile__name">{esc(b["name"])}</span>'
            f'<span class="btile__sub">{esc(b["origin"])}</span></a>')


def brands_grid(limit=None, ids=None):
    items = BRANDS if ids is None else [BRAND_BY_SLUG[i] for i in ids]
    if limit:
        items = items[:limit]
    return f'<div class="bwall">{"".join(brand_card(b) for b in items)}</div>'


def category_card(c, brand=None):
    href = f'/brands/{brand["slug"]}/{c["slug"]}/' if brand else f'/parts/{c["slug"]}/'
    name = f'{brand["name"]} {low(c["name"])}' if brand else c["name"]
    ex = c["items"][:3]
    def _lc(x):  # lowercase the first letter, but leave acronyms (EAS, DSG, ABS) alone
        return x if (len(x) > 1 and x[1].isupper()) else x[0].lower() + x[1:]
    parts = ", ".join([ex[0]] + [_lc(x) for x in ex[1:]])
    return (f'<a class="crow" href="{href}">'
            f'<span class="crow__ic">{icon(c["icon"], "crow__icon")}</span>'
            f'<span class="crow__name">{esc(name)}</span>'
            f'<span class="crow__parts">{esc(parts)}</span>'
            f'<span class="crow__cta">View parts</span></a>')


def categories_grid(brand=None, limit=None):
    items = CATEGORIES[:limit] if limit else CATEGORIES
    return f'<div class="clist">{"".join(category_card(c, brand) for c in items)}</div>'


def features_why():
    feats = [
        ("shield", "Genuine &amp; OEM only",
         "Manufacturer parts and top OEM suppliers — Bosch, Mahle, ATE, Sachs. No mystery-brand gambles."),
        ("vin", "VIN-matched accuracy",
         "Send your chassis number and we match the exact part number, so it fits the first time."),
        ("truck", "Fast UAE-wide delivery",
         "Based in Sharjah, delivering to Dubai, Ajman, Abu Dhabi and beyond — often same or next day."),
        ("money", "Fair, honest pricing",
         "Genuine and OEM side by side, so you choose the right balance of budget and quality."),
        ("headset", "Real parts expertise",
         "We know these cars — from Range Rover air suspension to BMW cooling. Ask us anything."),
        ("box", "Hard-to-find parts sourced",
         "Not on the shelf? We source it through our supplier network with a realistic timeline."),
    ]
    cards = "".join(
        f'<div class="feature"><span class="feature__ic">{icon(i,"feature__icon")}</span>'
        f'<h3 class="feature__t">{t}</h3><p class="feature__p">{p}</p></div>'
        for i, t, p in feats
    )
    return f'<div class="grid grid--features">{cards}</div>'


def steps_order():
    steps = [
        ("Send us the details", "Send your make, model, year, VIN and the part you need, or just describe the fault.", "chat"),
        ("We source &amp; quote", "We confirm the exact part, tell you whether it's genuine or OEM, and send you a clear price. No obligation.", "quote"),
        ("You approve", "Happy with the part and price? Give us the go-ahead and choose delivery or collection.", "check"),
        ("Delivered or collected", "Collect from our Sharjah shop, or we deliver anywhere in the UAE — often same or next day.", "truck"),
    ]
    items = "".join(
        f'<li class="step"><span class="step__num">{n}</span>'
        f'<span class="step__ic">{icon(i,"step__icon")}</span>'
        f'<h3 class="step__t">{t}</h3><p class="step__p">{p}</p></li>'
        for n, (t, p, i) in enumerate(steps, start=1)
    )
    return f'<ol class="steps">{items}</ol>'


def faq_block(faqs, eyebrow="FAQ", title="Common questions", center=False):
    items = "".join(
        f'<details class="faq"><summary class="faq__q">{esc(q)}{icon("chevron","faq__chev")}</summary>'
        f'<div class="faq__a"><p>{esc(a)}</p></div></details>'
        for q, a in faqs
    )
    return (f'<div class="faqs">{section_header(eyebrow, title, center=center)}'
            f'<div class="faqs__list">{items}</div></div>')


# Curated high-intent brand x category internal links (SEO)
POPULAR_COMBOS = [
    ("range-rover", "suspension-air-struts"), ("range-rover", "brakes"),
    ("land-rover", "engine-parts"), ("mercedes-benz", "suspension-air-struts"),
    ("mercedes-benz", "brakes"), ("bmw", "cooling-ac"), ("bmw", "brakes"),
    ("audi", "transmission-drivetrain"), ("audi", "engine-parts"),
    ("porsche", "brakes"), ("volkswagen", "filters-service-parts"),
    ("jaguar", "engine-parts"), ("gmc", "suspension-air-struts"),
    ("mercedes-benz", "filters-service-parts"), ("range-rover", "cooling-ac"),
    ("porsche", "suspension-air-struts"),
]


def popular_links():
    groups = []
    for bs, cs in POPULAR_COMBOS:
        for g in groups:
            if g[0] == bs:
                g[1].append(cs)
                break
        else:
            groups.append([bs, [cs]])
    order = [bb["slug"] for bb in BRANDS]
    groups.sort(key=lambda g: order.index(g[0]) if g[0] in order else 99)
    cols = []
    for bs, cats in groups:
        bn = BRAND_BY_SLUG[bs]["name"]
        links = "".join(
            f'<li><a href="/brands/{bs}/{cs}/">{esc(bn)} {esc(low(CAT_BY_SLUG[cs]["name"]))}</a></li>' for cs in cats)
        cols.append(f'<div class="popdir__col"><h3 class="popdir__h"><a href="/brands/{bs}/">{esc(bn)}</a></h3>'
                    f'<ul class="popdir__list">{links}</ul></div>')
    return f'<div class="popdir">{"".join(cols)}</div>'


def coverage_block():
    chips = "".join(f'<a class="areachip" href="/locations/{l["slug"]}/">{esc(l["name"])}</a>' for l in LOCATIONS)
    return f"""<div class="coverage">
      <div class="coverage__text">
        {section_header('UAE-wide', 'Delivering parts across the Emirates')}
        <p>We're based in Industrial Area 12, Sharjah, and deliver genuine &amp; OEM parts right across the UAE. Nearby emirates are often same or next day.</p>
        <div class="areachips">{chips}</div>
        <p class="coverage__more"><a class="xlink" href="/locations/">All delivery areas</a></p>
      </div>
      <div class="coverage__map">
        <iframe title="Al Jawareh Auto Spare Parts location" loading="lazy" referrerpolicy="no-referrer-when-downgrade"
          src="https://maps.google.com/maps?q={quote(SITE['maps_query'])}&output=embed"></iframe>
      </div>
    </div>"""


def guides_for(keys, limit=3):
    """Posts mapped to the given brand/category slugs, topped up with the general guides."""
    seen, out = set(), []
    for k in list(keys) + ["_default"]:
        for slug in GUIDES_FOR.get(k, []):
            if slug not in seen and slug in POST_BY_SLUG:
                seen.add(slug)
                out.append(POST_BY_SLUG[slug])
    return out[:limit]


def related_guides(keys, heading="Guides worth reading", limit=3, compact=False):
    posts = guides_for(keys, limit)
    if not posts:
        return ""
    if compact:
        links = "".join(f'<li><a href="/blog/{p["slug"]}/">{esc(p["title"])}</a></li>' for p in posts)
        return f'<div class="relguides relguides--compact"><h3 class="crosslink__h">{esc(heading)}</h3><ul class="relguides__list">{links}</ul></div>'
    cards = "".join(blog_card(p) for p in posts)
    return f'<div class="relguides"><h3 class="crosslink__h">{esc(heading)}</h3><div class="glist">{cards}</div></div>'


def blog_card(p):
    return (f'<article class="gcard"><a class="gcard__link" href="/blog/{p["slug"]}/">'
            f'<span class="gcard__cat">{esc(p["category"])}</span>'
            f'<span class="gcard__title">{esc(p["title"])}</span>'
            f'<span class="gcard__excerpt">{esc(p["excerpt"])}</span>'
            f'<span class="gcard__meta">{esc(p["read_time"])}</span></a></article>')


def blog_cards(limit=3):
    posts = sorted(POSTS, key=lambda p: p["date"], reverse=True)[:limit]
    return f'<div class="glist">{"".join(blog_card(p) for p in posts)}</div>'


def cta_banner(title, text, make=None, label="Request a part"):
    return f"""<section class="cta">
      <div class="container cta__inner">
        <div class="cta__text"><h2 class="cta__title">{title}</h2><p class="cta__p">{text}</p></div>
        <div class="cta__actions">
          {btn_enquiry(label, make=make, cls="btn btn--wa btn--lg")}
          <a class="btn btn--line-light btn--lg" href="{tel_link()}">{icon('phone','ic ic--sm')}<span>{esc(SITE['phone_display'])}</span></a>
        </div>
      </div>
    </section>"""


# ---------------------------------------------------------------------------
# PAGE: HOME
# ---------------------------------------------------------------------------
def vin_form():
    return f"""<form class="vinform" data-quick-form data-vin-form novalidate>
      <label class="vinform__label" for="hero-vin">Your VIN (chassis number)</label>
      <div class="vinplate">
        <input id="hero-vin" class="vinplate__input" name="vin" maxlength="17" autocomplete="off" autocapitalize="characters"
          spellcheck="false" placeholder="SALGA2AE9LA123456" aria-describedby="hero-vin-help" data-vin-input>
        <span class="vinplate__count" data-vin-count aria-live="polite">0/17</span>
      </div>
      <p class="vinform__help" id="hero-vin-help" data-vin-help>17 characters, printed on your Mulkiya and at the bottom of the windscreen.</p>
      <label class="vinform__label" for="hero-part">Part you need</label>
      <input id="hero-part" class="vinform__part" name="part" required placeholder="For example: front air strut, brake pads">
      <button type="submit" class="btn btn--wa btn--block btn--lg">{icon('whatsapp','ic ic--sm')}<span>Send on WhatsApp</span></button>
      <p class="vinform__alt">No VIN to hand? <button type="button" class="linkbtn" data-enquiry-open>Choose your car instead</button></p>
    </form>"""


def specialist_block():
    return f"""<section class="section spec">
      <div class="container spec__grid">
        <div class="spec__text">
          <h2 class="sec-head__title">Range Rover and Land Rover are our speciality</h2>
          <p class="spec__lead">Most of what comes through our door is air suspension, cooling and engine work on Range Rovers and Land Rovers, so those parts are on the shelf, not on order. The German makes follow close behind.</p>
          <ul class="spec__list">
            <li><b>Air suspension</b><span>Struts, EAS compressors, valve blocks and height sensors</span></li>
            <li><b>Engine and cooling</b><span>Timing kits, water pumps, thermostats and radiators</span></li>
            <li><b>Service parts</b><span>Filters, brake pads and discs, plugs and fluids</span></li>
          </ul>
          <div class="spec__actions">
            {btn_enquiry('Request a Range Rover part', make='Range Rover', cls='btn btn--wa btn--lg')}
            <a class="btn btn--line btn--lg" href="/brands/range-rover/">See Range Rover parts</a>
          </div>
        </div>
        <figure class="spec__photo">
          <picture>
            <source srcset="/assets/images/site/shop-counter.webp?v={ASSET_VER}" type="image/webp">
            <img src="/assets/images/site/shop-counter.jpg?v={ASSET_VER}" alt="Range Rover and Land Rover panels on the counter at Al Jawareh Auto Spare Parts, Sharjah" width="720" height="465" loading="lazy" decoding="async">
          </picture>
        </figure>
      </div>
    </section>"""


def _status_chip():
    return ('<span class="status" data-hours-status><span class="status__dot" aria-hidden="true"></span>'
            '<span class="status__text"><b class="status__label">Open</b> <span class="status__detail">Sat to Thu</span></span></span>')


def _pic(webp_srcset, fallback, alt, w, h, sizes="100vw", cls="", lazy=True, prio=False):
    attrs = (' loading="lazy"' if lazy else '') + (' fetchpriority="high"' if prio else '')
    return (f'<picture class="{cls}"><source srcset="{webp_srcset}" sizes="{sizes}" type="image/webp">'
            f'<img src="{fallback}" alt="{esc(alt)}" width="{w}" height="{h}" decoding="async"{attrs}></picture>')


def build_home():
    V = ASSET_VER
    pano_set = f"/assets/images/site/pano-900.webp?v={V} 900w, /assets/images/site/pano-1600.webp?v={V} 1600w"
    maps_main = "https://www.google.com/maps/search/?api=1&query=" + quote(SITE["maps_query"])

    hero = f"""<section class="xhero">
      <div class="xhero__panel">
        <div class="xhero__copy">
          <p class="xhero__tag"><span class="xhero__where">{icon('location','ic ic--sm')} Industrial Area 12 and Al Sajaa, Sharjah</span></p>
          <h1 class="xhero__title"><span class="hero__t1">Range&nbsp;Rover, Land&nbsp;Rover and German car parts,</span> <span class="hero__t2">in stock in Sharjah</span></h1>
          <p class="xhero__lead">Specialists in Range Rover and Land Rover, with Mercedes-Benz, Audi, BMW, Porsche, Volkswagen and GMC parts too.</p>
          <div class="xhero__card">{vin_form()}</div>
          <p class="xhero__call">Prefer to talk? Call <a href="{tel_link()}">{esc(SITE['phone_display'])}</a></p>
        </div>
      </div>
      <picture class="xhero__bg">
        <source media="(max-width: 760px)" srcset="/assets/images/site/pano-mobile.webp?v={V}" type="image/webp">
        <source srcset="{pano_set}" sizes="(min-width: 1101px) 54vw, 100vw" type="image/webp">
        <img src="/assets/images/site/pano.jpg?v={V}" alt="Parts shelves and the Range Rover and Land Rover counter inside the Al Jawareh shop in Sharjah" width="1600" height="685" fetchpriority="high" decoding="async">
      </picture>
    </section>
    <section class="xfacts" aria-label="Why customers choose Al Jawareh">
      <ul class="container xfacts__list">
        <li>{icon('shield','ic ic--sm')}<span><b>Range Rover and Land Rover specialists</b>Mercedes-Benz, Audi, BMW, Porsche, Volkswagen and GMC too</span></li>
        <li>{icon('check','ic ic--sm')}<span><b>Genuine and OEM parts</b>Every quote tells you which is which</span></li>
        <li>{icon('vin','ic ic--sm')}<span><b>Matched to your VIN</b>The exact part number for your car</span></li>
        <li>{icon('truck','ic ic--sm')}<span><b>Two shops, UAE-wide delivery</b>Industrial Area 12 and Al Sajaa, Sharjah</span></li>
      </ul>
    </section>"""

    def _feat(bb):
        models = [m.replace(bb["name"] + " ", "") for m in bb.get("models", [])][:4]
        pop = "".join("<li>" + esc(p) + "</li>" for p in (bb.get("popular") or [])[:3])
        return (f'<a class="xfeat" href="/brands/{bb["slug"]}/">'
                f'<span class="xfeat__logo">{brand_logo(bb, "band")}</span>'
                f'<span class="xfeat__body"><span class="xfeat__name">{esc(bb["name"])} parts</span>'
                f'<span class="xfeat__models">{esc(", ".join(models))}</span>'
                f'<ul class="xfeat__list">{pop}</ul>'
                f'<span class="xfeat__go">View {esc(bb["name"])} parts</span></span></a>')
    featured = [bb for bb in BRANDS if bb["slug"] in ("range-rover", "land-rover")]
    others = [bb for bb in BRANDS if bb["slug"] not in ("range-rover", "land-rover")]
    minis = "".join(
        f'<a class="xmini" href="/brands/{bb["slug"]}/"><span class="xmini__logo">{brand_logo(bb, "band")}</span>'
        f'<span class="xmini__name">{esc(bb["name"])}</span></a>' for bb in others)
    brands = f"""<section class="section xmakes" id="brands">
      <div class="container">
        <div class="xhead"><div><h2 class="xhead__t">Parts by make</h2><p class="xhead__p">Range Rover and Land Rover are our speciality. We also supply parts for the European and American makes below.</p></div><a class="xlink" href="/brands/">All brands</a></div>
        <div class="xmakes__feature">{"".join(_feat(bb) for bb in featured)}</div>
        <h3 class="xmakes__sub">We also supply parts for</h3>
        <div class="xmakes__row">{minis}</div>
      </div>
    </section>"""

    br = BRANCH_1
    branch_card = ""
    if br:
        branch_card = f"""<article class="xshop">
          <a class="xshop__media" href="/{br['slug']}/">{_pic(f"/assets/images/site/branch1-680.webp?v={V} 680w, /assets/images/site/branch1-800.webp?v={V} 800w, /assets/images/site/branch1-1360.webp?v={V} 1360w", f"/assets/images/site/branch1.jpg?v={V}", "Shopfront of Al Jawareh New Auto Spare Parts Branch 1 in Al Sajaa", 1360, 765, "(max-width: 900px) 100vw, 50vw")}<span class="xshop__badge">Branch 1</span></a>
          <div class="xshop__body">
            <h3 class="xshop__t">Al Jawareh New Auto Spare Parts</h3>
            <p class="xshop__addr">{icon('location','ic ic--sm')} Al Sajaa, near Tasheel Roundabout and Al Safi Medical Center</p>
            <p class="xshop__meta">{_status_chip()}<a href="tel:{br['phone_intl']}">{esc(br['phone_display'])}</a></p>
            <div class="xshop__actions">
              <a class="btn btn--ink" href="/{br['slug']}/">View Branch 1</a>
              <a class="btn btn--wa" {wa_attrs(br['whatsapp'], "Hello " + br['name'] + ", I'd like to enquire about a spare part.", 'branch-1')}>{icon('whatsapp','ic ic--sm')}<span>WhatsApp</span></a>
              <a class="btn btn--line" href="{br['maps_url']}" target="_blank" rel="noopener">{icon('location','ic ic--sm')}<span>Directions</span></a>
            </div>
          </div>
        </article>"""
    shops = f"""<section class="section xshops">
      <div class="container">
        <div class="xhead"><div><h2 class="xhead__t">Two parts shops in Sharjah</h2><p class="xhead__p">Same opening hours at both. Walk in, call or WhatsApp either shop.</p></div></div>
        <div class="xshops__grid">
          <article class="xshop">
            <a class="xshop__media" href="/contact/">{_pic(pano_set, f"/assets/images/site/pano.jpg?v={V}", "Inside the Al Jawareh main shop in Industrial Area 12, Sharjah", 1600, 685, "(max-width: 900px) 100vw, 50vw")}<span class="xshop__badge">Main shop</span></a>
            <div class="xshop__body">
              <h3 class="xshop__t">Al Jawareh Auto Spare Parts</h3>
              <p class="xshop__addr">{icon('location','ic ic--sm')} {esc(SITE['address']['line1'])}, {esc(SITE['address']['line2'])}</p>
              <p class="xshop__meta">{_status_chip()}<a href="{tel_link()}">{esc(SITE['phone_display'])}</a></p>
              <div class="xshop__actions">
                <a class="btn btn--ink" href="/contact/">Shop details</a>
                <a class="btn btn--wa" {wa_attrs()}>{icon('whatsapp','ic ic--sm')}<span>WhatsApp</span></a>
                <a class="btn btn--line" href="{maps_main}" target="_blank" rel="noopener">{icon('location','ic ic--sm')}<span>Directions</span></a>
              </div>
            </div>
          </article>
          {branch_card}
        </div>
      </div>
    </section>"""

    spec = f"""<section class="xspec">
      <div class="xspec__media">{_pic(pano_set, f"/assets/images/site/pano.jpg?v={V}", "Range Rover and Land Rover panels at the Al Jawareh parts counter", 1600, 685, "(max-width: 900px) 100vw, 50vw")}</div>
      <div class="xspec__body">
        <h2 class="xhead__t">Range Rover and Land Rover are our speciality</h2>
        <p class="xspec__lead">Most of what comes through our door is air suspension, cooling and engine work on Range Rovers and Land Rovers, so those parts are on the shelf, not on order. The German makes follow close behind.</p>
        <ul class="spec__list">
          <li><b>Air suspension</b><span>Struts, EAS compressors, valve blocks and height sensors</span></li>
          <li><b>Engine and cooling</b><span>Timing kits, water pumps, thermostats and radiators</span></li>
          <li><b>Service parts</b><span>Filters, brake pads and discs, plugs and fluids</span></li>
        </ul>
        <div class="spec__actions">
          {btn_enquiry('Request a Range Rover part', make='Range Rover', cls='btn btn--wa btn--lg')}
          <a class="btn btn--line btn--lg" href="/brands/range-rover/">See Range Rover parts</a>
        </div>
      </div>
    </section>"""

    def _lc(x):
        return x if (len(x) > 1 and x[1].isupper()) else x[0].lower() + x[1:]
    tiles = "".join(
        f'<a class="xpart" href="/parts/{c["slug"]}/"><span class="xpart__ic">{icon(c["icon"], "xpart__icon")}</span>'
        f'<span class="xpart__name">{esc(c["name"])}</span>'
        f'<span class="xpart__list">{"".join("<span>" + esc(i) + "</span>" for i in c["items"][:3])}</span>'
        f'<span class="xpart__go">View parts</span></a>' for c in CATEGORIES)
    parts = f"""<section class="section section--alt xparts">
      <div class="container">
        <div class="xhead"><div><h2 class="xhead__t">Parts by system</h2><p class="xhead__p">Every category in genuine and OEM. Tell us which you prefer and we quote both.</p></div><a class="xlink" href="/parts/">All categories</a></div>
        <div class="xparts__grid">{tiles}</div>
        <div class="xgrades">
          <h3 class="xgrades__t">Know what you're buying</h3>
          <dl class="xgrades__list">
            <div><dt>Genuine</dt><dd>Made for the car maker and sold in its own branded packaging.</dd></div>
            <div><dt>OEM supplier</dt><dd>Made by the company that supplies the factory, sold in that supplier's packaging.</dd></div>
            <div><dt>Aftermarket</dt><dd>Made by other manufacturers. Branch 1 also supplies quality aftermarket parts.</dd></div>
          </dl>
          <p class="xgrades__note">Every quote tells you whether the part is genuine or OEM. <a class="xlink" href="/blog/genuine-vs-oem-vs-aftermarket-parts/">Read the full guide</a></p>
        </div>
      </div>
    </section>"""

    steps = f"""<section class="section xsteps">
      <div class="container">
        <div class="xhead"><div><h2 class="xhead__t">How ordering works</h2><p class="xhead__p">From WhatsApp to your door, usually the same or next day.</p></div></div>
        {steps_order()}
      </div>
    </section>"""

    popular = f"""<section class="section xpopular">
      <div class="container">
        <div class="xhead"><div><h2 class="xhead__t">Most requested parts by make</h2></div></div>
        {popular_links()}
      </div>
    </section>"""

    guides = f"""<section class="section section--alt">
      <div class="container">
        <div class="xhead"><div><h2 class="xhead__t">Guides from the counter</h2></div><a class="xlink" href="/blog/">All guides</a></div>
        {blog_cards(3)}
      </div>
    </section>"""

    coverage = f'<section class="section xcoverage"><div class="container">{coverage_block()}</div></section>'
    faq = f'<section class="section section--alt xfaq"><div class="container">{faq_block(FAQS[:6], title="Questions we get asked")}<p class="more"><a class="xlink" href="/faq/">All questions</a></p></div></section>'
    cta = f"""<section class="xcta">
      <div class="container xcta__inner">
        <div>
          <h2 class="xcta__t">Can't find your part?</h2>
          <p class="xcta__p">Send us your vehicle and the part on WhatsApp. If it's not on the shelf, we'll source it and give you a date.</p>
        </div>
        <div class="xcta__actions">
          {btn_enquiry('Request a part', cls='btn btn--invert btn--lg')}
          <a class="btn btn--line-light btn--lg" href="{tel_link()}">{icon('phone','ic ic--sm')}<span>{esc(SITE['phone_display'])}</span></a>
        </div>
      </div>
    </section>"""

    body = hero + brands + shops + spec + parts + steps + popular + guides + coverage + faq + cta
    title = "Genuine & OEM Car Spare Parts in Sharjah | Al Jawareh"
    desc = ("Genuine & OEM spare parts for Range Rover, Land Rover, Mercedes-Benz, BMW, Audi, Porsche & more. "
            "Two shops in Sharjah, delivery across the UAE. Send your VIN on WhatsApp.")
    ld = [store_schema(),
          {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"],
           "alternateName": "Al Jawareh", "url": SITE["base_url"] + "/", "inLanguage": "en-AE"},
          faq_schema(FAQS[:6])]
    preload = (
        f'<link rel="preload" as="image" type="image/webp" href="/assets/images/site/pano-mobile.webp?v={V}" media="(max-width: 760px)" fetchpriority="high">\n'
        f'<link rel="preload" as="image" type="image/webp" href="/assets/images/site/pano-1600.webp?v={V}" '
        f'imagesrcset="{pano_set}" imagesizes="(min-width: 1101px) 54vw, 100vw" media="(min-width: 761px)" fetchpriority="high">\n'
    )
    render_page(title, desc, "/", body, ld, active="home", og_type="website",
                priority="1.0", changefreq="weekly", preload=preload)


# ---------------------------------------------------------------------------
# PAGE: BRANDS INDEX
# ---------------------------------------------------------------------------
def build_brands_index():
    body = f"""{breadcrumbs([('Home', '/'), ('Brands', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Spare parts for 9 premium marques</h1>
        <p class="pagehead__lead">We specialise in genuine and OEM parts for premium European and select American vehicles. Pick your marque to see the parts we supply — or just send us your VIN on WhatsApp.</p>
        <div class="pagehead__actions">{btn_enquiry('Request a part', cls='btn btn--wa btn--lg')}</div>
      </div>
    </section>
    <section class="section"><div class="container">{brands_grid()}</div></section>
    {cta_banner('Not sure which part you need?', 'Describe the fault and your vehicle. We know these cars and will point you to the right part.')}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Brands', '/brands/')]),
          {"@context": "https://schema.org", "@type": "ItemList",
           "itemListElement": [{"@type": "ListItem", "position": i, "name": b["name"],
                                "url": abs_url(f'/brands/{b["slug"]}/')} for i, b in enumerate(BRANDS, 1)]}]
    render_page("Car Brands We Stock Parts For | Al Jawareh Auto Spare Parts, Sharjah",
                "Genuine & OEM spare parts for Range Rover, Land Rover, Jaguar, Mercedes-Benz, BMW, Audi, Volkswagen, Porsche and GMC — supplied in Sharjah and across the UAE.",
                "/brands/", body, ld, active="brands", priority="0.9", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: PARTS INDEX
# ---------------------------------------------------------------------------
def build_parts_index():
    body = f"""{breadcrumbs([('Home', '/'), ('Parts', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Every part your car needs</h1>
        <p class="pagehead__lead">From engines and air suspension to brakes, filters, electrical and body panels — all genuine or quality OEM, matched to your vehicle. Browse a category or send us the part on WhatsApp.</p>
        <div class="pagehead__actions">{btn_enquiry('Request a part', cls='btn btn--wa btn--lg')}</div>
      </div>
    </section>
    <section class="section"><div class="container">{categories_grid()}</div></section>
    {cta_banner("Can't find the category?", "Tell us the part or the symptom on WhatsApp and we'll find it, genuine or OEM.")}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Parts', '/parts/')]),
          {"@context": "https://schema.org", "@type": "ItemList",
           "itemListElement": [{"@type": "ListItem", "position": i, "name": c["name"],
                                "url": abs_url(f'/parts/{c["slug"]}/')} for i, c in enumerate(CATEGORIES, 1)]}]
    render_page("Car Spare Part Categories in Sharjah & UAE | Al Jawareh Auto Spare Parts",
                "Browse spare part categories — engine, suspension & air struts, brakes, filters, electrical, body panels, transmission, cooling and steering. Genuine & OEM, delivered across the UAE.",
                "/parts/", body, ld, active="parts", priority="0.9", changefreq="monthly")


# ---------------------------------------------------------------------------
# helpers for brand/category pages
# ---------------------------------------------------------------------------
def brand_faqs(b):
    n = b["name"]
    return [
        (f"Do you stock genuine {n} parts?",
         f"Yes. We supply genuine {n} parts and premium OEM-supplier equivalents. Tell us your budget "
         f"and we'll show you both so you can choose."),
        (f"Can you get a {n} part that isn't in stock?",
         f"Almost always. If it's not on the shelf, we source it through our supplier network — genuine "
         f"or OEM — and give you a realistic timeline before you commit."),
        (f"Do you deliver {n} parts across the UAE?",
         f"Yes. We're in Sharjah and deliver {n} parts to Dubai, Ajman, Abu Dhabi, Ras Al Khaimah and "
         f"beyond, often same or next day."),
        (f"How do I order a {n} part?",
         f"Send your {n} model, year and VIN or chassis number on WhatsApp with the part you need. "
         f"We'll confirm the exact part, quote you, and deliver or hold it for collection."),
    ]


def category_faqs(c):
    n = low(c["name"])
    return [
        (f"Are your {n} genuine or OEM?",
         f"Both. We stock genuine (manufacturer) {n} and premium OEM-supplier equivalents. We'll tell "
         f"you which is which and let you choose on price and warranty."),
        (f"Can you match {n} to my exact car?",
         f"Yes — send your VIN or chassis number and we'll match the correct part for your specification, "
         f"so it fits the first time."),
        (f"Do you deliver {n} across the UAE?",
         f"Yes. From our Sharjah shop we deliver across Dubai, Ajman, Abu Dhabi and the rest of the UAE, "
         f"often same or next day."),
    ]


def related_categories_chips(brand, current=None):
    chips = "".join(
        f'<a class="chip" href="/brands/{brand["slug"]}/{c["slug"]}/">{esc(c["name"])}</a>'
        for c in CATEGORIES if c["slug"] != current
    )
    return f'<div class="chips">{chips}</div>'


def related_brands_chips(cat, current=None):
    chips = "".join(
        f'<a class="chip" href="/brands/{b["slug"]}/{cat["slug"]}/">{esc(b["name"])}</a>'
        for b in BRANDS if b["slug"] != current
    )
    return f'<div class="chips">{chips}</div>'


def items_list(items, cols=True):
    lis = "".join(f'<li>{icon("check","ic ic--sm")}<span>{esc(x)}</span></li>' for x in items)
    cls = "ticklist ticklist--cols" if cols else "ticklist"
    return f'<ul class="{cls}">{lis}</ul>'


# ---------------------------------------------------------------------------
# PAGE: BRAND
# ---------------------------------------------------------------------------
def build_brand(b):
    crumbs = [('Home', '/'), ('Brands', '/brands/'), (b["name"], None)]
    faqs = brand_faqs(b)
    models = "".join(f'<li>{esc(m)}</li>' for m in b["models"])
    body = f"""{breadcrumbs(crumbs)}
    <section class="brandhead">
      <div class="container brandhead__inner">
        <div class="brandhead__text">
          <h1 class="brandhead__title">{esc(b['name'])} Spare Parts in Sharjah &amp; the UAE</h1>
          <p class="brandhead__lead">{esc(b['intro'])}</p>
          <div class="brandhead__actions">
            {btn_enquiry(f'Request a {b["name"]} part', make=b['name'], cls='btn btn--wa btn--lg')}
            <a class="btn btn--ghost btn--lg" href="{tel_link()}">{icon('phone','ic ic--sm')}<span>{esc(SITE['phone_display'])}</span></a>
          </div>
        </div>
        <div class="brandhead__media">{brand_logo(b, 'hero')}</div>
      </div>
    </section>
    <section class="section">
      <div class="container split">
        <div class="split__main">
          {section_header('Popular parts', f'{esc(b["name"])} parts we supply most')}
          {items_list(b['popular'])}
          <p class="note">{icon('shield','ic ic--sm')} {esc(b['note'])}</p>
        </div>
        <aside class="split__aside">
          <div class="panel">
            <h2 class="panel__t">Models we cover</h2>
            <ul class="panel__list">{models}</ul>
            <p class="panel__note">Don't see your exact model? Message us — we cover more than we can list.</p>
            {btn_enquiry('Check my model', make=b['name'], cls='btn btn--wa btn--block')}
          </div>
        </aside>
      </div>
    </section>
    <section class="section section--alt">
      <div class="container">
        {section_header('By category', f'Browse {esc(b["name"])} parts by category')}
        {categories_grid(brand=b)}
        {related_guides([b['slug']], heading=f'{b["name"]} guides worth reading')}
      </div>
    </section>
    <section class="section"><div class="container container--narrow">{faq_block(faqs, eyebrow='FAQ', title=f'Questions about {esc(b["name"])} parts')}</div></section>
    {cta_banner(f'Need a {b["name"]} part today?', f'Send your VIN and the part on WhatsApp. We stock the fast movers and source the rest, genuine or OEM.', make=b['name'])}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Brands', '/brands/'), (b['name'], f'/brands/{b["slug"]}/')]),
          store_schema(), faq_schema(faqs)]
    title = f'{b["name"]} Spare Parts in Sharjah & UAE | Genuine & OEM | Al Jawareh'
    desc = (f'{b["name"]} spare parts in Sharjah and across the UAE — {b["popular"][0].lower()}, '
            f'{b["popular"][1].lower()} and more. Genuine & OEM, VIN-matched. Request a part on WhatsApp.')
    render_page(title, desc, f'/brands/{b["slug"]}/', body, ld, active="brands",
                image=f'/assets/images/brands/{b["slug"]}-hero.jpg', priority="0.8", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: CATEGORY
# ---------------------------------------------------------------------------
def symptoms_block(c):
    signs = SYMPTOMS.get(c["slug"])
    if not signs:
        return ""
    lis = "".join(f'<li>{esc(s)}</li>' for s in signs)
    return f"""<section class="section section--alt">
      <div class="container signs">
        <div class="signs__head">
          <h2 class="sec-head__title">{esc(c['name'])}: signs something needs replacing</h2>
          <p class="signs__lead">These are the symptoms customers describe to us most. If one sounds familiar, send your VIN and tell us what you are seeing.</p>
          {btn_enquiry('Describe the fault', cls='btn btn--line')}
        </div>
        <ul class="signs__list">{lis}</ul>
      </div>
    </section>"""


def build_category(c):
    crumbs = [('Home', '/'), ('Parts', '/parts/'), (c["name"], None)]
    faqs = category_faqs(c)
    body = f"""{breadcrumbs(crumbs)}
    <section class="pagehead pagehead--cat">
      <div class="container pagehead__cat-inner">
        <span class="pagehead__ic">{icon(c['icon'],'pagehead__icon')}</span>
        <div>
          <h1 class="pagehead__title">{esc(c['name'])} in Sharjah &amp; the UAE</h1>
          <p class="pagehead__lead">{esc(c['intro'])}</p>
          <div class="pagehead__actions">{btn_enquiry(f'Request {low(c["name"])}', cls='btn btn--wa btn--lg')}</div>
        </div>
      </div>
    </section>
    <section class="section">
      <div class="container split">
        <div class="split__main">
          {section_header("What's included", f'{esc(c["name"])} we supply')}
          {items_list(c['items'])}
        </div>
        <aside class="split__aside">
          <div class="panel panel--accent">
            <h2 class="panel__t">{icon('vin','ic ic--sm')} Match it to your VIN</h2>
            <p>{esc(c['name'])} vary by model and year. Send your chassis number and we'll confirm the exact part before you buy.</p>
            {btn_enquiry('Send my VIN', cls='btn btn--wa btn--block')}
          </div>
        </aside>
      </div>
    </section>
    {symptoms_block(c)}
    <section class="section">
      <div class="container">
        {section_header('By brand', f'{esc(c["name"])} for the marques we stock')}
        {brand_grid_for_category(c)}
        {related_guides([c['slug']])}
      </div>
    </section>
    <section class="section section--alt"><div class="container container--narrow">{faq_block(faqs, eyebrow='FAQ', title=f'Questions about {esc(low(c["name"]))}')}</div></section>
    {cta_banner(f'Need {low(c["name"])} for your car?', 'Send us your vehicle and the part on WhatsApp. Genuine or OEM, matched to your VIN.')}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Parts', '/parts/'), (c['name'], f'/parts/{c["slug"]}/')]),
          store_schema(), faq_schema(faqs)]
    title = f'{c["name"]} in Sharjah & UAE | Genuine & OEM | Al Jawareh Auto Spare Parts'
    desc = (f'{c["name"]} for Range Rover, Mercedes-Benz, BMW, Audi, Porsche and more in Sharjah and '
            f'across the UAE. {c["card"]} Request a part on WhatsApp.')
    render_page(title, desc, f'/parts/{c["slug"]}/', body, ld, active="parts", priority="0.8", changefreq="monthly")


def brand_grid_for_category(c):
    cards = "".join(
        f'<a class="minicard" href="/brands/{b["slug"]}/{c["slug"]}/">'
        f'<span class="minicard__logo">{brand_logo(b, "mini")}</span>'
        f'<span class="minicard__name">{esc(b["name"])} {esc(low(c["short"]))}</span>'
        f'</a>'
        for b in BRANDS
    )
    return f'<div class="grid grid--mini">{cards}</div>'


# ---------------------------------------------------------------------------
# PAGE: BRAND x CATEGORY (programmatic SEO)
# ---------------------------------------------------------------------------
def bc_intro(b, c):
    n, cn = b["name"], low(c["name"])
    variants = [
        (f"Looking for {esc(b['name'])} {esc(cn)} in Sharjah or anywhere in the UAE? We keep genuine "
         f"and OEM {esc(cn)} for {esc(b['name'])}, matched to your exact VIN so the part fits the first time."),
        (f"{esc(b['name'])} {esc(cn)} shouldn't be a guessing game. We supply genuine and quality OEM "
         f"{esc(cn)} for {esc(b['name'])} across Sharjah, Dubai and the wider UAE — send your chassis "
         f"number and we'll confirm the right part."),
        (f"From our shop in Industrial Area 12, Sharjah, we supply {esc(b['name'])} {esc(cn)} — genuine "
         f"and OEM — with fast delivery across the UAE. Tell us your model and VIN and we'll quote you honestly."),
    ]
    idx = (len(b["slug"]) + len(c["slug"])) % len(variants)
    p1 = variants[idx]
    return f'<p class="brandhead__lead">{p1}</p>'


def bc_faqs(b, c):
    n, cn = b["name"], low(c["name"])
    return [
        (f"Which {n} models do you supply {cn} for?",
         f"{', '.join(b['models'][:-1])} and {b['models'][-1]}. We stock the fast-moving {cn} and source the rest, "
         f"genuine or premium OEM. Send your VIN and we'll confirm availability and price."),
        (f"Can you match {n} {cn} to my exact car?",
         f"Yes. {n} part numbers change between models and years, so we use your VIN or chassis number to "
         f"match the correct {cn} the first time."),
        (f"Do you deliver {n} {cn} to Dubai and across the UAE?",
         f"Yes. We're in Sharjah and deliver {n} {cn} to Dubai, Ajman, Abu Dhabi and the rest of the UAE, "
         f"often same or next day."),
    ]


def fitment_note(b, c):
    note = FITMENT.get(b["slug"], {}).get(c["slug"])
    if not note:
        return ""
    return (f'<div class="fitnote"><h2 class="fitnote__t">What {esc(b["name"])} owners ask us for most</h2>'
            f'<p class="fitnote__p">{esc(note)}</p></div>')


def build_brand_category(b, c):
    crumbs = [('Home', '/'), ('Brands', '/brands/'), (b["name"], f'/brands/{b["slug"]}/'), (c["name"], None)]
    faqs = bc_faqs(b, c)
    models = "".join(f'<li>{esc(m)}</li>' for m in b["models"])
    body = f"""{breadcrumbs(crumbs)}
    <section class="brandhead brandhead--bc">
      <div class="container brandhead__inner">
        <div class="brandhead__text">
          <h1 class="brandhead__title">{esc(b['name'])} {esc(c['name'])} in Sharjah &amp; the UAE</h1>
          {bc_intro(b, c)}
          <div class="brandhead__actions">
            {btn_enquiry(f'Request {b["name"]} {low(c["short"])}', make=b['name'], cls='btn btn--wa btn--lg')}
            <a class="btn btn--ghost btn--lg" href="{tel_link()}">{icon('phone','ic ic--sm')}<span>Call us</span></a>
          </div>
        </div>
        <div class="brandhead__media">{brand_logo(b, 'hero')}</div>
      </div>
    </section>
    <section class="section">
      <div class="container split">
        <div class="split__main">
          {fitment_note(b, c)}
          {section_header('What we supply', f'{esc(b["name"])} {esc(low(c["name"]))} we stock &amp; source')}
          {items_list(c['items'])}
          <p class="note">{icon('shield','ic ic--sm')} Genuine and OEM options side by side — we'll tell you the difference and let you choose.</p>
        </div>
        <aside class="split__aside">
          <div class="panel panel--accent">
            <h2 class="panel__t">{icon('vin','ic ic--sm')} Send your VIN</h2>
            <p>The fastest way to the right {esc(low(c['name']))} for your {esc(b['name'])} is your chassis number. Send it on WhatsApp and we'll confirm the exact part.</p>
            {btn_enquiry('Get a quote', make=b['name'], cls='btn btn--wa btn--block')}
          </div>
          <div class="panel">
            <h2 class="panel__t">{esc(b['name'])} models we cover</h2>
            <ul class="panel__list">{models}</ul>
          </div>
        </aside>
      </div>
    </section>
    <section class="section section--alt">
      <div class="container">
        {section_header('Keep browsing', f'Other {esc(b["name"])} parts')}
        {related_categories_chips(b, current=c['slug'])}
        <div class="crosslink">
          <h3 class="crosslink__h">{esc(c['name'])} for other brands</h3>
          {related_brands_chips(c, current=b['slug'])}
        </div>
        {related_guides([b['slug'], c['slug']], heading='Guides worth reading', compact=True)}
      </div>
    </section>
    <section class="section"><div class="container container--narrow">{faq_block(faqs, eyebrow='FAQ', title=f'Questions about {esc(b["name"])} {esc(low(c["name"]))}')}</div></section>
    {cta_banner(f'Need {b["name"]} {low(c["short"])} now?', f'Send your VIN and the part on WhatsApp. Genuine or OEM, delivered across the UAE.', make=b['name'])}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Brands', '/brands/'), (b['name'], f'/brands/{b["slug"]}/'),
                             (c['name'], f'/brands/{b["slug"]}/{c["slug"]}/')]),
          store_schema(), faq_schema(faqs)]
    title = f'{b["name"]} {c["name"]} in Sharjah & UAE | Genuine & OEM | Al Jawareh'
    desc = (f'{b["name"]} {low(c["name"])} in Sharjah and across the UAE — {c["items"][0].lower()}, '
            f'{c["items"][1].lower()} and more. Genuine & OEM, VIN-matched. Request a part on WhatsApp.')
    render_page(title, desc, f'/brands/{b["slug"]}/{c["slug"]}/', body, ld, active="brands",
                image=f'/assets/images/categories/{c["slug"]}.jpg', priority="0.6", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: LOCATIONS INDEX + LOCATION
# ---------------------------------------------------------------------------
def location_card(l):
    tag = "Our shop" if l.get("is_home") else "Delivery"
    return (f'<a class="loccard" href="/locations/{l["slug"]}/">'
            f'<span class="loccard__ic">{icon("location","loccard__icon")}</span>'
            f'<span class="loccard__name">{esc(l["name"])}</span>'
            f'<span class="loccard__tag">{tag}</span>'
            f'<span class="loccard__go">Parts in {esc(l["name"])}</span></a>')


def build_locations_index():
    body = f"""{breadcrumbs([('Home', '/'), ('Areas', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Auto spare parts across the UAE</h1>
        <p class="pagehead__lead">We're based in Sharjah and deliver genuine &amp; OEM parts right across the Emirates. Pick your area or send us your VIN on WhatsApp.</p>
        <div class="pagehead__actions">{btn_enquiry('Request a part', cls='btn btn--wa btn--lg')}</div>
      </div>
    </section>
    <section class="section"><div class="container"><div class="grid grid--locs">{"".join(location_card(l) for l in LOCATIONS)}</div></div></section>
    <section class="section section--alt"><div class="container">{coverage_block()}</div></section>
    {cta_banner('Anywhere in the UAE', "Tell us where you are and the part you need, and we'll get it to you.")}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Areas', '/locations/')]), store_schema()]
    render_page("Auto Spare Parts Across the UAE | Sharjah, Dubai, Ajman & More | Al Jawareh",
                "Genuine & OEM auto spare parts delivered across the UAE — Sharjah, Dubai, Ajman, Abu Dhabi, Ras Al Khaimah, Umm Al Quwain, Fujairah and Al Ain. Request a part on WhatsApp.",
                "/locations/", body, ld, active="locations", priority="0.7", changefreq="monthly")


def location_faqs(l):
    n = l["name"]
    return [
        (f"Do you deliver car parts to {n}?",
         f"Yes. {l['delivery']} Send your vehicle details and the part on WhatsApp and we'll quote and dispatch."),
        (f"Can I collect my part instead of delivery to {n}?",
         f"Absolutely. You're welcome to collect from our shop in Industrial Area 12, Sharjah — often the "
         f"same day for in-stock parts."),
        (f"How do I order parts from {n}?",
         f"Message us your make, model, year and VIN with the part you need. We confirm the exact part, "
         f"quote you, and deliver to {n} or hold it for collection."),
    ]


def build_location(l):
    crumbs = [('Home', '/'), ('Areas', '/locations/'), (l["name"], None)]
    faqs = location_faqs(l)
    areas = "".join(f'<span class="tagpill">{esc(a)}</span>' for a in l["areas"])
    body = f"""{breadcrumbs(crumbs)}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Auto Spare Parts in {esc(l['name'])}</h1>
        <p class="pagehead__lead">{esc(l['intro'])}</p>
        <div class="pagehead__actions">
          {btn_enquiry('Request a part', cls='btn btn--wa btn--lg')}
          <a class="btn btn--ghost btn--lg" href="{tel_link()}">{icon('phone','ic ic--sm')}<span>{esc(SITE['phone_display'])}</span></a>
        </div>
      </div>
    </section>
    <section class="section">
      <div class="container split">
        <div class="split__main">
          <p class="prose">{esc(l['detail'])}</p>
          <h2 class="mini-h">Areas we cover in {esc(l['name'])}</h2>
          <div class="tagpills">{areas}</div>
          <p class="note">{icon('truck','ic ic--sm')} {esc(l['delivery'])}</p>
        </div>
        <aside class="split__aside">
          <div class="panel panel--accent">
            <h2 class="panel__t">Fast parts in {esc(l['name'])}</h2>
            <p>Genuine &amp; OEM parts for Range Rover, Mercedes, BMW, Audi, Porsche and more — matched to your VIN.</p>
            {btn_enquiry('Send my VIN', cls='btn btn--wa btn--block')}
          </div>
        </aside>
      </div>
    </section>
    <section class="section section--alt">
      <div class="container">
        {section_header('Brands', f'Popular marques we supply to {esc(l["name"])}')}
        {brands_grid()}
      </div>
    </section>
    <section class="section"><div class="container">{coverage_block()}</div></section>
    <section class="section section--alt"><div class="container container--narrow">{faq_block(faqs, eyebrow='FAQ', title=f'Ordering parts in {esc(l["name"])}')}</div></section>
    {cta_banner(f'Need a part in {l["name"]}?', 'Send us your vehicle and the part on WhatsApp. We deliver across the UAE.')}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Areas', '/locations/'), (l['name'], f'/locations/{l["slug"]}/')]),
          store_schema(), faq_schema(faqs)]
    title = f'Auto Spare Parts in {l["name"]} | Genuine & OEM | Al Jawareh'
    desc = (f'Genuine & OEM auto spare parts in {l["name"]}, UAE — for Range Rover, Mercedes-Benz, BMW, '
            f'Audi, Porsche and more. {l["delivery"]} Request a part on WhatsApp.')
    render_page(title, desc, f'/locations/{l["slug"]}/', body, ld, active="locations", priority="0.7", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: ABOUT
# ---------------------------------------------------------------------------
def build_about():
    stats = [("9", "premium marques"), ("UAE-wide", "delivery network"),
             ("Genuine &amp; OEM", "no mystery brands"), ("Sharjah", "walk-in shop")]
    stat_html = "".join(f'<div class="stat"><span class="stat__n">{n}</span><span class="stat__l">{l}</span></div>' for n, l in stats)
    vals = [
        ("shield", "Honesty first", "We tell you whether a part is genuine or OEM, what it costs, and what the warranty is — before you buy. No surprises."),
        ("vin", "Right the first time", "We match parts to your VIN so you don't lose days to returns and wrong-fit parts."),
        ("headset", "We know these cars", "Range Rover air suspension, BMW cooling, Mercedes AIRMATIC — we deal with them every day and we'll steer you right."),
        ("truck", "Fast across the UAE", "Based in Sharjah, delivering to Dubai, Ajman, Abu Dhabi and beyond — often same or next day."),
    ]
    val_html = "".join(f'<div class="feature"><span class="feature__ic">{icon(i,"feature__icon")}</span><h3 class="feature__t">{t}</h3><p class="feature__p">{p}</p></div>' for i, t, p in vals)
    body = f"""{breadcrumbs([('Home', '/'), ('About', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Your parts partner in Sharjah</h1>
        <p class="pagehead__lead">Al Jawareh Auto Spare Parts supplies genuine and OEM parts for premium European and American vehicles — from a Range Rover air strut to a Mercedes service kit — with fast delivery across the UAE.</p>
      </div>
    </section>
    <section class="section"><div class="container"><div class="statband">{stat_html}</div></div></section>
    <section class="section">
      <div class="container split">
        <div class="split__main">
          {section_header('Our story', 'Built on getting the right part, fast')}
          <p class="prose">We started with a simple frustration shared by every European car owner in the UAE: finding the correct part shouldn't take a week of phone calls and a wrong-fit return. So we built a shop that does the opposite — deep stock on the parts these cars actually need, an honest choice between genuine and OEM, and a WhatsApp line where you can send your VIN and get a straight answer.</p>
          <p class="prose">Today we supply parts for Range Rover, Land Rover, Jaguar, Mercedes-Benz, BMW, Audi, Volkswagen, Porsche and GMC. Air suspension, brakes, cooling, service parts and hard-to-find components — matched to your chassis number and delivered anywhere in the Emirates.</p>
          <p class="prose">Whether you're a workshop that needs parts on a deadline or an owner fixing your own car, you get the same thing from us: the right part, a fair price, and no runaround.</p>
        </div>
        <aside class="split__aside">
          <div class="panel panel--accent">
            <h2 class="panel__t">{icon('location','ic ic--sm')} Find us</h2>
            <p>{esc(SITE['address']['line1'])}, {esc(SITE['address']['line2'])}, {esc(SITE['address']['city'])}, UAE.</p>
            <p class="panel__note">Saturday to Thursday, 8 AM to 1 PM and 4 PM to 9 PM. Closed Fridays.</p>
            {btn_wa_link('Message us', WA_GENERIC, cls='btn btn--wa btn--block')}
          </div>
        </aside>
      </div>
    </section>
    <section class="section section--alt"><div class="container">{section_header('What we stand for', 'How we do business', center=True)}<div class="grid grid--features">{val_html}</div></div></section>
    {cta_banner('Ready when you are', 'Send your vehicle and the part on WhatsApp. Genuine or OEM, matched to your VIN and delivered across the UAE.')}"""
    ld = [breadcrumb_schema([('Home', '/'), ('About', '/about/')]), store_schema()]
    render_page("About Al Jawareh Auto Spare Parts | Sharjah Parts Specialists",
                "Al Jawareh Auto Spare Parts supplies genuine & OEM parts for Range Rover, Mercedes-Benz, BMW, Audi, Porsche and more — from our shop in Industrial Area 12, Sharjah, across the UAE.",
                "/about/", body, ld, active="about", priority="0.6", changefreq="yearly")


# ---------------------------------------------------------------------------
# shared enquiry form (inline version for the Request page)
# ---------------------------------------------------------------------------
def enquiry_form_inline():
    make_opts = "".join(f'<option value="{esc(b["name"])}">{esc(b["name"])}</option>' for b in BRANDS)
    return f"""<form class="enquiry__form enquiry__form--inline" data-enquiry-form>
      <label class="field"><span>Your name</span><input type="text" name="name" placeholder="e.g. Ahmed" autocomplete="name"></label>
      <div class="field-row">
        <label class="field"><span>Vehicle make <b>*</b></span>
          <select name="make" required><option value="" disabled selected>Select brand</option>{make_opts}<option value="Other">Other</option></select>
        </label>
        <label class="field"><span>Model</span><input type="text" name="model" placeholder="e.g. Sport / C 200"></label>
      </div>
      <div class="field-row">
        <label class="field"><span>Year</span><input type="text" name="year" inputmode="numeric" placeholder="e.g. 2019"></label>
        <label class="field"><span>VIN / chassis no.</span><input type="text" name="vin" placeholder="Helps us match exactly"></label>
      </div>
      {parts_builder()}
      <label class="field"><span>Notes (optional)</span><textarea name="notes" rows="2" placeholder="Anything else that helps"></textarea></label>
      <button type="submit" class="btn btn--wa btn--block btn--lg">{icon('whatsapp','ic ic--sm')} Send my list on WhatsApp</button>
      <p class="enquiry__fine">No account needed. Opens WhatsApp to <b>{esc(SITE['phone_display'])}</b>.</p>
    </form>
    <script type="application/json" data-parts-catalog>{parts_catalog_json()}</script>"""


# ---------------------------------------------------------------------------
# PAGE: REQUEST A PART
# ---------------------------------------------------------------------------
def build_request():
    body = f"""{breadcrumbs([('Home', '/'), ('Request a part', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Request a part and get a quote</h1>
        <p class="pagehead__lead">Fill in the details below and we'll open WhatsApp with your message ready to send. We confirm the exact part, tell you whether it's genuine or OEM, and quote you — no obligation.</p>
      </div>
    </section>
    <section class="section">
      <div class="container split split--form">
        <div class="split__main">
          <div class="formcard">{enquiry_form_inline()}</div>
        </div>
        <aside class="split__aside">
          <div class="panel">
            <h2 class="panel__t">What happens next</h2>
            <ol class="ministeps">
              <li><b>You send</b> — vehicle, VIN and the part (or the fault).</li>
              <li><b>We confirm &amp; quote</b> — exact part, genuine or OEM, clear price.</li>
              <li><b>You approve</b> — pick delivery or collection.</li>
              <li><b>Delivered</b> — anywhere in the UAE, often same or next day.</li>
            </ol>
          </div>
          <div class="panel panel--accent">
            <h2 class="panel__t">{icon('vin','ic ic--sm')} Have your VIN ready</h2>
            <p>Your chassis number is on your Mulkiya, the windscreen base, or the driver's door jamb. It's the fastest route to the right part.</p>
            <a class="linkbtn" href="/blog/find-the-right-part-using-vin-chassis-number/">How to find your VIN</a>
          </div>
          <div class="panel">
            <h2 class="panel__t">Prefer to talk?</h2>
            <p>Call or WhatsApp us directly.</p>
            <a class="btn btn--ghost btn--block" href="{tel_link()}">{icon('phone','ic ic--sm')} {esc(SITE['phone_display'])}</a>
          </div>
        </aside>
      </div>
    </section>"""
    ld = [breadcrumb_schema([('Home', '/'), ('Request a part', '/request-a-part/')]), store_schema()]
    render_page("Request a part / Get a Quote | Al Jawareh Auto Spare Parts",
                "Request a genuine or OEM car part in the UAE. Send your vehicle, VIN and the part you need — we confirm the exact part and quote you on WhatsApp. Delivery across the UAE.",
                "/request-a-part/", body, ld, active="", priority="0.8", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: CONTACT
# ---------------------------------------------------------------------------
def build_contact():
    a = SITE["address"]
    hours = "".join(f'<li><span>{esc(d)}</span><span>{esc(t)}</span></li>' for d, t in SITE["hours_display"])
    cards = [
        ("whatsapp", "WhatsApp", SITE["phone_display"], WA_GO["main"], True),
        ("phone", "Mobile", SITE["phone_display"], tel_link(), False),
        ("phone", "Landline", SITE["landline_display"], "tel:+" + SITE["landline_href"], False),
        ("mail", "Email", SITE["email"], f'mailto:{SITE["email"]}', False),
    ]
    card_html = "".join(
        f'<a class="contactcard{" contactcard--wa" if wa else ""}" ' + (wa_attrs() if wa else f'href="{href}"') + '>'
        f'<span class="contactcard__ic">{icon(i,"contactcard__icon")}</span>'
        f'<span class="contactcard__label">{lbl}</span>'
        f'<span class="contactcard__val">{esc(val)}</span></a>'
        for i, lbl, val, href, wa in cards
    )
    body = f"""{breadcrumbs([('Home', '/'), ('Contact', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Talk to us about your part</h1>
        <p class="pagehead__lead">The fastest way to reach us is WhatsApp — send your vehicle and the part and we'll take it from there. Or call, email, or drop by the shop in Sharjah.</p>
      </div>
    </section>
    <section class="section">
      <div class="container">
        <div class="contactgrid">{card_html}</div>
      </div>
    </section>
    <section class="section section--alt">
      <div class="container split">
        <div class="split__main">
          <div class="contactinfo">
            <h2 class="mini-h">{icon('location','ic ic--sm')} Our shop</h2>
            <p class="prose">{esc(a['line1'])}<br>{esc(a['line2'])}<br>{esc(a['city'])}, {esc(a['country'])}</p>
            <h2 class="mini-h">{icon('clock','ic ic--sm')} Opening hours</h2>
            <ul class="footer__hours contactinfo__hours">{hours}</ul>
            <div class="contactinfo__cta">{btn_enquiry('Request a part', cls='btn btn--wa btn--lg')}</div>
          </div>
        </div>
        <aside class="split__aside">
          <div class="mapcard">
            <iframe title="Al Jawareh Auto Spare Parts location map" loading="lazy" referrerpolicy="no-referrer-when-downgrade"
              src="https://maps.google.com/maps?q={quote(SITE['maps_query'])}&output=embed"></iframe>
          </div>
        </aside>
      </div>
    </section>
    <section class="section">
      <div class="container">
        <div class="branchcard">
          <a class="branchcard__media" href="/branch-1/"><picture><source srcset="/assets/images/site/branch1-680.webp?v={ASSET_VER}" type="image/webp"><img src="/assets/images/site/branch1.jpg?v={ASSET_VER}" alt="Al Jawareh New Auto Spare Parts Branch 1 shopfront" width="1360" height="765" loading="lazy" decoding="async"></picture></a>
          <div class="branchcard__txt">
            <a class="branchcard__t" href="/branch-1/">Also visit Branch 1 in Al Sajaa</a>
            <p class="branchcard__p">Near Tasheel Roundabout and Al Safi Medical Center, opposite the mosque.</p>
            <p class="branchcard__phones"><span>Mobile and WhatsApp <a href="tel:+971582517009">058 251 7009</a></span><span>Landline <a href="tel:+97165301012">06 530 1012</a></span></p>
            <a class="branchcard__go" href="/branch-1/">View Branch 1</a>
          </div>
        </div>
      </div>
    </section>
    {cta_banner('We reply during working hours', "Send your enquiry any time on WhatsApp and we'll reply as soon as we're open.")}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Contact', '/contact/')]), store_schema()]
    render_page("Contact Al Jawareh Auto Spare Parts | Sharjah | 050 149 4916",
                "Contact Al Jawareh Auto Spare Parts in Industrial Area 12, Sharjah. WhatsApp or call 050 149 4916 for genuine & OEM parts, delivered across the UAE.",
                "/contact/", body, ld, active="contact", priority="0.7", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: FAQ
# ---------------------------------------------------------------------------
def build_faq():
    body = f"""{breadcrumbs([('Home', '/'), ('FAQ', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Ordering, delivery &amp; warranty</h1>
        <p class="pagehead__lead">Everything you might want to know before you send us a part request. Still stuck? Message us on WhatsApp — we're happy to help.</p>
      </div>
    </section>
    <section class="section"><div class="container container--narrow">{faq_block(FAQS, eyebrow='Questions', title='Frequently asked questions')}</div></section>
    {cta_banner('Question not answered?', 'Ask us on WhatsApp. You get a real answer from the shop, not a call centre.')}"""
    ld = [breadcrumb_schema([('Home', '/'), ('FAQ', '/faq/')]), faq_schema(FAQS), store_schema()]
    render_page("FAQ | Al Jawareh Auto Spare Parts | Ordering, Delivery & Warranty",
                "Answers on ordering car parts, genuine vs OEM, VIN matching, UAE delivery, warranty and payment — from Al Jawareh Auto Spare Parts, Sharjah.",
                "/faq/", body, ld, active="faq", priority="0.6", changefreq="monthly")


# ---------------------------------------------------------------------------
# PAGE: BLOG INDEX + POST
# ---------------------------------------------------------------------------
def render_blocks(blocks):
    out = []
    for kind, val in blocks:
        if kind == "p":
            out.append(f"<p>{esc(val)}</p>")
        elif kind == "h2":
            out.append(f'<h2 class="post__h2">{esc(val)}</h2>')
        elif kind == "ul":
            lis = "".join(f'<li>{icon("check","ic ic--sm")}<span>{esc(x)}</span></li>' for x in val)
            out.append(f'<ul class="post__ul">{lis}</ul>')
    return "".join(out)


def build_blog_index():
    posts = sorted(POSTS, key=lambda p: p["date"], reverse=True)
    body = f"""{breadcrumbs([('Home', '/'), ('Blog', None)])}
    <section class="pagehead">
      <div class="container">
        <h1 class="pagehead__title">Parts buying &amp; fitment guides</h1>
        <p class="pagehead__lead">Straight-talking advice on buying the right part — VIN matching, genuine vs OEM, and marque-specific fitment guides from the shop floor.</p>
      </div>
    </section>
    <section class="section"><div class="container"><div class="glist">{"".join(blog_card(p) for p in posts)}</div></div></section>
    {cta_banner("Reading up before you buy?", "When you're ready, send us your vehicle and the part on WhatsApp for a quote.")}"""
    ld = [breadcrumb_schema([('Home', '/'), ('Blog', '/blog/')]),
          {"@context": "https://schema.org", "@type": "Blog", "name": f'{SITE["name"]} Blog',
           "url": abs_url("/blog/"),
           "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": abs_url(f'/blog/{p["slug"]}/'),
                         "datePublished": p["date"]} for p in posts]}]
    render_page("Parts Buying & Fitment Guides | Al Jawareh Auto Spare Parts Blog",
                "Guides on buying car parts in the UAE — VIN matching, genuine vs OEM vs aftermarket, Range Rover air suspension, Mercedes service parts and more.",
                "/blog/", body, ld, active="blog", priority="0.7", changefreq="weekly")


def build_post(p):
    crumbs = [('Home', '/'), ('Blog', '/blog/'), (p["title"], None)]
    related = [x for x in POSTS if x["slug"] != p["slug"]]
    related = sorted(related, key=lambda x: x["date"], reverse=True)[:3]
    rel_html = "".join(blog_card(x) for x in related)
    body = f"""{breadcrumbs(crumbs)}
    <article class="post">
      <div class="container container--narrow">
        <header class="post__head">
          <span class="post__cat">{esc(p['category'])}</span>
          <h1 class="post__title">{esc(p['title'])}</h1>
          <p class="post__meta">{esc(p['read_time'])}</p>
        </header>
        <div class="post__body">{render_blocks(p['body'])}</div>
        <div class="post__cta">
          <h3>Need this part for your car?</h3>
          <p>Send us your vehicle and VIN on WhatsApp — genuine or OEM, matched and quoted.</p>
          {btn_enquiry('Request a part', cls='btn btn--wa btn--lg')}
        </div>
      </div>
    </article>
    <section class="section section--alt">
      <div class="container">
        {section_header('Keep reading', 'More guides')}
        <div class="glist">{rel_html}</div>
      </div>
    </section>"""
    ld = [breadcrumb_schema([('Home', '/'), ('Blog', '/blog/'), (p['title'], f'/blog/{p["slug"]}/')]),
          article_schema(p)]
    title = f'{p.get("seo_title") or p["title"]} | Al Jawareh Auto Spare Parts'
    render_page(title, p["excerpt"], f'/blog/{p["slug"]}/', body, ld, active="blog", og_type="article",
                image=f'/assets/images/blog/{p["slug"]}.jpg', priority="0.6", changefreq="yearly",
                lastmod=p["date"])



# ---------------------------------------------------------------------------
# PAGE: BRANCH 1
# ---------------------------------------------------------------------------
def build_branch():
    br = BRANCH_1
    path = "/" + br["slug"] + "/"
    tel = "tel:" + br["phone_intl"]
    wa = wa_attrs(br["whatsapp"], "Hello " + br["name"] + ", I'd like to enquire about a spare part.", "branch-1")
    maps = br["maps_url"]
    lat, lng = br["geo"]["lat"], br["geo"]["lng"]
    embed = "https://maps.google.com/maps?q=" + str(lat) + "," + str(lng) + "&z=16&output=embed"
    makes = [BRAND_BY_SLUG[s] for s in br["brands"]]
    make_names = ", ".join(m["name"] for m in makes[:-1]) + " and " + makes[-1]["name"]
    cats = [CAT_BY_SLUG[s] for s in br["categories"]]
    about = "".join('<p class="prose">' + esc(p) + "</p>" for p in br["about"])
    status = ('<span class="status" data-hours-status><span class="status__dot" aria-hidden="true"></span>'
              '<span class="status__text"><b class="status__label">Open</b> <span class="status__detail">Sat to Thu</span></span></span>')
    hours_list = ('<ul class="hours__list">'
                  '<li data-days="sat-thu"><span>Saturday to Thursday</span><span>8 AM to 1 PM<br>4 PM to 9 PM</span></li>'
                  '<li data-days="fri"><span>Friday</span><span>Closed</span></li></ul>')
    faqs = [
        ("Where exactly is Branch 1?",
         f"In {br['area']}, {br['city']}, {br['landmarks']}. The plus code is {br['plus_code']}, and Get directions opens the exact spot in Google Maps."),
        ("Are the opening hours the same as the main shop?",
         "Yes. Saturday to Thursday, 8 AM to 1 PM and 4 PM to 9 PM. Closed on Fridays."),
        ("Which cars does Branch 1 specialise in?",
         f"{make_names}, for both new and classic models. Genuine, OEM and quality aftermarket parts."),
        ("Can Branch 1 deliver?",
         "Yes. Delivery is available across Sharjah, Dubai and the wider UAE, or you can collect from the branch."),
        ("How do I order from Branch 1?",
         f"Walk in, call or WhatsApp {br['phone_display']} with your chassis or VIN number and the part you need. We match the exact part and quote you a fair price."),
    ]
    body = f"""{breadcrumbs([('Home', '/'), (br['menu'], None)])}
    <section class="bhero">
      <div class="container bhero__grid">
        <div class="bhero__copy">
          <div class="bhero__meta">{status}<span class="bhero__tag">{icon('location','ic ic--sm')} {esc(br['area'])}, {esc(br['city'])}</span></div>
          <h1 class="bhero__title"><span class="hero__t1">Al Jawareh New Auto Spare Parts</span> <span class="hero__t2">Branch 1, {esc(br['area'])}</span></h1>
          <p class="bhero__lead">{esc(make_names)} spare parts near Tasheel Roundabout, Sharjah. Genuine, OEM and quality aftermarket, matched to your VIN.</p>
          <div class="bhero__actions">
            <a class="btn btn--ink btn--lg" href="{tel}">{icon('phone','ic ic--sm')}<span>Call {esc(br['phone_display'])}</span></a>
            <a class="btn btn--wa btn--lg" {wa}>{icon('whatsapp','ic ic--sm')}<span>WhatsApp Branch 1</span></a>
            <a class="btn btn--line btn--lg" href="{maps}" target="_blank" rel="noopener">{icon('location','ic ic--sm')}<span>Get directions</span></a>
          </div>
        </div>
        <figure class="bhero__photo">
          <picture>
            <source srcset="/assets/images/site/branch1-680.webp?v={ASSET_VER} 680w, /assets/images/site/branch1-800.webp?v={ASSET_VER} 800w, /assets/images/site/branch1-1360.webp?v={ASSET_VER} 1360w" sizes="(max-width: 1024px) 100vw, 600px" type="image/webp">
            <img src="/assets/images/site/branch1.jpg?v={ASSET_VER}" alt="Shopfront of Al Jawareh New Auto Spare Parts Branch 1 in Al Sajaa, Sharjah" width="1360" height="765" fetchpriority="high" decoding="async">
          </picture>
          <figcaption>Branch 1 shopfront, near Tasheel Roundabout in {esc(br['area'])}</figcaption>
        </figure>
      </div>
    </section>
    <section class="bfacts" aria-label="Branch 1 details">
      <div class="container bfacts__grid">
        <div class="bfact">
          <p class="bfact__k">{icon('location','ic ic--sm')} Find us</p>
          <p class="bfact__v">{esc(br['area'])}, {esc(br['city'])}</p>
          <p class="bfact__s">Near Tasheel Roundabout and Al Safi Medical Center, opposite the mosque</p>
          <button type="button" class="bfact__copy" data-copy="{esc(br['plus_code'])}">Plus code <b>{esc(br['plus_code'])}</b> <span data-copy-label>Copy</span></button>
        </div>
        <div class="bfact">
          <p class="bfact__k">{icon('phone','ic ic--sm')} Call or WhatsApp</p>
          <p class="bfact__v"><a href="{tel}">{esc(br['phone_display'])}</a></p>
          <p class="bfact__s">Landline <a href="tel:{esc(br['landline_intl'])}">{esc(br['landline_display'])}</a></p>
        </div>
        <div class="bfact">
          <p class="bfact__k">{icon('clock','ic ic--sm')} Opening hours</p>
          <p class="bfact__v">Saturday to Thursday</p>
          <p class="bfact__s">8 AM to 1 PM and 4 PM to 9 PM. Closed Fridays.</p>
        </div>
        <div class="bfact">
          <p class="bfact__k">{icon('truck','ic ic--sm')} Delivery</p>
          <p class="bfact__v">Sharjah, Dubai and the UAE</p>
          <p class="bfact__s">Or collect from the branch</p>
        </div>
      </div>
    </section>
    <section class="section">
      <div class="container bsplit">
        <div>
          <h2 class="sec-head__title">Specialists in {esc(make_names)}</h2>
          <div class="bsplit__about">{about}</div>
          <ul class="ticklist ticklist--cols">
            <li>{icon('check','ic ic--sm')}<span>Genuine, OEM and quality aftermarket</span></li>
            <li>{icon('check','ic ic--sm')}<span>New and classic models</span></li>
            <li>{icon('check','ic ic--sm')}<span>Exact part matched to your VIN</span></li>
            <li>{icon('check','ic ic--sm')}<span>Walk in, call or WhatsApp</span></li>
          </ul>
        </div>
        <div class="bbrands">{"".join(brand_card(m) for m in makes)}</div>
      </div>
    </section>
    <section class="section section--alt">
      <div class="container">
        {section_header('', 'Parts at Branch 1', 'Genuine, OEM and quality aftermarket, for new and classic models.')}
        <div class="clist">{"".join(category_card(c) for c in cats)}</div>
      </div>
    </section>
    <section class="section">
      <div class="container">
        {section_header('', 'How to find Branch 1')}
        <div class="bmap">
          <div class="bmap__frame"><iframe title="Map: Al Jawareh New Auto Spare Parts Branch 1, Al Sajaa" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src="{embed}"></iframe></div>
          <div class="bmap__info">
            <ul class="bmap__list">
              <li>{icon('location','ic ic--sm')}<span><b>{esc(br['area'])}, {esc(br['city'])}</b><br>Near Tasheel Roundabout</span></li>
              <li>{icon('location','ic ic--sm')}<span>Near Al Safi Medical Center, opposite the mosque</span></li>
              <li>{icon('vin','ic ic--sm')}<span>Plus code <b class="mono-code">{esc(br['plus_code'])}</b></span></li>
              <li>{icon('clock','ic ic--sm')}<span>Saturday to Thursday, 8 AM to 1 PM and 4 PM to 9 PM</span></li>
            </ul>
            <div class="bmap__actions">
              <a class="btn btn--ink" href="{maps}" target="_blank" rel="noopener">{icon('location','ic ic--sm')}<span>Open in Google Maps</span></a>
              <a class="btn btn--line" href="{tel}">{icon('phone','ic ic--sm')}<span>{esc(br['phone_display'])}</span></a>
            </div>
          </div>
        </div>
      </div>
    </section>
    <section class="section section--alt">
      <div class="container bpanels">
        <div class="panel">
          <h2 class="panel__t">{icon('clock','ic ic--sm')} Opening hours</h2>
          {hours_list}
          <p class="panel__note">Afternoon break from 1 PM to 4 PM. All times are UAE time.</p>
        </div>
        <div class="panel">
          <h2 class="panel__t">{icon('location','ic ic--sm')} Our main shop</h2>
          <p>{esc(SITE['address']['line1'])}, {esc(SITE['address']['line2'])}, {esc(SITE['address']['city'])}.</p>
          <p>Call or WhatsApp <a class="textlink" href="{tel_link()}">{esc(SITE['phone_display'])}</a></p>
          <p>Landline <a class="textlink" href="tel:+{esc(SITE['landline_href'])}">{esc(SITE['landline_display'])}</a></p>
          <a class="textlink" href="/contact/">Main shop details</a>
        </div>
      </div>
    </section>
    <section class="section"><div class="container container--narrow">{faq_block(faqs, title='Questions about Branch 1')}</div></section>
    <section class="cta">
      <div class="container cta__inner">
        <div class="cta__text"><h2 class="cta__title">Visit Branch 1 or send your VIN</h2><p class="cta__p">Near Tasheel Roundabout in {esc(br['area'])}. Open Saturday to Thursday.</p></div>
        <div class="cta__actions">
          <a class="btn btn--wa btn--lg" {wa}>{icon('whatsapp','ic ic--sm')}<span>WhatsApp Branch 1</span></a>
          <a class="btn btn--line-light btn--lg" href="{tel}">{icon('phone','ic ic--sm')}<span>{esc(br['phone_display'])}</span></a>
        </div>
      </div>
    </section>"""
    store = {
        "@context": "https://schema.org", "@type": "AutoPartsStore", "@id": abs_url(path) + "#store",
        "name": br["name"], "legalName": br["legal"], "url": abs_url(path),
        "image": abs_url("/assets/images/site/branch1.jpg"), "logo": abs_url("/assets/images/site/logo.png"),
        "telephone": br["phone_intl"], "priceRange": SITE["price_range"], "currenciesAccepted": "AED",
        "address": {"@type": "PostalAddress", "streetAddress": br["plus_code"] + ", near Tasheel Roundabout and Al Safi Medical Center",
                    "addressLocality": br["area"], "addressRegion": br["city"], "addressCountry": "AE"},
        "geo": {"@type": "GeoCoordinates", "latitude": lat, "longitude": lng},
        "hasMap": maps,
        "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": h["days"], "opens": h["opens"], "closes": h["closes"]} for h in SITE["hours_schema"]],
        "brand": [{"@type": "Brand", "name": m["name"]} for m in makes],
        "areaServed": [{"@type": "City", "name": n} for n in ("Sharjah", "Dubai")] + [{"@type": "Country", "name": "United Arab Emirates"}],
        "parentOrganization": {"@id": SITE["base_url"] + "/#store"},
        "contactPoint": [{"@type": "ContactPoint", "telephone": br["landline_intl"], "contactType": "customer service", "areaServed": "AE"}],
    }
    ld = [breadcrumb_schema([('Home', '/'), (br['menu'], path)]), store, faq_schema(faqs)]
    title = "Al Jawareh Branch 1, Al Sajaa: Range Rover, Land Rover Parts"
    desc = (f"Al Jawareh New Auto Spare Parts Branch 1 in Al Sajaa, Sharjah, near Tasheel Roundabout. "
            f"Range Rover, Land Rover, Jaguar, BMW & Mercedes parts. Call {br['phone_display']}.")
    preload = (f'<link rel="preload" as="image" type="image/webp" href="/assets/images/site/branch1-1360.webp?v={ASSET_VER}" '
               f'imagesrcset="/assets/images/site/branch1-680.webp?v={ASSET_VER} 680w, /assets/images/site/branch1-800.webp?v={ASSET_VER} 800w, /assets/images/site/branch1-1360.webp?v={ASSET_VER} 1360w" imagesizes="(max-width: 1024px) 100vw, 600px" fetchpriority="high">\n')
    render_page(title, desc, path, body, ld, active="branch", image="/assets/images/site/branch1-og.jpg",
                priority="0.9", changefreq="monthly", preload=preload)

# ---------------------------------------------------------------------------
# PAGE: 404 (written raw, not in sitemap)
# ---------------------------------------------------------------------------
def build_404():
    body = """<section class="notfound">
      <div class="container">
        <span class="notfound__code">404</span>
        <h1 class="notfound__title">This part isn't here</h1>
        <p class="notfound__lead">The page you're after has moved or never existed. Let's get you back on track.</p>
        <div class="notfound__actions">
          <a class="btn btn--wa btn--lg" href="/">Back to home</a>
          <a class="btn btn--ghost btn--lg" href="/brands/">Browse brands</a>
          <a class="btn btn--ghost btn--lg" href="/parts/">Browse parts</a>
        </div>
      </div>
    </section>"""
    doc = (render_head("Page not found | Al Jawareh Auto Spare Parts",
                       "The page you're looking for could not be found.", "/404.html", [], "website")
           + nav("") + f'<main id="main">{body}</main>' + footer() + whatsapp_widget()
           + '<script src="/assets/js/main.js?v=' + ASSET_VER + '" defer></script>\n</body>\n</html>\n')
    with open(os.path.join(DIST, "404.html"), "w", encoding="utf-8") as f:
        f.write(doc)


# ---------------------------------------------------------------------------
# ASSETS, SEO FILES, SITE IMAGES
# ---------------------------------------------------------------------------
def copy_assets():
    """Write CSS/JS/images from the embedded theme module, so the repo needs
    only the .py files. Any real photos placed under ./assets/images are copied
    on top (optional)."""
    import base64
    a = os.path.join(DIST, "assets")
    css_dir = os.path.join(a, "css")
    js_dir = os.path.join(a, "js")
    img_dir = os.path.join(a, "images")
    site_dir = os.path.join(img_dir, "site")
    for d in [css_dir, js_dir, site_dir,
              os.path.join(img_dir, "brands"),
              os.path.join(img_dir, "categories"),
              os.path.join(img_dir, "blog")]:
        os.makedirs(d, exist_ok=True)
    with open(os.path.join(css_dir, "style.css"), "w", encoding="utf-8") as f:
        f.write(theme.STYLE_CSS.replace(".woff2)", ".woff2?v=" + FONT_VER + ")"))
    with open(os.path.join(js_dir, "main.js"), "w", encoding="utf-8") as f:
        f.write(getattr(theme, "MAIN_JS_MIN", "") or theme.MAIN_JS)
    with open(os.path.join(site_dir, "favicon.svg"), "w", encoding="utf-8") as f:
        f.write(theme.FAVICON_SVG)
    for name, b64 in theme.SITE_IMAGES_B64.items():
        with open(os.path.join(site_dir, name), "wb") as f:
            f.write(base64.b64decode(b64))
    with open(os.path.join(DIST, "favicon.ico"), "wb") as f:
        f.write(base64.b64decode(theme.FAVICON_ICO_B64))
    for slug, b64 in getattr(theme, "BRAND_LOGOS_B64", {}).items():
        with open(os.path.join(img_dir, "brands", f"{slug}-logo.png"), "wb") as f:
            f.write(base64.b64decode(b64))
    # optional: copy real photos the user has added under ./assets/images/
    local_img = os.path.join(ASSETS_SRC, "images")
    if os.path.isdir(local_img):
        for root, _dirs, files in os.walk(local_img):
            rel = os.path.relpath(root, local_img)
            dest = img_dir if rel == "." else os.path.join(img_dir, rel)
            os.makedirs(dest, exist_ok=True)
            for fn in files:
                if fn == "favicon.svg":
                    continue
                shutil.copy2(os.path.join(root, fn), os.path.join(dest, fn))
    # extra photos embedded later (categories/blog/brands heroes), keyed by path under images/
    for rel, b64 in getattr(theme, "EXTRA_IMAGES_B64", {}).items():
        dest = os.path.join(img_dir, *rel.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(base64.b64decode(b64))
    # self-hosted fonts (faster than Google Fonts: no third-party round trip)
    fonts = getattr(theme, "FONTS_B64", {})
    if fonts:
        font_dir = os.path.join(a, "fonts")
        os.makedirs(font_dir, exist_ok=True)
        for name, b64 in fonts.items():
            with open(os.path.join(font_dir, name), "wb") as f:
                f.write(base64.b64decode(b64))
    # register every image that now exists, so pages only reference real files
    AVAILABLE_IMAGES.clear()
    for root, _dirs, files in os.walk(img_dir):
        for fn in files:
            full = os.path.join(root, fn)
            AVAILABLE_IMAGES.add("/" + os.path.relpath(full, DIST).replace(os.sep, "/"))


def build_llms():
    """llms.txt — a plain summary that AI search assistants can read."""
    a = SITE["address"]
    lines = [
        f"# {SITE['name']}",
        "",
        f"> Genuine and OEM auto spare parts shop in {a['line2']}, {a['city']}, UAE. "
        "Specialists in Range Rover and Land Rover, also Jaguar, Mercedes-Benz, BMW, Audi, "
        "Volkswagen, Porsche and GMC. Delivery across the UAE. Orders and quotes via WhatsApp.",
        "",
        f"- Phone / WhatsApp: {SITE['phone_display']} ({SITE['phone_intl']})",
        f"- Address: {a['line1']}, {a['line2']}, {a['city']}, UAE",
        "- Hours: Saturday to Thursday 8:00 AM to 1:00 PM and 4:00 PM to 9:00 PM; closed Friday",
        "",
        "## Brands",
    ]
    lines += [f"- [{br['name']} spare parts]({abs_url('/brands/' + br['slug'] + '/')})" for br in BRANDS]
    lines += ["", "## Part categories"]
    lines += [f"- [{c['name']}]({abs_url('/parts/' + c['slug'] + '/')}): {c['card']}" for c in CATEGORIES]
    lines += ["", "## Areas served"]
    lines += [f"- [{l['name']}]({abs_url('/locations/' + l['slug'] + '/')})" for l in LOCATIONS]
    if BRANCH_1:
        br = BRANCH_1
        lines += ["", "## Branches",
                  f"- [{br['name']}]({abs_url('/' + br['slug'] + '/')}): {br['area']}, {br['city']}, {br['landmarks']}. "
                  f"Plus code {br['plus_code']}. Phone / WhatsApp {br['phone_display']}. Same opening hours."]
    lines += ["", "## Key pages",
              f"- [Request a part]({abs_url('/request-a-part/')})",
              f"- [FAQ]({abs_url('/faq/')})",
              f"- [Contact]({abs_url('/contact/')})", ""]
    with open(os.path.join(DIST, "llms.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


SITEMAP_IMAGES = {
    "/": ["/assets/images/site/pano.jpg", "/assets/images/site/branch1.jpg"],
    "/contact/": ["/assets/images/site/pano.jpg"],
    "/about/": ["/assets/images/site/pano.jpg"],
    "/branch-1/": ["/assets/images/site/branch1.jpg"],
}


def build_sitemap():
    def images(loc):
        path = loc[len(SITE["base_url"]):] or "/"
        return "".join(f"<image:image><image:loc>{esc(abs_url(i))}</image:loc></image:image>"
                       for i in SITEMAP_IMAGES.get(path, []))
    urls = "".join(
        f"  <url><loc>{esc(p['loc'])}</loc><lastmod>{p['lastmod']}</lastmod>"
        f"<changefreq>{p['changefreq']}</changefreq><priority>{p['priority']}</priority>{images(p['loc'])}</url>\n"
        for p in PAGES
    )
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
           f"{urls}</urlset>\n")
    with open(os.path.join(DIST, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(xml)


def build_wa_redirects():
    """Tiny forwarding pages behind the WhatsApp buttons (not in the sitemap, blocked in robots.txt)."""
    targets = {"main": wa_link(WA_GENERIC)}
    if BRANCH_1:
        targets["branch-1"] = ("https://wa.me/" + BRANCH_1["whatsapp"] + "?text=" +
                               quote("Hello " + BRANCH_1["name"] + ", I'd like to enquire about a spare part."))
    for key, url in targets.items():
        out = os.path.join(DIST, *WA_GO[key].strip("/").split("/"))
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="robots" content="noindex, nofollow">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Opening WhatsApp</title>
<meta http-equiv="refresh" content="0;url={esc(url)}">
</head><body style="font-family:system-ui,sans-serif;padding:2rem">
<p>Opening WhatsApp&hellip; <a href="{esc(url)}" rel="nofollow">Tap here if nothing happens</a>.</p>
</body></html>
""")


def build_robots():
    txt = (f"User-agent: *\n"
           f"Allow: /\n"
           f"Disallow: /404.html\n"
           f"Disallow: /go/\n\n"
           f"Sitemap: {SITE['base_url']}/sitemap.xml\n")
    with open(os.path.join(DIST, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(txt)


def build_htaccess():
    txt = r"""# ============================================================================
# Al Jawareh Auto Spare Parts — .htaccess
# Generated by build.py. Edit build.py (build_htaccess) to change.
# ============================================================================

Options -Indexes
DirectoryIndex index.html
ServerSignature Off

<IfModule mod_rewrite.c>
    RewriteEngine On

    # Force HTTPS + www (canonical host) in a single 301
    RewriteCond %{HTTPS} off [OR]
    RewriteCond %{HTTP_HOST} !^www\. [NC]
    RewriteCond %{HTTP_HOST} ^(?:www\.)?(.+)$ [NC]
    RewriteRule ^ https://www.%1%{REQUEST_URI} [L,R=301]

    # Static site: refuse POST/PUT/etc. so no request body ever reaches a handler
    RewriteCond %{REQUEST_METHOD} !^(GET|HEAD|OPTIONS)$
    RewriteRule ^ - [F,L]
</IfModule>

# Custom error page
ErrorDocument 404 /404.html

# ---------------------------------------------------------------------------
# Compression
# ---------------------------------------------------------------------------
<IfModule mod_deflate.c>
    AddOutputFilterByType DEFLATE text/html text/plain text/xml text/css
    AddOutputFilterByType DEFLATE application/javascript application/x-javascript text/javascript
    AddOutputFilterByType DEFLATE application/json application/xml application/rss+xml
    AddOutputFilterByType DEFLATE image/svg+xml application/xhtml+xml
    AddOutputFilterByType DEFLATE font/ttf font/otf font/woff font/woff2 application/vnd.ms-fontobject
</IfModule>

# ---------------------------------------------------------------------------
# Browser caching
# ---------------------------------------------------------------------------
<IfModule mod_expires.c>
    ExpiresActive On
    # Never cache HTML so content updates go live immediately
    ExpiresByType text/html "access plus 0 seconds"
    ExpiresByType application/xml "access plus 0 seconds"
    ExpiresByType text/xml "access plus 0 seconds"
    # Long cache for static, fingerprint-safe assets
    ExpiresByType text/css "access plus 1 year"
    ExpiresByType application/javascript "access plus 1 year"
    ExpiresByType text/javascript "access plus 1 year"
    ExpiresByType image/jpeg "access plus 1 year"
    ExpiresByType image/png "access plus 1 year"
    ExpiresByType image/webp "access plus 1 year"
    ExpiresByType image/gif "access plus 1 year"
    ExpiresByType image/svg+xml "access plus 1 year"
    ExpiresByType image/x-icon "access plus 1 year"
    ExpiresByType font/woff2 "access plus 1 year"
    ExpiresByType font/woff "access plus 1 year"
    ExpiresByType font/ttf "access plus 1 year"
</IfModule>

<IfModule mod_headers.c>
    # Cache policy
    <FilesMatch "\.(css|js|jpg|jpeg|png|webp|gif|svg|ico|woff2|woff|ttf)$">
        Header set Cache-Control "public, max-age=31536000, immutable"
    </FilesMatch>
    <FilesMatch "\.(html|xml)$">
        Header set Cache-Control "no-cache, must-revalidate"
    </FilesMatch>

    # Security headers
    Header always set X-Content-Type-Options "nosniff"
    Header always set X-Frame-Options "SAMEORIGIN"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"
    Header always set Permissions-Policy "geolocation=(), microphone=(), camera=(), payment=(), usb=(), browsing-topics=()"
    Header always set Strict-Transport-Security "max-age=31536000"
    Header always set X-Permitted-Cross-Domain-Policies "none"
    Header always set Content-Security-Policy "__CSP__"
    Header unset X-Powered-By
    Header unset Server
</IfModule>

# ---------------------------------------------------------------------------
# Correct MIME types
# ---------------------------------------------------------------------------
<IfModule mod_mime.c>
    AddType image/svg+xml .svg
    AddType application/font-woff2 .woff2
    AddType image/x-icon .ico
    AddType application/manifest+json .webmanifest
</IfModule>

# Protect dotfiles (except .well-known)
<FilesMatch "^\.(?!well-known)">
    Require all denied
</FilesMatch>

# No PHP or other server-side scripts run on this static site: deny them outright,
# so requests never reach the PHP engine (PHP2Shell CVE-2026-109618/109619 and future PHP bugs)
<FilesMatch "\.(php[0-9]?|phtml|phar|phps|pht|cgi|pl|py|pyc|sh|asp|aspx|jsp)$">
    Require all denied
</FilesMatch>

# Never serve configs, logs, backups or archives that might land in the web root
<FilesMatch "(\.(sql|bak|old|orig|swp|log|env|ini|yml|yaml|lock|zip|tar|gz|tgz|7z|rar)|^(error_log|composer\.json|package\.json|package-lock\.json))$">
    Require all denied
</FilesMatch>
"""
    with open(os.path.join(DIST, ".htaccess"), "w", encoding="utf-8") as f:
        f.write(txt.replace("__CSP__", csp_policy()))


def _find_ttf(bold=False):
    names = (["DejaVuSans-Bold.ttf", "DejaVuSans.ttf"] if bold else ["DejaVuSans.ttf"])
    roots = ["/usr/share/fonts", "/usr/local/share/fonts",
             os.path.join(os.path.dirname(__file__), "assets", "fonts")]
    for r in roots:
        for dp, _, fs in os.walk(r) if os.path.isdir(r) else []:
            for want in names:
                if want in fs:
                    return os.path.join(dp, want)
    return None


def generate_site_images():
    """Generate favicon.ico, apple-touch-icon.png and og-default.jpg if Pillow is available.
    The site works fine without them (favicon.svg is shipped as a vector fallback)."""
    site_dir = os.path.join(DIST, "assets", "images", "site")
    os.makedirs(site_dir, exist_ok=True)
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        print("  (Pillow not available — skipping raster favicon/OG; favicon.svg still shipped)")
        return

    GRAPHITE = (18, 22, 29)
    AMBER = (245, 166, 35)
    WHITE = (246, 247, 249)

    def font(sz, bold=True):
        p = _find_ttf(bold)
        try:
            return ImageFont.truetype(p, sz) if p else ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()

    # favicon.ico + png (rounded amber tile with "AJ")
    def mark(size):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        r = int(size * 0.22)
        d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=GRAPHITE)
        d.rounded_rectangle([int(size*0.06), int(size*0.06), int(size*0.94), int(size*0.94)],
                            radius=int(r*0.8), outline=AMBER, width=max(2, int(size*0.05)))
        f = font(int(size * 0.5))
        t = "AJ"
        try:
            bb = d.textbbox((0, 0), t, font=f)
            tw, th = bb[2]-bb[0], bb[3]-bb[1]
            d.text(((size-tw)/2 - bb[0], (size-th)/2 - bb[1]), t, font=f, fill=AMBER)
        except Exception:
            d.text((size*0.25, size*0.25), t, fill=AMBER)
        return img

    try:
        ico = mark(64)
        ico.save(os.path.join(DIST, "favicon.ico"),
                 sizes=[(16, 16), (32, 32), (48, 48)])
        mark(180).convert("RGB").save(os.path.join(site_dir, "apple-touch-icon.png"))
        mark(512).save(os.path.join(site_dir, "logo.png"))
    except Exception as e:
        print(f"  (favicon generation skipped: {e})")

    # OG default 1200x630
    try:
        W, H = 1200, 630
        og = Image.new("RGB", (W, H), GRAPHITE)
        d = ImageDraw.Draw(og)
        for i in range(H):  # subtle vertical gradient
            k = i / H
            d.line([(0, i), (W, i)], fill=(int(18+8*k), int(22+8*k), int(29+10*k)))
        d.rectangle([0, 0, 16, H], fill=AMBER)
        d.text((80, 150), "AL JAWAREH", font=font(96), fill=WHITE)
        d.text((84, 262), "AUTO SPARE PARTS", font=font(44), fill=AMBER)
        d.text((84, 360), "Genuine & OEM parts for premium European", font=font(34), fill=(200, 205, 213))
        d.text((84, 404), "& American vehicles — Sharjah, UAE", font=font(34), fill=(200, 205, 213))
        d.text((84, 512), "WhatsApp  050 149 4916", font=font(36), fill=WHITE)
        og.save(os.path.join(site_dir, "og-default.jpg"), quality=88)
    except Exception as e:
        print(f"  (OG image generation skipped: {e})")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def verify_build():
    """Check the finished site before it can go live. Any problem makes the build exit non-zero,
    so the deploy command (git pull && python3 build.py && cp ...) stops and the live site keeps
    the last good version."""
    problems = []
    required = ["index.html", "404.html", "sitemap.xml", "robots.txt", ".htaccess", "favicon.ico", "site.webmanifest",
                "assets/css/style.css", "assets/js/main.js", "assets/search.json"]
    for rel in required:
        full = os.path.join(DIST, *rel.split("/"))
        if not os.path.isfile(full) or os.path.getsize(full) == 0:
            problems.append("missing or empty file: " + rel)

    def target_exists(url):
        path = url.split("#")[0].split("?")[0]
        if not path:
            return True
        full = os.path.join(DIST, *path.strip("/").split("/")) if path.strip("/") else DIST
        return os.path.isfile(full) or os.path.isfile(os.path.join(full, "index.html"))

    pages = 0
    for root, _dirs, files in os.walk(DIST):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            full = os.path.join(root, fn)
            rel = "/" + os.path.relpath(full, DIST).replace(os.sep, "/")
            with open(full, encoding="utf-8") as f:
                h = f.read()
            if rel.startswith("/go/"):
                continue
            pages += 1
            if len(re.findall(r"<h1[ >]", h)) != 1:
                problems.append(rel + ": expected exactly one <h1>")
            m = re.search(r"<title>(.*?)</title>", h, re.S)
            if not m or not m.group(1).strip():
                problems.append(rel + ": empty <title>")
            if 'name="description" content="' not in h:
                problems.append(rel + ": no meta description")
            if rel != "/404.html" and '<link rel="canonical"' not in h:
                problems.append(rel + ": no canonical link")
            if "</html>" not in h[-20:]:
                problems.append(rel + ": page looks truncated")
            for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
                try:
                    json.loads(blk)
                except ValueError:
                    problems.append(rel + ": invalid JSON-LD")
            for url in set(re.findall(r'(?:href|src)="(/[^"]*)"', h)):
                if not target_exists(url):
                    problems.append(rel + ": broken link or asset " + url)
            for srcset in re.findall(r'(?:srcset|imagesrcset)="([^"]+)"', h):
                for part in srcset.split(","):
                    url = part.strip().split(" ")[0]
                    if url.startswith("/") and not target_exists(url):
                        problems.append(rel + ": broken image " + url)
    if pages != len(PAGES) + 1:
        problems.append("page count mismatch: %d html pages for %d sitemap entries" % (pages, len(PAGES)))
    with open(os.path.join(DIST, ".htaccess"), encoding="utf-8") as f:
        ht = f.read()
    if "__CSP__" in ht or "Content-Security-Policy" not in ht:
        problems.append(".htaccess: security policy was not generated")
    with open(os.path.join(DIST, "sitemap.xml"), encoding="utf-8") as f:
        if f.read().count("<loc>") < len(PAGES):
            problems.append("sitemap.xml: fewer URLs than pages")
    return problems


def main():
    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)

    copy_assets()

    build_home()
    build_brands_index()
    build_parts_index()
    for b in BRANDS:
        build_brand(b)
    for c in CATEGORIES:
        build_category(c)
    for b in BRANDS:
        for c in CATEGORIES:
            build_brand_category(b, c)
    build_locations_index()
    for l in LOCATIONS:
        build_location(l)
    build_about()
    build_contact()
    build_faq()
    build_request()
    build_blog_index()
    if BRANCH_1:
        build_branch()
    for p in POSTS:
        build_post(p)
    build_404()

    build_sitemap()
    build_robots()
    build_wa_redirects()
    if ADS_JS:
        os.makedirs(os.path.join(DIST, "assets", "js"), exist_ok=True)
        with open(os.path.join(DIST, "assets", "js", "site-init.js"), "w", encoding="utf-8") as f:
            f.write(ADS_JS)
    build_llms()
    with open(os.path.join(DIST, "assets", "search.json"), "w", encoding="utf-8") as f:
        f.write(SEARCH_JSON)
    with open(os.path.join(DIST, "site.webmanifest"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"name": SITE["name"], "short_name": "Al Jawareh", "start_url": "/", "display": "browser",
                            "background_color": "#F5F3ED", "theme_color": "#12332B",
                            "icons": [{"src": "/assets/images/site/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                      {"src": "/assets/images/site/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=2))
    build_htaccess()

    n_bc = len(BRANDS) * len(CATEGORIES)
    print("=" * 60)
    print(f"  Built {len(PAGES)} URLs into dist/")
    print("-" * 60)
    print(f"  Home ............................ 1")
    print(f"  Brand pages ..................... {len(BRANDS)}")
    print(f"  Category pages .................. {len(CATEGORIES)}")
    print(f"  Brand x Category pages .......... {n_bc}")
    print(f"  Location pages .................. {len(LOCATIONS)}")
    print(f"  Blog (index + posts) ............ {1 + len(POSTS)}")
    print(f"  Core (brands/parts/locations idx, about, contact, faq, request) .. 7")
    print(f"  + 404.html, sitemap.xml, robots.txt, .htaccess")
    print("=" * 60)
    problems = verify_build()
    if problems:
        print("  BUILD CHECK FAILED: %d problem(s). The site was NOT approved for deploy." % len(problems))
        for msg in problems[:40]:
            print("   - " + msg)
        sys.exit(1)
    print("  Build check passed: links, assets, headings, metadata and structured data are all valid.")


if __name__ == "__main__":
    main()
