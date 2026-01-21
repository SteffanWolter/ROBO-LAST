# GO2 SAM3 Explorer - Projektplan

## Vision

Ein autonomer Roboterhund (Unitree GO2), der via Text-Prompt nach beliebigen Objekten suchen kann, 
diese intelligent findet, verfolgt und dokumentiert.

---

## Architektur

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           GO2 SAM3 EXPLORER                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌────────────┐  │
│  │   WebRTC    │───►│  Video Feed  │───►│    SAM3     │───►│  Tracking  │  │
│  │   SDK       │    │  (640x480)   │    │  Detection  │    │  + Memory  │  │
│  └─────────────┘    └──────────────┘    └─────────────┘    └────────────┘  │
│         │                                      │                   │        │
│         │                                      ▼                   │        │
│         │                              ┌─────────────┐             │        │
│         │                              │   Decision  │◄────────────┘        │
│         │                              │   Engine    │                      │
│         │                              └─────────────┘                      │
│         │                                      │                            │
│         ▼                                      ▼                            │
│  ┌─────────────┐                      ┌─────────────┐                      │
│  │   Robot     │◄─────────────────────│    Mode     │                      │
│  │   Control   │                      │   Manager   │                      │
│  │  (SPORT_CMD)│                      │             │                      │
│  └─────────────┘                      └─────────────┘                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Modi (State Machine)

```
                    ┌──────────────┐
                    │     IDLE     │
                    │  (Sitzend)   │
                    └──────┬───────┘
                           │ [User aktiviert Exploration]
                           ▼
                    ┌──────────────┐
            ┌──────►│  EXPLORING   │◄─────────┐
            │       │  (Frontier)  │          │
            │       └──────┬───────┘          │
            │              │ [Objekt erkannt] │
            │              ▼                  │
            │       ┌──────────────┐          │
            │       │   PURSUING   │          │
            │       │  (Verfolgen) │──────────┘
            │       └──────┬───────┘  [Objekt verloren]
            │              │ [Nah genug]
            │              ▼
            │       ┌──────────────┐
            │       │    PHOTO     │
            │       │ (Dokumentieren)│
            │       └──────┬───────┘
            │              │ [Foto gespeichert]
            │              ▼
            │       ┌──────────────┐
            └───────│   SUCCESS    │
                    │  (Mission OK)│
                    └──────────────┘
```

---

## Komponenten

### 1. SAM3 Integration
- **Model**: `facebook/sam3` von ModelScope/HuggingFace
- **Input**: Video-Frame (BGR) + Text-Prompt
- **Output**: Masken, Bounding Boxes, Confidence Scores
- **Threshold**: 0.4 (konfigurierbar)

### 2. Frontier Exploration
- Systematisches Absuchen des Raums
- Pattern: Links scannen → Rechts scannen → Vorwärts → Wiederholen
- Obstacle Avoidance aktiv (integriert im GO2)
- Effiziente Raumabdeckung durch spiralförmiges Muster

### 3. Object Tracking
- Tracking-History (letzte 10 Detektionen)
- Kalman-Filter für Positionsvorhersage bei kurzzeitigem Verlust
- Re-Acquisition durch Drehen in Richtung letzter bekannter Position

### 4. Pursuit Mode
- Proportionale Steuerung (P-Regler)
- Zentrieren des Objekts im Bild
- Annäherung bis Bounding-Box-Höhe > Threshold
- Sanfte Bewegungen für stabiles Tracking

### 5. Photo Documentation
- Automatisches Hinsetzen vor Objekt
- High-Quality Frame Capture
- Speichern mit Timestamp und Prompt-Name
- Optional: Anzeige in GUI

### 6. GUI (Gradio)
- Live Video Feed mit Overlay
- Text-Prompt Eingabe (live änderbar)
- Exploration Mode Toggle
- Status-Anzeige (aktueller Modus)
- Foto-Galerie der gefundenen Objekte

---

## Technologie-Stack

| Komponente | Technologie |
|------------|-------------|
| Robot SDK | `unitree_webrtc_connect` |
| Kommunikation | WebRTC (Remote Mode) |
| AI Model | SAM3 (Segment Anything Model 3) |
| ML Framework | PyTorch + Transformers |
| Model Source | ModelScope (`facebook/sam3`) |
| GUI | Gradio |
| Video Processing | OpenCV |
| Language | Python 3.12 |

---

## API / Commands

### Robot Commands (SPORT_CMD)
```python
# Bewegung
Move(x, y, z)     # x=vorwärts, y=seitlich, z=drehen
StandUp()         # Aufstehen
StandDown()       # Hinsetzen

# Tricks (optional)
Hello()           # Winken
Dance1(), Dance2()# Tanzen
```

### SAM3 API
```python
# Text-Prompt Detection
inputs = processor(images=frame, text="red ball", return_tensors="pt")
outputs = model(**inputs)
results = processor.post_process_instance_segmentation(outputs, ...)
# → masks, boxes, scores
```

---

## Konfiguration

```python
class Config:
    # Bewegung
    MOVE_SPEED = 0.3          # m/s vorwärts
    TURN_SPEED = 0.5          # rad/s Drehung
    PURSUIT_SPEED = 0.25      # m/s beim Annähern
    
    # Detection
    SAM3_THRESHOLD = 0.4      # Min. Confidence
    CENTER_TOLERANCE = 80     # Pixel Toleranz zur Mitte
    CLOSE_DISTANCE = 150      # BBox-Höhe für "nah genug"
    
    # Exploration
    SCAN_DURATION = 2.0       # Sekunden pro Scan-Richtung
    FORWARD_DURATION = 1.5    # Sekunden Vorwärtsbewegung
    
    # Detection Frequency
    DETECTION_INTERVAL = 3    # Nur jeden N-ten Frame analysieren
```

---

## Datenfluss

```
1. WebRTC Video Stream
   ↓
2. Frame Queue (async)
   ↓
3. SAM3 Detection (GPU/CPU)
   ↓
4. Detection Result
   ├─ found=True  → Pursuit Mode
   └─ found=False → Continue Exploration
   ↓
5. Movement Command
   ↓
6. Robot executes
   ↓
7. Repeat
```

---

## Qualitätsziele

- **Keine Hacky-Lösungen**: Sauberer, wartbarer Code
- **100% SAM3**: Echte Text-Prompt Suche, kein Fallback auf Farberkennung
- **Robustes Tracking**: Objekt nicht verlieren bei Bewegung
- **Effizienz**: Frontier Exploration maximiert Raumabdeckung
- **User Experience**: Intuitive GUI, Live-Feedback

---

## Sicherheit

- Obstacle Avoidance IMMER aktiv
- Maximale Geschwindigkeit begrenzt
- Ctrl+C stoppt sofort
- Robot setzt sich bei Fehler hin
