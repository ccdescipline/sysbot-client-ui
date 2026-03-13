import os
import time
import tkinter as tk
from tkinter import ttk
from typing import Optional, cast

from sysbot_client import SysBotClient


class MemView(tk.Toplevel):
    def __init__(self, parent: "MemoryViewer") -> None:
        super().__init__(parent)
        self.parent = parent
        self.title("Memory View")
        self.geometry("700x500")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.base_var = tk.StringVar(value="heap")
        self.addr_var = tk.StringVar(value="0x0")
        self.auto_var = tk.BooleanVar(value=True)

        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)
        ttk.Label(top, text="Base").pack(side="left")
        ttk.Combobox(
            top,
            textvariable=self.base_var,
            values=["heap", "main", "absolute"],
            width=10,
            state="readonly",
        ).pack(side="left", padx=6)
        ttk.Label(top, text="Address").pack(side="left")
        ttk.Entry(top, textvariable=self.addr_var, width=12).pack(side="left", padx=6)
        ttk.Checkbutton(top, text="Auto", variable=self.auto_var, command=self._schedule_refresh).pack(side="left", padx=6)
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side="left")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=8, pady=8)

        self.text = tk.Text(body, font=("Consolas", 10), wrap="none")
        self.text.pack(fill="both", expand=True, side="left")
        scrollbar = ttk.Scrollbar(body, command=self._on_scroll)
        scrollbar.pack(side="right", fill="y")

        self.text.bind("<Key>", self._block_edit)
        self.text.bind("<MouseWheel>", self._on_mousewheel)
        self.text.bind("<Button-4>", self._on_mousewheel)
        self.text.bind("<Button-5>", self._on_mousewheel)
        self.text.bind("<Up>", self._on_key_scroll)
        self.text.bind("<Down>", self._on_key_scroll)
        self.text.bind("<Prior>", self._on_key_scroll)
        self.text.bind("<Next>", self._on_key_scroll)

        self._schedule_refresh()

    def _on_close(self) -> None:
        self.parent.mem_view = None
        self.destroy()

    def set_target(self, base: str, address: int) -> None:
        self.base_var.set(base)
        self.addr_var.set(f"0x{address:X}")
        self.refresh()

    def _schedule_refresh(self) -> None:
        if not self.auto_var.get():
            return
        self.refresh()
        self.after(250, self._schedule_refresh)

    def _parse_int(self, text: str) -> int:
        text = text.strip()
        return int(text, 16) if text.lower().startswith("0x") else int(text)

    def _bytes_per_line(self) -> int:
        return 16

    def _visible_rows(self) -> int:
        try:
            lines = int(self.text.winfo_height() / 16)
        except Exception:
            lines = 16
        return max(4, lines)

    def _scroll_lines(self, lines: int) -> None:
        try:
            address = self._parse_int(self.addr_var.get())
        except ValueError:
            return
        address = max(0, address + (lines * self._bytes_per_line()))
        self.addr_var.set(f"0x{address:X}")
        self.refresh()

    def _on_scroll(self, *args: str) -> None:
        if not args:
            return
        if args[0] == "scroll":
            amount = int(args[1])
            unit = args[2]
            lines = self._visible_rows() if unit == "pages" else 1
            self._scroll_lines(amount * lines)

    def _on_mousewheel(self, event: tk.Event) -> str:
        if getattr(event, "delta", 0):
            lines = -1 if event.delta > 0 else 1
        else:
            lines = -1 if event.num == 4 else 1
        self._scroll_lines(lines)
        return "break"

    def _on_key_scroll(self, event: tk.Event) -> str:
        if event.keysym == "Up":
            self._scroll_lines(-1)
        elif event.keysym == "Down":
            self._scroll_lines(1)
        elif event.keysym == "Prior":
            self._scroll_lines(-self._visible_rows())
        elif event.keysym == "Next":
            self._scroll_lines(self._visible_rows())
        return "break"

    def _block_edit(self, event: tk.Event) -> str:
        state = int(getattr(event, "state", 0))
        if (state & 0x4) and event.keysym.lower() == "c":
            return ""
        return "break"

    def refresh(self) -> None:
        if not self.parent.client or not self.parent.connected:
            return
        if self.auto_var.get() and self.text.tag_ranges("sel"):
            return
        try:
            address = self._parse_int(self.addr_var.get())
        except ValueError:
            return
        _, mode = self.parent._resolve_base(self.base_var.get())
        rows = self._visible_rows()
        size = rows * self._bytes_per_line()
        try:
            data = self.parent.client._peek_mode(address, size, mode)
        except Exception:
            data = b""
        if len(data) != size:
            data = b""
        self.text.configure(state="normal")
        self.text.delete("1.0", tk.END)
        self.text.insert(tk.END, self._format_hexdump(data, address, size))
        self.text.configure(state="disabled")

    def _format_hexdump(self, data: bytes, start: int, size: int) -> str:
        width = self._bytes_per_line()
        lines = []
        for i in range(0, size, width):
            chunk = data[i : i + width]
            hex_parts = []
            ascii_parts = []
            for j in range(width):
                if j < len(chunk):
                    b = chunk[j]
                    hex_parts.append(f"{b:02X}")
                    ascii_parts.append(chr(b) if 32 <= b <= 126 else ".")
                else:
                    hex_parts.append("??")
                    ascii_parts.append("?")
            hex_part = " ".join(hex_parts)
            ascii_part = "".join(ascii_parts)
            lines.append(f"0x{start + i:08X}  {hex_part:<{width*3}}  {ascii_part}")
        return "\n".join(lines)


