"""Render grapheme-to-phoneme mappings as HTML."""

from collections.abc import Sequence


def render_mapping_result(mapping_result: Sequence[tuple[str, str]]) -> str:
    """Render mappings using ruby annotations and deletion marks."""
    content = ""
    for grapheme, phoneme in mapping_result:
        if grapheme == phoneme:
            content += grapheme
        elif phoneme == "":
            content += f"<del>{grapheme}</del>"
        else:
            content += f"<ruby>{grapheme}<rt>{phoneme}</rt></ruby>"

    return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
  </head>
  <body>
    <h1>{content}</h1>
  </body>
</html>
""".replace("{content}", content)
