#!/usr/bin/env python3
"""Negative-control success must be the expected numeric mutation, never a dispatch infrastructure error."""
import ast
from pathlib import Path
from types import SimpleNamespace
source=Path(__file__).with_name('test_native_guides162_vulkan.py').read_text();tree=ast.parse(source)
function=next((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='expected_scale_rejection'),None)
if function:
 scope={};exec(compile(ast.Module(body=[function],type_ignores=[]),'production-evidence-function','exec'),scope);classify=scope['expected_scale_rejection']
else:
 # Replay the old production-runner acceptance expression, with only the process result substituted.
 expression=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and isinstance(n.value,ast.IfExp) and any(isinstance(t,ast.Name) and t.id=='ok' for t in n.targets))
 def classify(code,output):return eval(compile(ast.Expression(expression),'production-evidence-expression','eval'),{'dispatched':code==0,'a':SimpleNamespace(negative_scale=True)})
expected='native mismatch i=0 actual=8 expected=4 bits=18432 scene=0\nF5 changed native vector or direction\n'
cases=[(1,'Vulkan error -3',False),(-9,'',False),(3,'missing spirv',False),(0,expected,False),(1,expected,False),(3,expected,True),(3,expected.replace('actual=8','actual=0'),False)]
for code,output,want in cases:
 got=classify(code,output)
 assert got==want,(code,output,got,want)
print('PASS 7 negative-scale evidence classifications; infrastructure errors rejected')
