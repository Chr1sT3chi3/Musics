# Roland JD-XA : créer des sons et des morceaux multipistes

Ce guide part d'un programme vide et va jusqu'à un morceau fini à sept pistes.
Il couvre trois façons de travailler, que l'on peut mélanger :

- **sur la façade du JD-XA**, avec ses potentiomètres et son séquenceur de patterns ;
- **avec `jdxa`**, l'outil de ce dépôt : sons et partitions dans des fichiers YAML ;
- **avec un DAW** (Ableton Live, Reaper, Logic, Cubase…), pour arranger et enregistrer.

Il complète [GUIDE.fr.md](GUIDE.fr.md), qui explique le MIDI, le SysEx et chaque
commande de `jdxa`. L'installation est dans le [README](../README.md).

> **Ce qui est vérifié.** Les procédures sur la façade viennent du mode d'emploi et
> du *Parameter Guide* de Roland ([sources](#12-sources)). Les commandes `jdxa` et
> l'exemple ont été contrôlés à vide (`--dry-run`), **sans synthé branché** : les
> valeurs de réglage sont donc des points de départ à ajuster à l'oreille.

## Sommaire

1. [Les cinq choses à savoir avant de commencer](#1-les-cinq-choses-à-savoir-avant-de-commencer)
2. [Préparer le terrain](#2-préparer-le-terrain)
3. [Créer un son analogique](#3-créer-un-son-analogique)
4. [Créer un son numérique](#4-créer-un-son-numérique)
5. [Croiser les deux moteurs](#5-croiser-les-deux-moteurs)
6. [Huit recettes de sons](#6-huit-recettes-de-sons)
7. [Assembler un programme multipiste](#7-assembler-un-programme-multipiste)
8. [Morceau, méthode A : le séquenceur du JD-XA](#8-morceau-méthode-a--le-séquenceur-du-jd-xa)
9. [Morceau, méthode B : `jdxa play`](#9-morceau-méthode-b--jdxa-play)
10. [Morceau, méthode C : un DAW](#10-morceau-méthode-c--un-daw)
11. [Dépannage](#11-dépannage)
12. [Sources](#12-sources)

---

## 1. Les cinq choses à savoir avant de commencer

**1. Un programme contient huit parties.** Quatre analogiques et quatre numériques.
Chacune a son propre son, son canal MIDI, son niveau et son panoramique. Un morceau
multipiste, c'est donc au plus huit instruments du JD-XA à la fois.

| Partie | Canal MIDI d'usine | Notes simultanées |
| --- | --- | --- |
| Analog 01 à 04 | 1 à 4 | **une seule par partie** |
| Digital 01 à 04 | 5 à 8 | plusieurs (accords) |

Les canaux 9 à 16 servent par défaut au pilotage d'appareils externes (`[MIDI CTRL]`).

**2. Une partie analogique est monophonique.** Un accord envoyé à une partie
analogique ne sonne pas en entier. Pour des accords analogiques, il faut le bouton
**[Poly Stack]**, qui réunit les quatre parties analogiques en un seul instrument à
quatre voix. Vous perdez alors les trois autres instruments analogiques. La
répartition la plus simple : basse, grosse caisse et mélodie en analogique ;
nappes, accords et percussions en numérique.

**3. « Partie » et « tone » sont deux niveaux différents.** Le *tone* est le son
(oscillateurs, filtre, enveloppes). La *partie* est la tranche de mixage qui
l'utilise (canal, niveau, panoramique, réverbération).

**4. Rien n'est sauvegardé tant que vous n'appuyez pas sur [Write].** Changer de
programme ou éteindre efface le son **et** le pattern en cours. Le point décimal
du numéro de programme s'allume quand il y a des modifications non enregistrées.

**5. Un pattern dure quatre mesures au maximum,** en 4/4, et il est enregistré dans
le programme. Un morceau complet demande donc d'enchaîner des programmes, ou de
passer par `jdxa play` ou un DAW.

### Quelle méthode choisir ?

| Vous voulez… | Méthode |
| --- | --- |
| Improviser, trouver une boucle, jouer sans ordinateur | A : séquenceur du JD-XA |
| Écrire un morceau de A à Z dans un fichier texte versionné | B : `jdxa play` |
| Arranger longuement, automatiser, enregistrer l'audio, mixer | C : DAW |

---

## 2. Préparer le terrain

### Repérer les boutons

| Bouton | Rôle |
| --- | --- |
| **Select** [01]-[04] | Choisit la partie que les potentiomètres **modifient** |
| **On** [01]-[04] | Choisit la partie que le clavier **joue** (et que le séquenceur enregistre) |
| [Shift] + **On** [01]-[04] | Coupe ou rétablit une partie (clignotant = coupée) |
| Curseur [◀] [▶] puis [-] [+] | Choisit un paramètre à l'écran, puis le modifie |
| [Shift] + curseur | Saute au groupe de paramètres précédent ou suivant |
| [Exit] + un potentiomètre | Affiche la valeur **sans la changer** |

L'erreur la plus fréquente est de confondre Select et On : on joue une partie et on
en modifie une autre. En cas de doute, allumez le même numéro dans les deux rangées.
On ne peut pas sélectionner des parties analogiques et numériques en même temps.

### Partir d'un programme vide

1. Choisissez un programme sans importance pour vous.
2. Maintenez **[Shift]** et appuyez sur **[Program Select]** (Init).
3. Choisissez `PROGRAM` avec le curseur et [-] [+]. (`PART`, `PARTIAL` et `PATTERN`
   ne réinitialisent que cet élément.)
4. **[Enter]**, puis encore **[Enter]** pour confirmer.

L'Init ne touche que la mémoire temporaire. Le programme enregistré reste intact
tant que vous n'écrivez pas par-dessus.

### Enregistrer

1. **[Write]**, puis `PROGRAM`, puis **[Enter]**.
2. Saisissez le nom avec le curseur et [-] [+], puis **[Enter]**.
3. Choisissez l'emplacement avec [-] [+], ou [Bank] et [01]-[16].
   Le nom affiché en dessous est celui du programme qui sera **écrasé**.
4. **[Enter]**, puis **[Enter]**. N'éteignez pas pendant l'écriture.

Pour une copie de sécurité complète sur clé USB : [Menu] → `UTILITY` → `BACKUP`.

### Avec `jdxa`

Le dépôt permet de faire la même chose depuis un fichier. Vérifiez la connexion :

```powershell
jdxa ports         # le JD-XA doit apparaître
jdxa identity      # il doit répondre
```

Si les notes passent mais pas les réglages, contrôlez deux paramètres du synthé
dans [Menu] → `SYSTEM` : `Rx Exclusive` sur `ON` (groupe `MIDI RX`) et `Device ID`
sur 17 (groupe `MIDI`).

---

## 3. Créer un son analogique

### Le trajet du signal

```
OSC 1 ─┐
OSC 2 ─┼─► MIXER ─► DRIVE + FILTRE ─► HPF ─► AMPLI ─► MFX ─► réverb / delay
AUX  ──┘               ▲                      ▲
(bruit, micro,     enveloppe              enveloppe
 partie numérique)  de filtre              d'ampli        + LFO 1 et LFO 2 partout
```

L'idée générale : les oscillateurs fournissent une matière riche, le filtre en
retire, les enveloppes font évoluer le tout dans le temps, les LFO le font bouger.

### Pas à pas : une basse sur Analog 01

Partez d'un programme initialisé. Allumez **Select [01]** et **On [01]** du bloc
ANALOG PART, et jouez une note grave entre chaque étape pour entendre la différence.

| Étape | Façade | Paramètre `jdxa` (`analog1_tone`) | Effet |
| --- | --- | --- | --- |
| 1. Matière | A-OSC1 : dent de scie | `osc1_waveform: SAW` | Son riche et brillant |
| 2. Épaisseur | A-OSC2 : carré, [Pitch] à -12 | `osc2_waveform: SQR`, `osc2_pitch_coarse: -12` | Ajoute l'octave du dessous |
| 3. Dosage | MIXER [A-OSC 1], [A-OSC 2] | `osc1_level: 115`, `osc2_level: 85` | L'OSC 2 soutient sans dominer |
| 4. Assombrir | Filtre LPF1, [Cutoff] bas | `filter_type: LPF1`, `filter_cutoff: 38` | Le son devient rond |
| 5. Attaque | [ENV Depth] à droite, FILTER [A] 0, [D] moyen, [S] bas | `filter_env_depth: 28`, `filter_env_decay_time: 48`, `filter_env_sustain_level: 15` | Un « pok » au début de chaque note |
| 6. Volume | AMP [A] 0, [S] haut, [R] court | `amp_env_attack_time: 0`, `amp_env_sustain_level: 90`, `amp_env_release_time: 22` | Notes nettes, sans traîne |
| 7. Grain | [Drive] vers 30 | `filter_drive: 30` | Saturation naturelle |
| 8. Expression | [Shift] + [ENV Depth] | `filter_env_velocity_sens: 20` | Jouer fort = plus brillant |

### Choisir le filtre

| Type | Caractère |
| --- | --- |
| `LPF1` | Quatre pôles, circuit typique de Roland : le choix par défaut |
| `LPF2` | Filtre en échelle à transistors, caractère marqué |
| `LPF3`, `HPF`, `BPF` | Filtre multimode, où la résonance change le son de façon spectaculaire |

Le bouton HPF séparé retire l'extrême grave. Il est utile sur une mélodie, pour
laisser la place à la basse.

### Les quatre enveloppes, en une image

```
niveau
  │   /\
  │  /  \______________        A : temps pour atteindre le maximum
  │ /    :            :\       D : temps pour redescendre au niveau S
  │/     :            : \      S : NIVEAU tenu tant que la touche est enfoncée
  └──A───D──────S──────R──►    R : temps d'extinction après le relâchement
```

| Vous voulez | A | D | S | R |
| --- | --- | --- | --- | --- |
| Percussion, pluck | 0 | court | 0 | court |
| Orgue, basse tenue | 0 | peu importe | haut | court |
| Nappe | long | long | haut | long |
| Cloche | 0 | long | 0 | long |

### Aller plus loin

- **[OSC Sync]** : l'OSC 1 recommence son cycle avec l'OSC 2. Donnez à l'OSC 1 une
  enveloppe de hauteur pour un son de lead agressif.
- **[Cross Mod] et [Ring Mod]** : timbres métalliques et cloches. Si `Mod Source`
  est sur AUX, la source AUX ne s'entend plus : elle ne sert qu'à moduler.
- **PW-SQR avec [PWM]** : un carré dont la largeur bouge avec le LFO imite deux
  oscillateurs désaccordés.
- **LFO** : [Pitch Depth] donne un vibrato, [Filter Depth] un wah, [Amp Depth] un
  trémolo. [Fade Time] retarde son arrivée, ce qui sonne plus naturel sur une mélodie.
- **[Tempo Sync]** cale la vitesse du LFO sur le tempo, en valeurs de notes.

---

## 4. Créer un son numérique

Un tone numérique empile jusqu'à trois **partiels**. Chaque partiel est un synthé
complet : oscillateur, filtre, ampli, enveloppes et LFO.

```
Partiel 1 : OSC ─► FILTRE ─► AMPLI ─┐
Partiel 2 : OSC ─► FILTRE ─► AMPLI ─┼─► MFX ─► réverb / delay
Partiel 3 : OSC ─► FILTRE ─► AMPLI ─┘
```

Les boutons **Select** et **On** du bloc PARTIAL fonctionnent comme ceux des parties :
Select pour modifier, On pour entendre. Pour régler un partiel, éteignez les autres.

### Les formes d'onde

En plus des ondes classiques, les partiels proposent :

- `SUPER-SAW` : plusieurs dents de scie désaccordées en une seule. Le curseur [PW]
  règle alors le désaccord (`super_saw_detune`) ;
- `NOISE` : souffle, charleston, caisse claire ;
- `PCM` : des échantillons (`wave_number` dans `jdxa`, liste dans le *Parameter Guide*).

### Pas à pas : une nappe sur Digital 01

1. Allumez **Select [01]** et **On [01]** du bloc DIGITAL PART, puis le partiel 1 seul.
2. **Partiel 1** : `SUPER-SAW`, désaccord vers 60, filtre LPF -24 dB, cutoff vers 60.
3. AMP : attaque vers 60, sustain haut, release vers 80. Jouez un accord : il doit
   apparaître en fondu.
4. **Partiel 2** : allumez-le (Select et On). Triangle, [Pitch] à -12, même enveloppe
   un peu plus lente.
5. **Largeur** : [Shift] + [Pitch] règle le panoramique du partiel sélectionné
   (`amp_pan` dans `jdxa`). Mettez le partiel 1 à gauche et le 2 à droite.
6. **Mouvement** : LFO triangle lent, un peu de [Filter Depth].

La même nappe en YAML :

```yaml
digital1_tone:
  name: Nappe Quai
  partial1_switch: ON
  partial2_switch: ON
  partial3_switch: OFF
  analog_feel: 35              # petite instabilité, comme un synthé analogique

digital1_partial1:
  osc_wave: SUPER-SAW
  super_saw_detune: 60
  filter_mode: LPF
  filter_slope: -24
  filter_cutoff: 60
  amp_env_attack_time: 60
  amp_env_sustain_level: 118
  amp_env_release_time: 82
  amp_pan: -24                 # à gauche
  lfo_shape: TRI
  lfo_rate: 14
  lfo_filter_depth: 8

digital1_partial2:
  osc_wave: TRI
  osc_pitch: -12
  osc_detune: 6
  amp_env_attack_time: 65
  amp_env_sustain_level: 118
  amp_env_release_time: 85
  amp_pan: 24                  # à droite
```

### Répartir le travail entre les partiels

| Stratégie | Exemple |
| --- | --- |
| Couches | Dent de scie + triangle à l'octave inférieure |
| Attaque + corps | Bruit très court + onde tenue |
| Fondamentale + harmonique | Sinus + sinus à +19 demi-tons qui s'éteint plus vite = cloche |
| Stéréo | Deux partiels proches, l'un à gauche, l'autre à droite |

---

## 5. Croiser les deux moteurs

C'est la particularité du JD-XA : faire passer un son **numérique** dans le filtre
et la saturation **analogiques**.

1. Allumez **On [01]** en analogique et en numérique.
2. Allumez **Select [01]** en analogique.
3. Dans MIXER, appuyez sur [Select] jusqu'à choisir la partie numérique
   (`D-PART` à l'écran, `aux_source: DIGITAL` dans `jdxa`).
4. Montez [AUX]. Baissez-le si le son écrête.

Les numéros sont liés : la partie analogique 01 ne peut recevoir que la numérique 01,
la 02 que la 02, etc. Pour que les deux parties reçoivent les mêmes notes depuis un
fichier ou un DAW, donnez-leur le même canal (`receive_channel`).

---

## 6. Huit recettes de sons

Valeurs de départ, sur l'échelle 0-127 du synthé. « Env. filtre » et « Env. ampli »
s'écrivent A / D / S / R.

| Son | Moteur | Oscillateurs | Filtre | Env. filtre (depth) | Env. ampli |
| --- | --- | --- | --- | --- | --- |
| **Basse ronde** | Analog | SAW + SQR à -12 | LPF1, cutoff 38 | 0/48/15/30 (+28) | 0/70/90/22 |
| **Basse acide** | Analog | SAW seul | LPF2, cutoff 30, réso 85 | 0/40/0/20 (+45) | 0/60/100/15 |
| **Lead** | Analog | 2 SAW, fine -6 / +6 | LPF2, cutoff 62 | 20/70/50/50 (+25) | 8/80/105/50 |
| **Grosse caisse** | Analog | SIN, env. de hauteur decay 22, depth +40 | LPF1, cutoff 90 | (0) | 0/52/0/45 |
| **Nappe** | Digital | SUPER-SAW + TRI à -12 | LPF, cutoff 60 | (0) | 60/90/118/82 |
| **Pluck** | Digital | SAW | LPF, cutoff 45, réso 25 | 0/42/0/40 (+38) | 0/55/0/50 |
| **Charleston** | Digital | NOISE | HPF, cutoff 105 | (0) | 0/28/0/25 |
| **Caisse claire** | Digital | NOISE + TRI court | BPF, cutoff 88 | (0) | 0/46/0/42 |

Tous ces sons, sauf la basse acide, sont dans le programme d'exemple
[`quai-de-nuit.yaml`](../patches/quai-de-nuit/quai-de-nuit.yaml).

**Travailler un son avec `jdxa`** : écrivez le fichier, envoyez-le, puis ajustez un
paramètre à la fois et recopiez les bonnes valeurs.

```powershell
jdxa send patches/quai-de-nuit/quai-de-nuit.yaml -n   # contrôle sans rien envoyer
jdxa send patches/quai-de-nuit/quai-de-nuit.yaml
jdxa note A1 -c 1 -l 1                                # écoute la basse
jdxa set analog1_tone.filter_cutoff 50                # essaie plus brillant
jdxa note A1 -c 1 -l 1
```

Un fichier ne change que les paramètres qu'il cite. Faites un Init du programme
avant l'envoi pour obtenir toujours le même résultat.

---

## 7. Assembler un programme multipiste

### Attribuer les rôles

Commencez par ce qui est contraint : **les accords vont en numérique**, sauf si vous
utilisez Poly Stack. Exemple, celui du morceau de ce guide :

| Canal | Partie | Rôle | Registre |
| --- | --- | --- | --- |
| 1 | Analog 01 | Basse | grave |
| 2 | Analog 02 | Grosse caisse | grave, très court |
| 3 | Analog 03 | Mélodie | médium aigu |
| 5 | Digital 01 | Nappe (accords) | médium |
| 6 | Digital 02 | Arpège | médium |
| 7 | Digital 03 | Charleston | aigu |
| 8 | Digital 04 | Caisse claire | médium |

Pour reprendre un son d'un autre programme : **[Shift] + [Bank]** (Copy), choisissez
`Part`, puis la source, puis la destination. Le canal MIDI n'est pas copié.

### Équilibrer

Le niveau de chaque partie se règle avec **Select [01]-[04] + AMP [Level]**, le
panoramique avec **Select [01]-[04] + [Pitch]**. Tout est aussi dans [Menu] →
`PART EDIT` (`Level`, `Pan`, `Rev Send`, `Ch`). En YAML, c'est un bloc :

```yaml
analog1:  { receive_channel: 1, level: 104, pan: 0,   reverb_send: 5,   mute: OFF }
analog2:  { receive_channel: 2, level: 116, pan: 0,   reverb_send: 0,   mute: OFF }
analog3:  { receive_channel: 3, level: 88,  pan: 0,   reverb_send: 75,  mute: OFF }
analog4:  { mute: MUTE }
digital1: { receive_channel: 5, level: 80,  pan: 0,   reverb_send: 100, mute: OFF }
digital2: { receive_channel: 6, level: 74,  pan: 20,  reverb_send: 65,  mute: OFF }
```

Une méthode qui marche :

1. Coupez tout, puis montez la grosse caisse.
2. Ajoutez la basse jusqu'à sentir un seul bloc avec la grosse caisse.
3. Ajoutez la mélodie, puis la nappe **juste assez** pour qu'on remarque son absence.
4. Gardez basse et grosse caisse au centre et presque sans réverbération.
   Écartez l'arpège et le charleston de part et d'autre.
5. Si deux sons se gênent, coupez le grave du moins important (HPF) ou changez-le
   d'octave avant de toucher aux niveaux.

### Les effets

| Effet | Portée | Où |
| --- | --- | --- |
| MFX (67 types) et EQ | une partie | [Menu] → `EFFECTS EDIT`, bouton [Part MFX SW] |
| TFX 1 et TFX 2 (29 types) | tout le programme | potentiomètres TFX |
| Réverbération et delay | tout le programme, dosage par partie pour la réverb (`Rev Send`) | [Reverb], [Delay] |

Les TFX agissent sur le mélange complet : excellents pour une transition (filtre,
looper), à éviter si vous comptez enregistrer les pistes séparément.

---

## 8. Morceau, méthode A : le séquenceur du JD-XA

Le séquenceur a 16 pistes, une par canal MIDI. Les huit premières jouent les huit
parties (avec les canaux d'usine) ; les autres peuvent piloter des appareils externes.

### Préparer

1. Réglez le tempo avec [TEMPO], ou en tapant au moins trois fois sur [Tap].
2. **[Pattern Length]**, puis [01]-[04] pour 1 à 4 mesures, puis **[Enter]**. Si vous
   allongez un pattern, l'écran demande `With Copying?` : [Enter] recopie le
   contenu, [Exit] laisse les nouvelles mesures vides.
3. **[Scale]** choisit ce que représentent les boutons [01]-[16]. Le réglage usuel :
   16 pas = une mesure en doubles croches.
4. Pour un métronome : [Menu] → `SYSTEM` → groupe `CLICK` → `Mode` → `REC-ONLY`.

### Une rythmique, pas à pas (Step REC 2)

C'est la méthode « boîte à rythmes ». Elle marche à l'arrêt ou pendant la lecture.

1. Vérifiez que [Step REC] est éteint.
2. Allumez **On** pour la partie de grosse caisse.
3. Jouez la note voulue au clavier, puis appuyez sur les pas [01], [05], [09], [13] :
   un coup par temps.
4. Passez à la caisse claire : pas [05] et [13].
5. Charleston : pas [03], [07], [11], [15].

Tenez un pas et tournez un potentiomètre pour enregistrer **un réglage sur ce pas**
(par exemple un cutoff différent sur un seul coup). Le potentiomètre agit sur la
partie choisie avec Select.

Si le pattern dépasse 16 pas, **[Shift] + [01]-[04]** choisit la mesure affichée.

### Une ligne de basse, note par note (Step REC)

1. Allumez **On** pour la basse, puis appuyez sur **[Step REC]** : [01] clignote.
2. Réglez `Type` (durée du pas), `Gate Time` (environ 80 % en jeu normal, moins pour
   du staccato) et `Velocity` (`REAL` ou une valeur fixe).
3. Jouez une note : elle est enregistrée et on avance d'un pas.
   **[Erase]** = silence. **[Enter]** = liaison. [01]-[16] = aller à un pas.
4. **[Step REC]** pour terminer.

### Accords et mélodie, en temps réel (Real Time REC)

1. Allumez **On** pour la partie.
2. **[Real Time REC]** : le JD-XA attend. Réglez alors :
   - `Cnt In` : `1 MEAS` pour une mesure de décompte ;
   - `Input Qtz` : `GRID` pour recaler, `SHFL` pour un swing, `OFF` pour garder votre jeu ;
   - `Reso` : la grille ; `Strength` : la force du recalage (50 à 80 % reste humain) ;
   - `Loop Rec` : `ON` pour continuer à empiler à chaque tour.
3. **[Play]**, jouez, puis **[Real Time REC]** pour arrêter.

L'enregistrement s'**ajoute** à ce qui existe. Les mouvements de potentiomètres et de
molettes sont enregistrés aussi : faites un passage pour les notes, un autre pour
ouvrir le filtre.

### Corriger

- **Une partie du pattern** : pendant la lecture, [Erase], choisissez quoi effacer avec
  [-] [+], et maintenez [Enter] pendant le passage à effacer.
- **Une note précise** : en mode Erase, maintenez sa touche au clavier.
- **Tout, ou une piste** : [Shift] + [Erase], puis `All`, `Track`, `SysEx` ou `Tempo`.

### De la boucle au morceau

Deux façons de dépasser quatre mesures :

- **Jouer avec les coupures.** Lancez un pattern complet et faites entrer et sortir
  les parties avec [Shift] + On [01]-[04]. Avec un filtre TFX et un peu de
  réverbération en plus, c'est déjà un arrangement.
- **Un programme par section.** Enregistrez le programme (son + pattern), réécrivez-le
  dans l'emplacement suivant, modifiez le pattern, et ainsi de suite :

  | Emplacement | Section | Changement |
  | --- | --- | --- |
  | P01 | Intro | nappe, arpège |
  | P02 | Couplet | + batterie, basse |
  | P03 | Refrain | + mélodie, caisse claire |
  | P04 | Fin | accord tenu |

  Le manuel ne précise pas ce qui se passe si l'on change de programme **pendant**
  la lecture. Essayez-le avant de compter dessus sur scène.

### Échanger des patterns avec l'ordinateur

[Menu] → `PATTERN UTIL` :

- `SMF Export` écrit le pattern en fichier MIDI sur la clé USB.
- `SMF Import` lit un fichier du dossier `IMPORT` de la clé : **format 0 seulement**,
  **quatre premières mesures seulement**. L'import remplace la zone temporaire :
  enregistrez avant.

---

## 9. Morceau, méthode B : `jdxa play`

Un morceau est un fichier YAML : un tempo, un patch, et des pistes. Il n'y a pas de
limite à quatre mesures.

### Écouter l'exemple complet

*Quai de nuit* est un morceau original de 31 secondes, écrit pour ce guide :

```powershell
jdxa play patches/quai-de-nuit/song.yaml -n    # chronologie, n'envoie rien
jdxa play patches/quai-de-nuit/song.yaml       # envoie les sons, puis joue
```

Fichiers : [`quai-de-nuit.yaml`](../patches/quai-de-nuit/quai-de-nuit.yaml) (sons et
mixage) et [`song.yaml`](../patches/quai-de-nuit/song.yaml) (partition).

### 1. Poser la structure

Décidez du tempo, de la grille et des entrées **avant** d'écrire des notes :

| | Mesures 1-4 | 5-8 | 9-12 | 13 |
| --- | --- | --- | --- | --- |
| Section | intro | couplet | refrain | fin |
| Nappe | ● | ● | ● | ● |
| Arpège | ● | ● | ● | 1 note |
| Grosse caisse | | ● | ● | 1 coup |
| Basse | | ● | ● | tenue |
| Charleston | | ● | ● | |
| Caisse claire | | | ● | |
| Mélodie | | | ● | tenue |

Grille : Am, F, C, G, une mesure chacun. Trois sections, et à chaque fois quelque
chose de nouveau entre : c'est l'arrangement le plus simple qui fonctionne.

**Trouver un temps** : en 4/4, la mesure *N* commence au temps 4 × (*N* - 1). Le
couplet (mesure 5) commence au temps 16, le refrain (mesure 9) au temps 32.
**Trouver une durée** : secondes = temps × 60 / tempo. Ici, 52 × 60 / 100 = 31,2 s.

### 2. Écrire les pistes

Une note s'écrit `[début, note ou [accord], durée, vélocité]`, en temps. La vélocité
est facultative. Une ligne par mesure garde le fichier lisible :

```yaml
tempo: 100
patch: quai-de-nuit.yaml

tracks:
  - name: Nappe Quai
    channel: 5                 # Digital 01 : les accords sont permis
    velocity: 78
    notes: [
      [0, [A3, C4, E4], 4],
      [4, [A3, C4, F4], 4],
      [8, [G3, C4, E4], 4],
      [12, [G3, B3, D4], 4],
    ]

  - name: Kick Quai
    channel: 2                 # Analog 02
    velocity: 112
    notes: [
      [16, C2, 0.3], [17, C2, 0.3], [18, C2, 0.3], [19, C2, 0.3],
    ]

  - name: Basse Quai
    channel: 1                 # Analog 01 : une note à la fois
    velocity: 98
    notes: [
      [16, A1, 0.9], [17.5, A1, 0.4], [18, A1, 0.9], [19.5, A1, 0.4],
    ]
```

Quelques repères :

- **Enchaîner les accords par le plus court chemin.** De Am à F, seul mi monte à fa :
  la nappe glisse au lieu de sauter.
- **La basse ne tombe pas toujours avec la grosse caisse** : ses notes à 1,5 et 3,5
  temps, entre deux coups, donnent le balancement.
- **Durées** : 0,9 au lieu de 1 laisse respirer. Pour un glissé sur un son avec
  `legato_switch: ON` et portamento, faites au contraire **se chevaucher** les notes.
- **Varier la vélocité** : l'arpège joue 96 sur le premier temps et 80 ensuite.
- **Guillemets pour les dièses** : `"F#3"`, sinon YAML y voit un commentaire.
- Le canal de la piste doit être le `receive_channel` de la partie visée.

### 3. Écouter, corriger, recommencer

```powershell
jdxa play patches/quai-de-nuit/song.yaml --no-patch   # sans renvoyer les sons
```

`jdxa play` joue toujours depuis le début. Pour travailler une section, copiez-la
dans un petit fichier et faites-la démarrer au temps 0. Pour isoler un instrument,
coupez les autres parties :

```powershell
jdxa set digital1.mute MUTE
jdxa set digital1.mute OFF
```

### 4. Votre propre morceau

1. Créez `patches/mon-morceau/`, et copiez-y les deux fichiers de l'exemple.
2. Renommez le patch et corrigez la ligne `patch:` de `song.yaml`.
3. Changez d'abord la grille et le tempo, ensuite les sons, enfin le mixage.
4. Contrôlez avec `-n`, puis écoutez.
5. Quand les sons vous plaisent, **[Write]** sur le JD-XA pour les garder aussi
   dans le synthé.

**Limites** : `jdxa play` n'envoie que des notes, sans automation, et le timing dépend
de l'ordinateur. Pour des mouvements de filtre écrits, utilisez un LFO synchronisé au
tempo (`lfo1_tempo_sync_switch: ON`) ou un DAW.

---

## 10. Morceau, méthode C : un DAW

### Configurer

1. Installez le pilote Roland et laissez `USB Drv` sur `VENDOR` ([Menu] → `SYSTEM` →
   `GENERAL`) : il transmet le MIDI **et l'audio**. `GENERIC` ne transmet que le MIDI.
   Après un changement : [Write] → `SYSTEM`, puis éteignez et rallumez.
2. Fermez `jdxa` : sous Windows, un port MIDI ne sert qu'à un programme à la fois.
3. Créez **une piste MIDI par partie**, sortie JD-XA, canaux 1 à 4 (analogiques) et
   5 à 8 (numériques).
4. Si chaque note jouée au clavier sonne deux fois, le DAW la renvoie au synthé :
   coupez le retour MIDI (« echo », « thru ») dans le DAW, ou passez `Local Switch`
   sur `OFF` ([Menu] → `SYSTEM` → `SOUND`). Remettez-le sur `ON` ensuite, sinon le
   clavier restera muet sans ordinateur.

### Synchroniser

Si le séquenceur, l'arpégiateur ou les LFO synchronisés du JD-XA doivent suivre le
DAW : [Menu] → `SYSTEM` → `SYNC/TEMPO`, `Sync Mode` sur `SLAVE` et `Clock Src` sur
`USB`, puis activez l'envoi de l'horloge MIDI vers le JD-XA dans le DAW.

### Composer et automatiser

Enregistrez piste par piste, puis dessinez les automations avec les CC des parties :
74 (cutoff), 71 (résonance), 73 (attaque), 72 (release), 7 (niveau), 10 (panoramique),
91 (réverbération). La liste est dans [GUIDE.fr.md](GUIDE.fr.md#control-change-cc-et-program-change).

### Enregistrer l'audio

- **Prise unique** : enregistrez la sortie stéréo pendant que toutes les pistes jouent.
  Rapide, mais le mixage est figé.
- **Piste par piste** : ne laissez jouer qu'une partie, enregistrez, recommencez. Vous
  pourrez mixer chaque instrument. Coupez les TFX, et baissez la réverbération si vous
  préférez celle du DAW.
- La prise **ANALOG DRY** sort les parties analogiques sans effets : pratique pour les
  capter à part avec une interface audio.

L'enregistrement piste par piste lève aussi les limites du synthé. Une fois la basse
enregistrée en audio, la partie Analog 01 est libre pour un autre son. C'est aussi un
moyen d'obtenir des accords analogiques sans Poly Stack : une note par passage.

**Conservez le programme avec le projet** : enregistrez-le sur le JD-XA, notez son
numéro dans le projet, et gardez le fichier YAML s'il existe.

---

## 11. Dépannage

| Symptôme | Cause probable |
| --- | --- |
| Un accord ne sonne qu'en partie | Il est joué sur une partie analogique, monophonique. Passez-le en numérique ou activez Poly Stack |
| Les potentiomètres modifient le mauvais son | Select et On ne désignent pas la même partie |
| Un son est muet | Partie coupée ([Shift] + On pour voir), niveau à 0, partiel éteint, ou canal différent de celui de la piste |
| [Unison] sans effet en analogique | Il n'agit que si Poly Stack est activé |
| Legato sans effet | Analogique : Poly Stack doit être désactivé. Numérique : la partie doit être en mono |
| Le pattern ou le son a disparu | Programme changé sans [Write] |
| L'import SMF est tronqué ou refusé | Plus de quatre mesures, ou fichier qui n'est pas au format 0 |
| Le même fichier YAML sonne différemment | Faites un Init avant `jdxa send` |
| Le tempo du programme est ignoré | `TempoSrc` est sur `SYSTEM` au lieu de `PROGRAM` ([Menu] → `SYSTEM` → `SYNC/TEMPO`) |
| Le clavier ne joue plus rien | `Local Switch` est resté sur `OFF` |
| La basse et la grosse caisse se brouillent | Raccourcissez le decay de l'une des deux, et retirez leur réverbération |

Pour les problèmes de port, de SysEx ou de `jdxa`, voir le
[dépannage de GUIDE.fr.md](GUIDE.fr.md#8-dépannage).

---

## 12. Sources

- Roland, [JD-XA Mode d'emploi (français, PDF)](https://static.roland.com/assets/media/pdf/JD-XA_fra02_W.pdf) :
  façade, Init, Copy, Write, séquenceur, réglages système, raccourcis (p. 16).
- Roland, [JD-XA Parameter Guide (anglais, PDF)](https://static.roland.com/assets/media/pdf/JD-XA_ParameterGuide_e01_W.pdf) :
  chaque paramètre de son et d'effet, séquenceur (p. 63-66).
- Tables de paramètres de ce dépôt : [`jdxa/params.py`](../jdxa/params.py) et
  [`jdxa/tone_params.py`](../jdxa/tone_params.py), ou `jdxa params <section>`.
