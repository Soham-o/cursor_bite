# Cursor Bite

A Windows assistant that opens at your mouse cursor. Select text in any program, press
`Ctrl+Alt+B`, and translate it, explain it, rewrite it, search for it or have it read aloud.
Everything except web search runs on your own computer.

![Selecting text in Notepad, pressing the hotkey and getting an explanation](docs/images/demo.gif)

*Recorded from the real app on Windows by [`scripts/windows_demo.py`](scripts/windows_demo.py),
with a small local model. Long waits are shortened.*

## The problem

Looking something up usually means copying text, switching to a browser tab, pasting, and handing
the text to a website. Cursor Bite puts those actions where the mouse already is, keeps the text on
your machine, and gives your clipboard back afterwards.

## What it does

| Key | Action | Runs on | Needs |
|---|---|---|---|
| `1` | Translate | your computer | Argos Translate and a language pack |
| `2` | Summarize | your computer | Ollama |
| `3` | Explain | your computer | Ollama |
| `4` | Search Web | **DuckDuckGo**, after asking you | internet |
| `5` | Settings | - | - |
| `6` | Capture Text: read text from a screen area | your computer | Tesseract |
| `7` | Rewrite | your computer | Ollama |
| `8` | Ask AI, with or without selected text | your computer | Ollama |
| `9` | Read Aloud | your computer | nothing, uses Windows voices |

Arrow keys and `Enter` also work in the menu. `Esc` closes the menu, or stops a running answer.
`Ctrl+C` copies the result. The hotkey can be changed in Settings.

Each engine is optional. Without it, that one action tells you what to install and the rest work.

## Screenshots

| The menu at the cursor | Explain, answered by a local model |
|---|---|
| ![Radial menu](docs/images/radial-menu.png) | ![An explanation of the selected sentence](docs/images/result-explain.png) |
| **Translate, Spanish to English** | **Asking before a web search** |
| ![Spanish translated to English](docs/images/result-translate.png) | ![Dialog showing what would be sent](docs/images/consent-dialog.png) |
| **Capture Text: mark an area of the screen** | **The text that was read from it** |
| ![Marking a screen area](docs/images/ocr-select.png) | ![The recognised text](docs/images/result-ocr.png) |

<details>
<summary>Settings window</summary>

![Settings window](docs/images/settings.png)

</details>

## How it works

```mermaid
flowchart LR
  H[Hotkey] --> M[Radial menu at the cursor]
  H --> C[Copy the selection,<br/>restore the clipboard]
  M --> A[Action selection]
  C --> A
  A --> G{Privacy gateway}
  G -- stays on this computer --> L[Argos, Ollama,<br/>Tesseract, Windows voices]
  G -- would leave it --> Q{You agree?}
  Q -- yes --> S[DuckDuckGo]
  Q -- no --> X[Nothing is sent]
  L & S --> R[Result panel]
```

### What happens to your text before a web search

Web search is the only action that sends anything out. Text with keys, card numbers or email
addresses is not sent at all, unless you turn that protection off. Even then those parts are removed.

```mermaid
flowchart TB
  A[You choose Search Web] --> B{Any text selected?}
  B -- no --> B1[Message: nothing to process]
  B -- yes --> C{Offline mode on?}
  C -- yes --> C1[Blocked]
  C -- no --> D{Keys, card numbers<br/>or emails in it?}
  D -- no --> E{Ask first?<br/>on by default}
  D -- yes --> P{Sensitive data protection?<br/>on by default}
  P -- on --> C1
  P -- off --> P1[Those parts are removed] --> E
  E -- yes --> F[Dialog shows exactly<br/>what would be sent]
  F -- cancel --> X[Nothing is sent]
  F -- send --> G[DuckDuckGo]
  E -- turned off in Settings --> G
  G --> H[Result panel]
```

### Capture Text

```mermaid
flowchart LR
  A[Press 6] --> B{Tesseract installed?}
  B -- no --> B1[Shows what to install]
  B -- yes --> C[Mark an area] --> D[Picture kept<br/>in memory only] --> E[Tesseract reads it] --> F[Result panel] --> G[Copy]
```

You can choose in Settings to keep the pictures on disk. That is off by default.

Python 3.11, PyQt6 and the Windows API. No keyboard hooks, no account, no telemetry. The layers,
threads and data flow are in [ARCHITECTURE.md](ARCHITECTURE.md).

## Quick start

Windows 10 or 11 and Python 3.11 or newer.

```powershell
git clone https://github.com/Soham-o/cursor_bite.git
cd cursor_bite
python -m venv venv
venv\Scripts\activate
pip install -r requirements-core.txt
python main.py
```

A **CB** icon appears near the clock; there is no window. Select some text, press `Ctrl+Alt+B`,
then `9` to hear it read. That already works without installing anything else.

For the other actions run `pip install -r requirements.txt` and add the engines you want:

```powershell
argospm update
argospm install translate-es_en            # Spanish to English; choose your own pair
ollama pull llama3.2                       # after installing Ollama from ollama.com
winget install UB-Mannheim.TesseractOCR
```

**Check Components** in the tray menu shows what is ready. [SETUP_GUIDE.md](SETUP_GUIDE.md) has each
step, and [HOW_TO_USE.md](HOW_TO_USE.md) explains every action.

## Configuration

Use the Settings window, or edit `config.json`. The main settings:

| Setting | Default | Meaning |
|---|---|---|
| `hotkey.main` | `Ctrl+Alt+B` | needs at least one of Ctrl, Alt, Shift, Win |
| `translation.default_target_language` | `en` | language code |
| `ai.model`, `ai.timeout_seconds` | `llama3.2`, `30` | any model you have pulled |
| `privacy.offline_mode` | `false` | blocks web search completely |
| `privacy.external_processing_warning` | `true` | ask before every web search |
| `privacy.clipboard_protection` | `true` | put back what you had copied |

## Testing

```powershell
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

427 tests: 423 run anywhere, 4 need a real Windows clipboard or hotkey. CI runs them all on Windows, with a
linter, type and security checks, and builds and starts the packaged app. A second workflow drives
the real program with real keystrokes through 11 checks and records the pictures on this page.

## Limitations

- Windows only.
- Text is read by sending `Ctrl+C` to the active program, so programs that do not allow copying, and
  windows running as administrator, give nothing. Keys pressed in the first half second after the
  hotkey can still go to that program.
- Capture Text reads English. Translation uses the first 5,000 characters; AI uses the first 6,000.
- An AI answer can be wrong, and small local models are wrong more often.
- Web search uses DuckDuckGo's public page, which sometimes refuses automated requests.
- Sensitive text is found by patterns. That catches common keys and card numbers, not everything.
- The copied selection can appear in Windows clipboard history if you have that turned on.
- The installer is not code-signed, so Windows shows a warning.

## Possible next steps

Other OCR languages, a signed installer, a compact list as an alternative to the round menu.

## More

[Architecture](ARCHITECTURE.md) · [Setup](SETUP_GUIDE.md) · [Usage](HOW_TO_USE.md) ·
[Troubleshooting](TROUBLESHOOTING.md) · [Security](SECURITY.md) · [Packaging](PACKAGING.md) ·
[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

MIT licence. Built by Soham Panda.
