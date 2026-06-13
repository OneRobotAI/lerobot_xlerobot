#!/usr/bin/env python3
"""
STS3215 舵机 ID 扫描工具
发送 Broadcast PING，检测总线上所有舵机 ID。
"""

import sys
import time

import serial

# Broadcast PING (SCS Protocol 0):
#   FF FF FE 02 01 FE
#   帧头 + ID=0xFE(广播) + LEN=02 + INST_PING=01 + CK
BCAST_PING = bytes([0xFF, 0xFF, 0xFE, 0x02, 0x01, 0xFE])
RESP_LEN = 6  # 每个舵机回复 6 字节


def scan(port: str, baudrate: int = 1_000_000) -> list[int]:
    ser = serial.Serial(port, baudrate, timeout=0.3)
    time.sleep(0.05)
    ser.reset_input_buffer()
    ser.write(BCAST_PING)
    time.sleep(0.15)
    raw = ser.read(256)
    ser.close()

    ids = []
    i = 0
    while i <= len(raw) - RESP_LEN:
        if raw[i] == 0xFF and raw[i + 1] == 0xFF:
            sid = raw[i + 2]
            if 0 < sid < 0xFE:
                ids.append(sid)
            i += RESP_LEN
        else:
            i += 1
    return ids


if __name__ == "__main__":
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
    baud = int(sys.argv[2]) if len(sys.argv) > 2 else 1_000_000

    print(f"🔍 扫描 {port} @ {baud} bps ...")
    ids = scan(port, baud)
    if ids:
        print(f"✅ 发现 {len(ids)} 个舵机, ID = {ids}")
    else:
        print("❌ 未发现舵机")
        print("   检查：供电/波特率/接线")
