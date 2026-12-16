name: Update Korean Stock Quotes

on:
  schedule:
    - cron: '*/30 0-7 * * 1-5'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: |
          if [ -f scripts/update_quotes.py ]; then
            python3 scripts/update_quotes.py
          else
            python3 update_quotes.py
          fi
      - run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add quotes.json
          if git diff --staged --quiet; then
            echo "No changes"
          else
            git commit -m "chore: update stock quotes & news [skip ci]"
            git push
          fi
