# Public rule parser check

The manifest pins 20 SigmaHQ Security rules at commit
`635f1c3ae68b35600caa2868b03edf44345e2ffb`, with individual SHA-256 values.
Selection takes the first 20 lexical paths under
`rules/windows/builtin/security`, before checking support. Rule text and
upstream license documents are cached locally under `datasets/cache`.
The upstream license index identifies Detection Rule License 1.1 for rules.

pySigma 2.2.0 parsed every sampled rule and its condition. LogRation
supported 13 and explicitly rejected seven. For the supported rules,
rule IDs and mapped detection field sets matched the external parser.
Three rejections use CIDR modifiers. Four use YAML syntax outside the
restricted loader. These comparisons validate parser structure and
diagnostics. Execution semantics use the separate seeded Python oracle.
Evidence `20261202T094144.202780Z-039aadef0430`.

```powershell
python scripts/fetch_sigma_rules.py
python -m venv build/sigma-env
build/sigma-env/Scripts/python.exe -m pip install pysigma==2.2.0
build/sigma-env/Scripts/python.exe scripts/verify_public_sigma.py
```
