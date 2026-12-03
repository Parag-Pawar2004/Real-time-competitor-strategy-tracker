"""
Extract a listing's price, rating and stock from a retailer product page.

Why the original extractor produced bad data
--------------------------------------------
It scraped search-results pages, where the first price on the page often
belongs to an advert, an accessory or a different storage variant. When its
selectors missed, it fell back to the first "Rs <number>" anywhere in the
text. That is how stored prices ended up as a constant 10,000 or as the price
of a phone case.

This module does three things differently:

1. It reads fixed product pages, one tracked variant per series, so a price
   series always describes the same item.
2. It tries the most stable sources first. Structured data (JSON-LD and
   product meta tags) exists for search engines and changes rarely. CSS class
   names on retail sites are machine-generated and change often, so they are
   the fallback, never the first choice.
3. It never guesses. If no trusted source yields a price, the result says so
   and nothing is stored. Each result records which method produced it, so a
   selector going stale shows up in the run log instead of in the data.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

from bs4 import BeautifulSoup

PRICE_PATTERN = re.compile(r"(\d[\d,]*(?:\.\d+)?)")


@dataclass
class ParsedListing:
    price: float | None = None
    mrp: float | None = None
    # Lowest price the page advertises after offers ("Buy at ₹..."), if shown.
    offer_price: float | None = None
    rating: float | None = None
    review_count: int | None = None
    in_stock: bool | None = None
    title: str | None = None
    method: str | None = None
    blocked: bool = False
    site_error: bool = False
    notes: list[str] = field(default_factory=list)
    # Review snippets shown on the product page itself (no extra requests).
    reviews: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


# ---- Small helpers ----------------------------------------------------------

def to_number(text) -> float | None:
    """Turn '₹79,900.00' or '79900' into 79900.0, or None."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    match = PRICE_PATTERN.search(str(text).replace("₹", " "))
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", ""))
    except ValueError:
        return None


def to_int(text) -> int | None:
    value = to_number(text)
    return int(value) if value is not None else None


def first_text(soup: BeautifulSoup, selectors: list[str]) -> tuple[str | None, str | None]:
    """Return (text, selector) for the first selector that matches."""
    for selector in selectors:
        element = soup.select_one(selector)
        if element is not None:
            text = element.get_text(" ", strip=True)
            if text:
                return text, selector
    return None, None


def json_ld_products(soup: BeautifulSoup) -> list[dict]:
    """Every schema.org Product object embedded in the page."""
    products: list[dict] = []
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = tag.string or tag.get_text()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        stack = payload if isinstance(payload, list) else [payload]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            if "@graph" in node:
                stack.extend(node["@graph"] if isinstance(node["@graph"], list) else [node["@graph"]])
            kind = node.get("@type")
            kinds = kind if isinstance(kind, list) else [kind]
            if "Product" in kinds:
                products.append(node)
    return products


def from_json_ld(soup: BeautifulSoup, listing: ParsedListing) -> bool:
    """Fill the listing from schema.org Product data. True if a price was found."""
    for product in json_ld_products(soup):
        offers = product.get("offers")
        offers = offers if isinstance(offers, list) else [offers] if offers else []
        for offer in offers:
            if not isinstance(offer, dict):
                continue
            price = to_number(offer.get("price") or offer.get("lowPrice"))
            if price is None:
                continue
            listing.price = price
            availability = str(offer.get("availability", "")).lower()
            if availability:
                listing.in_stock = "instock" in availability or "in_stock" in availability
            listing.title = listing.title or product.get("name")
            rating = product.get("aggregateRating") or {}
            if isinstance(rating, dict):
                listing.rating = to_number(rating.get("ratingValue"))
                listing.review_count = to_int(
                    rating.get("reviewCount") or rating.get("ratingCount")
                )
            listing.method = "json-ld"
            return True
    return False


def from_meta(soup: BeautifulSoup, listing: ParsedListing) -> bool:
    """Open Graph / product meta tags, used by some product pages."""
    for name in ("product:price:amount", "og:price:amount", "twitter:data1"):
        tag = soup.find("meta", attrs={"property": name}) or soup.find(
            "meta", attrs={"name": name}
        )
        if tag and tag.get("content"):
            price = to_number(tag["content"])
            if price:
                listing.price = price
                listing.method = f"meta:{name}"
                return True
    return False


