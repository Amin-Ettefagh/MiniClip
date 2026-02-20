# Clipboard Studio

A polished clipboard history manager for desktop use. It keeps a searchable list of recent clipboard items, supports pinning, and allows export to TXT/CSV.

## Highlights
- Live clipboard monitoring with de-duplication
- Search and filter
- Pin/unpin important items
- Export history to TXT or CSV
- Optional persistent history on disk

## Requirements
- Python 3.10+
- Tkinter (included with standard Python on Windows)

## Install
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run
```
python src/clipboard_studio/app.py
```

## Configuration
Copy `config.example.json` to `config.json` and edit if needed.

## Data
Clipboard history is stored at `data/history.json` (gitignored).

## Roadmap
- Global hotkeys and tray icon
- Encrypted history vault
- Tags and favorites
- Multi-device sync
