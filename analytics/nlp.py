"""
Review sentiment and topics from review snippets seen on real product pages.

* Sentiment: VADER compound score per review (-1..1), checked against the
  star rating the reviewer gave (a sanity check on the lexicon).
* Aspects: keyword lexicon for what phone/laptop/earbud buyers talk about
  (battery, camera, display ...), with the average sentiment of reviews that
  mention each one.
* Topics: TF-IDF + NMF once there are enough reviews to find structure.
"""

from __future__ import annotations

import re

import numpy as np

from . import charts, config, data

ASPECTS = {
    "battery": ["battery", "backup", "charging", "charge", "drain"],
    "camera": ["camera", "photo", "picture", "video", "selfie", "lens"],
    "display": ["display", "screen", "brightness", "refresh"],
    "performance": ["performance", "fast", "speed", "smooth", "lag", "processor", "chip"],
    "heating": ["heat", "heating", "hot", "warm"],
    "sound": ["sound", "audio", "bass", "noise", "anc", "speaker", "call"],
    "build & design": ["design", "build", "look", "premium", "weight", "light", "colour", "color"],
    "price & value": ["price", "value", "money", "worth", "expensive", "cost", "deal", "offer"],
    "delivery & packaging": ["delivery", "delivered", "packaging", "box", "seller"],
    "software": ["ios", "software", "update", "app", "macos", "android", "ui"],
}


def aspects_of(text: str) -> list[str]:
    words = set(re.findall(r"[a-z]+", text.lower()))
    return [a for a, keys in ASPECTS.items() if words & set(keys)]


def run() -> dict:
    reviews = data.load_reviews()
    n = int(len(reviews))
    if n < config.MIN_REVIEWS_SENTIMENT:
        return data.collecting(n, config.MIN_REVIEWS_SENTIMENT, "reviews", "sentiment analysis")
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    analyzer = SentimentIntensityAnalyzer()
    reviews = reviews.copy()
    reviews["body"] = (reviews["title"].fillna("") + ". " + reviews["text"].fillna("")).str.strip(". ")
    reviews["sentiment"] = reviews["body"].map(lambda t: analyzer.polarity_scores(t)["compound"])
    reviews["aspects"] = reviews["body"].map(aspects_of)
    rated = reviews.dropna(subset=["rating"])
    agreement = float(np.corrcoef(rated["rating"], rated["sentiment"])[0, 1]) if len(rated) > 5 and \
        rated["rating"].nunique() > 1 else None

    by_product = (reviews.groupby(["category", "model"])
                  .agg(reviews=("sentiment", "size"), avg_sentiment=("sentiment", "mean"),
                       avg_rating=("rating", "mean"), share_negative=("sentiment", lambda s: (s < -0.05).mean()))
                  .round(3).reset_index())
    exploded = reviews.explode("aspects").dropna(subset=["aspects"])
    by_aspect = (exploded.groupby("aspects").agg(mentions=("sentiment", "size"), avg_sentiment=("sentiment", "mean"))
                 .round(3).sort_values("mentions", ascending=False).reset_index())

    figure = None
    if not by_aspect.empty:
        fig, ax = charts.figure(7, 0.38 * len(by_aspect) + 1.2)
        top = by_aspect.iloc[::-1]
        colors = [charts.SLOTS[0] if v >= 0 else charts.SLOTS[1] for v in top["avg_sentiment"]]
        ax.barh(top["aspects"] + "  (" + top["mentions"].astype(str) + ")", top["avg_sentiment"],
                color=colors, height=0.6)
        ax.axvline(0, color=charts.TEXT_2, linewidth=1)
        charts.style(ax, "Average review sentiment by aspect (mentions in brackets)")
        ax.grid(axis="x", color=charts.GRID)
        ax.grid(axis="y", visible=False)
        figure = charts.save(fig, config.FIGURES / "review_aspects.png")

    topics = data.collecting(n, config.MIN_REVIEWS_TOPICS, "reviews", "topic modelling")
    if n >= config.MIN_REVIEWS_TOPICS:
        from sklearn.decomposition import NMF
        from sklearn.feature_extraction.text import TfidfVectorizer

        vec = TfidfVectorizer(stop_words="english", min_df=2, max_df=0.6, ngram_range=(1, 2))
        matrix = vec.fit_transform(reviews["body"])
        k = min(5, max(2, n // 40))
        nmf = NMF(n_components=k, random_state=0, init="nndsvda", max_iter=500).fit(matrix)
        terms = np.array(vec.get_feature_names_out())
        weights = nmf.transform(matrix)
        topics = {"status": "ready", "topics": [
            {"topic": i + 1, "top_terms": terms[np.argsort(comp)[::-1][:8]].tolist(),
             "reviews": int((weights.argmax(axis=1) == i).sum())}
            for i, comp in enumerate(nmf.components_)]}

    examples = reviews.sort_values("sentiment")
    return {
        "status": "ready", "reviews": n,
        "overall_sentiment": round(float(reviews["sentiment"].mean()), 3),
        "share_positive": round(float((reviews["sentiment"] > 0.05).mean()), 3),
        "share_negative": round(float((reviews["sentiment"] < -0.05).mean()), 3),
        "rating_sentiment_correlation": round(agreement, 3) if agreement is not None else None,
        "by_product": by_product.to_dict("records"), "by_aspect": by_aspect.to_dict("records"),
        "topics": topics, "figure": figure,
        "most_negative": examples.head(3)[["model", "rating", "sentiment", "body"]]
        .assign(body=lambda f: f["body"].str[:160]).to_dict("records"),
    }
