from flask import Flask, jsonify, request, render_template, send_from_directory
import os
import json
import logging
from datetime import datetime

from engine.data_fetcher import DataFetcher
from engine.sentiment_analyzer import SentimentAnalyzer
from engine.predictor import Predictor
from engine.scheduler import SchedulerService, HISTORY_FILE, SETTINGS_FILE
from flask_cors import CORS

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="static", template_folder="templates")
CORS(app) # Enable Cross-Origin Resource Sharing for static frontend clients

# Initialize core services
fetcher = DataFetcher()
analyzer = SentimentAnalyzer()
predictor = Predictor(fetcher, analyzer)
scheduler_service = SchedulerService(predictor)

# Start background scheduler
scheduler_service.start_scheduler()

# ----------------- STATIC ROUTING -----------------
@app.route("/")
def index():
    return render_template("index.html")

# ----------------- API ENDPOINTS -----------------
@app.route("/api/prediction/latest", methods=["GET"])
def get_latest_prediction():
    """Returns the latest prediction run from the history database."""
    if not os.path.exists(HISTORY_FILE):
        return jsonify({"message": "No prediction history found. Trigger the first analysis to begin.", "data": None}), 200
        
    try:
        with open(HISTORY_FILE, "r") as f:
            history = json.load(f)
            
        if not history:
            return jsonify({"message": "No prediction history found.", "data": None}), 200
            
        return jsonify({"message": "Success", "data": history[0]}), 200
    except Exception as e:
        logger.error(f"Error fetching latest prediction: {str(e)}")
        return jsonify({"error": f"Failed to retrieve latest prediction: {str(e)}"}), 500

@app.route("/api/prediction/history", methods=["GET"])
def get_prediction_history():
    """Returns all historical prediction runs."""
    if not os.path.exists(HISTORY_FILE):
        return jsonify({"data": []}), 200
        
    try:
        with open(HISTORY_FILE, "r") as f:
            history = json.load(f)
        return jsonify({"data": history}), 200
    except Exception as e:
        logger.error(f"Error reading history: {str(e)}")
        return jsonify({"error": f"Failed to retrieve history: {str(e)}"}), 500

@app.route("/api/prediction/trigger", methods=["POST"])
def trigger_prediction():
    """Manually triggers the daily prediction engine immediately and returns the results."""
    logger.info("Manual prediction trigger requested.")
    try:
        results = scheduler_service.run_daily_prediction()
        if results:
            return jsonify({"message": "Prediction complete", "data": results}), 200
        else:
            return jsonify({"error": "Prediction completed with empty results or error."}), 500
    except Exception as e:
        logger.error(f"Error during manual trigger: {str(e)}")
        return jsonify({"error": f"Failed to execute manual trigger: {str(e)}"}), 500

@app.route("/api/settings", methods=["GET"])
def get_settings():
    """Returns current user settings."""
    scheduler_service.load_settings()
    # Mask password for security
    clean_settings = scheduler_service.settings.copy()
    if clean_settings.get("smtp_password"):
        clean_settings["smtp_password"] = "********"
    return jsonify(clean_settings), 200

@app.route("/api/settings", methods=["POST"])
def update_settings():
    """Saves updated user settings and restarts scheduler with new parameters."""
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Invalid request body"}), 400

        # Preserve password if unchanged
        current_password = scheduler_service.settings.get("smtp_password", "")
        new_password = data.get("smtp_password", "")
        
        if new_password == "********":
            data["smtp_password"] = current_password

        # Validate watchlist format
        if "watchlist" in data and not isinstance(data["watchlist"], list):
            return jsonify({"error": "Watchlist must be a list of ticker symbols"}), 400

        # Save settings
        scheduler_service.settings.update(data)
        scheduler_service.save_settings()

        # Restart scheduler with new time/configs
        scheduler_service.stop_scheduler()
        scheduler_service.start_scheduler()

        return jsonify({"message": "Settings saved and scheduler restarted successfully"}), 200
    except Exception as e:
        logger.error(f"Error updating settings: {str(e)}")
        return jsonify({"error": f"Failed to save settings: {str(e)}"}), 500

