import asyncio
import shlex
import sys

from fake_server import FAKE_SERVER
from textual.widgets import TabbedContent, TabPane

from opengaffer_client.app import OpenGafferApp
from opengaffer_client.widgets.content_panel import ContentPanel
from opengaffer_client.widgets.status_bar import StatusBar


def test_app_starts_on_the_world_tab_with_hello_world() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test() as pilot:
            await pilot.pause()
            panel = app.query_one(ContentPanel)
            body = panel.query_one(".panel-body")
            assert "Hello, OpenGaffer!" in str(body.content)
            assert app.query_one(TabbedContent).active == "world"

    asyncio.run(scenario())


def test_every_section_has_a_tab() -> None:
    async def scenario() -> None:
        app = OpenGafferApp(auto_connect=False)
        async with app.run_test() as pilot:
            await pilot.pause()
            panes = list(app.query(TabPane))
            assert [pane.id for pane in panes] == [
                "world",
                "squad",
                "tactics",
                "table",
                "inbox",
            ]

    asyncio.run(scenario())


def test_app_pings_the_server() -> None:
    async def scenario() -> None:
        command = shlex.join([sys.executable, "-u", "-c", FAKE_SERVER])
        app = OpenGafferApp(server_cmd=command)

        async with app.run_test() as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()

            status = app.query_one(StatusBar)
            assert "connected" in str(status.content)

    asyncio.run(scenario())
