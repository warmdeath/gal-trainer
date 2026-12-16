# gal-trainer

Un allenatore (trainer) per **Geometria e Algebra Lineare** (Politecnico di Milano, corso 082747),
da terminale e da browser, costruito sulle note ufficiali del corso `Note_GAL26.pdf` (Davide
Frapporti, 2026-27). È pensato per chi ha perso delle lezioni e deve recuperare prima dell'esame
di gennaio. Tutto è in italiano, con il termine inglese tra parentesi dove aiuta: *rango (rank)*,
*autospazio (eigenspace)*.

- **26 argomenti nell'ordine delle note**, da §0.1 vettori geometrici a §5.6 isometrie, più un
  argomento extra sulle *coniche* e un capitolo bonus sull'IA. Ogni argomento ha una breve
  lezione: prima l'intuizione, poi le definizioni con i termini del corso (*rango*, *nucleo*,
  *autospazio*, ...). Gli esempi svolti vengono dalle note.
- **Esercizi casuali illimitati, con numeri "puliti"** (87 generatori). Scrivi la risposta e hai
  subito il riscontro. Se sbagli, il trainer nomina l'errore probabile ("hai calcolato BA invece
  di AB", "hai usato i coefficienti di Fourier con una base non ortogonale", "questo è
  det(A − tI), le note usano det(tI − A)", ...) e mostra la soluzione completa passo passo,
  nella notazione delle note.
- **Aritmetica esatta**: frazioni e radici esatte come `12*sqrt(11)/11`. Niente approssimazioni.
- **Il materiale ufficiale del corso, già dentro**: tutti gli 8 *Fogli di esercizi* e i 4 *Quiz*
  (385 esercizi, 341 corretti in automatico, gli altri autovalutati con una risposta modello).
  Le *Esercitazioni* scritte a mano sono collegate pagina per pagina agli esercizi che risolvono.
- **37 temi d'esame veri (2021–2026), da svolgere in condizioni d'esame**: tutti quelli del
  docente di quest'anno (con le soluzioni ufficiali) e quelli del docente precedente, trascritti
  domanda per domanda (690 voci, 589 corrette in automatico). Un `tema` a tempo si svolge come
  lo scritto vero (1 h 45, 10 domande + esercizi, voto /32), e un **piano di studio** li
  distribuisce da oggi alla data del tuo esame.
- **Pronto per il materiale nuovo**: metti i PDF appena scaricati accanto alle note e lancia
  `gal ingest`. Vengono riconosciuti, divisi in esercizi e sono subito utilizzabili.
- **Verificato con sympy**: ogni generatore, risolutore e chiave di risposta ufficiale è
  controllato nei test (circa 2900).
- **Profilo dei progressi**: padronanza (mastery) per argomento, ripasso a intervalli (spaced
  repetition) degli argomenti deboli e un comando `prossimo` che sceglie cosa fare. Le
  **simulazioni d'esame** a tempo mescolano gli argomenti e danno un voto in trentesimi.
