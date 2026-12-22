"""Nizom jadvallari hujjatdagi raqamlarga mosligi."""

import pytest

from app.nizom.definition import LEADER_SLOTS, TABLES

EXPECTED = {
    "titled": {"methodical": 36, "international": 10, "science": 34, "social": 20, "leadership": 10},
    "untitled": {"methodical": 36, "international": 8, "science": 34, "social": 22, "leadership": 10},
}


@pytest.mark.parametrize("track", ["titled", "untitled"])
def test_category_totals(track):
    table = TABLES[track]
    assert {c.code: c.max_score for c in table.categories} == EXPECTED[track]
    assert sum(c.max_score for c in table.categories if not c.is_bonus) == 100
    for category in table.categories:
        assert round(sum(i.max_score for i in category.indicators), 2) == category.max_score
        for indicator in category.indicators:
            if indicator.sub_items:
                assert sum(s.max_score for s in indicator.sub_items) >= indicator.max_score


def test_leadership_is_four_times_2_5():
    for table in TABLES.values():
        bonus = next(c for c in table.categories if c.is_bonus)
        (indicator,) = bonus.indicators
        assert [s.max_score for s in indicator.sub_items] == [2.5] * 4
        assert {s.key for s in indicator.sub_items} == set(LEADER_SLOTS.values())


def test_keys_are_unique_inside_a_table():
    for table in TABLES.values():
        keys = [i.key for c in table.categories for i in c.indicators]
        subs = [s.key for c in table.categories for i in c.indicators for s in i.sub_items]
        assert len(keys) == len(set(keys)) and len(subs) == len(set(subs))


@pytest.mark.parametrize("track", TABLES)
def test_content_items_are_hints_not_scored_parts(track):
    content = next(i for c in TABLES[track].categories for i in c.indicators if i.key == "content")
    assert content.sub_items == () and len(content.hints) == 4 and content.max_score == 5


@pytest.mark.parametrize("track", TABLES)
def test_only_leadership_has_scored_sub_items(track):
    """Hujjat yuklanadigan bandlarda a/b/c/d - faqat tavsiya: bitta umumiy yuklash, band chegarasida ball."""
    for category in TABLES[track].categories:
        for indicator in category.indicators:
            if category.is_bonus:
                assert indicator.sub_items
            else:
                assert indicator.sub_items == (), indicator.key
    keys_with_hints = {i.key for c in TABLES[track].categories for i in c.indicators if i.hints}
    assert {"content", "hemis_activity", "qualification", "foreign", "publications", "funding", "awards"} <= keys_with_hints
