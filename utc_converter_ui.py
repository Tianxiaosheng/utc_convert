from __future__ import annotations

import argparse
import shutil
import subprocess
import tkinter as tk
from datetime import datetime
from tkinter import font, messagebox, ttk

from utc_converter import datetime_to_timestamps, load_timezones, timestamp_to_datetimes


CJK_UI_FONT_CANDIDATES = (
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "PingFang SC",
    "Hiragino Sans GB",
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    "Noto Sans CJK JP",
    "WenQuanYi Micro Hei",
    "Droid Sans Fallback",
    "AR PL UMing CN",
)

CJK_MONO_FONT_CANDIDATES = (
    "Noto Sans Mono CJK SC",
    "Noto Sans Mono CJK TC",
    "Noto Sans Mono CJK JP",
    "Sarasa Mono SC",
    "Microsoft YaHei Mono",
    "Droid Sans Fallback",
)

SMOOTH_TK_FALLBACK_CANDIDATES = (
    "Noto Sans",
    "DejaVu Sans",
    "Liberation Sans",
    "Nimbus Sans",
    "Nimbus Sans L",
    "Arial",
)

UNUSABLE_TK_FALLBACK_FAMILIES = {"fixed"}


def choose_font_family(available_families: set[str], candidates: list[str] | tuple[str, ...], fallback: str) -> str:
    normalized_available = {family.casefold(): family for family in available_families}
    for candidate in candidates:
        available_family = normalized_available.get(candidate.casefold())
        if available_family:
            return available_family
    return fallback


