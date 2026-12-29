"""Keyboard editor for a build plan. Editing and previewing never start a build."""

import os
import shutil
import unicodedata
from dataclasses import replace
from textwrap import wrap

from tools.build import BRIDGES, ENGINES, EXTRAS, GOOGLE, OPTIONS, VERSIONS, available


def _width(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _clip(text, width):
    if _width(text) <= width:
        return text
    text = text[:width]
    while text and _width(text) >= width:
        text = text[:-1]
    return text + "…"


def _image_lines(image, width):
    """Keep component names together in narrow confirmation screens."""
    while len(image) > width:
        split = image.rfind("_", width // 2, width + 1)
        if split < 0:
            split = width
        yield image[:split]
        image = image[split:]
    yield image


def _rows(plan, zh):
    packages = available(plan.android, plan.arch)
    rows = [
        ("Android", VERSIONS, plan.android),
        ("构建引擎" if zh else "Engine", ENGINES, plan.engine),
    ]
    for label, group in (
        ("Google 服务" if zh else "Google apps", GOOGLE),
        ("ARM 转译" if zh else "ARM bridge", BRIDGES),
    ):
        choices = tuple(key for key in group if key in packages)
        if choices:
            current = next((key for key in choices if key in plan.selected), "")
            rows.append((label, ("", *choices), current))
    for key in EXTRAS:
        if key in packages:
            rows.append((OPTIONS[key][0], ("", key), key if key in plan.selected else ""))
    return rows


def _change(plan, row, direction):
    _, choices, current = row
    new = choices[(choices.index(current) + direction) % len(choices)]
    if choices == VERSIONS:
        allowed = available(new, plan.arch)
        return replace(plan, android=new, selected=plan.selected.intersection(allowed))
    if choices == ENGINES:
        return replace(plan, engine=new)
    selected = plan.selected.difference(choices)
    return replace(plan, selected=selected.union([new]) if new else selected)


def _value(row, zh, compact=False):
    _, choices, current = row
    if choices == ENGINES:
        return current.title()
    if choices == VERSIONS:
        if compact:
            return current.replace(".0.0_64only", "_64only")
        return current.replace("_64only", "  ·  仅 64 位" if zh else "  ·  64-bit only")
    if choices[1] in EXTRAS:
        if current:
            return "●  开启" if zh else "●  On"
        return "○  关闭" if zh else "○  Off"
    if current:
        if compact and current == "ndk":
            return "NDK"
        return OPTIONS[current][0]
    if choices[1] in BRIDGES:
        return "镜像默认" if zh else "Image default"
    return "不安装" if zh else "None"


def _hint(row, packages, zh):
    _, choices, current = row
    if choices == VERSIONS:
        return "切换版本时，仅保留兼容的组件" if zh else "Changing Android keeps compatible components."
    if choices == ENGINES:
        if not shutil.which(current):
            return f"未找到 {current}，构建前请先安装" if zh else f"Install {current} before building."
        return "选择本机的容器引擎" if zh else "Select a local container engine."
    keys = [current] if current else choices[1:]
    hint = "  /  ".join(packages[key].label for key in keys)
    if choices[1] == "magisk":
        hint += "  ·  系统模式，包含管理器" if zh else "  ·  System install with manager"
    return hint


def _palette(curses):
    bold = curses.A_BOLD
    if not curses.has_colors() or os.getenv("NO_COLOR"):
        return bold, 0, curses.A_REVERSE, bold, curses.A_REVERSE
    curses.use_default_colors()
    colors = [(80, -1), (246, -1), (231, 24), (114, -1), (16, 80)]
    if curses.COLORS < 256:
        colors = [(6, -1), (7, -1), (0, 6), (2, -1), (0, 6)]
    for index, pair in enumerate(colors, 1):
        curses.init_pair(index, *pair)
    return tuple(curses.color_pair(i) | (0 if i == 2 else bold) for i in range(1, 6))


def _draw(screen, plan, rows, cursor, review, notice, zh, dry_run, palette):
    import curses

    accent, muted, focus, active, button = palette
    height, columns = screen.getmaxyx()
    width = min(columns - 4, 76)
    screen.erase()
    if height < len(rows) + 7 or width < 36:
        message = "请放大终端 · Q 退出" if zh else "Resize terminal · Q to quit"
        if columns > 2:
            screen.addstr(0, 0, _clip(message, columns - 1))
        return False

    footer = min(height - 1, max(len(rows) + 10, 16))
    top = (height - footer - 1) // 2
    left = (columns - width) // 2
    compact = height < len(rows) + 10
    packages = available(plan.android, plan.arch)

    def put(y, x, text, attr=0):
        if 0 <= y <= footer and 0 <= x < width:
            screen.addstr(top + y, left + x, _clip(text, width - x), attr)

    put(0, 0, "ReDroid", accent)
    title = ("确认配置" if zh else "Review") if review else ("镜像构建" if zh else "Image builder")
    put(0, 10, title, curses.A_BOLD)
    badge = plan.arch
    if dry_run:
        badge = ("仅预览" if zh else "Preview") + ("  ·  " + badge if width >= 46 else "")
    put(0, max(24, width - _width(badge)), badge, muted)
    put(1, 0, "─" * width, muted)

    if review:
        put(2 if compact else 3, 0, f"Android {plan.android}  ·  {plan.engine.title()}", curses.A_BOLD)
        labels = [packages[key].label for key in plan.components]
        if not labels:
            labels.append("原版镜像" if zh else "Base image only")
        y = 3 if compact else 5
        for label in labels:
            put(y, 1, "✓", active)
            put(y, 4, label)
            y += 1
        y += 1
        lines = list(_image_lines(plan.image, width))
        room = footer - y
        if len(lines) > room:
            lines[room - 1 :] = ["".join(lines[room - 1 :])]
        for line in lines:
            put(y, 0, line, accent)
            y += 1
        command = wrap(plan.command(), width, break_on_hyphens=False)
        if y + len(command) <= footer:
            if y + len(command) < footer:
                y += 1
            for line in command:
                put(y, 0, line)
                y += 1
        action = ("仅预览" if zh else "Preview") if dry_run else ("开始构建" if zh else "Build")
        keys = "Esc 修改   Q 退出" if zh else "Esc Edit   Q Quit"
    else:
        for i, row in enumerate(rows):
            label, _, current = row
            y = i + 2 + ((1 if compact else 2) if i >= 2 else 0)
            selected = i == cursor
            if selected:
                put(y, 0, " " * width, focus)
            put(y, 1, ("› " if selected else "  ") + label, focus if selected else 0)
            value = _value(row, zh, width < 54)
            style = active if current in plan.selected else (0 if current else muted)
            x = width // 2
            if selected:
                put(y, x, "‹  " + _clip(value, width - x - 6), focus)
                put(y, width - 2, "›", focus)
            else:
                put(y, x + 3, value, style)
        count = len(plan.selected)
        put(
            4 if compact else 5,
            0,
            f"组件  ·  {count} 项" if zh else f"Components  ·  {count} selected",
            accent,
        )
        if not compact or footer > len(rows) + 6:
            put(footer - 4, 0, notice or _hint(rows[cursor], packages, zh), accent if notice else muted)
        put(
            footer - 3, 0, (notice if compact and footer == len(rows) + 6 else "") or "─" * width, muted
        )
        put(footer - 2, 0, plan.image, curses.A_BOLD)
        action = "核对配置" if zh else "Review"
        keys = "↑↓ 选择   ←→ 切换   Q 退出" if zh else "↑↓ Move   ←→ Change   Q Quit"
        if width < 48:
            keys = "↑↓   ←→   Q"
    put(footer, 0, f" Enter  {action} ", button)
    put(footer, width - _width(keys), keys, muted)
    return True


def _edit(screen, plan, language, dry_run):
    import curses

    zh = language == "zh"
    try:
        curses.curs_set(0)
    except curses.error:
        pass  # Some terminals do not support hiding the cursor.
    curses.set_escdelay(40)
    palette = _palette(curses)
    cursor = 0
    review = False
    notice = ""
    while True:
        rows = _rows(plan, zh)
        ready = _draw(screen, plan, rows, cursor, review, notice, zh, dry_run, palette)
        key = screen.getch()
        if key in (ord("q"), ord("Q"), 3):
            return None
        if key == 27:
            if not review:
                return None
            review = False
        elif not ready or key == curses.KEY_RESIZE:
            continue
        elif key in (10, 13, curses.KEY_ENTER):
            if review:
                return plan
            review = True
        elif review:
            if key in (curses.KEY_LEFT, curses.KEY_BACKSPACE, 127):
                review = False
        elif key in (curses.KEY_UP, ord("k"), curses.KEY_BTAB, curses.KEY_DOWN, ord("j"), 9):
            delta = -1 if key in (curses.KEY_UP, ord("k"), curses.KEY_BTAB) else 1
            cursor = (cursor + delta) % len(rows)
            notice = ""
        elif key in (curses.KEY_LEFT, ord("h"), curses.KEY_RIGHT, ord("l"), ord(" ")):
            delta = -1 if key in (curses.KEY_LEFT, ord("h")) else 1
            updated = _change(plan, rows[cursor], delta)
            notice = ""
            if cursor == 0:
                removed = [OPTIONS[k][0] for k in plan.components if k not in updated.selected]
                if removed:
                    notice = ("已移除不兼容项  " if zh else "Removed  ") + ", ".join(removed)
            plan = updated


def choose(plan, language, dry_run=False):
    try:
        import curses
    except ImportError as error:
        raise ValueError("The menu requires Python curses. See --help for CLI options.") from error
    try:
        return curses.wrapper(_edit, plan, language, dry_run)
    except curses.error as error:
        raise ValueError(f"Terminal error ({error}). Check TERM or use --help.") from error
