"""Generate MapleStory damage-number PNGs from the client's Effect WZ assets."""

from __future__ import annotations

import json
import math
import random
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk


ASSET_PATH = Path(__file__).with_name("assets") / "damage_numbers"
ADVANCES = (24, 20, 22, 22, 24, 23, 24, 22, 24, 24)
PADDING = 8
FADE_TIME_MS = 500
ANIMATION_LIFETIME_MS = 750
ANIMATION_STEP_MS = 16
MOVEMENT_PER_TICK = 0.25
GAME_TICK_MS = 8


class DamageNumberGenerator(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("MapleStory Damage Number Generator")
        self.geometry("1000x820")
        self.minsize(880, 620)
        self.configure(bg="#101722")
        self.protocol("WM_DELETE_WINDOW", self._close)

        self.damage = tk.StringVar(value="123456")
        self.damage_max = tk.StringVar(value="")
        self.critical_rate = tk.IntVar(value=50)
        self.crit_damage_percent = tk.StringVar(value="100")
        self.damage_count = tk.StringVar(value="1")
        self.hit_delays = tk.StringVar(value="0")
        self.custom1_pair_input = tk.StringVar(value="26")
        self.custom1_normal_step_input = tk.StringVar(value="23")
        self.custom1_critical_step_input = tk.StringVar(value="30")
        self.settings_path = Path(__file__).with_name("generator_settings.json")
        self.custom1_settings_path = Path(__file__).with_name("custom1_settings.json")
        self.custom1_pair_separation_px = 26
        self.custom1_normal_step_px = 23
        self.custom1_critical_step_px = 30
        self.current_critical_flags: list[bool] = []
        self.clicked_damage_images: list[tuple[Image.Image, int, int, float]] = []
        self.clicked_animation_groups: dict[int, dict[str, object]] = {}
        self.next_click_animation_id = 0
        self.canvas_instruction_item: int | None = None
        try:
            saved_settings = json.loads(self.custom1_settings_path.read_text(encoding="utf-8"))
            saved_separation = saved_settings.get("normal_above_critical_px")
            if isinstance(saved_separation, int) and 0 <= saved_separation <= 200:
                self.custom1_pair_separation_px = saved_separation
                self.custom1_pair_input.set(str(saved_separation))
            saved_normal_step = saved_settings.get("normal_normal_distance_px")
            if isinstance(saved_normal_step, int) and 0 <= saved_normal_step <= 200:
                self.custom1_normal_step_px = saved_normal_step
                self.custom1_normal_step_input.set(str(saved_normal_step))
            saved_critical_step = saved_settings.get("critical_critical_distance_px")
            if isinstance(saved_critical_step, int) and 0 <= saved_critical_step <= 200:
                self.custom1_critical_step_px = saved_critical_step
                self.custom1_critical_step_input.set(str(saved_critical_step))
        except (OSError, ValueError, AttributeError):
            pass
        self._load_settings()
        self.calibration_normal_photo: ImageTk.PhotoImage | None = None
        self.calibration_critical_photo: ImageTk.PhotoImage | None = None
        self.calibration_normal_photo_source: Image.Image | None = None
        self.calibration_critical_photo_source: Image.Image | None = None
        self.calibration_normal_image: Image.Image | None = None
        self.calibration_critical_image: Image.Image | None = None
        self.calibration_normal_center_x = 0.0
        self.calibration_critical_center_x = 0.0
        self.calibration_normal_center_y = 0.0
        self.calibration_critical_center_y = 0.0
        self.position_canvases: dict[str, tk.Canvas] = {}
        self._position_canvas_widths: dict[str, int] = {}
        self.damage_asset_cache: dict[str, dict[str, tuple[Image.Image, tuple[int, int]]]] = {}
        self.preview_image: Image.Image | None = None
        self.preview_photo: ImageTk.PhotoImage | None = None
        self.animation_canvas_item: int | None = None
        self.animation_message_item: int | None = None
        self.replay_button: ttk.Button | None = None
        self.frame_preview_photos: list[ImageTk.PhotoImage] = []
        self.frame_arrival_order: list[int] = []
        self.frame_hit_delays: list[int] = []
        self.frame_index = 0
        self.debug_preview_photos: list[ImageTk.PhotoImage] = []
        self.animation_frames: list[Image.Image] = []
        self.animation_durations: list[int] = []
        self.animation_index = 0
        self.animation_after_id: str | None = None

        self._build()
        self.after(100, self._load_initial_position_previews)

    def _build(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#101722")
        style.configure("TLabel", background="#101722", foreground="#e8eef7")
        style.configure("TButton", padding=(12, 8))
        style.configure("TRadiobutton", background="#101722", foreground="#e8eef7")

        scroll_host = ttk.Frame(self)
        horizontal_scrollbar = ttk.Scrollbar(self, orient="horizontal")
        horizontal_scrollbar.pack(side="bottom", fill="x")
        scroll_host.pack(fill="both", expand=True)
        self.page_canvas = tk.Canvas(scroll_host, bg="#101722", highlightthickness=0)
        vertical_scrollbar = ttk.Scrollbar(scroll_host, orient="vertical", command=self.page_canvas.yview)
        horizontal_scrollbar.configure(command=self.page_canvas.xview)
        self.page_canvas.configure(yscrollcommand=vertical_scrollbar.set,
                                   xscrollcommand=horizontal_scrollbar.set)
        horizontal_scrollbar.pack(side="bottom", fill="x")
        vertical_scrollbar.pack(side="right", fill="y")
        self.page_canvas.pack(side="left", fill="both", expand=True)
        self.content_frame = ttk.Frame(self.page_canvas)
        self.content_window = self.page_canvas.create_window(
            (0, 0), window=self.content_frame, anchor="nw")
        self.content_frame.bind("<Configure>", self._update_scroll_region)
        self.page_canvas.bind("<Configure>", self._resize_scroll_content)
        self.page_canvas.bind_all("<MouseWheel>", self._scroll_vertical)
        self.page_canvas.bind_all("<Shift-MouseWheel>", self._scroll_horizontal)

        ttk.Label(self.content_frame, text="DAMAGE NUMBER GENERATOR",
                  font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=18, pady=(16, 10))

        visuals = ttk.Frame(self.content_frame)
        visuals.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        self.preview_tabs = ttk.Notebook(visuals, width=500, height=380)
        self.preview_tabs.pack(side="left", fill="both", expand=True)
        animation_panel = ttk.Frame(self.preview_tabs)
        debug_panel = ttk.Frame(self.preview_tabs)
        frames_panel = ttk.Frame(self.preview_tabs)
        self.preview_tabs.add(animation_panel, text="Animation")
        self.preview_tabs.add(debug_panel, text="Debug")
        self.preview_tabs.add(frames_panel, text="Frames")

        compact_style = ttk.Style(self)
        compact_style.configure("Compact.TButton", padding=(6, 3))
        animation_toolbar = ttk.Frame(animation_panel)
        animation_toolbar.pack(fill="x", padx=6, pady=4)
        self.customize_expanded = False
        self.customize_toggle = ttk.Button(
            animation_toolbar, text="\u2699 Customize", style="Compact.TButton",
            command=self._toggle_customization)
        self.customize_toggle.pack(side="left")
        self.customize_content = ttk.Frame(animation_panel)
        self.customize_tabs = ttk.Notebook(self.customize_content)
        self.customize_tabs.pack(fill="x", expand=True)
        numbers_tab = ttk.Frame(self.customize_tabs)
        positions_tab = ttk.Frame(self.customize_tabs)
        self.customize_tabs.add(numbers_tab, text="Numbers")
        self.customize_tabs.add(positions_tab, text="Positions")

        self.preview = tk.Canvas(animation_panel, width=500, height=380,
                                 bg="#0f1823", highlightthickness=0, cursor="crosshair")
        self.preview.pack(fill="both", expand=True)
        self._draw_canvas_grid(self.preview)
        self.preview.create_text(250, 115, text="Each click creates the selected number of damage animations at the cursor.",
                                fill="#9aabc0", tags="animation_placeholder")
        self.canvas_instruction_item = self.preview.create_text(
            250, 18, text="Click anywhere on the canvas", fill="#9aabc0",
            font=("Segoe UI", 9, "bold"), tags="canvas_instruction")
        self.preview.bind("<Button-1>", self._spawn_damage_at)
        self.preview.bind("<Configure>", self._center_canvas_instruction)

        controls = ttk.Frame(numbers_tab)
        controls.pack(fill="x", padx=6, pady=4)
        ttk.Label(controls, text="Damage range").grid(row=0, column=0, sticky="w", padx=(0, 10))
        damage_range_inputs = ttk.Frame(controls)
        damage_range_inputs.grid(row=0, column=1, columnspan=5, sticky="w")
        entry = ttk.Entry(damage_range_inputs, textvariable=self.damage, width=14, justify="right")
        entry.pack(side="left")
        ttk.Label(damage_range_inputs, text="-").pack(side="left", padx=2)
        max_entry = ttk.Entry(damage_range_inputs, textvariable=self.damage_max, width=14)
        max_entry.pack(side="left")
        ttk.Label(damage_range_inputs, text="leave empty if you don't want damage range").pack(
            side="left", padx=(10, 0))

        ttk.Label(controls, text="Crit rate").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=(4, 0))
        crit_rate_scale = tk.Scale(
            controls, from_=0, to=100, resolution=1, tickinterval=0,
            orient="horizontal", variable=self.critical_rate, length=260,
            showvalue=True, bg="#101722", fg="#e8eef7", troughcolor="#34465c",
            activebackground="#62b8ff", highlightthickness=0,
        )
        crit_rate_scale.grid(row=1, column=1, columnspan=2, sticky="w", pady=(1, 0))
        rate_presets = ttk.Frame(controls)
        rate_presets.grid(row=2, column=1, columnspan=2, sticky="w", pady=(0, 2))
        for value in (25, 30, 75):
            ttk.Button(rate_presets, text=f"{value}%", width=5, style="Compact.TButton",
                       command=lambda rate=value: self.critical_rate.set(rate)).pack(side="left", padx=(0, 5))
        controls.columnconfigure(1, weight=1)
        ttk.Label(controls, text="Crit damage %").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=(3, 0))
        crit_damage_field = ttk.Frame(controls)
        crit_damage_field.grid(row=3, column=1, sticky="w", pady=(3, 0))
        crit_damage_entry = ttk.Spinbox(crit_damage_field, from_=0, to=1000, increment=1, width=7,
                                        textvariable=self.crit_damage_percent)
        crit_damage_entry.pack(side="left")
        ttk.Label(crit_damage_field, text="100% = unchanged damage").pack(side="left", padx=(4, 0))

        ttk.Label(controls, text="Damage numbers").grid(row=4, column=0, sticky="w", padx=(0, 8), pady=(3, 0))
        damage_count_input = ttk.Spinbox(controls, from_=1, to=10, width=5,
                                         textvariable=self.damage_count)
        damage_count_input.grid(row=4, column=1, sticky="w", pady=(3, 0))

        ttk.Label(controls, text="Hit delays (ms)").grid(row=5, column=0, sticky="w", padx=(0, 8), pady=(3, 0))
        hit_delays_field = ttk.Frame(controls)
        hit_delays_field.grid(row=5, column=1, sticky="w", pady=(3, 0))
        hit_delays_input = ttk.Entry(hit_delays_field, textvariable=self.hit_delays, width=22)
        hit_delays_input.pack(side="left")
        ttk.Label(hit_delays_field, text="per hit (ms)").pack(side="left", padx=(4, 0))
        ttk.Label(hit_delays_field,
                  text="One value = interval; a list = attack-start delays. Preview/APNG; final hit max 30000 ms.",
                  wraplength=360, justify="left").pack(anchor="w", pady=(1, 0))

        position_section = ttk.Frame(positions_tab)
        position_section.pack(fill="x", padx=6, pady=4)
        position_specs = (
            ("Normal / Normal (px)", "normal_normal", self.custom1_normal_step_input),
            ("Critical / Critical (px)", "critical_critical", self.custom1_critical_step_input),
            ("Normal / Critical (px)", "normal_critical", self.custom1_pair_input),
        )
        for column, (label, key, variable) in enumerate(position_specs):
            position_section.columnconfigure(column, weight=1, uniform="position_preview")
            cell = ttk.LabelFrame(position_section, text=label)
            cell.grid(row=0, column=column, sticky="nsew", padx=3, pady=2)
            position_input = ttk.Spinbox(cell, from_=0, to=200, increment=1,
                                         width=8, textvariable=variable)
            position_input.pack(anchor="w", padx=5, pady=(4, 2))
            position_input.bind("<Return>", lambda _event: self.apply_position_settings())
            canvas = tk.Canvas(cell, width=190, height=82,
                               bg="#0f1823", highlightthickness=0)
            canvas.pack(fill="x", expand=True, padx=3, pady=(0, 4))
            canvas.create_text(95, 41, text="Loading preview...", fill="#9aabc0")
            self.position_canvases[key] = canvas
            canvas.bind("<Configure>", lambda event, name=key: self._resize_position_canvas(name, event))

        position_buttons = ttk.Frame(position_section)
        position_buttons.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 2))
        ttk.Button(position_buttons, text="APPLY", style="Compact.TButton", command=self.apply_position_settings).pack(side="left")
        ttk.Button(position_buttons, text="RESTORE POSITION DEFAULTS", style="Compact.TButton",
                   command=self.restore_position_defaults).pack(side="left", padx=(6, 0))

        self.debug_canvas = tk.Canvas(debug_panel, width=500, height=380,
                                      bg="#0f1823", highlightthickness=0)
        self.debug_canvas.pack(fill="both", expand=True)
        self._draw_canvas_grid(self.debug_canvas)
        self.debug_canvas.bind("<Configure>", lambda _event: self._draw_canvas_grid(self.debug_canvas))
        self.debug_canvas.create_text(250, 115, text="Click Animation canvas to inspect the latest hit group", fill="#9aabc0")
        frames_toolbar = ttk.Frame(frames_panel)
        frames_toolbar.pack(fill="x", padx=8, pady=6)
        self.frame_previous_button = ttk.Button(frames_toolbar, text="â—€ PREVIOUS",
                                                command=lambda: self._step_appearance_frame(-1))
        self.frame_previous_button.pack(side="left")
        self.frame_counter = ttk.Label(frames_toolbar, text="Click Animation canvas to create hit frames")
        self.frame_counter.pack(side="left", padx=12)
        self.frame_next_button = ttk.Button(frames_toolbar, text="NEXT â–¶",
                                            command=lambda: self._step_appearance_frame(1))
        self.frame_next_button.pack(side="left")
        self.frame_canvas = tk.Canvas(frames_panel, width=500, height=380,
                                      bg="#0f1823", highlightthickness=0)
        self.frame_canvas.pack(fill="both", expand=True)
        self._draw_canvas_grid(self.frame_canvas)
        self.frame_canvas.bind("<Configure>", lambda _event: self._draw_canvas_grid(self.frame_canvas))
        self.frame_canvas.create_text(250, 115, text="Click Animation canvas to inspect hit arrivals", fill="#9aabc0")

        self.status = ttk.Label(self.content_frame, text="Transparent PNG â€¢ original WZ pixel scale (1:1)")
        self.status.pack(anchor="w", padx=18, pady=(0, 12))

        for variable, panel in (
            (self.custom1_normal_step_input, "normal_normal"),
            (self.custom1_critical_step_input, "critical_critical"),
            (self.custom1_pair_input, "normal_critical"),
        ):
            variable.trace_add(
                "write", lambda *_args, current_panel=panel: self._refresh_calibration_canvas(current_panel))

    def _toggle_customization(self) -> None:
        if self.customize_expanded:
            self.customize_content.place_forget()
            self.customize_expanded = False
            self.customize_toggle.configure(text="\u2699 Customize")
            return
        self.customize_expanded = True
        self._place_customize_overlay()
        self.customize_toggle.configure(text="\u2699 Customize  \u25be")
        self.after_idle(self._refresh_calibration_canvas)

    def _update_scroll_region(self, _event: tk.Event | None = None) -> None:
        self.page_canvas.configure(scrollregion=self.page_canvas.bbox("all"))

    def _resize_scroll_content(self, event: tk.Event) -> None:
        content_width = max(event.width, self.content_frame.winfo_reqwidth())
        self.page_canvas.itemconfigure(self.content_window, width=content_width)
        self.page_canvas.configure(scrollregion=self.page_canvas.bbox("all"))

    def _load_initial_position_previews(self) -> None:
        sample = "123456"
        try:
            self.calibration_normal_image = self._render(sample, False)
            self.calibration_normal_center_x = self._last_render_center_x
            self.calibration_normal_center_y = self._last_render_center_y
            self.calibration_critical_image = self._render(sample, True)
            self.calibration_critical_center_x = self._last_render_center_x
            self.calibration_critical_center_y = self._last_render_center_y
            self._refresh_calibration_canvas()
        except Exception as exc:
            self.status.configure(text=f"Could not load Normal/Critical previews: {exc}")

    def _resize_position_canvas(self, panel: str, event: tk.Event) -> None:
        width = max(180, event.width)
        if self._position_canvas_widths.get(panel) == width:
            return
        self._position_canvas_widths[panel] = width
        if self.calibration_normal_image is not None and self.calibration_critical_image is not None:
            self.after_idle(lambda: self._refresh_calibration_canvas(panel))

    def _scroll_vertical(self, event: tk.Event) -> str:
        if getattr(event, "delta", 0):
            units = -int(event.delta / 120) or (-1 if event.delta > 0 else 1)
            self.page_canvas.yview_scroll(units, "units")
        elif getattr(event, "num", None) == 4:
            self.page_canvas.yview_scroll(-1, "units")
        elif getattr(event, "num", None) == 5:
            self.page_canvas.yview_scroll(1, "units")
        return "break"

    def _scroll_horizontal(self, event: tk.Event) -> str:
        if getattr(event, "delta", 0):
            units = -int(event.delta / 120) or (-1 if event.delta > 0 else 1)
            self.page_canvas.xview_scroll(units, "units")
        return "break"

    def _refresh_calibration_canvas(self, panel: str | None = None) -> None:
        if self.calibration_normal_image is None or self.calibration_critical_image is None:
            return
        try:
            normal_step = int(self.custom1_normal_step_input.get())
            critical_step = int(self.custom1_critical_step_input.get())
            pair_distance = int(self.custom1_pair_input.get())
            if not (0 <= normal_step <= 200 and 0 <= critical_step <= 200
                    and 0 <= pair_distance <= 200):
                return
        except ValueError:
            return
        self._update_calibration_canvas(
            self.calibration_normal_image, self.calibration_critical_image,
            normal_above_px=pair_distance,
            normal_step=normal_step, critical_step=critical_step, only=panel)

    def _load_settings(self) -> None:
        try:
            settings = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(settings, dict):
            return

        damage = settings.get("damage")
        if isinstance(damage, str) and damage.isascii() and damage.isdigit():
            self.damage.set(damage)
        damage_max = settings.get("damage_max", "")
        if isinstance(damage_max, str) and (not damage_max or (damage_max.isascii() and damage_max.isdigit())):
            self.damage_max.set(damage_max)
        crit_damage = settings.get("crit_damage_percent", 100)
        try:
            crit_damage = int(crit_damage)
            if 0 <= crit_damage <= 1000:
                self.crit_damage_percent.set(str(crit_damage))
        except (TypeError, ValueError):
            pass
        try:
            count = int(settings.get("damage_count", self.damage_count.get()))
            if 1 <= count <= 10:
                self.damage_count.set(str(count))
        except (TypeError, ValueError):
            pass
        hit_delays = settings.get("hit_delays")
        if isinstance(hit_delays, str):
            self.hit_delays.set(hit_delays)
        try:
            critical_rate = int(settings.get("critical_rate", 50))
            if critical_rate in (0, 25, 50, 75, 100):
                self.critical_rate.set(critical_rate)
        except (TypeError, ValueError):
            pass
        separation = settings.get("custom1_pair_separation_px")
        if isinstance(separation, int) and 0 <= separation <= 200:
            self.custom1_pair_separation_px = separation
            self.custom1_pair_input.set(str(separation))
        normal_step = settings.get("custom1_normal_step_px")
        if isinstance(normal_step, int) and 0 <= normal_step <= 200:
            self.custom1_normal_step_px = normal_step
            self.custom1_normal_step_input.set(str(normal_step))
        critical_step = settings.get("custom1_critical_step_px")
        if isinstance(critical_step, int) and 0 <= critical_step <= 200:
            self.custom1_critical_step_px = critical_step
            self.custom1_critical_step_input.set(str(critical_step))

    def _save_settings(self) -> None:
        try:
            separation = int(self.custom1_pair_input.get())
            if 0 <= separation <= 200:
                self.custom1_pair_separation_px = separation
            normal_step = int(self.custom1_normal_step_input.get())
            if 0 <= normal_step <= 200:
                self.custom1_normal_step_px = normal_step
            critical_step = int(self.custom1_critical_step_input.get())
            if 0 <= critical_step <= 200:
                self.custom1_critical_step_px = critical_step
        except ValueError:
            pass
        settings = {
            "damage": self.damage.get(),
            "damage_max": self.damage_max.get(),
            "critical_rate": self.critical_rate.get(),
            "crit_damage_percent": self.crit_damage_percent.get(),
            "damage_count": self.damage_count.get(),
            "hit_delays": self.hit_delays.get(),
            "custom1_pair_separation_px": self.custom1_pair_separation_px,
            "custom1_normal_step_px": self.custom1_normal_step_px,
            "custom1_critical_step_px": self.custom1_critical_step_px,
        }
        try:
            self.settings_path.write_text(
                json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            self.status.configure(text=f"Could not save settings: {exc}")

    def _load_damage_assets(self) -> None:
        if self.damage_asset_cache:
            return
        manifest_path = ASSET_PATH / "manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            atlases = manifest["atlases"]
            cache: dict[str, dict[str, tuple[Image.Image, tuple[int, int]]]] = {}
            for atlas_name, glyphs in atlases.items():
                cache[atlas_name] = {}
                for glyph, entry in glyphs.items():
                    with Image.open(ASSET_PATH / entry["file"]) as source:
                        image = source.convert("RGBA")
                    origin = entry["origin"]
                    cache[atlas_name][glyph] = (image, (int(origin[0]), int(origin[1])))
            self.damage_asset_cache = cache
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"Could not load local damage assets from {ASSET_PATH}: {exc}") from exc

    @staticmethod
    def _advance(char: str, *, first: bool, critical: bool) -> int:
        advance = ADVANCES[ord(char) - ord("0")]
        if critical:
            return advance + (8 if first else 4)
        return advance + (2 if first else 0)

    def _glyph(self, atlas: str, char: str) -> tuple[Image.Image, tuple[int, int]]:
        self._load_damage_assets()
        try:
            return self.damage_asset_cache[atlas][char]
        except KeyError as exc:
            raise ValueError(f"Missing local damage asset {atlas}/{char}.") from exc

    def _render(self, number: str, critical: bool) -> Image.Image:
        self._load_damage_assets()
        first_atlas = "NoCri1" if critical else "NoRed1"
        rest_atlas = "NoCri0" if critical else "NoRed0"
        if first_atlas not in self.damage_asset_cache or rest_atlas not in self.damage_asset_cache:
            raise ValueError("Required local NoRed/NoCri atlases are missing.")

        first_advance = self._advance(number[0], first=True, critical=critical)
        operations: list[tuple[Image.Image, int, int, tuple[int, int]]] = []

        has_critical_effect = False
        if critical:
            if "effect" in self.damage_asset_cache[first_atlas]:
                effect_image, effect_origin = self._glyph(first_atlas, "effect")
                operations.append((effect_image, 0, 0, effect_origin))
                has_critical_effect = True
        first_image, first_origin = self._glyph(first_atlas, number[0])
        operations.append((first_image, 0, 0, first_origin))
        x = first_advance

        for index, char in enumerate(number[1:]):
            image, origin = self._glyph(rest_atlas, char)
            y = 2 if index % 2 == 0 else -2
            operations.append((image, x, y, origin))
            current_advance = self._advance(char, first=False, critical=critical)
            if index < len(number) - 2:
                next_advance = self._advance(number[index + 2], first=False, critical=critical)
                x += (current_advance + next_advance) // 2
            else:
                x += current_advance

        positioned = []
        for image, anchor_x, anchor_y, (origin_x, origin_y) in operations:
            left, top = anchor_x - origin_x, anchor_y - origin_y
            positioned.append((image, left, top))

        min_x = min(left for _image, left, _top in positioned)
        min_y = min(top for _image, _left, top in positioned)
        max_x = max(left + image.width for image, left, _top in positioned)
        max_y = max(top + image.height for image, _left, top in positioned)
        digit_operations = positioned[1:] if has_critical_effect else positioned
        digit_min_x = min(left for _image, left, _top in digit_operations)
        digit_max_x = max(left + image.width for image, left, _top in digit_operations)
        digit_min_y = min(top for _image, _left, top in digit_operations)
        digit_max_y = max(top + image.height for image, _left, top in digit_operations)
        self._last_render_center_x = (digit_min_x + digit_max_x) / 2 - min_x + PADDING
        self._last_render_center_y = (digit_min_y + digit_max_y) / 2 - min_y + PADDING
        output = Image.new("RGBA", (max_x - min_x + 2 * PADDING,
                                    max_y - min_y + 2 * PADDING), (0, 0, 0, 0))
        for image, left, top in positioned:
            output.alpha_composite(image, (left - min_x + PADDING, top - min_y + PADDING))
        return output

    def _render_stack(
        self,
        numbers: list[str],
        critical_flags: list[bool],
        layout: str,
        hit_delays: list[int],
        normal_step: int,
        critical_step: int,
        pair_separation: int,
    ) -> Image.Image:
        """Compose repeated damage numbers in the selected layout."""
        images = []
        self._stack_number_centers = []
        self._stack_number_centers_y = []
        for number, critical in zip(numbers, critical_flags):
            images.append(self._render(number, critical))
            self._stack_number_centers.append(self._last_render_center_x)
            self._stack_number_centers_y.append(self._last_render_center_y)
        count = len(images)
        row_heights = [36 if critical else 30 for critical in critical_flags]
        if layout == "vertical":
            raw_y = [0]
            for index in range(1, count):
                raw_y.append(raw_y[-1] - row_heights[index - 1])
            min_y = min(raw_y)
            common_anchor_x = max(image.width for image in images) // 2
            positions = [(common_anchor_x - image.width // 2, y - min_y)
                         for image, y in zip(images, raw_y)]
        elif layout == "horizontal":
            gap = 12
            positions = []
            x = 0
            for image in images:
                positions.append((x, 0))
                x += image.width + gap
        elif layout == "image_echo":
            # Use the configured center gap exactly. Later hits always stack upward.
            common_anchor_x = max(image.width for image in images) // 2
            raw_y = [0]
            for index in range(1, count):
                previous_critical = critical_flags[index - 1]
                current_critical = critical_flags[index]
                if previous_critical == current_critical:
                    step = critical_step if current_critical else normal_step
                else:
                    step = pair_separation
                raw_y.append(raw_y[-1] - step)
            raw_tops = [y - round(center_y)
                        for y, center_y in zip(raw_y, self._stack_number_centers_y)]
            min_top = min(raw_tops)
            positions = []
            for image, critical, number_center_x, top in zip(
                    images, critical_flags, self._stack_number_centers, raw_tops):
                x = common_anchor_x - round(number_center_x)
                positions.append((x, top - min_top))
        else:
            x_step = max(14, max(row_heights) // 2)
            y_step = max(row_heights) // 2
            positions = [(index * x_step, index * y_step) for index in range(count)]

        min_x = min(x for x, _y in positions)
        max_x = max(x + image.width for image, (x, _y) in zip(images, positions))
        max_y = max(y + image.height for image, (_x, y) in zip(images, positions))
        output = Image.new("RGBA", (max_x - min_x, max_y), (0, 0, 0, 0))
        self.damage_rows = [(image, x - min_x, y) for image, (x, y) in zip(images, positions)]
        self.current_critical_flags = critical_flags[:]
        # Custom #1 keeps every hit fully opaque until the group fade starts.
        self.damage_row_opacities = [1.0] * count
        draw_order = sorted(range(count), key=lambda index: (hit_delays[index], index))
        for index in draw_order:
            row_image, x, y = self.damage_rows[index]
            opacity = self.damage_row_opacities[index]
            if opacity < 1.0:
                row_image = row_image.copy()
                row_image.putalpha(row_image.getchannel("A").point(
                    lambda value, amount=opacity: round(value * amount)))
            output.alpha_composite(row_image, (x, y))
        return output

    def _update_calibration_canvas(
        self, normal_image: Image.Image, critical_image: Image.Image,
        normal_above_px: int = 0,
        normal_step: int = 0, critical_step: int = 0,
        only: str | None = None,
    ) -> None:
        if self.calibration_normal_photo_source is not normal_image:
            self.calibration_normal_photo = ImageTk.PhotoImage(normal_image)
            self.calibration_normal_photo_source = normal_image
        if self.calibration_critical_photo_source is not critical_image:
            self.calibration_critical_photo = ImageTk.PhotoImage(critical_image)
            self.calibration_critical_photo_source = critical_image
        panels = (
            ("normal_normal", normal_image, normal_image, normal_step,
             self.calibration_normal_center_x, self.calibration_normal_center_y,
             self.calibration_normal_center_x, self.calibration_normal_center_y),
            ("critical_critical", critical_image, critical_image, critical_step,
             self.calibration_critical_center_x, self.calibration_critical_center_y,
             self.calibration_critical_center_x, self.calibration_critical_center_y),
            ("normal_critical", critical_image, normal_image, normal_above_px,
             self.calibration_critical_center_x, self.calibration_critical_center_y,
             self.calibration_normal_center_x, self.calibration_normal_center_y),
        )
        for (key, fixed_image, moving_image, distance,
             fixed_center_x, fixed_center_y, moving_center_x, moving_center_y) in panels:
            if only is not None and key != only:
                continue
            canvas = self.position_canvases[key]
            canvas.delete("all")
            width = max(canvas.winfo_width(), 180)
            center_x = width // 2
            if fixed_image is moving_image:
                fixed_target_y = distance / 2
                moving_target_y = -distance / 2
            else:
                fixed_target_y = 0
                moving_target_y = -distance
            fixed_top = fixed_target_y - fixed_center_y
            moving_top = moving_target_y - moving_center_y
            min_top = min(fixed_top, moving_top)
            max_bottom = max(fixed_top + fixed_image.height, moving_top + moving_image.height)
            top_padding = 10
            bottom_padding = 10
            fixed_target_y += top_padding - min_top
            moving_target_y += top_padding - min_top
            height = math.ceil(max_bottom - min_top + top_padding + bottom_padding)
            canvas.configure(height=height)
            fixed_target_x = center_x
            moving_target_x = center_x
            fixed_canvas_x = fixed_target_x - fixed_center_x + fixed_image.width / 2
            moving_canvas_x = moving_target_x - moving_center_x + moving_image.width / 2
            fixed_canvas_y = fixed_target_y - fixed_center_y + fixed_image.height / 2
            moving_canvas_y = moving_target_y - moving_center_y + moving_image.height / 2
            fixed_photo = self.calibration_normal_photo if fixed_image is normal_image else self.calibration_critical_photo
            moving_photo = self.calibration_normal_photo if moving_image is normal_image else self.calibration_critical_photo
            canvas.create_image(fixed_canvas_x, fixed_canvas_y, image=fixed_photo, anchor="center")
            canvas.create_image(moving_canvas_x, moving_canvas_y, image=moving_photo, anchor="center")
            axis_half_width = min(145, max(55, (width - 20) // 2))
            axis_left = center_x - axis_half_width
            axis_right = center_x + axis_half_width
            canvas.create_line(axis_left, fixed_target_y, axis_right, fixed_target_y,
                               fill="#48c4dc", dash=(5, 3), width=1)
            canvas.create_line(axis_left, moving_target_y, axis_right, moving_target_y,
                               fill="#ffcd58", dash=(5, 3), width=1)
            midpoint = (fixed_target_y + moving_target_y) / 2
            number_right = max(fixed_canvas_x + fixed_image.width / 2,
                               moving_canvas_x + moving_image.width / 2)
            label_x = min(width - 42, number_right + 37)
            canvas.create_rectangle(label_x - 31, midpoint - 10, label_x + 31, midpoint + 10,
                                    fill="#0f1823", outline="")
            canvas.create_text(label_x, midpoint, text=f"{distance} px", fill="#ffffff",
                               font=("Segoe UI", 9, "bold"))

    def apply_position_settings(self) -> None:
        try:
            normal_step = int(self.custom1_normal_step_input.get())
            critical_step = int(self.custom1_critical_step_input.get())
            separation = int(self.custom1_pair_input.get())
            if not (0 <= normal_step <= 200 and 0 <= critical_step <= 200
                    and 0 <= separation <= 200):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid position settings",
                "All three center distances must be integers from 0 to 200 px.",
            )
            return

        self.custom1_normal_step_px = normal_step
        self.custom1_critical_step_px = critical_step
        self.custom1_pair_separation_px = separation
        try:
            self.custom1_settings_path.write_text(
                json.dumps({
                    "normal_above_critical_px": separation,
                    "normal_normal_distance_px": normal_step,
                    "critical_critical_distance_px": critical_step,
                }, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("Could not save Position settings", str(exc))
            return

        self._save_settings()
        self._refresh_calibration_canvas()
        self.status.configure(
            text=f"Position applied: N-N {normal_step}px, C-C {critical_step}px, N-C {separation}px")

    def restore_position_defaults(self) -> None:
        self.custom1_normal_step_input.set("23")
        self.custom1_critical_step_input.set("30")
        self.custom1_pair_input.set("26")
        self.apply_position_settings()

    @staticmethod
    def _make_animation(
        rows: list[tuple[Image.Image, int, int]],
        stack_size: tuple[int, int],
        hit_delays: list[int],
        row_opacities: list[float],
    ) -> tuple[list[Image.Image], list[int]]:
        travel = round(MOVEMENT_PER_TICK * ANIMATION_LIFETIME_MS / GAME_TICK_MS)
        canvas_size = (stack_size[0], stack_size[1] + travel)
        fade_start_time = max(hit_delays, default=0)
        fade_end_time = fade_start_time + FADE_TIME_MS
        fade_start_times = [fade_start_time] * len(rows)
        fade_end_times = [fade_end_time] * len(rows)

        total_time = fade_end_time
        times = set(range(0, total_time, ANIMATION_STEP_MS))
        for index, spawn_time in enumerate(hit_delays):
            times.add(spawn_time)
            times.add(fade_start_times[index])
            times.add(fade_end_times[index])
        times = sorted(time for time in times if 0 <= time <= total_time)
        frames = []

        for elapsed in times:
            frame = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
            draw_order = sorted(range(len(rows)), key=lambda index: (hit_delays[index], index))
            for index in draw_order:
                image, x, y = rows[index]
                spawn_time = hit_delays[index]
                fade_start_time = fade_start_times[index]
                fade_end_time = fade_end_times[index]
                if elapsed < spawn_time or elapsed >= fade_end_time:
                    continue
                age = elapsed - spawn_time
                moved_up = round(MOVEMENT_PER_TICK * min(age, ANIMATION_LIFETIME_MS) / GAME_TICK_MS)
                fade_elapsed = elapsed - fade_start_time
                fade_opacity = 1.0 if fade_elapsed <= 0 else max(
                    0.0, 1.0 - fade_elapsed / FADE_TIME_MS)
                opacity = fade_opacity * row_opacities[index]
                positioned = image
                if opacity < 1.0:
                    alpha = image.getchannel("A")
                    positioned = image.copy()
                    positioned.putalpha(alpha.point(lambda value, amount=opacity: round(value * amount)))
                frame.alpha_composite(positioned, (x, y + travel - moved_up))
            frames.append(frame)

        durations = [later - earlier for earlier, later in zip(times, times[1:])]
        durations.append(100)
        return frames, durations

    def _stop_animation(self) -> None:
        if self.animation_after_id is not None:
            self.after_cancel(self.animation_after_id)
            self.animation_after_id = None

    @staticmethod
    def _fit_display_size(image: Image.Image, canvas: tk.Canvas) -> tuple[int, int, float, float, float]:
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 380)
        scale = min((width - 24) / image.width, (height - 24) / image.height, 1.0)
        display_width = max(1, round(image.width * scale))
        display_height = max(1, round(image.height * scale))
        return display_width, display_height, scale, (width - display_width) / 2, (height - display_height) / 2

    def _step_appearance_frame(self, direction: int) -> None:
        if not self.frame_arrival_order:
            return
        self.frame_index = max(0, min(len(self.frame_arrival_order) - 1,
                                      self.frame_index + direction))
        self._draw_appearance_frame()

    def _draw_appearance_frame(self, stack_size: tuple[int, int] | None = None) -> None:
        canvas = self.frame_canvas
        canvas.delete("all")
        self._draw_canvas_grid(canvas)
        self.frame_preview_photos = []
        if not self.frame_arrival_order:
            canvas.create_text(canvas.winfo_width() // 2, canvas.winfo_height() // 2,
                               text="Click Animation canvas to inspect hit arrivals",
                               fill="#9aabc0")
            return
        if stack_size is None:
            stack_size = self.preview_image.size if self.preview_image is not None else (1, 1)
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 380)
        left_gutter = 115
        right_gutter = 70
        image_area_width = width - left_gutter - right_gutter
        scale = min((image_area_width - 24) / stack_size[0], (height - 24) / stack_size[1], 1.0)
        offset_x = left_gutter + (image_area_width - stack_size[0] * scale) / 2
        offset_y = (height - stack_size[1] * scale) / 2
        visible = self.frame_arrival_order[:self.frame_index + 1]
        centers: dict[int, tuple[float, float]] = {}
        colors = ("#49d9ef", "#ffd166", "#b6f36b", "#ff87cf", "#c5a3ff")

        for index in visible:
            image, x, y = self.damage_rows[index]
            display_size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
            display = image if image.size == display_size else image.resize(display_size, Image.Resampling.NEAREST)
            photo = ImageTk.PhotoImage(display)
            self.frame_preview_photos.append(photo)
            canvas.create_image(offset_x + x * scale, offset_y + y * scale,
                                image=photo, anchor="nw")
            center = (offset_x + (x + round(self._stack_number_centers[index])) * scale,
                      offset_y + (y + round(self._stack_number_centers_y[index])) * scale)
            centers[index] = center

        for visible_position, index in enumerate(visible):
            center_x, center_y = centers[index]
            image, x, _y = self.damage_rows[index]
            left = left_gutter - 8
            right = width - right_gutter + 8
            color = colors[index % len(colors)]
            canvas.create_line(left, center_y, right, center_y, fill=color, dash=(5, 3))
            kind = "CRIT" if self.current_critical_flags[index] else "NORM"
            canvas.create_text(left_gutter - 12, max(12, center_y - 12), anchor="e",
                               text=f"X #{index + 1} {kind}", fill=color,
                               font=("Segoe UI", 8, "bold"))
            if visible_position == 0:
                continue
            previous_index = visible[visible_position - 1]
            _previous_x, previous_y = centers[previous_index]
            dy = round((center_y - previous_y) / scale)
            distance = abs(dy)
            previous_image, previous_image_x, _previous_image_y = self.damage_rows[previous_index]
            number_right = offset_x + max(
                x + image.width, previous_image_x + previous_image.width) * scale
            label_x = min(width - 58, number_right + 6)
            label_y = (previous_y + center_y) / 2
            canvas.create_rectangle(label_x, label_y - 10, label_x + 52, label_y + 10,
                                    fill="#0f1823", outline="")
            canvas.create_text(label_x + 4, label_y, anchor="w", text=f"{distance}px", fill="#ffffff",
                               font=("Segoe UI", 9, "bold"))

        selected_index = visible[-1]
        selected_kind = "Critical" if self.current_critical_flags[selected_index] else "Normal"
        delay = self.frame_hit_delays[selected_index]
        self.frame_counter.configure(
            text=f"Arrival {self.frame_index + 1}/{len(self.frame_arrival_order)} | "
                 f"Hit #{selected_index + 1} {selected_kind} | {delay} ms")
        self.frame_previous_button.configure(state="normal" if self.frame_index > 0 else "disabled")
        self.frame_next_button.configure(
            state="normal" if self.frame_index + 1 < len(self.frame_arrival_order) else "disabled")

    def _draw_debug_preview(self, stack_size: tuple[int, int]) -> None:
        canvas = self.debug_canvas
        canvas.delete("all")
        self._draw_canvas_grid(canvas)
        self.debug_preview_photos = []
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 380)
        left_gutter = 115
        right_gutter = 70
        image_area_width = width - left_gutter - right_gutter
        scale = min((image_area_width - 24) / stack_size[0], (height - 24) / stack_size[1], 1.0)
        offset_x = left_gutter + (image_area_width - stack_size[0] * scale) / 2
        offset_y = (height - stack_size[1] * scale) / 2
        centers: list[tuple[float, float]] = []

        for index, (image, x, y) in enumerate(self.damage_rows):
            display_size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
            display = image if image.size == display_size else image.resize(display_size, Image.Resampling.NEAREST)
            photo = ImageTk.PhotoImage(display)
            self.debug_preview_photos.append(photo)
            canvas.create_image(offset_x + x * scale, offset_y + y * scale,
                                image=photo, anchor="nw")
            center_x = offset_x + (x + round(self._stack_number_centers[index])) * scale
            center_y = offset_y + (y + round(self._stack_number_centers_y[index])) * scale
            centers.append((center_x, center_y))

        axis_colors = ("#49d9ef", "#ffd166", "#b6f36b", "#ff87cf", "#c5a3ff")
        for index, (center_x, center_y) in enumerate(centers):
            image, x, _y = self.damage_rows[index]
            left = left_gutter - 8
            right = width - right_gutter + 8
            color = axis_colors[index % len(axis_colors)]
            canvas.create_line(left, center_y, right, center_y, fill=color, dash=(5, 3), width=1)
            style = "CRIT" if self.current_critical_flags[index] else "NORM"
            canvas.create_text(left_gutter - 12, max(12, center_y - 12), anchor="e",
                               text=f"X #{index + 1} {style}", fill=color,
                               font=("Segoe UI", 8, "bold"))

        placed_distance_labels: list[tuple[float, int]] = []
        for index in range(len(centers) - 1):
            x1, y1 = centers[index]
            x2, y2 = centers[index + 1]
            dy = round((y2 - y1) / scale)
            distance = abs(dy)
            label_y = (y1 + y2) / 2
            first_image, first_x, _first_y = self.damage_rows[index]
            second_image, second_x, _second_y = self.damage_rows[index + 1]
            number_right = offset_x + max(
                first_x + first_image.width, second_x + second_image.width) * scale
            label_x = min(width - 58, number_right + 6)
            label_column = 0
            while any(abs(label_y - other_y) < 22 and label_column == other_column
                      for other_y, other_column in placed_distance_labels):
                label_column += 1
            label_column %= 3
            placed_distance_labels.append((label_y, label_column))
            label_x = max(left_gutter, label_x - label_column * 54)
            canvas.create_rectangle(label_x, label_y - 10, label_x + 52, label_y + 10,
                                    fill="#0f1823", outline="")
            canvas.create_text(label_x + 4, label_y, anchor="w", text=f"{distance}px",
                               fill="#ffffff", font=("Segoe UI", 9, "bold"))

        if not centers:
            canvas.create_text(width // 2, height // 2, text="No damage numbers", fill="#9aabc0")

    def _play_animation_frame(self) -> None:
        if self.animation_index >= len(self.animation_frames):
            self.animation_after_id = None
            if self.animation_message_item is None:
                self.animation_message_item = self.preview.create_text(
                    self.preview.winfo_width() // 2,
                    self.preview.winfo_height() - 18,
                    text="Damage faded out", fill="#9aabc0")
            return

        frame = self.animation_frames[self.animation_index]
        duration = self.animation_durations[self.animation_index]
        if self.preview_image is None:
            return
        if self.animation_message_item is not None:
            self.preview.delete(self.animation_message_item)
            self.animation_message_item = None
        self.preview.delete("animation_placeholder")
        self.preview.update_idletasks()
        width = max(self.preview.winfo_width(), 500)
        height = max(self.preview.winfo_height(), 380)
        left_gutter = 115
        right_gutter = 70
        image_area_width = width - left_gutter - right_gutter
        stack_width, stack_height = self.preview_image.size
        scale = min((image_area_width - 24) / stack_width,
                    (height - 24) / stack_height, 1.0)
        offset_x = left_gutter + (image_area_width - stack_width * scale) / 2
        offset_y = (height - stack_height * scale) / 2
        travel = frame.height - stack_height
        display_size = (max(1, round(frame.width * scale)), max(1, round(frame.height * scale)))
        display = frame if frame.size == display_size else frame.resize(display_size, Image.Resampling.NEAREST)
        if (self.preview_photo is None
                or self.preview_photo.width() != display_size[0]
                or self.preview_photo.height() != display_size[1]):
            self.preview_photo = ImageTk.PhotoImage(display)
        else:
            self.preview_photo.paste(display)
        if self.animation_canvas_item is None:
            self.animation_canvas_item = self.preview.create_image(
                offset_x, offset_y - travel * scale, image=self.preview_photo,
                anchor="nw", tags="animation_frame")
        else:
            self.preview.coords(self.animation_canvas_item, offset_x, offset_y - travel * scale)
            self.preview.itemconfigure(self.animation_canvas_item, image=self.preview_photo)
        self.animation_index += 1
        self.animation_after_id = self.after(duration, self._play_animation_frame)

    def _replay_animation(self) -> None:
        if not self.animation_frames:
            return
        self._stop_animation()
        self.animation_index = 0
        if self.animation_message_item is not None:
            self.preview.delete(self.animation_message_item)
            self.animation_message_item = None
        self.preview_tabs.select(0)
        self._play_animation_frame()

    def _place_customize_overlay(self) -> None:
        canvas_width = max(self.preview.winfo_width(), 500)
        panel_width = min(680, max(640, canvas_width - 24))
        self.customize_content.place(x=8, y=34, width=panel_width)
        self.customize_content.lift()

    def _center_canvas_instruction(self, event: tk.Event) -> None:
        self._draw_canvas_grid(self.preview)
        if self.canvas_instruction_item is not None:
            self.preview.coords(self.canvas_instruction_item, event.width / 2, 18)
            self.preview.tag_raise(self.canvas_instruction_item)
        if self.customize_expanded:
            self._place_customize_overlay()

    def _draw_canvas_grid(self, canvas: tk.Canvas) -> None:
        """Draw a subtle 25 px grid beneath the Animation, Debug, and Frames content."""
        if not canvas.winfo_exists():
            return
        width = max(canvas.winfo_width(), int(canvas.cget("width")))
        height = max(canvas.winfo_height(), int(canvas.cget("height")))
        canvas.delete("canvas_grid")
        spacing = 25
        for x in range(0, width + 1, spacing):
            major = x % (spacing * 4) == 0
            canvas.create_line(x, 0, x, height,
                               fill="#1e2b3a" if major else "#172331",
                               width=1, tags="canvas_grid")
        for y in range(0, height + 1, spacing):
            major = y % (spacing * 4) == 0
            canvas.create_line(0, y, width, y,
                               fill="#1e2b3a" if major else "#172331",
                               width=1, tags="canvas_grid")
        canvas.tag_lower("canvas_grid")

    def _spawn_damage_at(self, event: tk.Event) -> None:
        raw_min = self.damage.get().strip().replace(",", "")
        raw_max = self.damage_max.get().strip().replace(",", "")
        if not raw_min.isascii() or not raw_min.isdigit() or int(raw_min) <= 0:
            messagebox.showerror("Invalid damage", "Enter a positive whole number for minimum damage.")
            return
        minimum = int(raw_min)
        if raw_max:
            if not raw_max.isascii() or not raw_max.isdigit() or int(raw_max) < minimum:
                messagebox.showerror("Invalid damage range", "Maximum damage must be a whole number greater than or equal to minimum damage.")
                return
            maximum = int(raw_max)
        else:
            maximum = minimum
        try:
            count = int(self.damage_count.get())
            crit_rate = int(self.critical_rate.get())
            crit_damage_percent = int(self.crit_damage_percent.get())
            if not 1 <= count <= 10 or not 0 <= crit_rate <= 100 or not 0 <= crit_damage_percent <= 1000:
                raise ValueError
            normal_step = int(self.custom1_normal_step_input.get())
            critical_step = int(self.custom1_critical_step_input.get())
            pair_separation = int(self.custom1_pair_input.get())
            if not (0 <= normal_step <= 200 and 0 <= critical_step <= 200
                    and 0 <= pair_separation <= 200):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid damage settings",
                "Damage numbers must be 1-10, Crit rate 0-100%, Crit damage 0-1000%, and all Position distances 0-200 px.",
            )
            return

        critical_flags = [random.randrange(100) < crit_rate for _ in range(count)]
        base_values = [random.randint(minimum, maximum) for _ in range(count)]
        damage_values = [((value * crit_damage_percent + 50) // 100) if critical else value
                         for value, critical in zip(base_values, critical_flags)]
        numbers = [str(value) for value in damage_values]
        delay_text = self.hit_delays.get().strip()
        try:
            delay_parts = [part.strip() for part in delay_text.split(",")]
            if not delay_text or any(not part.isascii() or not part.isdigit() for part in delay_parts):
                raise ValueError
            hit_delays = [int(part) for part in delay_parts]
            if len(hit_delays) == 1:
                interval = hit_delays[0]
                hit_delays = [index * interval for index in range(count)]
            elif len(hit_delays) != count:
                raise ValueError
            if any(delay > 30000 for delay in hit_delays):
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid hit delays",
                "Enter a non-negative interval or one attack-start delay per damage number; the last hit must be within 30000 ms.",
            )
            return

        try:
            stack_image = self._render_stack(
                numbers, critical_flags, "image_echo", hit_delays,
                normal_step, critical_step, pair_separation)
            frames, durations = self._make_animation(
                self.damage_rows, stack_image.size, hit_delays, self.damage_row_opacities)
        except Exception as exc:
            messagebox.showerror("Could not render damage animation", str(exc))
            return

        self.preview_image = stack_image
        self.frame_arrival_order = sorted(range(count), key=lambda index: (hit_delays[index], index))
        self.frame_hit_delays = hit_delays[:]
        self.frame_index = 0
        self._draw_debug_preview(stack_image.size)
        self._draw_appearance_frame(stack_image.size)
        self.preview.delete("animation_placeholder")
        click_x = int(self.preview.canvasx(event.x))
        click_y = int(self.preview.canvasy(event.y))
        travel = frames[0].height - stack_image.height
        anchor_x = self.damage_rows[0][1] + round(self._stack_number_centers[0])
        anchor_y = (self.damage_rows[0][2] + travel
                    + round(self._stack_number_centers_y[0]))
        for index, (image, row_x, row_y) in enumerate(self.damage_rows):
            center_x = row_x + self._stack_number_centers[index]
            center_y = row_y + self._stack_number_centers_y[index]
            x = round(click_x + center_x - self._stack_number_centers[0])
            y = round(click_y + center_y - self._stack_number_centers_y[0])
            self.clicked_damage_images.append(
                (image, x, y, self.damage_row_opacities[index]))

        animation_id = self.next_click_animation_id
        self.next_click_animation_id += 1
        self.clicked_animation_groups[animation_id] = {
            "frames": frames,
            "durations": durations,
            "frame_index": 0,
            "item": None,
            "photo": None,
            "x": click_x,
            "y": click_y,
            "anchor_x": anchor_x,
            "anchor_y": anchor_y,
        }
        if self.canvas_instruction_item is not None:
            self.preview.tag_raise(self.canvas_instruction_item)
        self._play_clicked_animation_frame(animation_id)
        crit_count = sum(critical_flags)
        self.status.configure(
            text=f"Animating {count} damage numbers at ({click_x}, {click_y}) | {crit_count} critical")

    def _play_clicked_animation_frame(self, animation_id: int) -> None:
        animation = self.clicked_animation_groups.get(animation_id)
        if animation is None:
            return
        frames = animation["frames"]
        durations = animation["durations"]
        frame_index = animation["frame_index"]
        if frame_index >= len(frames):
            if animation["item"] is not None:
                self.preview.delete(animation["item"])
            self.clicked_animation_groups.pop(animation_id, None)
            return

        frame = frames[frame_index]
        self.preview.update_idletasks()
        width = max(self.preview.winfo_width(), 500)
        height = max(self.preview.winfo_height(), 380)
        scale = min((width - 24) / frame.width, (height - 24) / frame.height, 1.0)
        display_size = (max(1, round(frame.width * scale)), max(1, round(frame.height * scale)))
        display = frame if frame.size == display_size else frame.resize(
            display_size, Image.Resampling.NEAREST)
        photo = ImageTk.PhotoImage(display)
        animation["photo"] = photo
        x = animation["x"] - animation["anchor_x"] * scale
        y = animation["y"] - animation["anchor_y"] * scale
        if animation["item"] is None:
            animation["item"] = self.preview.create_image(
                x, y, image=photo, anchor="nw", tags="clicked_damage_animation")
        else:
            self.preview.coords(animation["item"], x, y)
            self.preview.itemconfigure(animation["item"], image=photo)
        self.preview.tag_raise(animation["item"])
        if self.canvas_instruction_item is not None:
            self.preview.tag_raise(self.canvas_instruction_item)
        animation["frame_index"] = frame_index + 1
        self.after(
            durations[frame_index],
            lambda: self._play_clicked_animation_frame(animation_id))

    def generate(self) -> None:
        self._stop_animation()
        self.animation_frames = []
        self.animation_durations = []
        self.animation_index = 0
        if self.replay_button is not None:
            self.replay_button.configure(state="disabled")

        raw_min = self.damage.get().strip().replace(",", "")
        raw_max = self.damage_max.get().strip().replace(",", "")
        if not raw_min.isascii() or not raw_min.isdigit():
            messagebox.showerror("Invalid damage", "Enter a positive whole number using digits 0-9.")
            return
        minimum = int(raw_min)
        if minimum <= 0:
            messagebox.showerror("Invalid damage", "Minimum damage must be greater than zero.")
            return
        if raw_max:
            if not raw_max.isascii() or not raw_max.isdigit():
                messagebox.showerror("Invalid damage range", "Maximum damage must be a whole number or left empty.")
                return
            maximum = int(raw_max)
            if maximum < minimum:
                messagebox.showerror("Invalid damage range", "Maximum damage must be greater than or equal to minimum damage.")
                return
        else:
            maximum = minimum

        try:
            count = int(self.damage_count.get())
            if not 1 <= count <= 10:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid quantity", "Choose between 1 and 10 damage numbers.")
            return
        try:
            crit_rate = int(self.critical_rate.get())
            if not 0 <= crit_rate <= 100:
                raise ValueError
            crit_damage_percent = int(self.crit_damage_percent.get())
            if not 0 <= crit_damage_percent <= 1000:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid critical settings", "Crit rate must be an integer from 0% to 100%; Crit damage must be from 0% to 1000%.")
            return

        try:
            pair_separation = int(self.custom1_pair_input.get())
            if not 0 <= pair_separation <= 200:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid pair distance", "Normal-Critical center distance must be an integer from 0 to 200 px.")
            return
        try:
            normal_step = int(self.custom1_normal_step_input.get())
            critical_step = int(self.custom1_critical_step_input.get())
            if not (0 <= normal_step <= 200 and 0 <= critical_step <= 200):
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid center distance", "Normal-Normal and Critical-Critical distances must be integers from 0 to 200 px.")
            return
        self.custom1_pair_separation_px = pair_separation
        self.custom1_normal_step_px = normal_step
        self.custom1_critical_step_px = critical_step

        critical_flags = [random.randrange(100) < crit_rate for _ in range(count)]
        base_values = [random.randint(minimum, maximum) for _ in range(count)]
        damage_values = [((value * crit_damage_percent + 50) // 100) if critical else value
                         for value, critical in zip(base_values, critical_flags)]
        numbers = [str(value) for value in damage_values]

        delay_text = self.hit_delays.get().strip()
        try:
            delay_parts = [part.strip() for part in delay_text.split(",")]
            if not delay_text or any(not part.isascii() or not part.isdigit() for part in delay_parts):
                raise ValueError
            hit_delays = [int(part) for part in delay_parts]
            if len(hit_delays) == 1:
                interval = hit_delays[0]
                hit_delays = [index * interval for index in range(count)]
            elif len(hit_delays) != count:
                raise ValueError
            if any(delay > 30000 for delay in hit_delays):
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid hit delays", "Enter non-negative hit intervals or per-hit delays; the final hit time must be at most 30000 ms.")
            return

        try:
            result = self._render_stack(
                numbers, critical_flags, "image_echo", hit_delays,
                normal_step, critical_step, pair_separation)
        except Exception as exc:
            self.preview_image = None
            self.preview.delete("animation_frame")
            self.animation_canvas_item = None
            if self.animation_message_item is not None:
                self.preview.delete(self.animation_message_item)
                self.animation_message_item = None
            self.preview.delete("animation_placeholder")
            self.preview.create_text(self.preview.winfo_width() // 2,
                                     self.preview.winfo_height() // 2,
                                     text="Could not render damage", fill="#9aabc0",
                                     tags="animation_error")
            self.debug_canvas.delete("all")
            self.frame_canvas.delete("all")
            self._draw_canvas_grid(self.debug_canvas)
            self._draw_canvas_grid(self.frame_canvas)
            self.frame_arrival_order = []
            self.frame_counter.configure(text="Could not render hit frames")
            self.frame_previous_button.configure(state="disabled")
            self.frame_next_button.configure(state="disabled")
            messagebox.showerror("Could not render damage", str(exc))
            return

        self.preview_image = result
        self.preview.delete("animation_error")
        if self.replay_button is not None:
            self.replay_button.configure(state="normal")
        self._draw_debug_preview(result.size)
        self.frame_arrival_order = sorted(range(count), key=lambda index: (hit_delays[index], index))
        self.frame_hit_delays = hit_delays[:]
        self.frame_index = 0
        self._draw_appearance_frame(result.size)
        self._save_settings()
        self._update_calibration_canvas(
            self.calibration_normal_image, self.calibration_critical_image,
            normal_above_px=pair_separation,
            normal_step=normal_step, critical_step=critical_step)
        self.animation_frames, self.animation_durations = self._make_animation(
            self.damage_rows, result.size, hit_delays, self.damage_row_opacities)
        self.preview_tabs.select(0)
        self._play_animation_frame()
        crit_count = sum(critical_flags)
        range_label = f"{minimum}-{maximum}" if raw_max else str(minimum)
        delay_summary = ", ".join(str(delay) for delay in hit_delays)
        self.status.configure(
            text=f"Damage {range_label} | Crit rate {crit_rate}% ({crit_count}/{count}) | Crit damage {crit_damage_percent}% | Custom #1 x{count} | delays {delay_summary} ms | {result.width}x{result.height} px")

    def save_png(self) -> None:
        if self.clicked_damage_images:
            self.preview.update_idletasks()
            size = (max(self.preview.winfo_width(), 500), max(self.preview.winfo_height(), 380))
            export_image = Image.new("RGBA", size, (0, 0, 0, 0))
            for image, center_x, center_y, opacity in self.clicked_damage_images:
                if opacity < 1.0:
                    image = image.copy()
                    image.putalpha(image.getchannel("A").point(
                        lambda value, amount=opacity: round(value * amount)))
                left = center_x - image.width // 2
                top = center_y - image.height // 2
                crop_left = max(0, -left)
                crop_top = max(0, -top)
                crop_right = min(image.width, size[0] - left)
                crop_bottom = min(image.height, size[1] - top)
                if crop_left < crop_right and crop_top < crop_bottom:
                    visible = image.crop((crop_left, crop_top, crop_right, crop_bottom))
                    export_image.alpha_composite(visible, (max(0, left), max(0, top)))
            range_name = f"clicks_{len(self.clicked_damage_images)}"
            path = filedialog.asksaveasfilename(
                title="Save clicked damage numbers PNG",
                defaultextension=".png",
                initialfile=f"damage_{range_name}.png",
                filetypes=(("PNG image", "*.png"),),
            )
            if path:
                export_image.save(Path(path), format="PNG")
                self.status.configure(text=f"Saved clicked damage numbers PNG: {path}")
            return
        self.generate()
        if self.preview_image is None:
            return
        damage = self.damage.get().strip().replace(",", "")
        maximum = self.damage_max.get().strip().replace(",", "")
        range_name = f"{damage}-{maximum}" if maximum else damage
        path = filedialog.asksaveasfilename(
            title="Save damage number PNG",
            defaultextension=".png",
            initialfile=f"damage_{range_name}_x{self.damage_count.get()}_custom1.png",
            filetypes=(("PNG image", "*.png"),),
        )
        if path:
            self.preview_image.save(Path(path), format="PNG")
            self.status.configure(text=f"Saved static PNG (hit delays do not affect still images): {path}")

    def save_animated_png(self) -> None:
        self.generate()
        if not self.animation_frames:
            return
        damage = self.damage.get().strip().replace(",", "")
        maximum = self.damage_max.get().strip().replace(",", "")
        range_name = f"{damage}-{maximum}" if maximum else damage
        path = filedialog.asksaveasfilename(
            title="Save animated damage PNG",
            defaultextension=".png",
            initialfile=f"damage_{range_name}_x{self.damage_count.get()}_custom1_animated.png",
            filetypes=(("Animated PNG", "*.png"),),
        )
        if path:
            self.animation_frames[0].save(
                Path(path),
                format="PNG",
                save_all=True,
                append_images=self.animation_frames[1:],
                duration=self.animation_durations,
                loop=1,
                disposal=2,
                blend=0,
            )
            self.status.configure(text=f"Saved animated PNG: {path}")

    def _close(self) -> None:
        self._stop_animation()
        self._save_settings()
        self.destroy()


if __name__ == "__main__":
    DamageNumberGenerator().mainloop()



