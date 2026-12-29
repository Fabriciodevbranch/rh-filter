from app.security import decrypt_json, decrypt_secret, encrypt_json, encrypt_secret, get_fernet, mask_secret


def test_secret_encryption_roundtrip(tmp_path):
    fernet = get_fernet(data_dir=str(tmp_path))
    ct = encrypt_secret("sk-test-secret-987654", fernet=fernet)
    assert ct != "sk-test-secret-987654"
    assert decrypt_secret(ct, fernet=fernet) == "sk-test-secret-987654"

    j_ct = encrypt_json({"api_key": "rapid-123456"}, fernet=fernet)
    assert decrypt_json(j_ct, fernet=fernet) == {"api_key": "rapid-123456"}
    assert mask_secret("rapid-123456") == "••••3456"
    assert mask_secret("short") == "••••••"
