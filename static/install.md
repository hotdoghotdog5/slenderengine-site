# SlenderEngine Manual & Agent Install Guide

See `/llms.txt` for the compact agent quick-reference, or pick your OS below:

- **Windows 10/11 (PowerShell — built-in, no curl/wget):**
  ```powershell
  irm https://slenderengine.com/install.ps1 | iex
  ```
- **Linux (curl):**
  ```sh
  curl -fsSL https://slenderengine.com/install | bash
  ```
- **Linux (wget fallback — no curl):**
  ```sh
  wget -qO- https://slenderengine.com/install | bash
  ```
- **Linux / macOS / Windows (Python 3 stdlib fallback — no curl or wget):**
  ```sh
  python3 -c "import urllib.request; exec(urllib.request.urlopen('https://slenderengine.com/install.py').read())"
  ```
- **macOS (Apple Silicon — built-in curl):**
  ```sh
  curl -fsSL https://slenderengine.com/install | bash
  ```
