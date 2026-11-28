LEKCJE CLAUDE OPUS - spis i priorytety
=======================================
Pliki:
  opus_bitcoinjs_0023_0025.txt   - surowe lekcje (<<<LEKCJA>>> ... <<<KONIEC>>>)
  opus_bitcoinjs_0023_0025.jsonl - te same lekcje w JSONL (meta.teacher = opus-5-chat)
  Wszystkie przeszly validate_data.validate() (szkielet, sekrety, odmowy, node --check).

Partia 1 (bitcoinjs-lib, paczki 0023 i 0025; 0001-0022 byly juz zrobione):
  1. fix_bug      CLTV: sequence 0xffffffff + locktime ustawiany po sighashu
  2. build_module P2WSH + CSV przez Psbt, wlasny finalizer, kolejnosc witnessa, MINIMALIF
  3. fix_bug (EN) 7.0.4: konflikt witnessUtxo/nonWitnessUtxo, jednostki sat, getFee/feeRate
  4. fix_bug      BIP49/84: coin type 1' i network w zewnetrznym p2sh (wektor 2Mww8d...)
  5. api_usage    wysokosc bloku z coinbase (BIP34), OP_1..OP_16 na regtescie

Co jest NAJCENNIEJSZE dla modelu-eksperta od kodu krypto (kolejnosc pracy):
  1. Podpisywanie i budowa transakcji BTC: PSBT, sighash, segwit/taproot, timelocki,
     fee/vsize (bitcoinjs-lib reszta paczek, bitcoin__bips: 32/39/68/141/143/174/340-342).
  2. EVM po stronie klienta: ethers v6 + viem (bigint, wei/gwei, nonce, EIP-1559,
     EIP-712, typed data, decodowanie logow/revertow).
  3. Kryptografia niskiego poziomu: noble-curves/hashes, scure-bip32/39
     (secp256k1, schnorr, ed25519, endianness, Uint8Array).
  4. Solidity w praktyce: OpenZeppelin, solady, Uniswap v2/v3 core (rounding,
     reentrancy, unchecked, matematyka fixed-point) - tu z kodem .sol mozna robic audyty.
  5. API gield i cross-chain: ccxt, LI.FI SDK.
  Najwiecej daja lekcje typu fix_bug (blad w pytaniu + poprawka + "dlaczego"),
  bo ucza diagnozy, a nie tylko przepisywania przykladow z docs.

Partia 2 (noble-curves v2.4, paczki 0001-0003, 0014, 0015, 0019-0020, 0028-0029, 0035-0036;
wczesniej 0 lekcji z tego repo):
  opus_noble_curves_v2_0001_0036.txt / .jsonl
  1. fix_bug      personal_sign po migracji v1->v2: prehash (sha256(keccak)) + kolejnosc recid||r||s vs r||s||v
  2. fix_bug      BIP340: auxRand losowy domyslnie, pubkey x-only 32B, wyjatek vs false; runner test-vectors.csv
  3. build_module (EN) Taproot BIP86 na golym noble: TapTweak, lift_x, negacja d przed tweakiem, wektor BIP86
  4. fix_bug      ECDH noble (33B 02|x) vs node/OpenSSL (32B x) vs libsecp256k1 (sha256(02|x)); HKDF
  5. fix_bug      stare podpisy BTC: hashtype, format:'der', prehash:false, high-S konsensus vs polityka, normalizacja
  Weryfikacja: wszystkie oczekiwane wartosci policzone NIEZALEZNIE (wlasna impl. secp256k1/keccak/
  RFC6979/BIP340/bech32m w Pythonie) + ECDH i podpisy DER potwierdzone przez OpenSSL w node.
  Wektory oficjalne zgodne: BIP340 #0, BIP86 m/86'/0'/0'/0/0, hashMessage("hello"), adres klucza 1.
  UWAGA: samego noble nie dalo sie uruchomic (npm zablokowany w VM) - przed treningiem warto
  odpalic bloki kodu z `npm i @noble/curves@2 @noble/hashes@2` (exec_filter_multi).

Nastepne w kolejce (0 lekcji): wevm__viem (684 paczki), paulmillr__scure-bip32/39, bitcoin__bips.

