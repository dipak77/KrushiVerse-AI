import os
import sys
from pathlib import Path

def upload_weights():
    repo_root = Path(__file__).resolve().parent.parent
    bucket_name = "aikrushimitrav1-krushi-models"
    
    files_to_upload = [
        (repo_root / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt", "v3_18M_pro_sft/checkpoint_sft_final.pt"),
        (repo_root / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_main.pt", "v3_18M_pro_sft/checkpoint_sft_main.pt"),
        (repo_root / "factory" / "checkpoints" / "v3_18M_pro" / "checkpoint_latest.pt", "v3_18M_pro/checkpoint_latest.pt"),
    ]
    
    tok_dir = repo_root / "core" / "tokenizer" / "v3-8k-pro"
    if tok_dir.exists():
        for f in tok_dir.rglob("*"):
            if f.is_file():
                rel = f.relative_to(repo_root / "core" / "tokenizer")
                files_to_upload.append((f, f"tokenizer/{rel.as_posix()}"))
                
    tok_gold = repo_root / "core" / "tokenizer" / "v3-8k-gold"
    if tok_gold.exists():
        for f in tok_gold.rglob("*"):
            if f.is_file():
                rel = f.relative_to(repo_root / "core" / "tokenizer")
                files_to_upload.append((f, f"tokenizer/{rel.as_posix()}"))

    print(f"Uploading files to GCS bucket: {bucket_name}")
    from google.cloud import storage
    client = storage.Client(project="aikrushimitrav1")
    
    try:
        bucket = client.get_bucket(bucket_name)
    except Exception:
        bucket = client.create_bucket(bucket_name, location="asia-south1")
        print(f"Created bucket {bucket_name} in asia-south1")

    for local_path, destination_blob in files_to_upload:
        if not local_path.exists():
            print(f"Skipping non-existent file: {local_path}")
            continue
        print(f"Uploading {local_path} ({local_path.stat().st_size / 1024 / 1024:.2f} MB) -> gs://{bucket_name}/{destination_blob} ...")
        blob = bucket.blob(destination_blob)
        blob.upload_from_filename(str(local_path))
        print(f"Done: {destination_blob}")

if __name__ == "__main__":
    upload_weights()
