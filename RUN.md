# Running Storybeam

## First-time setup

1. **Configure** — copy `config.toml.example` to `config.toml` (or edit `config.toml` directly) and fill in your API key and LLM provider settings.

2. **Install Python dependencies**
   ```
   pip install -r requirements.txt
   ```

3. **Build the frontend** (required once; repeat after frontend changes)
   ```
   cd frontend
   npm install
   npm run build
   cd ..
   ```

## Starting the app

### Option A — Desktop shortcut (easiest)

Run `create_desktop_shortcut.ps1` once to create a "Storybeam" shortcut on your Desktop:
```
powershell -ExecutionPolicy Bypass -File create_desktop_shortcut.ps1
```
Then double-click the **Storybeam** shortcut any time to launch.

### Option B — Run the launcher directly
Double-click `start_storybeam.bat`, or from a command prompt:
```
start_storybeam.bat
```

The launcher:
- Activates `.venv` or `venv` if present
- Starts the API + WebUI server (`python main.py`) in a new window
- Opens your default browser at `http://127.0.0.1:8080`
- If `run_telegram_bot.py` exists, also starts the Telegram bot in a separate window

## Stopping the app

| Method | Stops |
|--------|-------|
| Power button (⏻) in the WebUI top bar → confirm | API server only |
| `/shutdown` Telegram command → confirm | API server + bot |
| Close the "Storybeam Server" console window | API server only |
| Close the "Storybeam Bot" console window | Bot only |

> **Note:** The power button in the WebUI and the `/shutdown` Telegram command both stop only the API server process. If you started the bot separately, close its window too.