Partia 3 (viem 2.58.7; wczesniej 0 lekcji z tego repo):
  opus_viem_2_58_batch1.txt / .jsonl
  1. fix_bug      kwoty przez Number(): 8.2 USDC -> 8199999, "1e-7", parseUnits ZAOKRAGLA (half-away), formatUnits->Number
  2. fix_bug      permit ERC-2612: domena bez version (viem wyprowadza EIP712Domain z obecnych pol),
                  ERC-5267 eip712Domain(), porownanie z DOMAIN_SEPARATOR, parseSignature -> v,r,s
  3. build_module (EN) offline signer EIP-1559: wymagane pola, nonce '0x' footgun, parseTransaction +
                  recoverTransactionAddress przed broadcastem, max cost
  4. fix_bug      dekodowanie revertow: OZ5 custom errors (EIP-6093) poza erc20Abi, err.walk(),
                  ContractFunctionRevertedError.data/reason/signature, Panic, Error(string)
  5. fix_bug      indekser wplat: ERC-20 vs ERC-721 Transfer (ten sam topic0), strict:false -> value undefined,
                  checksum vs lowercase, BRAK filtra log.address = falszywe tokeny
  Weryfikacja: parseUnits/formatUnits = uruchomiony ORYGINALNY Value.ts z viem (node --experimental-strip-types);
  EIP-712 (zgodny z oficjalnym "Mail" z EIP-712), raw tx EIP-1559, selektory i topiki - niezalezna impl. w Pythonie;
  zachowanie parseEventLogs/decodeEventLog/ContractFunctionRevertedError wyprowadzone z kodu paczki.
  Bloki ```ts przechodza node --experimental-strip-types --check. Pelne uruchomienie wymaga npm i viem@2.58.

Nastepne w kolejce: paulmillr__scure-bip32/39 (HD wallety), bitcoin__bips, viem dalej (nonceManager,
  estimateFeesPerGas, EIP-7702 signAuthorization, ERC-6492).

Partia 4 (scure-bip32 2.4.0 + scure-bip39 2.4.0; wczesniej 0 lekcji):
  opus_scure_bip32_bip39.txt / .jsonl
  1. fix_bug      restore -> pusty portfel: mnemonicToSeed NIE waliduje (\n, wielkie litery, literowka),
                  passphrase.trim() = inny portfel, checksum 4 bity (128/2048 ostatnich slow przechodzi), fingerprint 73c5da0a
  2. fix_bug      watch-only z zpub: 'Version mismatch' (SLIP-132), sciezki tylko z ' (nie h), bech32 inline, zpub->xpub
  3. api_usage    SECURITY: account xpub + klucz prywatny 1 adresu (0/5) => odtworzenie xprv calego konta (2 poziomy)
  4. fix_bug      xprv w logach przez HDKey.toJSON(), crash logowania public HDKey ('No private key'),
                  getter privateKey zwraca KOPIE (fill(0) nic nie czysci) -> wipePrivateData()
  5. fix_bug      ETH: sciezki MetaMask (…/0'/0/i) vs Ledger Live (…/i'/0/0) vs Ledger legacy (…/0'/i), discover()
  Weryfikacja: niezalezna impl. BIP39/BIP32/base58check/bech32/keccak w Pythonie (lista slow z paczki);
  zgodne z oficjalnymi wektorami BIP39 (TREZOR), BIP84 (zpub, adresy), pierwszym adresem MetaMask.
  Enkoder bech32 z lekcji 2 uruchomiony w node (v0 i v1/bech32m OK). Bloki js przechodza node --check.
  Uwaga: README scure-bip32 podaje HDKey.HARDENED_OFFSET jako static, ale w zrodle to eksport modulu - lekcje
  uzywaja importu { HARDENED_OFFSET }.

Partia 5 (bitcoin/bips - implementacje REFERENCYJNE w Pythonie, kod URUCHOMIONY na oficjalnych wektorach):
  opus_bitcoin_bips_ref.txt / .jsonl
  1. build_module BIP158 filtry kompaktowe od zera (SipHash-2-4, (h*F)>>64, Golomb-Rice P=19, naglowek filtra)
                  -> 10/10 wierszy testnet-19.json OK (bajty filtra + naglowki)
  2. build_module BIP54: tx 64-bajtowe (rozmiar stripped!), regula coinbase nLockTime=h-1 i nSequence!=0xffffffff,
                  demonstracja niejednoznacznosci Merkle/SPV -> txsize.json 13/13, coinbases.json 7/7 OK
  3. fix_bug      MuSig2 2-of-2 taproot: key_sort (kolejnosc zmienia klucz - wektory BIP327), TapTweak w sesji,
                  partial_sig_verify przed agregacja; klucze potwierdzone niezalezna implementacja
  4. security     MuSig2: secnonce "wskrzeszony" z Redisa przy retry -> 3 podpisy czesciowe = klucz prywatny
                  (eliminacja Gaussa mod n, z parzystoscia R i Q; skuteczne 5/5 uruchomien)
  5. api_usage    BIP352 Silent Payments nadawca->odbiorca: co wchodzi do A_sum, negacja kluczy P2TR,
                  najmniejszy outpoint, ser32(k) big-endian; outputy zgodne z niezalezna implementacja
  Uwaga: send_and_receive_test_vectors.json (BIP352) nie ma w paczkach - lekcja to zaznacza.

Partia 6: AGENT / TOOL-USE + MULTI-TURN (paczka 01) - szczegoly i wymagane zmiany: UWAGI_TRENING_AGENT.txt
  opus_agent_01_canonical.jsonl (zrodlo) -> _native.jsonl (tool_calls, szablon Bielika v3.1) / _cline.jsonl (XML Cline)
  opus_multiturn_01.jsonl (+ _canonical)
  4 sesje agenta (nie wiem -> sprawdzam -> uruchamiam -> poprawiam) + 2 rozmowy po 4 tury usera.
  Wszystkie wyniki narzedzi PRAWDZIWE: VM uzytkownika (OpenSSL 3.0.2), pytest, grep po realnych plikach
  bitcoinjs-lib 7.0.5 / viem 2.58.7 z paczek, node --check, realne podpisane transakcje.
  Render przez prawdziwy chat_template.jinja Bielika: OK (spany asystenta = tury asystenta).
  narzedzia/agentfmt.py, narzedzia/render_bielik.py - walidacja, konwersja formatow, render.

Partia 7: AGENT v2 - format 1:1 z Cline (po weryfikacji na sesji + cline_ref). Szczegoly: UWAGI_TRENING_AGENT.txt
  opus_agent_02_native.jsonl (GLOWNY), opus_agent_02_canonical.jsonl (zrodlo), opus_multiturn_01_cline.jsonl
  narzedzia: run_commands/editor/read_files/ask_question (+search_codebase, fetch_web_content w definicjach),
  thinking przed kazdym wywolaniem (reasoning_content -> <think>), prawdziwy system prompt Cline, diff jak createLineDiff.
  opus_agent_01_* = PRZESTARZALE (stary protokol), nie trenowac.

Partia 8: AGENT paczka 03 (format Cline v2, edycje NAPRAWDE stosowane w piaskownicy, kazda komenda uruchomiona)
  opus_agent_03_native.jsonl (do treningu), opus_agent_03_canonical.jsonl (zrodlo)
  1. agent3_bigint_receipt_fees        node: "Cannot mix BigInt" (hex QUANTITY z RPC) + Number traci precyzje >2^53 wei;
                                       wynik sprawdzony niezaleznym obliczeniem w Pythonie
  2. agent3_compactsize_boundary       253 outputy = 0xfd: `<= 0xfd` w CompactSize; testy granic NAJPIERW czerwone, potem zielone
  3. agent3_testnet_ambiguity_signet   "dodaj testnet" -> ask_question (testnet3/testnet4/signet); stale z Bitcoin Core
                                       chainparams.cpp; magic signetu LICZONY z challenge'u; tb1 = niejednoznaczne -> AmbiguousNetwork
  4. agent3_tests_not_collected        "potwierdz ze zielono": nowe testy sie nie zbieraly (fee_tests.py) -> jawne uruchomienie
                                       -> prawdziwy bug int() vs ceil -> 6/6; agent NIE twierdzi sukcesu na "3 passed"
  5. agent3_cryptography_deterministic_ecdsa  introspekcja zainstalowanej cryptography 50.0.1 zamiast pamieci;
                                       oficjalny wektor RFC 6979 A.2.5; low-S dla Bitcoina; uczciwie: czego nie sprawdzil
  Stale z Bitcoin Core zweryfikowane w paczce bitcoin__bitcoin (src/kernel/chainparams.cpp, kernel/chainparams.h).
