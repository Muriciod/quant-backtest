import re
from pathlib import Path

from quant_terminal.desktop import page, navigation

ROOT = Path(__file__).resolve().parents[1]


def test_desktop_offline_policy_and_fresh_script_nonce():
    markup = page(ROOT)
    assert "Content-Security-Policy" in markup
    assert "connect-src 'none'" in markup and "default-src 'none'" in markup
    assert "form-action 'none'" in markup and "base-uri 'none'" in markup
    assert "<script src" not in markup and "<link " not in markup
    nonce = re.search("'nonce-([^']+)'", markup)[1]
    assert nonce not in page(ROOT)
    assert f'<script nonce="{nonce}">' in markup
    assert "pywebviewready" in markup and "Quant Terminal" in markup
    assert len(markup.encode("utf-8")) < 2_000_000


def test_navigation_cannot_change_the_document():
    class Event:
        Cancel = False
    for uri in ["file:///C:/Windows", "https://example.org", "javascript:alert(1)", "data:text/html,", "http://localhost/"]:
        event = Event()
        event.Uri = uri
        navigation(None, event)
        assert event.Cancel
    event = Event()
    event.Uri = "about:blank"
    navigation(None, event)
    assert not event.Cancel
    event.Uri = "data:text/html;charset=utf-8;base64,YWJj"
    navigation(None, event, "abc")
    assert not event.Cancel
    navigation(None, event, "abd")
    assert event.Cancel