# ---- Block pages ------------------------------------------------------------

BLOCK_MARKERS = (
    "enter the characters you see below",
    "/errors/validatecaptcha",
    "to discuss automated access to amazon data",
    "api-services-support@amazon.com",
    "are you a human",
    "unusual traffic",
    "recaptcha",
    "access denied",
)


SITE_ERROR_MARKERS = (
    'class="errorcode"',                               # Flipkart "Something went wrong" E00x pages
    "sorry! we couldn't find that page",
    "looking for something?",                          # Amazon dog page
)


def looks_like_site_error(html: str) -> bool:
    """True for the retailer's own error page (not a block, not a product)."""
    lowered = html.lower()
    return any(marker in lowered for marker in SITE_ERROR_MARKERS)


def looks_blocked(html: str) -> bool:
    """True when the page is a bot challenge rather than a product page.

    The collector backs off when it sees one. It deliberately does not try to
    solve or get around challenges: a site that is asking automated clients to
    stop is answered by stopping.
    """
    lowered = html[:200_000].lower()
    return any(marker in lowered for marker in BLOCK_MARKERS)



# ---- Review snippets ----------------------------------------------------------

MAX_REVIEWS_PER_PAGE = 10


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").replace("READ MORE", "").strip()


def reviews_from_json_ld(soup: BeautifulSoup) -> list[dict]:
    """schema.org Product.review entries, when a page includes them."""
    found = []
    for product in json_ld_products(soup):
        reviews = product.get("review") or []
        reviews = reviews if isinstance(reviews, list) else [reviews]
        for review in reviews:
            if not isinstance(review, dict):
                continue
            body = _clean(review.get("reviewBody") or review.get("description"))
            if not body:
                continue
            rating = review.get("reviewRating") or {}
            found.append({
                "rating": to_number(rating.get("ratingValue")) if isinstance(rating, dict) else None,
                "title": _clean(review.get("name")),
                "text": body,
                "date": str(review.get("datePublished") or ""),
            })
    return found[:MAX_REVIEWS_PER_PAGE]


def amazon_reviews(soup: BeautifulSoup) -> list[dict]:
    found = []
    for block in soup.select('[data-hook="review"]')[:MAX_REVIEWS_PER_PAGE]:
        body = block.select_one('[data-hook="review-body"]')
        text = _clean(body.get_text(" ", strip=True) if body else "")
        if not text:
            continue
        star = block.select_one('[data-hook="review-star-rating"], [data-hook="cmps-review-star-rating"]')
        title = block.select_one('[data-hook="review-title"]')
        date = block.select_one('[data-hook="review-date"]')
        star_text = star.get_text(" ", strip=True) if star else ""
        found.append({
            "rating": to_number(star_text.split(" out of")[0]) if star_text else None,
            # Amazon titles start with the star text; keep only the words.
            "title": _clean(title.get_text(" ", strip=True) if title else "").split("stars ")[-1],
            "text": text,
            "date": _clean(date.get_text(" ", strip=True) if date else ""),
        })
    return found


# Flipkart review blocks: rating badge, title, body. Class names rotate, so
# both recent generations are listed.
FLIPKART_REVIEW_BLOCK = ["div.col.EPCmJX", "div.col._2wzgFH", "div.RcXBOT"]
FLIPKART_REVIEW_TEXT = ["div.ZmyHeo", "div.t-ZTKy", "div._6K-7Co"]
FLIPKART_REVIEW_TITLE = ["p.z9E0IG", "p._2-N8zT"]
FLIPKART_REVIEW_RATING = ["div.XQDdHH.Ga3i8K", "div._3LWZlK._1BLPMq", "div.XQDdHH"]


