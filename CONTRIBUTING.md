# Contributing & Pull Request Workflow

All changes target `main` through feature branches and Pull Requests for manual review before merging.

## Branching & Commit Guidelines
1. Branch from an up-to-date `main`:
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feat/<short-topic>
   ```
2. Keep commits focused and separate by logical unit (backend rules, API, tests, frontend, docs/CI).
3. Run all verification checks locally before pushing:
   ```bash
   cd backend
   python -m pytest -v
   ruff check .

   cd ../frontend
   npm run typecheck
   npm run build
   ```
4. Push the branch and open a Pull Request targeting `main`:
   ```bash
   git push -u origin feat/<short-topic>
   ```
5. Wait for GitHub Actions CI (`ruff`, `pytest`, `typecheck`, `next build`) and merge manually after review.
