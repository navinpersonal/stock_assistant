import nltk
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ensure VADER lexicon is downloaded
try:
    from nltk.sentiment.vader import SentimentIntensityAnalyzer
    # Attempt to initialize to trigger LookupError if not downloaded
    _test_sia = SentimentIntensityAnalyzer()
except (LookupError, ImportError):
    logger.info("Downloading NLTK VADER lexicon...")
    try:
        nltk.download('vader_lexicon', quiet=True)
        from nltk.sentiment.vader import SentimentIntensityAnalyzer
    except Exception as e:
        logger.error(f"Error downloading NLTK VADER lexicon: {str(e)}")

class SentimentAnalyzer:
    def __init__(self):
        try:
            self.sia = SentimentIntensityAnalyzer()
            # Boost VADER's vocabulary with stock market specific terminologies
            self._enrich_lexicon()
        except Exception as e:
            logger.error(f"Failed to initialize VADER: {str(e)}")
            self.sia = None

    def _enrich_lexicon(self):
        """
        Enhances VADER lexicon with financial and stock-market-specific terminology.
        VADER is general-purpose, so manual tuning makes it highly accurate for trading news.
        """
        if not self.sia:
            return
            
        financial_lexicon = {
            # Bullish / Positive Terms
            "bullish": 2.5,
            "bull": 1.8,
            "upgrade": 2.0,
            "outperform": 2.2,
            "surges": 1.9,
            "surge": 1.7,
            "beat": 1.8,
            "rally": 2.3,
            "rallies": 2.1,
            "growth": 1.5,
            "profitable": 1.8,
            "profit": 1.6,
            "gains": 1.5,
            "gain": 1.3,
            "expansion": 1.4,
            "record-high": 2.2,
            "climbs": 1.3,
            "upgraded": 2.0,
            "optimistic": 1.6,
            "buy": 1.5,
            "strong": 1.4,
            "highest": 1.5,
            "bonus": 1.8,
            "dividend": 1.3,
            
            # Bearish / Negative Terms
            "bearish": -2.5,
            "bear": -1.8,
            "downgrade": -2.0,
            "downgraded": -2.2,
            "underperform": -2.2,
            "slumps": -1.9,
            "slump": -1.7,
            "misses": -1.8,
            "miss": -1.5,
            "crash": -2.5,
            "crashes": -2.4,
            "losses": -1.6,
            "loss": -1.5,
            "slowdown": -1.6,
            "tension": -1.3,
            "deficit": -1.2,
            "decline": -1.3,
            "declines": -1.4,
            "plummets": -2.2,
            "plummet": -2.0,
            "sell": -1.5,
            "weak": -1.4,
            "hike": -0.5, # Rate hike is usually slightly bearish for markets
            "inflation": -0.8,
            "FII selling": -1.8,
            "investigation": -1.5,
            "fine": -1.2,
            "penalty": -1.3
        }
        self.sia.lexicon.update(financial_lexicon)
        logger.info("Financial VADER lexicon successfully enriched.")

    def analyze_text(self, text: str) -> dict:
        """
        Analyzes the sentiment of a text string.
        Returns a dictionary with pos, neg, neu, and compound scores.
        """
        if not self.sia:
            return {"pos": 0.0, "neg": 0.0, "neu": 1.0, "compound": 0.0}
            
        try:
            scores = self.sia.polarity_scores(text)
            return scores
        except Exception as e:
            logger.error(f"Error during sentiment analysis of text '{text[:20]}...': {str(e)}")
            return {"pos": 0.0, "neg": 0.0, "neu": 1.0, "compound": 0.0}

    def analyze_news_list(self, articles: list) -> dict:
        """
        Analyzes a list of news articles and calculates average sentiment.
        Returns a dictionary of aggregated metrics.
        """
        if not articles:
            return {"average_compound": 0.0, "sentiment_label": "Neutral", "positive_count": 0, "negative_count": 0}

        total_compound = 0.0
        pos_count = 0
        neg_count = 0
        neutral_count = 0

        for art in articles:
            text_to_analyze = art.get("headline", "")
            scores = self.analyze_text(text_to_analyze)
            compound = scores["compound"]
            art["sentiment_score"] = compound
            
            # Classify individual article
            if compound >= 0.15:
                art["sentiment"] = "Bullish"
                pos_count += 1
            elif compound <= -0.15:
                art["sentiment"] = "Bearish"
                neg_count += 1
            else:
                art["sentiment"] = "Neutral"
                neutral_count += 1
                
            total_compound += compound

        avg_compound = total_compound / len(articles)
        
        # Classify overall sentiment
        if avg_compound >= 0.1:
            label = "Bullish"
        elif avg_compound <= -0.1:
            label = "Bearish"
        else:
            label = "Neutral"

        return {
            "average_compound": round(avg_compound, 4),
            "sentiment_label": label,
            "positive_count": pos_count,
            "negative_count": neg_count,
            "neutral_count": neutral_count
        }

if __name__ == "__main__":
    analyzer = SentimentAnalyzer()
    
    # Test texts
    test_1 = "TCS Q4 earnings beat analyst estimates with an impressive 15% profit jump, shares upgraded to buy"
    test_2 = "Geopolitical tensions rise in East Europe, crude oil prices spike causing inflation worries in India"
    
    print(f"Test 1: {analyzer.analyze_text(test_1)}")
    print(f"Test 2: {analyzer.analyze_text(test_2)}")
