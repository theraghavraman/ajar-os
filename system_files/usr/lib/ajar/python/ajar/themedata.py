"""Theme Center data: the colour themes Ajar ships, and the files made from them.

Each theme is Ajar's own version of a popular open-source colour palette.
Only the colours come from the palette projects (all MIT-licensed, see
LICENSES.md); the colour schemes, GTK styles and wallpapers are generated
here, so no third-party artwork is copied. Palettes were taken from each
project's official palette file on Dec 28 2026:

- Catppuccin: github.com/catppuccin/palette (palette.json), Latte and Mocha
- Nord: nordtheme.com/docs/colors-and-palettes
- Dracula: spec.draculatheme.com (dark only; Dracula has no official light palette)
- Gruvbox: github.com/morhetz/gruvbox (colors/gruvbox.vim)
- Tokyo Night: github.com/folke/tokyonight.nvim (extras, Night and Day)
- Rosé Pine: github.com/rose-pine/palette (palette.json), Main and Dawn
- Everforest: github.com/sainnhe/everforest (palette.md), medium contrast
"""
import os

# Roles used everywhere below:
#   bg       window background          bg2     content (lists, text boxes)
#   surface  buttons, cards, headers     fg      main text
#   muted    secondary text              accent  selection, focus, links
#   accent_fg text on the accent colour
#   red/orange/yellow/green              status colours
#   gnome    the nearest GNOME accent colour name
THEMES = {
    "ajar": {
        "name": "Ajar",
        "credit": "Ajar's own colours",
        "light": dict(bg="#eff0f1", bg2="#ffffff", surface="#e3e5e7", fg="#232629", muted="#707d8a",
                      accent="#2f6fb0", accent_fg="#ffffff", red="#c0392b", orange="#d97706",
                      yellow="#b7950b", green="#27ae60", gnome="blue"),
        "dark": dict(bg="#1b2733", bg2="#14202b", surface="#26364a", fg="#e8eef5", muted="#9fb0c3",
                     accent="#ffd27a", accent_fg="#14263a", red="#ef5350", orange="#ffa726",
                     yellow="#ffd27a", green="#66bb6a", gnome="yellow"),
    },
    "catppuccin": {
        "name": "Catppuccin",
        "credit": "Catppuccin palette (MIT): Latte and Mocha",
        "light": dict(bg="#eff1f5", bg2="#e6e9ef", surface="#ccd0da", fg="#4c4f69", muted="#6c6f85",
                      accent="#8839ef", accent_fg="#eff1f5", red="#d20f39", orange="#fe640b",
                      yellow="#df8e1d", green="#40a02b", gnome="purple"),
        "dark": dict(bg="#1e1e2e", bg2="#181825", surface="#313244", fg="#cdd6f4", muted="#a6adc8",
                     accent="#cba6f7", accent_fg="#1e1e2e", red="#f38ba8", orange="#fab387",
                     yellow="#f9e2af", green="#a6e3a1", gnome="purple"),
    },
    "nord": {
        "name": "Nord",
        "credit": "Nord palette (MIT): Snow Storm and Polar Night",
        "light": dict(bg="#eceff4", bg2="#e5e9f0", surface="#d8dee9", fg="#2e3440", muted="#4c566a",
                      accent="#5e81ac", accent_fg="#eceff4", red="#bf616a", orange="#d08770",
                      yellow="#ebcb8b", green="#a3be8c", gnome="blue"),
        "dark": dict(bg="#2e3440", bg2="#3b4252", surface="#434c5e", fg="#eceff4", muted="#d8dee9",
                     accent="#88c0d0", accent_fg="#2e3440", red="#bf616a", orange="#d08770",
                     yellow="#ebcb8b", green="#a3be8c", gnome="teal"),
    },
    "dracula": {
        "name": "Dracula",
        "credit": "Dracula palette (MIT); dark only",
        "dark": dict(bg="#282a36", bg2="#21222c", surface="#44475a", fg="#f8f8f2", muted="#6272a4",
                     accent="#bd93f9", accent_fg="#282a36", red="#ff5555", orange="#ffb86c",
                     yellow="#f1fa8c", green="#50fa7b", gnome="purple"),
    },
    "gruvbox": {
        "name": "Gruvbox",
        "credit": "Gruvbox palette (MIT)",
        "light": dict(bg="#fbf1c7", bg2="#f9f5d7", surface="#ebdbb2", fg="#3c3836", muted="#7c6f64",
                      accent="#076678", accent_fg="#fbf1c7", red="#9d0006", orange="#af3a03",
                      yellow="#b57614", green="#79740e", gnome="teal"),
        "dark": dict(bg="#282828", bg2="#1d2021", surface="#3c3836", fg="#ebdbb2", muted="#a89984",
                     accent="#fabd2f", accent_fg="#282828", red="#fb4934", orange="#fe8019",
                     yellow="#fabd2f", green="#b8bb26", gnome="yellow"),
    },
    "tokyo-night": {
        "name": "Tokyo Night",
        "credit": "Tokyo Night palette (Apache-2.0): Day and Night",
        "light": dict(bg="#e1e2e7", bg2="#d0d5e3", surface="#c4c8da", fg="#3760bf", muted="#6172b0",
                      accent="#2e7de9", accent_fg="#e1e2e7", red="#f52a65", orange="#b15c00",
                      yellow="#8c6c3e", green="#587539", gnome="blue"),
        "dark": dict(bg="#1a1b26", bg2="#16161e", surface="#292e42", fg="#c0caf5", muted="#a9b1d6",
                     accent="#7aa2f7", accent_fg="#1a1b26", red="#f7768e", orange="#ff9e64",
                     yellow="#e0af68", green="#9ece6a", gnome="blue"),
    },
    "rose-pine": {
        "name": "Rosé Pine",
        "credit": "Rosé Pine palette (MIT): Dawn and Main",
        "light": dict(bg="#faf4ed", bg2="#fffaf3", surface="#f2e9e1", fg="#464261", muted="#797593",
                      accent="#907aa9", accent_fg="#faf4ed", red="#b4637a", orange="#d7827e",
                      yellow="#ea9d34", green="#286983", gnome="purple"),
        "dark": dict(bg="#191724", bg2="#1f1d2e", surface="#26233a", fg="#e0def4", muted="#908caa",
                     accent="#ebbcba", accent_fg="#191724", red="#eb6f92", orange="#ebbcba",
                     yellow="#f6c177", green="#9ccfd8", gnome="pink"),
    },
    "everforest": {
        "name": "Everforest",
        "credit": "Everforest palette (MIT), medium contrast",
        "light": dict(bg="#fdf6e3", bg2="#f4f0d9", surface="#e6e2cc", fg="#5c6a72", muted="#829181",
                      accent="#8da101", accent_fg="#fdf6e3", red="#f85552", orange="#f57d26",
                      yellow="#dfa000", green="#8da101", gnome="green"),
        "dark": dict(bg="#2d353b", bg2="#232a2e", surface="#3d484d", fg="#d3c6aa", muted="#9da9a0",
                     accent="#a7c080", accent_fg="#2d353b", red="#e67e80", orange="#e69875",
                     yellow="#dbbc7f", green="#a7c080", gnome="green"),
    },
}

