# Troubleshooting

Start with **Check Components** in the tray menu. The log is
`%USERPROFILE%\.cursor_bite\cursor_bite.log`; it holds no selected text, so you can attach it to an
issue.

| Problem | What to do |
|---|---|
| The hotkey does nothing | Look for the CB icon near the clock, and check that **Enabled** is ticked. Another program may own `Ctrl+Alt+B`: choose another in Settings |
| Number keys type into my document | Fixed in 0.4.0. Wait half a second after the hotkey; if it continues, click the menu instead and send the log |
| "Nothing selected" | The program does not allow copying, or runs as administrator. Use Capture Text (`6`) |
| "AI is not available" | Run `ollama list`. Start Ollama, or `ollama pull llama3.2` |
| AI stops with a timeout | The first answer loads the model. Raise `ai.timeout_seconds` or use a smaller model |
| A translation pack is missing | Run the `argospm install translate-xx_yy` command it shows. Each direction is a separate pack |
| `argospm` is not recognised | Activate the virtual environment: `venv\Scripts\activate` |
| Translate is slow the first time | It loads the model once, then stays fast |
| Capture Text says Tesseract is missing | Install it, open a new terminal, and check `tesseract --version` |
| Capture Text returns wrong letters | Select a larger area, or zoom in first. Only English is recognised |
| Web search shows a check page or no results | DuckDuckGo refused the request. Wait a few minutes |
| Read Aloud uses the wrong accent | Add a voice in Windows Settings > Time & language > Speech |
| PowerShell will not run `activate` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| The app does not start | Run `python main.py` in a terminal and read the message. Python 3.11+ is needed |
| Settings went back to defaults | `config.json` could not be read. The damaged values are ignored, not deleted |
