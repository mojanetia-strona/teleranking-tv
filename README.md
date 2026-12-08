# TeleRanking TV - baza wiedzy

Wewnętrzne narzędzie teleranking.pl: kanały, pakiety, dodatki, streamingi, multiroom i odpowiedzi na pytania klientów o telewizję u operatorów (Netia, T-Mobile, Orange, Play, Plus, Vectra, INEA).

Apka: https://kanaly.teleranking.pl/

## Jak to działa

1. **2. dnia każdego miesiąca rano** GitHub Actions (`.github/workflows/aktualizacja.yml`) uruchamia `scripts/update.py`.
2. `scripts/zrodla.py` pobiera strony i PDF-y operatorów i bez AI wylicza, co się zmieniło (stan: `data/zrodla-stan/`). Tylko zmiany idą do Haiku (odsiewa nieistotne), a istotne w jednym zapytaniu do Sonneta, który zwraca same poprawki. Limit kosztu na przebieg: `MAX_USD` (domyślnie 5).
3. Skrypt sprawdza wynik (bezpieczniki: np. odrzuca dane, jeśli nagle zniknęło 40% kanałów), liczy różnice i zapisuje do `data/`.
4. Zmiany trafiają do `data/changelog.json` (zakładka "Zmiany" w apce), a raport do `data/raport.json`.
5. GitHub Pages sam odświeża apkę po zapisie.

## Sekrety repo (Settings → Secrets and variables → Actions)

- `ANTHROPIC_API_KEY` - klucz z https://console.anthropic.com/settings/keys

## Ręczne uruchomienie

Actions → "Comiesięczna aktualizacja bazy TV" → Run workflow. W polu "only" można podać wybranych operatorów, np. `netia,vectra`. `force=tak` to drogie, pełne sprawdzenie (ok. 1-3 USD za operatora), używać wyjątkowo.

## Zasady danych

- Tylko oficjalne źródła operatorów, przy każdej informacji link do źródła.
- Bez cen (ceny są w ofertach na teleranking.pl).
- Czego nie da się potwierdzić, trafia do sekcji "Do sprawdzenia".
- Żadnych materiałów partnerskich (np. Learn2Sell) - repo jest publiczne.

Format danych: `schema/operator.schema.md`.
