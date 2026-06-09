# log-stream-filter

A lightweight CLI tool that filters, colorizes, and highlights log streams in real-time from stdin. Pipe any command's output through it to get instant visual parsing of log levels, patterns, and keywords.

## Features

- Real-time line-by-line processing (zero buffering)
- Auto-detects common log levels: ERROR, WARN, INFO, DEBUG, TRACE
- Custom keyword highlighting with configurable colors
- Regex-based include/exclude filtering
- Line numbering and timestamps
- Supports JSON log parsing (extracts `level` and `message` fields)

## Installation

```bash
# No dependencies needed — pure Python 3.7+
git clone https://github.com/Jivscko/log-stream-filter.git
cd log-stream-filter
chmod +x logfilter.py
```

## Usage

```bash
# Pipe any command through logfilter
tail -f /var/log/syslog | ./logfilter.py

# Filter only errors and warnings
docker logs myapp 2>&1 | ./logfilter.py --level ERROR,WARN

# Exclude noisy patterns
journalctl -f | ./logfilter.py --exclude "healthcheck|heartbeat"

# Highlight custom keywords
kubectl logs deploy/api | ./logfilter.py --highlight "timeout|retry|failed"

# JSON log mode
cat app.json.log | ./logfilter.py --json

# Add line numbers
ping 8.8.8.8 | ./logfilter.py --numbers
```

## Options

| Flag | Description |
|------|-------------|
| `--level LEVELS` | Comma-separated log levels to show (default: all) |
| `--exclude PATTERN` | Regex pattern to exclude lines |
| `--include PATTERN` | Regex pattern to include only matching lines |
| `--highlight WORDS` | Comma-separated keywords to highlight |
| `--json` | Parse JSON log lines and extract level/message |
| `--numbers` | Show line numbers |
| `--no-color` | Disable color output |
| `--context N` | Show N lines of context around matches |

## Examples

```bash
# Monitor nginx access logs, highlight 5xx errors
tail -f /var/log/nginx/access.log | ./logfilter.py --highlight "5[0-9]{2}" --exclude "200"

# Filter Python logging output
python myapp.py 2>&1 | ./logfilter.py --level ERROR,WARNING --highlight "Traceback|Exception"

# Watch Docker compose logs with context
docker-compose logs -f | ./logfilter.py --include "api-gateway" --context 2
```

## License

MIT