def flipkart_reviews(soup: BeautifulSoup) -> list[dict]:
    blocks = []
    for selector in FLIPKART_REVIEW_BLOCK:
        blocks = soup.select(selector)
        if blocks:
            break
    found = []
    for block in blocks[:MAX_REVIEWS_PER_PAGE]:
        text, _ = first_text(block, FLIPKART_REVIEW_TEXT)
        if not text:
            continue
        title, _ = first_text(block, FLIPKART_REVIEW_TITLE)
        rating, _ = first_text(block, FLIPKART_REVIEW_RATING)
        found.append({"rating": to_number(rating), "title": _clean(title), "text": _clean(text), "date": ""})
    return found


# ---- Retailer parsers -------------------------------------------------------

# Ordered most stable first. Amazon's ids have been steady for years; its
# class-only selectors are a last resort.
AMAZON_PRICE = [
    "#corePriceDisplay_desktop_feature_div .priceToPay .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .a-price .a-offscreen",
    "#corePrice_feature_div .a-price .a-offscreen",
    "#corePrice_desktop .a-price .a-offscreen",
    "#apex_desktop .a-price .a-offscreen",
    "#priceblock_dealprice",
    "#priceblock_ourprice",
    "#tp_price_block_total_price_ww .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .a-price-whole",
]
AMAZON_MRP = [
    "#corePriceDisplay_desktop_feature_div .basisPrice .a-offscreen",
    "#corePrice_desktop .a-text-price .a-offscreen",
    ".basisPrice .a-offscreen",
]
AMAZON_TITLE = ["#productTitle", "#title"]
AMAZON_RATING = ["#acrPopover .a-icon-alt", "#averageCustomerReviews .a-icon-alt", "span.a-icon-alt"]
AMAZON_REVIEWS = ["#acrCustomerReviewText"]
AMAZON_STOCK = ["#availability", "#outOfStock"]

# Flipkart's class names are generated and rotate. Both the current names and
# the previous generation are listed, newest first; when a run logs
# "no price found" for Flipkart, this list is the first thing to update.
FLIPKART_PRICE = ["div.Nx9bqj.CxhGGd", "div.Nx9bqj", "div._30jeq3._16Jk6d", "div._30jeq3"]
FLIPKART_MRP = ["div.yRaY8j.A6\\+E6v", "div.yRaY8j", "div._3I9_wc._2p6lqe", "div._3I9_wc"]
FLIPKART_TITLE = ["span.VU-ZEz", "h1 span.B_NuCI", "span.B_NuCI", "h1"]
FLIPKART_RATING = ["div.XQDdHH", "div._3LWZlK"]
FLIPKART_REVIEWS = ["span.Wphh3N", "span._2_R_DZ"]
FLIPKART_SOLD_OUT = ["div.Z8JjpR", "div._16FRp0"]


def parse_amazon(html: str) -> ParsedListing:
    listing = ParsedListing()
    if looks_blocked(html):
        listing.blocked = True
        listing.notes.append("bot challenge page")
        return listing
    if looks_like_site_error(html) and "productTitle" not in html:
        listing.site_error = True
        listing.notes.append("retailer error page; will retry next run")
        return listing

    soup = BeautifulSoup(html, "html.parser")
    listing.title, _ = first_text(soup, AMAZON_TITLE)

    if not (from_json_ld(soup, listing) or from_meta(soup, listing)):
        text, selector = first_text(soup, AMAZON_PRICE)
        if text:
            listing.price = to_number(text)
            listing.method = f"css:{selector}"

    mrp_text, _ = first_text(soup, AMAZON_MRP)
    listing.mrp = to_number(mrp_text)

    if listing.rating is None:
        rating_text, _ = first_text(soup, AMAZON_RATING)
        # "4.5 out of 5 stars" -> 4.5
        listing.rating = to_number(rating_text.split(" out of")[0]) if rating_text else None
    if listing.review_count is None:
        reviews_text, _ = first_text(soup, AMAZON_REVIEWS)
        listing.review_count = to_int(reviews_text)

    if listing.in_stock is None:
        stock_text, _ = first_text(soup, AMAZON_STOCK)
        if stock_text:
            lowered = stock_text.lower()
            listing.in_stock = not ("unavailable" in lowered or "out of stock" in lowered)

    listing.reviews = reviews_from_json_ld(soup) or amazon_reviews(soup)
    if listing.price is None:
        listing.notes.append("no price found by structured data or selectors")
    return listing


