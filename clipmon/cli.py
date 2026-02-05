"""CLI for clipmon - clipboard monitor with history."""

import json
import sys
import time
from typing import Optional

import click

from . import __version__
from .clipboard import (
    get_clipboard,
    set_clipboard,
    add_to_history,
    get_history,
    get_entry,
    delete_entry,
    clear_history,
    get_stats,
    init_db,
)


def output_json(data):
    """Output data as JSON."""
    click.echo(json.dumps(data, indent=2))


def output_entry(entry: dict, full: bool = False):
    """Output a history entry."""
    ts = entry["datetime"][:19].replace("T", " ")
    content = entry["content"] if full else entry["preview"]
    click.echo(f"[{entry['id']}] {ts} ({entry['source']})")
    click.echo(f"    {content}")


@click.group()
@click.version_option(version=__version__)
def main():
    """Clipboard monitor with history tracking.
    
    Track clipboard changes, maintain history, and quickly access past clips.
    """
    pass


@main.command("get")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def cmd_get(as_json: bool):
    """Get current clipboard content."""
    content = get_clipboard()
    
    if as_json:
        output_json({"content": content, "length": len(content)})
    else:
        click.echo(content)


@main.command("set")
@click.argument("content", required=False)
@click.option("--file", "-f", type=click.Path(exists=True), help="Read content from file")
@click.option("--stdin", "-i", is_flag=True, help="Read content from stdin")
@click.option("--save", "-s", is_flag=True, help="Also save to history")
def cmd_set(content: Optional[str], file: Optional[str], stdin: bool, save: bool):
    """Set clipboard content.
    
    Content can be provided as argument, from file, or stdin.
    """
    if stdin:
        content = sys.stdin.read()
    elif file:
        with open(file, "r") as f:
            content = f.read()
    elif content is None:
        raise click.UsageError("Must provide content, --file, or --stdin")
    
    if set_clipboard(content):
        if save:
            add_to_history(content, source="manual")
        click.echo(f"Clipboard set ({len(content)} chars)")
    else:
        click.echo("Failed to set clipboard", err=True)
        sys.exit(1)


@main.command("history")
@click.option("--limit", "-n", default=20, help="Number of entries to show")
@click.option("--search", "-s", help="Search in history")
@click.option("--full", "-f", is_flag=True, help="Show full content")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def cmd_history(limit: int, search: Optional[str], full: bool, as_json: bool):
    """Show clipboard history."""
    entries = get_history(limit=limit, search=search)
    
    if as_json:
        output_json(entries)
    elif not entries:
        click.echo("No history entries")
    else:
        for entry in entries:
            output_entry(entry, full=full)
            click.echo()


@main.command("show")
@click.argument("entry_id", type=int)
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def cmd_show(entry_id: int, as_json: bool):
    """Show a specific history entry."""
    entry = get_entry(entry_id)
    
    if entry is None:
        click.echo(f"Entry {entry_id} not found", err=True)
        sys.exit(1)
    
    if as_json:
        output_json(entry)
    else:
        click.echo(entry["content"])


@main.command("copy")
@click.argument("entry_id", type=int)
def cmd_copy(entry_id: int):
    """Copy a history entry back to clipboard."""
    entry = get_entry(entry_id)
    
    if entry is None:
        click.echo(f"Entry {entry_id} not found", err=True)
        sys.exit(1)
    
    if set_clipboard(entry["content"]):
        click.echo(f"Copied entry {entry_id} to clipboard ({len(entry['content'])} chars)")
    else:
        click.echo("Failed to set clipboard", err=True)
        sys.exit(1)


@main.command("delete")
@click.argument("entry_id", type=int)
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation")
def cmd_delete(entry_id: int, yes: bool):
    """Delete a history entry."""
    entry = get_entry(entry_id)
    
    if entry is None:
        click.echo(f"Entry {entry_id} not found", err=True)
        sys.exit(1)
    
    if not yes:
        preview = entry["content"][:50] + ("..." if len(entry["content"]) > 50 else "")
        if not click.confirm(f"Delete entry {entry_id}: '{preview}'?"):
            return
    
    if delete_entry(entry_id):
        click.echo(f"Deleted entry {entry_id}")
    else:
        click.echo("Failed to delete entry", err=True)
        sys.exit(1)


@main.command("clear")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation")
def cmd_clear(yes: bool):
    """Clear all clipboard history."""
    stats = get_stats()
    count = stats["total_entries"]
    
    if count == 0:
        click.echo("History is already empty")
        return
    
    if not yes:
        if not click.confirm(f"Delete all {count} history entries?"):
            return
    
    deleted = clear_history()
    click.echo(f"Cleared {deleted} entries from history")


@main.command("watch")
@click.option("--interval", "-i", default=1.0, help="Check interval in seconds")
@click.option("--save/--no-save", default=True, help="Save changes to history")
@click.option("--quiet", "-q", is_flag=True, help="Don't print changes")
@click.option("--json", "as_json", is_flag=True, help="Output changes as JSON")
def cmd_watch(interval: float, save: bool, quiet: bool, as_json: bool):
    """Watch clipboard for changes.
    
    Monitors the clipboard and optionally saves changes to history.
    Press Ctrl+C to stop.
    """
    if not quiet and not as_json:
        click.echo(f"Watching clipboard (interval: {interval}s, save: {save})")
        click.echo("Press Ctrl+C to stop\n")
    
    last_content = get_clipboard()
    
    try:
        while True:
            time.sleep(interval)
            current = get_clipboard()
            
            if current != last_content and current.strip():
                if save:
                    entry_id = add_to_history(current, source="watch")
                else:
                    entry_id = None
                
                if not quiet:
                    if as_json:
                        output_json({
                            "event": "change",
                            "id": entry_id,
                            "content": current,
                            "length": len(current),
                            "timestamp": time.time()
                        })
                    else:
                        preview = current[:100] + ("..." if len(current) > 100 else "")
                        preview = preview.replace("\n", "\\n")
                        click.echo(f"[{time.strftime('%H:%M:%S')}] {preview}")
                
                last_content = current
    except KeyboardInterrupt:
        if not quiet and not as_json:
            click.echo("\nStopped watching")


@main.command("save")
def cmd_save():
    """Save current clipboard content to history."""
    content = get_clipboard()
    
    if not content.strip():
        click.echo("Clipboard is empty", err=True)
        sys.exit(1)
    
    entry_id = add_to_history(content, source="manual")
    click.echo(f"Saved to history (entry {entry_id}, {len(content)} chars)")


@main.command("stats")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def cmd_stats(as_json: bool):
    """Show history statistics."""
    stats = get_stats()
    
    if as_json:
        output_json(stats)
    else:
        click.echo(f"Total entries: {stats['total_entries']}")
        click.echo(f"Total size: {stats['total_size_bytes']:,} bytes")
        if stats["oldest"]:
            click.echo(f"Oldest: {stats['oldest'][:19].replace('T', ' ')}")
            click.echo(f"Newest: {stats['newest'][:19].replace('T', ' ')}")
        click.echo(f"Database: {stats['db_path']}")


if __name__ == "__main__":
    main()
