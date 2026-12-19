from hamlet.site import parse_site, SiteError
import pytest

SAMPLE = """\
=== root
W4ERJ hamlet, Johnston SC. 1=News 2=WX 3=Msg ?=Help
Welcome to W4ERJ's hamlet in Johnston, South Carolina (EM93).
=> 1 news Station news
=> 2 wx Weather
=== news
NEWS: Testing Mercury on 40m this week. 0=Menu
Testing Mercury on 40 m this week. Reports welcome.
=== wx
WX: Sunny, 61F, wind NW 5.
@cw: WX SUNNY 61F WIND NW 5
"""


def test_parses_pages_by_id():
    site = parse_site(SAMPLE)
    assert set(site.pages) == {"root", "news", "wx"}


def test_card_is_first_line():
    site = parse_site(SAMPLE)
    assert site.card("news") == "NEWS: Testing Mercury on 40m this week. 0=Menu"


def test_links_are_numbered_choices():
    site = parse_site(SAMPLE)
    assert site.pages["root"].links == {"1": ("news", "Station news"), "2": ("wx", "Weather")}


def test_card_longer_than_67_is_rejected():
    with pytest.raises(SiteError):
        parse_site("=== root\n" + "x" * 68 + "\n")


def test_cw_form_is_first_12_words_uppercased_with_k():
    site = parse_site(SAMPLE)
    assert site.cw("news") == "NEWS: TESTING MERCURY ON 40M THIS WEEK. 0=MENU K"


def test_cw_override_wins():
    site = parse_site(SAMPLE)
    assert site.cw("wx") == "WX SUNNY 61F WIND NW 5 K"


def test_menu_form_lists_numbered_links_and_navigation():
    site = parse_site(SAMPLE)
    menu = site.menu("root")
    assert "Welcome to W4ERJ's hamlet" in menu
    assert " 1 Station news" in menu
    assert " 2 Weather" in menu
    assert "B Bye" in menu


def test_subpage_menu_offers_back():
    site = parse_site(SAMPLE)
    assert "0 Back" in site.menu("news")


def test_directives_are_not_shown_in_menu():
    site = parse_site(SAMPLE)
    assert "@cw" not in site.menu("wx")


def test_root_is_required():
    with pytest.raises(SiteError):
        parse_site("=== news\nhello\n")
