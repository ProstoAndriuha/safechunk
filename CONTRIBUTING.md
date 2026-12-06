# Contributing to `safechunk`

Thank you for your interest in contributing to `safechunk`!

## Core Principles

1. **Zero runtime dependencies** in both Python and TypeScript production code.
2. **Spec-first & 100% cross-language parity:** any behavioral change or bug fix must add or update a shared JSON fixture in [`fixtures/`](./fixtures) and pass both `pytest` and `vitest`.

## Local Development

### Python
```bash
cd packages/python
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -v
```

### TypeScript
```bash
cd packages/typescript
npm install
npm run typecheck
npm test
npm run build
```

## Pull Request Checklist

- [ ] Added/updated shared test fixtures in `fixtures/` (if changing splitting behavior)
- [ ] All Python tests (`pytest`) pass
- [ ] All TypeScript tests (`vitest`), typecheck (`tsc --noEmit`), and build (`tsup`) pass
- [ ] Zero runtime dependencies added
