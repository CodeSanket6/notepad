"""
Windows 11 Notepad Settings Page.
Matches NotepadSettingsPage.xbf, ThemeSettingSection.xbf, and FontSettingSection.xbf.
"""

import json
import os
import shutil
import subprocess
from gi.repository import Gtk, Adw, Gdk, Gio

APP_ID = "io.github.CodeSanket6.notepad"
CUSTOM_ICON_NAME = "notepad-linux-custom"
DESKTOP_FILENAME = f"{APP_ID}.desktop"
DESKTOP_MARKER = "X-Notepad-Linux-IconOverride=true"

CONFIG_DIR = os.path.expanduser("~/.config/notepad-linux")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
SESSION_PATH = os.path.join(CONFIG_DIR, "session.json")
CUSTOM_ICON_COPY = os.path.join(CONFIG_DIR, "custom-icon")

# GTK-only search path (app adds this); shell launchers need XDG_DATA_HOME icons.
RUNTIME_ICONS_ROOT = os.path.join(CONFIG_DIR, "icons")
XDG_DATA_HOME = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
XDG_HICOLOR_ROOT = os.path.join(XDG_DATA_HOME, "icons", "hicolor")
XDG_APPLICATIONS_DIR = os.path.join(XDG_DATA_HOME, "applications")
USER_DESKTOP_PATH = os.path.join(XDG_APPLICATIONS_DIR, DESKTOP_FILENAME)

_ICON_EXTS = (".png", ".svg", ".ico", ".jpg", ".jpeg", ".webp")
_RASTER_SIZES = ("16x16", "24x24", "32x32", "48x48", "64x64", "128x128", "256x256")


def load_config():
    default_config = {
        "theme": "system",  # "system", "light", "dark"
        "font_family": "Consolas",
        "font_size": 11,
        "word_wrap": True,
        "open_in_tab": True,
        "persist_tabs": True,
        "custom_icon": "",
    }
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_config.update(data)
        except Exception:
            pass
    return default_config

def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass

def load_session():
    """Load persisted tab session, or None if missing/invalid."""
    if not os.path.exists(SESSION_PATH):
        return None
    try:
        with open(SESSION_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("tabs"), list):
            return data
    except Exception:
        pass
    return None

def save_session(session):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(SESSION_PATH, "w", encoding="utf-8") as f:
            json.dump(session, f, indent=2)
    except Exception:
        pass

def clear_session():
    try:
        if os.path.exists(SESSION_PATH):
            os.remove(SESSION_PATH)
    except Exception:
        pass

