"""Run with python3 tests/stability/run.py on a Linux host with clang and JDK 17."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

tests = Path(__file__).resolve().parent
root = tests.parents[1]
java = root / "app/src/com/jack/fusiondual"
with TemporaryDirectory() as tmp:
    def check(*args):
        run(args, cwd=tmp, check=True, timeout=20)
    check("clang", "-I", root / "native", tests / "faults.c", "-o", "faults")
    check("./faults")
    check("javac", "--release", "8", "-d", tmp, java / "EmuCommand.java", tests / "CommandTest.java")
    check("java", "com.jack.fusiondual.CommandTest")
    activity = (java / "MainActivity.java").read_text()
    methods = activity[activity.index("    void startGame("):activity.index("    void openMenu(")]
    harness = (tests / "SessionTest.java.in").read_text().replace("// METHODS", methods)
    Path(tmp, "SessionTest.java").write_text(harness)
    check("javac", "--release", "8", "SessionTest.java")
    check("java", "-ea", "SessionTest")
