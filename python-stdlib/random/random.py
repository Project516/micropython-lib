import urandom
from urandom import *

_getrandbits32 = getrandbits


def getrandbits(bits: int) -> int:
    n = bits // 32
    d = 0
    for i in range(n):
        d |= _getrandbits32(32) << (i * 32)

    r = bits % 32
    if r >= 1:
        d |= _getrandbits32(r) << (n * 32)

    return d


def shuffle(seq):
    l = len(seq)
    for i in range(l):
        j = randrange(l)
        seq[i], seq[j] = seq[j], seq[i]


def randrange(start, stop=None, step=1):
    try:
        return urandom.randrange(start) if stop is None else urandom.randrange(start, stop, step)
    except OverflowError:
        pass
    if stop is None:
        start, stop = 0, start
    n = (stop - start + step - 1) // step
    bits = 1
    while n >> bits:
        bits += 1
    while True:
        r = getrandbits(bits)
        if r < n:
            return start + r * step


def randint(start, stop):
    return randrange(start, stop + 1)
