import os

# The interface tests must not need a screen.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
