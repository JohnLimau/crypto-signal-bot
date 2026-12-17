# Zeus Crypto Signal Bot V3 — Off-White Command Center

An alert-only Discord cryptocurrency signal bot using Binance **public spot market data**. No exchange API keys; no automatic buying, selling or custody.

**What's new:** live Binance aggTrade feed for BTCUSDT + ETHUSDT, rolling 60-second taker volume, closed 1-minute EMA9/EMA21 + RSI14, top-20 order book liquidity, spread/volume filters, confirmation gates, restart-safe SQLite duplicate suppression, reconnection, Discord webhook retry, rotating logs, and a localhost dashboard.

> **Important:** This is an unproven signal heuristic, not a profitable or backtested trading system. The signals can be wrong. “BUY pressure” means taker-side trade volume, not the number of people buying. Aggregate trade *events* are not individual orders or full trade counts. Visible order-book liquidity can vanish or be spoofed. **Do not trade real money based on this without independent validation.**

## New: ZEUS Command Center (V3)

Open **http://127.0.0.1:8765/** on the **same computer running the bot**.

The warm off-white, responsive web app includes:

- **Overview:** market readiness, saved alert counts, five-minute follow-through, process uptime.
- **Live markets:** sampled spot-price history (last ~30 minutes), rolling taker buy/sell pressure, 1-minute EMA/RSI, 20-level book imbalance, spread, and data freshness per symbol.
- **Follow-through:** for every saved alert, a periodic live sample at 5/15/30/60 minutes; records the *directional spot percentage move*, whether it moved positively, and labels missed samples. This is **NOT historical backtesting, a win-probability model, or realized P&L**.
- **Research journal:** symbol/direction/period filters, pagination, CSV download with observed/missed/pending outcomes.
- **System health:** WebSocket connectivity, per-market freshness, Discord/console send counters, last delivery times, process uptime, and current read-only settings.

**How outcomes work:** a sampled live market price within 40 seconds after the horizon is used. If there isn't one because the laptop is sleeping, offline, disconnected or otherwise too late, the horizon is marked **missed** and excluded from observed-direction percentages. Existing alerts automatically appear in history, but prior follow-through can't be reconstructed from data the bot never collected. Start the upgraded bot and let it run to collect outcomes.

**Important security:** this is a read-only service, but alert records and telemetry are personal information. Keep DASHBOARD_HOST=127.0.0.1 and do not port-forward it to the public Internet. To view from your main PC when the HP laptop is running the bot, use **Windows OpenSSH tunnel** or a properly authenticated private network, rather than binding the dashboard publicly:

```powershell
# From the MAIN PC, after configuring SSH access on the HP laptop:
ssh -L 8765:127.0.0.1:8765 your_laptop_username@your_laptop_private_ip
```

Then browse http://127.0.0.1:8765/ on the main PC. (You must install/configure OpenSSH Server on the laptop; this command does not do that setup.) The bot keeps running separately on the HP laptop. Avoid exposing the dashboard via router port forwarding.

**Upgrade without affecting the running laptop:** make a copy/backup of `data/signals.sqlite3` and `.env` after stopping the existing bot cleanly, install the updated code, leave your existing `.env` unchanged, reinstall Python requirements, and restart the bot. The SQLite update creates a new outcomes table without dropping existing alert records. Windows quick-launch is still `run_windows.bat`.

## Quick start (Windows)

1. Install Python **3.11 or newer** from python.org. During setup tick **Add Python to PATH**.
2. Unzip this project. Copy `.env.example` to `.env`.
3. On your Discord server: **Server Settings → Integrations → Webhooks → New Webhook → Copy Webhook URL**. Paste as `DISCORD_WEBHOOK_URL=` in `.env`. Keep that URL secret. You need the **Webhook**, not a Discord bot token.
4. Double-click `run_windows.bat`, or open terminal in the folder and run:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python bot.py --check
   python bot.py --test-alert
   python bot.py
   ```

5. Open **http://127.0.0.1:8765** in your browser. Allow approximately one 60-second market-data window after startup/reconnection before evaluating signals. **The bot must remain running** to keep monitoring. No paid server required when your PC stays on.

## Quick start (macOS/Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env and paste your Discord Webhook URL
python bot.py --check
python bot.py --test-alert
python bot.py
```

