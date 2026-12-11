"""What's New 2.1 and the Button Guide lines that go with it.

What's New names each feature in a sentence or two and no longer carries the 2.0
section; the buttons, menus and keys behind the features are in the Button Guide
(guide_translations.py). Both build in every language, in the dialog itself.
"""
import html
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_SRC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, _SRC)

from PyQt5.QtWidgets import QApplication

from guide_translations import GUIDE_TRANSLATIONS
from strand_style_translations import STRAND_STYLE_TRANSLATIONS
from translations import translations

APP = QApplication.instance() or QApplication([])
_KEEP = []
FEATURES = 9


def test_whats_new_is_2_1_only_and_short_in_every_language():
    for language, strings in translations.items():
        page = strings['whats_new_info']
        assert '2.1' in re.search(r'<h2>(.*?)</h2>', page).group(1), language
        assert '<h3>' not in page and '2.0' not in page, language  # the 2.0 section is gone
        items = re.findall(r'<li[^>]*>(.*?)</li>', page)
        assert len(items) == FEATURES, language
        for item in items:
            text = re.sub(r'<[^>]+>', '', item)
            assert len(text) < 260, (language, text)  # a sentence or two, no more
            assert 'Ctrl+' not in text, (language, text)  # keys belong in the Button Guide
        # Strand Style is listed under the name its menu item and dialog use.
        assert '<b>%s:</b>' % STRAND_STYLE_TRANSLATIONS[language]['strand_style_title'] in page, language


def test_guide_lines_exist_in_every_language_and_fill_in():
    from settings_dialog import SettingsDialog
    keys = set(GUIDE_TRANSLATIONS['en'])
    for language, strings in translations.items():
        assert keys <= set(strings), (language, keys - set(strings))
        names = SettingsDialog.guide_names(None, strings)
        for key in keys - {'tab_bar_guide_title'}:
            line = strings[key].format(**names)
            assert ' - ' in line and '{' not in line, (language, key)
        assert strings['stretch_apply'] in strings['stretch_group_desc'].format(**names), language


def test_dialog_shows_both_pages_in_every_language():
    from settings_dialog import SettingsDialog, platform_shortcut_names
    dialog = SettingsDialog(None)
    _KEEP.append(dialog)
    for language in translations:
        dialog.language_code = language
        dialog.update_translations()
        _ = translations[language]
        guide = dialog.button_explanations_text_browser.toPlainText()
        for key in ('tab_bar_guide_title',):
            assert _[key] in guide, language
        for key in ('agent_button_desc', 'stretch_group_desc', 'shortcut_agent_desc', 'tab_menu_desc'):
            name = _[key].partition(' - ')[0].format(**SettingsDialog.guide_names(None, _))
            # The guide names keys as this computer's keyboard has them (⌘J on a Mac).
            assert platform_shortcut_names(name) in guide, (language, key)
        assert _['close_other_tabs'] in guide, language
        news = dialog.whats_new_text_browser.toPlainText()
        assert news.count('\n') >= FEATURES and '2.0' not in news, language
    dialog.hide()


def test_a_mac_switches_tabs_with_the_control_key_too():
    from main_window import tab_switch_keys
    next_keys, previous_keys = tab_switch_keys('darwin')
    assert 'Meta+Tab' in next_keys and 'Ctrl+Tab' in next_keys  # Meta is the Control key on a Mac
    assert {'Meta+Shift+Tab', 'Meta+Shift+Backtab'} <= set(previous_keys)
    for platform in ('win32', 'linux'):
        next_keys, previous_keys = tab_switch_keys(platform)
        assert not any(key.startswith('Meta') for key in next_keys + previous_keys), platform


def test_the_guide_names_mac_keys_on_a_mac():
    from settings_dialog import platform_shortcut_names
    page = ('<b>Ctrl+S</b> - Save <b>Strg+G</b> <b>Ctrl+Shift+D</b> <b>Strg+Umschalt+D</b> <b>Ctrl+Maj+D</b> '
            'Control Points <img src="data:image/png;base64,AbCtrl+x">')
    mac = platform_shortcut_names(page, 'darwin')
    assert '<b>⌘S</b>' in mac and '<b>⌘G</b>' in mac and 'Control Points' in mac
    assert mac.count('<b>⌘⇧D</b>') == 3  # Shift in English, German and French
    assert 'AbCtrl+x' in mac  # picture data is never touched
    assert platform_shortcut_names(page, 'win32') == page


def test_the_dialog_guide_on_a_mac(monkeypatch):
    from settings_dialog import SettingsDialog
    monkeypatch.setattr(sys, 'platform', 'darwin')
    dialog = SettingsDialog(None)
    _KEEP.append(dialog)
    for language in ('en', 'de', 'he'):
        dialog.language_code = language
        dialog.update_translations()
        guide = dialog.button_explanations_text_browser.toPlainText()
        assert 'Ctrl+' not in guide and 'Strg+' not in guide, language
        assert '⌘J' in guide and '⌘S' in guide and 'Cmd' not in guide, language
        assert '⌃Tab / ⌃⇧Tab' in guide and '⌘⇧PgUp' in guide, language
        assert '(Fn+↑ / Fn+↓)' in guide, language
    dialog.hide()


ISS = os.path.join(_SRC, 'inno setup', 'OpenStrand Studio2_1.iss')
ISS_LANGUAGES = {'english': 'en', 'french': 'fr', 'german': 'de', 'italian': 'it', 'spanish': 'es',
                 'portuguese': 'pt', 'hebrew': 'he', 'russian': 'ru', 'finnish': 'fi', 'swedish': 'sv',
                 'japanese': 'ja', 'chinese': 'zh'}


def test_the_windows_installer_shows_whats_new_in_every_language():
    # The Information page (InfoBeforeFile) shows it: the Welcome page is off in Inno Setup 6, and a
    # WelcomeLabel2 under [CustomMessages] is read by nothing.
    with open(ISS, encoding='utf-8') as f:
        script = f.read()
    assert 'WelcomeLabel2' not in script
    files = dict(re.findall(r'^Name: "(\w+)"; MessagesFile: "[^"]+"; InfoBeforeFile: "([^"]+)"', script, re.M))
    assert set(files) == set(ISS_LANGUAGES)
    for name, path in files.items():
        language = ISS_LANGUAGES[name]
        with open(os.path.join(os.path.dirname(ISS), *path.split('\\')), 'rb') as f:
            raw = f.read()
        assert raw.startswith(b'\xef\xbb\xbf'), name  # Inno Setup reads a .txt without a BOM as ANSI
        text = raw.decode('utf-8-sig')
        bullets = [line for line in text.splitlines() if line.startswith('• ')]
        assert len(bullets) == FEATURES, name
        # The same features, word for word, as What's New in the app.
        page = translations[language]['whats_new_info']
        in_app = [html.unescape(re.sub(r'<[^>]+>', '', item))
                  for item in re.findall(r'<li[^>]*>(.*?)</li>', page)]
        assert [b[2:] for b in bullets] == in_app, name
        assert '• %s:' % STRAND_STYLE_TRANSLATIONS[language]['strand_style_title'] in text, name
