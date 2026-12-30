# Security and privacy

## Reporting a problem

Use **Report a vulnerability** on the repository's Security tab if it is offered. Otherwise open an
issue that says only that you have found one. Do not post real keys or personal data. Fixes go into
the latest version on `main`.

## What leaves your computer

Only Search Web, and only after you agree. The dialog shows the text that would be sent. If it contains
detected secrets, the search is blocked; with "Sensitive data protection" turned off, those parts are
removed instead. Offline Mode blocks every search. Installing engines, language packs and models downloads
files; using them does not. There is no telemetry and no update check.

## What the app can see

- The selected text, when you press the hotkey. It is read by sending `Ctrl+C`, and your clipboard is
  restored, including pictures and files.
- The part of the screen you drag over in Capture Text.
- It does not watch the keyboard, the clipboard or the screen at any other time.

## Sensitive text

`infrastructure/privacy/detector.py` looks for private keys, provider keys and tokens (OpenAI,
Anthropic, AWS, Google, GitHub, Slack, Stripe and others), bearer tokens, `password=` pairs, card
numbers with a valid checksum, email addresses and private network addresses.

Patterns miss things: a password written as a normal word, names, addresses, health details. Read the
preview before you agree. Local actions are never blocked, since the text does not leave.

## Stored on disk

| Where | What |
|---|---|
| `config.json` | your settings |
| `%USERPROFILE%\.cursor_bite\cursor_bite.log` | action names, times and error types |
| `%USERPROFILE%\.cursor_bite\captures` | screenshots, only if you turn that on |

## Known limits

- With Windows clipboard history on, the copied selection can appear there.
- Any program running as you can talk to Ollama on `localhost:11434`. That is how Ollama works.
- Language packs and models are third-party files. Install them from their official sources.
- The packaged app is not code-signed.

CI runs `bandit` and `pip-audit` on every pull request.
