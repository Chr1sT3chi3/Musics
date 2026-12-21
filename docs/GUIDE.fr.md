# Le JD-XA, le MIDI et `jdxa` : guide pour créer et jouer des sons

*[English version](GUIDE.md)* · *[Créer des sons et des morceaux multipistes](GUIDE-SONS-ET-MORCEAUX.fr.md)*

Ce guide explique comment l'outil `jdxa` communique avec le Roland JD-XA, et
comment s'en servir pour concevoir de nouveaux sons sous forme de fichiers de
patch, puis les jouer sous forme de séquences de notes. Il s'appuie sur le code
de [`jdxa/`](../jdxa) et sur les patches de [`patches/`](../patches), et chaque
exemple d'octets ci-dessous a été produit par l'outil lui-même avec `--dry-run`.

> **État du matériel.** Toutes les adresses, les plages de valeurs et la règle
> de checksum ont été vérifiées dans le document de Roland *JD-XA MIDI
> Implementation* v1.00 (13 mai 2015), et les tests vérifient les octets que
> l'outil construit. **Rien n'a encore été essayé sur un vrai JD-XA.** Quand un
> point dépend du comportement réel du synthé, ce guide le signale. Si vous
> constatez une différence, `jdxa listen` et `jdxa get` sont les outils pour
> en trouver la cause (voir [Dépannage](#8-dépannage)).

L'installation (pilote, Python 3.12, `pip install -e .`) est décrite dans le
[README](../README.md).

## Sommaire

1. [Comment les éléments s'articulent](#1-comment-les-éléments-sarticulent)
2. [Bases du MIDI : ports, canaux, notes et CC](#2-bases-du-midi--ports-canaux-notes-et-cc)
3. [SysEx : écrire et lire les paramètres](#3-sysex--écrire-et-lire-les-paramètres)
4. [Organisation de la mémoire du JD-XA](#4-organisation-de-la-mémoire-du-jd-xa)
5. [D'un fichier de patch au SysEx](#5-dun-fichier-de-patch-au-sysex)
6. [Créer un nouveau son](#6-créer-un-nouveau-son)
7. [Jouer les sons : `note`, `send` et `play`](#7-jouer-les-sons--note-send-et-play)
8. [Dépannage](#8-dépannage)
9. [Aide-mémoire](#9-aide-mémoire)

---

## 1. Comment les éléments s'articulent

```
patch.yaml ──► jdxa/patch.py ──► jdxa/params.py ──► jdxa/sysex.py ──► jdxa/midi_io.py ──► USB ──► JD-XA
 (lisible)      (sections →        (nom → adresse,     (octets DT1/RQ1,    (mido + python-rtmidi,
                 écritures)         écran → brut)       checksum)           choix du port)

demo.yaml ──► jdxa/sequence.py ──► événements note_on / note_off, minutés en secondes ──► même port
```

| Fichier | Rôle |
| --- | --- |
| `jdxa/cli.py` | La commande `jdxa` et ses sous-commandes |
| `jdxa/midi_io.py` | Trouve le port du JD-XA, envoie et reçoit le SysEx |
| `jdxa/sysex.py` | Construit et analyse les messages Roland DT1/RQ1, l'arithmétique des adresses, les checksums, les nibbles |
| `jdxa/params_base.py` | Le type `Param` : comment un paramètre passe des valeurs affichées aux octets |
| `jdxa/params.py` | Les sections (programme, effets, parties, setup, système) et leurs adresses de base |
| `jdxa/tone_params.py` | Les tables de tones : tone analogique, tone numérique, partiels numériques, MFX |
| `jdxa/patch.py` | Charge un fichier de patch YAML/JSON et le transforme en messages DT1 |
| `jdxa/sequence.py` | Charge une séquence de notes et la joue en temps réel |

Il existe deux types distincts de trafic MIDI :

- Les **messages de canal** (note on/off, control change, program change) font
  jouer le synthé et bougent ses commandes, comme le clavier et les potentiomètres.
  Chacun va vers un seul canal MIDI.
- Les messages **System Exclusive (SysEx)** sont propres à Roland. Ils écrivent
  ou lisent n'importe quel paramètre de la mémoire du synthé, par adresse. C'est
  ainsi que fonctionnent les fichiers de patch.

---

## 2. Bases du MIDI : ports, canaux, notes et CC

### Ports

En USB, le pilote du JD-XA crée des ports MIDI d'entrée et de sortie sur
l'ordinateur. `jdxa ports` les liste tous. Chaque commande ouvre le port dont le
nom contient `JD-XA` (`midi_io._pick`) : une correspondance exacte l'emporte,
sinon c'est le nom le plus court qui contient l'indice. Le pilote Roland pour
Windows peut ajouter un second port, par exemple `MIDIOUT2 (JD-XA)` ; choisir le
nom le plus court sélectionne le port principal. Si votre port porte un autre
nom, passez une partie de ce nom avec `--port` :

```powershell
jdxa ports
jdxa note C4 --port "JD-XA"
```

Sous Windows, un seul programme peut utiliser un port à la fois : fermez
l'éditeur Roland, un DAW ou tout autre logiciel qui utilise le synthé avant de
lancer `jdxa`.

> Pas encore confirmé sur le matériel : les noms exacts des ports sous Windows
> et macOS.

### Canaux et parties

Le MIDI compte 16 canaux. Le JD-XA a huit parties (analog 1-4, digital 1-4), et
chaque partie écoute sur son propre **canal de réception**, que l'on règle dans
un fichier de patch avec `receive_channel: 1..16` dans la section de la partie
(par exemple `analog1`). Les notes et CC envoyés sur ce canal atteignent cette
partie. Dans `jdxa`, les canaux s'écrivent toujours de 1 à 16, comme sur l'écran
du synthé ; l'outil envoie 0-15 dans le message.

### Notes

`jdxa note` et les fichiers de séquence acceptent des noms de notes ou des
numéros. L'outil suit la convention Roland, **C4 = 60** (do central), donc
`A4` = 69, `D2` = 38 et `Bb1` = 34. Les noms sont en notation anglaise (C = do,
D = ré, E = mi, F = fa, G = sol, A = la, B = si). Les dièses s'écrivent `#`,
les bémols `b`. En YAML, mettez entre guillemets les noms contenant `#`
(`"C#3"`), sinon `#` commence un commentaire.

```powershell
jdxa note C4 E4 G4                 # accord de do majeur sur le canal 1, 0,8 s
jdxa note D2 -c 2 -l 3 --velocity 110   # une note de basse de 3 secondes sur le canal 2
jdxa note C4 E4 G4 -n              # affiche les messages au lieu de les envoyer
```

`-n` affiche exactement ce qui serait envoyé :

```
note_on channel=0 note=60 velocity=100 time=0
note_on channel=0 note=64 velocity=100 time=0
note_on channel=0 note=67 velocity=100 time=0
```

### Control change (CC) et program change

Un CC est un numéro de contrôleur (0-127) et une valeur (0-127) sur un canal.
Plusieurs paramètres de partie sont documentés dans les tables du JD-XA comme
équivalents à un CC, ce qui est pratique pour des réglages en direct pendant
qu'une note sonne :

| CC | Effet sur la partie | Équivalent dans le fichier de patch (section de partie) |
| --- | --- | --- |
| 7 | Niveau | `level` |
| 10 | Panoramique | `pan` |
| 74 | Décalage de la fréquence de coupure du filtre | `cutoff_offset` |
| 71 | Décalage de la résonance | `resonance_offset` |
| 73 | Décalage de l'attaque | `attack_offset` |
| 75 | Décalage du decay | `decay_offset` |
| 72 | Décalage du release | `release_offset` |
| 91 | Envoi vers la réverbération | `reverb_send` |

```powershell
jdxa cc 74 90 -c 1     # ouvre le filtre de la partie qui écoute sur le canal 1
```

Un program change sélectionne un programme enregistré, éventuellement après un
bank select (CC 0 = bank MSB, CC 32 = bank LSB). En ligne de commande, les
programmes sont numérotés de 1 à 128 ; l'outil retire un :

```powershell
jdxa pc 12 --bank-msb 85 --bank-lsb 0 -n
```
```
control_change channel=0 control=0 value=85 time=0
control_change channel=0 control=32 value=0 time=0
program_change channel=0 program=11 time=0
```

> Les numéros de banque ci-dessus ne sont qu'un exemple. Vérifiez dans la
> documentation Roland les valeurs de bank select des banques de programmes du
> JD-XA avant de vous y fier.

L'outil n'envoie ni pitch bend, ni aftertouch, ni molette de modulation ;
utilisez un clavier ou un DAW pour cela.

### Écouter

`jdxa listen` affiche chaque message envoyé par le synthé (l'horloge et
l'active sensing sont masqués). Tournez un potentiomètre ou jouez une touche
pour voir ce qu'il transmet :

```powershell
jdxa listen
```

---

## 3. SysEx : écrire et lire les paramètres

### Structure des messages

Les synthés Roland utilisent deux commandes SysEx, toutes deux définies dans
`jdxa/sysex.py` :

```
DT1  (data set, 12H):      F0 41 dev 00 00 00 0F 12  aa bb cc dd  data...       sum F7
RQ1  (data request, 11H):  F0 41 dev 00 00 00 0F 11  aa bb cc dd  ss tt uu vv   sum F7
```

| Octets | Signification |
| --- | --- |
| `F0` | Début du SysEx |
| `41` | Identifiant fabricant de Roland |
| `dev` | Device ID. L'écran du synthé affiche 17-32 ; l'octet vaut un de moins, donc la valeur par défaut **17 correspond à `10`** |
| `00 00 00 0F` | Identifiant de modèle du JD-XA |
| `12` / `11` | Commande : DT1 (écriture) ou RQ1 (demande de lecture) |
| `aa bb cc dd` | Adresse sur quatre octets |
| `data...` | Un ou plusieurs octets de données (DT1) |
| `ss tt uu vv` | Nombre d'octets demandés, au même format sur 4 octets (RQ1) |
| `sum` | Checksum Roland |
| `F7` | Fin du SysEx |

Chaque octet entre `F0` et `F7` doit tenir sur 7 bits (`00`-`7F`). L'outil
refuse toute valeur plus grande.

### Le checksum

Le checksum est la valeur qui rend *octets d'adresse + octets de données +
checksum* multiple de 128 (`sysex.checksum`) :

```python
total = sum(address + data) & 0x7F
checksum = (128 - total) & 0x7F
```

Exemple détaillé : régler le panoramique de la partie analogique 1 sur -20 :

```powershell
jdxa set analog1.pan -20 -n
```
```
F0 41 10 00 00 00 0F 12 18 00 20 0A 2C 12 F7   ; analog1.pan = -20
```

- Adresse `18 00 20 0A`, donnée `2C` (-20 + 64 = 44 = `2C`)
- Somme : `18 + 00 + 20 + 0A + 2C` = 24 + 0 + 32 + 10 + 44 = 110
- 110 mod 128 = 110 ; 128 - 110 = 18 = **`12`**

Les tests incluent l'exemple de checksum détaillé page 20 du document Roland.

### Les adresses sont des nombres en base 128

Chaque octet d'adresse ne contient que 7 bits, donc l'adresse `00 00 00 7F`
plus 1 donne `00 00 01 00`, et non `00 00 00 80`. L'outil traite une adresse
comme un nombre en base 128 (`addr_to_int`, `int_to_addr`, `add_addr`) pour que
la retenue de base + décalage soit correcte. C'est important pour les paramètres
de tone, dont les décalages dépassent `7F`.

### Valeurs en nibbles

Les paramètres dont la plage dépasse 0-127 sont découpés en morceaux de 4 bits
(« nibbles »), le plus significatif en premier, un par octet. Le tempo du
programme va de 5,00 à 300,00 BPM, stocké comme BPM × 100 sur quatre nibbles :

```powershell
jdxa set program.tempo 64 -n
```
```
F0 41 10 00 00 00 0F 12 18 00 00 67 01 09 00 00 77 F7   ; program.tempo = 64
```

64 × 100 = 6400 = `1900` en hexadécimal, envoyé sous la forme `01 09 00 00`.
Les paramètres d'effet (`reverb.param1`, etc.) fonctionnent de la même façon.

### Texte

Les noms sont en ASCII simple, un caractère par octet, complétés par des espaces
jusqu'à 12 caractères :

```
F0 41 10 00 00 00 0F 12 18 00 00 00 4E 65 6F 6E 20 52 61 69 6E 20 20 20 4E F7   ; program.name = Neon Rain
```

N'utilisez pas d'accents dans les noms : l'outil n'accepte que l'ASCII simple.

### Relire les valeurs (RQ1)

`jdxa get` envoie un RQ1 et rassemble les réponses DT1 ; `jdxa read` fait de
même pour des sections nommées entières et affiche le résultat sous forme de
fichier de patch :

```powershell
jdxa get "18 00 00 00" 0x6B         # octets bruts du bloc commun du programme temporaire
jdxa read program reverb             # valeurs nommées, en YAML
jdxa read analog1_tone > my-tone.yaml
```

Une section de tone s'étend sur plusieurs blocs d'adresses, donc `read` les
demande un par un. Pour `analog1_tone`, il envoie :

```
F0 41 10 00 00 00 0F 11 19 02 00 00 00 00 00 4E 17 F7   ; RQ1  (tone common, 4E bytes)
F0 41 10 00 00 00 0F 11 19 02 01 00 00 00 00 65 7F F7   ; RQ1  (tone partial, 65 bytes)
```

> Pas encore confirmé sur le matériel : que le synthé réponde à ces demandes
> avec les tailles utilisées ici, et comment il découpe les longues réponses.
> Si `read` signale une réponse incomplète, essayez `--timeout 3`.

### Cadence d'envoi

L'outil attend 20 ms entre deux messages SysEx (`--gap`, en millisecondes) et
découpe toute écriture de plus de 256 octets de données en paquets séparés,
comme le recommande le document Roland. Si le synthé perd des paramètres
quand vous envoyez un gros patch, augmentez l'intervalle :
`jdxa send my.yaml --gap 40`.

---

## 4. Organisation de la mémoire du JD-XA

Tout ce que `jdxa` écrit va dans les zones **temporaires** : le programme
chargé et joué en ce moment. Rien n'est sauvegardé tant que vous n'appuyez pas
sur **WRITE** sur le synthé, donc vous pouvez expérimenter sans risque ;
sélectionner un autre programme efface les modifications.

| Zone | Adresse de base | Sections dans `jdxa` |
| --- | --- | --- |
| Setup | `01 00 00 00` | `setup` |
| Système | `02 00 00 00` | `system` |
| Programme temporaire | `18 00 00 00` | `program` |
| Effets du programme | `18 00 02 00` .. `18 00 06 00` | `reverb`, `delay`, `vocoder`, `tfx1`, `tfx2` |
| Parties du programme | `18 00 20 00` .. `18 00 27 00` | `analog1`..`analog4`, `digital1`..`digital4` |
| Tones analogiques | `19 x2 00 00` (x = 0, 2, 4, 6) | `analog1_tone`..`analog4_tone` |
| Tones numériques | `1A x1 00 00` (x = 0, 2, 4, 6) | `digital1_tone`..`digital4_tone` |
| Partiels numériques | tone numérique + `00 20 00`, `00 21 00`, `00 22 00` | `digital1_partial1`..`digital4_partial3` |
| MFX de tone | tone + `00 02 00` | `analog1_mfx`..`digital4_mfx` |

Ainsi, le tone de la partie analogique 3 commence à `19 42 00 00`, et le
deuxième partiel de la partie numérique 2 commence à `1A 21 21 00`.

Il y a une différence importante entre les sections de **partie** et les
sections de **tone** :

- Une **partie** (`analog1`, `digital1`...) décrit comment le programme utilise
  un son : son canal MIDI, son niveau, son panoramique, son octave, et des
  *décalages* qui poussent le filtre et les enveloppes du tone vers le haut ou
  vers le bas (-64..+63), comme si l'on tournait les potentiomètres de la partie.
- Un **tone** (`analog1_tone`, `digital1_tone`, `digital1_partial1`...) est le
  son lui-même : oscillateurs, filtre, amplificateur, enveloppes et LFO.

Un tone numérique a trois **partiels**, chacun étant une voix complète
(oscillateur, filtre, amplificateur, enveloppes, LFO). La section
`digitalN_tone` les active ou les désactive (`partial1_switch`, etc.) et
contient les réglages communs à tout le tone (niveau, mono, unison, portamento,
analog feel).

Un tone analogique a deux oscillateurs plus une source de bruit AUX, qui
alimentent un seul filtre et un seul amplificateur, avec LFO 1, LFO 2 et un
mod LFO.

---

## 5. D'un fichier de patch au SysEx

Un fichier de patch est en YAML (ou JSON). Chaque clé de premier niveau est une
section, et chaque valeur est exprimée dans les unités affichées par le synthé.
`jdxa/patch.py` le transforme en messages DT1 :

1. `device_id` est retiré et utilisé pour l'en-tête des messages (17 par défaut).
2. `name` est déplacé dans la section `program`, en première position
   (`program.name`). Si le fichier n'a pas de section `program`, celle-ci est
   ajoutée à la fin, donc le nom est envoyé après les autres sections.
3. Chaque section restante, **dans l'ordre du fichier**, est recherchée dans
   `params.SECTIONS`, et chaque paramètre dans `section.by_name`. Une section ou
   un paramètre inconnu arrête tout avec une erreur qui liste les noms valides :
   une faute de frappe n'envoie donc jamais rien.
4. Chaque valeur est convertie des unités affichées en octets (`Param.encode`,
   voir ci-dessous).
5. L'adresse est l'adresse de base de la section plus le décalage du paramètre.
6. Les entrées `raw:` sont ajoutées en dernier, telles qu'écrites.
7. Chaque écriture devient un message DT1 (plusieurs si elle dépasse 256 octets).

Un paramètre donne un message. Neon Rain en compte 181, ce qui prend environ
3,6 secondes à envoyer avec 20 ms d'intervalle.

### Conversion d'une valeur (`Param.encode`)

Chaque `Param` des tables connaît son décalage, sa plage brute et sa conversion :

| Type | Exemple | Écran → octets |
| --- | --- | --- |
| 0-127 simple | `filter_cutoff: 42` | `2A` |
| Bipolaire (`display_offset=64`) | `pan: -20` | -20 + 64 = 44 → `2C` |
| Plage décalée | `receive_channel: 3` | 3 - 1 = 2 → `02` |
| Liste de choix | `osc_wave: SUPER-SAW` | position dans la liste → `06` |
| ON/OFF | `switch: ON` | YAML lit `ON` comme `true` ; l'outil le reconvertit en `ON` → `01` |
| Nibbles avec échelle | `tempo: 64` | 64 × 100 = 6400 → `01 09 00 00` |
| Texte | `name: Glass Fog` | ASCII, complété à 12 |

Une valeur hors plage est refusée avant tout envoi, avec la plage valide dans
le message, par exemple `pan: -100 is outside -64..63`.

### Adresses brutes

Pour une adresse que l'outil ne nomme pas, écrivez-la sous `raw:` :

```yaml
raw:
  - address: "18 00 00 0C"     # Program Level
    data: [100]
    label: program level via raw address
  - address: "18 00 00 67"     # Program Tempo, une valeur sur 4 nibbles
    value: 6400
    nibbles: 4
```

`data` est une liste d'octets bruts (des nombres, ou des chaînes hexadécimales
comme `"7F"`). Avec `value` et `nibbles`, l'outil découpe la valeur pour vous.
Les valeurs brutes sont des octets, pas des unités d'affichage : un panoramique
de -20 s'écrit donc `44` ici.

### Vérifier sans synthé

```powershell
jdxa send patches/neon-rain/neon-rain.yaml -n          # affiche chaque message, n'envoie rien
jdxa build patches/neon-rain/neon-rain.yaml -o nr.syx  # écrit un fichier .syx
```

Le début de la sortie de `build` pour Neon Rain :

```
F0 41 10 00 00 00 0F 12 18 00 00 00 4E 65 6F 6E 20 52 61 69 6E 20 20 20 4E F7   ; program.name = Neon Rain
F0 41 10 00 00 00 0F 12 18 00 00 0C 64 78 F7   ; program.level = 100
F0 41 10 00 00 00 0F 12 18 00 00 67 01 09 00 00 77 F7   ; program.tempo = 64
F0 41 10 00 00 00 0F 12 18 00 02 00 01 65 F7   ; reverb.switch = True
F0 41 10 00 00 00 0F 12 18 00 02 02 6E 76 F7   ; reverb.level = 110
...
Wrote 181 message(s) to nr.syx
```

(`True` dans une étiquette est la façon dont YAML a lu `ON` ; l'octet `01` est
correct.) Un fichier `.syx` peut aussi être envoyé avec n'importe quel
gestionnaire SysEx.

---

## 6. Créer un nouveau son

### Étape 1 : trouver les noms des paramètres

`jdxa params` liste toutes les sections, et `jdxa params <section>` liste chaque
paramètre nommé de la section avec son adresse et sa plage ou ses choix :

```powershell
jdxa params analog1_tone
jdxa params digital1_partial1
jdxa params analog1          # réglages de la partie
```

Un extrait de `jdxa params digital1_partial1` :

```
[digital1_partial1]  base 1A 01 20 00
  osc_wave                 1A 01 20 00  SAW/SQR/PW-SQR/TRI/SINE/NOISE/SUPER-SAW/PCM
  osc_pitch                1A 01 20 03  -24..24
  osc_detune               1A 01 20 04  -50..50
  filter_mode              1A 01 20 0A  BYPASS/LPF/HPF/BPF/PKG/LPF2/LPF3/LPF4
  filter_slope             1A 01 20 0B  -12/-24
  filter_cutoff            1A 01 20 0C  0..127
  filter_resonance         1A 01 20 0F  0..127
  filter_env_attack_time   1A 01 20 10  0..127
  ...
  amp_env_release_time     1A 01 20 1A  0..127
  amp_pan                  1A 01 20 1B  -64..63   (L64 - 63R)
  lfo_shape                1A 01 20 1C  TRI/SIN/SAW/SQR/S&H/RND
  ...
  super_saw_detune         1A 01 20 3A  0..127
```

Les sections et leur contenu :

| Section | Contenu |
| --- | --- |
| `program` | nom, niveau, tempo, réglages du micro et du poly stack |
| `reverb`, `delay`, `vocoder`, `tfx1`, `tfx2` | activation, niveau, type et paramètres d'effet numérotés (`param1`...) |
| `analog1`..`digital4` | réglages de partie : canal, niveau, panoramique, accordage, octave, décalages, mute, envoi réverb |
| `analogN_tone` | OSC 1/2 (forme d'onde, hauteur, largeur d'impulsion, enveloppe de hauteur), bruit AUX, sync/ring/cross-mod, filtre + enveloppe, amplificateur + enveloppe, LFO 1/2, mod LFO, unison, legato, portamento, matrice de modulation |
| `digitalN_tone` | niveau du tone, activation des partiels, mono, unison, portamento, legato, analog feel |
| `digitalN_partial1..3` | OSC (forme d'onde, hauteur, désaccord, PWM, désaccord super-saw, onde PCM), filtre + enveloppe, amplificateur + enveloppe + panoramique, LFO, mod LFO |
| `analogN_mfx`, `digitalN_mfx` | le multi-effet de chaque tone |
| `setup`, `system` | programme sélectionné, niveau général et transposition |

Quelques adresses des tables Roland n'ont pas de nom, et n'en ont donc pas non
plus dans l'outil (voir le README) ; on y accède avec `raw:`.

### Étape 2 : partir de l'état actuel du synthé (facultatif)

Chargez sur le synthé un programme d'usine qui vous plaît, puis capturez-le :

```powershell
jdxa read program analog1 analog1_tone > patches/my-sound.yaml
```

Modifiez le fichier et renvoyez-le. Cela suppose que la lecture RQ1 fonctionne
sur le matériel, ce qui n'a pas encore été testé ; si ce n'est pas le cas,
partez plutôt d'une copie de `patches/example-warm-pad.yaml`.

### Étape 3 : écrire le patch

Un nouveau son minimal, un pluck analogique sur la partie 1, canal 1 :

```yaml
# patches/my-pluck.yaml
name: Pluck One

analog1:
  receive_channel: 1
  level: 110
  mute: OFF

analog1_tone:
  name: Pluck
  osc1_waveform: SAW
  osc2_waveform: SQR
  osc2_pitch_coarse: 12        # une octave au-dessus
  osc2_level: 70
  filter_type: LPF2
  filter_cutoff: 30            # on part d'un son sombre...
  filter_resonance: 35
  filter_env_attack_time: 0
  filter_env_decay_time: 45    # ...et l'enveloppe ouvre et referme le filtre d'un coup
  filter_env_sustain_level: 0
  filter_env_depth: 40
  amp_env_attack_time: 0
  amp_env_decay_time: 60
  amp_env_sustain_level: 0
  amp_env_release_time: 40

reverb: { switch: ON, level: 60 }
```

Vérifiez-le, puis envoyez-le et jouez :

```powershell
jdxa send patches/my-pluck.yaml -n      # détecte les fautes de frappe et les valeurs hors plage
jdxa send patches/my-pluck.yaml -v
jdxa note C3 G3 C4 -l 0.5
```

Seuls les paramètres listés sont modifiés. Tout le reste garde la valeur du
programme chargé, donc un même fichier peut sonner différemment selon le
programme de départ. Pour un résultat prévisible, réglez explicitement les
paramètres importants (comme le fait Neon Rain) ou partez d'un programme connu.

### Étape 4 : ajuster un paramètre à la fois

`jdxa set` modifie un seul paramètre, ce qui est le moyen le plus rapide
d'explorer :

```powershell
jdxa set analog1_tone.filter_cutoff 55
jdxa set analog1_tone.filter_env_decay_time 70
jdxa note C3 -l 0.5
```

Ou bien faites varier le décalage de la partie en direct avec un CC pendant
qu'une note sonne (CC 74 sur le canal 1). Quand le son vous plaît, recopiez
les valeurs dans le fichier YAML.

### Exemple détaillé : comment Neon Rain est construit

[`patches/neon-rain/neon-rain.yaml`](../patches/neon-rain/neon-rain.yaml) est un
programme à quatre sons. C'est un bon modèle, car il montre chaque niveau du
format.

**Programme et effets.** Il nomme le programme, règle le tempo utilisé par la
démo et active une grande réverbération :

```yaml
name: Neon Rain
program: { level: 100, tempo: 64 }   # 8 mesures en 4/4 à 64 BPM = 30 secondes
reverb:  { switch: ON, level: 110 }
delay:   { switch: ON, level: 45 }
```

**Parties : quel son écoute où.** Chaque partie utilisée reçoit son propre
canal, niveau, panoramique et envoi réverb ; les parties inutilisées sont
coupées pour que des notes égarées ne les atteignent pas :

```yaml
analog1:  { receive_channel: 1, level: 105, pan: -10, reverb_send: 100, mute: OFF }  # Brass Swell
analog2:  { receive_channel: 2, level: 112, pan: 0,   reverb_send: 25,  mute: OFF }  # basse Undertow
digital1: { receive_channel: 3, level: 92,  pan: 8,   reverb_send: 120, mute: OFF }  # nappe Glass Fog
digital2: { receive_channel: 4, level: 88,  pan: 18,  reverb_send: 127, mute: OFF }  # Ion Bell
analog3:  { receive_channel: 5, level: 105, pan: -10, reverb_send: 100, mute: OFF }  # Brass Swell, 2e note
analog4:  { receive_channel: 6, level: 105, pan: -10, reverb_send: 100, mute: OFF }  # Brass Swell, 3e note
digital3: { mute: MUTE }
```

Chaque partie analogique ne joue qu'une note à la fois : un accord de cuivres à trois
notes demande donc trois parties analogiques. Analog 3 et 4 jouent le même tone
qu'analog 1 (le fichier leur donne `analog3_tone: *brass_swell`, un alias YAML du
tone d'analog 1), et la démo envoie chaque note de l'accord sur son propre canal.
(Le vrai fichier les écrit sous forme de blocs indentés ; les deux styles YAML
fonctionnent.) La basse garde un faible envoi réverb pour que le bas du spectre
reste net.

**Un tone analogique : « Brass Swell ».** Deux dents de scie désaccordées l'une
par rapport à l'autre donnent un son épais qui bat ; une enveloppe de filtre
lente crée la montée ; un LFO retardé ajoute du vibrato sur les accords tenus :

```yaml
analog1_tone:
  osc1_waveform: SAW
  osc1_pitch_fine: -6
  osc2_waveform: SAW
  osc2_pitch_fine: 7            # désaccord : les deux dents de scie battent entre elles
  aux_level: 6                  # un souffle de bruit rose
  aux_source: PINK
  filter_type: LPF2
  filter_cutoff: 42             # plutôt sombre au repos
  filter_env_attack_time: 78    # attaque lente de l'enveloppe de FILTRE = la montée
  filter_env_depth: 34          # jusqu'où l'enveloppe ouvre le filtre
  filter_env_velocity_sens: 25  # jouer plus fort = plus brillant
  amp_env_attack_time: 45
  amp_env_release_time: 92
  lfo1_shape: SIN
  lfo1_rate: 38
  lfo1_fade_time: 85            # le vibrato arrive progressivement sur les notes tenues
  lfo1_pitch_destination: OSC1+2
  lfo1_pitch_depth: 4
```

**Une basse analogique : « Undertow ».** Une dent de scie plus un carré une
octave en dessous, une coupure basse avec de la saturation (drive), et un
portamento legato pour glisser entre les notes :

```yaml
analog2_tone:
  legato_switch: ON
  portamento_switch: ON
  portamento_time: 22
  osc1_waveform: SAW
  osc2_waveform: SQR
  osc2_pitch_coarse: -12
  filter_type: LPF3
  filter_cutoff: 34
  filter_drive: 45
  lfo2_shape: TRI
  lfo2_rate: 8                  # « respiration » très lente du filtre
  lfo2_filter_depth: 6
```

**Un tone numérique à deux partiels : « Glass Fog ».** La section de tone active
les partiels 1 et 2 ; le partiel 1 est un super-saw large, le partiel 2 une dent
de scie plus douce une octave en dessous. Les écarter dans le panoramique et
leur donner des LFO différents fait bouger la nappe :

```yaml
digital1_tone:
  partial1_switch: ON
  partial2_switch: ON
  partial3_switch: OFF
  analog_feel: 40               # légère dérive de hauteur

digital1_partial1:
  osc_wave: SUPER-SAW
  super_saw_detune: 70
  filter_mode: LPF
  filter_slope: -24
  filter_cutoff: 58
  amp_env_attack_time: 85       # entrée lente de la nappe
  amp_env_release_time: 105
  amp_pan: -20
  lfo_shape: TRI
  lfo_rate: 14
  lfo_filter_depth: 10          # lente variation de brillance

digital1_partial2:
  osc_wave: SAW
  osc_pitch: -12
  osc_detune: 9
  amp_level: 82
  amp_pan: 22
```

**Une cloche à partir de deux partiels : « Ion Bell ».** Une fondamentale
sinusoïdale plus un triangle 19 demi-tons au-dessus (une octave et une quinte).
Les deux ont une attaque nulle et un sustain nul, donc ils résonnent puis
s'éteignent ; l'harmonique s'éteint plus vite que le corps, et c'est ce qui la
fait entendre comme une cloche :

```yaml
digital2_partial1:
  osc_wave: SINE
  filter_mode: BYPASS
  amp_env_attack_time: 0
  amp_env_decay_time: 88
  amp_env_sustain_level: 0

digital2_partial2:
  osc_wave: TRI
  osc_pitch: 19
  amp_level: 62
  amp_env_attack_time: 0
  amp_env_decay_time: 45        # le « ting » s'éteint en premier
  amp_env_sustain_level: 0
```

### Recettes de conception sonore

Ce sont des points de départ. Les durées et niveaux d'enveloppe sont sur
l'échelle 0-127 du synthé, pas en secondes.

| Objectif | Essayez |
| --- | --- |
| Nappe (pad) | Attaque d'ampli lente (60-100), release long (90+), dents de scie désaccordées ou `SUPER-SAW`, un LFO lent sur le filtre ou le panoramique |
| Pluck | Enveloppes d'ampli et de filtre avec attaque 0, sustain 0, decay court ; `filter_env_depth` positif |
| Cuivres | Dents de scie, LPF, attaque de l'enveloppe de filtre plus lente que celle de l'ampli, vélocité vers le filtre (`filter_env_velocity_sens`) |
| Basse | Dent de scie + carré une octave en dessous (`osc2_pitch_coarse: -12`), coupure basse, `filter_drive`, `legato_switch: ON` |
| Cloche | Sinus + un partiel inharmonique ou aigu (`osc_pitch` 19, 24 ou désaccordé), attaque 0, sustain 0, l'harmonique s'éteint plus vite |
| Largeur | Désaccord (`osc*_pitch_fine`, `osc_detune`) et partiels écartés dans le panoramique (`amp_pan`) |
| Mouvement | LFO sur le filtre (`lfo*_filter_depth`) à faible vitesse, `lfo*_fade_time` pour faire arriver le vibrato tard |
| Plus brillant quand on joue fort | `filter_env_velocity_sens` et `amp_level_velocity_sens` positifs |

### Sauvegarder un son sur le synthé

Envoyer un patch ne modifie que le programme temporaire. Pour le garder,
appuyez sur **WRITE** sur le JD-XA et choisissez une destination. Le fichier
YAML est votre copie sur l'ordinateur ; vous pouvez le renvoyer à tout moment.

---

## 7. Jouer les sons : `note`, `send` et `play`

### `jdxa send` : charger un son

```powershell
jdxa send patches/neon-rain/neon-rain.yaml -v
```

Jouez-le ensuite depuis le clavier du synthé, depuis un DAW sur les canaux des
parties, ou avec `jdxa note` :

```powershell
jdxa note D3 A3 E4 F4 -c 3 -l 4    # la nappe Glass Fog (digital 1, canal 3)
jdxa note D2 -c 2 -l 2             # la basse Undertow (analog 2, canal 2)
```

### `jdxa play` : jouer une séquence

Un fichier de séquence est une petite partition. `jdxa play` envoie d'abord son
patch (s'il en indique un), attend une demi-seconde que le synthé se stabilise,
puis joue les notes en temps réel :

```powershell
jdxa play patches/neon-rain/demo.yaml -n          # affiche la chronologie, n'envoie rien
jdxa play patches/neon-rain/demo.yaml             # envoie le patch, puis joue
jdxa play patches/neon-rain/demo.yaml --no-patch  # joue seulement, garde le son actuel
jdxa play patches/neon-rain/demo.yaml -v          # affiche chaque note jouée
```

Ctrl+C arrête la lecture et envoie un note off pour chaque note qui sonne
encore, pour qu'aucune ne reste bloquée.

### Le format des séquences

```yaml
tempo: 64                 # BPM ; un temps = une noire (120 par défaut)
patch: neon-rain.yaml     # facultatif, relatif à ce fichier ; envoyé avant de jouer
tracks:
  - name: Glass Fog pad   # pour votre repérage uniquement
    channel: 3            # canal MIDI 1-16 : quelle partie le joue
    velocity: 80          # vélocité par défaut de la piste (100 par défaut)
    notes:
      # [temps de début, note ou [accord], durée en temps, vélocité facultative]
      - [0,  [D3, A3, E4, F4], 8]
      - [8,  [Bb2, F3, A3, D4], 8]
      - [28, [A2, "C#3", E3, A3], 4]
```

- Les temps se comptent à partir de 0. En 4/4, la mesure *N* commence au temps
  4 × (*N* - 1).
- Le début et la durée peuvent être fractionnaires (`0.5` = une croche,
  `0.25` = une double croche). En YAML, le séparateur décimal est le point.
- Un accord est une liste de notes ; elles commencent et s'arrêtent ensemble.
- La quatrième valeur remplace la vélocité de la piste (1-127) pour cette note.
- Le `channel` d'une piste doit correspondre au `receive_channel` de la partie
  que vous voulez entendre, réglé dans le patch.
- Les pistes sont indépendantes et peuvent se chevaucher ; l'outil les fusionne
  en une seule chronologie. Quand un note off et un note on tombent au même
  instant, le note off part en premier, pour qu'une note répétée soit bien
  redéclenchée.

`sequence.to_events` transforme chaque note en un `note_on` à
`start × 60 / tempo` secondes et un `note_off` à `(start + length) × 60 / tempo`.
À 64 BPM, un temps dure 0,9375 s, donc le `[4, A4, 2]` de Ion Bell sonne de
3,75 s à 5,625 s. La simulation le montre :

```
patches/neon-rain/demo.yaml: 59 notes, 30.0 s, patch patches/neon-rain/neon-rain.yaml
  0.000s  ch3  note_on   50 vel 80
  0.000s  ch3  note_on   57 vel 80
  0.000s  ch3  note_on   64 vel 80
  0.000s  ch3  note_on   65 vel 80
  0.000s  ch2  note_on   38 vel 92
  3.750s  ch4  note_on   69 vel 84
  5.625s  ch4  note_off  69 vel 0
  ...
```

### Exemple détaillé : l'arrangement de la démo Neon Rain

[`patches/neon-rain/demo.yaml`](../patches/neon-rain/demo.yaml) est une phrase
originale de 8 mesures en ré mineur (Dm(add9), Bbmaj7, Gm9, Asus4 puis A, deux
mesures chacun), écrite pour mettre en valeur chaque partie :

- **La nappe (canal 3)** tient un accord toutes les deux mesures dès le temps 0.
  Son attaque d'ampli lente fait que chaque accord arrive en fondu au lieu de
  démarrer net.
- **La basse (canal 2)** tient des rondes pendant la première moitié, puis
  pulse sur chaque temps (`[16, G1, 0.9]`, `[17, G1, 0.9]`...). Les durées de
  0,9 laissent un petit silence pour que chaque note redéclenche l'enveloppe.
- **Les cuivres (canaux 1, 5 et 6, un par note de l'accord)** entrent à la mesure 3 (temps 8) et jouent chaque
  accord plus fort (vélocité 96, 104, 110, 118). Comme le tone de cuivres a
  `filter_env_velocity_sens: 25`, les accords plus forts sont aussi plus
  brillants.
- **La cloche (canal 4)** joue une courte mélodie par-dessus, avec des notes à
  contretemps comme `[21.5, G5, 0.5, 76]`.

Pour écrire la vôtre, copiez `demo.yaml`, faites pointer `patch:` vers votre
patch, et réglez le canal de chaque piste sur le `receive_channel` d'une partie.

### Précision du timing

`jdxa play` utilise l'horloge de l'ordinateur et attend entre les événements.
C'est suffisant pour écouter des sons et des esquisses, mais ce n'est pas précis
à l'échantillon près, et la charge de l'ordinateur peut ajouter quelques
millisecondes de gigue. Pour un timing serré, enregistrez ou arrangez les
parties dans un DAW.

> Pas encore confirmé sur le matériel : le temps dont le synthé a besoin après
> un gros patch avant de jouer proprement. Si les premières notes de `play`
> sonnent comme l'ancien programme, envoyez d'abord le patch avec `send`, puis
> utilisez `play --no-patch`.

---

## 8. Dépannage

| Symptôme | Essayez |
| --- | --- |
| `No MIDI output port matching 'JD-XA'` | `jdxa ports` ; vérifiez le pilote, le câble USB et l'alimentation ; fermez les autres logiciels ; utilisez `--port` |
| `jdxa identity` ne reçoit pas de réponse | Mauvais port, ou le port du synthé est occupé par un autre logiciel. Lancez `jdxa listen` et appuyez sur une touche pour vérifier que l'entrée fonctionne |
| Identity affiche un Device ID autre que 17 | Ajoutez `--device-id <n>` ou `device_id: <n>` dans le fichier de patch |
| Les notes jouent mais le SysEx ne change rien | Vérifiez le Device ID ; vérifiez que les réglages du synthé acceptent le SysEx (voir le manuel du JD-XA) ; essayez `-v` pour voir les octets |
| Certains paramètres d'un gros patch manquent | Augmentez `--gap` (par ex. 40) |
| Une partie ne sonne pas | Son `receive_channel` ne correspond pas au canal sur lequel vous jouez, ou `mute: MUTE`, ou son niveau est à 0 |
| Une valeur est refusée | L'erreur donne la plage valide ; `jdxa params <section>` les liste toutes |
| `read` signale une réponse incomplète | Augmentez `--timeout` ; vérifiez avec `jdxa get` sur une taille plus petite |
| Notes bloquées après un plantage | Lancez `jdxa play ... --no-patch` et appuyez sur Ctrl+C, ou utilisez la fonction panic / all-notes-off du synthé |

Pour voir exactement ce que le synthé envoie quand vous changez un réglage sur
sa façade, lancez `jdxa listen` et tournez le potentiomètre. S'il envoie du
SysEx, l'adresse contenue dans le message indique de quel paramètre il s'agit.

---

## 9. Aide-mémoire

```powershell
# découvrir
jdxa ports
jdxa identity
jdxa params                    # toutes les sections
jdxa params analog1_tone       # une section

# jouer et contrôler
jdxa note C4 E4 G4 -c 1 -l 1.5 --velocity 100
jdxa cc 74 90 -c 1
jdxa pc 12 --bank-msb 85 --bank-lsb 0

# écrire et lire des paramètres un par un
jdxa set analog1.pan -20
jdxa set analog1_tone.filter_cutoff 42
jdxa set "18 00 00 0C" 100     # adresse brute, octet brut
jdxa get "18 00 00 00" 0x6B
jdxa read program analog1_tone > current.yaml

# patches et séquences
jdxa send my-patch.yaml -v
jdxa build my-patch.yaml -o my-patch.syx
jdxa play my-song.yaml
```

Options valables pour toutes les commandes : `--port <partie du nom>`,
`--device-id 17-32`, `-n/--dry-run`, `-v/--verbose`, `--gap <ms>` (20 par
défaut), `--timeout <s>` (1 par défaut).
