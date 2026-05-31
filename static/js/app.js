/* ==========================================================================
   Stock Assistant JS - Frontend Controller & High-End Charting
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
    // Intercept native fetch to enable CORS redirection to Cloud backend
    const originalFetch = window.fetch;
    window.fetch = function(input, init) {
        if (typeof input === 'string' && input.startsWith('/api/')) {
            const backendUrl = localStorage.getItem("stock_assistant_backend_url") || "";
            if (backendUrl) {
                const cleanedBackendUrl = backendUrl.replace(/\/+$/, "");
                input = cleanedBackendUrl + input;
            }
        }
        return originalFetch(input, init);
    };

    // Application State
    const state = {
        activeTab: "dashboard",
        latestPrediction: null,
        history: [],
        settings: {},
        activeChart: null,
        activeRsiChart: null
    };

    // DOM Elements
    const elements = {
        navButtons: document.querySelectorAll(".nav-btn"),
        tabPanels: document.querySelectorAll(".tab-panel"),
        liveTime: document.getElementById("live-time"),
        btnTriggerAnalysis: document.getElementById("btn-trigger-analysis"),
        btnTestNotification: document.getElementById("btn-test-notification"),
        triggerSpinner: document.getElementById("trigger-spinner"),
        lastRunTimestamp: document.getElementById("last-run-timestamp"),
        topPicksContainer: document.getElementById("top-picks-container"),
        geopoliticalNewsFeed: document.getElementById("geopolitical-news-feed"),
        historyLogList: document.getElementById("history-log-list"),
        
        // Settings form elements
        settingsForm: document.getElementById("settings-form"),
        inputNewTicker: document.getElementById("input-new-ticker"),
        btnAddTicker: document.getElementById("btn-add-ticker"),
        btnResetWatchlist: document.getElementById("btn-reset-watchlist"),
        watchlistTickerList: document.getElementById("watchlist-ticker-list"),
        
        // Modal elements
        chartModal: document.getElementById("chart-modal"),
        btnCloseModal: document.getElementById("btn-close-modal"),
        modalStockName: document.getElementById("modal-stock-name"),
        modalStockTicker: document.getElementById("modal-stock-ticker"),
        modalStockPrice: document.getElementById("modal-stock-price"),
        modalStockChange: document.getElementById("modal-stock-change"),
        modalBandEntry: document.getElementById("modal-band-entry"),
        modalBandProfit: document.getElementById("modal-band-profit"),
        modalBandSL: document.getElementById("modal-band-sl"),
        modalBandExit: document.getElementById("modal-band-exit"),
        modalScoreTech: document.getElementById("modal-score-tech"),
        modalScoreNews: document.getElementById("modal-score-news"),
        modalScoreVol: document.getElementById("modal-score-vol"),
        modalStockNewsFeed: document.getElementById("modal-stock-news-feed"),
        stockChartCanvas: document.getElementById("stock-chart-canvas"),
        rsiChartCanvas: document.getElementById("rsi-chart-canvas"),
        
        // Cloud Connection elements
        inputBackendUrl: document.getElementById("input-backend-url"),
        btnTestBackend: document.getElementById("btn-test-backend"),
        btnSaveBackend: document.getElementById("btn-save-backend"),
        backendConnectionStatus: document.getElementById("backend-connection-status")
    };

    // Initialize clock
    updateClock();
    setInterval(updateClock, 1000);

    // Initialize Tabs Navigation
    elements.navButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            const tabName = btn.dataset.tab;
            switchTab(tabName);
        });
    });

    // Initialize API calls
    initApp();

    // Bind event for trigger prediction
    elements.btnTriggerAnalysis.addEventListener("click", triggerManualAnalysis);
    elements.btnTestNotification.addEventListener("click", triggerTestNotification);

    // Bind modal close
    elements.btnCloseModal.addEventListener("click", closeModal);
    elements.chartModal.addEventListener("click", (e) => {
        if (e.target === elements.chartModal) closeModal();
    });

    // Bind settings form submit
    elements.settingsForm.addEventListener("submit", saveSettings);
    elements.btnAddTicker.addEventListener("click", addTickerToWatchlist);
    elements.btnResetWatchlist.addEventListener("click", resetWatchlistToDefault);

    // Bind cloud connection events
    if (elements.btnTestBackend) {
        elements.btnTestBackend.addEventListener("click", testBackendConnection);
    }
    if (elements.btnSaveBackend) {
        elements.btnSaveBackend.addEventListener("click", saveBackendUrl);
    }

    /* ----------------- CORE TAB SYSTEM ----------------- */
    function switchTab(tabName) {
        state.activeTab = tabName;
        
        // Update nav buttons
        elements.navButtons.forEach(btn => {
            if (btn.dataset.tab === tabName) {
                btn.classList.add("active");
            } else {
                btn.classList.remove("active");
            }
        });

        // Update panels
        elements.tabPanels.forEach(panel => {
            if (panel.id === `tab-${tabName}`) {
                panel.classList.add("active");
            } else {
                panel.classList.remove("active");
            }
        });

        // Fetch logs if switching to history
        if (tabName === "history") {
            fetchHistory();
        } else if (tabName === "settings") {
            fetchSettings();
        }
    }

    /* ----------------- CLOCK WIDGET ----------------- */
    function updateClock() {
        const now = new Date();
        const options = {
            timeZone: 'Asia/Kolkata',
            hour12: true,
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            weekday: 'short',
            day: 'numeric',
            month: 'short'
        };
        const formatter = new Intl.DateTimeFormat('en-US', options);
        elements.liveTime.textContent = formatter.format(now) + " IST";
    }

    /* ----------------- INITIALIZATION ----------------- */
    async function initApp() {
        // Pre-populate hosted backend URL if configured in local storage
        if (elements.inputBackendUrl) {
            elements.inputBackendUrl.value = localStorage.getItem("stock_assistant_backend_url") || "";
        }
        
        // Fetch latest prediction on start
        await fetchLatestPrediction();
        // Load settings definitions
        fetchSettings();
    }

    /* ----------------- API INTEGRATION ----------------- */
    async function fetchLatestPrediction() {
        try {
            const response = await fetch("/api/prediction/latest");
            const payload = await response.json();
            
            if (payload.data) {
                state.latestPrediction = payload.data;
                renderDashboard(payload.data);
            } else {
                renderEmptyDashboard();
            }
        } catch (error) {
            console.error("Error fetching latest prediction:", error);
            renderEmptyDashboard();
        }
    }

    async function fetchHistory() {
        try {
            const response = await fetch("/api/prediction/history");
            const payload = await response.json();
            
            if (payload.data && payload.data.length > 0) {
                state.history = payload.data;
                renderHistory(payload.data);
            } else {
                elements.historyLogList.innerHTML = `<div class="no-data">No previous execution logs found. Run your first analysis from the dashboard.</div>`;
            }
        } catch (error) {
            console.error("Error fetching history:", error);
            elements.historyLogList.innerHTML = `<div class="no-data">Failed to load history data from the server.</div>`;
        }
    }

    async function fetchSettings() {
        try {
            const response = await fetch("/api/settings");
            const data = await response.json();
            
            state.settings = data;
            
            // Populate form fields
            document.getElementById("email_receiver").value = data.email_receiver || "";
            document.getElementById("smtp_sender").value = data.smtp_sender || "";
            document.getElementById("smtp_password").value = data.smtp_password || "";
            document.getElementById("smtp_server").value = data.smtp_server || "";
            document.getElementById("phone_number").value = data.phone_number || "";
            document.getElementById("whatsapp_apikey").value = data.whatsapp_apikey || "";
            document.getElementById("schedule_time").value = data.schedule_time || "09:00";

            // Render watchlist tags
            renderWatchlistTags(data.watchlist || []);
        } catch (error) {
            console.error("Error fetching settings:", error);
        }
    }

    async function triggerManualAnalysis() {
        elements.btnTriggerAnalysis.disabled = true;
        elements.triggerSpinner.style.display = "block";
        
        // Show loaders in cards
        elements.topPicksContainer.innerHTML = `
            <div class="skeleton-card"></div>
            <div class="skeleton-card"></div>
            <div class="skeleton-card"></div>
            <div class="skeleton-card"></div>
            <div class="skeleton-card"></div>
        `;
        
        try {
            const response = await fetch("/api/prediction/trigger", { method: "POST" });
            const payload = await response.json();
            
            if (response.ok && payload.data) {
                state.latestPrediction = payload.data;
                renderDashboard(payload.data);
            } else {
                alert("Trigger failed: " + (payload.error || "Unknown server error"));
                fetchLatestPrediction();
            }
        } catch (error) {
            console.error("Error triggering manual run:", error);
            alert("Connection error: Failed to reach Flask server.");
            fetchLatestPrediction();
        } finally {
            elements.btnTriggerAnalysis.disabled = false;
            elements.triggerSpinner.style.display = "none";
        }
    }

    async function triggerTestNotification() {
        if (!state.latestPrediction) {
            alert("Please calculate predictions first before sending a test notification!");
            return;
        }
        
        elements.btnTestNotification.disabled = true;
        try {
            // Re-dispatch alerts based on current latest prediction
            const response = await fetch("/api/prediction/trigger", { method: "POST" });
            const payload = await response.json();
            if (response.ok) {
                alert("Alert notifications successfully dispatched to +91 8802010840 and navin91174@gmail.com!");
            } else {
                alert("Dispatch failed: " + (payload.error || "Check your SMTP app password or API keys"));
            }
        } catch (error) {
            alert("Failed to connect for notification dispatch.");
        } finally {
            elements.btnTestNotification.disabled = false;
        }
    }

    async function saveSettings(e) {
        e.preventDefault();
        
        const formData = {
            email_receiver: document.getElementById("email_receiver").value.trim(),
            smtp_sender: document.getElementById("smtp_sender").value.trim(),
            smtp_password: document.getElementById("smtp_password").value.trim(),
            smtp_server: document.getElementById("smtp_server").value.trim(),
            phone_number: document.getElementById("phone_number").value.trim(),
            whatsapp_apikey: document.getElementById("whatsapp_apikey").value.trim(),
            schedule_time: document.getElementById("schedule_time").value.trim(),
            watchlist: state.settings.watchlist || []
        };

        try {
            const response = await fetch("/api/settings", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(formData)
            });
            const payload = await response.json();
            
            if (response.ok) {
                alert("Configurations successfully updated and daily scheduler restarted!");
                fetchSettings();
            } else {
                alert("Failed to save settings: " + payload.error);
            }
        } catch (error) {
            console.error("Error saving settings:", error);
            alert("Connection error: Failed to save changes.");
        }
    }

    /* ----------------- RENDER CONTROLLERS ----------------- */
    function renderDashboard(data) {
        // Last run timestamp
        elements.lastRunTimestamp.textContent = data.run_time || "Unknown";

        // Global Market Sentiment Score & Dial
        const sentimentScoreVal = data.global_sentiment_score || 0.0;
        const sentimentLabel = data.global_sentiment || "Neutral";
        
        const labelEl = document.getElementById("sentiment-value");
        const scoreEl = document.getElementById("sentiment-score");
        
        labelEl.className = "gauge-val " + sentimentLabel.toLowerCase();
        labelEl.textContent = sentimentLabel;
        scoreEl.textContent = `Compound: ${sentimentScoreVal > 0 ? '+' : ''}${sentimentScoreVal}`;
        
        const descEl = document.getElementById("sentiment-desc");
        if (sentimentLabel === "Bullish") {
            descEl.textContent = `Macro and geopolitical factors are highly supportive today. Indian markets showing strong global momentum. Ideal day for breakout entries!`;
        } else if (sentimentLabel === "Bearish") {
            descEl.textContent = `Global indices are displaying weakness. Caution is highly advised; consider tight stop losses and partial target booking on pullbacks.`;
        } else {
            descEl.textContent = `Consolidating geopolitical conditions suggest rangebound market action. Technical pivot bands are highly reliable for daily trading.`;
        }

        // Draw the visual dial
        drawSentimentGauge(sentimentScoreVal);

        // Render top 5 picks cards
        elements.topPicksContainer.innerHTML = "";
        
        if (!data.top_picks || data.top_picks.length === 0) {
            elements.topPicksContainer.innerHTML = `<div class="no-data">No stocks scored positive compound returns. Expand watchlist in Settings.</div>`;
            return;
        }

        data.top_picks.forEach((pick, idx) => {
            const card = document.createElement("div");
            card.className = "glass-card pick-card";
            card.addEventListener("click", () => openChartModal(pick.ticker));

            // Calculate change percentage color
            const changeVal = pick.current_price - pick.previous_close;
            const changePct = ((changeVal / pick.previous_close) * 100).toFixed(2);
            const isUp = changeVal >= 0;

            const reasonsLi = pick.reasons.map(r => `<li>${r}</li>`).join("");

            card.innerHTML = `
                <div class="pick-header">
                    <div class="ticker-info">
                        <div class="ticker-symbol">${pick.ticker}</div>
                        <div class="company-name">${pick.name}</div>
                    </div>
                    <div class="pick-score-badge">
                        <div class="score-num">${pick.composite_score}%</div>
                        <div class="score-lbl">Score</div>
                    </div>
                </div>
                
                <div class="pick-price-row">
                    <span>₹${pick.current_price.toLocaleString('en-IN', {minimumFractionDigits: 2})}</span>
                    <span class="price-change-pct ${isUp ? 'up' : 'down'}">
                        ${isUp ? '▲' : '▼'} ${isUp ? '+' : ''}${changePct}%
                    </span>
                </div>
                
                <div class="bands-mini">
                    <div class="band-mini-item entry">
                        <span class="mini-score-label">Trade-In</span>
                        <span>₹${pick.trade_in_min} - ₹${pick.trade_in_max}</span>
                    </div>
                    <div class="band-mini-item target">
                        <span class="mini-score-label">Target</span>
                        <span>₹${pick.book_profit_min} - ₹${pick.book_profit_max}</span>
                    </div>
                    <div class="band-mini-item sl">
                        <span class="mini-score-label">Stop-Loss</span>
                        <span>₹${pick.stop_loss}</span>
                    </div>
                </div>
                
                <ul class="pick-reasons">
                    ${reasonsLi}
                </ul>
            `;
            
            elements.topPicksContainer.appendChild(card);
        });

        // Render Geopolitical news feed
        elements.geopoliticalNewsFeed.innerHTML = "";
        if (data.geopolitical_news && data.geopolitical_news.length > 0) {
            data.geopolitical_news.forEach(news => {
                const card = document.createElement("div");
                card.className = "news-card";
                
                const score = news.sentiment_score || 0.0;
                let badgeClass = "neutral";
                let badgeLbl = "Neutral";
                
                if (score >= 0.15) { badgeClass = "bullish"; badgeLbl = "Bullish"; }
                else if (score <= -0.15) { badgeClass = "bearish"; badgeLbl = "Bearish"; }

                card.innerHTML = `
                    <a href="${news.url}" target="_blank" class="news-headline">${news.headline}</a>
                    <div class="news-meta-row">
                        <span>Source: <strong class="news-source-tag">${news.source}</strong></span>
                        <div style="display:flex; gap:10px; align-items:center;">
                            <span>${news.published_at || ""}</span>
                            <span class="news-badge ${badgeClass}">${badgeLbl}</span>
                        </div>
                    </div>
                `;
                elements.geopoliticalNewsFeed.appendChild(card);
            });
        } else {
            elements.geopoliticalNewsFeed.innerHTML = `<div class="no-data">No global news indicators parsed.</div>`;
        }
    }

    function renderEmptyDashboard() {
        elements.lastRunTimestamp.textContent = "Never";
        drawSentimentGauge(0.0);
        elements.topPicksContainer.innerHTML = `
            <div class="no-data" style="grid-column: 1/-1;">
                No daily calculations exist yet. Trigger your first analysis below to compute predictions!
            </div>
        `;
        elements.geopoliticalNewsFeed.innerHTML = `<div class="no-data">No news data loaded.</div>`;
    }

    function renderHistory(historyList) {
        elements.historyLogList.innerHTML = "";
        historyList.forEach((run, idx) => {
            const item = document.createElement("div");
            item.className = "history-item";
            item.addEventListener("click", () => {
                // Clicking history log loads it to the main dashboard and switches to it
                renderDashboard(run);
                switchTab("dashboard");
            });

            const tags = run.top_picks.map(p => `<span class="history-stock-tag">${p.ticker}</span>`).join("");
            
            item.innerHTML = `
                <div class="history-run-info">
                    <span class="history-run-time">${run.run_time}</span>
                    <div class="history-stocks-tags">${tags}</div>
                </div>
                <div class="history-meta">
                    <span class="badge ${run.global_sentiment.toLowerCase() === 'bullish' ? 'badge-active' : 'badge-nse'}">
                        Sentiment: ${run.global_sentiment}
                    </span>
                    <span style="font-size: 16px;">➔</span>
                </div>
            `;
            elements.historyLogList.appendChild(item);
        });
    }

    /* ----------------- SENTIMENT DIAL CANVAS GAUGE ----------------- */
    function drawSentimentGauge(score) {
        const canvas = document.getElementById("sentiment-gauge-canvas");
        const ctx = canvas.getContext("2d");
        
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        
        const cx = canvas.width / 2;
        const cy = canvas.height - 10;
        const radius = 80;
        
        // 1. Draw outer glowing ring track
        ctx.strokeStyle = "rgba(255, 255, 255, 0.05)";
        ctx.lineWidth = 12;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.arc(cx, cy, radius, Math.PI, 0, false);
        ctx.stroke();
        
        // 2. Color gradient track based on score
        // Score is [-1.0, 1.0]. Center is Math.PI * 1.5. 
        // Start is Math.PI, End is Math.PI * 2.
        const scoreNormalized = (score + 1.0) / 2.0; // scale to [0, 1]
        const targetAngle = Math.PI + (scoreNormalized * Math.PI);
        
        const grad = ctx.createLinearGradient(0, cy, canvas.width, cy);
        grad.addColorStop(0, "#ef4444");   // Bearish Red
        grad.addColorStop(0.5, "#64748b"); // Neutral Grey
        grad.addColorStop(1, "#10b981");   // Bullish Green
        
        ctx.strokeStyle = grad;
        ctx.lineWidth = 12;
        ctx.beginPath();
        ctx.arc(cx, cy, radius, Math.PI, targetAngle, false);
        ctx.stroke();
        
        // 3. Draw needle indicator
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(targetAngle - Math.PI); // Relative to flat base
        
        // Needle line
        ctx.strokeStyle = "white";
        ctx.lineWidth = 3;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(-radius + 15, 0);
        ctx.stroke();
        
        // Needle hub center circle
        ctx.fillStyle = "#8b5cf6";
        ctx.beginPath();
        ctx.arc(0, 0, 8, 0, Math.PI * 2);
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "white";
        ctx.stroke();
        
        ctx.restore();
    }

    /* ----------------- SETTINGS WATCHLIST DYNAMIC TAGS ----------------- */
    function renderWatchlistTags(watchlist) {
        elements.watchlistTickerList.innerHTML = "";
        watchlist.forEach(ticker => {
            const tag = document.createElement("div");
            tag.className = "ticker-tag";
            tag.innerHTML = `
                <span>${ticker}</span>
                <button class="delete-ticker" data-ticker="${ticker}">✕</button>
            `;
            
            tag.querySelector(".delete-ticker").addEventListener("click", (e) => {
                const tickerToRemove = e.target.dataset.ticker;
                removeTicker(tickerToRemove);
            });

            elements.watchlistTickerList.appendChild(tag);
        });
    }

    function addTickerToWatchlist() {
        const input = elements.inputNewTicker.value.trim().toUpperCase();
        if (!input) return;
        
        // Check for NSE suffix
        let ticker = input;
        if (!ticker.endsWith(".NS")) {
            ticker += ".NS";
        }
        
        if (state.settings.watchlist.includes(ticker)) {
            alert("Ticker already exists in your watchlist!");
            return;
        }

        state.settings.watchlist.push(ticker);
        renderWatchlistTags(state.settings.watchlist);
        elements.inputNewTicker.value = "";
    }

    function removeTicker(ticker) {
        state.settings.watchlist = state.settings.watchlist.filter(t => t !== ticker);
        renderWatchlistTags(state.settings.watchlist);
    }

    async function resetWatchlistToDefault() {
        if (confirm("Are you sure you want to reset the watchlist to the default 20 liquid NSE bluechip stocks?")) {
            const response = await fetch("/api/settings");
            const data = await response.json();
            
            // Default watchlist constants in backend
            state.settings.watchlist = [
                "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
                "SBIN.NS", "BHARTIARTL.NS", "TATAMOTORS.NS", "ITC.NS", "LT.NS",
                "HINDUNILVR.NS", "AXISBANK.NS", "MARUTI.NS", "SUNPHARMA.NS", "M&M.NS",
                "WIPRO.NS", "ASIANPAINT.NS", "ADANIENT.NS", "JSWSTEEL.NS", "KOTAKBANK.NS"
            ];
            renderWatchlistTags(state.settings.watchlist);
        }
    }

    /* ----------------- INTERACTIVE MODAL & ADVANCED CHARTS ----------------- */
    async function openChartModal(ticker) {
        // Show modal overlays immediately
        elements.chartModal.classList.add("active");
        
        // Loading state values
        elements.modalStockTicker.textContent = ticker;
        elements.modalStockName.textContent = "Loading Analysis Details...";
        elements.modalStockPrice.textContent = "₹---";
        elements.modalStockChange.textContent = "--%";
        elements.modalStockNewsFeed.innerHTML = "<div class='no-data'>Loading...</div>";
        
        try {
            const response = await fetch(`/api/chart/${ticker}`);
            const chartData = await response.json();
            
            if (chartData.error) {
                alert("Failed to load details: " + chartData.error);
                closeModal();
                return;
            }

            // Fill header values
            elements.modalStockName.textContent = chartData.name;
            elements.modalStockPrice.textContent = `₹${chartData.current_price.toLocaleString('en-IN', {minimumFractionDigits:2})}`;
            
            // Calculate change
            const yesterdayClose = chartData.closes[chartData.closes.length - 2] || chartData.current_price;
            const diff = chartData.current_price - yesterdayClose;
            const pct = ((diff / yesterdayClose) * 100).toFixed(2);
            const isUp = diff >= 0;
            elements.modalStockChange.textContent = `${isUp ? '▲' : '▼'} ${isUp ? '+' : ''}${pct}%`;
            elements.modalStockChange.className = "modal-price-change " + (isUp ? "up" : "down");
            if (isUp) {
                elements.modalStockChange.style.color = "var(--color-profit)";
                elements.modalStockChange.style.background = "rgba(16, 185, 129, 0.1)";
            } else {
                elements.modalStockChange.style.color = "var(--color-sl)";
                elements.modalStockChange.style.background = "rgba(239, 68, 68, 0.1)";
            }

            // Fill trade plan bands box
            const bands = chartData.bands;
            elements.modalBandEntry.textContent = `₹${bands.entry_min} - ₹${bands.entry_max}`;
            elements.modalBandProfit.textContent = `₹${bands.target_min} - ₹${bands.target_max}`;
            elements.modalBandSL.textContent = `₹${bands.stop_loss}`;
            
            // Rationale/Details
            // Find stock pick details from global prediction object to match scores
            const pick = state.latestPrediction.all_scored_stocks.find(p => p.ticker === ticker);
            if (pick) {
                elements.modalScoreTech.textContent = `${Math.round(pick.tech_score * 100)}%`;
                elements.modalScoreNews.textContent = `${pick.sentiment_label} (${pick.news_sentiment})`;
                
                const atrVal = chartData.closes[chartData.closes.length-1] ? (chartData.pivots.r1 - chartData.pivots.s1) : 0;
                elements.modalScoreVol.textContent = `ATR ₹${atrVal.toFixed(1)}`;
                elements.modalBandExit.textContent = pick.trade_out;

                // Render stock news in modal
                elements.modalStockNewsFeed.innerHTML = "";
                if (pick.top_news && pick.top_news.length > 0) {
                    pick.top_news.forEach(n => {
                        const div = document.createElement("div");
                        div.className = "modal-news-item";
                        div.innerHTML = `
                            <a href="${n.url}" target="_blank" class="modal-news-item-link">
                                <strong>[${n.source}]</strong> ${n.headline}
                            </a>
                        `;
                        elements.modalStockNewsFeed.appendChild(div);
                    });
                } else {
                    elements.modalStockNewsFeed.innerHTML = "<div class='no-data'>No news citations for this stock today.</div>";
                }
            }

            // Render Charts (Price history + Overlays + Bands shaded)
            renderChartJS(chartData);

        } catch (error) {
            console.error("Error opening modal charts:", error);
            alert("Error displaying analysis charts.");
            closeModal();
        }
    }

    function closeModal() {
        elements.chartModal.classList.remove("active");
        
        // Destroy charts to prevent memory leaks or hover exceptions
        if (state.activeChart) {
            state.activeChart.destroy();
            state.activeChart = null;
        }
        if (state.activeRsiChart) {
            state.activeRsiChart.destroy();
            state.activeRsiChart = null;
        }
    }

    /* ----------------- CUSTOM CHART.JS PLUGINS FOR OVERLAYS ----------------- */
    // Draw shaded trading bands directly on Canvas
    const bandsShadingPlugin = {
        id: 'bandsShadingPlugin',
        beforeDraw: (chart) => {
            const { ctx, chartArea: { left, right }, scales: { y } } = chart;
            const bands = chart.config.options.plugins?.bandsShadingPlugin;
            if (!bands) return;

            // 1. Shaded Trade-In (Entry) band (Blue glow fill)
            ctx.fillStyle = 'rgba(59, 130, 246, 0.08)';
            let yMin = y.getPixelForValue(bands.entry_min);
            let yMax = y.getPixelForValue(bands.entry_max);
            ctx.fillRect(left, Math.min(yMin, yMax), right - left, Math.abs(yMax - yMin));

            // 2. Shaded Target (Book Profit) band (Green glow fill)
            ctx.fillStyle = 'rgba(16, 185, 129, 0.07)';
            yMin = y.getPixelForValue(bands.target_min);
            yMax = y.getPixelForValue(bands.target_max);
            ctx.fillRect(left, Math.min(yMin, yMax), right - left, Math.abs(yMax - yMin));

            // 3. Draw Stop Loss level (Dashed red line)
            const ySl = y.getPixelForValue(bands.stop_loss);
            ctx.strokeStyle = 'rgba(239, 68, 68, 0.7)';
            ctx.lineWidth = 1.5;
            ctx.setLineDash([5, 5]);
            ctx.beginPath();
            ctx.moveTo(left, ySl);
            ctx.lineTo(right, ySl);
            ctx.stroke();
            ctx.setLineDash([]); // Reset line dash
            
            // Text labeling for SL
            ctx.fillStyle = 'rgba(239, 68, 68, 0.8)';
            ctx.font = 'bold 9px sans-serif';
            ctx.fillText("STOP LOSS", left + 8, ySl - 4);
        }
    };

    function renderChartJS(data) {
        if (state.activeChart) state.activeChart.destroy();
        if (state.activeRsiChart) state.activeRsiChart.destroy();

        // 1. Render Main Price Chart (Candlestick Close + EMA lines)
        const ctxPrice = elements.stockChartCanvas.getContext("2d");
        
        // Define gradients for chart line
        const primaryGlow = ctxPrice.createLinearGradient(0, 0, 0, 300);
        primaryGlow.addColorStop(0, "rgba(139, 92, 246, 0.2)");
        primaryGlow.addColorStop(1, "rgba(139, 92, 246, 0)");

        state.activeChart = new Chart(ctxPrice, {
            type: 'line',
            data: {
                labels: data.timestamps,
                datasets: [
                    {
                        label: 'Close Price',
                        data: data.closes,
                        borderColor: '#ffffff',
                        borderWidth: 2,
                        pointRadius: 1,
                        pointHoverRadius: 5,
                        pointBackgroundColor: '#8b5cf6',
                        fill: true,
                        backgroundColor: primaryGlow,
                        tension: 0.15
                    },
                    {
                        label: 'EMA 9',
                        data: data.ema9,
                        borderColor: '#d946ef', // Fuchsia
                        borderWidth: 1.5,
                        pointRadius: 0,
                        fill: false,
                        tension: 0.15
                    },
                    {
                        label: 'EMA 21',
                        data: data.ema21,
                        borderColor: '#3b82f6', // Neon Blue
                        borderWidth: 1.5,
                        pointRadius: 0,
                        fill: false,
                        tension: 0.15
                    }
                ]
            },
            plugins: [bandsShadingPlugin],
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index',
                },
                plugins: {
                    legend: { display: false }, // Handled by custom header legend
                    tooltip: {
                        backgroundColor: 'rgba(13, 17, 33, 0.95)',
                        borderColor: 'rgba(255, 255, 255, 0.1)',
                        borderWidth: 1,
                        titleColor: '#fff',
                        bodyColor: '#e2e8f0',
                        padding: 10,
                        titleFont: { family: 'Outfit', weight: 'bold' }
                    },
                    bandsShadingPlugin: {
                        entry_min: data.bands.entry_min,
                        entry_max: data.bands.entry_max,
                        target_min: data.bands.target_min,
                        target_max: data.bands.target_max,
                        stop_loss: data.bands.stop_loss
                    }
                },
                scales: {
                    x: {
                        grid: { color: 'rgba(255, 255, 255, 0.02)' },
                        ticks: { color: '#64748b', font: { size: 9 } }
                    },
                    y: {
                        grid: { color: 'rgba(255, 255, 255, 0.03)' },
                        ticks: { color: '#64748b', font: { size: 9 } },
                        // Expand slightly to fit bands and stop losses comfortably
                        suggestedMin: data.bands.stop_loss * 0.995,
                        suggestedMax: data.bands.target_max * 1.005
                    }
                }
            }
        });

        // 2. Render RSI Sub-Chart
        const ctxRsi = elements.rsiChartCanvas.getContext("2d");
        state.activeRsiChart = new Chart(ctxRsi, {
            type: 'line',
            data: {
                labels: data.timestamps,
                datasets: [{
                    label: 'RSI (14)',
                    data: data.rsi,
                    borderColor: '#f59e0b', // Amber
                    borderWidth: 1.5,
                    pointRadius: 0,
                    fill: false,
                    tension: 0.15
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: true }
                },
                scales: {
                    x: { display: false }, // Align with price chart dates invisibly
                    y: {
                        min: 10,
                        max: 90,
                        grid: { color: 'rgba(255, 255, 255, 0.02)' },
                        ticks: {
                            color: '#64748b',
                            font: { size: 8 },
                            stepSize: 20
                        }
                    }
                }
            }
        });
    }

    /* ----------------- CLOUD API CONNECTOR METHODS ----------------- */
    async function testBackendConnection() {
        if (!elements.inputBackendUrl) return;
        
        const urlInput = elements.inputBackendUrl.value.trim().replace(/\/+$/, "");
        elements.backendConnectionStatus.style.display = "block";
        elements.backendConnectionStatus.className = "connection-status-indicator";
        
        const dot = elements.backendConnectionStatus.querySelector(".status-dot");
        const txt = elements.backendConnectionStatus.querySelector(".status-text");
        
        dot.style.background = "#fbbf24"; // Yellow
        txt.textContent = "Connecting to remote backend server...";

        try {
            // Test by calling the settings endpoint
            const targetUrl = urlInput ? `${urlInput}/api/settings` : "/api/settings";
            const response = await fetch(targetUrl);
            if (response.ok) {
                dot.style.background = "#10b981"; // Green
                txt.textContent = "Connected successfully! Hosted Python engine is active.";
            } else {
                dot.style.background = "#ef4444"; // Red
                txt.textContent = `Server returned error status ${response.status}`;
            }
        } catch (error) {
            console.error("Connection test failed:", error);
            dot.style.background = "#ef4444"; // Red
            txt.textContent = "Failed to connect. Verify the URL is correct and backend CORS is enabled.";
        }
    }

    function saveBackendUrl() {
        if (!elements.inputBackendUrl) return;
        
        const urlInput = elements.inputBackendUrl.value.trim();
        if (urlInput) {
            localStorage.setItem("stock_assistant_backend_url", urlInput);
            alert(`Backend API URL successfully updated to:\n${urlInput}\n\nTesting connection...`);
        } else {
            localStorage.removeItem("stock_assistant_backend_url");
            alert("Connection URL cleared. Defaulting to local backend server.");
        }
        
        // Re-initialize application
        initApp();
        testBackendConnection();
    }

});
