# Next TODOs - GO2 SAM3 Explorer

## Priorität 1: SAM3 Integration (BLOCKIERT: Download läuft)

### 1.1 SAM3 Model laden
```python
# Nach Download:
from modelscope import AutoModel, AutoProcessor
# ODER
from transformers import Sam3Processor, Sam3Model

model_path = "./models/facebook/sam3"
model = Sam3Model.from_pretrained(model_path)
processor = Sam3Processor.from_pretrained(model_path)
```

### 1.2 Detection-Funktion implementieren
```python
def detect_with_sam3(frame: np.ndarray, prompt: str) -> DetectionResult:
    """
    Args:
        frame: BGR image from WebRTC
        prompt: Text like "red ball", "person", "chair"
    Returns:
        DetectionResult with bbox, mask, score
    """
    # 1. Convert BGR to RGB PIL Image
    # 2. Process with SAM3
    # 3. Post-process results
    # 4. Return best match
```

### 1.3 GPU/CPU Fallback
```python
device = "cuda" if torch.cuda.is_available() else "cpu"
model = model.to(device)
# Bei CPU: Detection-Interval erhöhen (jeden 5. Frame)
```

---

## Priorität 2: Explorer State Machine

### 2.1 Mode Manager implementieren
```python
class ModeManager:
    def __init__(self):
        self.current_mode = Mode.IDLE
        self.mode_callbacks = {}
    
    async def transition_to(self, new_mode: Mode):
        # Exit current mode
        # Enter new mode
        # Trigger callbacks
```

### 2.2 Exploration verbessern
```python
class FrontierExplorer:
    def __init__(self):
        # Spiral pattern für bessere Abdeckung
        self.visited_angles = set()
        self.exploration_radius = 0
        
    def get_next_action(self):
        # Intelligentere Entscheidung basierend auf:
        # - Bereits besuchte Richtungen
        # - LIDAR-Daten (freier Raum)
        # - Zeit seit letzter Erkennung
```

### 2.3 Pursuit Mode optimieren
```python
class PursuitController:
    def __init__(self):
        self.kp = 0.3  # Proportional gain
        self.tracking_history = deque(maxlen=10)
        
    def calculate_movement(self, detection, frame_size):
        # Smooth control
        # Predict position if lost
        # Avoid oscillation
```

---

## Priorität 3: GUI Verbesserungen

### 3.1 Gradio Interface erweitern
```python
with gr.Blocks() as demo:
    # Video mit Overlay
    video = gr.Image(label="Live Feed")
    
    # Prompt-Eingabe
    prompt = gr.Textbox(label="Suche nach...")
    
    # Mode Toggle
    explore_btn = gr.Checkbox(label="Exploration")
    
    # Status
    status = gr.Markdown()
    
    # Foto-Galerie
    gallery = gr.Gallery(label="Gefundene Objekte")
```

### 3.2 Overlay verbessern
- Bounding Box mit Mask-Overlay
- Confidence Score anzeigen
- Tracking-Trail (letzte Positionen)
- Mode-Indikator mit Farbe

---

## Priorität 4: Robustheit

### 4.1 Error Handling
```python
try:
    detection = await detector.detect(frame, prompt)
except Exception as e:
    logger.error(f"Detection failed: {e}")
    # Fallback: Continue exploration
```

### 4.2 Connection Recovery
```python
async def maintain_connection():
    while True:
        if not conn.is_connected:
            await reconnect()
        await asyncio.sleep(5)
```

### 4.3 Safety Checks
```python
def safety_check():
    # Battery level
    # Connection stability
    # Obstacle proximity
    # Emergency stop if needed
```

---

## Priorität 5: Features

### 5.1 Multi-Object Support
```python
# Track multiple objects simultaneously
targets = ["person", "dog", "ball"]
for target in targets:
    results = detect(frame, target)
```

### 5.2 Audio Feedback
```python
# Robot spricht wenn Objekt gefunden
await play_audio("Objekt gefunden!")
```

### 5.3 Mapping Integration
```python
# SLAM Map nutzen für intelligentere Exploration
def get_unexplored_areas():
    grid_map = await get_grid_map()
    # Find frontier cells
    return frontier_points
```

---

## Checkliste für "Production Ready"

- [ ] SAM3 funktioniert zuverlässig
- [ ] Exploration deckt Raum effizient ab
- [ ] Tracking verliert Objekt nicht
- [ ] Robot setzt sich korrekt vor Objekt
- [ ] Foto wird korrekt gespeichert
- [ ] GUI zeigt alles an
- [ ] Keine Crashes bei längerem Betrieb
- [ ] Error Handling komplett
- [ ] Dokumentation vollständig

---

## Geschätzte Zeiten

| Task | Zeit |
|------|------|
| SAM3 Integration | 1-2h (nach Download) |
| State Machine | 1h |
| GUI Polish | 30min |
| Testing | 1h |
| Bugfixes | 1h |
| **Total** | **~5h** |

---

## Nächste Aktion

**WARTEN** auf SAM3 Download, dann:

```bash
cd C:\Users\STEFFAN\Desktop\go2
python sam3_explorer.py
```
