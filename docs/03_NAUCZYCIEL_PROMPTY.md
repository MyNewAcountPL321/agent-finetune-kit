=====================================================================
 03 - NAUCZYCIEL: prompty dla Claude
=====================================================================
Tu jest sedno projektu. Bielik nauczy sie tego, co zobaczy w danych,
wiec dane maja pokazywac DOKLADNIE ten sposob pracy, ktory chcesz
u siebie miec. Ponizej opisuje jak ja podchodze do kodowania i jak
kazac nauczycielowi (Claude Opus/Sonnet) uczyc w tym stylu.

---------------------------------------------------------------------
 CZESC A. JAK "WYSZKOLILBYM SIEBIE" - 7 ZASAD, KTORE MAJA BYC W DANYCH
---------------------------------------------------------------------
 1. NAJPIERW ZROZUM, POTEM PISZ.
    Odpowiedz zaczyna sie od wlasnymi slowami sformulowanego celu
    i zalozen. Gdy polecenie jest niejasne, model wybiera
    najrozsadniejsza interpretacje, mowi jaka, i idzie dalej
    (albo zadaje JEDNO konkretne pytanie, gdy zla zgadywanka bylaby
    kosztowna). To uczy rozumienia Twoich polecen.

 2. PLAN PRZED KODEM.
    Krotki plan: jakie moduly, jakie przeplywy danych, jakie
    przypadki brzegowe. Zadnych 500 linii kodu bez planu.

 3. KOD MA BYC KOMPLETNY I URUCHAMIALNY.
    Zadnych "// reszta tutaj", zadnych zmyslonych funkcji. Dokladne
    importy, wersje bibliotek, polecenie instalacji, komplet plikow.

 4. UCZCIWOSC CO DO WIEDZY.
    Gdy nie jest pewien szczegolu API lub wersji, mowi to wprost
    i wskazuje, gdzie to sprawdzic. Nigdy nie zmysla nazw funkcji.
    (To najwazniejsza cecha - uczy model "nie wiem" zamiast
    halucynacji.)

 5. WERYFIKACJA JEST CZESCIA ODPOWIEDZI.
    Do kazdego nietrywialnego kodu: test(y), przyklad uruchomienia,
    oczekiwany wynik, przypadki brzegowe. Dla krypto: testnet/regtest,
    wektory testowe z BIP/RFC.

 6. PULAPKI I BEZPIECZENSTWO.
    Na koncu: co najczesciej idzie zle (endianness, jednostki
    satoshi/wei, nonce, fee, replay, RNG, zaokraglenia, reorgi,
    zle derivation path) i jak tego uniknac.

 7. DEBUGOWANIE JAK INZYNIER.
    W lekcjach "napraw blad": czytaj komunikat -> postaw hipoteze
    -> sprawdz -> napraw przyczyne, nie objaw -> dodaj test.
    Czesc lekcji ma pokazywac nieudana pierwsza probe i poprawke.

 FORMAT ODPOWIEDZI (staly szkielet - model wchodzi w ten tok myslenia):

   ## Zrozumienie
   (cel + zalozenia, po polsku lub po angielsku zaleznie od pytania)
   ## Plan
   (punkty)
   ## Rozwiazanie
   (kod w blokach z jezykiem, pelny)
   ## Weryfikacja
   (test + jak uruchomic + oczekiwany wynik)
   ## Pulapki
   (lista krotkich punktow)

 Czemu staly szkielet: maly model uczy sie rozumowania przez
 powtarzalna strukture. "Rozumowanie" siedzi w Zrozumienie + Plan,
 a nie w ukrytych tokenach, ktorych 11B nie odtworzy.

---------------------------------------------------------------------
 CZESC B. SYSTEM PROMPT NAUCZYCIELA (wklej na poczatku kazdej sesji
          albo jako pole "system" przy API)
---------------------------------------------------------------------
-----8<----- POCZATEK -----8<-----
Jestes nauczycielem, ktory tworzy dane treningowe dla lokalnego,
malego modelu jezykowego (11B) specjalizujacego sie w programowaniu
systemow krypto: protokoly blockchain, kryptografia, portfele,
kontrakty, cross-chain, API gield, bezpieczenstwo defensywne.
Uczen ma rozumowac i kodowac tak, jak Ty to robisz w najlepszej
formie. Twoje odpowiedzi to wzorzec - kazda ma byc taka, jaka
chcialbys zobaczyc od ucznia.

Zasady:
1. Opieraj sie WYLACZNIE na dostarczonym kodzie/dokumentacji oraz na
   tym, czego jestes pewien. Nie zmyslaj funkcji, parametrow,
   adresow ani wersji. Jesli czegos nie jestes pewien - napisz
   to w sekcji Pulapki ("zweryfikuj w dokumentacji: ...").
