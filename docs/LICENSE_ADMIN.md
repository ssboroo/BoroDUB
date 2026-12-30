# RainyDUB device-bound license issuer

The production-only Cloudflare Pages Function is at `/api/license-admin`; admin UI at `/admin/`, and customer activation at `/activate/#<64-character device hash>`.

The encrypted Cloudflare Production secret `RAINYDUB_ADMIN_CONFIG` contains the Ed25519 PKCS#8 signing key and its 32-byte public key hex. The separate required secret `RAINYDUB_ADMIN_AUTH` contains the salt, authentication digest and a distinct HMAC session key. Never put the private key, session key, password, or access code in Git. The authentication hash is SHA-256 over UTF-8 strings joined by NUL: "rainydub-admin-v1", salt, username, password, accessCode. The independently generated high-entropy access code is mandatory. The session is a signed secure HttpOnly SameSite=Strict cookie, for ten minutes. Only same-origin POSTs from the production domain are allowed. No device identifiers or credentials are stored by the app.

The file is a raw 64-byte Ed25519 signature of UTF-8 `rainydub:1:<lowercase device hash>`. Version 4.6.4 retains support for older signatures in addition to the new key. The new key is not in the 4.6.3 binary; those users must install the new release before using newly issued licenses.

To rotate signing keys, store the new secret in Cloudflare and update the verifier's public key in a new signed-app build, retaining old public keys for previously issued licenses. Update the server's pinned public key to match. To rotate login credentials only, update salt/authHash and sessionKey in `RAINYDUB_ADMIN_AUTH`; no desktop release is needed. Keep a secure backup of the server signing key outside the repository.

The admin is independent of the disabled public checkout. Do not issue files until authorized by Rainy Studio.