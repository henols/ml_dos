#!/usr/bin/env python3
"""Make the NOTAPE KERNAL checksum-correct without touching a byte outside the tape area.

The STOCK checksum balance byte ($E4AC) is copied from the STOCK image and the NOTAPE balance
byte (TS_SUM, $F72E) is set so that the sum is again the STOCK sum ($E0).
Usage: notape-balance.py <notape kernal.bin> <stock kernal.bin>
"""
import os
import subprocess
import sys

STOCK_BALANCE = 0x4AC
NOTAPE_BALANCE = 0xF72E - 0xE000

path, stock_path = sys.argv[1:3]
with open(path, "rb") as f:
    data = bytearray(f.read())
with open(stock_path, "rb") as f:
    stock = f.read()
data[STOCK_BALANCE] = stock[STOCK_BALANCE]
data[NOTAPE_BALANCE] = 0
with open(path, "wb") as f:
    f.write(data)
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
subprocess.check_call([sys.executable, os.path.join(root, "checksum.py"), "--new", path,
                       "0xe0", hex(NOTAPE_BALANCE)])
