"""Planar restyle: palette tokens, flat rules, theme colours and icons."""

import json

DARK_BG = "#0f0f0f"
LIGHT_BG = "#f5f4ef"
ACCENT = "#ffd60a"


def _css(client):
    return client.get("/static/css/app.css").get_data(as_text=True)


def test_stylesheet_defines_planar_palette(client):
    css = _css(client)
    assert "--bg: %s" % DARK_BG in css
    assert "--bg: %s" % LIGHT_BG in css
    assert "--accent: %s" % ACCENT in css
    assert "--accent-text:" in css
    assert "--block:" in css
    assert "--radius: 4px" in css
    assert "--radius-sm: 2px" in css
    assert "--radius-lg: 6px" in css
    assert "--radius-pill: 4px" in css


def test_stylesheet_is_planar_no_blur_or_gradients(client):
    css = _css(client)
    assert "backdrop-filter" not in css
    assert "blur(" not in css
    assert "radial-gradient" not in css
    assert "linear-gradient" not in css


def test_stylesheet_uses_hard_offset_blocks(client):
    css = _css(client)
    assert "0 var(--block)" in css
    assert "0 1px 2px" not in css


def test_manifest_and_theme_colour_match_planar_black(client):
    manifest = json.loads(client.get("/manifest.webmanifest").get_data(as_text=True))
    assert manifest["theme_color"] == DARK_BG
    assert manifest["background_color"] == DARK_BG
    body = client.get("/offline").get_data(as_text=True)
    assert '<meta name="theme-color" content="%s">' % DARK_BG in body


def test_icons_recoloured_to_black_and_yellow(client):
    for path in ("/static/icons/icon.svg", "/static/icons/maskable.svg"):
        svg = client.get(path).get_data(as_text=True)
        assert DARK_BG in svg, path
        assert ACCENT in svg, path
        assert "#0b1220" not in svg, path
        assert "#fb923c" not in svg, path
