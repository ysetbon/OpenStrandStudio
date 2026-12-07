"""What's New 2.1 and the Button Guide lines that go with it.

What's New names each feature in a sentence or two and no longer carries the 2.0
section; the buttons, menus and keys behind the features are in the Button Guide
(guide_translations.py). Both build in every language, in the dialog itself.
"""
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_SRC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, _SRC)

from PyQt5.QtWidgets import QApplication

from guide_translations import GUIDE_TRANSLATIONS
from translations import translations

APP = QApplication.instance() or QApplication([])
_KEEP = []
FEATURES = 11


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
    from settings_dialog import SettingsDialog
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
            name = _[key].partition(' - ')[0]
            assert name.format(**SettingsDialog.guide_names(None, _)) in guide, (language, key)
        assert _['close_other_tabs'] in guide, language
        news = dialog.whats_new_text_browser.toPlainText()
        assert news.count('\n') >= FEATURES and '2.0' not in news, language
    dialog.hide()
