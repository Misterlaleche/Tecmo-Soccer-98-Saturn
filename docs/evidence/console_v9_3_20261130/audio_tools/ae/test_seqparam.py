"""Exercise the actual analyzer expression without launching its top-level audit."""
import argparse
import ast
from pathlib import Path
import unittest

parser = argparse.ArgumentParser()
parser.add_argument('--analyzer', required=True, type=Path)
args, rest = parser.parse_known_args()
tree = ast.parse(args.analyzer.read_text())
expressions = []
for node in ast.walk(tree):
    if isinstance(node, ast.Dict):
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and key.value == 'sequence_parameter':
                expressions.append(value)
if len(expressions) != 1:
    raise ValueError('Expected exactly one command-history sequence extractor')
expression = compile(ast.Expression(expressions[0]), str(args.analyzer), 'eval')


class CommandSequenceParameter(unittest.TestCase):
    def decode(self, record):
        return eval(expression, {'__builtins__': {}}, {'ring': record, 'i': 0})

    def test_observed_stop_sequence_seven(self):
        # Actual ae_return record, after word serialization is undone.
        record = bytes.fromhex('02000700000000000000000000000ed0')
        self.assertEqual(self.decode(record), 7)

    def test_observed_stop_sequence_zero(self):
        # Actual ae_demo natural-exit record. The original bug hid in this case.
        record = bytes.fromhex('020000000000000000000000000062d7')
        self.assertEqual(self.decode(record), 0)


if __name__ == '__main__':
    unittest.main(argv=['test_seqparam.py', *rest])
