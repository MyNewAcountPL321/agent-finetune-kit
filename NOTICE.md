# NOTICE — zakres i zgodne z prawem użycie

Ten projekt to **zestaw narzędzi do douczania modeli językowych (fine-tuning)**
na własnych danych. Służy do pracy z kodem, audytu bezpieczeństwa i edukacji.

## Zgodne z prawem użycie

- audyt bezpieczeństwa i wykrywanie podatności (własny kod lub kod, na który masz zgodę),
- testy i eksperymenty na **testnet / regtest / własnej infrastrukturze**,
- badania, edukacja, nauka architektury systemów i bibliotek,
- praca z kodem open source zgodnie z jego licencjami.

## Niezgodne z prawem użycie

Autorzy **nie zezwalają** i **nie ponoszą odpowiedzialności** za użycie tego
oprogramowania do:

- uzyskania nieautoryzowanego dostępu do systemów, kont, portfeli lub danych,
- kradzieży środków, oszustw, prania pieniędzy, obchodzenia kontroli zgodności (KYC/AML),
- tworzenia i rozpowszechniania złośliwego oprogramowania,
- naruszania praw autorskich, licencji lub prywatności innych osób.

## Uruchamianie kodu z danych (ważne)

Skrypty `exec_filter.py` i `exec_filter_multi.py` **wykonują kod wyekstrahowany
z danych treningowych** (Python przez `python -I`, JS przez `node --check`,
Solidity przez `forge fmt`) w katalogu tymczasowym.

- To celowe: filtrują lekcje, których kod się nie uruchamia.
- **Uruchamiaj je w izolowanym środowisku** (kontener / VM / osobny użytkownik),
  jeśli nie ufasz źródłu danych — kod może być dowolny.
- Nigdy nie uruchamiaj tych filtrów na danych z niezaufanego źródła na maszynie,
  na której trzymasz klucze lub dane produkcyjne.

## Higiena danych

**Źródła danych:** pełna lista z linkami i licencjami znajduje się w
[`DATA_SOURCES.md`](DATA_SOURCES.md). Przed użyciem komercyjnym sprawdź licencję
każdego zbioru — część to pochodne Alpaca/Dolly i zbiorów akademickich, gdzie
warunki mogą być dodatkowe.

- Do danych treningowych **nie wolno** włączać prawdziwych kluczy prywatnych,
  mnemoniców, haseł ani danych osobowych osób trzecich.
- Jeśli publikujesz swoje dane, **zanonimizuj** ścieżki, nazwy projektów, adresy
  IP i e-maile. Zobacz `SANITIZE_CHECKLIST.md`.

## Odpowiedzialność

Użytkownik odpowiada za zgodność użycia z prawem swojego kraju oraz z
regulaminami dostawców, z których usług korzysta. Kod dostarczany jest
„TAK JAK JEST", bez gwarancji.