- **Anche nel browser e sul telefono**: la stessa app gira in una pagina web (Python dentro il
  browser), con i progressi in comune con il terminale. Vedi [Versione browser](#versione-browser).
- **Bonus — perché serve all'IA**: una piccola rete neurale costruita da zero con le operazioni
  sulle matrici del corso, spiegata passo passo e addestrata dal vivo su XOR.

## Avvio rapido (Linux / macOS)

```bash
git clone <questo repo> gal-trainer && cd gal-trainer
python3 -m venv .venv && source .venv/bin/activate
pip install -e .            # installa rich e prompt_toolkit e crea il comando `gal`
gal                         # oppure: python -m gal
```

Serve Python 3.10 o più recente.

## Installazione su Windows

### Opzione A — WSL (consigliata)

WSL ti dà un vero terminale Linux: le matrici in Unicode si vedono bene e il prompt ha la
cronologia e le frecce.

1. Apri **PowerShell come amministratore** ed esegui:
   ```powershell
   wsl --install
   ```
   Riavvia quando te lo chiede. Ubuntu viene installato di default. Apri "Ubuntu" dal menu
   Start e scegli nome utente e password Linux.
2. Nel terminale Ubuntu:
   ```bash
   sudo apt update && sudo apt install -y python3 python3-venv python3-pip git
   git clone <questo repo> ~/gal-trainer && cd ~/gal-trainer
   python3 -m venv .venv && source .venv/bin/activate
   pip install -e .
   gal
   ```
3. Usa **Windows Terminal** (preinstallato su Windows 11, gratis nel Microsoft Store su
   Windows 10). Il suo font predefinito (Cascadia Mono) mostra bene le parentesi ⎡ ⎤ e simboli
   come ⟨ ⟩ √ ∈.
4. Le volte successive apri Ubuntu ed esegui:
   ```bash
   cd ~/gal-trainer && source .venv/bin/activate && gal
   ```

Suggerimento: da Esplora file di Windows trovi i file di WSL in `\\wsl$\Ubuntu\home\<tuo-utente>`.

### Opzione B — Windows nativo

1. Installa Python 3.10+ da python.org e spunta **"Add python.exe to PATH"**.
2. In **Windows Terminal** (PowerShell):
   ```powershell
   cd $HOME; git clone <questo repo> gal-trainer; cd gal-trainer
   py -m venv .venv
   .venv\Scripts\Activate.ps1      # se è bloccato: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   pip install -e .
   gal
   ```
   Se alcuni simboli appaiono come quadratini, scegli il font "Cascadia Mono" nelle impostazioni
   del terminale. La vecchia console `cmd.exe` funziona, ma si vede peggio.

## Come si usa

Ogni comando ha un nome italiano; il nome inglese tra parentesi funziona ugualmente.

```
gal> oggi                  # (today) il percorso guidato: riprende da dove eri (lezione, serie, ripassi)
gal> percorso              # (path) a che punto sei in ogni argomento e micro-argomento
gal> serie det             # (series) la serie di esercizi di un argomento, micro-argomento per micro-argomento
gal> prossimo              # (next) decide il trainer: il tema previsto oggi, una lezione, esercizi, un ripasso
gal> argomenti             # (topics) tutti gli argomenti, la tua padronanza, quando tocca il ripasso
gal> impara rank           # (learn) lezione + esempi svolti dalle note, poi esercizi
gal> esercizi det          # (practice) esercizi illimitati ('q' per smettere); anche: p det, o solo: det
gal> ripasso               # (review) gli argomenti il cui ripasso scade oggi
gal> esame                 # (exam) 6 esercizi, 60 minuti, voto /30; 'esame 3 25' = 3 esercizi, 25 min
gal> statistiche           # (stats) progressi, argomenti deboli, esercizi ufficiali risolti, esami
gal> fogli                 # (sheets) Fogli / Quiz / Esercitazioni ufficiali e i tuoi progressi
gal> foglio 3              # (sheet) il Foglio di esercizi 3 in ordine (salta quelli già giusti)
gal> quiz                  # 10 domande di quiz a caso (teoria); 'quiz 2' = il Quiz 2 in ordine
gal> ufficiali eigen       # (official) gli esercizi ufficiali di un argomento; 'item F02-E4a' = uno solo
gal> piano                 # (plan) il tuo piano di studio: quale tema in quale giorno, fino all'esame
gal> tema                  # (paper) svolgi il tema previsto, in condizioni d'esame (timer, /32)
gal> temi                  # (papers) tutti i 37 temi; 'tema P2602AV1' ne svolge uno preciso
gal> regole                # (examinfo) le regole dello scritto e dell'orale
gal> dimostrazioni 7       # (proofs) dimostrazioni e domande aperte del Foglio 7, con i tuoi voti
gal> voto F07-E13 F07-E14 s F05-E2a p   # (grade) voti delle dimostrazioni fatte su carta (s / p / n, 0.7, 3/4)
gal> passati aggiungi      # (past add) registra un esame vero fatto su carta e corretto
gal> passati               # (past) i tuoi esami passati e la tua "preparazione all'esame" /30
gal> dataesame 2027-01-18  # (examdate) imposta la data del tuo esame
gal> sync esporta          # salva il profilo in un file .json (per il browser o un altro computer)
gal> sync gist token <T>   # sincronizzazione automatica con un gist segreto di GitHub (vedi sotto)
gal> ia                    # (ai) capitolo bonus: una piccola rete neurale
```

Puoi anche lanciare un singolo comando direttamente dalla shell: `gal prossimo`,
`gal esercizi gram`, `gal --seed 7 esame 2 20`.

### Come scrivere le risposte

| tipo di risposta        | esempio                                              |
|-------------------------|------------------------------------------------------|
| numero                  | `-3/2`, `0.5`, `2*(1-3)`                              |
| reale esatto            | `12/sqrt(11)`, `2sqrt(3)/3`, `√2`                     |
| vettore                 | `(1, -2, 3/2)` oppure `1 -2 3/2`                      |
| matrice                 | `1 2; 3 4` (righe separate da `;`)                    |
| base / più vettori      | `(1,0,1); (0,1,1)`, oppure `nessuno` per {0}          |
| insieme delle soluzioni | `nessuna`, `(1,2,0)`, `(1,0,0) + t(1,1,0) + s(0,0,1)` |
| equazioni               | `x - 2z - 3w = 0; y + 2z + 2w = 0` (qualsiasi sistema equivalente) |
| polinomio               | `t^3 - 4t^2 + 5t - 2` oppure `(t-1)^2(t-2)`           |
| sì / no, scelta         | `sì`, `s`, `no`, `n`; `a`, `b`, ...                    |

Scrivi `?` per il formato atteso, `salta` per vedere la soluzione, `q` per smettere. Una
risposta che non si riesce a leggere non conta mai come errore.

Ogni forma corretta è accettata: un'altra base dello stesso sottospazio, un altro punto o
un'altra direzione di una retta, un sistema equivalente di equazioni cartesiane, qualsiasi
matrice P con P⁻¹AP diagonale, oppure vettori di Gram-Schmidt riscalati.

### Il percorso guidato: `oggi`

Se non sai da dove cominciare, scrivi `oggi` (nel browser: la scheda **Oggi**). Il trainer
riprende esattamente da dove eri, come un segnalibro:

1. **lezione** dell'argomento (intuizione, definizioni, esempi svolti dalle note);
2. **serie**: l'argomento è diviso in micro-argomenti (per i sistemi: *forma a scala*, poi
   *MEG*). Per ognuno servono da 1 a 3 risposte giuste di fila, secondo la difficoltà; i
   micro-argomenti si alternano, e una risposta sbagliata azzera solo il conto di quel
   micro-argomento. È come una via d'arrampicata con i rinvii: se cadi, torni all'ultimo rinvio,
   non a terra. Se l'argomento lo conosci già, «Lo so già» ti fa partire subito dalla serie;
