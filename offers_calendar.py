"""Render the optional iCalendar subscription for verified portfolio offers."""
from reconcile_offer import ANNOUNCED, END, SALE_PAGE, START


def fold_calendar_line(line):
    parts = []
    current = bytearray()
    for character in line:
        encoded = character.encode("utf-8")
        if len(current) + len(encoded) > 75:
            parts.append(bytes(current))
            current = bytearray(b" ")
        current.extend(encoded)
    parts.append(bytes(current))
    return b"\r\n".join(parts)


def calendar_document(offer_description):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Israel Diego//Portfolio offers//EN",
        "CALSCALE:GREGORIAN",
        "X-WR-CALNAME:Portfolio offers from Israel Diego",
    ]
    stamp = f"DTSTAMP:{ANNOUNCED:%Y%m%dT%H%M%SZ}"
    if offer_description is None:
        # iCalendar requires a component. An empty free/busy component exposes no events.
        lines.extend((
            "BEGIN:VFREEBUSY", "UID:portfolio-offers-empty@israeldi.github.io", stamp, "END:VFREEBUSY",
        ))
    else:
        description = (offer_description.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
                       .replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n"))
        lines.extend((
            "BEGIN:VEVENT",
            "UID:itch-sale-236361@israeldi.github.io",
            stamp,
            f"DTSTART:{START:%Y%m%dT%H%M%SZ}",
            f"DTEND:{END:%Y%m%dT%H%M%SZ}",
            "SUMMARY:Reconcile Winter Sale on itch.io",
            f"DESCRIPTION:{description}",
            f"URL:{SALE_PAGE}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ))
    lines.append("END:VCALENDAR")
    return b"\r\n".join(fold_calendar_line(line) for line in lines) + b"\r\n"
