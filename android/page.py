"""Writes the web UI's page, with the phone's bridge, to the folder given."""
import ast
import pathlib
import shutil
import sys

here = pathlib.Path(__file__).resolve().parent
source = (here.parent / "src/stegtexthider/webui.py").read_text(encoding="utf-8")
# Read, not imported, so the build does not need the package's requirements.
page = next(ast.literal_eval(node.value) for node in ast.parse(source).body
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "_HTML_PAGE")
for old, new in (("It runs on your computer.", "It runs on your phone."),
                 ("Runs on your computer.", "Runs on your phone."),
                 ("</body>", '<script src="bridge.js"></script>\n</body>')):
    assert old in page, old
    page = page.replace(old, new)
out = pathlib.Path(sys.argv[1])
(out / "index.html").write_text(page, encoding="utf-8")
shutil.copy(here / "bridge.js", out / "bridge.js")