3. **ripassi** degli argomenti finiti dopo 1, 3, 7, 14, 30 e 60 giorni.

Il percorso segna *cosa hai fatto* e non torna mai indietro; la padronanza misura *come va
adesso* e può scendere. Sono due cose diverse: una giornata storta non ti richiude un
argomento. Gli argomenti successivi si sbloccano in ordine, ma puoi sempre aprirne uno
(«Apri comunque»): il percorso è una guida, non una gabbia. `percorso` mostra la tabella completa.

### Quante ore servono

`piano` (e la scheda **Oggi** nel browser) stima le ore che ti mancano: ogni argomento pesa
3, 4,5 o 6 ore secondo quanto è pesante (la lezione è circa il 40%), ogni tema d'esame la sua
durata più la correzione, ogni ripasso un quarto d'ora. Diviso per i giorni fino all'esame dà
le **ore al giorno**, con un giudizio (ci stai con margine / ci stai, con costanza / ci stai
solo con giornate piene / così non ci stai). Se non ci stai, il trainer non ti abbassa l'obiettivo: ti dice come arrivarci (salta le
lezioni degli argomenti che sai già, aggiungi giorni, ...). Sono stime, ma servono a vedere il
problema in tempo e non la settimana prima.

### Progressi, ripasso a intervalli e `prossimo`

