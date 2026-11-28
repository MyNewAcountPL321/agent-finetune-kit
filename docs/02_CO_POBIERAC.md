=====================================================================
 02 - CO POBIERAC (surowy material do nauki)
=====================================================================
Zasada: model uczy sie z PRAWDZIWEGO kodu + testow + dokumentacji.
Najcenniejsze sa TESTY bibliotek (pokazuja poprawne uzycie) i
dokumentacja (tlumaczy "dlaczego").

Wszystko robisz w WSL, w  ~/ai/raw  (szybki dysk), skryptem:
   bash /opt/agent-finetune/scripts/clone_repos.sh
Skrypt uzywa  git clone --depth 1  (tylko ostatnia wersja, szybko,
malo miejsca) i zapisuje hash commita do  raw/MANIFEST.tsv
(potrzebny do wpisu "zrodlo" w danych i do sprawdzenia licencji).

Przy kazdym repo skrypt zapisuje licencje. W danych treningowych
trzymaj pole "license" - repozytoria na GPL/AGPL maja inne warunki
niz MIT/Apache. Do uzytku prywatnego/lokalnego to mniejszy problem,
ale jesli kiedys opublikujesz model - sprawdz to.

---------------------------------------------------------------------
 A. BITCOIN I PORTFELE BITCOIN
---------------------------------------------------------------------
 bitcoinjs/bitcoinjs-lib         referencyjna lib JS (PSBT, adresy, taproot)
 bitcoinjs/bip39, bip32, ecpair  mnemoniki, HD, klucze
 paulmillr/noble-curves          secp256k1/ed25519 (czysty, audytowany JS)
 paulmillr/noble-hashes          SHA/RIPEMD/HMAC/PBKDF2
 paulmillr/scure-bip32, -bip39   nowoczesne HD wallets / mnemoniki
 bitcoin/bitcoin                 Bitcoin Core (C++) - protokol, mempool, siec
 bitcoin/bips                    specyfikacje BIP (32,39,44,84,86,174,340-342...)
 bitcoin-core/secp256k1          biblioteka krzywej w C
 rust-bitcoin/rust-bitcoin       Bitcoin w Rust
 bitcoindevkit/bdk               gotowy "silnik portfela" (Rust)
 lightningnetwork/lnd            Lightning (Go)
 bitcoinbook/bitcoinbook         ksiazka "Mastering Bitcoin" (tekst, otwarta)

---------------------------------------------------------------------
 B. ETHEREUM / EVM
---------------------------------------------------------------------
 ethers-io/ethers.js             ethers v6 (portfele, providery, kontrakty)
 wevm/viem                       nowoczesna alternatywa
 wevm/wagmi                      hooki React do portfeli
 ethereum/go-ethereum            klient (Go): EVM, p2p, konsensus wykonania
 ethereum/solidity               kompilator + dokumentacja Solidity
 ethereum/EIPs, ERCs             standardy (ERC-20/721/1155/4337...)
 ethereum/consensus-specs        specyfikacja Proof of Stake
 ethereum/web3.py                biblioteka Python
 OpenZeppelin/openzeppelin-contracts   wzorcowe, audytowane kontrakty
 foundry-rs/foundry              narzedzia (forge/cast/anvil) + testy
 NomicFoundation/hardhat         srodowisko JS do kontraktow
 Uniswap/v2-core, v3-core        klasyczny AMM - nauka DeFi
 ethereumbook/ethereumbook       "Mastering Ethereum" (otwarta)
 UWAGA: web3.js (ChainSafe/web3.js) zostalo zarchiwizowane (2025).
 Dodaj je TYLKO po to, zeby model rozumial stary kod; w lekcjach
 nauczyciel ma zawsze polecac ethers v6 / viem do nowych projektow.

---------------------------------------------------------------------
 C. SOLANA I INNE LANCUCHY
---------------------------------------------------------------------
 anza-xyz/agave                  klient Solany (Rust)
 anza-xyz/solana-web3.js         klient JS
 coral-xyz/anchor                framework programow Solany
 solana-labs/solana-program-library   przyklady programow
 cosmos/cosmos-sdk               Cosmos (Go) - budowa wlasnego lancucha
 paritytech/polkadot-sdk         Substrate/Polkadot (Rust)