class ControllerView(tk.Toplevel):
    def __init__(self, parent: "MemoryViewer") -> None:
        super().__init__(parent)
        self.parent = parent
        self.title("Controller View")
        self.geometry("620x380")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        top = ttk.Frame(frame)
        top.pack(fill="x")
        ttk.Label(top, text="Controller").pack(side="left")

        grid = ttk.Frame(frame)
        grid.pack(fill="both", expand=True, pady=10)

        # D-pad
        dpad = ttk.Frame(grid)
        dpad.grid(row=1, column=0, padx=20, pady=10)
        ttk.Button(dpad, text="U", width=4).grid(row=0, column=1)
        ttk.Button(dpad, text="L", width=4).grid(row=1, column=0)
        ttk.Button(dpad, text="R", width=4).grid(row=1, column=2)
        ttk.Button(dpad, text="D", width=4).grid(row=2, column=1)

        # Left stick
        left_stick = ttk.Frame(grid)
        left_stick.grid(row=2, column=0, padx=20, pady=10)
        ttk.Button(left_stick, text="LSTICK", width=8).pack()

        # Center buttons
        center = ttk.Frame(grid)
        center.grid(row=1, column=1, padx=20, pady=10)
        ttk.Button(center, text="-", width=4).pack(pady=4)
        ttk.Button(center, text="HOME", width=6).pack(pady=4)
        ttk.Button(center, text="CAP", width=6).pack(pady=4)
        ttk.Button(center, text="+", width=4).pack(pady=4)

        # A/B/X/Y
        abxy = ttk.Frame(grid)
        abxy.grid(row=1, column=2, padx=20, pady=10)
        ttk.Button(abxy, text="X", width=4).grid(row=0, column=1)
        ttk.Button(abxy, text="Y", width=4).grid(row=1, column=0)
        ttk.Button(abxy, text="A", width=4).grid(row=1, column=2)
        ttk.Button(abxy, text="B", width=4).grid(row=2, column=1)

        # Right stick
        right_stick = ttk.Frame(grid)
        right_stick.grid(row=2, column=2, padx=20, pady=10)
        ttk.Button(right_stick, text="RSTICK", width=8).pack()

        # Shoulders
        shoulders = ttk.Frame(frame)
        shoulders.pack(fill="x", pady=(0, 4))
        ttk.Button(shoulders, text="L").pack(side="left", padx=6)
        ttk.Button(shoulders, text="ZL").pack(side="left", padx=6)
        ttk.Button(shoulders, text="ZR").pack(side="right", padx=6)
        ttk.Button(shoulders, text="R").pack(side="right", padx=6)

        self._bind_buttons(dpad, {
            "U": "DUP",
            "D": "DDOWN",
            "L": "DLEFT",
            "R": "DRIGHT",
        })
        self._bind_buttons(abxy, {"A": "A", "B": "B", "X": "X", "Y": "Y"})
        self._bind_buttons(left_stick, {"LSTICK": "LSTICK"})
        self._bind_buttons(right_stick, {"RSTICK": "RSTICK"})
        self._bind_buttons(center, {"-": "MINUS", "+": "PLUS", "HOME": "HOME", "CAP": "CAPTURE"})
        self._bind_buttons(shoulders, {"L": "L", "R": "R", "ZL": "ZL", "ZR": "ZR"})

    def _on_close(self) -> None:
        self.parent.controller_view = None
        self.destroy()

    def _send_click(self, button: str) -> None:
        if not self.parent.client or not self.parent.connected:
            return
        try:
            self.parent.client.click(button)
        except Exception:
            pass

    def _send_press(self, button: str) -> None:
        if not self.parent.client or not self.parent.connected:
            return
        try:
            self.parent.client.press(button)
        except Exception:
            pass

    def _send_release(self, button: str) -> None:
        if not self.parent.client or not self.parent.connected:
            return
        try:
            self.parent.client.release(button)
        except Exception:
            pass

    def _bind_buttons(self, parent: ttk.Frame, mapping: dict[str, str]) -> None:
        for child in parent.winfo_children():
            if not isinstance(child, ttk.Button):
                continue
            label = child.cget("text")
            button = mapping.get(label)
            if not button:
                continue
            child.bind("<ButtonPress-1>", lambda _e, b=button: self._send_press(b))
            child.bind("<ButtonRelease-1>", lambda _e, b=button: self._send_release(b))
            child.bind("<Double-Button-1>", lambda _e, b=button: self._send_click(b))


