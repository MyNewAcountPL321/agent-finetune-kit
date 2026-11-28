=====================================================================
 09 - DPO: ucz model wybierac DZIALAJACY kod (etap C, dokonczenie)
=====================================================================
To jest "etap 2" po SFT (plik 05). Rozni sie od zwyklego DPO tym, do
czego sluzy: nie uczy modelu "nigdy nie odmawiaj", tylko "spomiedzy
dwoch rozwiazan TEGO SAMEGO zadania wybierz to, ktore dziala".
Sedzia to test jednostkowy (obiektywny), nie usera nauczyciela.

Kiedy to robic: dopiero gdy masz dzialajacy SFT (pliki 04-05-07) i
widzisz w testach (plik 07), ze model czasem generuje niedzialajacy
kod obok dobrego. DPO wzmacnia preferencje "dobry > zly" na podstawie
realnych prob Twojego wlasnego modelu.

---------------------------------------------------------------------
 KROK 1. Zadania z ukrytym testem (jesli jeszcze nie masz)
---------------------------------------------------------------------
 Plik data\tasks.jsonl: jedna linia = jedno zadanie.
   {"id": "nazwa", "prompt": "Napisz funkcje X, ktora robi Y...",
    "test": "assert X(...) == ...\n..."}
 Prompt MUSI podawac dokladna nazwe/sygnature funkcji, ktora test
 wola. Test pisz z publicznych wektorow (BIP/RFC) albo zleć
 nauczycielowi: "dla kazdej lekcji w train.jsonl napisz zadanie bez
 gotowej odpowiedzi i test asercyjny z publicznych wektorow - bez
 odwolywania sie do Twojej wlasnej odpowiedzi". Przyklad gotowy:
 examples\przyklad_zadania.jsonl.

---------------------------------------------------------------------
 KROK 2. Generowanie wielu prob (pass I fail)
---------------------------------------------------------------------
 Model w Ollamie (wyeksportowany SFT, plik 06):
   python scripts/gen_attempts.py --tasks data/tasks.jsonl \
       --model bielik-krypto-sft --n 8 --out data/attempts.jsonl
 Temperatura jest wyzej niz w zwyklym tescie (domyslnie 0.9) - chcemy
 zobaczyc ROZNORODNE proby, w tym te, ktore sie nie udaja. To normalne
 i potrzebne: bez porazek nie ma z czego zbudowac pary "rejected".

---------------------------------------------------------------------
 KROK 3. Budowa par DPO
---------------------------------------------------------------------
   python scripts/build_dpo_dataset.py --in data/attempts.jsonl \
       --out data/dpo_pairs.jsonl --max-pairs-per-task 3
 Zadania, w ktorych wszystkie proby przeszly (model juz to umie) albo
 wszystkie zawiodly (brak kontrastu do nauczenia) sa pomijane -
 skrypt pokazuje ile. To normalne. Im wiecej zadan "w sam raz trudnych"
 (czesc pass, czesc fail), tym wiecej uzytecznych par.

---------------------------------------------------------------------
 KROK 4. Trening DPO (krotki, na adapterze SFT)
---------------------------------------------------------------------
   python scripts/dpo_train.py --sft-adapter runs/run02/adapter \
       --pairs data/dpo_pairs.jsonl --out runs/dpo01
 Ustawienia sa celowo ostrozne (lr=5e-6, 1 epoka, beta=0.1) - DPO
 latwo "przewraca" model przy zbyt mocnym treningu. Jesli masz
 <50 par, to za malo - zbierz wiecej zadan zanim odpalisz.

---------------------------------------------------------------------
 KROK 5. Test porownawczy (obowiazkowy)
---------------------------------------------------------------------
 Wyeksportuj runs\dpo01\adapter do GGUF (plik 06), zrob drugi model w
 Ollamie (np. bielik-krypto-dpo01) i porownaj z wersja SPRZED DPO na
 eval_prompts.txt (plik 07) ORAZ na data\tasks.jsonl przez
 gen_attempts.py jeszcze raz - sprawdz, czy odsetek "pass" na tych
 samych zadaniach wzrosl. Jesli wynik spadl - wroc do adaptera SFT,
 zmniejsz lr/epochs i sprobuj ponownie na wiekszym zbiorze par.

---------------------------------------------------------------------
 CZEGO TO NIE ROBI (i nie powinno robic)
---------------------------------------------------------------------
 * Nie uczy modelu "zawsze odpowiadaj, nigdy nie zglaszaj
   niepewnosci". Lekcje typu "nie jestem pewien, sprawdz w docs"
   (plik 03/08) zostaja i sa POZADANE - to nie jest to samo co
   niedzialajacy kod.
 * Nie zastepuje testow z pliku 07 - to dodatkowa runda, nie koniec
   petli. Po DPO nadal zbierasz porazki z realnej pracy i wracasz do
   SFT (plik 05) w kolejnych rundach.
 * Pary buduj WYLACZNIE z wlasnych prob modelu na zadaniach z testem.
   Nie z "Claude odmowil / Claude odpowiedzial", bo to uczy czegos
   zupelnie innego niz jakosc kodu.
