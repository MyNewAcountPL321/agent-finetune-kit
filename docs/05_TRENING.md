=====================================================================
 05 - TRENING QLoRA (Bielik 11B na RTX 4090)
=====================================================================
Wszystko w WSL, w venv:   source ~/ai/venv/bin/activate

---------------------------------------------------------------------
 CO TO JEST QLoRA (w 5 zdaniach)
---------------------------------------------------------------------
 Model bazowy jest zamrozony i zaladowany w 4-bit (~7 GB). Trenujesz
 tylko male "nakladki" (adaptery LoRA, ~1% parametrow) doklejone do
 warstw uwagi i MLP. Dzieki temu 11B miesci sie w 24 GB z duzym
 zapasem. Wynik treningu to maly plik "adapter" (setki MB), ktory
 potem scalasz z baza. Nic nie "rosnie" - model dostaje nowe wzorce
 i wiedze w istniejacych wagach. Mozesz robic kolejne rundy na tym
 samym adapterze.

---------------------------------------------------------------------
 KROK 1. TEST PROBNY (zawsze zaczynaj od tego)
---------------------------------------------------------------------
   python /opt/agent-finetune/scripts/train.py \
       --train /opt/agent-finetune/data/train.jsonl \
       --eval  /opt/agent-finetune/data/eval.jsonl \
       --out   /opt/agent-finetune/runs/smoke --smoke
 Robi ~20 krokow na 64 lekcjach. Sprawdza: czy model sie laduje,
 czy format czatu jest dobry (skrypt wypisuje przyklad), czy VRAM
 sie miesci (wypisze "Szczyt VRAM"). Oczekiwane: 14-20 GB.
 Jesli OOM (brak pamieci): --max-seq 2048 albo --batch 1 --grad-accum 16.

 PATRZ na wypisany "PRZYKLAD ZRENDEROWANEJ LEKCJI": powinien miec
 znaczniki tur czatu Bielika, pytanie uzytkownika i odpowiedz ze
 szkieletem "## Zrozumienie ...". Jesli wyglada dziwnie (brak
 znacznikow roli) - zatrzymaj i napisz do mnie, bo to zepsuje trening.

---------------------------------------------------------------------
 KROK 2. PIERWSZY PRAWDZIWY TRENING (zalazek 300 lekcji)
---------------------------------------------------------------------
   python .../train.py --train .../data/train.jsonl \
       --eval .../data/eval.jsonl --out .../runs/run01 \
       --epochs 3 --lr 2e-4
 Przy 300 lekcjach daj 3 epoki (malo danych = wiecej przejsc).
 Czas: kilkanascie-kilkadziesiat minut. W trakcie obserwuj:
   loss (treningowy) - powinien spadac z ok. 1.2-1.6 do ok. 0.6-0.9
   eval_loss         - powinien spadac razem z nim; gdy treningowy
                       leci w dol a eval_loss ROSNIE = przeuczenie
                       (model uczy sie na pamiec). Wtedy: mniej epok
                       albo wiecej roznorodnych danych.
 Wynik: runs\run01\adapter

---------------------------------------------------------------------
 KROK 3. TEST WYNIKU (zanim cokolwiek skalujesz)
---------------------------------------------------------------------
 Uzyj eval_prompts.txt (plik 07) i sprawdz 20 polecen. Porownaj z
 niedouczonym Bielikiem. Jesli widzisz: szkielet odpowiedzi, lepszy
 kod krypto, dobre zrozumienie polecen - format dziala. Dopiero
 wtedy zbieraj wiecej lekcji (plik 04) i trenuj ponownie.

---------------------------------------------------------------------
 KROK 4. PELNY TRENING (2-5 tys. lekcji)
---------------------------------------------------------------------
   python .../train.py ... --out .../runs/run02 \
       --epochs 2 --lr 2e-4 --max-seq 4096
 Z 3000 lekcji (srednio ~1500 tokenow) 2 epoki to rzad godzin na
 4090. Zapisuj runy w osobnych folderach - zawsze mozesz wrocic.

