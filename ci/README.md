# CI workflow

`github-actions-ci.yml` is the GitHub Actions workflow for this repo. It runs pytest against a Qdrant
service container, checks `docker compose config`, and runs `terraform fmt -check` and `validate`.

It lives here rather than in `.github/workflows/` only because the tool that made the initial push
was not allowed to write workflow files. To enable it:

```bash
mkdir -p .github/workflows && git mv ci/github-actions-ci.yml .github/workflows/ci.yml
git commit -m "Enable CI" && git push
```
