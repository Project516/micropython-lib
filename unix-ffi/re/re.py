import sys
import ffilib
import array
import uctypes

pcre2 = ffilib.open("libpcre2-8")

#       pcre2_code *pcre2_compile(PCRE2_SPTR pattern, PCRE2_SIZE length,
#           uint32_t options, int *errorcode, PCRE2_SIZE *erroroffset,
#           pcre2_compile_context *ccontext);
pcre2_compile = pcre2.func("p", "pcre2_compile_8", "Piippp")

#       int pcre2_match(const pcre2_code *code, PCRE2_SPTR subject,
#           PCRE2_SIZE length, PCRE2_SIZE startoffset, uint32_t options,
#           pcre2_match_data *match_data, pcre2_match_context *mcontext);
pcre2_match = pcre2.func("i", "pcre2_match_8", "PPiiipp")

#       void pcre2_match_data_free(pcre2_match_data *match_data);
pcre2_match_data_free = pcre2.func("v", "pcre2_match_data_free_8", "p")

#       int pcre2_substring_number_from_name(const pcre2_code *code, PCRE2_SPTR name);
pcre2_substring_number_from_name = pcre2.func(
    "i", "pcre2_substring_number_from_name_8", "Ps"
)

#       int pcre2_pattern_info(const pcre2_code *code, uint32_t what,
#           void *where);
pcre2_pattern_info = pcre2.func("i", "pcre2_pattern_info_8", "Pip")

#       PCRE2_SIZE *pcre2_get_ovector_pointer(pcre2_match_data *match_data);
pcre2_get_ovector_pointer = pcre2.func("p", "pcre2_get_ovector_pointer_8", "p")

#       pcre2_match_data *pcre2_match_data_create_from_pattern(const pcre2_code *code,
#           pcre2_general_context *gcontext);
pcre2_match_data_create_from_pattern = pcre2.func(
    "p", "pcre2_match_data_create_from_pattern_8", "Pp"
)

# PCRE2_SIZE that is of type size_t.
# Use ULONG as type to support both 32bit and 64bit.
PCRE2_SIZE_SIZE = uctypes.sizeof({"field": 0 | uctypes.ULONG})

IGNORECASE = I = 0x8
MULTILINE = M = 0x400
DOTALL = S = 0x20
VERBOSE = X = 0x80
PCRE2_ANCHORED = 0x80000000
PCRE2_NO_UTF_CHECK = 0x40000000
PCRE2_NOTEMPTY_ATSTART = 0x8

# TODO. Note that Python3 has unicode by default
ASCII = A = 0
UNICODE = U = 0
PCRE2_UTF = 0x80000
PCRE2_UCP = 0x20000

PCRE2_INFO_CAPTURECOUNT = 0x4

# Nothing frees a compiled pattern, so keep them for the next call.
_cache = {}
_CACHE_SIZE = 100


class PCREMatch:
    def __init__(self, ptn, s, offsets):
        self.re = ptn
        self.string = s
        self.offsets = offsets

    def _index(self, n):
        if isinstance(n, str):
            n = pcre2_substring_number_from_name(self.re.obj, n)
        if not 0 <= n < self.re.num:
            raise IndexError("no such group")
        return n * 2

    def group(self, *n):
        if len(n) > 1:
            return tuple(self.group(i) for i in n)
        beg, end = self.span(n[0] if n else 0)
        return None if beg < 0 else self.string[beg:end]

    def groups(self, default=None):
        return tuple(
            default if self.offsets[i * 2] < 0 else self.group(i) for i in range(1, self.re.num)
        )

    def start(self, n=0):
        return self.offsets[self._index(n)]

    def end(self, n=0):
        return self.offsets[self._index(n) + 1]

    def span(self, n=0):
        i = self._index(n)
        return self.offsets[i], self.offsets[i + 1]


def _expand(repl, m):
    # The parts between the backslashes start with the escaped character.
    first, *parts = repl.split("\\")
    res = first
    literal = False
    for part in parts:
        c = part[:1]
        if literal:
            res += part
            literal = False
        elif not c:
            res += "\\"
            literal = True
        elif c.isdigit() and c != "0":
            res += (m.group(int(c)) or "") + part[1:]
        elif part.startswith("g<"):
            n, rest = part[2:].split(">", 1)
            res += (m.group(int(n) if n.isdigit() else n) or "") + rest
        elif c in "0nrt":
            res += {"0": "\0", "n": "\n", "r": "\r", "t": "\t"}[c] + part[1:]
        else:
            res += "\\" + part
    return res


