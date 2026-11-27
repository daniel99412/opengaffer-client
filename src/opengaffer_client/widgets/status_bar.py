"""Single-line status bar."""

from textual.widgets import Static


class StatusBar(Static):
    """Displays connection and world status."""

    def set_status(self, text: str) -> None:
        self.update(text)
