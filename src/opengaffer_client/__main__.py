import argparse

from .app import OpenGafferApp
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
    args = parser.parse_args()

    if args.send:
        raise SystemExit(send_package(args.send, args.server_cmd))

    OpenGafferApp(server_cmd=args.server_cmd).run()


if __name__ == "__main__":
    main()
