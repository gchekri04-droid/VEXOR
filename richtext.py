"""Turns the simple formatting AI models write (**bold**, `code`, lists, ``` blocks) into pieces a Tk Text can show."""
import re

INLINE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`)")


def pieces(text):
    """'a **b**' -> [('a ', 'body'), ('b', 'strong')]. Joined, the pieces are the text without its signs."""
    out = []
    for i, part in enumerate(re.split(r"```[^\n`]*\n?", text)):
        if i % 2:
            out.append((part if part.endswith("\n") or not part else part + "\n", "code"))
            continue
        for line in part.splitlines(keepends=True):
            head = re.match(r"#{1,6}\s+(.*)", line, re.S)
            bullet = re.match(r"(\s*)[-*•]\s+(.*)", line, re.S)
            if head:
                out.append((head.group(1).replace("**", ""), "strong"))
                continue
            if bullet:
                out.append((bullet.group(1) + "•  ", "body"))
                line = bullet.group(2)
            for bit in INLINE.split(line):
                if bit.startswith("**") and len(bit) > 4:
                    out.append((bit[2:-2], "strong"))
                elif bit.startswith("`") and len(bit) > 2:
                    out.append((bit[1:-1], "inline"))
                elif bit:
                    out.append((bit, "body"))
    return [p for p in out if p[0]]
