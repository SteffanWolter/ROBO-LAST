# Download SAM3 Model from ModelScope (faster!)
# This will cache the model locally (~7GB)

print("=" * 50)
print("SAM3 Model Download (ModelScope)")
print("=" * 50)
print("\nDownloading from: modelscope.cn/models/facebook/sam3")
print("Size: ~7GB (only downloads once, then cached)")
print()

import torch
print(f"PyTorch version: {torch.__version__}")
print(f"CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU: {torch.cuda.get_device_name(0)}")
print()

print("Loading SAM3 Model from ModelScope...")
print("(This will download the model on first run)")
print()

from modelscope import snapshot_download

# Download model from ModelScope
print("[1/1] Downloading SAM3 from ModelScope...")
model_dir = snapshot_download('facebook/sam3', cache_dir='./models')
print(f"      Model downloaded to: {model_dir}")

print()
print("=" * 50)
print("SUCCESS! SAM3 is ready to use.")
print("=" * 50)
print()
print(f"Model location: {model_dir}")
print()
print("Next step: Run sam3_explorer.py")