---------------------------------------------------------------------
 D. BLOCKCHAIN "OD ZERA" (nauka budowy)
---------------------------------------------------------------------
 Jeiwan/blockchain_go            prosty blockchain w Go + seria artykulow
 (szukaj tez: "simple blockchain python/rust/typescript tutorial" -
  wybieraj repo z testami i README tlumaczacym budowe krok po kroku)
 Bitcoin Developer Guide         https://developer.bitcoin.org/devguide/
 Ethereum docs                   https://ethereum.org/en/developers/docs/
 Wlasna seria lekcji: "zbuduj blockchain w Pythonie/TypeScript" -
 to genialny material do wygenerowania przez nauczyciela (plik 03).

---------------------------------------------------------------------
 E. CROSS-CHAIN, GIELDY, DANE
---------------------------------------------------------------------
 lifinance/sdk                   LI.FI SDK (agregacja mostow)
 ccxt/ccxt                       ujednolicone API 100+ gield
 (mosty: czytaj kontrakty i dokumentacje z wybranych protokolow,
  np. Wormhole, LayerZero, Axelar, Across - klonuj ich repozytoria
  kontraktow i docs; to najlepsze zrodlo "jak dziala przeniesienie
  srodkow z lancucha na lancuch")
 Wzorce do wyuczenia: lock-and-mint, burn-and-mint, liquidity pools,
 light clients, relayery, weryfikacja dowodow, oracle.

---------------------------------------------------------------------
 F. CUDA / PYTHON / WYDAJNOSC
---------------------------------------------------------------------
 NVIDIA/cuda-samples             oficjalne przyklady CUDA
 NVIDIA/cutlass                  wysokowydajne jadra (wzorce)
 NVIDIA/cccl                     Thrust/CUB - rownolegle algorytmy
 Dokumentacja: CUDA C++ Programming Guide (docs.nvidia.com/cuda)
 Python: numba, cupy, pytorch - wzorce przetwarzania wsadowego

---------------------------------------------------------------------
 G. BEZPIECZENSTWO (zeby pisal kod odporny i umial audytowac)
---------------------------------------------------------------------
 crytic/not-so-smart-contracts   katalog klasycznych bledow kontraktow
 SunWeb3Sec/DeFiVulnLabs         podatnosci + testy Foundry
 sherlock-audit / code-423n4     publiczne raporty audytow (GitHub)
 trailofbits/building-secure-contracts   dobre praktyki
 ConsenSys/smart-contract-best-practices
 Uczysz je w formie: "oto podatny kod -> dlaczego -> poprawka ->
 test, ktory wykrywa blad". To jest obrona/audyt, nie atak.

---------------------------------------------------------------------
 I. ZERO-KNOWLEDGE / ROLLUPY (wspolczesne krypto, coraz wazniejsze)
---------------------------------------------------------------------
 iden3/circom                    jezyk do pisania obwodow ZK
 iden3/snarkjs                   generowanie/weryfikacja dowodow zk-SNARK
 zkcrypto/bellman                biblioteka ZK w Rust
 arkworks-rs/groth16             implementacja Groth16 (Rust)
 scroll-tech/mpt-circuit         przyklad obwodu dla rollupu (zkEVM)
 ethereum-optimism/optimism      Optimism (optimistic rollup, Go+Solidity)
 OffchainLabs/nitro               Arbitrum Nitro (rollup)
 matter-labs/zksync-era          zkSync Era (zk-rollup)

---------------------------------------------------------------------
 J. ACCOUNT ABSTRACTION I SMART-CONTRACT WALLETY
---------------------------------------------------------------------
 eth-infinitism/account-abstraction   ERC-4337 (konta bez EOA, "wallet jako kontrakt")
 safe-global/safe-smart-account       Gnosis Safe - standard multisig-kontraktowy
 stackup-wallet/stackup-bundler       bundler ERC-4337 (Go)
 Nowoczesne portfele to coraz czesciej kontrakty, nie tylko klucze -
 to kluczowa dziedzina do nauczenia modelu obok klasycznych portfeli.

---------------------------------------------------------------------
 K. NARZEDZIA BEZPIECZENSTWA (statyczna analiza / fuzzing)
---------------------------------------------------------------------
 crytic/slither                  statyczny analizator Solidity (Python)
 crytic/echidna                  fuzzer kontraktow (Haskell, ale wyniki/raporty
                                  i wzorce uzycia warto uczyc)
 ConsenSys/mythril               analiza bezpieczenstwa EVM
 Model uczy sie na WYNIKACH i WZORCACH tych narzedzi (jak czytac
 raport, jak naprawic znalezione podatnosci) - to wzmacnia profil
 "audytor/obronca" z sekcji G.

---------------------------------------------------------------------
 L. ORACLE I DANE ON-CHAIN
---------------------------------------------------------------------
 smartcontractkit/chainlink      kontrakty oracle (ceny, VRF, automatyzacja)
 graphprotocol/graph-node        indeksowanie danych blockchain (The Graph)

---------------------------------------------------------------------
 M. HARDWARE WALLETY (integracja aplikacji z urzadzeniem)
---------------------------------------------------------------------
 LedgerHQ/ledgerjs               JS SDK do komunikacji z Ledger
 trezor/trezor-firmware           (fragmenty dot. protokolu - firmware samo
                                  w sobie ogromne, bierz glownie docs/python)
 Uczy: jak aplikacja (nie atakujacy) rozmawia z portfelem sprzetowym -
 to rozne API niz software wallet.

---------------------------------------------------------------------
 N. PYTHON - BINDINGI KRYPTOGRAFICZNE (szybsze/bezpieczniejsze niz czysty Python)
---------------------------------------------------------------------
 ofek/coincurve                  bindingi do libsecp256k1 (C) - produkcyjne ECDSA
 ethereum/py_ecc                 krzywe eliptyczne w Pythonie (BLS, alt_bn128 - uzywane w ZK)

---------------------------------------------------------------------
 O. CUDA - KONKRETNIE POD KRYPTO (uzupelnienie sekcji F)
---------------------------------------------------------------------
 Gotowych "oficjalnych" repo CUDA pod krypto jest malo (w wiekszosci to
 zamkniete narzedzia do miningu) - model uczy sie WZORCOW z sekcji F
 (cuda-samples, cutlass, cccl) i stosuje je do zadan z lekcji typu 7
 (plik 03): batch-weryfikacja podpisow ECDSA, rownolegle liczenie
 hashy (SHA256/Keccak) na GPU, masowe generowanie/sprawdzanie adresow
 z danego zakresu (do legalnych celow: odzyskiwanie WLASNEGO
 zapomnianego fragmentu klucza, testy obciazeniowe wlasnej infrastruktury).
 Python: cupy, numba.cuda - najszybsza droga do prototypu przed C++/CUDA.

---------------------------------------------------------------------
 H. GOTOWE DATASETY (Hugging Face) - SPRAWDZ CZY ISTNIEJA
---------------------------------------------------------------------
 Ponizsze nazwy pochodza z wczesniejszej rozmowy; nie zweryfikowalem
 ich osobiscie. Wejdz na huggingface.co/datasets i wyszukaj. Brak
 jednego nie jest problemem - i tak glowne dane robisz sam.
   - andstor/smart_contracts            zweryfikowane kontrakty ETH
   - YosepMulia/web3-llm-instructions   instrukcje Web3
   - solanaclawd/solana-clawd-instruct  instrukcje Solana
   - bigcode/the-stack-v2 (podzbior)    ogolny kod (Python/JS/Rust/Solidity)
 Ogolny dataset polskich instrukcji (zeby model nie zapomnial jezyka):
   szukaj: "polish instruction dataset", "speakleash" (SpeakLeash
   publikuje dane), "open-orca polish". Cel: 10-20% mieszanki.

---------------------------------------------------------------------
 MIEJSCE NA DYSKU
---------------------------------------------------------------------
 Wszystkie repozytoria z listy (--depth 1) = ok. 15-40 GB. Masz 2 TB,
 wiec spokojnie. Model bf16 ~22 GB, adaptery LoRA ~0.3-1 GB kazdy,
 GGUF ~7 GB. Catkiem wystarczy.
