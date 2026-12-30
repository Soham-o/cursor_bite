# Architecture

## Overview

```mermaid
flowchart TB
  subgraph ui[ui/ - PyQt6]
    RM[Radial menu] & RW[Result panel] & RS[Region selector] & CD[Consent dialog] & SW[Settings, Privacy,<br/>Components, tray]
  end
  subgraph app[app/]
    AP[application.py<br/>startup and shutdown] --> CT[controller.py<br/>one session at a time] --> PL[pipeline.py<br/>prepare, execute]
  end
  subgraph domain[domain/ - no outside imports]
    IF[Interfaces and data]
  end
  subgraph infra[infrastructure/]
    OS[os: hotkey, clipboard, selection, foreground]
    PG[privacy: detector, policies, gateway]
    TR[translation: Argos] & AI[ai: Ollama] & OC[ocr: Tesseract] & SE[search: DuckDuckGo] & TT[tts: Windows voices]
  end
  CT --> ui
  PL --> PG
  PL --> IF
  infra -. implements .-> IF
  AP --> OS
```

`domain/` imports nothing from the other folders. `app/` talks to engines only through the
interfaces there, so an engine can be replaced or faked in a test.

## One action, step by step

```mermaid
sequenceDiagram
  actor U as You
  participant H as Hotkey listener
  participant C as Controller (UI thread)
  participant W as Worker thread
  participant G as Privacy gateway
  participant E as Engine
  U->>H: Ctrl+Alt+B
  H->>C: open the menu at the cursor
  C-)W: read the selection
  W->>W: save clipboard, Ctrl+C, read, restore
  W-->>C: text
  C->>C: give the menu the keyboard
  U->>C: pick an action
  C->>W: prepare()
  W->>G: text, does it leave the computer?
  G-->>C: allow, ask, or block
  opt ask
    C->>U: show exactly what would be sent
    U-->>C: send or cancel
  end
  C->>W: execute()
  W->>E: run
  E-->>C: answer, piece by piece for AI
  C->>U: result panel
```

`prepare()` and `execute()` are separate so that the question can be asked between them. If you
decline, the engine was never called.

## Data flow and what is kept

```mermaid
flowchart LR
  S[Selection] --> MEM[Memory only]
  P[Screen area] --> MEM
  MEM --> D[Detector: keys, tokens, cards, emails, addresses]
  D --> LOC[Local engines] --> OUT[Result panel]
  D -- secrets found --> STOP[Blocked by default]
  D -- nothing found, and only if you agree --> DDG[DuckDuckGo] --> OUT
  OUT -- when you press Copy --> CB[Clipboard]
  LOG[Log file] --- N[action names, times,<br/>error types: never your text]
```

A captured picture is written to disk only if "Keep captured screenshots" is on. Translations are
cached in memory and disappear when the app closes.

## Threads

- The UI thread does all drawing and all Windows focus calls. Nothing slow runs there.
- `utils/threading.run_async` runs selection capture, engines and checks on worker threads and
  returns the result to the UI thread through a Qt signal.
- Read Aloud has a thread of its own, because Windows speech objects belong to one thread.
- Every session has a number. A new session, `Esc` or closing the panel raises it, and answers that
  carry an old number are dropped. For AI this also closes the connection, so the model stops.

## Decisions worth knowing

| Decision | Reason |
|---|---|
| `RegisterHotKey`, not a keyboard hook | A hook would see every key you press |
| The clipboard is saved in all copyable formats | Restoring only text destroyed copied pictures and files |
| The menu takes the keyboard back after the capture | Copying needs your window in front. Otherwise `3` was typed into the document |
| The menu and panel are drawn once after startup | The first drawing loads fonts and could freeze for seconds |
| Sentences are split by our own rule | The model inside Argos packs is a pickle file that current PyTorch refuses to load |
| Web search is limited to DuckDuckGo | The library's default also asks other search engines |
| Engines load on first use | Startup needs no network, and a missing engine disables one action |

## Integrations

| Engine | How it is called | When it is missing |
|---|---|---|
| Argos Translate | Python library. The language is recognised by script, then letters, then `langdetect` | names the pack to install |
| Ollama | HTTP on `localhost:11434`, streamed | says it is not running, or which model to pull |
| Tesseract | `pytesseract`, on a picture scaled for the monitor | names the installer |
| DuckDuckGo | `ddgs`, then its HTML page | reports a refusal, does not retry for ever |
| Windows voices | SAPI 5 through COM | says no voice was found |