class TouchKeyboardView(tk.Toplevel):
    def __init__(self, parent: "MemoryViewer") -> None:
        super().__init__(parent)
        self.parent = parent
        self.title("Touch & Keyboard")
        self.geometry("560x420")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        touch_box = ttk.LabelFrame(frame, text="Touch")
        touch_box.pack(fill="x", pady=6)

        row1 = ttk.Frame(touch_box)
        row1.pack(fill="x", padx=6, pady=6)
        ttk.Label(row1, text="X").pack(side="left")
        self.touch_x_var = tk.StringVar(value="200")
        ttk.Entry(row1, textvariable=self.touch_x_var, width=6).pack(side="left", padx=4)
        ttk.Label(row1, text="Y").pack(side="left")
        self.touch_y_var = tk.StringVar(value="200")
        ttk.Entry(row1, textvariable=self.touch_y_var, width=6).pack(side="left", padx=4)
        ttk.Label(row1, text="Hold ms").pack(side="left", padx=(10, 0))
        self.touch_hold_var = tk.StringVar(value="100")
        ttk.Entry(row1, textvariable=self.touch_hold_var, width=6).pack(side="left", padx=4)
        ttk.Button(row1, text="Tap", command=self._touch_tap).pack(side="left", padx=6)
        ttk.Button(row1, text="Hold", command=self._touch_hold).pack(side="left", padx=6)
        ttk.Button(row1, text="Cancel", command=self._touch_cancel).pack(side="left", padx=6)

        row2 = ttk.Frame(touch_box)
        row2.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(row2, text="Draw points (x,y;x,y;...)").pack(anchor="w")
        self.touch_draw_var = tk.StringVar(value="100,200;200,200;200,300")
        ttk.Entry(row2, textvariable=self.touch_draw_var).pack(fill="x")
        ttk.Button(row2, text="Draw", command=self._touch_draw).pack(anchor="e", pady=4)

        key_box = ttk.LabelFrame(frame, text="Keyboard")
        key_box.pack(fill="both", expand=True, pady=6)

        krow1 = ttk.Frame(key_box)
        krow1.pack(fill="x", padx=6, pady=6)
        ttk.Label(krow1, text="Keys (space-separated) ").pack(side="left")
        self.key_list_var = tk.StringVar(value="11 8 15 15 18")
        ttk.Entry(krow1, textvariable=self.key_list_var).pack(side="left", fill="x", expand=True)
        ttk.Button(krow1, text="Send", command=self._key_send).pack(side="left", padx=6)

        krow2 = ttk.Frame(key_box)
        krow2.pack(fill="x", padx=6, pady=6)
        ttk.Label(krow2, text="KeyMod pairs (k,m k,m) ").pack(side="left")
        self.keymod_var = tk.StringVar(value="4,1")
        ttk.Entry(krow2, textvariable=self.keymod_var).pack(side="left", fill="x", expand=True)
        ttk.Button(krow2, text="Send", command=self._keymod_send).pack(side="left", padx=6)

        krow3 = ttk.Frame(key_box)
        krow3.pack(fill="x", padx=6, pady=6)
        ttk.Label(krow3, text="KeyMulti (space-separated) ").pack(side="left")
        self.keymulti_var = tk.StringVar(value="224 226 23")
        ttk.Entry(krow3, textvariable=self.keymulti_var).pack(side="left", fill="x", expand=True)
        ttk.Button(krow3, text="Send", command=self._keymulti_send).pack(side="left", padx=6)

    def _on_close(self) -> None:
        self.parent.touch_keyboard_view = None
        self.destroy()

    def _require_client(self) -> bool:
        return bool(self.parent.client and self.parent.connected)

    def _touch_tap(self) -> None:
        if not self._require_client():
            return
        try:
            x = int(self.touch_x_var.get(), 0)
            y = int(self.touch_y_var.get(), 0)
        except ValueError:
            return
        if self.parent.client:
            self.parent.client.touch([(x, y)])

    def _touch_hold(self) -> None:
        if not self._require_client():
            return
        try:
            x = int(self.touch_x_var.get(), 0)
            y = int(self.touch_y_var.get(), 0)
            ms = int(self.touch_hold_var.get(), 0)
        except ValueError:
            return
        if self.parent.client:
            self.parent.client.touch_hold(x, y, ms)

    def _touch_draw(self) -> None:
        if not self._require_client():
            return
        points: list[tuple[int, int]] = []
        for part in self.touch_draw_var.get().split(";"):
            part = part.strip()
            if not part:
                continue
            if "," not in part:
                continue
            x_s, y_s = part.split(",", 1)
            try:
                points.append((int(x_s, 0), int(y_s, 0)))
            except ValueError:
                continue
        if points:
            if self.parent.client:
                self.parent.client.touch_draw(points)

    def _touch_cancel(self) -> None:
        if not self._require_client():
            return
        if self.parent.client:
            self.parent.client.touch_cancel()

    def _key_send(self) -> None:
        if not self._require_client():
            return
        keys = []
        for part in self.key_list_var.get().split():
            try:
                keys.append(int(part, 0))
            except ValueError:
                continue
        if self.parent.client:
            self.parent.client.key(keys)

    def _keymod_send(self) -> None:
        if not self._require_client():
            return
        pairs: list[tuple[int, int]] = []
        for part in self.keymod_var.get().split():
            if "," not in part:
                continue
            k_s, m_s = part.split(",", 1)
            try:
                pairs.append((int(k_s, 0), int(m_s, 0)))
            except ValueError:
                continue
        if self.parent.client:
            self.parent.client.key_mod(pairs)

    def _keymulti_send(self) -> None:
        if not self._require_client():
            return
        keys = []
        for part in self.keymulti_var.get().split():
            try:
                keys.append(int(part, 0))
            except ValueError:
                continue
        if self.parent.client:
            self.parent.client.key_multi(keys)