def resolve_default_icon_path():
    """Return the best available default Notepad icon file path, or None."""
    candidates = [
        os.path.expanduser(f"~/.local/share/icons/hicolor/24x24/apps/{APP_ID}.png"),
        f"/app/share/icons/hicolor/24x24/apps/{APP_ID}.png",
        os.path.join(os.path.dirname(__file__), "../assets/notepad.png"),
        os.path.join(os.path.dirname(__file__), f"../data/icons/hicolor/24x24/apps/{APP_ID}.png"),
        os.path.join(os.path.dirname(__file__), f"../data/icons/hicolor/48x48/apps/{APP_ID}.png"),
        os.path.join(os.path.dirname(__file__), f"../data/icons/hicolor/256x256/apps/{APP_ID}.png"),
        os.path.join(os.path.dirname(__file__), "../Notepad.svg"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None

def resolve_app_icon_path(config=None):
    """Return the effective app icon path (custom if set and valid, else default)."""
    cfg = config if config is not None else load_config()
    custom = (cfg.get("custom_icon") or "").strip()
    if custom and os.path.exists(custom):
        return custom
    return resolve_default_icon_path()

def store_custom_icon(source_path):
    """
    Copy a user-chosen icon into the config dir and return the stored path.
    Keeps the original extension so PNG/SVG/ICO loaders can sniff the format.
    """
    if not source_path or not os.path.exists(source_path):
        return ""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    ext = os.path.splitext(source_path)[1].lower() or ".png"
    if ext not in _ICON_EXTS:
        ext = ".png"
    dest = CUSTOM_ICON_COPY + ext
    # Remove previous copies with other extensions
    for old_ext in _ICON_EXTS:
        old = CUSTOM_ICON_COPY + old_ext
        if old != dest and os.path.exists(old):
            try:
                os.remove(old)
            except Exception:
                pass
    shutil.copy2(source_path, dest)
    return dest

def clear_stored_custom_icon():
    for ext in _ICON_EXTS:
        path = CUSTOM_ICON_COPY + ext
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
    uninstall_custom_icon_theme()


def _is_flatpak():
    return bool(os.environ.get("FLATPAK_ID")) or os.path.exists("/.flatpak-info")


def _run_quiet(argv):
    try:
        subprocess.run(argv, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def _ensure_hicolor_index(hicolor_root):
    """Ensure a minimal index.theme so gtk-update-icon-cache can run."""
    index_path = os.path.join(hicolor_root, "index.theme")
    if os.path.exists(index_path):
        return
    os.makedirs(hicolor_root, exist_ok=True)
    lines = [
        "[Icon Theme]",
        "Name=Hicolor",
        "Comment=Local fallback icon theme",
        "Inherits=hicolor",
        "Directories=" + ",".join(
            [f"{s}/apps" for s in _RASTER_SIZES] + ["scalable/apps"]
        ),
        "",
    ]
    for size in _RASTER_SIZES:
        px = size.split("x", 1)[0]
        lines.extend([
            f"[{size}/apps]",
            f"Size={px}",
            "Type=Fixed",
            "Context=Applications",
            "",
        ])
    lines.extend([
        "[scalable/apps]",
        "Size=128",
        "Type=Scalable",
        "MinSize=1",
        "MaxSize=512",
        "Context=Applications",
        "",
    ])
    try:
        with open(index_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass


def _clear_named_icons(hicolor_root, icon_name):
    if not os.path.isdir(hicolor_root):
        return
    for size in list(_RASTER_SIZES) + ["scalable"]:
        apps_dir = os.path.join(hicolor_root, size, "apps")
        if not os.path.isdir(apps_dir):
            continue
        try:
            for name in os.listdir(apps_dir):
                if name.startswith(icon_name + ".") or name == icon_name:
                    try:
                        os.remove(os.path.join(apps_dir, name))
                    except Exception:
                        pass
        except Exception:
            pass


def _load_pixbuf(source_path, size=None):
    """Load image as GdkPixbuf; optionally scale to size x size."""
    try:
        from gi.repository import GdkPixbuf
    except Exception:
        return None
    try:
        if size:
            return GdkPixbuf.Pixbuf.new_from_file_at_size(source_path, size, size)
        return GdkPixbuf.Pixbuf.new_from_file(source_path)
    except Exception:
        return None


def _write_png_sizes(source_path, hicolor_root, icon_name):
    """Write raster PNG icons at common sizes under hicolor."""
    for size_key in _RASTER_SIZES:
        px = int(size_key.split("x", 1)[0])
        pixbuf = _load_pixbuf(source_path, px)
        if pixbuf is None:
            continue
        dest_dir = os.path.join(hicolor_root, size_key, "apps")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, f"{icon_name}.png")
        try:
            pixbuf.savev(dest, "png", [], [])
        except Exception:
            pass


def _install_icon_files(source_path, hicolor_root, icon_name):
    """Install SVG under scalable/ (plus PNG fallbacks) or raster as PNGs."""
    _clear_named_icons(hicolor_root, icon_name)
    ext = os.path.splitext(source_path)[1].lower() or ".png"

    if ext == ".svg":
        scalable_dir = os.path.join(hicolor_root, "scalable", "apps")
        os.makedirs(scalable_dir, exist_ok=True)
        shutil.copy2(source_path, os.path.join(scalable_dir, f"{icon_name}.svg"))
        # Also emit PNG sizes so DEs without SVG icon support still show the icon.
        _write_png_sizes(source_path, hicolor_root, icon_name)
    else:
        _write_png_sizes(source_path, hicolor_root, icon_name)
        # If pixbuf failed entirely, copy raw file into 256x256 as a last resort.
        dest_dir = os.path.join(hicolor_root, "256x256", "apps")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, f"{icon_name}{ext if ext in ('.png', '.svg') else '.png'}")
        if not any(
            os.path.exists(os.path.join(hicolor_root, s, "apps", f"{icon_name}.png"))
            for s in _RASTER_SIZES
        ):
            try:
                if ext == ".png":
                    shutil.copy2(source_path, dest)
            except Exception:
                pass

    _ensure_hicolor_index(hicolor_root)


def _update_icon_cache(hicolor_root):
    _ensure_hicolor_index(hicolor_root)
    for cmd in (
        ["gtk4-update-icon-cache", "-f", "-t", hicolor_root],
        ["gtk-update-icon-cache", "-f", "-t", hicolor_root],
    ):
        if shutil.which(cmd[0]):
            _run_quiet(cmd)
            break


def _default_desktop_text(icon_name):
    if _is_flatpak():
        exec_line = f"flatpak run {APP_ID} %F"
        action_exec = f"flatpak run {APP_ID}"
    else:
        exec_line = "notepad %F"
        action_exec = "notepad"
    return "\n".join([
        "[Desktop Entry]",
        "Name=Notepad",
        "Comment=Windows 11 Fluent Notepad for Linux",
        "GenericName=Text Editor",
        f"Exec={exec_line}",
        f"Icon={icon_name}",
        "Terminal=false",
        "Type=Application",
        "Categories=Utility;TextEditor;GTK;",
        "MimeType=text/plain;text/x-log;text/markdown;",
        "Keywords=Text;Editor;Plaintext;Write;Notepad;",
        "StartupNotify=true",
        f"StartupWMClass={APP_ID}",
        "Actions=new-window;",
        f"{DESKTOP_MARKER}",
        "",
        "[Desktop Action new-window]",
        "Name=New Window",
        f"Exec={action_exec}",
        "",
    ])


def _find_base_desktop_path():
    candidates = [
        USER_DESKTOP_PATH,
        os.path.expanduser(f"~/.local/share/flatpak/exports/share/applications/{DESKTOP_FILENAME}"),
        f"/var/lib/flatpak/exports/share/applications/{DESKTOP_FILENAME}",
        f"/usr/local/share/applications/{DESKTOP_FILENAME}",
        f"/usr/share/applications/{DESKTOP_FILENAME}",
        f"/app/share/applications/{DESKTOP_FILENAME}",
        os.path.join(os.path.dirname(__file__), f"../data/{DESKTOP_FILENAME}.in"),
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return None


def _set_desktop_icon_name(icon_name, remove_override=False):
    """
    Ensure the launcher desktop entry uses Icon=<icon_name>.
    Writes ~/.local/share/applications/<app>.desktop so shells pick it up.
    """
    if remove_override:
        if os.path.exists(USER_DESKTOP_PATH):
            try:
                with open(USER_DESKTOP_PATH, "r", encoding="utf-8") as f:
                    text = f.read()
                if DESKTOP_MARKER in text or f"Icon={CUSTOM_ICON_NAME}" in text:
                    os.remove(USER_DESKTOP_PATH)
                    _run_quiet(["update-desktop-database", XDG_APPLICATIONS_DIR])
            except Exception:
                pass
        # Never create a new desktop override just to restore the default icon.
        return

    base = _find_base_desktop_path()
    if base and base != USER_DESKTOP_PATH:
        try:
            with open(base, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception:
            text = _default_desktop_text(icon_name)
    elif base == USER_DESKTOP_PATH:
        try:
            with open(base, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception:
            text = _default_desktop_text(icon_name)
    else:
        text = _default_desktop_text(icon_name)

    lines = []
    saw_icon = False
    saw_marker = False
    for line in text.splitlines():
        if line.startswith("Icon="):
            lines.append(f"Icon={icon_name}")
            saw_icon = True
        elif line.strip() == DESKTOP_MARKER:
            lines.append(DESKTOP_MARKER)
            saw_marker = True
        else:
            lines.append(line)
    if not saw_icon:
        # Insert Icon after first [Desktop Entry] block start
        out = []
        inserted = False
        for line in lines:
            out.append(line)
            if not inserted and line.strip() == "[Desktop Entry]":
                out.append(f"Icon={icon_name}")
                inserted = True
        lines = out
    if not saw_marker:
        # Place marker before first action group or at end of main group
        out = []
        inserted = False
        for line in lines:
            if not inserted and line.startswith("[Desktop Action"):
                out.append(DESKTOP_MARKER)
                inserted = True
            out.append(line)
        if not inserted:
            out.append(DESKTOP_MARKER)
        lines = out

    os.makedirs(XDG_APPLICATIONS_DIR, exist_ok=True)
    try:
        with open(USER_DESKTOP_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception:
        return
    _run_quiet(["update-desktop-database", XDG_APPLICATIONS_DIR])


def ensure_icon_theme_search_path(display=None):
    """Make GTK IconTheme see the runtime icons root (config-local hicolor)."""
    display = display or Gdk.Display.get_default()
    if not display:
        return
    try:
        theme = Gtk.IconTheme.get_for_display(display)
        for root in (RUNTIME_ICONS_ROOT, os.path.join(XDG_DATA_HOME, "icons")):
            if os.path.isdir(root) and root not in theme.get_search_path():
                theme.add_search_path(root)
    except Exception:
        pass


def install_custom_icon_theme(source_path):
    """
    Install a custom icon end-to-end for window chrome and the desktop shell:
    - hicolor under ~/.local/share/icons (launcher / taskbar)
    - mirror under ~/.config/notepad-linux/icons (GTK search path)
    - desktop file Icon=notepad-linux-custom
    - refresh icon + desktop caches
    """
    if not source_path or not os.path.exists(source_path):
        return False

    for root in (XDG_HICOLOR_ROOT, os.path.join(RUNTIME_ICONS_ROOT, "hicolor")):
        try:
            _install_icon_files(source_path, root, CUSTOM_ICON_NAME)
            _update_icon_cache(root)
        except Exception:
            pass

    _set_desktop_icon_name(CUSTOM_ICON_NAME)
    ensure_icon_theme_search_path()
    return True


def uninstall_custom_icon_theme():
    """Remove custom hicolor installs and restore default desktop Icon=."""
    for root in (XDG_HICOLOR_ROOT, os.path.join(RUNTIME_ICONS_ROOT, "hicolor")):
        try:
            _clear_named_icons(root, CUSTOM_ICON_NAME)
            _update_icon_cache(root)
        except Exception:
            pass
    _set_desktop_icon_name(APP_ID, remove_override=True)


def apply_custom_icon_from_config(config=None, window=None):
    """
    Apply custom or default icon to GTK defaults and an optional window.
    Re-installs theme files when a custom icon is configured (idempotent).
    Returns the icon name that was applied.
    """
    cfg = config if config is not None else load_config()
    custom = (cfg.get("custom_icon") or "").strip()

    if custom and os.path.exists(custom):
        install_custom_icon_theme(custom)
        icon_name = CUSTOM_ICON_NAME
        icon_path = custom
    else:
        # Stale config path: clear theme leftovers but keep config cleanup to caller.
        uninstall_custom_icon_theme()
        icon_name = APP_ID
        icon_path = resolve_default_icon_path()

    ensure_icon_theme_search_path()
    try:
        Gtk.Window.set_default_icon_name(icon_name)
    except Exception:
        pass
    if window is not None:
        try:
            window.set_icon_name(icon_name)
        except Exception:
            pass
        logo = getattr(window, "app_logo", None)
        if logo is not None:
            if icon_path and os.path.exists(icon_path):
                try:
                    logo.set_from_file(icon_path)
                except Exception:
                    try:
                        logo.set_from_icon_name(APP_ID)
                    except Exception:
                        pass
            else:
                try:
                    logo.set_from_icon_name(APP_ID)
                except Exception:
                    pass
    return icon_name

class SettingsDialog(Adw.PreferencesWindow):
    def __init__(self, parent_window, on_settings_changed):
        super().__init__(transient_for=parent_window, modal=True)
        self.set_title("Settings")
        self.set_default_size(560, 520)
        self.on_changed = on_settings_changed
        self.parent_window = parent_window
        self.config = load_config()

        # Main Page
        page = Adw.PreferencesPage()
        self.add(page)

        # --- Appearance Group ---
        grp_appearance = Adw.PreferencesGroup(title="Appearance")
        page.add(grp_appearance)

        # App Theme ComboRow
        self.theme_row = Adw.ComboRow(title="App theme")
        self.theme_row.set_subtitle("Select which app theme to display")
        theme_model = Gtk.StringList.new(["Light", "Dark", "Use system setting"])
        self.theme_row.set_model(theme_model)

        theme_map = {"light": 0, "dark": 1, "system": 2}
        self.theme_row.set_selected(theme_map.get(self.config.get("theme", "system"), 2))
        self.theme_row.connect("notify::selected", self._on_theme_changed)
        grp_appearance.add(self.theme_row)

        # Custom App Icon
        self.icon_row = Adw.ActionRow(title="App icon")
        self.icon_row.set_subtitle(self._icon_subtitle())
        btn_choose_icon = Gtk.Button(label="Choose…")
        btn_choose_icon.set_valign(Gtk.Align.CENTER)
        btn_choose_icon.connect("clicked", self._on_choose_icon)
        self.icon_row.add_suffix(btn_choose_icon)
        self.btn_reset_icon = Gtk.Button(label="Reset")
        self.btn_reset_icon.set_valign(Gtk.Align.CENTER)
        self.btn_reset_icon.connect("clicked", self._on_reset_icon)
        self.btn_reset_icon.set_sensitive(bool((self.config.get("custom_icon") or "").strip()))
        self.icon_row.add_suffix(self.btn_reset_icon)
        grp_appearance.add(self.icon_row)

        # Font Expander
        grp_font = Adw.PreferencesGroup(title="Font")
        page.add(grp_font)

        # Font Family Row
        self.font_family_row = Adw.ActionRow(title="Font family")
        self.font_family_entry = Gtk.Entry()
        self.font_family_entry.set_text(self.config.get("font_family", "Consolas"))
        self.font_family_entry.set_valign(Gtk.Align.CENTER)
        self.font_family_entry.connect("changed", self._on_font_changed)
        self.font_family_row.add_suffix(self.font_family_entry)
        grp_font.add(self.font_family_row)

        # Font Size SpinRow
        self.font_size_row = Adw.SpinRow.new_with_range(8, 72, 1)
        self.font_size_row.set_title("Font size")
        self.font_size_row.set_value(self.config.get("font_size", 11))
        self.font_size_row.connect("notify::value", self._on_font_changed)
        grp_font.add(self.font_size_row)

        # Word Wrap Row
        self.wrap_row = Adw.SwitchRow(title="Word wrap")
        self.wrap_row.set_subtitle("Wrap long lines into multiple lines on display")
        self.wrap_row.set_active(self.config.get("word_wrap", True))
        self.wrap_row.connect("notify::active", self._on_wrap_changed)
        grp_font.add(self.wrap_row)

        # --- Startup Group ---
        grp_startup = Adw.PreferencesGroup(title="Startup")
        page.add(grp_startup)

        self.persist_tabs_row = Adw.SwitchRow(title="Persistent tabs")
        self.persist_tabs_row.set_subtitle(
            "Remember open tabs when closing Notepad and restore them next launch"
        )
        self.persist_tabs_row.set_active(self.config.get("persist_tabs", True))
        self.persist_tabs_row.connect("notify::active", self._on_persist_tabs_changed)
        grp_startup.add(self.persist_tabs_row)

        # --- About Group ---
        grp_about = Adw.PreferencesGroup(title="About this app")
        page.add(grp_about)

        about_row = Adw.ActionRow(
            title="Notepad 11.2607.14.0",
            subtitle="Windows 11 Fluent Notepad ported to Linux with GtkSourceView 5"
        )
        about_img = self._make_about_icon()
        about_img.set_pixel_size(36)
        about_row.add_prefix(about_img)
        self._about_img = about_img
        grp_about.add(about_row)

    def _icon_subtitle(self):
        custom = (self.config.get("custom_icon") or "").strip()
        if custom and os.path.exists(custom):
            return os.path.basename(custom)
        return "Default Notepad icon"

    def _make_about_icon(self):
        icon_path = resolve_app_icon_path(self.config)
        if icon_path and os.path.exists(icon_path):
            return Gtk.Image.new_from_file(icon_path)
        if Gtk.IconTheme.get_for_display(
            self.get_display() or Gdk.Display.get_default()
        ).has_icon(APP_ID):
            return Gtk.Image.new_from_icon_name(APP_ID)
        return Gtk.Image.new_from_icon_name("text-editor-symbolic")

    def _on_theme_changed(self, row, pspec):
        idx = row.get_selected()
        idx_map = {0: "light", 1: "dark", 2: "system"}
        self.config["theme"] = idx_map.get(idx, "system")
        save_config(self.config)
        self.on_changed(self.config)

    def _on_font_changed(self, *args):
        self.config["font_family"] = self.font_family_entry.get_text() or "Consolas"
        self.config["font_size"] = int(self.font_size_row.get_value())
        save_config(self.config)
        self.on_changed(self.config)

    def _on_wrap_changed(self, row, pspec):
        self.config["word_wrap"] = row.get_active()
        save_config(self.config)
        self.on_changed(self.config)

    def _on_persist_tabs_changed(self, row, pspec):
        enabled = row.get_active()
        self.config["persist_tabs"] = enabled
        save_config(self.config)
        if not enabled:
            clear_session()
        self.on_changed(self.config)

    def _on_choose_icon(self, button):
        file_dialog = Gtk.FileDialog()
        file_dialog.set_title("Choose App Icon")

        filters = Gio.ListStore.new(Gtk.FileFilter)
        f_img = Gtk.FileFilter()
        f_img.set_name("Image files (*.png, *.svg, *.ico)")
        for pattern in ("*.png", "*.svg", "*.ico", "*.jpg", "*.jpeg", "*.webp"):
            f_img.add_pattern(pattern)
        filters.append(f_img)

        f_all = Gtk.FileFilter()
        f_all.set_name("All Files (*.*)")
        f_all.add_pattern("*")
        filters.append(f_all)

        file_dialog.set_filters(filters)
        file_dialog.open(self, None, self._on_icon_chosen)

    def _on_icon_chosen(self, dialog, result):
        try:
            gfile = dialog.open_finish(result)
            if not gfile:
                return
            path = gfile.get_path()
            if not path:
                return
            stored = store_custom_icon(path)
            if not stored:
                return
            self.config["custom_icon"] = stored
            save_config(self.config)
            # Install into hicolor + desktop before UI refresh so shell/window see it.
            install_custom_icon_theme(stored)
            self.icon_row.set_subtitle(self._icon_subtitle())
            self.btn_reset_icon.set_sensitive(True)
            try:
                if self._about_img is not None:
                    self._about_img.set_from_file(stored)
            except Exception:
                pass
            self.on_changed(self.config)
        except Exception:
            pass

    def _on_reset_icon(self, button):
        self.config["custom_icon"] = ""
        clear_stored_custom_icon()
        save_config(self.config)
        self.icon_row.set_subtitle(self._icon_subtitle())
        self.btn_reset_icon.set_sensitive(False)
        try:
            if self._about_img is not None:
                default_path = resolve_default_icon_path()
                if default_path and os.path.exists(default_path):
                    self._about_img.set_from_file(default_path)
                else:
                    self._about_img.set_from_icon_name(APP_ID)
        except Exception:
            pass
        self.on_changed(self.config)