---------------------------------------------------------------------
 USTAWIENIA - po co sa i kiedy zmieniac
---------------------------------------------------------------------
 --rank 32      "pojemnosc" adaptera. 16 = lzej, 64 = wiecej wiedzy
                (zuzywa wiecej VRAM). 32 to dobry start; przy 5k+
                lekcji i slabych wynikach sprobuj 64.
 --lr 2e-4      szybkosc uczenia. Zbyt wysoka = model "psuje sie"
                (nonsens, petle). Przy kolejnych rundach (continue)
                uzywaj 1e-4 lub 5e-5.
 --epochs       2-3. Wiecej = ryzyko wkuwania na pamiec.
 --max-seq      dlugosc kontekstu treningowego. 4096 na start. Lekcje
                dluzsze sa pomijane (skrypt pokaze ile). Dla "kompletny
                modul wieloplikowy" sprobuj 8192 (VRAM wzrosnie).
 --batch/--grad-accum  efektywny batch = batch*grad-accum (domyslnie 16).

---------------------------------------------------------------------
 KOLEJNE RUNDY (iteracja = mistrz)
---------------------------------------------------------------------
 Mozesz douczac TEN SAM adapter nowymi lekcjami (zwlaszcza tymi z
 bledow wykrytych w tescie, plik 07):
   python .../train.py --train data/train_round2.jsonl \
       --out runs/run03 --continue-from runs/run02/adapter \
       --lr 1e-4 --epochs 2
 UWAGA: jesli dane rundy 2 sa wylacznie "poprawkami bledow", dolej do
 nich losowe 30-50% starych lekcji, zeby model nie zapomnial reszty
 ("katastroficzne zapominanie"). Najbezpieczniej: trenuj od zera na
 powiekszonym, pelnym zbiorze, gdy masz czas.

---------------------------------------------------------------------
 PROBLEMY
---------------------------------------------------------------------
 * CUDA out of memory       -> zmniejsz --max-seq, --batch 1, zamknij
                               inne programy uzywajace GPU.
 * Argument 'xxx' not found (TRL/Unsloth) -> wersje bibliotek sie
   zmieniaja; wklej caly blad do rozmowy ze mna.
 * Model po treningu "gada glupoty" / powtarza zdania -> lr za wysoki
   lub za duzo epok na malym zbiorze; zmniejsz.
 * Odpowiedzi nie maja szkieletu -> za malo lekcji lub nauczyciel
   nie trzymal szkieletu (validate_data to odrzuca - sprawdz rejects).
 * WSL zawiesza sie/zamyka -> za malo RAM w .wslconfig (plik 01).

---------------------------------------------------------------------
 ZAAWANSOWANE (pozniej, gdy podstawy dzialaja)
---------------------------------------------------------------------
 * Trening tylko na odpowiedziach (nie na pytaniach): Unsloth ma
   train_on_responses_only - sprawdz w docs.unsloth.ai; wymaga
   dopasowania znacznikow tur czatu Bielika. Daje czesto czystszy
   efekt.
 * DPO / preferencje: para (dobra odpowiedz, zla odpowiedz) dla
   tego samego pytania - np. dobra = przeszla testy, zla = nie
   przeszla. Uczy model odrozniac dzialajacy kod od niedzialajacego.
   To naturalny "etap 2" po SFT, gdy zbierzesz parom z wykonania.
 * Rejection sampling (bardzo skuteczne): Twoj dotrenowany model
   generuje po 8 odpowiedzi na pytanie, wykonujesz testy, do
   nastepnej rundy bierzesz tylko te, ktore przeszly. Model uczy
   sie na wlasnych najlepszych wynikach. Wymaga wykonawcy testow
   (plik 04, krok 5).