I progressi sono salvati in `~/.gal_trainer/profile.json`. Imposta `GAL_TRAINER_HOME` o usa
`--profile` per tenerli altrove.

- **Padronanza (mastery)** per argomento: per i primi esercizi è la media dei tuoi punteggi,
  poi una media mobile. Un argomento è *padroneggiato* con padronanza ≥ 75%, almeno 3 esercizi
  e un'ultima risposta che non sia un fallimento.
- **Ripasso a intervalli (spaced repetition, scatole di Leitner)**: una risposta del tutto
  corretta sposta l'argomento nella scatola successiva, quindi il ripasso arriva più tardi
  (0, 1, 2, 4, 7, 14 giorni). Una risposta sbagliata lo riporta alla scatola 0, da ripassare
  di nuovo oggi.
- **`prossimo`** sceglie, in quest'ordine:
  0. il tema d'esame che il tuo piano prevede per oggi (vedi sotto);
  1. gli argomenti deboli da ripassare;
  2. gli argomenti padroneggiati il cui ripasso è scaduto;
  3. il prossimo argomento del corso, dopo eventuali prerequisiti incerti;
  4. quando tutto è padroneggiato: i fogli e i quiz ufficiali non ancora risolti, poi una
     simulazione d'esame.

`esercizi` inserisce anche, circa 3 volte su 10, un esercizio ufficiale di quell'argomento che
non hai ancora risolto. Le simulazioni d'esame a volte includono un vero esercizio d'esame preso
dai fogli (*"Dal tema d'esame ..."*), con tutte le sue parti concatenate come sul tema vero.

### Dimostrazioni ed esami veri (corretti da te)

Le dimostrazioni non si possono correggere in automatico, quindi le correggi tu:
- sul momento, mentre svolgi un foglio (`s` / `p` / `n` dopo la risposta modello), oppure
- dopo, tutte insieme. Scrivile su carta, poi inserisci i voti, uno per esercizio o lo stesso
  voto per una serie:

  ```
  voto F07-E13 F07-E14 s F05-E2a p Q01-C1 3/4
  ```

  Un id senza lettera (`F01-E2`) indica tutte le sue parti. Un id senza voto (`voto F07-E13`)
  prima mostra l'esercizio e la risposta modello, poi chiede il voto. I voti possono essere
  `s` (1), `p` (½), `n` (0), `0.7`, `70%` o punti come `3/4`.

I **temi d'esame veri** mostrano il formato reale dell'esame, quindi pesano **2×** rispetto a un
risultato normale. Svolgi il tema su carta, correggilo tu (o fallo correggere da un altro
agente), poi lancia `passati aggiungi`. Ti chiede:
- il nome del tema, per esempio `tema 07/02/2024`;
- la data in cui l'hai svolto, chi l'ha corretto e i minuti usati;
- per ogni esercizio, i suoi argomenti (`systems, rank`) e i tuoi punti (`5/8`).

Ogni esercizio aggiorna poi la padronanza dei suoi argomenti con peso 2. Un esercizio andato
male rimanda i suoi argomenti al ripasso di oggi, così `prossimo` li riprende. Se hai solo il
totale, usa `passati aggiungi tema giugno 2025 27/33`: conta nelle statistiche ma non cambia la
padronanza degli argomenti. `statistiche` e `passati` mostrano un voto di **preparazione
all'esame**: la media pesata delle tue ultime 5 simulazioni ed esami veri, con i temi veri che
contano 2×. `passati rm 3` cancella il record 3.

## Temi d'esame e piano di studio

