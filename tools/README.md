# tools

Reference checker for the MELOG specification (Python 3.9+, standard library only).

| File | Purpose |
| :--- | :--- |
| `melogcheck.py` | strict parser, canonical printer, domain-definition loader, three-valued contract evaluator, `D>` well-formedness checker |
| `test_spec.py` | runs every example and rule of a README through the checker |
| `check_examples.py` | evaluates `examples/` against `examples/servo.melogdef` |

```
python tools/test_spec.py README.md
python tools/test_spec.py README_KR.md
python tools/check_examples.py
```

This is a consistency tool for the specification, not a production engine. Where the specification leaves a detail open, the checker's choice is a proposal.
