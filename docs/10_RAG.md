=====================================================================
 10 - RAG: aktualna dokumentacja w kontekscie
=====================================================================
Najtanszy i najpewniejszy sposob, zeby model nie zmyslal API: zamiast
polegac na tym, co "pamieta" z treningu, dajesz mu do przeczytania
prawdziwy fragment kodu/dokumentacji TUZ PRZED pytaniem.

---------------------------------------------------------------------
 KROK 1. Budowa indeksu (raz, potem odswiezasz po `git pull`)
---------------------------------------------------------------------
   python scripts/build_rag_index.py --raw ~/ai/raw \
       --out /opt/agent-finetune/rag_index --backend tfidf
 Backend tfidf dziala od razu (uzywa scikit-learn, ktore juz masz z
 instalacji, plik 01). Backend st (sentence-transformers) daje
 lepsza trafnosc na opisowe pytania, ale pobiera mały model (~80 MB)
 przy pierwszym uzyciu:
   pip install sentence-transformers
   python scripts/build_rag_index.py --raw ~/ai/raw --out rag_index --backend st

---------------------------------------------------------------------
 KROK 2. Szybkie sprawdzenie / podglad
---------------------------------------------------------------------
   python scripts/rag_query.py --index rag_index \
       --query "jak dodac wejscie segwit w bitcoinjs-lib psbt" --top-k 5
 Wypisuje najtrafniejsze fragmenty z etykieta zrodla
 (repo@commit:plik:linie) - to samo, co trafiloby do promptu modelu.
 Przetestowalem to na przykladowym mini-repo: zapytanie o PSBT trafilo
 kod Psbt.addInput, zapytanie o ethers Wallet trafilo klase Wallet -
 wyszukiwanie dziala poprawnie.

---------------------------------------------------------------------
 KROK 3. Pytanie do modelu Z kontekstem (petla RAG)
---------------------------------------------------------------------
   python scripts/rag_ask.py --index rag_index --model bielik-krypto \
       --query "jak dodac wejscie segwit do psbt w bitcoinjs-lib, pokaz kod" \
       --top-k 4
 Skrypt: znajduje fragmenty -> dokleja je przed pytaniem z instrukcja
 "odpowiadaj wylacznie na ich podstawie, a jesli czegos brak - powiedz
 to" -> wysyla do Ollamy -> wypisuje kontekst i odpowiedz.

---------------------------------------------------------------------
 KROK 4. Integracja z codzienna praca (Cline)
---------------------------------------------------------------------
 Recznie: wklej do Cline fragment z rag_query.py razem z pytaniem.
 Pol-automatycznie: trzymaj rag_ask.py jako "pierwsze podejscie" do
 trudniejszych pytan o konkretne API, a Cline/czat do reszty pracy.
 Pelna automatyzacja (pozniej): MCP server albo wtyczka, ktora przed
 kazdym zapytaniem modelu sama doklada wynik rag_query.py - to
 nastepny krok, jesli dojdziesz do etapu agenta (plik 06, krok 3).

---------------------------------------------------------------------
 AKTUALIZACJA INDEKSU
---------------------------------------------------------------------
 Po `git pull` w repozytoriach (nowe wersje bibliotek) uruchom
 build_rag_index.py ponownie - nadpisuje caly indeks. Commit w
 meta.jsonl zawsze pokazuje, z jakiej dokladnie wersji pochodzi
 fragment, ktory model dostal.

---------------------------------------------------------------------
 KIEDY TFIDF, A KIEDY ST
---------------------------------------------------------------------
 tfidf  - pytania zawierajace dokladne nazwy (addInput, signMessage,
          nazwa biblioteki) - trafia doslownie, szybkie, bez pobierania.
 st     - pytania opisowe ("jak zbudowac transakcje wysylajaca
          srodki z wielu adresow") bez dokladnych nazw - lepiej lapie
          znaczenie, gorzej doslowne dopasowania. Mozesz zbudowac
          oba indeksy (rozne --out) i probowac obu przy trudnych
          pytaniach.