L'esame (da *Informazioni sull'esame*, `Informazioni_esame_GAL.pdf`): uno **scritto** di
1 h 45 min con 10 domande a risposta multipla (1 punto l'una) ed esercizi aperti (22 punti),
32 punti in tutto; con **16 punti** sei ammesso all'**orale** (definizioni, esempi,
controesempi, teoremi e dimostrazioni su tutto il programma). La *prova in itinere* facoltativa
(60 min, 5 domande + 1 esercizio, 16 punti, capitoli 1–3) conta al primo appello invernale come
max(PC, ⅔(PI + PC)). Scrivi `regole` per il riassunto.

`temi` elenca i 37 temi trascritti da `Esami_anni_precedenti-<data>/` e
`Esami_A.A._202627-<data>/`:
- **docente di quest'anno** (2025-26 e l'itinere del 30/10/2026, 13 temi): chiavi controllate
  con le *Soluzioni* ufficiali;
- **docente precedente** (2021–2025, 24 appelli, Parte A + Parte B unite in un solo tema):
  senza soluzioni ufficiali, quindi ogni chiave è stata ricavata a mano e quelle calcolabili
  sono ricontrollate con sympy in `tests/test_paper_keys.py`.

`tema <id>` ne svolge uno in condizioni d'esame. Il timer scorre nella barra in basso e non ci
sono riscontri finché non consegni. Scrivi dimostrazioni e spiegazioni su carta e premi Invio.
Alla fine le correggi con la risposta modello (severo come l'esaminatore: conta anche la
chiarezza). Il risultato mostra Parte I e Parte II, il totale /32 (itinere /16) e se saresti
ammesso all'orale. Viene registrato come tema vero (peso 2× sulla padronanza) e conta nella
preparazione all'esame. `tema P2602AV1 libero` toglie il tempo.

**Il piano di studio** (`piano`) distribuisce i temi sui giorni che mancano alla data del tuo
esame (`dataesame`):
- **due volte a settimana** (mercoledì e sabato), poi **a giorni alterni nelle ultime due
  settimane**, con l'ultimo tema due giorni prima dell'esame;
- **prima i temi di itinere da 60 minuti** (capitoli 1–3, mentre recuperi il resto);
- poi gli appelli più recenti del docente precedente;
- infine gli appelli del docente di quest'anno, il più recente per ultimo come prova generale.