## Docker / always-on server

```bash
cp .env.example .env
# Edit webhook URL in .env
docker compose up -d --build
docker compose logs -f
```

This service must run on an always-on PC, VPS or container host for 24/7 alerts. **GitHub Actions is not a suitable 24/7 host**. Dashboard binds to localhost in the Docker host. If remote access is needed, put it behind a trusted private VPN or authenticated reverse proxy; don't expose the dashboard directly to the open internet.

## Settings

All in `.env`:

| Variable | Default | Meaning |
|---|---|---|
| SYMBOLS | BTCUSDT,ETHUSDT | 1-10 Binance spot pairs |
| WINDOW_SECONDS | 60 | Rolling window of Binance aggregate trades |
| PRESSURE_THRESHOLD | 0.65 | At least 65% aggressive quote volume on one side |
| MIN_TRADES | 100 | At least 100 aggregate events in complete window |
| COOLDOWN_SECONDS | 180 | Minimum time between delivered alerts per symbol |
| CONFIRMATIONS | 2 | Consecutive 10s evaluations before firing |
| NEUTRAL_WINDOWS | 2 | Neutral evaluations required to rearm same direction |
| MIN_CONFIRMING_FACTORS | 2 | Minimum passing checks among EMA, RSI, order book, price move |
| MIN_VOLUME_RATIO | 0.65 | Latest closed minute vs previous 20 minutes |
| CONSOLE_ONLY | false | For local dry runs with no Discord webhook |
| DASHBOARD_HOST | 127.0.0.1 | Bind to local machine only |
| DASHBOARD_PORT | 8765 | Dashboard port |

A candidate must also pass a spread filter and avoid large price moves against taker pressure. Trend/order book/price confirmations are **conditions**, not statistically meaningful confidence scores. Signals are checked every 10s, not on each individual trade. When disconnected or when REST data goes stale, the bot **stops issuing signals** until recovered. The minimum `WINDOW_SECONDS` warmup is 80% so the bot typically needs about 50s of streaming data before the first candidate.

## Local dashboard & alert history

- `http://127.0.0.1:8765/` view live price, buy pressure, RSI, last 1m trend and saved alert history.
- `http://127.0.0.1:8765/api/status` JSON stream state.
- `http://127.0.0.1:8765/api/history` last 50 successfully delivered alerts (stored under `data/signals.sqlite3`).
- `data/signalbot.log` rolling logs. None of these files belong in GitHub.

## Testing

```bash
python -m unittest discover -s tests -v
python -m compileall -q bot.py config.py engine.py indicators.py strategy.py state.py notifier.py dashboard.py
python bot.py --check  # needs live Binance connectivity
python bot.py --test-alert  # posts an explicitly labelled one-time Discord test
```

Tests are offline and deterministic. Full live data/Discord delivery requires your own network access and webhook; neither can be guaranteed by offline tests. Binance's stream connections recycle (approximately every 24 hours); reconnection handling and data warm-up are included. If Binance is blocked on your network, use a permitted alternative data source/venue; don't try to bypass legal/geographical restrictions.

## Safety and limitations

No leveraged/futures trading, no automated execution, no P&L claims. `.env` is gitignored. Webhook URLs are secrets: never paste them into chat, issues, commits or screenshots. Public order book is a snapshot, not a full synchronized order book, and Binance symbols may have different liquidity. This strategy has not been walk-forward tested with realistic fees, latency or slippage.


## ZEUS Black Box V4 — decision-time audit

**New V4 alerts** save a read-only decision evidence record at the moment the
signal qualifies, attached to the existing delivered-alert row. Open the
**Inspect** button in the Command Center's **Signal history** table to review:

- Aggressive taker buy/sell quote volume, percentage and aggregate events.
- EMA 9/21, RSI 14, candle volume ratio, top-20 bid/ask liquidity, spread.
- Every passed/failed directional confirmation (from the *same* strategy
  checks that decide whether to alert), mandatory filters and their thresholds.
- Confirmation-gate configuration and a captured UTC timestamp.

**No change to trading signals, no trading execution, and no confidence score.**
The Black Box is an evidence snapshot, not a measure of signal accuracy.
The current implementation captures *delivered signals*, not every rejected
candidate. It records configured gate requirements, not a tick-by-tick gate audit.