def choose_installed_font_family(
    available_families: set[str],
    candidates: list[str] | tuple[str, ...],
    fallback: str,
) -> str:
    tk_family = choose_font_family(available_families, candidates, "")
    if tk_family:
        return tk_family

    if shutil.which("fc-match"):
        for candidate in candidates:
            try:
                result = subprocess.run(
                    ["fc-match", "--format=%{family}\n", candidate],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            matched_families = [family.strip() for family in result.stdout.split(",")]
            if any(family.casefold() == candidate.casefold() for family in matched_families):
                return candidate

    return fallback


def is_usable_tk_font_family(actual_family: str) -> bool:
    return actual_family.strip().casefold() not in UNUSABLE_TK_FALLBACK_FAMILIES


def choose_renderable_font_family(
    requested_family: str,
    available_families: set[str],
    fallback: str,
    resolve_family,
) -> str:
    if requested_family and is_usable_tk_font_family(resolve_family(requested_family)):
        return requested_family

    smooth_fallback = choose_font_family(available_families, SMOOTH_TK_FALLBACK_CANDIDATES, fallback)
    if smooth_fallback and is_usable_tk_font_family(resolve_family(smooth_fallback)):
        return smooth_fallback

    if fallback and is_usable_tk_font_family(resolve_family(fallback)):
        return fallback

    return ""


def configure_named_font(name: str, family: str, size: int) -> None:
    try:
        font.nametofont(name).configure(family=family, size=size)
    except tk.TclError:
        pass


class UtcConverterApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("UTC 时间转换工具")
        self.geometry("760x560")
        self.minsize(680, 520)

        self.timezones: list[dict[str, str]] = []
        self.timezone_labels: list[str] = []
        self.timezone_by_label: dict[str, str] = {}

        self.datetime_input = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"))
        self.source_timezone = tk.StringVar()
        self.timestamp_input = tk.StringVar(value="0")
        self.timestamp_unit = tk.StringVar(value="s")
        self.target_timezone = tk.StringVar()

        self._build_style()
        self._build_layout()
        self.reload_timezones()
        self.debug_fonts = {
            "available_count": len(font.families(self)),
            "requested_ui_family": self.ui_family,
            "requested_result_family": self.result_family,
            "ui_font": self.ui_font.actual(),
            "heading_font": self.heading_font.actual(),
            "result_font": self.result_font.actual(),
            "TkDefaultFont": font.nametofont("TkDefaultFont").actual(),
            "TkTextFont": font.nametofont("TkTextFont").actual(),
            "TkFixedFont": font.nametofont("TkFixedFont").actual(),
            "visible_cjk_candidates": sorted(
                family for family in font.families(self)
                if "cjk" in family.casefold() or "droid" in family.casefold() or "uming" in family.casefold()
            ),
        }

    def _build_style(self) -> None:
        available_families = set(font.families(self))
        default_family = font.nametofont("TkDefaultFont").actual("family")
        ui_family = choose_installed_font_family(available_families, CJK_UI_FONT_CANDIDATES, default_family)
        mono_family = choose_installed_font_family(available_families, CJK_MONO_FONT_CANDIDATES, ui_family)

        def resolve_family(family_name: str) -> str:
            return font.Font(self, family=family_name, size=14).actual("family")

        ui_family = choose_renderable_font_family(ui_family, available_families, default_family, resolve_family)
        mono_family = choose_renderable_font_family(mono_family, available_families, ui_family, resolve_family)
        self.ui_family = ui_family
        self.result_family = mono_family

        self.ui_font = font.Font(self, family=ui_family, size=14)
        self.heading_font = font.Font(self, family=ui_family, size=15, weight="bold")
        self.result_font = font.Font(self, family=mono_family, size=14)

        for name in (
            "TkDefaultFont",
            "TkTextFont",
            "TkMenuFont",
            "TkHeadingFont",
            "TkCaptionFont",
            "TkSmallCaptionFont",
            "TkIconFont",
            "TkTooltipFont",
        ):
            configure_named_font(name, ui_family, 14)
        configure_named_font("TkFixedFont", mono_family, 14)
        self.option_add("*Font", self.ui_font)

        style = ttk.Style(self)
        style.configure(".", font=self.ui_font)
        style.configure("TFrame", padding=0)
        style.configure("Section.TLabelframe", padding=12)
        style.configure("Section.TLabelframe.Label", font=self.heading_font)
        style.configure("TButton", font=self.ui_font, padding=(10, 5))
        style.configure("TLabel", font=self.ui_font)
        style.configure("TRadiobutton", font=self.ui_font)
        style.configure("TEntry", font=self.ui_font)
        style.configure("TCombobox", font=self.ui_font)

    def _build_layout(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill=tk.BOTH, expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        root.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(root)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(toolbar, text="重新加载时区配置", command=self.reload_timezones).pack(side=tk.LEFT)
        ttk.Label(toolbar, text="配置文件: timezones.json").pack(side=tk.LEFT, padx=(12, 0))

        self._build_datetime_to_timestamp(root)
        self._build_timestamp_to_datetime(root)

    def _build_datetime_to_timestamp(self, parent: ttk.Frame) -> None:
        section = ttk.LabelFrame(parent, text="时间 -> 秒 / 微秒 / 纳秒", style="Section.TLabelframe")
        section.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        section.columnconfigure(1, weight=1)

        ttk.Label(section, text="输入时间").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(section, textvariable=self.datetime_input, font=self.ui_font).grid(
            row=0, column=1, sticky="ew", pady=4
        )

        ttk.Label(section, text="输入时区").grid(row=1, column=0, sticky="w", pady=4)
        self.source_timezone_combo = ttk.Combobox(
            section,
            textvariable=self.source_timezone,
            state="readonly",
            font=self.ui_font,
        )
        self.source_timezone_combo.grid(row=1, column=1, sticky="ew", pady=4)
        self.source_timezone_combo.bind("<<ComboboxSelected>>", lambda _event: self._clear_text(self.timestamp_result))

        ttk.Button(section, text="转换为时间戳", command=self.convert_datetime_to_timestamp).grid(
            row=2, column=0, columnspan=2, sticky="e", pady=(8, 4)
        )

        self.timestamp_result = tk.Text(section, height=6, wrap="none", font=self.result_font)
        self.timestamp_result.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        section.rowconfigure(3, weight=1)

    def _build_timestamp_to_datetime(self, parent: ttk.Frame) -> None:
        section = ttk.LabelFrame(parent, text="秒 / 微秒 / 纳秒 -> UTC / 时区时间", style="Section.TLabelframe")
        section.grid(row=2, column=0, sticky="nsew")
        section.columnconfigure(1, weight=1)

        ttk.Label(section, text="时间戳").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(section, textvariable=self.timestamp_input, font=self.ui_font).grid(
            row=0, column=1, sticky="ew", pady=4
        )

        ttk.Label(section, text="单位").grid(row=1, column=0, sticky="w", pady=4)
        unit_frame = ttk.Frame(section)
        unit_frame.grid(row=1, column=1, sticky="w", pady=4)
        for text, value in (("秒 s", "s"), ("微秒 us", "us"), ("纳秒 ns", "ns")):
            ttk.Radiobutton(
                unit_frame,
                text=text,
                value=value,
                variable=self.timestamp_unit,
                command=lambda: self._clear_text(self.datetime_result),
            ).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(section, text="目标时区").grid(row=2, column=0, sticky="w", pady=4)
        self.target_timezone_combo = ttk.Combobox(
            section,
            textvariable=self.target_timezone,
            state="readonly",
            font=self.ui_font,
        )
        self.target_timezone_combo.grid(row=2, column=1, sticky="ew", pady=4)
        self.target_timezone_combo.bind("<<ComboboxSelected>>", lambda _event: self._clear_text(self.datetime_result))

        ttk.Button(section, text="转换为时间", command=self.convert_timestamp_to_datetime).grid(
            row=3, column=0, columnspan=2, sticky="e", pady=(8, 4)
        )

        self.datetime_result = tk.Text(section, height=7, wrap="none", font=self.result_font)
        self.datetime_result.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        section.rowconfigure(4, weight=1)

    def reload_timezones(self) -> None:
        try:
            self.timezones = load_timezones()
        except Exception as exc:
            messagebox.showerror("时区配置错误", str(exc))
            return

        self.timezone_labels = [f'{item["label"]} ({item["zone"]})' for item in self.timezones]
        self.timezone_by_label = {
            f'{item["label"]} ({item["zone"]})': item["zone"]
            for item in self.timezones
        }

        for combo in (self.source_timezone_combo, self.target_timezone_combo):
            combo.configure(values=self.timezone_labels)

        if self.timezone_labels:
            if self.source_timezone.get() not in self.timezone_by_label:
                self.source_timezone.set(self.timezone_labels[0])
            if self.target_timezone.get() not in self.timezone_by_label:
                self.target_timezone.set(self.timezone_labels[0])

    def convert_datetime_to_timestamp(self) -> None:
        try:
            selected_zone = self._selected_zone(self.source_timezone.get())
            result = datetime_to_timestamps(
                self.datetime_input.get(),
                selected_zone,
            )
        except Exception as exc:
            messagebox.showerror("转换失败", str(exc))
            return

        output = (
            f"输入时区: {selected_zone}\n"
            f"UTC 时间: {result.utc_text}\n"
            f"秒:     {result.seconds}\n"
            f"微秒:   {result.microseconds}\n"
            f"纳秒:   {result.nanoseconds}\n"
        )
        self._replace_text(self.timestamp_result, output)

    def convert_timestamp_to_datetime(self) -> None:
        try:
            selected_zone = self._selected_zone(self.target_timezone.get())
            result = timestamp_to_datetimes(
                self.timestamp_input.get(),
                self.timestamp_unit.get(),
                selected_zone,
            )
        except Exception as exc:
            messagebox.showerror("转换失败", str(exc))
            return

        output = (
            f"目标时区:      {selected_zone}\n"
            f"UTC 时间:      {result.utc_text}\n"
            f"目标时区时间: {result.local_text}\n"
            f"整秒部分:      {result.parts.seconds}\n"
            f"微秒部分:      {result.parts.microseconds}\n"
            f"纳秒余数:      {result.nanosecond_remainder}\n"
        )
        self._replace_text(self.datetime_result, output)

    def _selected_zone(self, label: str) -> str:
        if label in self.timezone_by_label:
            return self.timezone_by_label[label]
        if label.endswith(")") and "(" in label:
            return label.rsplit("(", 1)[1][:-1].strip()
        return label

    def _replace_text(self, widget: tk.Text, text: str) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", text)
        widget.configure(state=tk.DISABLED)

    def _clear_text(self, widget: tk.Text) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.configure(state=tk.DISABLED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UTC 时间转换工具")
    parser.add_argument("--debug-fonts", action="store_true", help="打印 Tk 实际使用的字体信息")
    args = parser.parse_args()

    app = UtcConverterApp()
    if args.debug_fonts:
        for name, value in app.debug_fonts.items():
            print(f"{name}: {value}")
    app.mainloop()
