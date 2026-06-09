#!/usr/bin/env python3
"""
log-stream-filter — Real-time log stream filter and colorizer.

Pipe any log-producing command through this tool for instant
level detection, keyword highlighting, and regex-based filtering.

Usage:
    tail -f app.log | python logfilter.py --level ERROR,WARN --highlight timeout
    docker logs myapp 2>&1 | python logfilter.py --json --numbers
"""

import sys
import re
import argparse
import json

# ANSI color codes
COLORS = {
    "red": "\033[91m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "blue": "\033[94m",
    "magenta": "\033[95m",
    "cyan": "\033[96m",
    "white": "\033[97m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "reset": "\033[0m",
}

LEVEL_STYLES = {
    "ERROR": ("red", True),
    "CRITICAL": ("red", True),
    "FATAL": ("red", True),
    "WARN": ("yellow", True),
    "WARNING": ("yellow", True),
    "INFO": ("green", False),
    "DEBUG": ("cyan", False),
    "TRACE": ("dim", False),
}

LEVEL_PATTERN = re.compile(
    r"\b(ERROR|CRITICAL|FATAL|WARN(?:ING)?|INFO|DEBUG|TRACE)\b", re.IGNORECASE
)

JSON_LEVEL_KEYS = ("level", "severity", "log_level", "loglevel", "lvl")


def colorize(text, color, bold=False):
    """Wrap text in ANSI color codes."""
    prefix = COLORS.get(color, "")
    if bold:
        prefix = COLORS["bold"] + prefix
    return f"{prefix}{text}{COLORS['reset']}"


def detect_level(line):
    """Detect the log level from a line of text."""
    match = LEVEL_PATTERN.search(line)
    if match:
        return match.group(1).upper().replace("WARNING", "WARN")
    return None


def extract_json_fields(line):
    """Try to parse as JSON and return (level, message)."""
    try:
        data = json.loads(line.strip())
        level = None
        for key in JSON_LEVEL_KEYS:
            if key in data:
                level = str(data[key]).upper()
                break
        message = data.get("message", data.get("msg", line.strip()))
        return level, str(message) if not isinstance(message, str) else message
    except (json.JSONDecodeError, AttributeError):
        return None, line.strip()


def highlight_keywords(text, keywords, color="magenta"):
    """Highlight all occurrences of keywords in text."""
    if not keywords:
        return text
    for kw in keywords:
        pattern = re.compile(re.escape(kw), re.IGNORECASE)
        colored = colorize(kw, color, bold=True)
        text = pattern.sub(colored, text)
    return text


def colorize_level(text, level):
    """Colorize the log level portion of a line."""
    if level and level in LEVEL_STYLES:
        color, bold = LEVEL_STYLES[level]
        pattern = re.compile(re.escape(level), re.IGNORECASE)
        text = pattern.sub(colorize(level, color, bold), text, count=1)
    return text


def build_parser():
    p = argparse.ArgumentParser(
        description="Filter and colorize log streams in real-time.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  tail -f app.log | logfilter.py --level ERROR,WARN
  docker logs api 2>&1 | logfilter.py --json --highlight timeout
  journalctl -f | logfilter.py --exclude healthcheck
        """,
    )
    p.add_argument("--level", help="Comma-separated levels to show (e.g. ERROR,WARN)")
    p.add_argument("--exclude", help="Regex pattern to exclude lines")
    p.add_argument("--include", help="Regex pattern to include only matching lines")
    p.add_argument("--highlight", help="Comma-separated keywords to highlight")
    p.add_argument("--json", action="store_true", help="Parse JSON log lines")
    p.add_argument("--numbers", action="store_true", help="Show line numbers")
    p.add_argument("--no-color", action="store_true", help="Disable colors")
    p.add_argument("--context", type=int, default=0, help="Lines of context around matches")
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()

    # Disable colors if requested or not a terminal
    use_color = not args.no_color and sys.stdout.isatty()
    if not use_color:
        # Strip all ANSI codes
        for key in COLORS:
            COLORS[key] = ""

    allowed_levels = None
    if args.level:
        allowed_levels = set(l.strip().upper() for l in args.level.split(","))

    exclude_re = re.compile(args.exclude) if args.exclude else None
    include_re = re.compile(args.include) if args.include else None
    keywords = [kw.strip() for kw in args.highlight.split(",")] if args.highlight else None

    # Context buffer
    context_buf = []
    context_after = 0
    context_lines_left = 0

    line_num = 0
    try:
        for raw_line in sys.stdin:
            line_num += 1
            line = raw_line.rstrip("\n\r")
            original_line = line

            # JSON mode: extract level and message
            json_level = None
            if args.json:
                json_level, message = extract_json_fields(line)
                line = message

            # Detect level
            level = json_level or detect_level(line)

            # Apply level filter
            if allowed_levels and level and level not in allowed_levels:
                # But check if keywords still match — let those through
                if keywords:
                    kw_match = any(
                        re.search(re.escape(kw), line, re.IGNORECASE) for kw in keywords
                    )
                    if not kw_match:
                        continue
                else:
                    continue

            # Apply exclude filter
            if exclude_re and exclude_re.search(line):
                continue

            # Apply include filter
            if include_re and not include_re.search(line):
                continue

            # Context handling
            if args.context > 0:
                if include_re and include_re.search(original_line):
                    context_after = args.context
                    # Flush buffered context before
                    for ctx_line in context_buf:
                        print(ctx_line)
                    context_buf.clear()
                elif context_after > 0:
                    context_after -= 1
                else:
                    if context_buf:
                        context_buf.clear()
                    continue

            # Build output
            parts = []
            if args.numbers:
                num_str = f"{line_num:>6}"
                parts.append(colorize(num_str, "dim"))

            # Colorize level
            display_line = colorize_level(line, level)

            # Highlight keywords
            if keywords:
                display_line = highlight_keywords(display_line, keywords)

            parts.append(display_line)
            output = " ".join(parts)

            if context_after > 0:
                print(output)
            elif args.context > 0 and include_re:
                context_buf.append(output)
                if len(context_buf) > args.context:
                    context_buf.pop(0)
            else:
                print(output, flush=True)

    except KeyboardInterrupt:
        pass
    except BrokenPipeError:
        # Handle pipe closed (e.g. | head)
        devnull = open(os.devnull, "w")
        sys.stdout = devnull
        sys.exit(0)


if __name__ == "__main__":
    main()
