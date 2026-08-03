import os
import sys
import zipfile
import urllib.request
from pathlib import Path

user_home = Path.home()
gcloud_dir = user_home / "google-cloud-sdk"
gcloud_cmd = gcloud_dir / "bin" / "gcloud.cmd"

if gcloud_cmd.exists():
    print(f"gcloud already installed at: {gcloud_cmd}")
    sys.exit(0)

url = "https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-sdk-470.0.0-windows-x86_64-bundled-python.zip"
zip_path = user_home / "gcloud.zip"

print(f"Downloading Google Cloud SDK from {url}...")
urllib.request.urlretrieve(url, zip_path)
print(f"Downloaded {zip_path.stat().st_size} bytes. Extracting to {user_home}...")

with zipfile.ZipFile(zip_path, 'r') as zip_ref:
    zip_ref.extractall(user_home)

print("Extraction complete!")
if zip_path.exists():
    os.remove(zip_path)

if gcloud_cmd.exists():
    print(f"Successfully installed gcloud at: {gcloud_cmd}")
else:
    print("Warning: gcloud.cmd not found after extraction")
