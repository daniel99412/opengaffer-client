import asyncio

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.sidebar import Sidebar


def test_app_starts_and_shows_hello_world() -> None:
    async def scenario() -> None:
        app = OpenGafferApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            panel = app.query_one(ContentPanel)
            body = panel.query_one(".panel-body")
            assert "Hello, OpenGaffer!" in str(body.content)
            assert app.query_one(Sidebar) is not None

    asyncio.run(scenario())
