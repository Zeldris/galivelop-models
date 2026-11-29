"""Higiene de los tests: quien espera un fallo comprueba el motivo, no solo el código de salida.

Heurística (AST, sin ejecutar nada): una función ``test_*`` de ``tests/*.py`` es sospechosa si

* asierta un código de salida distinto de 0: ``assertNotEqual(x, 0)``, ``assertEqual(code, N)`` con N != 0 y
  ``code``/``rc``/``returncode``/``status`` en el primer argumento, ``assertTrue(err)``, ``assertGreater(x, 0)``
  sobre un código, o ``assertRaises(SystemExit)``; y
* no tiene en la misma función ningún ``assertIn``/``assertNotIn``/``assertRegex``/``assertIs...`` ni
  ``assertEqual`` sobre un texto (literal ``str``, o un nombre/atributo como stderr, stdout, message, errors).

Exención: un comentario ``# hygiene: exit-only <motivo>`` dentro de la función.
"""
import ast
import re
import unittest
from pathlib import Path

CODE_NAMES = re.compile(r"(code|rc|returncode|status|exit)", re.I)
TEXT_NAMES = re.compile(r"(err|out|message|msg|text|problem|stderr|stdout|reason)", re.I)
EXEMPT = re.compile(r"#\s*hygiene:\s*exit-only\s+\S")


def _src(node):
    return ast.unparse(node)


def _is_zero(n):
    return isinstance(n, ast.Constant) and n.value == 0


def _is_nonzero_int(n):
    return isinstance(n, ast.Constant) and isinstance(n.value, int) and n.value != 0 \
        and not isinstance(n.value, bool)


def _exit_assertion(call):
    """True si la llamada asierta un fallo por el código de salida."""
    name = call.func.attr if isinstance(call.func, ast.Attribute) else ""
    args = call.args
    if name == "assertRaises" and args and "SystemExit" in _src(args[0]):
        return True
    if name == "assertNotEqual" and len(args) >= 2 and any(_is_zero(a) for a in args[:2]):
        return True
    if name == "assertEqual" and len(args) >= 2:
        a, b = args[:2]
        if (_is_nonzero_int(b) and CODE_NAMES.search(_src(a))) or \
                (_is_nonzero_int(a) and CODE_NAMES.search(_src(b))):
            return True
    if name in ("assertTrue", "assertGreater") and args:
        s = _src(args[0])
        if name == "assertTrue" and re.fullmatch(r"(err|stderr|\w*\.stderr|\w*err\w*)", s):
            return True
        if name == "assertGreater" and len(args) > 1 and _is_zero(args[1]) and CODE_NAMES.search(s):
            return True
    return False


def _text_assertion(call):
    name = call.func.attr if isinstance(call.func, ast.Attribute) else ""
    if name in ("assertIn", "assertNotIn", "assertRegex", "assertNotRegex", "assertRaisesRegex",
                "assertStartsWith", "assertEndsWith"):
        return True
    if name == "assertEqual" and len(call.args) >= 2:
        for a in call.args[:2]:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                return True
            if TEXT_NAMES.search(_src(a)) and not CODE_NAMES.search(_src(a)):
                return True
    return False


def find_offenders(source):
    """Devuelve [(línea, función)] de los tests que solo miran el código de salida."""
    tree = ast.parse(source)
    lines = source.splitlines()
    found = []
    for fn in ast.walk(tree):
        if not (isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test")):
            continue
        body = "\n".join(lines[fn.lineno - 1:fn.end_lineno])
        if EXEMPT.search(body):
            continue
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
        if any(_exit_assertion(c) for c in calls) and not any(_text_assertion(c) for c in calls):
            found.append((fn.lineno, fn.name))
    return found


BAD = '''
class T:
    def test_x(self):
        code = run()
        self.assertNotEqual(code, 0)
'''
GOOD = '''
class T:
    def test_x(self):
        code, err = run()
        self.assertNotEqual(code, 0)
        self.assertIn("page.invalid", err)
'''
EXEMPTED = '''
class T:
    def test_x(self):
        # hygiene: exit-only el mensaje depende del sistema
        self.assertEqual(run(), 2)
'''


class DetectorTest(unittest.TestCase):
    def test_marks_exit_only(self):
        self.assertEqual(find_offenders(BAD), [(3, "test_x")])

    def test_accepts_text_check(self):
        self.assertEqual(find_offenders(GOOD), [])

    def test_accepts_exemption(self):
        self.assertEqual(find_offenders(EXEMPTED), [])


class HygieneTest(unittest.TestCase):
    def test_tests_check_the_reason(self):
        bad = []
        for path in sorted(Path(__file__).parent.glob("*.py")):
            if path.name == Path(__file__).name:
                continue
            for line, name in find_offenders(path.read_text(encoding="utf-8")):
                bad.append(f"{path.name}:{line}:{name}")
        self.assertEqual(bad, [], "tests que solo miran el código de salida (añade el texto del error "
                                  "o `# hygiene: exit-only <motivo>`)")


if __name__ == "__main__":
    unittest.main()