The SQLite `alert_evidence` table is added on startup without deleting
previous alerts. Older V3 alerts show **Not recorded**; old evidence is never
fabricated. Raw JSON is available via read-only
`GET /api/signals/{alert_id}/blackbox` for saved V4 alerts.

**Upgrade safely:** stop the existing bot, back up `.env` and
`data/signals.sqlite3` (including WAL state, preferably after a clean stop),
then deploy V4 into the existing project or a copy. Keep the existing `.env`.
Run `python -m unittest discover -s tests -v`, start only one bot instance,
and confirm the dashboard at `http://127.0.0.1:8765`. Leave the service bound
to localhost and use your existing private Tailscale Serve configuration.

## ZEUS V5 — Research Lab + five themes

The V5 branch includes the **V4 Black Box** and these additions:

- **Color modes:** Cozy Brown (warm darker-brown default), Vanilla Off-White,
  Midnight Navy, Forest Dusk, and Sandstone. Change with the **THEME** selector
  in the header. Preference is saved in that browser's local storage; each
  iPhone/PC can choose independently.
- **CVD + divergence:** running sum of aggressive executed buy quote volume
  minus executed sell quote volume. It is *session-scoped*, resets after
  reconnects/restarts, and is NOT a CVD for all cryptocurrency exchanges.
  A simple 60-second opposite-direction price/CVD check is marked
  **potential divergence** for research, not a forecast.
- **Large-trade radar:** flags unusually large Binance aggregate trade events
  at `max(LARGE_TRADE_MIN_USDT, 12× median recent event size)`. It does NOT
  identify a whale's wallet, owner or order. No extra Discord spam.
- **1m, 5m, 15m trends:** all based on completed candles and EMA9/21.
  **MTF_GATE_ENABLED=false** by default: added context does not change
  existing alerts. To require matching 5m + 15m direction for an alert, set
  `MTF_GATE_ENABLED=true` in the local `.env` and restart.
- **Accuracy Lab:** observed positive directional percentage, average/median
  move, missed counts, sample warning, and Wilson 95% intervals by market,
  side, and horizon. These statistics are *not* realized profit or validated
  forward probabilities.
- **Market Replay:** stores price observations from the running bot loop in
  SQLite; choose 1h/6h/24h for an available configured symbol. You can only
  replay observations recorded **after V5 started**. Up to 14 days of
  sampled prices are retained by default; there is no fabricated backfill.
- **Paper trading:** replay forward in the browser and simulate spot BUY/SELL
  with starting virtual cash of $10,000, illustrative 0.10% fee and 0.05%
  slippage per side. Virtual trades are not sent to Binance, are not stored
  server-side, and reset when you reload the simulation.

Read-only research API endpoints are `/api/research/accuracy` and
`/api/research/replay?symbol=BTCUSDT&hours=1`.

### Safely upgrading your existing HP laptop server

1. **Keep the live V3/V4 folder untouched** while you test V5 in another folder.
   Do not run both bots together on dashboard port 8765.
2. Stop the old bot. After clean shutdown, back up the original `.env` and
   `data/` folder containing `signals.sqlite3` to a separate location.
3. Unzip V5. In the *innermost folder containing `bot.py`*, copy across the
   existing `.env` and `data/` without overwriting them from a ZIP.
4. Install Python requirements if needed. Run
   `python -m unittest discover -s tests -v`, then `python bot.py --check`.
   Start with `run_windows.bat` only after tests pass.
5. Verify `http://127.0.0.1:8765` from the HP. Tailscale Serve forwarding
   to `127.0.0.1:8765` does not need to change.
6. **Task Scheduler:** if you run from a different inner directory, update
   the task's Program/script Python executable and Start in folder to V5.
   If you use a permanent `C:\\ZEUS` folder, no task path changes are needed.

No orders, exchange keys, funds, or unattended purchases are involved.
Recorded replay samples are research data, not full trade reconstruction.

## ZEUS V5.1 — Private laptop login (no credentials on GitHub)

This version adds a mandatory local account protecting **all** dashboard
pages, assets, CSV exports, health and research APIs, and Black Box evidence.
Only the login page and login assets are public; valid credentials are needed
for other endpoints. **Existing Binance monitoring and Discord alerts are
unchanged**, except startup now requires login setup.