`prossimo` e la schermata iniziale ti dicono quando tocca un tema. Un giorno saltato resta in
sospeso finché non svolgi il tema, e `piano ricalcola` ridistribuisce i temi rimasti a partire
da oggi (per esempio dopo aver cambiato la data dell'esame). Il tuo itinere di ottobre 2026 è
nel piano come esercitazione: rifarlo mostra quanta strada hai fatto.

## Versione browser

La stessa app gira anche in una pagina web: il pacchetto Python del trainer viene eseguito
dentro il browser da [Pyodide](https://pyodide.org) (Python compilato in WebAssembly), quindi
esercizi, correzione esatta, diagnosi degli errori, temi a tempo e piano di studio sono gli
stessi del terminale. Le formule (matrici, sistemi, M^B_C(f), radici) sono scritte come sulla
carta con [KaTeX](https://katex.org); se KaTeX non si carica restano leggibili come testo.
In fondo alla pagina c'è la versione del trainer. L'interfaccia è pensata per il telefono: matrici e vettori si scrivono in
caselline con un tastierino (−, /, √, parentesi), le scelte multiple sono pulsanti, e nei temi
d'esame il timer resta fisso in alto.

### Sullo stesso computer: `gal web`

```bash
gal web
```

costruisce il sito (la prima volta scarica Pyodide dal registro npm, circa 6 MB, e ne controlla
l'impronta), lo serve su `http://127.0.0.1:8765/` e apre il browser. Qui i progressi si
uniscono **da soli** al profilo del terminale: ogni risposta data nel browser finisce in
`~/.gal_trainer/profile.json`, e quello che fai nel terminale compare nel browser quando torni
sulla pagina. Il server risponde solo a questo computer. Opzioni: `--port 9000`, `--no-open`,
`--profile percorso.json`, `--pyodide-tarball pyodide-0.29.5.tgz` (se l'hai già scaricato).

### Sul telefono o sul tablet: la pagina claude.ai

La pagina "GAL Trainer" pubblicata su claude.ai (la trovi nella tua galleria degli artifact; è
privata finché non la condividi) funziona su qualsiasi dispositivo in cui hai fatto l'accesso.
I progressi si salvano nel tuo spazio privato della pagina e si sincronizzano da soli tra i
tuoi dispositivi; in alto a destra vedi dove sono salvati ("salvato qui · cloud ✓").

**La prima volta su ogni dispositivo** la pagina ti chiede il motore Python. Il visualizzatore
di claude.ai lascia caricare alla pagina solo gli script di pochi siti, non file binari come il
WebAssembly, quindi questa parte la fornisci tu, una volta sola:
1. tocca **«Scarica pyodide-0.29.5.tgz»**: è il pacchetto ufficiale, dal registro npm (5,6 MB);
2. tocca **«Seleziona il file scaricato»** e scegli il file. Se il sistema l'ha già estratto in
   una cartella `package` (a volte succede con Safari sul Mac), seleziona da lì
   `pyodide.asm.wasm`, `python_stdlib.zip` e `pyodide-lock.json`; va bene anche il `.tar`.

Ogni file è confrontato con l'impronta SHA-256 di quello ufficiale, scritta nella pagina: un
file diverso viene rifiutato. Poi resta salvato nel browser (IndexedDB) e dalle volte
successive la pagina parte da sola. Il file non viene caricato da nessuna parte. In
navigazione privata il browser non lo conserva, quindi te lo richiede a ogni apertura.

Per rifare la pagina dopo aver modificato il codice, `gal web --artifact --out cartella/`
produce i file da pubblicare: `page.html`, `app.js` e `gal-bundle.js` (nessun file di Pyodide).

### Spostare i progressi a mano: il file di profilo

Tra il terminale e la pagina claude.ai (o tra due computer) il profilo viaggia come file `.json`:
- nel browser: **Profilo → Esporta profilo (.json)** e **Profilo → Importa profilo…** (oppure
  incolla il testo del file);
- nel terminale: `sync esporta [file.json]` e `sync importa file.json`.

L'importazione è un'**unione (merge)**, non una sovrascrittura: gli esercizi fatti solo
dall'altra parte vengono aggiunti, ognuno contato una volta anche se importi due volte lo
stesso file; i temi svolti e gli esami registrati si sommano senza doppioni; per la data
d'esame e il piano vince la modifica più recente. Puoi quindi esportare e importare in tutte e
due le direzioni senza perdere niente.

### Sincronizzazione automatica con un gist di GitHub

Per non dover esportare e importare a mano tra il terminale e `gal web` (anche su computer
diversi), i progressi possono stare in un **gist segreto** del tuo account GitHub: un file
`gal-profile.json` che il trainer scarica, unisce al tuo profilo e ricarica, da solo.

1. Su GitHub: **Settings → Developer settings → Personal access tokens → Fine-grained
   tokens → Generate new token**. Come permessi basta **Gists: Read and write** (account
   permissions). Copia il token.
2. Nel terminale: `sync gist token <il-token>`. Il token resta solo in
   `~/.gal_trainer/gist.json` (leggibile solo da te). Da lì in poi il trainer sincronizza
   all'avvio e all'uscita; `sync gist ora` lo fa subito, `sync gist scollega` dimentica il token.
3. Nel browser con `gal web` (o su un altro computer): **Profilo → Sync tra computer (gist GitHub)**,
   incolla lo stesso token. La pagina sincronizza dopo ogni esercizio.

Anche qui è un'unione, mai una sovrascrittura, e il file viene ricaricato solo se è cambiato.
La pagina claude.ai non lo usa: si sincronizza già da sola tra i tuoi dispositivi.

### Pubblicarla altrove (facoltativo)

`gal web --build-only --out sito/` costruisce un sito statico completo (Pyodide incluso, circa
14 MB) che funziona su qualsiasi hosting di file statici, per esempio GitHub Pages. Lì i
progressi restano nel browser di ogni dispositivo; per spostarli usa esporta/importa.

## Materiale ufficiale del corso

I PDF scaricati dal sito del corso stanno accanto a `Note_GAL26.pdf`:

| cartella                   | cosa                                   | nel trainer |
|----------------------------|----------------------------------------|-------------|
| `Esercizi-<data>/`         | *Fogli di esercizi* 1–8                | `foglio 1` … `foglio 8` (F01–F08) |
| `Quiz-<data>/`             | *Quiz* 1–4 (risposta multipla + *compiti*) | `quiz`, `quiz 1` … (Q01–Q04) |
| `Esercitazioni-<data>/`    | soluzioni scritte a mano in aula       | collegate a ogni esercizio (ES01–ES07) |
| `Esami_anni_precedenti-<data>/`, `Esami_A.A._<anno>-<data>/` | temi d'esame (+ *Soluzioni*) | `temi`, `tema <id>`, `piano` (P…) |

Ogni esercizio è stato trascritto a mano in `gal/bank/data/*.toml`. Quelli di calcolo (sistemi,
ranghi, basi, Grassmann, matrici di applicazioni lineari, autovalori, discussioni "al variare
di λ", ...) sono corretti in modo esatto come gli esercizi generati, con la stessa diagnosi
degli errori. Dimostrazioni e domande "fai un esempio" sono **autovalutate**: scrivi la
risposta (su carta o nel trainer), il trainer mostra la risposta modello e ti dai un voto,
`s` (giusta), `p` (in parte) o `n`. Quando un esercizio è stato risolto in aula, la soluzione
indica dove: *"Risolto in aula (a mano): Esercitazione 2, p. 4 → Esercitazioni-20261117/2026-10-07
Esercitazione 2.pdf"*.

### Aggiungere materiale nuovo (fogli, quiz, temi d'esame)

1. Scarica la cartella dal sito del corso e decomprimila accanto a `Note_GAL26.pdf`, per
   esempio `Esercizi-20261201/`. Vengono esaminate le cartelle che si chiamano `Esercizi*`,
   `Esercitazioni*`, `Quiz*`, `Esami*`, `Temi*` o `material/`. Riscaricare una cartella intera
   va bene: i file che hai già sono riconosciuti dal contenuto (SHA-256) e ignorati.
2. Esegui

   ```bash
   gal ingest
   ```

   Il trainer ti avvisa anche all'avvio quando vede PDF che non conosce ancora. Per ogni PDF
   nuovo estrae il testo, lo divide a *Esercizio N* / *Domanda N* / *Compito N*, indovina
   l'argomento di ogni voce e scrive un nuovo file sorgente `gal/bank/data/F09.toml` (fogli
   `F..`, quiz `Q..`, esercitazioni `ES..`, altro `X..`). I nuovi esercizi sono subito
   utilizzabili, come voci autovalutate (`foglio 9`).
3. Per farli correggere in automatico, dai a ogni voce un `task` e i suoi `data`: vedi "Adding
   course material" in `CLAUDE.md` (oppure chiedi a Claude Code di "trascrivere F09"). Poi
   lancia `pytest`: ogni risposta viene verificata con sympy.

L'estrazione del testo richiede `pdftotext` (Ubuntu/WSL: `sudo apt install poppler-utils`)
oppure il pacchetto `pypdf` (`pip install -e '.[ingest]'`). Se un PDF già importato viene
sostituito da una versione rivista con lo stesso nome, `gal ingest` lo segnala come *cambiato*:
controlla le differenze, poi accettalo con `gal ingest --rehash`.

## Sviluppo

```bash
pip install -e '.[dev]'    # pytest + sympy
pytest                     # ~2900 test, meno di un minuto
GAL_E2E=1 GAL_PYODIDE_TARBALL=pyodide-0.29.5.tgz pytest tests/test_web_e2e.py   # il browser, in Chromium (lento)
```

Vedi `CLAUDE.md` per l'architettura e `REVIEW.md` per le scelte di progetto, le
semplificazioni e le idee per il futuro.
