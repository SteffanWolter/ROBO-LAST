# Aktueller Stand - GO2 SAM3 Explorer

**Datum**: 21. Januar 2026  
**Status**: SAM3 Download läuft

---

## Was bereits erledigt ist

### 1. Repository Setup ✅
- Original `tfoldi/go2-webrtc` geklont
- `unitree_webrtc_connect` SDK hinzugefügt (bessere Python-Unterstützung)
- Projektstruktur aufgebaut

### 2. Robot-Verbindung ✅
- Remote-Mode funktioniert (via Unitree Cloud)
- Credentials konfiguriert:
  - Serial: `B42D4000O4SA3186`
  - Email: `steffan.wolter55@gmail.com`
  - Paswort: `Test1234`
- WebRTC-Verbindung getestet und bestätigt
- Robot reagiert auf Commands (Hello getestet)

### 3. Test-Scripts erstellt ✅

| Script | Status | Funktion |
|--------|--------|----------|
| `test_connection.py` | ✅ Fertig | Verbindungstest + Hello |
| `video_test.py` | ✅ Fertig | Video-Stream anzeigen |
| `lidar_test.py` | ✅ Fertig | LIDAR-Daten empfangen |
| `robot_tricks.py` | ✅ Fertig | Alle Tricks testen (Salto, Tanz, etc.) |
| `simple_explorer.py` | ✅ Fertig | Farb-basierte Exploration (Fallback) |
| `explore.py` | ✅ Fertig | Basis Frontier Exploration |

### 4. Dependencies installiert ✅
- `aiortc` - WebRTC für Python
- `opencv-python` - Video-Verarbeitung
- `transformers` - HuggingFace ML
- `torch`, `torchvision` - PyTorch
- `gradio` - GUI Framework
- `modelscope` - Model Download (China-Mirror, schneller)

### 5. SAM3 Model Download 🔄 (läuft)
- Download von ModelScope gestartet
- Dateien:
  - `model.safetensors` (~3.2 GB)
  - `sam3.pt` (~3.2 GB)
  - Config-Dateien (~1 MB)
- Ziel: `./models/facebook/sam3/`

### 6. Placeholder Scripts erstellt ✅
- `sam3_explorer.py` - Hauptscript (wartet auf SAM3)
- `download_sam3.py` - Model-Download Script

---

## Dateistruktur

```
go2/
├── docs/
│   ├── plan.md              # Projektplan
│   ├── aktueller_stand.md   # Diese Datei
│   └── next_todo.md         # Nächste Schritte
├── models/
│   └── facebook/sam3/       # SAM3 Model (wird geladen)
├── photos/                  # Gespeicherte Fotos
├── test_connection.py       # Verbindungstest
├── video_test.py            # Video-Test
├── lidar_test.py            # LIDAR-Test
├── robot_tricks.py          # Tricks-Demo
├── simple_explorer.py       # Farb-Explorer (Fallback)
├── explore.py               # Basis-Exploration
├── sam3_explorer.py         # SAM3 Explorer (Hauptziel)
├── download_sam3.py         # Model-Download
├── requirements_sam3.txt    # Dependencies
├── unitree_sdk/             # WebRTC SDK
├── python/                  # Original Python-Code
└── javascript/              # Original JS-Frontend
```

---

## Getestete Robot-Features

### Bewegung
- [x] `Move(x, y, z)` - Laufen, Seitwärts, Drehen
- [x] `StandUp` - Aufstehen
- [x] `StandDown` - Hinsetzen

### Tricks
- [x] `Hello` - Winken (getestet!)
- [ ] `Dance1`, `Dance2` - Tanzen
- [ ] `FrontFlip`, `BackFlip` - Saltos
- [ ] `Handstand` - Handstand
- [ ] Weitere (siehe `robot_tricks.py`)

### Sensoren
- [x] Video-Stream (WebRTC)
- [x] LIDAR (subscribed)
- [x] Robot Pose (Odometrie)
- [x] Grid Map (SLAM)

### Features
- [x] Obstacle Avoidance (aktiviert)
- [ ] Audio (Lautsprecher)
- [ ] UWB (nicht getestet)

---

## Bekannte Issues

### 1. Python-Version Konflikt
- System hat Python 3.11 und 3.12
- Lösung: Explizit `py -3.12` verwenden

### 2. SAM3 nicht in stable transformers
- SAM3 ist sehr neu (Nov 2025)
- Lösung: ModelScope Download statt HuggingFace

### 3. numpy/scipy Version Konflikt
- Einige Dependencies haben Versionskonflikte
- Impact: Minimal, Warnungen ignorieren

---

## Hardware-Info

- **Robot**: Unitree GO2
- **Serial**: B42D4000O4SA3186
- **Verbindung**: Remote (via Unitree Cloud)
- **Robot Status**: Online, funktionsfähig

---

## Nächste Session

Sobald SAM3 heruntergeladen ist:
1. Model in `sam3_explorer.py` integrieren
2. End-to-End Test durchführen
3. GUI verfeinern
4. Exploration optimieren
