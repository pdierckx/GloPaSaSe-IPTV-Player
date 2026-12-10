"""M3U playlist parsing shared by the player, the search index, the playlist updater and the
recorder, so a channel's name is the same everywhere (favourites and schedules store names).

An entry is an '#EXTINF:<duration> key="value" …,<name>' line followed by its stream URL.
The name is everything after the comma that ends the attributes: names may contain commas
("Murder, She Wrote"), and so may quoted attribute values (group-title="A, B").
"""
import re

EXTINF_RE = re.compile(r'^#EXTINF:\s*-?[\d.]*((?:\s*[\w-]+="[^"]*")*)\s*,(.*)$')
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')


def parse_extinf(line):
    """(attributes, name) of an #EXTINF line; attribute keys lower-cased."""
    line = line.strip()
    match = EXTINF_RE.match(line)
    if match:
        attrs, name = match.group(1), match.group(2)
    else:                                        # unusual line: search all of it, the old name rule
        attrs, name = line, line.rsplit(",", 1)[-1]
    return {key.lower(): value for key, value in ATTR_RE.findall(attrs)}, name.strip()


def extinf_name(line):
    """Display name of an #EXTINF line."""
    return parse_extinf(line)[1]


def parse(lines):
    """Channel dicts {name, logo, group, tvg_id, url} from playlist lines (logo and tvg_id
    None when missing, group "Uncategorized")."""
    channels = []
    current = None
    for line in lines:
        line = line.strip()
        if line.startswith("#EXTINF:"):
            attrs, name = parse_extinf(line)
            current = {"name": name, "logo": attrs.get("tvg-logo"),
                       "group": attrs.get("group-title", "Uncategorized"), "tvg_id": attrs.get("tvg-id")}
        elif line and not line.startswith("#") and current:
            current["url"] = line
            channels.append(current)
            current = None
    return channels