class PCREPattern:
    def __init__(self, compiled_ptn, pattern, flags):
        self.obj = compiled_ptn
        self.pattern = pattern
        self.flags = flags
        buf = array.array("i", [0])
        pcre2_pattern_info(self.obj, PCRE2_INFO_CAPTURECOUNT, buf)
        self.num = buf[0] + 1

    def _iter(self, s, pos, flags):
        # The library counts bytes and Python counts characters.
        raw = s
        ascii = True
        if isinstance(s, str):
            raw = s.encode()
            ascii = len(raw) == len(s)
            flags |= PCRE2_NO_UTF_CHECK
        bpos = pos if ascii else len(s[:pos].encode())
        size = PCRE2_SIZE_SIZE * self.num * 2
        notempty = 0
        while True:
            # Another thread can use the same pattern, so do not share this.
            data = pcre2_match_data_create_from_pattern(self.obj, None)
            num = pcre2_match(self.obj, raw, len(raw), bpos, flags | notempty, data, None)
            if num > 0:
                ov = array.array("l", uctypes.bytearray_at(pcre2_get_ovector_pointer(data), size))
            pcre2_match_data_free(data)
            if num <= 0:
                return
            bend = ov[1]
            if not ascii:
                for i, n in enumerate(ov):
                    if n >= bpos:
                        ov[i] = pos + len(raw[bpos:n].decode())
                    elif n > 0:
                        ov[i] = len(raw[:n].decode())
            yield PCREMatch(self, s, ov)
            # After an empty match, a longer one can start at the same place.
            notempty = PCRE2_NOTEMPTY_ATSTART if ov[0] == ov[1] else 0
            bpos = bend
            pos = ov[1]

    def search(self, s, pos=0, endpos=-1, _flags=0):
        assert endpos == -1, "pos: %d, endpos: %d" % (pos, endpos)
        for m in self._iter(s, pos, _flags):
            return m

    def match(self, s, pos=0, endpos=-1):
        return self.search(s, pos, endpos, PCRE2_ANCHORED)

    def finditer(self, s):
        return self._iter(s, 0, 0)

    def findall(self, s):
        return [
            m.group(0)
            if self.num == 1
            else m.group(1) or s[:0]
            if self.num == 2
            else m.groups(s[:0])
            for m in self.finditer(s)
        ]

    def sub(self, repl, s, count=0):
        expand = False
        if not callable(repl):
            if isinstance(repl, str):
                expand = "\\" in repl
            elif b"\\" in repl:
                raise NotImplementedError("backslash in a replacement of bytes")
        res = []
        pos = 0
        for m in self.finditer(s):
            res.append(s[pos : m.start()])
            res.append(repl(m) if callable(repl) else _expand(repl, m) if expand else repl)
            pos = m.end()
            count -= 1
            if count == 0:
                break
        res.append(s[pos:])
        return s[:0].join(res)

    def split(self, s, maxsplit=0):
        res = []
        pos = 0
        for m in self.finditer(s):
            if m.start() == m.end():
                continue
            res.append(s[pos : m.start()])
            res.extend(m.groups())
            pos = m.end()
            maxsplit -= 1
            if maxsplit == 0:
                break
        res.append(s[pos:])
        return res


def compile(pattern, flags=0):
    if isinstance(pattern, PCREPattern):
        return pattern
    # The type comes first, because MicroPython warns when it compares bytes to str.
    key = (isinstance(pattern, str), flags, pattern)
    r = _cache.get(key)
    if r is None:
        raw = pattern
        opt = flags
        if isinstance(pattern, str):
            raw = pattern.encode()
            opt |= PCRE2_UTF | PCRE2_UCP
        errcode = bytes(4)
        erroffset = bytes(PCRE2_SIZE_SIZE)
        regex = pcre2_compile(raw, len(raw), opt, errcode, erroffset, None)
        if not regex:
            raise ValueError("error in regex")
        if len(_cache) >= _CACHE_SIZE:
            _cache.clear()
        r = _cache[key] = PCREPattern(regex, pattern, flags)
    return r


def search(pattern, string, flags=0):
    return compile(pattern, flags).search(string)


def match(pattern, string, flags=0):
    return compile(pattern, flags).match(string)


def sub(pattern, repl, s, count=0, flags=0):
    return compile(pattern, flags).sub(repl, s, count)


def split(pattern, s, maxsplit=0, flags=0):
    return compile(pattern, flags).split(s, maxsplit)


def findall(pattern, s, flags=0):
    return compile(pattern, flags).findall(s)


def finditer(pattern, s, flags=0):
    return compile(pattern, flags).finditer(s)


def escape(s):
    return "".join("\\" + c if c in ".^$*+?{}[]|()\\# \t\n\r\v\f&~-" else c for c in s)
