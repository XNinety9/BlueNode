"""desktop/check_glibc.py: the glibc a Linux build needs, from `objdump -T`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "desktop"))
from check_glibc import required_glibc  # noqa: E402

SAMPLE = """
0000000000000000      DF *UND*  0000000000000000 (GLIBC_2.17) clock_gettime
0000000000000000      DF *UND*  0000000000000000 (GLIBC_2.34) pthread_create
0000000000000000      DF *UND*  0000000000000000 (GLIBC_2.4)  __stack_chk_fail
0000000000000000      DO *UND*  0000000000000000 (GLIBC_PRIVATE) _rtld_global
"""


def test_highest_version() -> None:
    assert required_glibc(SAMPLE) == (2, 34)


def test_numeric_not_string_order() -> None:
    assert required_glibc("(GLIBC_2.4) a\n(GLIBC_2.35) b\n(GLIBC_2.9) c") == (2, 35)


def test_private_ignored_and_none() -> None:
    assert required_glibc("(GLIBC_PRIVATE) x\n(GCC_3.0) y") is None
    assert required_glibc("") is None
