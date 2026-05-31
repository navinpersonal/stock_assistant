import yfinance as yf
import pandas as pd
import requests
import xml.etree.ElementTree as ET
from urllib.parse import quote
import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataFetcher:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    def fetch_stock_history(self, ticker: str, period: str = "30d", interval: str = "1d") -> pd.DataFrame:
        """
        Fetches historical price data for a ticker from Yahoo Finance.
        Returns a pandas DataFrame.
        """
        logger.info(f"Fetching history for {ticker} (period={period}, interval={interval})")
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period=period, interval=interval)
            if df.empty:
                logger.warning(f"No historical data returned for ticker: {ticker}")
            return df
        except Exception as e:
            logger.error(f"Error fetching history for {ticker}: {str(e)}")
            return pd.DataFrame()

    def fetch_current_price_data(self, ticker: str) -> dict:
        """
        Fetches the current price, previous close, pre-market price, and day high/low for a ticker.
        """
        logger.info(f"Fetching current price data for {ticker}")
        result = {
            "current_price": 0.0,
            "previous_close": 0.0,
            "open": 0.0,
            "high": 0.0,
            "low": 0.0,
            "volume": 0,
            "currency": "INR",
            "name": ticker
        }
        try:
            stock = yf.Ticker(ticker)
            # Try to get data from fast_info first (efficient and robust in newer yfinance)
            info = {}
            try:
                info = stock.info
            except Exception:
                pass
            
            # Fallback to history if info is unavailable or blocked
            history_1d = stock.history(period="1d")
            
            if not history_1d.empty:
                latest_row = history_1d.iloc[-1]
                result["current_price"] = float(latest_row["Close"])
                result["open"] = float(latest_row["Open"])
                result["high"] = float(latest_row["High"])
                result["low"] = float(latest_row["Low"])
                result["volume"] = int(latest_row["Volume"])
            
            if info:
                result["name"] = info.get("longName", info.get("shortName", ticker))
                result["previous_close"] = float(info.get("previousClose", result["current_price"]))
                result["currency"] = info.get("currency", "INR")
                if "currentPrice" in info and info["currentPrice"]:
                    result["current_price"] = float(info["currentPrice"])
                elif "regularMarketPrice" in info and info["regularMarketPrice"]:
                    result["current_price"] = float(info["regularMarketPrice"])
            else:
                # If info is empty, use history to populate previous close
                history_5d = stock.history(period="5d")
                if len(history_5d) >= 2:
                    result["previous_close"] = float(history_5d.iloc[-2]["Close"])
                else:
                    result["previous_close"] = result["open"] if result["open"] > 0 else result["current_price"]

            # Ensure we don't return zero
            if result["current_price"] == 0.0 and result["previous_close"] > 0.0:
                result["current_price"] = result["previous_close"]

            return result
        except Exception as e:
            logger.error(f"Error fetching current price for {ticker}: {str(e)}")
            return result

    def fetch_geopolitical_news(self, limit: int = 12) -> list:
        """
        Fetches general geopolitical and economic news related to India and global markets.
        Uses Google News RSS.
        """
        logger.info("Fetching geopolitical news...")
        # Search query for Indian and global geopolitical/economic impact
        query = "India geopolitical OR economy OR stock market OR RBI"
        encoded_query = quote(query)
        url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-IN&gl=IN&ceid=IN:en"
        
        return self._parse_rss_news(url, limit, default_source="Google News (Geopolitical)")

    def fetch_stock_news(self, ticker: str, limit: int = 6) -> list:
        """
        Fetches recent news articles related to a specific stock ticker.
        """
        logger.info(f"Fetching news for stock {ticker}...")
        # Clean ticker suffix for news search (e.g., RELIANCE.NS -> RELIANCE)
        clean_ticker = ticker.split(".")[0]
        query = f'"{clean_ticker}" stock India OR earnings OR market'
        encoded_query = quote(query)
        url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-IN&gl=IN&ceid=IN:en"
        
        return self._parse_rss_news(url, limit, default_source="Google News")

    def _parse_rss_news(self, url: str, limit: int, default_source: str) -> list:
        articles = []
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code != 200:
                logger.error(f"Failed to fetch RSS feed: Status code {response.status_code}")
                return articles

            root = ET.fromstring(response.content)
            for item in root.findall(".//item")[:limit]:
                title_elem = item.find("title")
                link_elem = item.find("link")
                pub_date_elem = item.find("pubDate")
                
                title = title_elem.text if title_elem is not None else ""
                link = link_elem.text if link_elem is not None else ""
                pub_date_str = pub_date_elem.text if pub_date_elem is not None else ""
                
                # Split title to extract source if present in Google News format "Headline - Source"
                source = default_source
                headline = title
                if " - " in title:
                    parts = title.rsplit(" - ", 1)
                    headline = parts[0]
                    source = parts[1]

                # Format publication date
                pub_date = pub_date_str
                try:
                    # e.g., "Sun, 24 May 2026 05:00:00 GMT"
                    dt = datetime.datetime.strptime(pub_date_str, "%a, %d %b %Y %H:%M:%S %Z")
                    pub_date = dt.strftime("%Y-%m-%d %I:%M %p")
                except Exception:
                    pass

                articles.append({
                    "headline": headline,
                    "url": link,
                    "published_at": pub_date,
                    "source": source
                })
        except Exception as e:
            logger.error(f"Error parsing RSS from {url}: {str(e)}")
            
        # Fallback if no articles fetched (useful when offline/network failure)
        if not articles:
            articles = self._get_fallback_news(default_source)
            
        return articles[:limit]

    def _get_fallback_news(self, source_type: str) -> list:
        """
        Returns high-quality mockup articles in case of network issues.
        """
        now = datetime.datetime.now().strftime("%Y-%m-%d %I:%M %p")
        if "Geopolitical" in source_type:
            return [
                {
                    "headline": "Indian Markets Hold Steady Amid Global Economic Policy Shifts",
                    "url": "https://finance.yahoo.com",
                    "published_at": now,
                    "source": "Market Watch (Fallback)"
                },
                {
                    "headline": "RBI Signals Positive Stance on Economic Growth and Inflation Controls",
                    "url": "https://finance.yahoo.com",
                    "published_at": now,
                    "source": "Financial Express (Fallback)"
                },
                {
                    "headline": "Crude Oil Prices Stabilize, Providing Favorable Tailwinds for Indian Rupee",
                    "url": "https://finance.yahoo.com",
                    "published_at": now,
                    "source": "Bloomberg (Fallback)"
                }
            ]
        else:
            return [
                {
                    "headline": "Stocks Outlook: Selected Blue-chips Attract Strong FII Buying Interest",
                    "url": "https://finance.yahoo.com",
                    "published_at": now,
                    "source": "MoneyControl (Fallback)"
                },
                {
                    "headline": "Analyst Upgrades Target on Selected Liquid Shares Citing Strong Fundamentals",
                    "url": "https://finance.yahoo.com",
                    "published_at": now,
                    "source": "Economic Times (Fallback)"
                }
            ]

if __name__ == "__main__":
    # Test fetcher
    fetcher = DataFetcher()
    print("Testing fetcher history...")
    print(fetcher.fetch_stock_history("RELIANCE.NS", period="5d"))
    print("\nTesting news...")
    print(fetcher.fetch_geopolitical_news(limit=2))
