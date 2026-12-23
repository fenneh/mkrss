from datetime import UTC, datetime, timedelta

from mkrss.models import Feed, Item
from mkrss.rss import _to_datetime, build_feed_xml, feed_self_url


def _feed() -> Feed:
    return Feed(
        id=1,
        slug="aisi-blog-3f9c2a1b",
        source_url="https://www.aisi.gov.uk/blog",
        title="AISI Blog",
        description="Posts from AISI",
        link="https://www.aisi.gov.uk/blog",
        extraction_mode="css",
        render_mode="http",
        item_selector="div.work-card-wrapper",
        global_pattern=None,
        item_pattern=None,
        reverse_order=False,
        title_template="{title}",
        link_template="{link}",
        description_template="{description}",
        refresh_minutes=30,
        user_agent=None,
        encoding=None,
        last_fetched_at=None,
        last_status=None,
        last_error=None,
        last_item_count=None,
        created_at="2026-04-27T00:00:00Z",
        updated_at="2026-04-27T00:00:00Z",
        fields=[],
    )


def _item(suffix: str) -> Item:
    return Item(
        id=int(suffix[-1]) if suffix[-1].isdigit() else 1,
        feed_id=1,
        guid=f"guid-{suffix}",
        title=f"Title {suffix}",
        link=f"https://www.aisi.gov.uk/blog/{suffix}",
        description=f"<p>Body {suffix}</p>",
        published_at="2026-04-25T10:00:00Z",
        raw_fields_json="{}",
        first_seen_at="2026-04-25T10:00:00Z",
    )


def test_builds_well_formed_rss():
    xml = build_feed_xml(_feed(), [_item("a"), _item("b")], base_url="https://mkrss.local")
    text = xml.decode()
    assert "<rss" in text
    assert "<channel>" in text
    assert "<title>AISI Blog</title>" in text
    assert "https://mkrss.local/feeds/aisi-blog-3f9c2a1b.xml" in text
    assert "Title a" in text
    assert "Title b" in text
    assert "https://www.aisi.gov.uk/blog/a" in text


def test_self_link_uses_base_url():
    xml = build_feed_xml(_feed(), [], base_url="http://localhost:8000")
    assert b"http://localhost:8000/feeds/aisi-blog-3f9c2a1b.xml" in xml


def test_feed_self_url_strips_trailing_slash():
    assert feed_self_url("https://example.com/", "my-feed") == "https://example.com/feeds/my-feed.xml"


def test_to_datetime_none_returns_utc_now():
    before = datetime.now(UTC)
    result = _to_datetime(None)
    after = datetime.now(UTC)
    assert before <= result <= after
    assert result.tzinfo is not None


def test_to_datetime_empty_returns_utc_now():
    before = datetime.now(UTC)
    result = _to_datetime("")
    after = datetime.now(UTC)
    assert before <= result <= after


def test_to_datetime_iso_with_tz_preserved():
    result = _to_datetime("2026-04-01T10:00:00+00:00")
    assert result == datetime(2026, 4, 1, 10, 0, 0, tzinfo=UTC)


def test_to_datetime_naive_gets_utc():
    result = _to_datetime("2026-04-01T10:00:00")
    assert result.tzinfo is UTC
    assert result.year == 2026 and result.month == 4 and result.day == 1


def test_to_datetime_non_utc_offset_preserved():
    result = _to_datetime("2026-04-01T12:00:00+02:00")
    assert result.utcoffset() == timedelta(hours=2)


def test_to_datetime_invalid_string_returns_utc_now():
    before = datetime.now(UTC)
    result = _to_datetime("not-a-date")
    after = datetime.now(UTC)
    assert before <= result <= after
    assert result.tzinfo is not None


def test_build_feed_xml_preserves_item_order():
    xml = build_feed_xml(
        _feed(), [_item("first"), _item("second"), _item("third")], base_url="https://x.test"
    )
    text = xml.decode()
    assert text.index("Title first") < text.index("Title second") < text.index("Title third")


def test_build_feed_xml_unparseable_published_at_falls_back_to_first_seen_at():
    item = _item("a")
    item.published_at = "not-a-valid-date"
    item.first_seen_at = "2024-03-15T12:30:00Z"
    xml = build_feed_xml(_feed(), [item], base_url="https://x.test").decode()
    assert "Fri, 15 Mar 2024 12:30:00 +0000" in xml


def test_build_feed_xml_strips_invalid_xml_control_chars():
    feed = _feed()
    feed.title = "Feed\x00 Title\x0b"
    item = _item("a")
    item.title = "Bad\x0cTitle\x1f"
    item.description = "<p>Hello\x08World</p>"
    xml = build_feed_xml(feed, [item], base_url="https://x.test").decode()
    assert "Feed Title" in xml
    assert "BadTitle" in xml
    assert "HelloWorld" in xml


def test_build_feed_xml_empty_feed_link_falls_back_to_self_url():
    feed = _feed()
    feed.link = ""
    xml = build_feed_xml(feed, [], base_url="https://x.test").decode()
    assert "https://x.test/feeds/aisi-blog-3f9c2a1b.xml" in xml
