# The old name of zlib.
import deflate
from zlib import *


def DecompIO(stream, wbits=0):
    if wbits > 15:
        return deflate.DeflateIO(stream, deflate.GZIP, wbits - 16)
    return deflate.DeflateIO(stream, deflate.RAW if wbits < 0 else deflate.ZLIB, abs(wbits))
