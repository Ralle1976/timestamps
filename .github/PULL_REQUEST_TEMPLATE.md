## Zusammenfassung
Was ändert dieser Pull Request und warum?

## Zugehöriges Issue
Closes #

## Pflicht-Checkliste vor Merge
- [ ] Alle Commits mit DCO signiert (`git commit -s` / `Signed-off-by:`)
- [ ] Zero-Leak-Check grün (`python scripts/check_zero_leak.py --mode tree --fail-on-findings`)
- [ ] Backend Contract-Check & Unit-Tests grün (`cd backend && python -m tests.contract_check && pytest tests/unit/ tests/compatibility/ tests/security/ -o addopts= -p no:cacheprovider -q`)
- [ ] Frontend Lint, Type-Check, Tests & Build grün (`cd frontend && npm run lint && npx tsc --noEmit && npm run test:run && npm run build`)
- [ ] Keine Secrets, interne Hostnamen, private IPs oder absoluten Rechnerpfade enthalten
- [ ] AI-PR-Gate & Diff-Audit (`ai-pr-gate.yml` / Label `needs-ai-audit` bei externen oder sicherheitsrelevanten PRs geprüft)
