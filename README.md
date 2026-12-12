<div align="center">

<img src="assets/banner.svg" alt="ZQSD — Macro Strafe" width="100%">

**Macro Strafe FiveM, pour améliorer tes déplacements et gagner en fluidité lors de tes GF ⌨️🖱️**

[![Télécharger](https://img.shields.io/badge/T%C3%A9l%C3%A9charger-.exe-8b45f0?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/ImSerial/macro-strafe-zqsd/releases/latest)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-1c1530?style=for-the-badge&logo=windows&logoColor=a66bff)
![Python](https://img.shields.io/badge/Python-3.10+-1c1530?style=for-the-badge&logo=python&logoColor=a66bff)
![Dépendances](https://img.shields.io/badge/d%C3%A9pendances-0-1c1530?style=for-the-badge)

<img src="assets/screenshot.png" alt="Interface de la macro" width="380">

</div>

---

## ✨ Fonctionnalités

|     |     |
| --- | --- |
| 🎯 **4 macros** | `ZQSD`, `ZDSQ`, `DSQZ PENCHER`, `ZQSD PENCHER` |
| ⌨️ **Keybind libre** | N'importe quelle touche du clavier, ou les boutons latéraux de la souris (Souris 4 / 5, molette) |
| ⏱️ **Délai réglable** | De 10 à 200 ms par touche, au slider ou à la molette |
| 🚫 **Keybind bloquée** | Quand la macro tourne, la touche n'arrive pas au jeu : aucune lettre parasite tapée |
| 🎮 **FiveM uniquement** | La macro ne s'active que si FiveM est au premier plan, donc ni Discord ni le chat ne reçoivent de ZQSD |
| 🌍 **AZERTY / QWERTY** | Les touches sont envoyées par position physique et marchent avec n'importe quelle disposition |
| 💾 **Réglages sauvegardés** | Tout est gardé dans `macro_strafe.json` à côté de l'exe |
| 🪶 **Léger** | Un seul fichier Python, aucune dépendance externe |

## 🚀 Installation

### Option 1 : l'exe (recommandé)

1. Télécharge **`Macro.Strafe.ZQSD.exe`** dans les [Releases](https://github.com/ImSerial/macro-strafe-zqsd/releases/latest).
2. Lance-le. C'est tout.

> [!NOTE]
> Au premier lancement, Windows SmartScreen peut afficher *« Windows a protégé votre ordinateur »*. C'est normal pour un exe non signé qui simule des touches : clique sur **Informations complémentaires** puis **Exécuter quand même**.

### Option 2 : depuis le code source

```bash
git clone https://github.com/ImSerial/macro-strafe-zqsd.git
cd macro-strafe-zqsd
python macro_strafe.py
```

Il suffit d'avoir Python 3.10+ avec tkinter, qui est inclus dans l'installateur officiel.

## 🎮 Utilisation

1. Coche **Activer la macro**.
2. Choisis ton motif de strafe.
3. Clique sur la case **Keybind** puis appuie sur la touche voulue (**Échap** pour annuler).
4. Règle le **délai** : plus il est bas, plus le strafe est rapide.
5. En jeu, **maintiens la keybind** pour strafer. Dès que tu la relâches, toutes les touches sont relâchées.

### Les motifs

| Macro | Séquence (en boucle) |
| --- | --- |
| `ZQSD` | Z → Q → S → D |
| `ZDSQ` | Z → D → S → Q |
| `DSQZ PENCHER` | D+E → S → Q+A → Z |
| `ZQSD PENCHER` | Z → Q+A → S → D+E |

Dans les variantes **PENCHER**, chaque pas latéral est accompagné de la touche de penche du même côté : `A` à gauche, `E` à droite.

## ❓ FAQ

<details>
<summary><b>La macro ne fait rien</b></summary>

- Vérifie que FiveM est bien **au premier plan**. Le statut en bas de la fenêtre doit afficher *« Prêt »*.
- Pour tester hors du jeu (Bloc-notes, etc.), décoche **Uniquement quand FiveM est au premier plan**.
- Si FiveM tourne **en administrateur**, lance aussi la macro en administrateur, sinon Windows bloque les touches envoyées.
</details>

<details>
<summary><b>Pourquoi l'antivirus réagit ?</b></summary>

L'exe est généré avec PyInstaller et envoie des touches clavier, ce qui suffit à déclencher certains antivirus. Le code source est entièrement lisible dans `macro_strafe.py`, et l'exe des Releases est compilé automatiquement par GitHub Actions à partir de ce code.
</details>

<details>
<summary><b>Compiler l'exe soi-même</b></summary>

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "Macro Strafe ZQSD" macro_strafe.py
```
L'exe est créé dans `dist/`.
</details>

## ⚠️ Avertissement

Beaucoup de serveurs FiveM interdisent les macros de mouvement. **Vérifie le règlement du serveur** avant de l'utiliser. Tu es seul responsable de l'usage que tu en fais.

---

<div align="center">
<sub>Fait par <a href="https://github.com/ImSerial">uxqt</a> 💜</sub>
</div>