FLIPKART_DISCOUNT_BLOCK = re.compile(r"(\d{1,2})%\s*\|\s*([\d,]{4,})\s*\|\s*₹\s?([\d,]{4,})")
FLIPKART_OFFER = re.compile(r"Buy at\s*₹\s?([\d,]{3,})")
DESCRIPTION_RS = re.compile(r"Rs\.?\s?([\d,]+(?:\.\d+)?)")


def flipkart_text_fallbacks(soup: BeautifulSoup, listing: ParsedListing) -> None:
    """MRP and offer price from the visible price block, when CSS misses.

    Flipkart renders the block as "<discount>% | <MRP> | ₹<price>"; the
    discount block is only matched when its price equals the price already
    read from structured data, so a neighbouring product's block can't leak in.
    The JSON-LD description also states the list price as "Rs.<MRP>".
    """
    text = soup.get_text(" | ", strip=True)
    if listing.mrp is None and listing.price:
        for match in FLIPKART_DISCOUNT_BLOCK.finditer(text[:20_000]):
            mrp, price = to_number(match.group(2)), to_number(match.group(3))
            if price == listing.price and mrp and mrp > price:
                listing.mrp = mrp
                break
    if listing.mrp is None and listing.price:
        for product in json_ld_products(soup):
            match = DESCRIPTION_RS.search(str(product.get("description", "")))
            if match:
                stated = to_number(match.group(1))
                if stated and listing.price <= stated <= listing.price * 2:
                    listing.mrp = stated
                break
    if listing.offer_price is None and listing.price:
        match = FLIPKART_OFFER.search(text[:20_000])
        if match:
            offer = to_number(match.group(1))
            if offer and 0.5 * listing.price <= offer <= listing.price:
                listing.offer_price = offer


def parse_flipkart(html: str) -> ParsedListing:
    listing = ParsedListing()
    if looks_blocked(html):
        listing.blocked = True
        listing.notes.append("bot challenge page")
        return listing
    if looks_like_site_error(html) and "application/ld+json" not in html:
        listing.site_error = True
        listing.notes.append("retailer error page (e.g. Flipkart E002); will retry next run")
        return listing

    soup = BeautifulSoup(html, "html.parser")
    title, _ = first_text(soup, FLIPKART_TITLE)
    listing.title = title

    if not (from_json_ld(soup, listing) or from_meta(soup, listing)):
        text, selector = first_text(soup, FLIPKART_PRICE)
        if text:
            listing.price = to_number(text)
            listing.method = f"css:{selector}"

    mrp_text, _ = first_text(soup, FLIPKART_MRP)
    listing.mrp = to_number(mrp_text)
    flipkart_text_fallbacks(soup, listing)

    if listing.rating is None:
        rating_text, _ = first_text(soup, FLIPKART_RATING)
        listing.rating = to_number(rating_text)
    if listing.review_count is None:
        reviews_text, _ = first_text(soup, FLIPKART_REVIEWS)
        # "1,23,456 Ratings & 5,678 Reviews" -> 5678 reviews when present
        if reviews_text:
            match = re.search(r"([\d,]+)\s*Reviews", reviews_text, flags=re.I)
            listing.review_count = to_int(match.group(1) if match else reviews_text)

    if listing.in_stock is None:
        sold_out, _ = first_text(soup, FLIPKART_SOLD_OUT)
        listing.in_stock = not (sold_out and "sold out" in sold_out.lower())

    listing.reviews = reviews_from_json_ld(soup) or flipkart_reviews(soup)
    if listing.price is None:
        listing.notes.append("no price found by structured data or selectors")
    return listing


PARSERS = {"Amazon": parse_amazon, "Flipkart": parse_flipkart}


def parse(source: str, html: str) -> ParsedListing:
    try:
        return PARSERS[source](html)
    except KeyError as error:
        raise ValueError(f"No parser for retailer '{source}'") from error
