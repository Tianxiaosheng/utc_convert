# UTC Convert

A small Python tool for converting between local datetimes and Unix timestamps in seconds, microseconds, and nanoseconds.

The project includes:

- `utc_converter.py`: conversion logic and timezone configuration loading.
- `utc_converter_ui.py`: Tkinter desktop UI.
- `timezones.json`: editable timezone list shown in the UI.
- `tests/`: unit tests for conversion and UI font selection helpers.

## Requirements

- Python 3.11+ is recommended.
- Tkinter is required for the desktop UI.
- Python's standard `zoneinfo` database must include the IANA timezones you configure.

On Linux, Chinese font rendering depends on the fonts visible to Tk. The UI includes fallback logic and a font debug mode for troubleshooting.

## Run the UI

```bash
python3 utc_converter_ui.py
```

To print the font choices used by Tk:

```bash
python3 utc_converter_ui.py --debug-fonts
```

Useful fields in the debug output:

- `requested_ui_family`: preferred UI font selected by the app.
- `requested_result_family`: preferred result text font selected by the app.
- `ui_font`, `result_font`: fonts Tk actually resolved.
- `visible_cjk_candidates`: CJK-like font families visible directly to Tk.

If `ui_font` or `result_font` resolves to `fixed`, Tk could not use the requested family and has fallen back to a bitmap font.

## Supported Input

Datetime input accepts:

- `YYYY-MM-DD HH:MM:SS`
- `YYYY-MM-DD HH:MM:SS.ffffff`
- `YYYY-MM-DDTHH:MM:SS`
- `YYYY-MM-DDTHH:MM:SS.ffffff`

Timestamp input supports:

- `s`: seconds
- `us`: microseconds
- `ns`: nanoseconds

Nanosecond timestamps preserve the nanosecond remainder separately because Python `datetime` stores microseconds.

## Timezone Configuration

Edit `timezones.json` to change the timezones shown in the UI:

```json
[
  {
    "label": "中国上海",
    "zone": "Asia/Shanghai"
  },
  {
    "label": "UTC+8",
    "zone": "+08:00"
  }
]
```

Each item must include:

- `label`: display text in the UI.
- `zone`: an IANA timezone such as `Asia/Shanghai`, or a fixed offset such as `+08:00`.

If `timezones.json` is missing, the app creates a default configuration.

## Run Tests

```bash
python3 -m unittest discover -s tests
```

Compile-check the scripts:

```bash
python3 -m py_compile utc_converter.py utc_converter_ui.py
```

## Notes

- Source and configuration files are UTF-8.
- The UI prefers CJK-capable fonts when available.
- On some Linux/Tk setups, fontconfig may see fonts that Tk cannot instantiate directly. The UI detects unusable `fixed` fallback fonts and switches to a smoother Tk-visible fallback where possible.
