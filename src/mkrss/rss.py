import re
from datetime import UTC, datetime

from dateutil import parser as date_parser
from feedgen.feed import FeedGenerator

from .models import Feed, Item

_XML_INVALID_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _clean_xml(value: str) -> str:
    return _XML_INVALID_RE.sub("", value)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = date_parser.parse(value)
    except (ValueError, OverflowError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def _to_datetime(value: str | None) -> datetime:
    return _parse_datetime(value) or datetime.now(UTC)


def feed_self_url(base_url: str, slug: str) -> str:
    return f"{base_url.rstrip('/')}/feeds/{slug}.xml"


def build_feed_xml(feed: Feed, items: list[Item], *, base_url: str) -> bytes:
    fg = FeedGenerator()
    self_url = feed_self_url(base_url, feed.slug)
    title = _clean_xml(feed.title) or feed.slug
    description = _clean_xml(feed.description) or title
    feed_link = _clean_xml(feed.link) or self_url

    fg.id(self_url)
    fg.title(title)
    fg.link(href=self_url, rel="self")
    fg.link(href=feed_link, rel="alternate")
    fg.description(description)
    fg.language("en")
    fg.generator("mkrss")

    for item in items:
        fe = fg.add_entry(order="append")
        item_link = _clean_xml(item.link)
        item_title = _clean_xml(item.title) or item_link
        fe.id(item.guid)
        fe.title(item_title)
        fe.link(href=item_link)
        if item.description:
            fe.description(_clean_xml(item.description))
        fe.guid(item.guid, permalink=False)
        pub_dt = (
            _parse_datetime(item.published_at) or _parse_datetime(item.first_seen_at) or datetime.now(UTC)
        )
        fe.pubDate(pub_dt)

    return fg.rss_str(pretty=True)
