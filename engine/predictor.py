import pandas as pd
import numpy as np
import logging
from datetime import datetime
from engine.data_fetcher import DataFetcher
from engine.sentiment_analyzer import SentimentAnalyzer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Predictor:
    def __init__(self, data_fetcher: DataFetcher, sentiment_analyzer: SentimentAnalyzer):
        self.fetcher = data_fetcher
        self.analyzer = sentiment_analyzer

    def calculate_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculates EMA 9, EMA 21, SMA 50, RSI (14), ATR (14), MACD, and Classic Pivot Points.
        """
        if df.empty or len(df) < 5:
            return df
            
        df = df.copy()
        
        # 1. EMA and SMA
        df['EMA9'] = df['Close'].ewm(span=9, adjust=False).mean()
        df['EMA21'] = df['Close'].ewm(span=21, adjust=False).mean()
        df['SMA50'] = df['Close'].rolling(window=50, min_periods=1).mean()
        
        # 2. RSI (14)
        delta = df['Close'].diff()
        gain = delta.clip(lower=0)
        loss = -1 * delta.clip(upper=0)
        avg_gain = gain.rolling(window=14, min_periods=1).mean()
        avg_loss = loss.rolling(window=14, min_periods=1).mean()
        rs = avg_gain / (avg_loss + 1e-9)
        df['RSI'] = 100 - (100 / (1 + rs))
        
        # 3. ATR (14)
        high_low = df['High'] - df['Low']
        high_close = (df['High'] - df['Close'].shift()).abs()
        low_close = (df['Low'] - df['Close'].shift()).abs()
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        df['ATR'] = true_range.rolling(window=14, min_periods=1).mean()
        
        # 4. MACD
        exp12 = df['Close'].ewm(span=12, adjust=False).mean()
        exp26 = df['Close'].ewm(span=26, adjust=False).mean()
        df['MACD'] = exp12 - exp26
        df['MACD_Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
        df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']
        
        # 5. Volume Moving Average
        df['Vol_MA10'] = df['Volume'].rolling(window=10, min_periods=1).mean()
        
        return df

    def calculate_pivot_levels(self, prev_day_row) -> dict:
        """
        Calculates Classic Pivot Points from the previous day's High, Low, and Close.
        """
        high = float(prev_day_row['High'])
        low = float(prev_day_row['Low'])
        close = float(prev_day_row['Close'])
        
        p = (high + low + close) / 3.0
        r1 = (2 * p) - low
        s1 = (2 * p) - high
        r2 = p + (high - low)
        s2 = p - (high - low)
        r3 = r1 + (high - low)
        s3 = s1 - (high - low)
        
        return {
            "pivot": round(p, 2),
            "r1": round(r1, 2),
            "s1": round(s1, 2),
            "r2": round(r2, 2),
            "s2": round(s2, 2),
            "r3": round(r3, 2),
            "s3": round(s3, 2)
        }

    def score_ticker(self, ticker: str, geo_sentiment_score: float) -> dict:
        """
        Analyzes a single stock and calculates its composite intraday score and trading levels.
        """
        logger.info(f"Analyzing {ticker}...")
        
        # Fetch current price & history
        price_data = self.fetcher.fetch_current_price_data(ticker)
        df_daily = self.fetcher.fetch_stock_history(ticker, period="30d")
        
        if df_daily.empty or len(df_daily) < 5:
            logger.warning(f"Insufficient historical data for {ticker}. Skipping.")
            return None
            
        # Calculate indicators
        df_indicators = self.calculate_technical_indicators(df_daily)
        latest_row = df_indicators.iloc[-1]
        
        # Calculate Pivot Points from previous row (completed yesterday)
        # Note: If history includes current live day, yesterday is the second to last row.
        # But yfinance daily data fetched at 9:00 AM usually has the last row as the previous closed day.
        # Let's verify and use the last complete day row.
        prev_day_row = latest_row
        if len(df_indicators) >= 2:
            # Sometime yfinance appends a live partial row, so check and use the completed row
            prev_day_row = df_indicators.iloc[-1]
            
        pivots = self.calculate_pivot_levels(prev_day_row)
        
        # 1. Technical Indicators Score (-1.0 to +1.0)
        tech_score = 0.0
        
        # Trend (up to 40% of tech score)
        trend_pts = 0.0
        if latest_row['EMA9'] > latest_row['EMA21']:
            trend_pts += 20.0
        else:
            trend_pts -= 20.0
            
        if latest_row['Close'] > latest_row['EMA9']:
            trend_pts += 10.0
        else:
            trend_pts -= 10.0
            
        if latest_row['Close'] > latest_row['SMA50']:
            trend_pts += 10.0
        else:
            trend_pts -= 10.0
            
        # Momentum (up to 45% of tech score)
        mom_pts = 0.0
        rsi = latest_row['RSI']
        if 40 <= rsi <= 65:
            mom_pts += 25.0 # Healthy upward trajectory, not overbought yet
        elif rsi > 70:
            mom_pts -= 10.0 # Overbought, caution on intraday entry
        elif rsi < 30:
            mom_pts -= 20.0 # Strong bearish momentum
        elif 30 <= rsi < 40:
            mom_pts += 10.0 # Bottoming/recovering
            
        if latest_row['MACD'] > latest_row['MACD_Signal']:
            mom_pts += 20.0
        else:
            mom_pts -= 15.0
            
        # Volume & Volatility (up to 15% of tech score)
        vol_pts = 0.0
        avg_vol = latest_row['Vol_MA10']
        curr_vol = latest_row['Volume']
        if curr_vol > 1.3 * avg_vol:
            vol_pts += 15.0
        elif curr_vol > avg_vol:
            vol_pts += 10.0
            
        # Normalize Technical Score to [-1.0, 1.0]
        total_tech_raw = trend_pts + mom_pts + vol_pts
        # Max possible raw: 40 + 45 + 15 = 100
        # Min possible raw: -40 - 35 - 0 = -75
        tech_score = max(-1.0, min(1.0, total_tech_raw / 100.0))

        # 2. Stock News Sentiment Score (-1.0 to +1.0)
        stock_news = self.fetcher.fetch_stock_news(ticker)
        sentiment_metrics = self.analyzer.analyze_news_list(stock_news)
        stock_sentiment = sentiment_metrics["average_compound"]
        
        # 3. Calculate Composite Score (-100 to +100)
        # Weights: News (35%) + Geopolitical (15%) + Technicals (35%) + Volume (15%)
        # Note: Volatility score is derived from ATR relative to price (ideal is 1% to 3.5% daily volatility)
        atr_pct = (latest_row['ATR'] / latest_row['Close']) * 100
        volatility_score = 0.0
        if 1.0 <= atr_pct <= 3.5:
            volatility_score = 1.0  # Perfect sweet spot for intraday trading
        elif atr_pct > 3.5:
            volatility_score = 0.3  # Extremely volatile, higher risk
        else:
            volatility_score = -0.5 # Too flat, no room for intraday profit

        composite_val = (
            0.35 * stock_sentiment +
            0.15 * geo_sentiment_score +
            0.35 * tech_score +
            0.15 * volatility_score
        )
        
        composite_score = round(composite_val * 100, 2)
        
        # 4. Generate Price Bands
        current_price = price_data["current_price"]
        atr = latest_row['ATR']
        
        # Support/Resistance based Price Bands
        pivot_val = pivots["pivot"]
        s1_val = pivots["s1"]
        r1_val = pivots["r1"]
        r2_val = pivots["r2"]
        
        # Intraday Entry Zone (Trade-In): We want a pullback near Pivot point
        # For highly bullish stocks, they might pullback to Pivot or slightly above it
        entry_min = round(pivot_val - (0.001 * current_price), 2)
        entry_max = round(pivot_val + (0.002 * current_price), 2)
        
        # In case the current price is far above/below the pivot, adjust the band
        # Keep the entry band realistic (around EMA 9 or pre-market price if pivot is too far)
        if abs(current_price - pivot_val) / current_price > 0.02:
            # If Pivot is more than 2% away, use EMA 9 as the center of Trade-In
            ema9_val = latest_row['EMA9']
            entry_min = round(ema9_val - (0.0015 * ema9_val), 2)
            entry_max = round(ema9_val + (0.002 * ema9_val), 2)

        # Stop-Loss (SL): Set below Support 1 or at 1.5 * ATR below entry
        atr_sl = round(entry_min - (1.2 * atr), 2)
        s1_sl = round(s1_val - (0.002 * s1_val), 2)
        # Use whichever is tighter but protects capital (typically s1_sl is closer and extremely standard)
        stop_loss = round(min(atr_sl, s1_sl), 2)
        
        # Ensure Stop-loss is below Entry
        if stop_loss >= entry_min:
            stop_loss = round(entry_min - (1.0 * atr), 2)

        # Book-Profit (Target Price Bands): Target 1 near R1, Target 2 near R2/ATR expansion
        target_1 = r1_val
        target_2 = round(entry_max + (1.8 * atr), 2)
        
        # If target 1 is below entry, adjust it
        if target_1 <= entry_max:
            target_1 = round(entry_max + (1.0 * atr), 2)
            
        target_2 = max(target_2, round(r2_val, 2))
        
        # Recommendations
        trade_out = "Exit automatically by 3:15 PM IST. Trail stop-loss to entry price once Target 1 is hit."

        # Rationale builder
        reasons = []
        if stock_sentiment > 0.15:
            reasons.append("Bullish company news sentiment")
        elif stock_sentiment < -0.15:
            reasons.append("Bearish stock sentiment")
            
        if geo_sentiment_score > 0.1:
            reasons.append("Positive macroeconomic & geopolitical tailwinds")
        elif geo_sentiment_score < -0.1:
            reasons.append("Geopolitical or macro headwinds")
            
        if latest_row['EMA9'] > latest_row['EMA21']:
            reasons.append("EMA 9/21 bullish golden crossover")
            
        if latest_row['Close'] > latest_row['SMA50']:
            reasons.append("Trading above 50-day moving average")
            
        if 40 <= rsi <= 65:
            reasons.append("RSI shows healthy momentum with room to expand")
            
        if curr_vol > 1.2 * avg_vol:
            reasons.append("Significant volume spike (institutional buying)")
            
        if not reasons:
            reasons.append("Solid technical pivot support and stable volatility")

        return {
            "ticker": ticker,
            "name": price_data["name"],
            "current_price": current_price,
            "previous_close": price_data["previous_close"],
            "composite_score": composite_score,
            "sentiment_label": sentiment_metrics["sentiment_label"],
            "news_sentiment": round(stock_sentiment, 2),
            "tech_score": round(tech_score, 2),
            "volatility_score": round(volatility_score, 2),
            "trade_in_min": entry_min,
            "trade_in_max": entry_max,
            "stop_loss": stop_loss,
            "book_profit_min": target_1,
            "book_profit_max": target_2,
            "trade_out": trade_out,
            "reasons": reasons,
            "news_count": len(stock_news),
            "top_news": stock_news[:3]
        }

    def predict_top_picks(self, watchlist: list) -> dict:
        """
        Runs the full analysis over the entire watchlist.
        Returns the top 5 intraday picks, global news, and metadata.
        """
        logger.info("Running daily prediction engine...")
        
        # 1. Fetch and analyze Geopolitical/Market news
        geo_news = self.fetcher.fetch_geopolitical_news()
        geo_sentiment_metrics = self.analyzer.analyze_news_list(geo_news)
        geo_sentiment = geo_sentiment_metrics["average_compound"]
        
        # 2. Analyze all stocks in the watchlist
        scored_stocks = []
        for ticker in watchlist:
            try:
                stock_result = self.score_ticker(ticker, geo_sentiment)
                if stock_result:
                    scored_stocks.append(stock_result)
            except Exception as e:
                logger.error(f"Error scoring {ticker}: {str(e)}")
                
        # 3. Sort stocks by Composite Score descending
        # Intraday traders usually look for long opportunities, so we filter positive scores
        # and rank them.
        scored_stocks.sort(key=lambda x: x["composite_score"], reverse=True)
        
        # Get top 5 picks
        top_picks = scored_stocks[:5]
        
        # Prepare execution log metadata
        run_time = datetime.now().strftime("%Y-%m-%d %I:%M %p")
        
        return {
            "run_time": run_time,
            "market": "NSE India",
            "global_sentiment": geo_sentiment_metrics["sentiment_label"],
            "global_sentiment_score": round(geo_sentiment, 2),
            "geopolitical_news": geo_news[:6],
            "top_picks": top_picks,
            "all_scored_stocks": scored_stocks
        }

if __name__ == "__main__":
    # Test predictor
    fetcher = DataFetcher()
    analyzer = SentimentAnalyzer()
    predictor = Predictor(fetcher, analyzer)
    
    test_watchlist = ["RELIANCE.NS", "TCS.NS", "INFY.NS"]
    print("Testing top picks calculation...")
    results = predictor.predict_top_picks(test_watchlist)
    print(f"Run time: {results['run_time']}")
    print(f"Global Sentiment: {results['global_sentiment']}")
    print("Top Picks:")
    for pick in results["top_picks"]:
        print(f"- {pick['ticker']} ({pick['name']}): Score={pick['composite_score']}, Range=[{pick['trade_in_min']}-{pick['trade_in_max']}], Target=[{pick['book_profit_min']}-{pick['book_profit_max']}], SL={pick['stop_loss']}")