ICONS = {"light": "Papirus-Light", "dark": "Papirus-Dark"}
ICONS_AJAR = {"light": "breeze", "dark": "breeze-dark"}
CURSORS = {"light": "breeze_cursors", "dark": "Breeze_Light"}
FONTS = {
    "noto": ("Noto Sans", "Noto Sans Mono"),
    "plex": ("IBM Plex Sans", "IBM Plex Mono"),
    "adwaita": ("Adwaita Sans", "Adwaita Mono"),
}
WALLPAPER_DIR = "/usr/share/backgrounds/ajar"
COLOR_SCHEME_DIR = "/usr/share/color-schemes"
GTK_DIR = "/usr/share/ajar/themes"


def modes(theme_id):
    return [m for m in ("light", "dark") if m in THEMES[theme_id]]


def palette(theme_id, mode):
    t = THEMES[theme_id]
    return t.get(mode) or t.get("dark") or t["light"]


def scheme_name(theme_id, mode):
    return "Ajar" + "".join(p.capitalize() for p in theme_id.split("-")) + mode.capitalize()


def wallpaper_path(theme_id, mode):
    return f"{WALLPAPER_DIR}/{theme_id}-{mode}.svg"


# ------------------------------------------------------------------ colours
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in rgb)


def mix(a, b, t):
    """Blend colour a toward colour b by t (0..1)."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def _kde(h):
    return ",".join(str(c) for c in _rgb(h))


# ------------------------------------------------------------- generators
def kde_colors(theme_id, mode):
    """A KDE colour scheme (.colors); KDE also passes it on to GTK apps."""
    p = palette(theme_id, mode)
    name = f"Ajar {THEMES[theme_id]['name']} {mode.capitalize()}"
    common = dict(
        ForegroundNormal=p["fg"], ForegroundInactive=p["muted"], ForegroundActive=p["accent"],
        ForegroundLink=p["accent"], ForegroundVisited=mix(p["accent"], p["fg"], 0.4),
        ForegroundNegative=p["red"], ForegroundNeutral=p["orange"], ForegroundPositive=p["green"],
        DecorationFocus=p["accent"], DecorationHover=mix(p["accent"], p["bg"], 0.3))
    sets = {
        "View": dict(BackgroundNormal=p["bg2"], BackgroundAlternate=mix(p["bg2"], p["surface"], 0.4)),
        "Window": dict(BackgroundNormal=p["bg"], BackgroundAlternate=mix(p["bg"], p["surface"], 0.5)),
        "Button": dict(BackgroundNormal=p["surface"], BackgroundAlternate=mix(p["surface"], p["bg"], 0.5)),
        "Header": dict(BackgroundNormal=mix(p["bg"], p["surface"], 0.5), BackgroundAlternate=p["bg"]),
        "Tooltip": dict(BackgroundNormal=p["surface"], BackgroundAlternate=p["bg"]),
        "Complementary": dict(BackgroundNormal=p["bg2"], BackgroundAlternate=p["bg"]),
        "Selection": dict(BackgroundNormal=p["accent"], BackgroundAlternate=mix(p["accent"], p["bg"], 0.3),
                          ForegroundNormal=p["accent_fg"], ForegroundInactive=mix(p["accent_fg"], p["accent"], 0.3),
                          ForegroundActive=p["accent_fg"], ForegroundLink=p["accent_fg"],
                          ForegroundVisited=p["accent_fg"]),
    }
    out = []
    for section, vals in sets.items():
        merged = dict(common)
        merged.update(vals)
        out.append(f"[Colors:{section}]")
        out += [f"{k}={_kde(v)}" for k, v in sorted(merged.items())]
        out.append("")
    out += ["[General]", f"ColorScheme={scheme_name(theme_id, mode)}", f"Name={name}",
            "shadeSortColumn=true", "", "[KDE]", "contrast=4", "",
            "[WM]", f"activeBackground={_kde(mix(p['bg'], p['surface'], 0.5))}",
            f"activeForeground={_kde(p['fg'])}", f"inactiveBackground={_kde(p['bg'])}",
            f"inactiveForeground={_kde(p['muted'])}", f"activeBlend={_kde(p['fg'])}",
            f"inactiveBlend={_kde(p['muted'])}", ""]
    return "\n".join(out)


def gtk_css(theme_id, mode):
    """Named colours read by GTK 4 / libadwaita apps and by adw-gtk3 (GTK 3)."""
    p = palette(theme_id, mode)
    side = mix(p["bg"], p["surface"], 0.35)
    names = dict(
        accent_color=p["accent"], accent_bg_color=p["accent"], accent_fg_color=p["accent_fg"],
        window_bg_color=p["bg"], window_fg_color=p["fg"], view_bg_color=p["bg2"], view_fg_color=p["fg"],
        headerbar_bg_color=side, headerbar_fg_color=p["fg"], headerbar_backdrop_color=p["bg"],
        sidebar_bg_color=side, sidebar_fg_color=p["fg"], secondary_sidebar_bg_color=side,
        card_bg_color=p["surface"], card_fg_color=p["fg"], dialog_bg_color=p["bg"], dialog_fg_color=p["fg"],
        popover_bg_color=p["surface"], popover_fg_color=p["fg"], thumbnail_bg_color=p["surface"],
        destructive_color=p["red"], destructive_bg_color=p["red"], destructive_fg_color=p["accent_fg"],
        success_color=p["green"], success_bg_color=p["green"], warning_color=p["orange"],
        warning_bg_color=p["orange"], error_color=p["red"], error_bg_color=p["red"])
    lines = [f"/* Ajar Theme Center: {THEMES[theme_id]['name']} {mode}. Made by Ajar; remove to undo. */"]
    lines += [f"@define-color {k} {v};" for k, v in names.items()]
    return "\n".join(lines) + "\n"


def wallpaper_svg(theme_id, mode):
    """Ajar's own abstract wallpaper in the theme's colours: layered hills
    under a door of light (the Ajar logo idea). Original artwork, CC-BY-SA-4.0."""
    p = palette(theme_id, mode)
    w, h = 3840, 2160
    top, bottom = mix(p["bg"], p["surface"], 0.2), p["bg2"]
    layers = [(p["surface"], 0.9, 1250, 230), (mix(p["accent"], p["bg"], 0.55), 0.8, 1480, 200),
              (mix(p["green"], p["bg"], 0.5), 0.75, 1700, 170), (mix(p["red"], p["bg"], 0.6), 0.7, 1900, 140)]
    paths = []
    for i, (col, op, y, amp) in enumerate(layers):
        x0 = i * 260
        d = (f"M0,{y} C{900 + x0},{y - amp} {1700 - x0},{y + amp} {2600 + x0 // 2},{y - amp // 2} "
             f"S{3500},{y + amp // 3} {w},{y - amp // 4} L{w},{h} L0,{h} Z")
        paths.append(f'<path d="{d}" fill="{col}" fill-opacity="{op}"/>')
    light = p["accent"]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Ajar wallpaper: {THEMES[theme_id]['name']} {mode}. Original artwork made by Ajar's Theme Center, CC-BY-SA-4.0. -->
<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/>
    </linearGradient>
    <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{light}" stop-opacity="0.55"/><stop offset="1" stop-color="{light}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="{w}" height="{h}" fill="url(#sky)"/>
  <polygon points="2784,860 2908,860 3420,1700 2420,1700" fill="url(#beam)"/>
  <polygon points="2784,352 2908,312 2908,850 2784,822" fill="{light}" fill-opacity="0.85"/>
  <rect x="2620" y="300" width="300" height="560" rx="14" fill="none" stroke="{p['fg']}" stroke-opacity="0.3" stroke-width="14"/>
  <polygon points="2632,312 2780,350 2780,820 2632,850" fill="{p['fg']}" fill-opacity="0.2"/>
  {''.join(paths)}
</svg>
"""


def build(root="/"):
    """Write every generated file into the image (called by build_files/themes.sh)."""
    made = []
    for tid in THEMES:
        for mode in modes(tid):
            for path, text in ((f"{COLOR_SCHEME_DIR}/{scheme_name(tid, mode)}.colors", kde_colors(tid, mode)),
                               (f"{GTK_DIR}/{tid}/{mode}/gtk.css", gtk_css(tid, mode)),
                               (wallpaper_path(tid, mode), wallpaper_svg(tid, mode))):
                full = os.path.join(root, path.lstrip("/"))
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w") as f:
                    f.write(text)
                made.append(path)
    return made


if __name__ == "__main__":
    import sys
    for p in build(sys.argv[1] if len(sys.argv) > 1 else "/"):
        print(p)