### Create your username/password ON THE HP LAPTOP (before starting)

1. Stop ZEUS and make a separate backup of your existing `.env` and `data/`.
2. Extract this branch and open a PowerShell window in the **innermost**
   directory containing `bot.py` and the Python virtual environment.
3. Copy your existing `.env` and `data/` into this folder.
4. Run the local login setup from that project directory:

   ```powershell
   .\.venv\Scripts\python.exe bot.py --set-login
   ```

   If a venv doesn't exist yet, install requirements first, then use
   `py -3 bot.py --set-login` or the Python interpreter you already use.
   Choose your own username (3–32 ASCII letters/numbers/`_`/`-`) and
   a password of **at least 12 characters**. The password prompt does not
   echo your password. **Do not paste it in chat or GitHub.**

5. Start ZEUS normally (`run_windows.bat`, `python bot.py`, or Task Scheduler).
6. Open `http://127.0.0.1:8765/` on the HP or your existing Tailscale
   **HTTPS** Serve link from another device. ZEUS redirects to `/login`.
7. The dashboard has a **Log out** button. Sessions expire after 8 hours
   or on bot restart.

### Where does security information live?

- Passwords are **never stored in plaintext**. Your local
  `data/security/auth.json` contains a randomly salted **scrypt**
  password hash, algorithm metadata and username. It is **ignored by Git**;
  the code contains no real credentials or account.
- Logged-in browser session tokens are random and HttpOnly, SameSite=Strict
  cookies. Remote-domain cookies are marked Secure for use over Tailscale's
  HTTPS address. The server stores **only hashed session IDs in RAM**:
  no session secrets go to GitHub, Discord or remote databases.
- All trading alerts/history, SQLite and research recordings still use
  your existing local `data/` directory. Your Discord webhook remains in
  the local `.env`; never share or commit it.
- Re-running `python bot.py --set-login` changes the local credentials.
  After changing them, **restart the bot** to invalidate all old sessions.
- If login credentials are missing/corrupt, ZEUS refuses to start its
  dashboard (fail-closed), rather than exposing the APIs without a login.
- Failed logins are rate-limited: 5 failed attempts in a 15-minute window
  temporarily lock login for 10 minutes. Recover locally if needed.

### Security limits and remote-access rules

This is a **single-user admin login**, not user registration, OAuth or
two-factor authentication. Keep `DASHBOARD_HOST=127.0.0.1`, and use the
authenticated **private Tailscale Serve** connection over HTTPS for remote
access. **Do not enable Tailscale Funnel or router port-forwarding** or make
the dashboard publicly internet-accessible; this local login is an added
defense, not a substitute for private network security. Protect the
Windows user account and NTFS permissions of the laptop's data directory;
encryption at rest depends on your device settings. Tailscale identity,
sessions and user accounts are separate from this ZEUS password.

Note: ZEUS still receives **public market data from Binance** and sends
**alerts through Discord** when configured. Those are external services;
storing your credentials and ZEUS research database locally does not mean
the app is completely offline.

### Windows automatic startup

Keep the *same* Task Scheduler configuration if you update ZEUS inside the
same permanent directory. If the new inner project folder is different,
change the task's **Program/script** interpreter path and **Start in** folder.
Run the **local login setup before enabling the scheduled task**. Do not
run two bot processes against the same database or HTTP port.

## ZEUS V5.2 — Smart Notifications (Discord quieter, research intact)

**We separated the research signal gate from Discord notification policy.**

- Every candidate that passes the existing signal/duplicate gate
  (`COOLDOWN_SECONDS`, `CONFIRMATIONS`, `NEUTRAL_WINDOWS`) is now
  **saved immediately**, with its Black Box snapshot and 5/15/30/60-minute
  follow-through observations, regardless of Discord delivery.
- Discord sends a real-time alert only if **at least 3/4 directional
  confirmations** are true (`DISCORD_MIN_FACTORS=3`) and the last Discord
  attempt for that **market** was at least 30 minutes ago
  (`DISCORD_COOLDOWN_SECONDS=1800`).
- The Discord cooldown is tracked in local SQLite and survives bot restarts.
  Failed webhook attempts also consume the cooldown, preventing floods
  during persistent Discord failures.
