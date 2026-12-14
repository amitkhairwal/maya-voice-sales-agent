from app.search import build_where, filter_tags, normalize_filters
from app.speech import SentenceBuffer, clean_for_speech


def test_normalize_handles_messy_llm_arguments():
    f = normalize_filters(bhk="3", city="gurugram", locality=None, max_price_cr="2 crore",
                          facing="North East", amenities=["Swimming Pool", "gym"])
    assert f == {"bhk": 3, "city": "Gurgaon", "max_price_cr": 2.0, "facing": "north-east",
                 "amenities": ["gym", "pool"]}


def test_city_in_locality_slot_moves_to_city():
    assert normalize_filters(locality="New Delhi") == {"city": "Delhi"}


def test_nulls_are_dropped():
    assert normalize_filters(bhk="null", locality="none", max_price_cr=0, amenities=["null"]) == {}


def test_where_is_parameterized():
    where, args = build_where({"bhk": 3, "locality": "Golf Course'; DROP TABLE flats;--"})
    assert "DROP" not in where
    assert args == [3, "%Golf Course'; DROP TABLE flats;--%"]


def test_tags():
    assert filter_tags({"bhk": 3, "locality": "sohna road", "max_price_cr": 1.5, "amenities": ["gym"]}) == [
        "3 BHK", "Sohna Road", "Under ₹1.5 Cr", "Gym"]


def test_sentence_buffer_releases_whole_sentences_only():
    b = SentenceBuffer()
    assert b.push("Yes, I found 4 flats. The first is 1.") == ["Yes, I found 4 flats."]
    assert b.push("9 crore on floor 13. Want") == ["The first is 1.9 crore on floor 13."]
    assert b.flush() == "Want"


def test_clean_for_speech():
    assert clean_for_speech("**Price:** ₹1.95 Cr, 1,738 sq ft") == "Price: 1.95 crore, 1,738 square feet"