@app.route("/api/chart/<ticker>", methods=["GET"])
def get_ticker_chart_data(ticker):
    """
    Returns daily candlestick price points along with EMA 9/21, RSI, MACD, and 
    Pivot Levels overlay for charting on the frontend.
    """
    try:
        logger.info(f"API request for chart details of {ticker}")
        df_daily = fetcher.fetch_stock_history(ticker, period="30d")
        
        if df_daily.empty:
            return jsonify({"error": f"No data found for stock {ticker}"}), 404
            
        df_indicators = predictor.calculate_technical_indicators(df_daily)
        
        # Calculate standard pivot lines based on the last closed day
        prev_day_row = df_indicators.iloc[-1]
        pivots = predictor.calculate_pivot_levels(prev_day_row)
        
        # Generate chart friendly array format
        timestamps = [idx.strftime("%Y-%m-%d") for idx in df_indicators.index]
        closes = df_indicators["Close"].round(2).tolist()
        highs = df_indicators["High"].round(2).tolist()
        lows = df_indicators["Low"].round(2).tolist()
        opens = df_indicators["Open"].round(2).tolist()
        
        ema9 = df_indicators["EMA9"].round(2).tolist()
        ema21 = df_indicators["EMA21"].round(2).tolist()
        rsi = df_indicators["RSI"].round(2).tolist()
        
        macd = df_indicators["MACD"].round(2).tolist()
        macd_signal = df_indicators["MACD_Signal"].round(2).tolist()
        macd_hist = df_indicators["MACD_Hist"].round(2).tolist()
        
        # We also need the calculated bands to show shaded overlay bands
        current_price_data = fetcher.fetch_current_price_data(ticker)
        current_price = current_price_data["current_price"]
        
        # Retrieve computed price bands from prediction if available, or compute on the fly
        atr = latest_atr = df_indicators.iloc[-1]["ATR"]
        pivot_val = pivots["pivot"]
        s1_val = pivots["s1"]
        r1_val = pivots["r1"]
        r2_val = pivots["r2"]
        
        entry_min = round(pivot_val - (0.001 * current_price), 2)
        entry_max = round(pivot_val + (0.002 * current_price), 2)
        
        if abs(current_price - pivot_val) / current_price > 0.02:
            ema9_val = df_indicators.iloc[-1]["EMA9"]
            entry_min = round(ema9_val - (0.0015 * ema9_val), 2)
            entry_max = round(ema9_val + (0.002 * ema9_val), 2)
            
        atr_sl = round(entry_min - (1.2 * atr), 2)
        s1_sl = round(s1_val - (0.002 * s1_val), 2)
        stop_loss = round(min(atr_sl, s1_sl), 2)
        if stop_loss >= entry_min:
            stop_loss = round(entry_min - (1.0 * atr), 2)
            
        target_1 = r1_val
        target_2 = round(entry_max + (1.8 * atr), 2)
        if target_1 <= entry_max:
            target_1 = round(entry_max + (1.0 * atr), 2)
        target_2 = max(target_2, round(r2_val, 2))
        
        # Package and return
        chart_payload = {
            "ticker": ticker,
            "name": current_price_data["name"],
            "current_price": current_price,
            "timestamps": timestamps,
            "opens": opens,
            "highs": highs,
            "lows": lows,
            "closes": closes,
            "ema9": ema9,
            "ema21": ema21,
            "rsi": rsi,
            "macd": macd,
            "macd_signal": macd_signal,
            "macd_hist": macd_hist,
            "pivots": pivots,
            "bands": {
                "entry_min": entry_min,
                "entry_max": entry_max,
                "stop_loss": stop_loss,
                "target_min": target_1,
                "target_max": target_2
            }
        }
        
        return jsonify(chart_payload), 200
        
    except Exception as e:
        logger.error(f"Error preparing chart payload: {str(e)}")
        return jsonify({"error": f"Failed to construct chart details: {str(e)}"}), 500

if __name__ == "__main__":
    # Ensure standard workspace data dir exists
    os.makedirs("data", exist_ok=True)
    
    # Enable SSL/HTTPS dynamic setup
    try:
        from engine.ssl_helper import generate_self_signed_cert
        cert, key = generate_self_signed_cert()
        ssl_context = (cert, key)
        logger.info("Successfully loaded SSL context. Launching HTTPS Web Server...")
        
        # Run server locally over HTTPS on port 5000
        app.run(host="127.0.0.1", port=5000, debug=False, ssl_context=ssl_context)
    except Exception as e:
        logger.error(f"Failed to load SSL context: {str(e)}. Falling back to standard HTTP...")
        # Safe fallback to standard HTTP to prevent application crashes
        app.run(host="127.0.0.1", port=5000, debug=False)
