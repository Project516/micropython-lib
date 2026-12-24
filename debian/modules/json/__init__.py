# The built-in json is fast, but has few of the options of CPython. The Python
# version in _full.py has them, and is only loaded when a program needs it.
import ujson
from ujson import *


def _slow():
    return __import__("json._full", None, None, ("dumps",))


# The built-in one does not escape characters outside of ASCII.
_FAST = {
    "skipkeys": False,
    "ensure_ascii": False,
    "check_circular": True,
    "allow_nan": True,
    "cls": None,
    "indent": None,
    "default": None,
    "sort_keys": False,
}


def dumps(obj, **kw):
    separators = kw.get("separators")
    for k in kw:
        if k != "separators" and (k not in _FAST or kw[k] is not _FAST[k]):
            return _slow().dumps(obj, **kw)
    return ujson.dumps(obj, separators=separators)


def dump(obj, fp, **kw):
    fp.write(dumps(obj, **kw))


def loads(s, **kw):
    return _slow().loads(s, **kw) if kw else ujson.loads(s)


def load(fp, **kw):
    return loads(fp.read(), **kw)


def __getattr__(name):
    if name in ("JSONEncoder", "JSONDecoder"):
        return getattr(_slow(), name)
    if name in ("decoder", "encoder", "scanner"):
        return __import__("json." + name, None, None, ("json",))
    raise AttributeError(name)