class ToolsView(tk.Toplevel):
    def __init__(self, parent: "MemoryViewer") -> None:
        super().__init__(parent)
        self.parent = parent
        self.title("Tools")
        self.geometry("640x520")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.icon_image: Optional[object] = None
        self.icon_bytes: Optional[bytes] = None
        self._pillow_available = True
        self._pillow_available = False

        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        row1 = ttk.Frame(frame)
        row1.pack(fill="x", pady=6)
        ttk.Button(row1, text="Get All", command=self._tool_get_all).pack(side="left", padx=4)
        ttk.Button(row1, text="Screen On", command=self._tool_screen_on).pack(side="left", padx=4)
        ttk.Button(row1, text="Screen Off", command=self._tool_screen_off).pack(side="left", padx=4)
        ttk.Button(row1, text="PixelPeek", command=self._tool_pixel_peek).pack(side="left", padx=4)

        row2 = ttk.Frame(frame)
        row2.pack(fill="x", pady=6)
        ttk.Label(row2, text="ProgramID").pack(side="left")
        self.program_id_var = tk.StringVar(value="0x0")
        ttk.Entry(row2, textvariable=self.program_id_var, width=14).pack(side="left", padx=6)
        ttk.Button(row2, text="IsRunning", command=self._tool_is_running).pack(side="left", padx=4)
        ttk.Label(row2, text="Game").pack(side="left", padx=(10, 0))
        self.game_field_var = tk.StringVar(value="name")
        ttk.Combobox(row2, textvariable=self.game_field_var, values=["name", "author", "rating", "version", "icon"], width=10, state="readonly").pack(
            side="left", padx=6
        )
        ttk.Button(row2, text="Get", command=self._tool_game_info).pack(side="left", padx=4)

        self.tools_output = tk.Text(frame, height=10, wrap="word")
        self.tools_output.pack(fill="both", expand=True, pady=6)
        self.tools_output.configure(state="disabled")

    def _on_close(self) -> None:
        self.parent.tools_view = None
        self.destroy()

    def _require_client(self) -> bool:
        if not self.parent.client or not self.parent.connected:
            self._tool_log("Not connected")
            return False
        return True

    def _tool_log(self, text: str) -> None:
        self.tools_output.configure(state="normal")
        self.tools_output.insert(tk.END, text + "\n")
        self.tools_output.see(tk.END)
        self.tools_output.configure(state="disabled")

    def _tool_get_all(self) -> None:
        if not self._require_client():
            return
        c = self.parent.client
        if not c:
            return
        self._tool_log(f"TitleID: 0x{c.get_title_id():016X}")
        self._tool_log(f"TitleVersion: 0x{c.get_title_version():016X}")
        self._tool_log(f"BuildID: {c.get_build_id()}")
        self._tool_log(f"SystemLanguage: {c.get_system_language()}")
        self._tool_log(f"HeapBase: 0x{c.get_heap_base():016X}")
        self._tool_log(f"MainBase: 0x{c.get_main_nso_base():016X}")
        self._tool_log(f"sys-botbase Version: {c.get_version()}")
        self._tool_log(f"Charge: {c.charge()}%")

    def _tool_is_running(self) -> None:
        if not self._require_client():
            return
        try:
            program_id = int(self.program_id_var.get(), 0)
        except ValueError:
            self._tool_log("Invalid ProgramID")
            return
        value = self.parent.client.is_program_running(program_id) if self.parent.client else False
        self._tool_log(f"IsRunning: {value}")

    def _tool_game_info(self) -> None:
        if not self._require_client():
            return
        field = self.game_field_var.get()
        value = self.parent.client.game_info(field) if self.parent.client else ""
        if field == "icon":
            self._show_icon(value)
        else:
            self._tool_log(f"Game {field}: {value}")

    def _tool_screen_on(self) -> None:
        if not self._require_client():
            return
        if self.parent.client:
            self.parent.client.screen_on()
        self._tool_log("Screen On")

    def _tool_screen_off(self) -> None:
        if not self._require_client():
            return
        if self.parent.client:
            self.parent.client.screen_off()
        self._tool_log("Screen Off")

    def _tool_pixel_peek(self) -> None:
        if not self._require_client():
            return
        if not self.parent.client:
            return
        raw = self.parent.client.pixel_peek_bytes()
        self.icon_bytes = raw
        saved = self._save_image_bytes(raw, "pixelpeek")
        self._show_image_bytes(raw)
        self._tool_log(f"PixelPeek bytes: {len(raw)}")
        if saved:
            self._tool_log(f"PixelPeek saved: {saved}")

    def _show_icon(self, hex_data: str) -> None:
        try:
            raw = bytes.fromhex(hex_data)
        except ValueError:
            self._tool_log("Icon decode failed")
            return
        self.icon_bytes = raw
        saved = self._save_image_bytes(raw, "game_icon")
        self._show_image_bytes(raw)
        if saved:
            self._tool_log(f"Icon saved: {saved}")

    def _show_image_bytes(self, raw: bytes) -> None:
        try:
            import io
            import importlib

            pil_image = importlib.import_module("PIL.Image")
            pil_imagetk = importlib.import_module("PIL.ImageTk")
            image = pil_image.open(io.BytesIO(raw))
            image.thumbnail((256, 256))
            self.icon_image = pil_imagetk.PhotoImage(image)
            self._open_preview_window(image)
        except Exception:
            self._tool_log("Image render failed (install Pillow)")

    def _open_preview_window(self, image) -> None:
        try:
            import importlib

            pil_imagetk = importlib.import_module("PIL.ImageTk")
            win = tk.Toplevel(self)
            win.title("Preview")
            win.geometry("520x520")
            lbl = ttk.Label(win)
            lbl.pack(fill="both", expand=True, padx=8, pady=8)
            photo = pil_imagetk.PhotoImage(image)
            lbl.configure(image=photo)
            setattr(lbl, "image", photo)
        except Exception:
            pass

    def _save_image_bytes(self, raw: bytes, prefix: str) -> str:
        try:
            os.makedirs("screenshots", exist_ok=True)
            ts = time.strftime("%Y%m%d_%H%M%S")
            path = os.path.join("screenshots", f"{prefix}_{ts}.jpg")
            with open(path, "wb") as f:
                f.write(raw)
            return path
        except Exception:
            return ""


