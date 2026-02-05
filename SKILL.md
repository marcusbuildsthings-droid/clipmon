# SKILL.md - clipmon

Clipboard monitor with history tracking for AI agents and automation.

## Quick Reference

| Task | Command |
|------|---------|
| Get clipboard | `clipmon get` |
| Set clipboard | `clipmon set "text"` |
| View history | `clipmon history --json` |
| Search history | `clipmon history --search "term" --json` |
| Get entry | `clipmon show <id> --json` |
| Copy from history | `clipmon copy <id>` |
| Watch changes | `clipmon watch --json` |
| Save current | `clipmon save` |

## Common Patterns

### Get current clipboard
```bash
clipmon get --json
# {"content": "clipboard text", "length": 14}
```

### Set clipboard from string
```bash
clipmon set "Hello, world!"
```

### Set from stdin (for piping)
```bash
echo "piped content" | clipmon set --stdin
```

### Search history
```bash
clipmon history --search "api_key" --limit 10 --json
```

### Copy old entry back to clipboard
```bash
# First find the entry
clipmon history --json | jq '.[] | select(.content | contains("target"))'

# Then copy by ID
clipmon copy 42
```

### Watch for changes (automation)
```bash
# Outputs JSON line on each change
clipmon watch --json --interval 0.5
# {"event": "change", "id": 123, "content": "...", "length": 50, "timestamp": 1234567890}
```

### Get history entry by ID
```bash
clipmon show 42 --json
# {"id": 42, "content": "full content here", "timestamp": ..., "source": "watch"}
```

## JSON Output Schema

### history command
```json
[
  {
    "id": 1,
    "content": "full content",
    "timestamp": 1234567890.123,
    "datetime": "2026-02-05T08:00:00",
    "source": "watch|manual",
    "preview": "truncated to 100 chars..."
  }
]
```

### stats command
```json
{
  "total_entries": 42,
  "total_size_bytes": 12345,
  "oldest": "2026-02-01T10:00:00",
  "newest": "2026-02-05T08:00:00",
  "db_path": "/path/to/history.db"
}
```

## Exit Codes

- `0`: Success
- `1`: Error (entry not found, clipboard operation failed, etc.)

## Notes

- History automatically deduplicates consecutive identical entries
- Watch mode polls at configurable interval (default 1s)
- Database stored in platform-specific app data directory
- Use `--json` for all programmatic access
