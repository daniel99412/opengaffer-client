import argparse

from .app import OpenGafferApp
from .data_source import LiveDataSource
from .package import send_package


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="opengaffer",
        description="OpenGaffer terminal client",
    )
    parser.add_argument(
        "--send",
        metavar="FILE",
        help="send a JSON package to the server and print the response",
    )
    parser.add_argument(
        "--server-cmd",
        metavar="COMMAND",
        help="command used to start the server (default: sibling Rust repo)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="read world, table, squad and transfer data from the live server",
    )
    parser.add_argument(
        "--world-id",
        metavar="ID",
        help="world to open in live mode (default: first world)",
    )
    parser.add_argument(
        "--season-id",
        metavar="ID",
        help="season to open in live mode (default: first season)",
    )
    parser.add_argument(
        "--club-id",
        metavar="ID",
        help="club whose squad to show in live mode (default: champion)",
    )
    args = parser.parse_args()

    if args.send:
        raise SystemExit(send_package(args.send, args.server_cmd))

    data_source = (
        LiveDataSource(server_cmd=args.server_cmd) if args.live else None
    )
    OpenGafferApp(
        server_cmd=args.server_cmd,
        data_source=data_source,
        world_id=args.world_id,
        season_id=args.season_id,
        club_id=args.club_id,
    ).run()


if __name__ == "__main__":
    main()