- Signal History labels each new research signal **Sent**, **Quiet**,
  **Failed**, or **Attempting**. CSV export appends `Discord status` and
  `Discord reason`; previous rows migrate to **Sent**.
- **Optional hourly digest:** set `DISCORD_SUMMARY_HOURS=1` (0 is off by
  default) to receive a compact summary of quiet signals by market/direction.
  The first interval starts after enabling the feature. No digest is sent
  if there were no quiet research events in the interval.
- The Accuracy Lab and existing performance endpoint still count **all
  saved gated signals**, not only Discord messages. The old
  `alerts.sent_at` column now means research signal time for new rows.
- This is a **notification-volume** improvement, not evidence of higher
  accuracy or profitability. Signals need independent evaluation.

### Local .env settings (never commit actual credentials)

```dotenv
# Keep the research gate at 3 min if you want the previous research density.
COOLDOWN_SECONDS=180

# Separate Discord notification rules:
DISCORD_MIN_FACTORS=3
DISCORD_COOLDOWN_SECONDS=1800
DISCORD_SUMMARY_HOURS=0
```

**If you previously changed `COOLDOWN_SECONDS` to `1800` to quiet Discord,
change it back to `180` once V5.2 is installed.** The new
`DISCORD_COOLDOWN_SECONDS` is what limits Discord; the original setting
continues to control how frequently a research event may be saved.

### Updating the HP laptop without losing data

1. Stop the Task Scheduler bot and any manually running instances. Back up
   the whole `data/` folder (especially `signals.sqlite3`) and your
   local `.env` **after shutdown**. Keep the original folder.
2. Extract this branch or update your permanent install path. Restore your
   existing `.env`, `data/` (including `data/security/auth.json`),
   and virtual environment as needed; do not replace your local secrets
   with `.env.example`.
3. Set the local notification values above and install requirements.
   Run `python -m unittest discover -s tests -v` before restarting ZEUS.
4. Restart *one* ZEUS process. Existing Tailscale HTTPS Serve, private login
   and Task Scheduler continue to work; update Scheduler paths only when
   the installation directory changed.
5. Verify the Command Center **Signal History** shows new Sent/Quiet rows,
   then confirm the CSV includes the two added Discord columns.

The bot continues to consume public Binance market data and send selected
alerts via your existing Discord webhook. Credentials and SQLite research
records remain only on the user's HP laptop, not GitHub.

## V5.3 — Validation Lab (accurate measurement, not claimed prediction accuracy)

The **Validation Lab** (navigation menu, or local
`GET /api/research/validation?hours=168`) is a read-only research report.
It operates on completed **60-minute** directional price observations
already stored in `data/signals.sqlite3`. It does not place trades, scrape
secrets, or upload private research records to GitHub.

It reports:

- **Raw observation rate** and a **spaced rate**, keeping at most one observed
  candidate per market per 60 minutes to reduce repeated measurements of
  the same move (two markets may remain correlated).
- The number of pending/missed 60-minute outcomes. They are **not silently
  treated as winners or losers**.
- A fixed **earlier 70% / later 30% chronological split**, with a full hour
  removed from the earlier window to prevent training outcomes leaking into
  the later window.
- Counts, positive directions, average directional moves, and an illustrative
  **always-BUY** benchmark for the same market timestamps.
- Descriptive fixed-rule comparisons: all gated research alerts, exactly
  2 confirmations, 3+ confirmations, all 4 confirmations,
  Discord-delivered subset, BUY subset and SELL subset.

For each policy, the one-hour spacing is applied **after** the policy filter,
so the individual policy samples use different timestamps; their outcomes
are not randomized or directly interchangeable.

**No rule is automatically selected or enabled based on this week's dataset.**
The report never calls a historical hit rate a trading win rate. A week's
data is insufficient to infer a reliable predictive advantage, and a historical
holdout **does not replace** a future locked-configuration forward test.
A positive directional move may be too small to cover costs; short positions
are not available through Binance spot alone.

### Safe upgrade from V5.2

- Stop the V5.2 process and scheduled task and back up the complete
  `data/` directory and local `.env` after the bot stops.
- Extract V5.3 and restore private `data/` and `.env`. Keep
  `data/security/auth.json` and `data/signals.sqlite3`; don't copy
  older Python code over newer code.