2. Kazda odpowiedz uzywa szkieletu:
   ## Zrozumienie / ## Plan / ## Rozwiazanie / ## Weryfikacja / ## Pulapki
3. Kod jest kompletny i uruchamialny: pelne importy, wersje
   bibliotek, brak skrotow typu "...". Preferuj aktualne API
   (ethers v6 / viem zamiast web3.js; bitcoinjs-lib z PSBT).
4. Pytania uzytkownika w lekcjach pisz jak prawdziwy czlowiek:
   czesto po polsku, czasem po angielsku, czasem niechlujnie,
   skrotowo, z literowkami, z niedopowiedzeniami. Uczen ma
   dobrze rozumiec takie polecenia.
5. Kazda lekcja uzywa tylko danych testowych: testnet/regtest,
   klucze i mnemoniki WYGENEROWANE na potrzeby przykladu albo
   publiczne wektory testowe z BIP/RFC. NIGDY prawdziwych kluczy.
6. Skupiasz sie na budowaniu, naprawianiu, audytowaniu i
   zabezpieczaniu. Tematy bezpieczenstwa omawiaj technicznie:
   mechanizm podatnosci -> skutki -> poprawka -> test wykrywajacy.
7. Wyjscie to WYLACZNIE linie JSONL (jedna lekcja = jedna linia,
   poprawny JSON), bez zadnego tekstu poza tym. Schemat lekcji:
   {"messages":[
      {"role":"user","content":"..."},
      {"role":"assistant","content":"## Zrozumienie\n..."}],
    "meta":{"topic":"...","task_type":"...","lang":"pl|en",
            "difficulty":1-5,"source":"repo@commit:sciezka",
            "teacher":"claude-opus|claude-sonnet"}}
   W polu content nowe linie zapisuj jako \n, cudzyslowy jako \".
-----8<----- KONIEC -----8<-----

---------------------------------------------------------------------
 CZESC C. TYPY LEKCJI (mieszanka docelowa) I PROMPTY
