import time
import schedule
import threading
import json
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests
import urllib.parse
import logging
from datetime import datetime
from engine.data_fetcher import DataFetcher
from engine.sentiment_analyzer import SentimentAnalyzer
from engine.predictor import Predictor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SETTINGS_FILE = "data/settings.json"
HISTORY_FILE = "data/predictions_history.json"

DEFAULT_WATCHLIST = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
    "SBIN.NS", "BHARTIARTL.NS", "TATAMOTORS.NS", "ITC.NS", "LT.NS",
    "HINDUNILVR.NS", "AXISBANK.NS", "MARUTI.NS", "SUNPHARMA.NS", "M&M.NS",
    "WIPRO.NS", "ASIANPAINT.NS", "ADANIENT.NS", "JSWSTEEL.NS", "KOTAKBANK.NS"
]

class SchedulerService:
    def __init__(self, predictor: Predictor):
        self.predictor = predictor
        self.scheduler_thread = None
        self.running = False
        self.load_settings()

    def load_settings(self):
        """Loads system settings or creates defaults if they don't exist."""
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(SETTINGS_FILE):
            self.settings = {
                "watchlist": DEFAULT_WATCHLIST,
                "email_receiver": "navin91174@gmail.com",
                "phone_number": "918802010840",
                "whatsapp_apikey": "", # CallMeBot API key (User can set via settings panel)
                "smtp_server": "smtp.gmail.com",
                "smtp_port": 587,
                "smtp_sender": "", # e.g. sender@gmail.com
                "smtp_password": "", # Gmail App Password
                "schedule_time": "09:00",
                "timezone": "Asia/Kolkata"
            }
            self.save_settings()
        else:
            try:
                with open(SETTINGS_FILE, "r") as f:
                    self.settings = json.load(f)
                # Ensure all default keys exist
                updated = False
                for k, v in {
                    "watchlist": DEFAULT_WATCHLIST,
                    "email_receiver": "navin91174@gmail.com",
                    "phone_number": "918802010840",
                    "whatsapp_apikey": "",
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 587,
                    "smtp_sender": "",
                    "smtp_password": "",
                    "schedule_time": "09:00",
                    "timezone": "Asia/Kolkata"
                }.items():
                    if k not in self.settings:
                        self.settings[k] = v
                        updated = True
                if updated:
                    self.save_settings()
            except Exception as e:
                logger.error(f"Error loading settings: {str(e)}")
                self.settings = {}

    def save_settings(self):
        """Saves current settings to disk."""
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(self.settings, f, indent=4)
            logger.info("Settings saved successfully.")
        except Exception as e:
            logger.error(f"Error saving settings: {str(e)}")

    def run_daily_prediction(self):
        """Triggers the prediction engine, saves results, and dispatches alerts."""
        logger.info("Starting scheduled daily prediction execution...")
        try:
            watchlist = self.settings.get("watchlist", DEFAULT_WATCHLIST)
            results = self.predictor.predict_top_picks(watchlist)
            
            # Save to history
            self.save_to_history(results)
            
            # Dispatch Notifications
            self.dispatch_notifications(results)
            
            logger.info("Daily prediction execution completed successfully.")
            return results
        except Exception as e:
            logger.error(f"Error in daily scheduled prediction: {str(e)}")
            return None

    def save_to_history(self, results: dict):
        """Appends prediction results to local JSON history database."""
        history = []
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r") as f:
                    history = json.load(f)
            except Exception as e:
                logger.error(f"Error reading history: {str(e)}")
                
        # Insert at the beginning of list
        history.insert(0, results)
        
        # Limit history size to 30 runs to prevent excessive file sizes
        history = history[:30]
        
        try:
            with open(HISTORY_FILE, "w") as f:
                json.dump(history, f, indent=4)
            logger.info("Prediction results appended to history.")
        except Exception as e:
            logger.error(f"Error writing to history: {str(e)}")

    def dispatch_notifications(self, results: dict):
        """Sends WhatsApp and Email notifications to configured targets."""
        # 1. Send WhatsApp Alert
        phone = self.settings.get("phone_number", "918802010840").strip()
        apikey = self.settings.get("whatsapp_apikey", "").strip()
        if phone:
            self.send_whatsapp_alert(results, phone, apikey)

        # 2. Send Email Alert
        email_rec = self.settings.get("email_receiver", "navin91174@gmail.com").strip()
        smtp_sender = self.settings.get("smtp_sender", "").strip()
        smtp_pwd = self.settings.get("smtp_password", "").strip()
        if email_rec and smtp_sender and smtp_pwd:
            self.send_email_alert(results, email_rec, smtp_sender, smtp_pwd)
        else:
            logger.warning("Email notifications skipped: SMTP credentials not fully configured.")

    def send_whatsapp_alert(self, results: dict, phone: str, apikey: str):
        """Sends clean formatted text summary via CallMeBot WhatsApp API."""
        logger.info(f"Dispatching WhatsApp alert to +{phone}...")
        
        # Prepare content
        msg_parts = [
            f"🚀 *DAILY INTRADAY PICKS (NSE)* 🚀",
            f"📅 Date: {results['run_time']}",
            f"📈 Market Sentiment: {results['global_sentiment']}",
            f"━━━━━━━━━━━━━━━━━━━"
        ]
        
        for idx, pick in enumerate(results["top_picks"], 1):
            msg_parts.append(
                f"{idx}️⃣ *{pick['ticker']}* ({pick['name']})\n"
                f"📥 *Entry (Trade-In)*: ₹{pick['trade_in_min']} - ₹{pick['trade_in_max']}\n"
                f"🎯 *Target (Book-Profit)*: ₹{pick['book_profit_min']} - ₹{pick['book_profit_max']}\n"
                f"🛑 *Stop-Loss*: ₹{pick['stop_loss']}\n"
                f"🔥 Score: {pick['composite_score']}%"
            )
            
        msg_parts.append("━━━━━━━━━━━━━━━━━━━")
        msg_parts.append("👉 Open Dashboard to view interactive charts and full analysis: https://127.0.0.1:5000")
        
        full_msg = "\n\n".join(msg_parts)
        
        # URL encode message
        encoded_msg = urllib.parse.quote(full_msg)
        
        # CallMeBot API Endpoint
        # CallMeBot uses a specific format: if apikey is empty, it can't send.
        # However, to be extremely helpful, we will guide the user to configure this API key in the UI.
        if not apikey:
            logger.warning("WhatsApp skipped: CallMeBot API key is empty. Please set it in Settings.")
            # For testing, we will print it to local log so user can see it in terminal
            try:
                print(f"\n--- [DEMO WHATSAPP MESSAGE FOR +{phone}] ---\n{full_msg}\n---------------------------------------\n")
            except UnicodeEncodeError:
                # Safe printing for standard Windows Command Prompt (CP1252/ASCII) without emoji codecs crashing
                safe_msg = full_msg.encode('ascii', errors='replace').decode('ascii')
                print(f"\n--- [DEMO WHATSAPP MESSAGE FOR +{phone}] ---\n{safe_msg}\n---------------------------------------\n")
            return
            
        url = f"https://api.callmebot.com/whatsapp.php?phone={phone}&text={encoded_msg}&apikey={apikey}"
        
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                logger.info("WhatsApp alert successfully delivered!")
            else:
                logger.error(f"Failed to deliver WhatsApp: API returned code {response.status_code}")
        except Exception as e:
            logger.error(f"Error calling CallMeBot API: {str(e)}")

    def send_email_alert(self, results: dict, receiver: str, sender: str, password: str):
        """Sends a beautiful CSS styled HTML report via SMTP."""
        logger.info(f"Dispatching HTML email report to {receiver}...")
        
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"🎯 Stock Assistant Daily Report: {results['run_time']}"
        msg["From"] = sender
        msg["To"] = receiver
        
        # CSS Styled HTML Template
        html = f"""
        <html>
        <head>
            <style>
                body {{
                    font-family: 'Segoe UI', Arial, sans-serif;
                    background-color: #0b0f19;
                    color: #e2e8f0;
                    margin: 0;
                    padding: 20px;
                }}
                .container {{
                    max-width: 600px;
                    margin: 0 auto;
                    background: #111827;
                    border: 1px solid #1f2937;
                    border-radius: 12px;
                    padding: 30px;
                    box-shadow: 0 4px 20px rgba(0,0,0,0.3);
                }}
                .header {{
                    text-align: center;
                    border-bottom: 2px solid #374151;
                    padding-bottom: 20px;
                }}
                .logo {{
                    font-size: 24px;
                    font-weight: bold;
                    color: #8b5cf6;
                    text-shadow: 0 0 10px rgba(139, 92, 246, 0.4);
                }}
                .date {{
                    color: #9ca3af;
                    font-size: 14px;
                    margin-top: 5px;
                }}
                .market-sentiment {{
                    background: rgba(139, 92, 246, 0.1);
                    border: 1px dashed #8b5cf6;
                    border-radius: 8px;
                    padding: 12px;
                    text-align: center;
                    margin: 20px 0;
                }}
                .sentiment-badge {{
                    font-weight: bold;
                    color: #10b981;
                    text-transform: uppercase;
                }}
                .card {{
                    background: #1f2937;
                    border-radius: 8px;
                    padding: 20px;
                    margin-bottom: 15px;
                    border-left: 4px solid #8b5cf6;
                }}
                .card-title {{
                    font-size: 18px;
                    font-weight: bold;
                    color: #fff;
                    margin-bottom: 10px;
                }}
                .pill-row {{
                    display: flex;
                    flex-wrap: wrap;
                    margin-top: 10px;
                }}
                .pill {{
                    display: inline-block;
                    padding: 5px 10px;
                    font-size: 12px;
                    border-radius: 20px;
                    margin-right: 8px;
                    margin-bottom: 8px;
                    font-weight: 600;
                }}
                .pill-entry {{ background: rgba(59, 130, 246, 0.2); color: #60a5fa; border: 1px solid #3b82f6; }}
                .pill-target {{ background: rgba(16, 185, 129, 0.2); color: #34d399; border: 1px solid #10b981; }}
                .pill-sl {{ background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid #ef4444; }}
                .pill-score {{ background: rgba(245, 158, 11, 0.2); color: #fbbf24; border: 1px solid #f59e0b; }}
                
                .reasons-list {{
                    margin: 10px 0 0 0;
                    padding-left: 20px;
                    color: #9ca3af;
                    font-size: 13px;
                }}
                .footer {{
                    text-align: center;
                    margin-top: 30px;
                    color: #6b7280;
                    font-size: 12px;
                    border-top: 1px solid #374151;
                    padding-top: 20px;
                }}
                .btn {{
                    display: inline-block;
                    background: linear-gradient(135deg, #6366f1, #8b5cf6);
                    color: #fff;
                    text-decoration: none;
                    padding: 10px 20px;
                    border-radius: 6px;
                    font-weight: bold;
                    margin-top: 15px;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <div class="logo">🎯 STOCK ASSISTANT</div>
                    <div class="date">Daily Intraday Picks - India NSE</div>
                    <div class="date">{results['run_time']}</div>
                </div>
                
                <div class="market-sentiment">
                    Global Market/Geopolitical Sentiment: <span class="sentiment-badge">{results['global_sentiment']}</span>
                </div>
                
                <h3>🔥 Top 5 Intraday Picks</h3>
        """
        
        for pick in results["top_picks"]:
            reasons_li = "".join([f"<li>{r}</li>" for r in pick["reasons"]])
            html += f"""
                <div class="card">
                    <div class="card-title">{pick['ticker']} - {pick['name']}</div>
                    <div class="pill-row">
                        <span class="pill pill-score">Score: {pick['composite_score']}%</span>
                        <span class="pill pill-entry">Entry: ₹{pick['trade_in_min']} - ₹{pick['trade_in_max']}</span>
                        <span class="pill pill-target">Target: ₹{pick['book_profit_min']} - ₹{pick['book_profit_max']}</span>
                        <span class="pill pill-sl">SL: ₹{pick['stop_loss']}</span>
                    </div>
                    <ul class="reasons-list">
                        {reasons_li}
                    </ul>
                </div>
            """
            
        html += f"""
                <div style="text-align: center;">
                    <a href="https://127.0.0.1:5000" class="btn">Open Interactive Dashboard</a>
                </div>
                
                <div class="footer">
                    This report was automatically compiled by Stock Assistant at 9:00 AM IST.<br>
                    Intraday trading carries heavy risk. Please manage your risk and stick to strict stop-loss levels.
                </div>
            </div>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html, "html"))
        
        try:
            # Setup SMTP Connection
            server = smtplib.SMTP(self.settings.get("smtp_server", "smtp.gmail.com"), self.settings.get("smtp_port", 587))
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, receiver, msg.as_string())
            server.quit()
            logger.info("HTML email report successfully dispatched via SMTP!")
        except Exception as e:
            logger.error(f"Failed to dispatch email: {str(e)}")

    def _scheduler_loop(self):
        """Worker loop checking for scheduled tasks every second."""
        while self.running:
            schedule.run_pending()
            time.sleep(1)

    def start_scheduler(self):
        """Initializes and runs the daily schedule in a separate thread."""
        if self.running:
            return
            
        self.running = True
        # Clear existing schedule to prevent duplicates
        schedule.clear()
        
        # Schedule the daily prediction
        schedule_time = self.settings.get("schedule_time", "09:00")
        schedule.every().day.at(schedule_time).do(self.run_daily_prediction)
        logger.info(f"Daily predictor scheduled at {schedule_time} Asia/Kolkata timezone.")
        
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        logger.info("Scheduler service worker thread started.")

    def stop_scheduler(self):
        """Stops the scheduler loop."""
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=2)
        logger.info("Scheduler service stopped.")
        
if __name__ == "__main__":
    # Test Scheduler
    fetcher = DataFetcher()
    analyzer = SentimentAnalyzer()
    predictor = Predictor(fetcher, analyzer)
    service = SchedulerService(predictor)
    
    # Trigger a mock prediction run immediately for verification
    print("Running manual trigger...")
    service.run_daily_prediction()
