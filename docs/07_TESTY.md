=====================================================================
 07 - TESTY I ITERACJA: jak z dobrego modelu zrobic mistrza
=====================================================================
Mistrz nie powstaje w jednym treningu. Powstaje w petli:
   test -> znajdz slabe miejsca -> dolej danych -> trenuj -> test

---------------------------------------------------------------------
 A. ZESTAW TESTOWY (eval_prompts.txt)
---------------------------------------------------------------------
 Obok jest plik scripts\eval_prompts.txt z 30 poleceniami w roznych
 kategoriach. Uruchom:
   python scripts/eval_prompts.py --model bielik-krypto \
       --prompts scripts/eval_prompts.txt --out runs/eval_run01.md
 Zrob to samo na NIEDOUCZONYM Bieliku (nazwa z ollama pull) i
 porownaj oba pliki obok siebie - widac, co sie poprawilo.

 Ocena kazdej odpowiedzi (3 pytania, tak/nie):
   1. ZROZUMIENIE - czy odpowiedz trafia w intencje polecenia?
   2. KOD DZIALA  - uruchom go (testnet/regtest!). Dziala?
   3. API PRAWDZIWE - czy wszystkie uzyte funkcje istnieja
      w danej wersji biblioteki? (sprawdz w docs/repo)
 Wynik = ile "tak" / 90. Zapisuj w tabeli (runda -> wynik); to Twoj
 licznik postepu. Nie ufaj wrazeniu - ufaj liczbom.

 Dodawaj do zestawu kazdy NOWY blad, ktory napotkasz w pracy. Po
 miesiacu masz wlasny, bardzo trafny benchmark.

---------------------------------------------------------------------
 B. DIAGNOZA: gdzie model zawodzi -> co dolac
---------------------------------------------------------------------
 Objaw                                  -> Lekarstwo w danych
 ------------------------------------------------------------------
 Nie rozumie polecen / odpowiada obok   -> wiecej typu 8 (polecenia
                                           po ludzku), wiecej PL
 Zmysla funkcje bibliotek               -> lekcje typu 1 z paczek TEJ
                                           biblioteki + RAG (plik 06);
                                           lekcje "nie jestem pewien,
                                           sprawdz w docs"
 Kod sie nie kompiluje / blad skladni   -> walidacja wykonaniem (plik
                                           04), rejection sampling
                                           (plik 05), Q8 zamiast Q4
 Zle wartosci krypto (endianness,       -> typ 4 (napraw blad) z tymi
 satoshi/wei, fee, derivation path)        konkretnymi bledami; testy
                                           z wektorami BIP
 Gubi sie w duzych projektach           -> typ 2/3 wieloetapowe, dluzszy
                                           --max-seq (8192)
 Nie trzyma formatu odpowiedzi          -> wiecej lekcji ze szkieletem,
                                           mniej "ogolnych" bez niego
 "Zapomnial" polskiego/ogolu            -> zwieksz udzial ogolnych
                                           lekcji PL (15-25%)
 Pewny siebie, a bledny                 -> DPO: pary (dzialajacy,
                                           niedzialajacy kod)

---------------------------------------------------------------------
 C. PETLA PRACY W PRAKTYCE (tygodniowy rytm)
---------------------------------------------------------------------
 1. Uzywaj modelu w prawdziwej pracy. Gdy zawiedzie - zapisz
    polecenie + zly wynik do pliku  failures.md.
 2. Raz w tygodniu: wez 20-30 porazek, daj mnie/Opusowi (nauczyciel)
    z poleceniem: "Do kazdego z tych przypadkow napisz wzorowa
    lekcje w szkielecie, ze szczegolnym naciskiem na przyczyne
    bledu". To sa najcenniejsze dane - celuja w realne slabosci.
 3. Dolej je do zbioru, odrzuc ponownie walidacja, trenuj nowa runde
    (plik 05) na pelnym zbiorze lub z --continue-from.
 4. Uruchom eval_prompts i porownaj wynik z poprzednia runda.
 5. Jesli wynik spadl - nie wdrazaj, wroc do poprzedniego adaptera.

---------------------------------------------------------------------
 D. CZEGO NIE ROBIC
---------------------------------------------------------------------
 * Nie wrzucaj do danych kodu, ktorego nie rozumiesz/nie uruchomiles.
 * Nie mieszaj sprzecznych odpowiedzi roznych nauczycieli na to samo
   pytanie - wybierz ta, ktora przechodzi testy.
 * Nie ufaj modelowi w sprawach pieniedzy bez testow na testnecie:
   adresy, kwoty, fee, klucze - zawsze weryfikuj niezaleznie, tez
   gdy kod pisal Claude. Jedna pomylona jednostka = realna strata.
 * Nie trenuj na wlasnych prawdziwych kluczach/seedach/transakcjach.
   Dane treningowe moga zostac "wyplute" przez model.
 * Nie skaluj danych, zanim jakosc 300 lekcji nie jest dobra.

---------------------------------------------------------------------
 E. MAPA DROGOWA (propozycja)
---------------------------------------------------------------------
 Tydzien 1  : instalacja, repozytoria, zalazek 300 lekcji (Opus),
              pierwszy trening, pierwszy eval.
 Tydzien 2-3: skalowanie do 2-3 tys. lekcji (Sonnet + Opus),
              walidacja wykonaniem, run02, porownanie.
 Tydzien 4  : RAG po sklonowanych repozytoriach, agent (Cline),
              lekcje w formacie agenta.
 Dalej      : rejection sampling + DPO na wlasnych wynikach,
              rozszerzanie o kolejne lancuchy/biblioteki.

 Jesli w ktoryms kroku utkniesz - wklej tu komunikat bledu albo
 fragment wyniku, a poprowadze Cie dalej.