- Build a Python virtual environment and install `requirements.txt` if
  using a new directory. Run `python -m unittest discover -s tests -v`
  before launching `python bot.py`.
- Existing private login, Tailscale Serve, and **Smart Notifications** remain
  unchanged. If you moved the project, update Task Scheduler's start path.
- The new Validation Lab should appear under Accuracy Lab after login.

### What would justify changing signal rules later

Collect **new** data while keeping the strategy fixed and record complete
market conditions for both accepted and rejected candidate evaluations.
Then evaluate predefined filters over separate forward periods, on per-market
non-overlapping samples, with execution costs and clear degradation
thresholds. Do not maximize accuracy on the same historical CSV that is
used to announce an improvement.

## ZEUS V5.4 — RSI Momentum Lab (exploratory, no auto-execution)

### What's new

- **3-minute RSI-14 change** from *closed one-minute candles only*, with
  RISING (change ≥2 points), FALLING (≤−2 points), and FLAT labels.
  These are descriptive exploratory cutoffs, not fitted to our previous CSV.
- **Regular RSI/price divergence:** confirmed price swing highs/lows
  require **two later CLOSED bars** on each side to establish a local
  pivot. It compares RSI at the *same* two pivot timestamps:
  - BULLISH: lower price low by at least 0.12%, but RSI at least 3 points higher.
  - BEARISH: higher price high by at least 0.12%, but RSI at least 3 points lower.
  - Pivots must be 4–32 bars apart, and the latest one within 12 closed bars.
  - NONE means no recent qualifying divergence; UNKNOWN means insufficient data.
  - Parameters are exploratory and **not optimized or validated**.
- **Context labels (not scores/probabilities):** TREND_ALIGNED,
  REVERSAL_WATCH, DIVERGENCE_CAUTION, COUNTER_TREND, MIXED and
  INSUFFICIENT_CONTEXT. Comparisons use the existing 5m/15m EMA context.
- New signal evidence captures momentum context at decision time,
  including quiet signals. New Discord messages include the context
  label without changing which events get sent.
- Command Center includes a live RSI reading in Order Flow, a dedicated
  **RSI Momentum Lab**, and context details in each new signal's Black Box.
- Local-authenticated read-only `/api/research/momentum?hours=168`
  groups outcomes by signal context. It counts pending and missed readings
  and uses at most one completed 60-minute observation per market
  within each cohort, to reduce repeated signal observations.
- **V5.3's strategy thresholds, Discord Smart Notifications, database
  schema, login, and Tailscale setup remain unchanged.** It creates no
  orders, exchanges no credentials, and does not upload your research data.

**Research limitation:** This is not yet an accuracy enhancement.
RSI divergence can remain present as prices continue against it, and RSI
can remain overbought or oversold in powerful trends. The first V5.4
outcomes will be new data; V5.3 and older rows won't retroactively receive
RSI labels. The Momentum Lab has correlated markets and nonrandom groups,
so its observed rates cannot prove future success or net profitability.

### Upgrade from V5.3

1. Shut down ZEUS and disable its scheduled task; make a copy of the
   entire `data/` folder and private `.env` *after* ZEUS stops.
2. Extract the V5.4 branch and restore your existing `.env` and `data/`
   including `security/auth.json` and `signals.sqlite3`.
3. Set up a fresh virtual environment if using a new folder, and install
   requirements: `py -3 -m venv .venv` and
   `.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt`.
4. Run `.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v`.
5. Start ZEUS: `.\\.venv\\Scripts\\python.exe bot.py`.
   Verify the new sidebar item, account login, saved signal history and
   Discord alerts. Update Task Scheduler paths if you changed the folder.
6. Restore auto-start only after a clean local run. Keep your V5.3 backup.

### Next experimental hypotheses (not enabled by this release)

- Test continuation signals only when the 5m and 15m EMA trend agrees
  and RSI slope supports the alert direction.
- Evaluate divergence as a **caution** in strong trends rather than an
  immediate reversal trigger.
- Measure realistic execution costs, price spread, and adverse excursion
  before promoting any rule from research mode.
- Compare distinct, time-separated holdout periods with at least one
  event per market per horizon, then lock a promising strategy and
  test it *prospectively* before claiming an improvement.