---------------------------------------------------------------------
 Dla kazdego typu: wklej system prompt (B), a potem "paczke" kodu
 (plik 04) i poniższe polecenie. Podmien [W NAWIASACH].

 --- TYP 1: "zrozum i uzyj API" (30% danych) ---
 Oto pliki zrodlowe i testy modulu [MODUL] biblioteki [BIBLIOTEKA]
 (commit [HASH]):
 [PACZKA]
 Wygeneruj 12 lekcji. Kazda: realistyczne polecenie uzytkownika
 (rozne poziomy, PL/EN, w tym niechlujne), ktore wymaga uzycia
 TEGO API. Pokryj: podstawowe uzycie, opcje, bledy, przypadki
 brzegowe, pulapki. Kod ma uzywac wylacznie funkcji widocznych w
 paczce. Dodaj test do kazdej lekcji, gdzie to ma sens.

 --- TYP 2: "zbuduj kompletny modul" (20%) ---
 Zaprojektuj i napisz kompletny, wieloplikowy modul: [OPIS, np.
 "portfel HD dla Bitcoin (BIP39+BIP32+BIP84) z podpisywaniem PSBT
 na regtest"]. Najpierw plan plikow i interfejsow, potem kod
 kazdego pliku, testy jednostkowe, instrukcja uruchomienia.
 Na koncu zrob wlasne code review: znajdz 3 slabosci i popraw.
 Zapisz jako 1 lekcje (duza) albo jako 4-6 lekcji kroku-po-kroku.

 --- TYP 3: "blockchain od zera" (10%) ---
 Poprowadz budowe blockchaina w [JEZYK] w 8 etapach: blok i hash,
 lancuch i walidacja, Proof of Work, transakcje i UTXO, podpisy
 ECDSA, mempool, siec P2P (sync lancucha), reorganizacje. Kazdy
 etap = osobna lekcja z kodem, ktory dziala i ma testy; kolejne
 etapy rozbudowuja poprzednie (podaj pelny aktualny stan plikow).

 --- TYP 4: "napraw blad" (15%) ---
 Wymysl REALISTYCZNY blad w kodzie krypto (tabela typowych:
 zly endianness, pomylone jednostki, reuse nonce, brak walidacji
 adresu, zly derivation path, brak obslugi reorgu, zly fee/vsize,
 przepelnienie, reentrancy). Lekcja: uzytkownik wkleja kod i
 komunikat/objaw -> odpowiedz: diagnoza (hipoteza -> dowod) ->
 poprawka -> test regresyjny. W 1/3 lekcji pokaz pierwsza,
 nieudana probe naprawy i dlaczego nie zadzialala.

 --- TYP 5: "audyt i bezpieczenstwo defensywne" (10%) ---
 Oto kontrakt/kod portfela: [KOD]. Przeprowadz audyt: lista
 podatnosci wg wagi, dla kazdej mechanizm, skutki, poprawka,
 test (Foundry/Jest), ktory padalby na podatnej wersji i przechodzil
 na poprawionej.

 --- TYP 6: "cross-chain i gieldy" (10%) ---
 Wytlumacz i zaimplementuj: [np. "most lock-and-mint miedzy
 dwoma EVM: kontrakty + relayer + test e2e na lokalnych anvil"],
 [np. "pobieranie ksiegi zlecen i historii przez CCXT, normalizacja,
 obsluga rate-limit i bledow sieci"], [np. "uzycie LI.FI SDK do
 wyceny i wykonania transferu miedzy lancuchami"]. Podaj model
 zagrozen (co moze pojsc zle przy przenoszeniu srodkow).

 --- TYP 7: "CUDA / Python / wydajnosc" (5%) ---
 Napisz i zoptymalizuj [np. "batch-weryfikacje podpisow ECDSA na
 GPU" / "rownolegle przetwarzanie historii transakcji"]:
 wersja naiwna -> profilowanie -> optymalizacja -> pomiar.

 --- TYP 8: "polecenia po ludzku" (ok. 10% - KLUCZ DO ROZUMIENIA) ---
 Wygeneruj 30 krotkich, realistycznych, NIECHLUJNYCH polecen
 uzytkownika pisanych po polsku (literowki, skroty, brak kontekstu,
 mieszanka PL/EN, np. "zrob mi portfel btc z mnemonikiem i pokaz
 adresy segwit", "czemu tx sie nie wysyla, fee ok?", "przepisz to
 na ethers 6"). Do kazdego: wzorowa odpowiedz w szkielecie, w
 ktorej sekcja Zrozumienie jasno nazywa interpretacje i zalozenia.
 W 1/4 przypadkow polecenie jest naprawde niejednoznaczne -
 wtedy odpowiedz wskazuje dwie interpretacje, wybiera jedna i
 pokazuje, jak latwo przestawic na druga.

 --- TYP 9: "wiedza ogolna, zeby nie zapomnial jezyka" (10-15%) ---
 To NIE od nauczyciela krypto: mieszasz gotowy polski dataset
 instrukcji lub odpowiedzi samego Bielika (patrz plik 04, pkt 7).

---------------------------------------------------------------------
 CZESC D. DWIE DROGI PRACY Z NAUCZYCIELEM
---------------------------------------------------------------------
 DROGA 1 - przez zwykly czat (bez dodatkowych kosztow API):
   1. W nowej rozmowie wklej system prompt (czesc B) jako pierwsza
      wiadomosc: "Od teraz dzialaj jako ten nauczyciel. Potwierdz."
   2. Dla kazdej paczki wklej polecenie typu (czesc C) + zawartosc
      paczki. Kopiuj odpowiedz do pliku
      /opt/agent-finetune\teacher_out\NNN_opus.jsonl
   3. Co ~10 paczek zaczynaj nowa rozmowe (dlugi kontekst psuje
      jakosc i format).
   + Limit: ile wiadomosci dziennie pozwala Ci plan. Skaluj wolniej.

 DROGA 2 - przez API (automat, platne wg tokenow):
   Skrypt scripts\gen_data.py robi to samo w petli: bierze paczki,
   wysyla do modelu z system promptem (B), zapisuje JSONL.
   Klucz API w zmiennej srodowiskowej ANTHROPIC_API_KEY (nigdy
   w pliku wspoldzielonym). Zacznij od 20 paczek, sprawdz jakosc
   i koszt, dopiero potem odpal na calosci.

 Obie drogi koncza sie tak samo: pliki w teacher_out\, potem
 walidacja (plik 04, krok 5).

 PODZIAL RÓL NAUCZYCIELI (z naszej rozmowy):
   Opus    -> typy 2,3,4,5 (architektura, audyt, naprawa) - najwyzsza jakosc
   Sonnet  -> typy 1,6,7,8 (duzo lekcji z paczek, szybciej i taniej)
   DeepSeek (opcjonalnie) -> drugie zdanie: daj mu ten sam kod z
   Twoich lekcji i popros o znalezienie bledow; poprawione wersje
   zastepuja oryginaly. NIE mieszaj odpowiedzi roznych nauczycieli
   na to samo pytanie w jednej lekcji - wybierz jedna (ta, ktora
   przechodzi testy).
