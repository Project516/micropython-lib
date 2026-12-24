# MicroPython has no weak references, so these are normal ones.
def proxy(obj, callback=None):
    return obj


def ref(obj, callback=None):
    return lambda: obj
