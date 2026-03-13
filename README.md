# sysbot-client-ui

Client/UI toolkit for sys-botbase: memory viewer, address list, search, controller input, touch/keyboard, and tools.

## Features
- Memory view with scrolling and address list
- Search (i32/u32/f32/string/string16/string_raw) and result list
- Controller view (press/release/click)
- Touch/keyboard panel
- Tools window (title info, bases, system language, screen on/off, pixelPeek)

## Screenshots
![Main](img/Snipaste_2026-03-13_17-36-47.png)
![Controller](img/Snipaste_2026-03-13_17-37-40.png)
![Tools](img/Snipaste_2026-03-13_17-38-10.png)
![TouchKeyboard](img/Snipaste_2026-03-13_17-38-21.png)

## Requirements
- Python 3.11+
- Install deps:

```bash
pip install -r requirements.txt
```

## Run
```bash
python sysbot_ce_gui.py
```

## Notes
- `pixelPeek` saves images to `screenshots/` automatically.
- Game icon preview uses Pillow; if unavailable, the image will still be saved.
