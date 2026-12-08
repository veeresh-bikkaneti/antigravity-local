"""Environment flag names two layers must agree on.

The ui banner reads HEADER_FLAG to skip printing a header twice; the app
bootstrap sets it before relaunching inside the venv. One definition, so
a rename cannot drift between the setter and the reader.
"""

HEADER_FLAG = "ANTIGRAVITY_HEADER_SHOWN"
