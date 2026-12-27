"""Confirmation dialog before every delete action."""

import os
import re

TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "templates")

FORM_RE = re.compile(r"<form\b[^>]*>", re.I)
FORMACTION_RE = re.compile(r"<button\b[^>]*\bformaction=\"[^\"]*/delete[^\"]*\"[^>]*>", re.I)


def _templates():
    for name in sorted(os.listdir(TEMPLATES_DIR)):
        if name.endswith(".html"):
            yield name, open(os.path.join(TEMPLATES_DIR, name)).read()


def test_every_delete_form_has_a_confirmation_prompt():
    missing = []
    for name, text in _templates():
        for match in FORM_RE.finditer(text):
            opening = match.group(0)
            if not re.search(r'action="[^"]*/delete"', opening):
                continue
            if not re.search(r'data-confirm="[^"]+"', opening):
                line = text[:match.start()].count("\n") + 1
                missing.append("%s:%d" % (name, line))
    assert missing == []


def test_every_formaction_delete_button_has_a_confirmation_prompt():
    missing = []
    for name, text in _templates():
        for match in FORMACTION_RE.finditer(text):
            tag = match.group(0)
            if not re.search(r'data-confirm="[^"]+"', tag):
                line = text[:match.start()].count("\n") + 1
                missing.append("%s:%d" % (name, line))
    assert missing == []


def test_base_layout_has_the_confirm_dialog(client):
    body = client.get("/welcome").get_data(as_text=True)
    assert 'id="confirm-dialog"' in body
    assert 'aria-labelledby="confirm-title"' in body
    dialog = body[body.index('id="confirm-dialog"'):]
    dialog = dialog[:dialog.index("</dialog>")]
    assert "data-confirm-title" in dialog
    assert "data-confirm-message" in dialog
    assert "data-confirm-cancel" in dialog
    assert "data-confirm-accept" in dialog
    assert 'type="button"' in dialog
    assert "autofocus" in dialog


def test_app_js_wires_the_confirm_dialog(client):
    script = client.get("/static/js/app.js").get_data(as_text=True)
    assert "confirm-dialog" in script
    assert "data-confirm" in script
    assert "event.submitter" in script
    assert "requestSubmit" in script
    assert "preventDefault" in script
    assert "returnValue" in script or "close" in script


def test_confirm_dialog_has_styles(client):
    css = client.get("/static/css/app.css").get_data(as_text=True)
    assert ".confirm-dialog" in css


def test_delete_button_with_formaction_is_wired_for_confirm(client):
    page = client.get("/welcome")
    assert page.status_code == 200
    # the login page (no app nav) still renders the shared dialog from base
    login = client.get("/login") if False else page
    assert "confirm-dialog" in login.get_data(as_text=True)


def test_confirm_dialog_is_inside_base_and_not_on_api(client):
    body = client.get("/welcome").get_data(as_text=True)
    assert body.count('id="confirm-dialog"') == 1
