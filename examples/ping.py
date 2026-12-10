"""Ping a board on COM3:  python examples/ping.py COM3"""
import sys
from winmcu_bridge import Bridge

port = sys.argv[1] if len(sys.argv) > 1 else "COM3"
bridge = Bridge.open(port, 115200)
print("device alive:", bridge.ping())
print("reply:", bridge.command(b"hello"))
