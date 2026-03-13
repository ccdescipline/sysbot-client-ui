import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sysbot_client import SysBotClient


def try_read(client: SysBotClient, mode: str, addr: int, size: int) -> None:
    try:
        data = client._peek_mode(addr, size, mode)
        head = data[:16].hex()
        print(f"{mode:9} 0x{addr:016X} size=0x{size:X} -> {len(data)} bytes head={head}")
    except Exception as exc:
        print(f"{mode:9} 0x{addr:016X} size=0x{size:X} -> error: {exc}")


def try_read_step(client: SysBotClient, mode: str, addr: int, size: int) -> None:
    try:
        data0 = client._peek_mode(addr, size, mode)
        data1 = client._peek_mode(addr + 1, size, mode)
        head0 = data0[:16].hex()
        head1 = data1[:16].hex()
        same = head0 == head1
        print(
            f"{mode:9} step 0x{addr:016X}/+1 -> head0={head0} head1={head1} same={same}"
        )
    except Exception as exc:
        print(f"{mode:9} step 0x{addr:016X}/+1 -> error: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="192.168.4.113")
    parser.add_argument("--port", type=int, default=6000)
    parser.add_argument("--size", default="0x100")
    parser.add_argument("--addr", default="0x0")
    parser.add_argument("--invalid", default="0xFFFFFFFFFFFFFFFF")
    args = parser.parse_args()

    size = int(args.size, 0)
    addr = int(args.addr, 0)
    invalid = int(args.invalid, 0)

    client = SysBotClient(host=args.host, port=args.port)
    client.connect()
    try:
        version = client.get_version()
        print(f"sys-botbase version {version}")
        title_id = client.get_title_id()
        print(f"title_id 0x{title_id:016X}")
        heap_base = client.get_heap_base()
        main_base = client.get_main_nso_base()
        print(f"heap_base 0x{heap_base:016X}")
        print(f"main_base 0x{main_base:016X}")
        try_read(client, "absolute", addr, size)
        try_read(client, "main", addr, size)
        try_read(client, "heap", addr, size)
        try_read(client, "absolute", invalid, size)
        try_read(client, "absolute", heap_base, size)
        try_read(client, "absolute", main_base, size)
        try_read_step(client, "absolute", addr, size)
        try_read_step(client, "main", addr, size)
        try_read_step(client, "heap", addr, size)
    finally:
        client.close()


if __name__ == "__main__":
    main()