class MemoryViewer(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("sys-botbase Memory Viewer")
        self.geometry("1200x800")

        self.client: SysBotClient | None = None
        self.connected = False

        self.host_var = tk.StringVar(value="192.168.4.113")
        self.port_var = tk.StringVar(value="6000")
        self.base_var = tk.StringVar(value="heap")
        self.addr_var = tk.StringVar(value="0x0")
        self.size_var = tk.StringVar(value="0x100")
        self.search_base_var = tk.StringVar(value="heap")
        self.search_start_var = tk.StringVar(value="0x0")
        self.search_size_var = tk.StringVar(value="0x200000")
        self.search_value_var = tk.StringVar(value="0")
        self.search_type_var = tk.StringVar(value="i32")
        self.search_results: list[int] = []
        self.watch_items: list[dict] = []
        self.auto_refresh_var = tk.BooleanVar(value=False)
        self.auto_refresh_ms_var = tk.StringVar(value="500")
        self.last_scan: dict | None = None
        self.watch_addr_var = tk.StringVar(value="0x0")
        self.watch_base_var = tk.StringVar(value="heap")
        self.watch_type_var = tk.StringVar(value="i32")
        self.string_len_var = tk.StringVar(value="256")
        self.mem_view: MemView | None = None
        self.controller_view: ControllerView | None = None
        self.touch_keyboard_view: TouchKeyboardView | None = None
        self.tools_view: ToolsView | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)

        ttk.Label(top, text="Host").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.host_var, width=16).grid(row=0, column=1, padx=6)
        ttk.Label(top, text="Port").grid(row=0, column=2, sticky="w")
        ttk.Entry(top, textvariable=self.port_var, width=8).grid(row=0, column=3, padx=6)
        self.connect_btn = ttk.Button(top, text="Connect", command=self.toggle_connect)
        self.connect_btn.grid(row=0, column=4, padx=6)

        ttk.Label(top, text="Base").grid(row=0, column=5, sticky="w")
        ttk.Combobox(top, textvariable=self.base_var, values=["heap", "main", "absolute"], width=10, state="readonly").grid(
            row=0, column=6, padx=6
        )

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(toolbar, text="Tools", command=self.open_tools_view).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Touch/Keyboard", command=self.open_touch_keyboard).pack(side="left", padx=4)
        ttk.Button(toolbar, text="Controller", command=self.open_controller_view).pack(side="left", padx=4)

        self.status_var = tk.StringVar(value="Disconnected")
        ttk.Label(self, textvariable=self.status_var, anchor="w").pack(fill="x", padx=8)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=8, pady=8)

        watch_box = ttk.LabelFrame(body, text="Address List")
        watch_box.pack(fill="x")

        watch_input = ttk.Frame(watch_box)
        watch_input.pack(fill="x", padx=6, pady=(6, 0))
        ttk.Entry(watch_input, textvariable=self.watch_addr_var, width=12).pack(side="left")
        ttk.Combobox(
            watch_input,
            textvariable=self.watch_base_var,
            values=["heap", "main", "absolute"],
            width=8,
            state="readonly",
        ).pack(side="left", padx=6)
        ttk.Combobox(
            watch_input,
            textvariable=self.watch_type_var,
            values=["i32", "u32", "f32", "string", "string16", "string_raw"],
            width=8,
            state="readonly",
        ).pack(side="left", padx=6)
        self.watch_type_var.trace_add("write", lambda *_: self._toggle_strlen_inputs())
        self.strlen_label = ttk.Label(watch_input, text="StrLen")
        self.strlen_entry = ttk.Entry(watch_input, textvariable=self.string_len_var, width=6)
        self.strlen_label.pack(side="left")
        self.strlen_entry.pack(side="left", padx=6)
        ttk.Button(watch_input, text="Add", command=self.add_watch_from_input).pack(side="left")
        self._toggle_strlen_inputs()

        self.watch_list = tk.Listbox(watch_box, height=8)
        self.watch_list.pack(fill="x", padx=6, pady=6)
        self.watch_list.bind("<Double-Button-1>", self._open_mem_view_from_watch)
        self.watch_list.bind("<Button-3>", self._open_watch_menu)

        watch_controls = ttk.Frame(watch_box)
        watch_controls.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Button(watch_controls, text="Remove", command=self.remove_watch).pack(side="left")
        ttk.Button(watch_controls, text="Refresh", command=self.refresh_watch).pack(side="left", padx=6)

        watch_edit = ttk.Frame(watch_box)
        watch_edit.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(watch_edit, text="Value").pack(side="left")
        self.watch_value_var = tk.StringVar(value="0")
        ttk.Entry(watch_edit, textvariable=self.watch_value_var, width=12).pack(side="left", padx=6)
        ttk.Button(watch_edit, text="Write", command=self.write_watch_value).pack(side="left")

        auto_row = ttk.Frame(watch_box)
        auto_row.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Checkbutton(auto_row, text="Auto Refresh", variable=self.auto_refresh_var, command=self._toggle_auto_refresh).pack(
            side="left"
        )
        ttk.Label(auto_row, text="ms").pack(side="right")
        ttk.Entry(auto_row, textvariable=self.auto_refresh_ms_var, width=6).pack(side="right", padx=6)

        search_box = ttk.LabelFrame(body, text="Search")
        search_box.pack(fill="x", pady=8)

        row1 = ttk.Frame(search_box)
        row1.pack(fill="x", padx=6, pady=(6, 0))
        ttk.Label(row1, text="Base").pack(side="left")
        ttk.Combobox(row1, textvariable=self.search_base_var, values=["heap", "main", "absolute"], width=10, state="readonly").pack(
            side="left", padx=6
        )
        ttk.Label(row1, text="Start").pack(side="left")
        ttk.Entry(row1, textvariable=self.search_start_var, width=10).pack(side="left", padx=6)
        ttk.Label(row1, text="Size").pack(side="left")
        ttk.Entry(row1, textvariable=self.search_size_var, width=10).pack(side="left", padx=6)

        row2 = ttk.Frame(search_box)
        row2.pack(fill="x", padx=6, pady=6)
        ttk.Label(row2, text="Value").pack(side="left")
        ttk.Entry(row2, textvariable=self.search_value_var, width=10).pack(side="left", padx=6)
        ttk.Label(row2, text="Type").pack(side="left")
        ttk.Combobox(
            row2,
            textvariable=self.search_type_var,
            values=["i32", "u32", "f32", "string", "sig"],
            width=8,
            state="readonly",
        ).pack(
            side="left", padx=6
        )
        ttk.Button(row2, text="First Scan", command=self.first_scan).pack(side="left", padx=4)
        ttk.Button(row2, text="Next Scan", command=self.next_scan).pack(side="left")

        result_box = ttk.LabelFrame(body, text="Results")
        result_box.pack(fill="both", expand=True)
        self.result_list = tk.Listbox(result_box, height=10)
        self.result_list.pack(fill="both", expand=True, padx=6, pady=6)
        ttk.Button(result_box, text="Add Selected", command=self.add_watch_from_result).pack(padx=6, pady=(0, 6))


    def toggle_connect(self) -> None:
        if self.connected:
            if self.client:
                self.client.close()
            self.client = None
            self.connected = False
            self.connect_btn.configure(text="Connect")
            self.status_var.set("Disconnected")
            return

        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get())
        except ValueError:
            self.status_var.set("Invalid port")
            return

        self.client = SysBotClient(host=host, port=port)
        try:
            self.client.connect()
        except Exception as exc:
            self.client = None
            self.status_var.set(f"Connect failed: {exc}")
            return

        self.connected = True
        self.connect_btn.configure(text="Disconnect")
        self.status_var.set("Connected")

    def open_mem_view_from_current(self) -> None:
        try:
            addr = self._parse_int(self.addr_var.get())
        except ValueError:
            self.status_var.set("Invalid address")
            return
        base = self.base_var.get()
        self._open_mem_view(base, addr)

    def _open_mem_view_from_watch(self, _event: object) -> None:
        selection = self.watch_list.curselection()
        if not selection:
            return
        item = self.watch_items[selection[0]]
        self._open_mem_view(item["base"], item["offset"])

    def _open_mem_view(self, base: str, address: int) -> None:
        if self.mem_view is None or not self.mem_view.winfo_exists():
            self.mem_view = MemView(self)
        self.mem_view.set_target(base, address)
        self.mem_view.lift()

    def _open_watch_menu(self, event: tk.Event) -> None:
        selection = self.watch_list.curselection()
        if not selection:
            return
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Open Mem View", command=lambda: self._open_mem_view_from_watch(None))
        menu.add_command(label="View/Edit Value", command=self._open_value_dialog)
        menu.add_command(label="Remove", command=self.remove_watch)
        menu.add_command(label="Copy Address", command=self._copy_watch_address)
        menu.tk_popup(event.x_root, event.y_root)

    def _copy_watch_address(self) -> None:
        selection = self.watch_list.curselection()
        if not selection:
            return
        item = self.watch_items[selection[0]]
        self.clipboard_clear()
        self.clipboard_append(f"0x{item['offset']:X}")

    def open_controller_view(self) -> None:
        if self.controller_view is None or not self.controller_view.winfo_exists():
            self.controller_view = ControllerView(self)
        if self.controller_view:
            self.controller_view.lift()

    def open_tools_view(self) -> None:
        if self.tools_view is None or not self.tools_view.winfo_exists():
            self.tools_view = ToolsView(self)
        if self.tools_view:
            self.tools_view.lift()

    def open_touch_keyboard(self) -> None:
        if self.touch_keyboard_view is None or not self.touch_keyboard_view.winfo_exists():
            self.touch_keyboard_view = TouchKeyboardView(self)
        if self.touch_keyboard_view:
            self.touch_keyboard_view.lift()


    def _open_value_dialog(self) -> None:
        selection = self.watch_list.curselection()
        if not selection:
            return
        idx = selection[0]
        item = self.watch_items[idx]

        dialog = tk.Toplevel(self)
        dialog.title("View/Edit Value")
        dialog.geometry("420x300")
        dialog.transient(self)
        dialog.grab_set()

        base_var = tk.StringVar(value=item["base"])
        type_var = tk.StringVar(value=item["type"])
        strlen_var = tk.StringVar(value=str(item.get("strlen", 256)))

        ttk.Label(dialog, text=f"Address 0x{item['offset']:X}").pack(anchor="w", padx=10, pady=(10, 4))

        row1 = ttk.Frame(dialog)
        row1.pack(fill="x", padx=10, pady=4)
        ttk.Label(row1, text="Base").pack(side="left")
        base_combo = ttk.Combobox(
            row1, textvariable=base_var, values=["heap", "main", "absolute"], width=10, state="readonly"
        )
        base_combo.pack(side="left", padx=6)
        ttk.Label(row1, text="Type").pack(side="left")
        type_combo = ttk.Combobox(
            row1,
            textvariable=type_var,
            values=["i32", "u32", "f32", "string", "string16", "string_raw"],
            width=10,
            state="readonly",
        )
        type_combo.pack(side="left", padx=6)
        str_len_label = ttk.Label(row1, text="StrLen")
        str_len_entry = ttk.Entry(row1, textvariable=strlen_var, width=6)

        row2 = ttk.Frame(dialog)
        row2.pack(fill="both", expand=True, padx=10, pady=4)
        ttk.Label(row2, text="Value").pack(anchor="w")
        value_frame = ttk.Frame(row2)
        value_frame.pack(fill="both", expand=True)
        value_text = tk.Text(value_frame, height=6, wrap="word")
        value_text.pack(side="left", fill="both", expand=True)
        value_scroll = ttk.Scrollbar(value_frame, command=value_text.yview)
        value_scroll.pack(side="right", fill="y")
        value_text["yscrollcommand"] = value_scroll.set

        def set_value_text(text: str) -> None:
            value_text.delete("1.0", tk.END)
            value_text.insert(tk.END, text)

        def get_value_text() -> str:
            return value_text.get("1.0", tk.END).rstrip("\n")

        def toggle_strlen_widgets() -> None:
            if type_var.get() in ("string", "string16", "string_raw"):
                str_len_label.pack(side="left", padx=(6, 0))
                str_len_entry.pack(side="left", padx=6)
            else:
                str_len_label.pack_forget()
                str_len_entry.pack_forget()

        def refresh_value() -> None:
            if not self.client or not self.connected:
                set_value_text("")
                return
            _, mode = self._resolve_base(base_var.get())
            addr = item["offset"]
            try:
                if type_var.get() == "f32":
                    value = self.client.read_f32(addr, mode=mode)
                    set_value_text(f"{value:.6g}")
                elif type_var.get() == "u32":
                    value = self.client.read_u32(addr, mode=mode)
                    set_value_text(str(value))
                elif type_var.get() == "string":
                    max_len = self._parse_strlen(strlen_var.get())
                    value = self.client.read_c_string(addr, max_len=max_len, mode=mode)
                    set_value_text(value)
                elif type_var.get() == "string16":
                    max_len = self._parse_strlen(strlen_var.get())
                    value = self.client.read_c_string16(addr, max_len=max_len, mode=mode)
                    set_value_text(value)
                elif type_var.get() == "string_raw":
                    max_len = self._parse_strlen(strlen_var.get())
                    value = self.client.read_string_len(addr, length=max_len, mode=mode)
                    set_value_text(value)
                else:
                    value = self.client.read_i32(addr, mode=mode)
                    set_value_text(str(value))
            except Exception:
                set_value_text("?")

        def apply_changes() -> None:
            item["base"] = base_var.get()
            item["type"] = type_var.get()
            item["strlen"] = self._parse_strlen(strlen_var.get())
            if self.client and self.connected:
                _, mode = self._resolve_base(item["base"])
                try:
                    if item["type"] == "f32":
                        self.client.write_f32(item["offset"], float(get_value_text()), mode=mode)
                    elif item["type"] == "u32":
                        self.client.write_u32(item["offset"], int(get_value_text(), 0), mode=mode)
                    elif item["type"] == "string":
                        data = get_value_text().encode("utf-8") + b"\x00"
                        self.client.write_bytes(item["offset"], data, mode=mode)
                    elif item["type"] == "string16":
                        data = get_value_text().encode("utf-16-le") + b"\x00\x00"
                        self.client.write_bytes(item["offset"], data, mode=mode)
                    elif item["type"] == "string_raw":
                        data = get_value_text().encode("utf-8")
                        self.client.write_bytes(item["offset"], data, mode=mode)
                    else:
                        self.client.write_i32(item["offset"], int(get_value_text(), 0), mode=mode)
                except Exception:
                    pass
            self._refresh_watch_list()
            dialog.destroy()

        btns = ttk.Frame(dialog)
        btns.pack(fill="x", padx=10, pady=10)
        ttk.Button(btns, text="Refresh", command=refresh_value).pack(side="left")
        ttk.Button(btns, text="Apply", command=apply_changes).pack(side="right")
        ttk.Button(btns, text="Cancel", command=dialog.destroy).pack(side="right", padx=6)

        refresh_value()

        def on_select(_event: object) -> None:
            toggle_strlen_widgets()
            refresh_value()

        base_combo.bind("<<ComboboxSelected>>", on_select)
        type_combo.bind("<<ComboboxSelected>>", on_select)
        toggle_strlen_widgets()

        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")

    def _toggle_strlen_inputs(self) -> None:
        if self.watch_type_var.get() in ("string", "string16", "string_raw"):
            self.strlen_label.pack(side="left")
            self.strlen_entry.pack(side="left", padx=6)
        else:
            self.strlen_label.pack_forget()
            self.strlen_entry.pack_forget()

    def _parse_strlen(self, text: str) -> int:
        try:
            value = int(text, 0)
        except ValueError:
            return 256
        if value <= 0:
            return 1
        if value > 4096:
            return 4096
        return value

    def _parse_int(self, text: str) -> int:
        text = text.strip()
        return int(text, 16) if text.lower().startswith("0x") else int(text)

    def _resolve_base(self, base_name: str) -> tuple[int, str]:
        if base_name == "main":
            return 0, "main"
        if base_name == "absolute":
            return 0, "absolute"
        return 0, "heap"

    def add_watch_from_input(self) -> None:
        try:
            addr = self._parse_int(self.watch_addr_var.get())
        except ValueError:
            self.status_var.set("Invalid address")
            return
        item = {
            "base": self.watch_base_var.get(),
            "offset": addr,
            "type": self.watch_type_var.get(),
            "strlen": self._parse_strlen(self.string_len_var.get()),
        }
        self.watch_items.append(item)
        self._refresh_watch_list()

    def add_watch_from_result(self) -> None:
        selection = self.result_list.curselection()
        if not selection:
            return
        idx = selection[0]
        addr = self.search_results[idx]
        item = {
            "base": "absolute",
            "offset": addr,
            "type": self.search_type_var.get(),
            "strlen": self._parse_strlen(self.string_len_var.get()),
        }
        self.watch_items.append(item)
        self._refresh_watch_list()

    def remove_watch(self) -> None:
        selection = self.watch_list.curselection()
        if not selection:
            return
        idx = selection[0]
        self.watch_items.pop(idx)
        self._refresh_watch_list()

    def refresh_watch(self) -> None:
        self._refresh_watch_list()

    def _toggle_auto_refresh(self) -> None:
        if self.auto_refresh_var.get():
            self._schedule_auto_refresh()

    def _schedule_auto_refresh(self) -> None:
        if not self.auto_refresh_var.get():
            return
        try:
            interval = int(self.auto_refresh_ms_var.get())
        except ValueError:
            interval = 500
        if interval < 50:
            interval = 50
        self._refresh_watch_list()
        self.after(interval, self._schedule_auto_refresh)

    def write_watch_value(self) -> None:
        selection = self.watch_list.curselection()
        if not selection:
            return
        if not self.client:
            return
        idx = selection[0]
        item = self.watch_items[idx]
        _, mode = self._resolve_base(item["base"])
        address = item["offset"]
        value_text = self.watch_value_var.get().strip()
        try:
            if item["type"] == "f32":
                value = float(value_text)
                self.client.write_f32(address, value, mode=mode)
            elif item["type"] == "u32":
                value = int(value_text, 0)
                self.client.write_u32(address, value, mode=mode)
            elif item["type"] == "string":
                data = value_text.encode("utf-8") + b"\x00"
                self.client.write_bytes(address, data, mode=mode)
            else:
                value = int(value_text, 0)
                self.client.write_i32(address, value, mode=mode)
        except Exception as exc:
            self.status_var.set(f"Write failed: {exc}")
            return
        self._refresh_watch_list()

    def _refresh_watch_list(self) -> None:
        self.watch_list.delete(0, tk.END)
        if not self.client or not self.connected:
            return
        for item in self.watch_items:
            _, mode = self._resolve_base(item["base"])
            address = item["offset"]
            try:
                if item["type"] == "f32":
                    value = self.client.read_f32(address, mode=mode)
                    display_value = f"{value:.6g}"
                elif item["type"] == "u32":
                    value = self.client.read_u32(address, mode=mode)
                    display_value = f"{value}"
                elif item["type"] == "string":
                    max_len = int(item.get("strlen", 256))
                    value = self.client.read_c_string(address, max_len=max_len, mode=mode)
                    display_value = value
                elif item["type"] == "string16":
                    max_len = int(item.get("strlen", 256))
                    value = self.client.read_c_string16(address, max_len=max_len, mode=mode)
                    display_value = value
                elif item["type"] == "string_raw":
                    max_len = int(item.get("strlen", 256))
                    value = self.client.read_string_len(address, length=max_len, mode=mode)
                    display_value = value
                else:
                    value = self.client.read_i32(address, mode=mode)
                    display_value = f"{value}"
            except Exception:
                display_value = "?"
            self.watch_list.insert(
                tk.END,
                f"{item['base']}+0x{address:X} [{item['type']}] = {display_value}",
            )

    def first_scan(self) -> None:
        if not self.client or not self.connected:
            self.status_var.set("Not connected")
            return
        try:
            _, mode = self._resolve_base(self.search_base_var.get())
            start = self._parse_int(self.search_start_var.get())
            size = self._parse_int(self.search_size_var.get())
        except ValueError:
            self.status_var.set("Invalid range")
            return
        value_text = self.search_value_var.get().strip()
        search_type = self.search_type_var.get()
        if search_type in ("i32", "u32", "f32"):
            try:
                target = float(value_text) if search_type == "f32" else int(value_text, 0)
            except ValueError:
                self.status_var.set("Invalid value")
                return
        else:
            target = value_text

        try:
            data = self.client._peek_mode(start, size, mode)
        except Exception as exc:
            self.status_var.set(f"Scan failed: {exc}")
            return

        self.search_results = self._scan_buffer(data, start, target, search_type)
        self.last_scan = {
            "base": self.search_base_var.get(),
            "start": start,
            "size": size,
            "type": search_type,
            "value": target,
        }
        self._refresh_results()
        self.status_var.set(f"First scan: {len(self.search_results)} results")

    def next_scan(self) -> None:
        if not self.client or not self.connected:
            self.status_var.set("Not connected")
            return
        if not self.search_results:
            self.status_var.set("No previous results")
            return
        if not self.last_scan:
            self.status_var.set("No previous scan")
            return
        value_text = self.search_value_var.get().strip()
        search_type = self.search_type_var.get()
        if search_type in ("i32", "u32", "f32"):
            try:
                target = float(value_text) if search_type == "f32" else int(value_text, 0)
            except ValueError:
                self.status_var.set("Invalid value")
                return
        else:
            target = value_text

        filtered = []
        if search_type in ("string", "sig"):
            try:
                _, mode = self._resolve_base(self.last_scan["base"])
                start = int(self.last_scan["start"])
                size = int(self.last_scan["size"])
                data = self.client._peek_mode(start, size, mode)
                new_results = self._scan_buffer(data, start, target, search_type)
                old = set(self.search_results)
                filtered = [addr for addr in new_results if addr in old]
            except Exception as exc:
                self.status_var.set(f"Next scan failed: {exc}")
                return
        else:
            target_f32 = float(target) if search_type == "f32" else 0.0
            target_i32 = int(target) if search_type in ("i32", "u32") else 0
            for addr in self.search_results:
                try:
                    if search_type == "f32":
                        value = self.client.read_f32(addr, mode="absolute")
                        if abs(value - target_f32) < 1e-6:
                            filtered.append(addr)
                    elif search_type == "u32":
                        value = self.client.read_u32(addr, mode="absolute")
                        if value == target_i32:
                            filtered.append(addr)
                    else:
                        value = self.client.read_i32(addr, mode="absolute")
                        if value == target_i32:
                            filtered.append(addr)
                except Exception:
                    continue
        self.search_results = filtered
        self.last_scan["type"] = search_type
        self.last_scan["value"] = target
        self._refresh_results()
        self.status_var.set(f"Next scan: {len(self.search_results)} results")

    def _scan_buffer(self, data: bytes, base: int, target: float | int | str, search_type: str) -> list[int]:
        import struct

        results: list[int] = []
        if search_type == "string":
            needle = str(target).encode("utf-8")
            if not needle:
                return results
            start = 0
            while True:
                idx = data.find(needle, start)
                if idx == -1:
                    break
                results.append(base + idx)
                start = idx + 1
            return results

        if search_type == "sig":
            pattern, mask = self._parse_sig(str(target))
            if not pattern:
                return results
            plen = len(pattern)
            for i in range(0, len(data) - plen + 1):
                match = True
                for j in range(plen):
                    if mask[j] and data[i + j] != pattern[j]:
                        match = False
                        break
                if match:
                    results.append(base + i)
            return results

        step = 4
        target_f32 = float(target) if search_type == "f32" else 0.0
        target_i32 = int(target) if search_type in ("i32", "u32") else 0
        for i in range(0, len(data) - 3, step):
            chunk = data[i : i + 4]
            if search_type == "f32":
                value = struct.unpack("<f", chunk)[0]
                if abs(value - target_f32) < 1e-6:
                    results.append(base + i)
            elif search_type == "u32":
                value = int.from_bytes(chunk, "little", signed=False)
                if value == target_i32:
                    results.append(base + i)
            else:
                value = int.from_bytes(chunk, "little", signed=True)
                if value == target_i32:
                    results.append(base + i)
        return results

    def _parse_sig(self, text: str) -> tuple[bytes, list[bool]]:
        parts = text.strip().split()
        if not parts:
            return b"", []
        pattern = bytearray()
        mask: list[bool] = []
        for part in parts:
            if part in ("?", "??"):
                pattern.append(0)
                mask.append(False)
            else:
                try:
                    pattern.append(int(part, 16) & 0xFF)
                    mask.append(True)
                except ValueError:
                    return b"", []
        return bytes(pattern), mask

    def _refresh_results(self) -> None:
        self.result_list.delete(0, tk.END)
        for addr in self.search_results[:5000]:
            self.result_list.insert(tk.END, f"0x{addr:X}")

    def _format_hexdump(self, data: bytes, start: int, width: int = 16) -> str:
        lines = []
        for i in range(0, len(data), width):
            chunk = data[i : i + width]
            hex_part = " ".join(f"{b:02X}" for b in chunk)
            ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
            lines.append(f"0x{start + i:08X}  {hex_part:<{width*3}}  {ascii_part}")
        return "\n".join(lines)


if __name__ == "__main__":
    app = MemoryViewer()
    app.mainloop()
