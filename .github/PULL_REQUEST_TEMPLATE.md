## Zusammenfassung
Was ändert dieser Pull Request und warum?

## Zugehöriges Issue
Closes #

## Pflicht-Checkliste vor Merge
- [ ] Alle Commits mit DCO signiert (`git commit -s` / `Signed-off-by:`)
- [ ] Zero-Leak-Check grün (`python zeitralle/scripts/check_zero_leak.py --mode all --fail-on-findings`)
- [ ] Backend Contract-Check & Unit-Tests grün (`python tests/contract_check.py` & `pytest tests/unit/ tests/compatibility/ -o addopts= -p no:cacheprovider`)
- [ ] Frontend Lint, Type-Check, Tests & Build grün (`npm run lint && npx tsc --noEmit && npm run test:run && npm run build`)
- [ ] Keine Secrets, interne Hostnamen, private IPs oder absoluten Rechnerpfade enthalten
