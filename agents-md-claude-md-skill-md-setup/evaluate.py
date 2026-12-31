"""Score the original prompt-only Python repair experiment, offline."""
import ast
import builtins
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS = json.loads((ROOT / 'tasks.json').read_text(encoding='utf-8'))
CASES = json.loads((ROOT / 'acceptance.json').read_text(encoding='utf-8'))
SAFE = {name: getattr(builtins, name) for name in (
    'list', 'dict', 'set', 'tuple', 'sorted', 'sum', 'round', 'min', 'max',
    'len', 'range', 'enumerate', 'divmod', 'int', 'str', 'bool', 'abs', 'zip',
)}


def score(candidate):
    results = []
    for task in TASKS:
        task_id = task['id']
        name = task['signature'].split('(')[0]
        text = candidate.get(task_id, '')
        passed = 0
        failures = []
        try:
            tree = ast.parse(text)
            if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef) or tree.body[0].name != name:
                raise ValueError('Expected one function with the specified name')
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.ClassDef)):
                    raise ValueError('Unexpected operation')
                if isinstance(node, (ast.Attribute, ast.Name)) and getattr(node, 'attr', getattr(node, 'id', '')).startswith('_'):
                    raise ValueError('Unexpected private access')
            env = {'__builtins__': SAFE}
            exec(compile(tree, '<reviewed candidate>', 'exec'), env)
            function = env[name]
            for i, (args, expected) in enumerate(CASES[task_id], 1):
                inputs = copy.deepcopy(args)
                try:
                    actual = function(*inputs)
                    if actual == expected and inputs == args:
                        passed += 1
                    else:
                        failures.append({'case': i, 'expected': expected, 'actual': repr(actual)[:300], 'mutated': inputs != args})
                except Exception as exc:
                    failures.append({'case': i, 'error': type(exc).__name__})
        except Exception as exc:
            failures.append({'error': str(exc)})
        results.append({'id': task_id, 'passed': passed, 'cases': len(CASES[task_id]), 'failures': failures})
    return {'tasks_passed': sum(r['passed'] == r['cases'] for r in results),
            'tasks': len(results), 'cases_passed': sum(r['passed'] for r in results),
            'cases': sum(r['cases'] for r in results), 'details': results}


if __name__ == '__main__':
    answers = json.loads((ROOT / 'reviewed-answers.json').read_text(encoding='utf-8'))
    results = {name: score(answer) for name, answer in answers.items()}
    print(json.dumps(results, indent=2))
