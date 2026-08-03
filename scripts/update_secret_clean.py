import subprocess

key_val = "krushi_internal_key_prod_v8_sec_947961"
admin_val = "krushi_admin_secret_prod_v8_sec_947961"

gcloud_path = r"C:\Users\haran\google-cloud-sdk\bin\gcloud.cmd"

p1 = subprocess.run([gcloud_path, "secrets", "versions", "add", "krushi-internal-key", "--data-file=-", "--project=aikrushimitrav1"], input=key_val.encode('utf-8'), capture_output=True, text=False)
print("Internal Key Secret Add:", p1.stdout.decode('utf-8'), p1.stderr.decode('utf-8'))

p2 = subprocess.run([gcloud_path, "secrets", "versions", "add", "krushi-admin-secret", "--data-file=-", "--project=aikrushimitrav1"], input=admin_val.encode('utf-8'), capture_output=True, text=False)
print("Admin Secret Add:", p2.stdout.decode('utf-8'), p2.stderr.decode('utf-8'))
